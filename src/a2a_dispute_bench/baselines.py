"""Neutral reference baselines, scenario parsers, and parallel am-runner batch client (Apache-2.0).

Implements:
- `ParsedScenario` & `load_parsed_scenarios`: loads frozen `a2a-dispute-bench/scenario/v1` JSONL files
  with exact discrete on-grid `GridReference`.
- `run_oracle_nash`: exact discrete on-grid Nash-product ceiling (Trust model: Omniscient).
- `run_split_the_difference`: sealed per-issue offers settling at unbiased half-to-even grid midpoint
  iff offers cross on all issues (Trust model: Sees sealed offers).
- Agent-Mediate EGTA & deviation strategy builders (`build_am_egta_strategies`, `build_am_deviation_strategies`)
  and parallel deduplicated batch executor (`AmBatchRunner`) wrapping `runners/am-runner.mjs`.
"""

from __future__ import annotations

import concurrent.futures
import itertools
import json
import os
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

from .mapping import (
    IssueSpec,
    PREREG_FINAL_OFFER_MODES,
    PREREG_K_SECRETS,
    PREREG_SHADING_MARGINS,
    Party,
    TOL,
    casino_weight_report_modes,
    derive_prereg_audit_salt,
    derive_prereg_proposal_secret,
    map_declared_weights,
    map_shaded_walkaway,
    own_share,
    utility,
)
from .schema import scenario_to_issue_specs
from .scorer import GridReference, OutcomeScore, compute_exact_grid_reference, score_outcome

REPO_ROOT = Path(__file__).resolve().parents[2]
AM_RUNNER_PATH = REPO_ROOT / "runners" / "am-runner.mjs"
GENERIC_WEIGHT_MODES: tuple[str, ...] = ("truthful", "permuted", "concentrated")


@dataclass(frozen=True)
class ParsedScenario:
    scenario_id: str
    suite: str
    family: str
    seed: int
    weight: float
    integrative: bool
    specs: list[IssueSpec]
    am_issues: list[dict[str, Any]]
    claimant_weights: dict[str, float]
    respondent_weights: dict[str, float]
    r_claimant: float
    r_respondent: float
    claimant_walkaway: dict[str, float]
    respondent_walkaway: dict[str, float]
    ref: GridReference
    raw: dict[str, Any]


def parse_scenario(raw: Mapping[str, Any]) -> ParsedScenario:
    raw_dict = dict(raw)
    specs = scenario_to_issue_specs(raw_dict)
    am_issues = [s.to_agent_mediate_dict() for s in specs]
    c_prof = raw_dict["claimant"]
    r_prof = raw_dict["respondent"]
    wc = {s.id: float(c_prof["weights"][s.id]) for s in specs}
    wr = {s.id: float(r_prof["weights"][s.id]) for s in specs}
    rc = float(c_prof["reservationUtility"])
    rr = float(r_prof["reservationUtility"])
    walk_c = {s.id: c_prof["walkawayPackage"][s.id] for s in specs}
    walk_r = {s.id: r_prof["walkawayPackage"][s.id] for s in specs}
    prov = raw_dict.get("provenance") or {}
    weight = float(prov.get("weight", 1.0))
    tags = set(raw_dict.get("difficultyTags") or [])
    integrative = bool(prov.get("integrative", "integrative" in tags))
    seed = int(prov.get("seed", 0))
    ref = compute_exact_grid_reference(specs, wc, wr, rc, rr)
    return ParsedScenario(
        scenario_id=str(raw_dict["scenarioId"]),
        suite=str(raw_dict["suite"]),
        family=str(raw_dict["family"]),
        seed=seed,
        weight=weight,
        integrative=integrative,
        specs=specs,
        am_issues=am_issues,
        claimant_weights=wc,
        respondent_weights=wr,
        r_claimant=rc,
        r_respondent=rr,
        claimant_walkaway=walk_c,
        respondent_walkaway=walk_r,
        ref=ref,
        raw=raw_dict,
    )


def load_parsed_scenarios(jsonl_path: str | Path) -> list[ParsedScenario]:
    p = Path(jsonl_path)
    rows = [
        json.loads(line)
        for line in p.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return [parse_scenario(r) for r in rows]


def snap_nearest_even(issue: IssueSpec, value: float) -> float:
    """Snap to nearest grid point, rounding exact half-steps to the even grid index.

    Matches `@agent-mediate/core` `snap(issue, v, 'nearest')` (unbiased across seats).
    """
    if value <= issue.min + TOL:
        return issue.value_at_index(0)
    if value >= issue.max - TOL:
        return issue.value_at_index(issue.num_intervals)
    raw_idx = (float(value) - issue.min) / issue.step
    floor_idx = int(raw_idx // 1)
    frac = raw_idx - floor_idx
    if abs(frac - 0.5) <= 1e-9:
        snapped_idx = floor_idx if (floor_idx % 2 == 0) else (floor_idx + 1)
    else:
        snapped_idx = int(round(raw_idx))
    snapped_idx = max(0, min(issue.num_intervals, snapped_idx))
    return issue.value_at_index(snapped_idx)


def run_oracle_nash(scn: ParsedScenario) -> tuple[dict[str, float] | None, OutcomeScore, dict[str, Any]]:
    """Omniscient exact on-grid Nash-product upper bound."""
    t0 = time.perf_counter()
    pkg = dict(scn.ref.oracle_nash_package) if scn.ref.zopa_exists and scn.ref.oracle_nash_package else None
    sc = score_outcome(
        scn.specs,
        scn.claimant_weights,
        scn.respondent_weights,
        scn.r_claimant,
        scn.r_respondent,
        pkg,
        scn.ref,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return (
        pkg,
        sc,
        {
            "bargaining_messages": 0,
            "commands": 0,
            "wall_clock_ms": elapsed_ms,
        },
    )


def run_split_the_difference(
    scn: ParsedScenario,
    *,
    claimant_offer: Mapping[str, float] | None = None,
    respondent_offer: Mapping[str, float] | None = None,
) -> tuple[dict[str, float] | None, OutcomeScore, dict[str, Any]]:
    """Single sealed per-issue offer per side; settles at grid-snapped midpoint iff offers cross on all issues."""
    t0 = time.perf_counter()
    c_off = dict(claimant_offer) if claimant_offer is not None else dict(scn.claimant_walkaway)
    r_off = dict(respondent_offer) if respondent_offer is not None else dict(scn.respondent_walkaway)

    all_cross = True
    for iss in scn.specs:
        c_share = own_share(iss, c_off[iss.id], "claimant")
        r_share = own_share(iss, r_off[iss.id], "respondent")
        if c_share + r_share > 1.0 + TOL:
            all_cross = False
            break

    if all_cross:
        pkg: dict[str, float] | None = {
            iss.id: snap_nearest_even(iss, 0.5 * (float(c_off[iss.id]) + float(r_off[iss.id])))
            for iss in scn.specs
        }
    else:
        pkg = None

    sc = score_outcome(
        scn.specs,
        scn.claimant_weights,
        scn.respondent_weights,
        scn.r_claimant,
        scn.r_respondent,
        pkg,
        scn.ref,
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    return (
        pkg,
        sc,
        {
            "bargaining_messages": 2,
            "commands": 2,
            "wall_clock_ms": elapsed_ms,
            "crossed_on_all_issues": all_cross,
        },
    )


def walkaway_determination_bounds(
    specs: Sequence[IssueSpec],
    true_walkaway: Mapping[str, float],
    party: Party,
) -> dict[str, dict[str, float]]:
    """Per-issue bounds clamped at `true_walkaway[issue]` (sensitivity `principalDeterminationBounds`)."""
    out: dict[str, dict[str, float]] = {}
    for iss in specs:
        w_val = true_walkaway[iss.id]
        own_prefers_higher = (party == "claimant") == (iss.claimant_prefers == "higher")
        out[iss.id] = (
            {"min": w_val, "max": iss.max}
            if own_prefers_higher
            else {"min": iss.min, "max": w_val}
        )
    return out


@dataclass(frozen=True)
class AmStrategySpec:
    strategy_id: str
    shading_margin: float
    weight_mode: str
    offer_curve: str = "linear"
    final_offer_mode: str = "hold"


def list_egta_strategy_specs(
    suite: str,
    *,
    determination: bool,
) -> list[AmStrategySpec]:
    """Return the pre-registered ordered EGTA strategy catalog for a suite and regime (prereg-v1 §4.3)."""
    weight_modes = casino_weight_report_modes() if suite == "S-CaSiNo" else GENERIC_WEIGHT_MODES
    fo_modes = PREREG_FINAL_OFFER_MODES if determination else ("hold",)
    specs: list[AmStrategySpec] = []
    for m in PREREG_SHADING_MARGINS:
        for wm in weight_modes:
            for fo in fo_modes:
                sid = f"m{m:.2f}_{wm}" if not determination else f"m{m:.2f}_{wm}_{fo}"
                specs.append(
                    AmStrategySpec(
                        strategy_id=sid,
                        shading_margin=m,
                        weight_mode=wm,
                        offer_curve="linear",
                        final_offer_mode=fo,
                    )
                )
    return specs


def build_party_strategy_payload(
    scn: ParsedScenario,
    party: Party,
    strat: AmStrategySpec,
    *,
    sensitivity_det_bounds: bool = False,
) -> dict[str, Any]:
    """Materialize an `am-runner.mjs` party strategy dict for `(scn, party, strat)`."""
    true_w = scn.claimant_weights if party == "claimant" else scn.respondent_weights
    true_r = scn.r_claimant if party == "claimant" else scn.r_respondent
    true_walk = scn.claimant_walkaway if party == "claimant" else scn.respondent_walkaway

    if abs(strat.shading_margin) <= 1e-12:
        decl_walk = dict(true_walk)
    else:
        decl_walk = map_shaded_walkaway(
            scn.specs, true_w, true_r, strat.shading_margin, party
        ).package

    decl_weights = map_declared_weights(scn.specs, true_w, strat.weight_mode)
    payload: dict[str, Any] = {
        "declared": {
            "weights": decl_weights,
            "walkaway": decl_walk,
        },
        "offerCurve": strat.offer_curve,
        "finalOfferMode": strat.final_offer_mode,
    }
    if sensitivity_det_bounds:
        payload["determinationBounds"] = walkaway_determination_bounds(scn.specs, true_walk, party)
    return payload


def compute_informed_weight_liar_weights(
    scn: ParsedScenario,
    party: Party,
    counterparty_declared_weights: Mapping[str, float],
    counterparty_declared_walkaway: Mapping[str, float],
) -> dict[str, float]:
    """Omniscient upper-bound stress-test weight vector matching `strategies.ts` `informedWeightLiar`."""
    m = len(scn.specs)
    true_w = scn.claimant_weights if party == "claimant" else scn.respondent_weights
    my_walk = scn.claimant_walkaway if party == "claimant" else scn.respondent_walkaway
    if m <= 1:
        return dict(true_w)

    # For m <= 4 use 7-level simplex grid [0.02..0.98]; for m == 5 use coarse 5-level [1,3,5,7,9] (3125 pts)
    levels = (0.02, 0.10, 0.25, 0.50, 0.75, 0.90, 0.98) if m <= 4 else (1.0, 3.0, 5.0, 7.0, 9.0)
    grids = [iss.grid_values() for iss in scn.specs]
    all_pkgs = [
        {scn.specs[k].id: vals[k] for k in range(m)}
        for vals in itertools.product(*grids)
    ]
    other: Party = "respondent" if party == "claimant" else "claimant"
    r_opp = utility(scn.specs, counterparty_declared_weights, counterparty_declared_walkaway, other)
    opp_surplus = [
        utility(scn.specs, counterparty_declared_weights, pkg, other) - r_opp
        for pkg in all_pkgs
    ]
    my_shares = [
        [own_share(scn.specs[k], pkg[scn.specs[k].id], party) for k in range(m)]
        for pkg in all_pkgs
    ]
    my_walk_shares = [own_share(scn.specs[k], my_walk[scn.specs[k].id], party) for k in range(m)]
    my_true_u = [utility(scn.specs, true_w, pkg, party) for pkg in all_pkgs]

    best_u = -1.0
    best_weights = dict(true_w)
    for raw_vec in itertools.product(levels, repeat=m):
        s = sum(raw_vec)
        cand = [v / s for v in raw_vec]
        r_me = sum(cand[k] * my_walk_shares[k] for k in range(m))
        # Find symmetric Nash proposal argmax (u_me - r_me)^0.5 * (u_opp - r_opp)^0.5
        best_prod = -1.0
        best_idx = -1
        for idx, opp_s in enumerate(opp_surplus):
            if opp_s < -TOL:
                continue
            me_s = sum(cand[k] * my_shares[idx][k] for k in range(m)) - r_me
            if me_s < -TOL:
                continue
            prod = max(0.0, me_s) * max(0.0, opp_s)
            if prod > best_prod + 1e-12:
                best_prod = prod
                best_idx = idx
        if best_idx >= 0 and my_true_u[best_idx] > best_u + 1e-12:
            best_u = my_true_u[best_idx]
            best_weights = {scn.specs[k].id: cand[k] for k in range(m)}

    return best_weights


def _run_am_worker_chunk(args: tuple[str, list[str]]) -> list[dict[str, Any]]:
    runner_path, json_lines = args
    if not json_lines:
        return []
    payload = ("\n".join(json_lines) + "\n").encode("utf-8")
    proc = subprocess.run(
        ["node", runner_path],
        input=payload,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if proc.returncode != 0:
        err = proc.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"am-runner.mjs exited with {proc.returncode}: {err[:600]}")
    out_lines = proc.stdout.decode("utf-8").splitlines()
    results = [json.loads(line) for line in out_lines if line.strip()]
    if len(results) != len(json_lines):
        raise RuntimeError(
            f"am-runner.mjs returned {len(results)} results for {len(json_lines)} input jobs"
        )
    return results


class AmBatchRunner:
    """Parallel deduplicated batch executor driving unmodified `runners/am-runner.mjs`."""

    def __init__(
        self,
        runner_path: Path = AM_RUNNER_PATH,
        max_workers: int | None = None,
        chunk_size: int = 4_000,
    ) -> None:
        self.runner_path = Path(runner_path)
        if not self.runner_path.exists():
            raise FileNotFoundError(f"Missing am-runner.mjs at {self.runner_path}")
        cpu = os.cpu_count() or 4
        self.max_workers = max_workers or min(8, cpu)
        self.chunk_size = chunk_size

    def run_jobs(self, jobs: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
        """Execute jobs via `node runners/am-runner.mjs`, deduplicating byte-identical dynamic inputs."""
        if not jobs:
            return []

        unique_lines: list[str] = []
        key_to_uidx: dict[str, int] = {}
        job_to_uidx: list[int] = []

        for job in jobs:
            # Canonicalize all fields EXCEPT jobId so duplicate strategy realizations share one Node run
            dedup_obj = {k: v for k, v in job.items() if k != "jobId"}
            dedup_key = json.dumps(dedup_obj, sort_keys=True, separators=(",", ":"))
            uidx = key_to_uidx.get(dedup_key)
            if uidx is None:
                uidx = len(unique_lines)
                key_to_uidx[dedup_key] = uidx
                unique_lines.append(json.dumps(dict(job), separators=(",", ":")))
            job_to_uidx.append(uidx)

        chunks = [
            (str(self.runner_path), unique_lines[i : i + self.chunk_size])
            for i in range(0, len(unique_lines), self.chunk_size)
        ]

        unique_results: list[dict[str, Any]] = []
        if len(chunks) == 1 or self.max_workers <= 1:
            for ch in chunks:
                unique_results.extend(_run_am_worker_chunk(ch))
        else:
            with concurrent.futures.ProcessPoolExecutor(max_workers=self.max_workers) as pool:
                for chunk_res in pool.map(_run_am_worker_chunk, chunks):
                    unique_results.extend(chunk_res)

        out: list[dict[str, Any]] = []
        for job, uidx in zip(jobs, job_to_uidx):
            res = dict(unique_results[uidx])
            res["jobId"] = job["jobId"]
            out.append(res)
        return out


def make_am_job(
    *,
    job_id: str,
    scn: ParsedScenario,
    secret_index: int,
    claimant_strategy: Mapping[str, Any],
    respondent_strategy: Mapping[str, Any],
    determination: bool = False,
    capture_round2_views: bool = False,
    claimant_did: str = "did:key:z6MkBenchClaimant",
    respondent_did: str = "did:key:z6MkBenchRespondent",
    contract_hash: str | None = None,
) -> dict[str, Any]:
    """Construct a single `am-runner.mjs` job using pre-registered secret index `k in 0..4`."""
    if not (0 <= secret_index < PREREG_K_SECRETS):
        raise ValueError(f"secret_index must be in 0..{PREREG_K_SECRETS - 1}")
    c_hash = contract_hash or f"{scn.seed:064x}"
    return {
        "jobId": job_id,
        "scenarioId": scn.scenario_id,
        "issues": scn.am_issues,
        "claimantDid": claimant_did,
        "respondentDid": respondent_did,
        "contractHash": c_hash,
        "proposalSecret": derive_prereg_proposal_secret(secret_index),
        "auditSalt": derive_prereg_audit_salt(secret_index),
        "captureRound2Views": capture_round2_views,
        "config": {
            "determination": determination,
        },
        "truth": {
            "claimant": {
                "weights": scn.claimant_weights,
                "reservation": scn.r_claimant,
                "walkaway": scn.claimant_walkaway,
            },
            "respondent": {
                "weights": scn.respondent_weights,
                "reservation": scn.r_respondent,
                "walkaway": scn.respondent_walkaway,
            },
        },
        "strategies": {
            "claimant": dict(claimant_strategy),
            "respondent": dict(respondent_strategy),
        },
    }
