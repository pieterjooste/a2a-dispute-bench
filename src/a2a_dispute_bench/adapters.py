"""Arbiter-adapter interface, reference adapters (Agent-Mediate Core/HTTP & Split-the-Difference), and leaderboard CLI.

Implements Stage 3a of Implementation Plan v3.1 (Apache-2.0):
- `ArbiterAdapter`: neutral adapter interface requiring explicit `trust_model` disclosure.
- `AgentMediateCoreAdapter`: published `@agent-mediate/core@0.3.0` adapter across K = 5 deterministic secrets.
- `AgentMediateHttpAdapter`: live HTTP + PyPI `agent-mediate==0.3.0` adapter with offline `Ed25519Signature2026`
  and public audit-chain verification.
- `SplitTheDifferenceAdapter`: sealed single-offer midpoint baseline respecting optional `mandateBounds`.
- `OracleNashReferenceAdapter`: non-competing omniscient on-grid reference ceiling.
"""

from __future__ import annotations

import abc
import argparse
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime, timezone
import itertools
import json
import math
import os
from pathlib import Path
import subprocess
import time
from typing import Any, Mapping, Sequence

import numpy as np

from .analysis import EXPECTED_RULES_HASH, verify_prereg_and_manifest_from_git
from .baselines import (
    AmBatchRunner,
    AmStrategySpec,
    ParsedScenario,
    build_party_strategy_payload,
    load_parsed_scenarios,
    make_am_job,
    run_oracle_nash,
    run_split_the_difference,
    walkaway_determination_bounds,
)
from .integrity import _clamp_to_bounds, _compute_final_offer, _offer_for_round
from .mapping import IssueSpec, PREREG_K_SECRETS, Party, TOL, derive_prereg_proposal_secret, utility
from .scorer import OutcomeScore, paired_bootstrap_ci, score_outcome

REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class AdapterTrialOutcome:
    scenario_id: str
    trial_index: int
    agreed_package: dict[str, float] | None
    score: OutcomeScore
    bargaining_messages: int
    commands: int
    wall_clock_ms: float
    signature_verified: bool | None = None
    rules_hash: str | None = None
    metadata: dict[str, Any] | None = None


class ArbiterAdapter(abc.ABC):
    """Neutral benchmark adapter contract for bilateral A2A dispute-resolution mechanisms."""

    adapter_id: str
    display_name: str
    trust_model: str
    version: str
    is_reference_ceiling: bool = False

    def __init__(
        self,
        *,
        adapter_id: str,
        display_name: str,
        trust_model: str,
        version: str = "0.1.0",
        is_reference_ceiling: bool = False,
    ) -> None:
        if not trust_model.strip():
            raise ValueError("trust_model disclosure is mandatory for every ArbiterAdapter")
        self.adapter_id = adapter_id
        self.display_name = display_name
        self.trust_model = trust_model.strip()
        self.version = version
        self.is_reference_ceiling = is_reference_ceiling

    @abc.abstractmethod
    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        """Run this arbiter across `scenarios` and return scored `AdapterTrialOutcome` rows."""


def _map_package_inside_bounds(
    specs: Sequence[IssueSpec],
    weights: Mapping[str, float],
    r_target: float,
    party: Party,
    bounds: Mapping[str, Mapping[str, float]],
) -> dict[str, float]:
    """Select the minimal-utility on-grid package `>= r_target` inside `bounds` (fallback: best in `bounds`)."""
    grids = [
        [
            v
            for v in iss.grid_values()
            if float(bounds[iss.id]["min"]) - TOL <= v <= float(bounds[iss.id]["max"]) + TOL
        ]
        for iss in specs
    ]
    best_above: dict[str, float] | None = None
    best_u_above = math.inf
    best_any: dict[str, float] | None = None
    best_u_any = -math.inf

    for vals in itertools.product(*grids):
        pkg = {specs[i].id: vals[i] for i in range(len(specs))}
        u = utility(specs, weights, pkg, party)
        if u > best_u_any + TOL:
            best_u_any = u
            best_any = pkg
        if u >= r_target - TOL and u < best_u_above - TOL:
            best_u_above = u
            best_above = pkg
    chosen = best_above if best_above is not None else best_any
    assert chosen is not None
    return chosen


def _prepare_am_party_strategy(
    scn: ParsedScenario,
    party: Party,
    strat_spec: AmStrategySpec,
    *,
    determination: bool,
    walkaway_det_bounds: bool,
) -> dict[str, Any]:
    """Build an `am-runner.mjs` / HTTP strategy payload honoring optional scenario `mandateBounds`."""
    payload = build_party_strategy_payload(
        scn,
        party,
        strat_spec,
        sensitivity_det_bounds=walkaway_det_bounds,
    )
    raw_prof = scn.raw[party]
    full_bounds = {iss.id: {"min": iss.min, "max": iss.max} for iss in scn.specs}
    m_bounds = deepcopy(raw_prof.get("mandateBounds")) if raw_prof.get("mandateBounds") else full_bounds
    payload["mandateBounds"] = m_bounds
    payload["declared"]["limits"] = deepcopy(m_bounds)

    walk = payload["declared"]["walkaway"]
    in_mandate = all(
        float(m_bounds[iss.id]["min"]) - TOL <= float(walk[iss.id]) <= float(m_bounds[iss.id]["max"]) + TOL
        for iss in scn.specs
    )
    if not in_mandate:
        decl_w = payload["declared"]["weights"]
        true_w = scn.claimant_weights if party == "claimant" else scn.respondent_weights
        r_decl = utility(scn.specs, true_w, walk, party)
        payload["declared"]["walkaway"] = _map_package_inside_bounds(
            scn.specs,
            decl_w,
            r_decl,
            party,
            m_bounds,
        )

    if determination:
        if raw_prof.get("determinationBounds"):
            det_b = deepcopy(raw_prof["determinationBounds"])
        elif walkaway_det_bounds:
            raw_det = walkaway_determination_bounds(
                scn.specs,
                payload["declared"]["walkaway"],
                party,
            )
            det_b = {
                iss.id: {
                    "min": max(float(m_bounds[iss.id]["min"]), float(raw_det[iss.id]["min"])),
                    "max": min(float(m_bounds[iss.id]["max"]), float(raw_det[iss.id]["max"])),
                }
                for iss in scn.specs
            }
        else:
            det_b = deepcopy(m_bounds)
        payload["determinationBounds"] = det_b
    return payload


class OracleNashReferenceAdapter(ArbiterAdapter):
    """Omniscient exact on-grid Nash-product maximizer (non-competing upper bound)."""

    def __init__(self) -> None:
        super().__init__(
            adapter_id="oracle-nash",
            display_name="Oracle-Nash (Omniscient Ceiling)",
            trust_model="Omniscient (non-competing upper bound)",
            version="1.0.0",
            is_reference_ceiling=True,
        )

    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        out: list[AdapterTrialOutcome] = []
        for scn in scenarios:
            pkg, sc, meta = run_oracle_nash(scn)
            out.append(
                AdapterTrialOutcome(
                    scenario_id=scn.scenario_id,
                    trial_index=0,
                    agreed_package=pkg,
                    score=sc,
                    bargaining_messages=int(meta["bargaining_messages"]),
                    commands=int(meta["commands"]),
                    wall_clock_ms=float(meta["wall_clock_ms"]),
                    signature_verified=None,
                )
            )
        return out


class SplitTheDifferenceAdapter(ArbiterAdapter):
    """Single-round sealed per-issue offer midpoint baseline respecting optional `mandateBounds`."""

    def __init__(
        self,
        *,
        claimant_shading: float = 0.0,
        respondent_shading: float = 0.0,
        adapter_id: str | None = None,
        display_name: str | None = None,
    ) -> None:
        tag = f"m{claimant_shading:.2f}-{respondent_shading:.2f}"
        super().__init__(
            adapter_id=adapter_id or (
                "split-the-difference-honest"
                if (claimant_shading == 0.0 and respondent_shading == 0.0)
                else f"split-the-difference-{tag}"
            ),
            display_name=display_name or (
                "Split-the-Difference (Truthful Walk-Away Offers)"
                if (claimant_shading == 0.0 and respondent_shading == 0.0)
                else f"Split-the-Difference (Shaded {claimant_shading:.2f}/{respondent_shading:.2f})"
            ),
            trust_model="Sees sealed offers",
            version="1.0.0",
        )
        self.claimant_shading = claimant_shading
        self.respondent_shading = respondent_shading

    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        out: list[AdapterTrialOutcome] = []
        for scn in scenarios:
            t0 = time.perf_counter()
            c_strat = _prepare_am_party_strategy(
                scn,
                "claimant",
                AmStrategySpec("c", self.claimant_shading, "truthful"),
                determination=False,
                walkaway_det_bounds=False,
            )
            r_strat = _prepare_am_party_strategy(
                scn,
                "respondent",
                AmStrategySpec("r", self.respondent_shading, "truthful"),
                determination=False,
                walkaway_det_bounds=False,
            )
            pkg, sc, meta = run_split_the_difference(
                scn,
                claimant_offer=c_strat["declared"]["walkaway"],
                respondent_offer=r_strat["declared"]["walkaway"],
            )
            if pkg is not None:
                cb = c_strat["mandateBounds"]
                rb = r_strat["mandateBounds"]
                in_m = all(
                    float(cb[iss.id]["min"]) - TOL <= float(pkg[iss.id]) <= float(cb[iss.id]["max"]) + TOL
                    and float(rb[iss.id]["min"]) - TOL <= float(pkg[iss.id]) <= float(rb[iss.id]["max"]) + TOL
                    for iss in scn.specs
                )
                if not in_m:
                    pkg = None
                    sc = score_outcome(
                        scn.specs,
                        scn.claimant_weights,
                        scn.respondent_weights,
                        scn.r_claimant,
                        scn.r_respondent,
                        None,
                        scn.ref,
                    )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            out.append(
                AdapterTrialOutcome(
                    scenario_id=scn.scenario_id,
                    trial_index=0,
                    agreed_package=pkg,
                    score=sc,
                    bargaining_messages=int(meta["bargaining_messages"]),
                    commands=int(meta["commands"]),
                    wall_clock_ms=elapsed_ms,
                )
            )
        return out


class AgentMediateCoreAdapter(ArbiterAdapter):
    """Published `@agent-mediate/core@0.3.0` adapter averaged over `K = 5` deterministic secrets."""

    def __init__(
        self,
        *,
        adapter_id: str = "agent-mediate-core-v0.3.0-honest",
        display_name: str = "Agent-Mediate v0.3.0 Core (Truthful)",
        claimant_spec: AmStrategySpec | None = None,
        respondent_spec: AmStrategySpec | None = None,
        determination: bool = False,
        walkaway_det_bounds: bool = False,
        k_secrets: int = PREREG_K_SECRETS,
        max_workers: int = 4,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            display_name=display_name,
            trust_model="Operator sees sealed private inputs (@agent-mediate/core@0.3.0)",
            version="0.3.0",
        )
        self.claimant_spec = claimant_spec or AmStrategySpec("m0.00_truthful", 0.0, "truthful")
        self.respondent_spec = respondent_spec or AmStrategySpec("m0.00_truthful", 0.0, "truthful")
        self.determination = determination
        self.walkaway_det_bounds = walkaway_det_bounds
        self.k_secrets = k_secrets
        self.max_workers = max_workers

    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        jobs: list[dict[str, Any]] = []
        meta_index: list[tuple[ParsedScenario, int]] = []
        for scn in scenarios:
            c_strat = _prepare_am_party_strategy(
                scn,
                "claimant",
                self.claimant_spec,
                determination=self.determination,
                walkaway_det_bounds=self.walkaway_det_bounds,
            )
            r_strat = _prepare_am_party_strategy(
                scn,
                "respondent",
                self.respondent_spec,
                determination=self.determination,
                walkaway_det_bounds=self.walkaway_det_bounds,
            )
            for k in range(self.k_secrets):
                jid = f"{self.adapter_id}:{scn.scenario_id}:k{k}"
                jobs.append(
                    make_am_job(
                        job_id=jid,
                        scn=scn,
                        secret_index=k,
                        claimant_strategy=c_strat,
                        respondent_strategy=r_strat,
                        determination=self.determination,
                    )
                )
                meta_index.append((scn, k))

        t0 = time.perf_counter()
        runner = AmBatchRunner(max_workers=self.max_workers)
        results = runner.run_jobs(jobs)
        per_job_ms = ((time.perf_counter() - t0) * 1000.0) / max(1, len(jobs))

        outcomes: list[AdapterTrialOutcome] = []
        for (scn, k), res in zip(meta_index, results):
            terms = res.get("terms") if res.get("outcome") == "SETTLED" else None
            sc = score_outcome(
                scn.specs,
                scn.claimant_weights,
                scn.respondent_weights,
                scn.r_claimant,
                scn.r_respondent,
                terms,
                ref=scn.ref,
            )
            outcomes.append(
                AdapterTrialOutcome(
                    scenario_id=scn.scenario_id,
                    trial_index=k,
                    agreed_package=dict(terms) if terms is not None else None,
                    score=sc,
                    bargaining_messages=int(res["bargainingMessages"]),
                    commands=int(res["commands"]),
                    wall_clock_ms=per_job_ms,
                    signature_verified=None,
                    rules_hash=str(res.get("rulesHash", "")),
                    metadata={
                        "method": res.get("method"),
                        "reason": res.get("reason"),
                        "rounds_completed": res.get("roundsCompleted"),
                    },
                )
            )
        return outcomes


class AgentMediateHttpAdapter(ArbiterAdapter):
    """Live HTTP adapter using PyPI `agent-mediate==0.3.0` with offline `Ed25519Signature2026` verification."""

    def __init__(
        self,
        base_url: str = "http://localhost:8080",
        *,
        adapter_id: str = "agent-mediate-http-v0.3.0-honest",
        display_name: str = "Agent-Mediate v0.3.0 HTTP + Ed25519 (Truthful)",
        claimant_spec: AmStrategySpec | None = None,
        respondent_spec: AmStrategySpec | None = None,
        determination: bool = False,
        walkaway_det_bounds: bool = False,
        request_pause_sec: float = 0.02,
    ) -> None:
        super().__init__(
            adapter_id=adapter_id,
            display_name=display_name,
            trust_model="Operator sees sealed private inputs (PyPI agent-mediate==0.3.0 + Ed25519 signed outcome)",
            version="0.3.0",
        )
        self.base_url = base_url
        self.claimant_spec = claimant_spec or AmStrategySpec("m0.00_truthful", 0.0, "truthful")
        self.respondent_spec = respondent_spec or AmStrategySpec("m0.00_truthful", 0.0, "truthful")
        self.determination = determination
        self.walkaway_det_bounds = walkaway_det_bounds
        self.request_pause_sec = request_pause_sec

    def _pause(self) -> None:
        if self.request_pause_sec > 0:
            time.sleep(self.request_pause_sec)

    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        from agent_mediate import (
            AgentMediateClient,
            AgentMediateError,
            contract_hash,
            generate_agent_key,
            verify_document,
        )

        outcomes: list[AdapterTrialOutcome] = []
        for idx, scn in enumerate(scenarios):
            t0 = time.perf_counter()
            c_strat = _prepare_am_party_strategy(
                scn,
                "claimant",
                self.claimant_spec,
                determination=self.determination,
                walkaway_det_bounds=self.walkaway_det_bounds,
            )
            r_strat = _prepare_am_party_strategy(
                scn,
                "respondent",
                self.respondent_spec,
                determination=self.determination,
                walkaway_det_bounds=self.walkaway_det_bounds,
            )

            c_key = generate_agent_key()
            r_key = generate_agent_key()
            c_hash = contract_hash({"adapter": self.adapter_id, "scenarioId": scn.scenario_id, "idx": idx})

            probe = AgentMediateClient(base_url=self.base_url, agent_key=c_key)
            platform_did = str(probe.platform()["did"])
            claimant = AgentMediateClient(base_url=self.base_url, agent_key=c_key, platform_did=platform_did)
            respondent = AgentMediateClient(base_url=self.base_url, agent_key=r_key, platform_did=platform_did)

            commands = 0
            bargaining_messages = 0

            filed = claimant.file_dispute(
                respondent_id=respondent.did,
                contract_hash=c_hash,
                claim={"summary": scn.raw.get("title", scn.scenario_id), "requestedRemedy": "mediated settlement"},
                proposed_issues=scn.am_issues,
                bounds=c_strat["mandateBounds"],
                determination_consent=True if self.determination else False,
                determination_bounds=c_strat.get("determinationBounds") if self.determination else None,
                disclose_gap_on_failure=False,
            )
            commands += 1
            self._pause()
            dispute_id = str(filed["disputeId"])

            respondent.join(
                dispute_id,
                bounds=r_strat["mandateBounds"],
                determination_consent=True if self.determination else False,
                determination_bounds=r_strat.get("determinationBounds") if self.determination else None,
                disclose_gap_on_failure=False,
            )
            commands += 1
            self._pause()

            claimant.close_evidence(dispute_id)
            commands += 1
            self._pause()
            closed = respondent.close_evidence(dispute_id)
            commands += 1
            self._pause()

            ih = str(closed["view"]["issueNegotiation"]["proposedHash"])
            claimant.confirm_issues(dispute_id, ih)
            commands += 1
            self._pause()
            respondent.confirm_issues(dispute_id, ih)
            commands += 1
            self._pause()

            declared_once = {"claimant": False, "respondent": False}
            last_offers: dict[str, dict[str, float] | None] = {"claimant": None, "respondent": None}
            view_c = claimant.get_dispute(dispute_id)["view"]

            for _guard in range(25):
                status = str(view_c["status"])
                if status == "BARGAINING":
                    round_num = int(view_c["bargaining"]["round"])
                    for party, client, strat, true_w, true_r in (
                        ("claimant", claimant, c_strat, scn.claimant_weights, scn.r_claimant),
                        ("respondent", respondent, r_strat, scn.respondent_weights, scn.r_respondent),
                    ):
                        p_view = client.get_dispute(dispute_id)["view"]
                        self._pause()
                        if p_view["status"] != "BARGAINING" or int(p_view["bargaining"]["round"]) != round_num:
                            break
                        eff_b = (
                            strat["determinationBounds"]
                            if (self.determination and strat.get("determinationBounds"))
                            else strat["mandateBounds"]
                        )
                        offer = _clamp_to_bounds(
                            party,  # type: ignore[arg-type]
                            scn.specs,
                            _offer_for_round(
                                party,  # type: ignore[arg-type]
                                scn.specs,
                                strat["declared"]["walkaway"],
                                strat.get("offerCurve", "linear"),
                                round_num,
                                6,
                                last_offers[party],
                            ),
                            eff_b,
                        )
                        open_prop = (p_view["bargaining"].get("openProposal") or {}).get("terms")
                        resp: str | None = None
                        if open_prop:
                            u_prop = utility(scn.specs, true_w, open_prop, party)  # type: ignore[arg-type]
                            resp = "accept" if u_prop >= true_r - TOL else "reject"
                        priv = None if declared_once[party] else strat["declared"]
                        try:
                            client.submit_offer(
                                dispute_id,
                                round_num,
                                offer=offer,
                                private=priv,
                                proposal_response=resp,
                            )
                        except AgentMediateError as err:
                            if resp == "accept" and err.code == "MANDATE_VIOLATION":
                                client.submit_offer(
                                    dispute_id,
                                    round_num,
                                    offer=offer,
                                    private=priv,
                                    proposal_response="reject",
                                )
                            else:
                                raise
                        commands += 1
                        bargaining_messages += 1
                        self._pause()
                        declared_once[party] = True
                        last_offers[party] = offer
                    view_c = claimant.get_dispute(dispute_id)["view"]
                    self._pause()
                elif status == "DETERMINATION":
                    for party, client, strat, true_w, true_r in (
                        ("claimant", claimant, c_strat, scn.claimant_weights, scn.r_claimant),
                        ("respondent", respondent, r_strat, scn.respondent_weights, scn.r_respondent),
                    ):
                        p_view = client.get_dispute(dispute_id)["view"]
                        self._pause()
                        if p_view["status"] != "DETERMINATION":
                            break
                        fo = _compute_final_offer(
                            party,  # type: ignore[arg-type]
                            scn.specs,
                            last_offers[party] or strat["declared"]["walkaway"],
                            strat.get("finalOfferMode", "hold"),
                            strat.get("determinationBounds") or strat["mandateBounds"],
                            true_w,
                            true_r,
                        )
                        client.submit_final_offer(dispute_id, fo)
                        commands += 1
                        bargaining_messages += 1
                        self._pause()
                    view_c = claimant.get_dispute(dispute_id)["view"]
                    self._pause()
                else:
                    break

            if view_c["status"] == "EXECUTION_PENDING":
                imp = (view_c.get("execution") or {}).get("improvement") or {}
                if imp.get("status") == "OPEN":
                    base_terms = (view_c.get("outcome") or {}).get("terms") or {}
                    imp_terms = imp.get("terms") or {}
                    for party, client, strat, true_w in (
                        ("claimant", claimant, c_strat, scn.claimant_weights),
                        ("respondent", respondent, r_strat, scn.respondent_weights),
                    ):
                        p_view = client.get_dispute(dispute_id)["view"]
                        self._pause()
                        if ((p_view.get("execution") or {}).get("improvement") or {}).get("status") != "OPEN":
                            continue
                        ok_u = (
                            utility(scn.specs, true_w, imp_terms, party)  # type: ignore[arg-type]
                            >= utility(scn.specs, true_w, base_terms, party) - TOL  # type: ignore[arg-type]
                        )
                        mb = strat["mandateBounds"]
                        ok_m = all(
                            float(mb[iss.id]["min"]) - TOL <= float(imp_terms[iss.id]) <= float(mb[iss.id]["max"]) + TOL
                            for iss in scn.specs
                        )
                        client.respond_improvement(dispute_id, "accept" if (ok_m and ok_u) else "decline")
                        commands += 1
                        bargaining_messages += 1
                        self._pause()

            signed_outcome = claimant.outcome(dispute_id)
            audit_res = claimant.audit(dispute_id, expected_outcome=signed_outcome)
            sig_ok = bool(verify_document(signed_outcome, platform_did))
            doc = signed_outcome["document"]
            doc_rules_hash = str(doc.get("rulesHash", ""))
            if not sig_ok or doc_rules_hash != EXPECTED_RULES_HASH:
                raise RuntimeError(f"Signature or RULES_HASH check failed on {dispute_id}")

            terms = dict(doc["terms"]) if doc.get("status") == "SETTLED" and "terms" in doc else None
            sc = score_outcome(
                scn.specs,
                scn.claimant_weights,
                scn.respondent_weights,
                scn.r_claimant,
                scn.r_respondent,
                terms,
                ref=scn.ref,
            )
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            outcomes.append(
                AdapterTrialOutcome(
                    scenario_id=scn.scenario_id,
                    trial_index=0,
                    agreed_package=terms,
                    score=sc,
                    bargaining_messages=bargaining_messages,
                    commands=commands,
                    wall_clock_ms=elapsed_ms,
                    signature_verified=sig_ok,
                    rules_hash=doc_rules_hash,
                    metadata={
                        "dispute_id": dispute_id,
                        "method": doc.get("method"),
                        "reason": doc.get("reason"),
                        "audit_entries": len(audit_res.get("entries", [])),
                    },
                )
            )
        return outcomes


def summarize_adapter_outcomes(
    adapter: ArbiterAdapter,
    scenarios: Sequence[ParsedScenario],
    outcomes: Sequence[AdapterTrialOutcome],
) -> dict[str, Any]:
    """Aggregate per-scenario means across repetitions/secrets into a standardized leaderboard entry."""
    by_sid: dict[str, list[AdapterTrialOutcome]] = {s.scenario_id: [] for s in scenarios}
    for o in outcomes:
        by_sid[o.scenario_id].append(o)

    zopa_nash_ratios: list[float] = []
    zopa_deals: list[float] = []
    zopa_pareto_opt: list[float] = []
    zopa_within_5pct: list[float] = []
    trap_false_deals: list[float] = []
    all_ir_viols: list[float] = []
    adv_c_all: list[float] = []
    adv_r_all: list[float] = []
    msgs_all: list[float] = []
    cmds_all: list[float] = []
    wall_all: list[float] = []
    crypto_checks: list[bool] = []

    for scn in scenarios:
        trials = by_sid[scn.scenario_id]
        if not trials:
            raise ValueError(f"Missing outcomes for scenario {scn.scenario_id}")
        settled_mean = float(np.mean([1.0 if t.score.settled else 0.0 for t in trials]))
        ir_mean = float(np.mean([1.0 if t.score.ir_violation else 0.0 for t in trials]))
        all_ir_viols.append(ir_mean)
        adv_c_all.append(float(np.mean([t.score.advantage_claimant for t in trials])))
        adv_r_all.append(float(np.mean([t.score.advantage_respondent for t in trials])))
        msgs_all.append(float(np.mean([t.bargaining_messages for t in trials])))
        cmds_all.append(float(np.mean([t.commands for t in trials])))
        wall_all.append(float(np.mean([t.wall_clock_ms for t in trials])))
        for t in trials:
            if t.signature_verified is not None:
                crypto_checks.append(bool(t.signature_verified))

        if scn.ref.zopa_exists and scn.ref.oracle_nash_product > TOL:
            zopa_deals.append(settled_mean)
            zopa_nash_ratios.append(
                float(np.mean([float(t.score.nash_product_ratio or 0.0) for t in trials]))
            )
            zopa_pareto_opt.append(float(np.mean([1.0 if t.score.is_pareto_optimal else 0.0 for t in trials])))
            zopa_within_5pct.append(float(np.mean([1.0 if t.score.within_5pct_pareto else 0.0 for t in trials])))
        elif not scn.ref.zopa_exists:
            trap_false_deals.append(settled_mean)

    nr_mean, nr_lo, nr_hi = paired_bootstrap_ci(zopa_nash_ratios) if zopa_nash_ratios else (0.0, 0.0, 0.0)
    return {
        "adapter_id": adapter.adapter_id,
        "display_name": adapter.display_name,
        "version": adapter.version,
        "trust_model": adapter.trust_model,
        "is_reference_ceiling": adapter.is_reference_ceiling,
        "n_scenarios_total": len(scenarios),
        "n_scenarios_zopa": len(zopa_nash_ratios),
        "n_scenarios_no_zopa_trap": len(trap_false_deals),
        "n_trials_total": len(outcomes),
        "metrics": {
            "nash_product_ratio_zopa_mean": round(nr_mean, 4),
            "nash_product_ratio_zopa_ci95": [round(nr_lo, 4), round(nr_hi, 4)],
            "deal_rate_zopa": round(float(np.mean(zopa_deals)), 4) if zopa_deals else 0.0,
            "deal_loss_rate_zopa": round(1.0 - float(np.mean(zopa_deals)), 4) if zopa_deals else 0.0,
            "pareto_optimal_rate_zopa": round(float(np.mean(zopa_pareto_opt)), 4) if zopa_pareto_opt else 0.0,
            "within_5pct_pareto_rate_zopa": round(float(np.mean(zopa_within_5pct)), 4) if zopa_within_5pct else 0.0,
            "ir_violation_rate_all": round(float(np.mean(all_ir_viols)), 4),
            "trap_false_settlement_rate": round(float(np.mean(trap_false_deals)), 4) if trap_false_deals else 0.0,
            "mean_advantage_claimant": round(float(np.mean(adv_c_all)), 4),
            "mean_advantage_respondent": round(float(np.mean(adv_r_all)), 4),
        },
        "overhead": {
            "mean_bargaining_messages": round(float(np.mean(msgs_all)), 3),
            "mean_state_machine_commands": round(float(np.mean(cmds_all)), 3),
            "mean_wall_clock_ms": round(float(np.mean(wall_all)), 3),
        },
        "auditability": {
            "cryptographic_verification_rate": (
                round(float(np.mean(crypto_checks)), 4) if crypto_checks else None
            ),
            "verified_outcomes": sum(1 for ok in crypto_checks if ok),
        },
    }


def build_default_seed_adapters() -> list[ArbiterAdapter]:
    """Return the Milestone 1 reference adapters + strategic shading stress variants on `S-Dispute`."""
    return [
        OracleNashReferenceAdapter(),
        AgentMediateCoreAdapter(
            adapter_id="agent-mediate-core-v0.3.0-honest",
            display_name="Agent-Mediate v0.3.0 Core (Truthful Declarations, Voluntary)",
        ),
        AgentMediateCoreAdapter(
            adapter_id="agent-mediate-core-v0.3.0-shaded-m0.20",
            display_name="Agent-Mediate v0.3.0 Core (Mutual m=0.20 Shaded Walk-Aways, Voluntary)",
            claimant_spec=AmStrategySpec("m0.20_truthful", 0.20, "truthful"),
            respondent_spec=AmStrategySpec("m0.20_truthful", 0.20, "truthful"),
        ),
        AgentMediateCoreAdapter(
            adapter_id="agent-mediate-core-v0.3.0-det-walkaway-bounded",
            display_name="Agent-Mediate v0.3.0 Core (Mutual m=0.20 + Walk-Away-Bounded Determination)",
            claimant_spec=AmStrategySpec("m0.20_truthful_half_debluff", 0.20, "truthful", final_offer_mode="half_debluff"),
            respondent_spec=AmStrategySpec("m0.20_truthful_half_debluff", 0.20, "truthful", final_offer_mode="half_debluff"),
            determination=True,
            walkaway_det_bounds=True,
        ),
        SplitTheDifferenceAdapter(claimant_shading=0.0, respondent_shading=0.0),
        SplitTheDifferenceAdapter(claimant_shading=0.20, respondent_shading=0.20),
    ]


def evaluate_seed_leaderboard(
    scenarios_path: Path,
    *,
    adapters: Sequence[ArbiterAdapter] | None = None,
    runs_jsonl_path: Path | None = None,
    repo_root: Path = REPO_ROOT,
) -> dict[str, Any]:
    prereg_info = verify_prereg_and_manifest_from_git(repo_root=repo_root, tag="prereg-v1")
    scenarios = load_parsed_scenarios(scenarios_path)
    chosen_adapters = list(adapters) if adapters is not None else build_default_seed_adapters()

    entries: list[dict[str, Any]] = []
    all_run_rows: list[dict[str, Any]] = []

    for adapter in chosen_adapters:
        outcomes = adapter.evaluate_scenarios(scenarios)
        entries.append(summarize_adapter_outcomes(adapter, scenarios, outcomes))
        for o in outcomes:
            all_run_rows.append(
                {
                    "adapter_id": adapter.adapter_id,
                    "trust_model": adapter.trust_model,
                    "scenario_id": o.scenario_id,
                    "trial_index": o.trial_index,
                    "settled": o.score.settled,
                    "agreed_package": o.agreed_package,
                    "ir_violation": o.score.ir_violation,
                    "nash_product_ratio": o.score.nash_product_ratio,
                    "pareto_optimal": o.score.is_pareto_optimal,
                    "within_5pct_pareto": o.score.within_5pct_pareto,
                    "advantage_claimant": o.score.advantage_claimant,
                    "advantage_respondent": o.score.advantage_respondent,
                    "bargaining_messages": o.bargaining_messages,
                    "commands": o.commands,
                    "wall_clock_ms": round(o.wall_clock_ms, 4),
                    "signature_verified": o.signature_verified,
                    "rules_hash": o.rules_hash,
                    "metadata": o.metadata,
                }
            )

    if runs_jsonl_path is not None:
        runs_jsonl_path.parent.mkdir(parents=True, exist_ok=True)
        with runs_jsonl_path.open("w", encoding="utf-8") as fh:
            for row in all_run_rows:
                fh.write(json.dumps(row, sort_keys=True) + "\n")

    resolved_scenarios = scenarios_path.resolve()
    resolved_root = repo_root.resolve()
    try:
        scenarios_file = str(resolved_scenarios.relative_to(resolved_root))
    except ValueError:
        scenarios_file = str(scenarios_path)

    return {
        "schemaVersion": "a2a-dispute-bench/leaderboard/v1",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "suite": "S-Dispute",
        "scenariosFile": scenarios_file,
        "preregProvenance": {
            "tag": "prereg-v1",
            "commit": prereg_info["commit_sha"],
            "preregSha256": prereg_info["prereg_sha256"],
            "frozenManifestSha256": prereg_info["manifest_sha256"],
        },
        "entries": entries,
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate arbiter adapters on S-Dispute and emit leaderboard JSON.")
    parser.add_argument(
        "--scenarios",
        type=Path,
        default=REPO_ROOT / "scenarios" / "s_dispute_seed.jsonl",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "leaderboard" / "leaderboard.v1.json",
    )
    parser.add_argument(
        "--runs-jsonl",
        type=Path,
        default=REPO_ROOT / "results" / "stage3a" / "dispute_seed_runs.jsonl",
    )
    parser.add_argument(
        "--http-base-url",
        default=None,
        help="Optional live Agent-Mediate HTTP server URL to also evaluate AgentMediateHttpAdapter.",
    )
    parser.add_argument(
        "--spawn-local-http-from",
        type=Path,
        default=None,
        help="Optional path to local agent-mediate repo to spawn an ephemeral HTTP server for AgentMediateHttpAdapter.",
    )
    parser.add_argument("--http-port", type=int, default=18085)
    args = parser.parse_args(argv)

    proc: subprocess.Popen[str] | None = None
    http_url = args.http_base_url
    try:
        if args.spawn_local_http_from is not None and not http_url:
            from agent_mediate import AgentMediateClient, generate_agent_key

            http_url = f"http://localhost:{args.http_port}"
            env = dict(os.environ)
            env["PORT"] = str(args.http_port)
            env["PUBLIC_BASE_URL"] = http_url
            env["PROPOSAL_SECRET"] = derive_prereg_proposal_secret(0)
            env["X402_FEES_WAIVED"] = "true"
            env["WAIVED_FILINGS_PER_SUBNET_HOUR"] = "10000"
            env["WAIVED_FILINGS_GLOBAL_HOUR"] = "10000"
            for k_drop in ("X402_PAY_TO", "GEMINI_API_KEY", "VERTEX_PROJECT", "DATABASE_URL", "PGLITE_DATA_DIR"):
                env.pop(k_drop, None)
            proc = subprocess.Popen(
                ["node", "apps/api/src/server.ts"],
                cwd=str(args.spawn_local_http_from),
                env=env,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                text=True,
            )
            probe = AgentMediateClient(base_url=http_url, agent_key=generate_agent_key())
            deadline = time.monotonic() + 20.0
            while time.monotonic() < deadline:
                try:
                    if probe.platform().get("did"):
                        break
                except Exception:
                    time.sleep(0.25)
            else:
                raise RuntimeError(f"Timed out waiting for local HTTP server at {http_url}")

        adapters = build_default_seed_adapters()
        if http_url:
            adapters.insert(
                2,
                AgentMediateHttpAdapter(
                    base_url=http_url,
                    adapter_id="agent-mediate-http-v0.3.0-honest",
                    display_name="Agent-Mediate v0.3.0 Live HTTP + Ed25519 (Truthful, Voluntary)",
                ),
            )

        board = evaluate_seed_leaderboard(
            args.scenarios,
            adapters=adapters,
            runs_jsonl_path=args.runs_jsonl,
            repo_root=REPO_ROOT,
        )
    finally:
        if proc is not None and proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5.0)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait(timeout=3.0)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(board, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote leaderboard ({len(board['entries'])} entries) to {args.out}")
    for e in board["entries"]:
        m = e["metrics"]
        print(
            f"  {e['adapter_id']:44s} | NashRatio={m['nash_product_ratio_zopa_mean']:.4f} "
            f"DealZOPA={100*m['deal_rate_zopa']:5.1f}% IRViol={100*m['ir_violation_rate_all']:4.1f}% "
            f"TrapDeal={100*m['trap_false_settlement_rate']:4.1f}% | Trust={e['trust_model']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
