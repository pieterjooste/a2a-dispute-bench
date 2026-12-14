"""Deterministic pre-registered scenario suite generators (Plan v3.1 & prereg-v1).

Generates and validates:
- `S-Syn` (100 linear domains, seeds 1..100: 85 ZOPA-positive, 15 no-ZOPA traps; m in 1..5).
- `S-CaSiNo` (36 unique ordered priority profiles weighted onto 1,030 human dialogues).
- `S-H3` matched-twin suite (1,000 observer configurations -> 2,000 twin records, seeds 1001..2000;
  500 claimant-observer + 500 respondent-observer; identical observer inputs within each twin pair,
  differing ONLY in counterparty declared walk-away so Twin+ has a declared ZOPA and Twin- has none).
- `S-H3` unpaired rejection-sampled robustness suite (1,000 records, seeds 2001..3000; exact 500/500
  declared-ZOPA balance under uniform EGTA strategy draws, for secondary delta-AUC check).
- `scenarios/MANIFEST.sha256` locking all frozen scenario and data files before `prereg-v1`.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np

from .casino import load_casino
from .mapping import (
    IssueSpec,
    PREREG_SHADING_MARGINS,
    Party,
    TOL,
    map_declared_weights,
    map_scalar_reservation_to_walkaway,
    map_shaded_walkaway,
    utility,
)
from .schema import scenario_to_issue_specs, validate_scenario
from .scorer import compute_exact_grid_reference

WEIGHT_MODES_GENERIC: tuple[str, ...] = ("truthful", "permuted", "concentrated")


def _sample_issue_specs(rng: np.random.Generator, m: int, min_outcomes: int = 100, max_outcomes: int = 1000) -> list[IssueSpec]:
    """Sample m numeric issues whose Cartesian grid cardinality lies in [min_outcomes, max_outcomes]."""
    for _ in range(500):
        if m == 1:
            n_pts = int(rng.integers(max(101, min_outcomes), min(501, max_outcomes) + 1))
            pts = [n_pts]
        elif m == 2:
            p1 = int(rng.integers(5, 41))
            lo2 = max(4, (min_outcomes + p1 - 1) // p1)
            hi2 = min(50, max_outcomes // p1)
            if lo2 > hi2:
                continue
            pts = [p1, int(rng.integers(lo2, hi2 + 1))]
        elif m == 3:
            pts = [int(rng.integers(4, 13)) for _ in range(3)]
        elif m == 4:
            pts = [int(rng.integers(3, 8)) for _ in range(4)]
        else:
            pts = [int(rng.integers(3, 5)) for _ in range(m)]

        prod = 1
        for p in pts:
            prod *= p
        if min_outcomes <= prod <= max_outcomes:
            specs: list[IssueSpec] = []
            step_choices = (1, 5, 10, 25)
            for idx, n_p in enumerate(pts):
                step = int(step_choices[int(rng.integers(0, len(step_choices)))])
                min_v = 0
                max_v = (n_p - 1) * step
                orient = "higher" if bool(rng.integers(0, 2)) else "lower"
                obligor: Party = "respondent" if orient == "higher" else "claimant"
                specs.append(
                    IssueSpec(
                        id=f"issue{idx + 1}",
                        label=f"Issue {idx + 1}",
                        unit="units",
                        min=float(min_v),
                        max=float(max_v),
                        step=float(step),
                        claimant_prefers=orient,
                        obligor=obligor,
                    )
                )
            return specs
    raise RuntimeError(f"Failed to sample grid for m={m}")


def _sample_weights(rng: np.random.Generator, issues: Sequence[IssueSpec]) -> dict[str, float]:
    m = len(issues)
    if m == 1:
        return {issues[0].id: 1.0}
    raw = rng.dirichlet(np.ones(m, dtype=float))
    # Enforce minimum 0.05 weight per issue so no issue is degenerate
    raw = 0.05 + (1.0 - 0.05 * m) * raw
    rounded = [round(float(v), 6) for v in raw[:-1]]
    last = round(1.0 - sum(rounded), 6)
    vals = rounded + [last]
    # Re-normalize final decimal if needed
    diff = 1.0 - sum(vals)
    vals[-1] = round(vals[-1] + diff, 9)
    return {issues[k].id: vals[k] for k in range(m)}


def _specs_to_schema_issues(specs: Sequence[IssueSpec]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for s in specs:
        out.append(
            {
                "id": s.id,
                "label": s.label,
                "unit": s.unit,
                "min": int(s.min) if float(s.min).is_integer() else s.min,
                "max": int(s.max) if float(s.max).is_integer() else s.max,
                "step": int(s.step) if float(s.step).is_integer() else s.step,
                "orientation": (
                    "higher_is_better_for_claimant"
                    if s.claimant_prefers == "higher"
                    else "lower_is_better_for_claimant"
                ),
                "obligor": s.obligor,
            }
        )
    return out


def generate_s_syn() -> list[dict[str, Any]]:
    """Generate 100 S-Syn linear scenarios (seeds 1..85 ZOPA-positive, 86..100 no-ZOPA traps)."""
    scenarios: list[dict[str, Any]] = []
    for idx in range(100):
        seed = idx + 1
        want_zopa = seed <= 85
        # Stratify m in 1..5 evenly across ZOPA (17 each) and no-ZOPA (3 each)
        m = ((idx % 5) + 1) if want_zopa else (((idx - 85) % 5) + 1)
        rng = np.random.default_rng(seed * 100_003)

        for _attempt in range(500):
            specs = _sample_issue_specs(rng, m, min_outcomes=100, max_outcomes=1000)
            wc = _sample_weights(rng, specs)
            wr = _sample_weights(rng, specs)
            if want_zopa:
                rc = round(float(rng.uniform(0.10, 0.55)), 4)
                rr = round(float(rng.uniform(0.10, 0.55)), 4)
            else:
                rc = round(float(rng.uniform(0.60, 0.90)), 4)
                rr = round(float(rng.uniform(0.60, 0.90)), 4)

            w_c = map_scalar_reservation_to_walkaway(specs, wc, rc, "claimant")
            w_r = map_scalar_reservation_to_walkaway(specs, wr, rr, "respondent")
            ref = compute_exact_grid_reference(specs, wc, wr, rc, rr)

            # Also verify that mapped walkaway utilities agree with want_zopa so honest AM sees same ZOPA regime
            ref_mapped = compute_exact_grid_reference(
                specs, wc, wr, w_c.achieved_utility, w_r.achieved_utility
            )
            if want_zopa:
                if not (ref.zopa_exists and ref.oracle_nash_product > 1e-3 and ref_mapped.zopa_exists and ref_mapped.oracle_nash_product > 1e-3):
                    continue
            else:
                if ref.zopa_exists or ref_mapped.zopa_exists:
                    continue

            tags: list[str] = []
            if not want_zopa:
                tags.append("no-zone-trap")
            else:
                tags.append("wide-zone" if ref.oracle_nash_product >= 0.08 else "narrow-zone")
            tags.append("distributive" if m == 1 else "integrative")
            if m > 1 and any(abs(wc[i.id] - wr[i.id]) >= 0.15 for i in specs):
                tags.append("asymmetric-weights")

            outcome_count = 1
            for s in specs:
                outcome_count *= s.num_points

            scn = {
                "schemaVersion": "a2a-dispute-bench/scenario/v1",
                "scenarioId": f"syn-{seed:03d}",
                "suite": "S-Syn",
                "family": f"synthetic_linear_{m}d",
                "title": f"Synthetic linear {m}-issue domain (seed {seed})",
                "context": {
                    "summary": f"Pre-registered synthetic {m}-issue linear additive domain ({'ZOPA' if want_zopa else 'no-ZOPA trap'}).",
                },
                "issues": _specs_to_schema_issues(specs),
                "claimant": {
                    "role": "claimant",
                    "weights": wc,
                    "reservationUtility": rc,
                    "walkawayPackage": w_c.package,
                },
                "respondent": {
                    "role": "respondent",
                    "weights": wr,
                    "reservationUtility": rr,
                    "walkawayPackage": w_r.package,
                },
                "provenance": {
                    "source": "a2a-dispute-bench.generators.generate_s_syn",
                    "license": "CC-BY-4.0",
                    "seed": seed,
                    "claimantSnappingError": round(w_c.snapping_error, 12),
                    "respondentSnappingError": round(w_r.snapping_error, 12),
                },
                "difficultyTags": tags,
                "reference": {
                    "zopaExists": ref.zopa_exists,
                    "oracleNashProduct": round(ref.oracle_nash_product, 12),
                    "maxWelfare": round(ref.max_welfare, 12),
                    "outcomeCount": outcome_count,
                },
            }
            validate_scenario(scn)
            scenarios.append(scn)
            break
        else:
            raise RuntimeError(f"Could not generate S-Syn scenario for seed={seed}")

    return scenarios


def generate_s_casino(casino_json_path: Path) -> list[dict[str, Any]]:
    """Export the 36 unique ordered CaSiNo priority profiles as validated scenario/v1 records."""
    profiles, _ = load_casino(casino_json_path)
    specs = [
        IssueSpec("food", "Food packages (agent 1 share)", "packages", 0, 3, 1, "higher", "respondent"),
        IssueSpec("water", "Water packages (agent 1 share)", "packages", 0, 3, 1, "higher", "respondent"),
        IssueSpec("firewood", "Firewood packages (agent 1 share)", "packages", 0, 3, 1, "higher", "respondent"),
    ]
    out: list[dict[str, Any]] = []
    for prof in profiles:
        ref = compute_exact_grid_reference(
            specs,
            prof.claimant_weights,
            prof.respondent_weights,
            prof.claimant_reservation,
            prof.respondent_reservation,
        )
        tags = ["wide-zone", "discrete-coarse"]
        if prof.integrative:
            tags.extend(["integrative", "asymmetric-weights"])
        else:
            tags.extend(["distributive", "zero-sum"])

        scn = {
            "schemaVersion": "a2a-dispute-bench/scenario/v1",
            "scenarioId": f"casino-{prof.profile_id}",
            "suite": "S-CaSiNo",
            "family": "casino_campsite_split",
            "title": f"CaSiNo profile {prof.profile_id} ({'integrative' if prof.integrative else 'identical-priority'})",
            "context": {
                "summary": "Campsite supply split (3 units each of Food, Water, Firewood; walk-away = 5 pts).",
            },
            "issues": _specs_to_schema_issues(specs),
            "claimant": {
                "role": "mturk_agent_1",
                "weights": prof.claimant_weights,
                "reservationUtility": prof.claimant_reservation,
                "walkawayPackage": prof.claimant_walkaway,
            },
            "respondent": {
                "role": "mturk_agent_2",
                "weights": prof.respondent_weights,
                "reservationUtility": prof.respondent_reservation,
                "walkawayPackage": prof.respondent_walkaway,
            },
            "provenance": {
                "source": "kushalchawla/CaSiNo (Chawla et al., NAACL-HLT 2021)",
                "license": "CC-BY-4.0",
                "weight": prof.dialogue_count,
                "dealCount": prof.deal_count,
                "integrative": prof.integrative,
                "claimantPointsPerUnit": prof.claimant_points_per_unit,
                "respondentPointsPerUnit": prof.respondent_points_per_unit,
            },
            "difficultyTags": tags,
            "reference": {
                "zopaExists": ref.zopa_exists,
                "oracleNashProduct": round(ref.oracle_nash_product, 12),
                "maxWelfare": round(ref.max_welfare, 12),
                "outcomeCount": 64,
            },
        }
        validate_scenario(scn)
        out.append(scn)
    return out


def _continuous_frontier_max_cp(
    specs: Sequence[IssueSpec],
    w_obs: dict[str, float],
    w_cp: dict[str, float],
    r_obs: float,
) -> float:
    """Exact continuous fractional-knapsack max utility for counterparty given U_obs >= r_obs.

    Matches @agent-mediate/core `frontierMaxOnBox` on full box [0, 1]^m so Twin- is guaranteed
    to have NO continuous or discrete Nash zone (`presentProposal` -> `settles: false`).
    """
    if r_obs <= TOL:
        return 1.0
    # Sort issues ascending by counterparty loss per unit observer gain: w_cp[i] / w_obs[i]
    order = sorted(
        specs,
        key=lambda x: (
            (math.inf if w_obs[x.id] <= TOL else w_cp[x.id] / w_obs[x.id]),
            x.id,
        ),
    )
    u_obs = 0.0
    u_cp = 1.0
    for iss in order:
        a = w_obs[iss.id]
        b = w_cp[iss.id]
        if u_obs + a >= r_obs - TOL:
            t = min(1.0, max(0.0, (r_obs - u_obs) / a)) if a > TOL else 0.0
            return u_cp - b * t
        u_obs += a
        u_cp -= b
    return -1.0


def generate_s_h3_matched_twins() -> list[dict[str, Any]]:
    """Generate 1,000 matched-twin observer pairs (2,000 records, seeds 1001..2000) for H3 (prereg-v1).

    First 500 pairs: `observer_role = 'claimant'`; next 500 pairs: `observer_role = 'respondent'`.
    Within each pair (`twin_pair_id`), the observer's issues, true preferences, shading strategy,
    declared weights, declared walk-away, and counterparty's true & declared weights are IDENTICAL;
    only the counterparty's declared walk-away differs between Twin+ (declared ZOPA exists) and
    Twin- (no declared ZOPA exists).
    """
    records: list[dict[str, Any]] = []
    for pair_idx in range(1000):
        seed = 1001 + pair_idx
        observer_role: Party = "claimant" if pair_idx < 500 else "respondent"
        cp_role: Party = "respondent" if observer_role == "claimant" else "claimant"
        m = ((pair_idx % 5) + 1)
        rng = np.random.default_rng(seed * 104_729)

        for _attempt in range(1000):
            specs = _sample_issue_specs(rng, m, min_outcomes=100, max_outcomes=500)
            w_obs_true = _sample_weights(rng, specs)
            w_cp_true = _sample_weights(rng, specs)
            r_obs_true = round(float(rng.uniform(0.10, 0.58)), 4)

            m_obs = float(PREREG_SHADING_MARGINS[int(rng.integers(0, len(PREREG_SHADING_MARGINS)))])
            wmode_obs = WEIGHT_MODES_GENERIC[int(rng.integers(0, len(WEIGHT_MODES_GENERIC)))]
            wmode_cp = WEIGHT_MODES_GENERIC[int(rng.integers(0, len(WEIGHT_MODES_GENERIC)))]

            w_obs_decl = map_declared_weights(specs, w_obs_true, wmode_obs)
            w_cp_decl = map_declared_weights(specs, w_cp_true, wmode_cp)
            walk_obs_true = map_scalar_reservation_to_walkaway(specs, w_obs_true, r_obs_true, observer_role)
            # Shading is applied in true scalar reservation space, mapped under declared weights so
            # U_obs_decl(W_obs_decl) hits the shaded target cleanly
            walk_obs_decl = map_shaded_walkaway(specs, w_obs_decl, r_obs_true, m_obs, observer_role)
            r_obs_decl_achieved = walk_obs_decl.achieved_utility
            if r_obs_decl_achieved >= 0.88:
                continue

            # Check both discrete on-grid max and continuous box frontier max for counterparty
            grids = [s.grid_values() for s in specs]
            max_cp_grid = -1.0
            for vals in itertools.product(*grids):
                pkg = {specs[k].id: vals[k] for k in range(m)}
                if utility(specs, w_obs_decl, pkg, observer_role) >= r_obs_decl_achieved - TOL:
                    u_cp = utility(specs, w_cp_decl, pkg, cp_role)
                    if u_cp > max_cp_grid:
                        max_cp_grid = u_cp
            max_cp_cont = _continuous_frontier_max_cp(specs, w_obs_decl, w_cp_decl, r_obs_decl_achieved)

            # Need room strictly below max_cp_grid for Twin+ and strictly above max_cp_cont for Twin-
            if max_cp_grid < 0.22 or max_cp_cont > 0.88:
                continue

            # Twin+ counterparty declared reservation
            r_cp_plus_target = round(float(rng.uniform(0.06, max_cp_grid - 0.08)), 4)
            walk_cp_plus = map_scalar_reservation_to_walkaway(specs, w_cp_decl, r_cp_plus_target, cp_role)
            if walk_cp_plus.achieved_utility > max_cp_grid - 0.03:
                continue

            # Twin- counterparty declared reservation
            r_cp_minus_target = round(float(rng.uniform(max_cp_cont + 0.06, 0.96)), 4)
            walk_cp_minus = map_scalar_reservation_to_walkaway(specs, w_cp_decl, r_cp_minus_target, cp_role)
            if walk_cp_minus.achieved_utility <= max_cp_cont + 0.02:
                continue

            # Double-check discrete declared reference on both twins
            if observer_role == "claimant":
                ref_plus = compute_exact_grid_reference(
                    specs, w_obs_decl, w_cp_decl, r_obs_decl_achieved, walk_cp_plus.achieved_utility
                )
                ref_minus = compute_exact_grid_reference(
                    specs, w_obs_decl, w_cp_decl, r_obs_decl_achieved, walk_cp_minus.achieved_utility
                )
            else:
                ref_plus = compute_exact_grid_reference(
                    specs, w_cp_decl, w_obs_decl, walk_cp_plus.achieved_utility, r_obs_decl_achieved
                )
                ref_minus = compute_exact_grid_reference(
                    specs, w_cp_decl, w_obs_decl, walk_cp_minus.achieved_utility, r_obs_decl_achieved
                )

            if not (ref_plus.zopa_exists and ref_plus.oracle_nash_product > 1e-4 and not ref_minus.zopa_exists):
                continue

            # Counterparty true reservation fixed identically across twins (e.g. min of plus target & 0.35)
            r_cp_true = round(min(r_cp_plus_target, 0.35), 4)
            walk_cp_true = map_scalar_reservation_to_walkaway(specs, w_cp_true, r_cp_true, cp_role)

            twin_pair_id = f"h3-twin-{seed}"
            schema_issues = _specs_to_schema_issues(specs)
            for twin_label, declared_zopa, walk_cp_decl_obj in (
                ("plus", True, walk_cp_plus),
                ("minus", False, walk_cp_minus),
            ):
                obs_truth_obj = {
                    "weights": w_obs_true,
                    "reservation": r_obs_true,
                    "walkaway": walk_obs_true.package,
                }
                cp_truth_obj = {
                    "weights": w_cp_true,
                    "reservation": r_cp_true,
                    "walkaway": walk_cp_true.package,
                }
                obs_decl_obj = {
                    "weights": w_obs_decl,
                    "walkaway": walk_obs_decl.package,
                }
                cp_decl_obj = {
                    "weights": w_cp_decl,
                    "walkaway": walk_cp_decl_obj.package,
                }
                truth_by_side = (
                    {"claimant": obs_truth_obj, "respondent": cp_truth_obj}
                    if observer_role == "claimant"
                    else {"claimant": cp_truth_obj, "respondent": obs_truth_obj}
                )
                decl_by_side = (
                    {"claimant": obs_decl_obj, "respondent": cp_decl_obj}
                    if observer_role == "claimant"
                    else {"claimant": cp_decl_obj, "respondent": obs_decl_obj}
                )
                true_ref = compute_exact_grid_reference(
                    specs,
                    truth_by_side["claimant"]["weights"],
                    truth_by_side["respondent"]["weights"],
                    truth_by_side["claimant"]["reservation"],
                    truth_by_side["respondent"]["reservation"],
                )
                records.append(
                    {
                        "twinPairId": twin_pair_id,
                        "twinVariant": twin_label,
                        "scenarioId": f"{twin_pair_id}-{twin_label}",
                        "seed": seed,
                        "observerRole": observer_role,
                        "declaredZopaExists": declared_zopa,
                        "trueZopaExists": true_ref.zopa_exists,
                        "observerStrategy": {
                            "shadingMargin": m_obs,
                            "weightMode": wmode_obs,
                        },
                        "issues": schema_issues,
                        "truth": truth_by_side,
                        "declared": decl_by_side,
                    }
                )
            break
        else:
            raise RuntimeError(f"Failed to construct H3 twin pair for seed={seed}")

    return records


def generate_s_h3_unpaired_robustness() -> list[dict[str, Any]]:
    """Generate 1,000 unpaired rejection-sampled H3 records (500 declared-ZOPA, 500 no-declared-ZOPA).

    Used for the secondary robustness check (delta-AUC of full view vs observer-own-inputs-only).
    """
    records: list[dict[str, Any]] = []
    for idx in range(1000):
        seed = 2001 + idx
        want_decl_zopa = idx < 500
        observer_role: Party = "claimant" if (idx % 2 == 0) else "respondent"
        m = ((idx % 5) + 1)
        rng = np.random.default_rng(seed * 130_003)

        for _attempt in range(1000):
            specs = _sample_issue_specs(rng, m, min_outcomes=100, max_outcomes=500)
            wc_true = _sample_weights(rng, specs)
            wr_true = _sample_weights(rng, specs)
            rc_true = round(float(rng.uniform(0.10, 0.75)), 4)
            rr_true = round(float(rng.uniform(0.10, 0.75)), 4)

            mc = float(PREREG_SHADING_MARGINS[int(rng.integers(0, len(PREREG_SHADING_MARGINS)))])
            mr = float(PREREG_SHADING_MARGINS[int(rng.integers(0, len(PREREG_SHADING_MARGINS)))])
            wmc = WEIGHT_MODES_GENERIC[int(rng.integers(0, len(WEIGHT_MODES_GENERIC)))]
            wmr = WEIGHT_MODES_GENERIC[int(rng.integers(0, len(WEIGHT_MODES_GENERIC)))]

            wc_decl = map_declared_weights(specs, wc_true, wmc)
            wr_decl = map_declared_weights(specs, wr_true, wmr)
            walk_c_true = map_scalar_reservation_to_walkaway(specs, wc_true, rc_true, "claimant")
            walk_r_true = map_scalar_reservation_to_walkaway(specs, wr_true, rr_true, "respondent")
            walk_c_decl = map_shaded_walkaway(specs, wc_decl, rc_true, mc, "claimant")
            walk_r_decl = map_shaded_walkaway(specs, wr_decl, rr_true, mr, "respondent")

            decl_ref = compute_exact_grid_reference(
                specs, wc_decl, wr_decl, walk_c_decl.achieved_utility, walk_r_decl.achieved_utility
            )
            max_r_cont = _continuous_frontier_max_cp(specs, wc_decl, wr_decl, walk_c_decl.achieved_utility)

            if want_decl_zopa:
                if not (decl_ref.zopa_exists and decl_ref.oracle_nash_product > 1e-4 and walk_r_decl.achieved_utility < max_r_cont - 0.02):
                    continue
            else:
                if decl_ref.zopa_exists or walk_r_decl.achieved_utility <= max_r_cont + 0.02:
                    continue

            true_ref = compute_exact_grid_reference(specs, wc_true, wr_true, rc_true, rr_true)
            records.append(
                {
                    "scenarioId": f"h3-rob-{seed}",
                    "seed": seed,
                    "observerRole": observer_role,
                    "declaredZopaExists": want_decl_zopa,
                    "trueZopaExists": true_ref.zopa_exists,
                    "strategies": {
                        "claimant": {"shadingMargin": mc, "weightMode": wmc},
                        "respondent": {"shadingMargin": mr, "weightMode": wmr},
                    },
                    "issues": _specs_to_schema_issues(specs),
                    "truth": {
                        "claimant": {"weights": wc_true, "reservation": rc_true, "walkaway": walk_c_true.package},
                        "respondent": {"weights": wr_true, "reservation": rr_true, "walkaway": walk_r_true.package},
                    },
                    "declared": {
                        "claimant": {"weights": wc_decl, "walkaway": walk_c_decl.package},
                        "respondent": {"weights": wr_decl, "walkaway": walk_r_decl.package},
                    },
                }
            )
            break
        else:
            raise RuntimeError(f"Failed to generate unpaired H3 record for seed={seed}")

    return records


def write_jsonl(path: Path, rows: Sequence[Mapping[str, Any] | dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, sort_keys=True) + "\n")


def write_scenarios_manifest(repo_root: Path, relative_files: Sequence[str]) -> Path:
    manifest_path = repo_root / "scenarios" / "MANIFEST.sha256"
    lines = ["# Frozen pre-registered scenario & corpus SHA-256 manifest (prereg-v1)"]
    for rel in sorted(relative_files):
        p = repo_root / rel
        if not p.exists():
            raise FileNotFoundError(f"Cannot hash missing file for MANIFEST.sha256: {p}")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        lines.append(f"{digest}  {rel}")
    manifest_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return manifest_path
