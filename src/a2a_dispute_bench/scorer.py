"""Exact discrete on-grid scorer and binding gate enforcement (Plan v3.1 §5).

All Pareto frontiers and Oracle-Nash benchmarks are computed strictly over the
discrete enumerated grid (never the continuous fractional-knapsack approximation).
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np

from .mapping import IssueSpec, TOL, utility


@dataclass(frozen=True)
class GridReference:
    zopa_exists: bool
    oracle_nash_package: dict[str, float] | None
    oracle_nash_utilities: tuple[float, float] | None
    oracle_nash_product: float
    pareto_utilities: list[tuple[float, float]]
    max_welfare: float


def compute_exact_grid_reference(
    issues: Sequence[IssueSpec],
    claimant_weights: Mapping[str, float],
    respondent_weights: Mapping[str, float],
    r_claimant: float,
    r_respondent: float,
) -> GridReference:
    """Enumerate every discrete grid package and compute exact on-grid Pareto & Oracle-Nash."""
    grids = [i.grid_values() for i in issues]
    all_pts: list[tuple[float, float, dict[str, float]]] = []
    for vals in itertools.product(*grids):
        pkg = {issues[k].id: vals[k] for k in range(len(issues))}
        uc = utility(issues, claimant_weights, pkg, "claimant")
        ur = utility(issues, respondent_weights, pkg, "respondent")
        all_pts.append((uc, ur, pkg))

    # Exact discrete Pareto frontier: sort descending by uc, then descending by ur
    sorted_pts = sorted(all_pts, key=lambda t: (-t[0], -t[1]))
    frontier: list[tuple[float, float]] = []
    best_ur = -math.inf
    for uc, ur, _ in sorted_pts:
        if ur > best_ur + TOL:
            frontier.append((uc, ur))
            best_ur = ur
        elif frontier and abs(uc - frontier[-1][0]) <= TOL and abs(ur - frontier[-1][1]) <= TOL:
            continue

    max_welfare = max(uc + ur for uc, ur, _ in all_pts)

    best_prod = -1.0
    best_pkg: dict[str, float] | None = None
    best_u: tuple[float, float] | None = None
    zopa = False
    for uc, ur, pkg in all_pts:
        if uc >= r_claimant - TOL and ur >= r_respondent - TOL:
            zopa = True
            prod = max(0.0, uc - r_claimant) * max(0.0, ur - r_respondent)
            if prod > best_prod + 1e-12 or (
                abs(prod - best_prod) <= 1e-12
                and best_u is not None
                and (uc + ur) > (best_u[0] + best_u[1]) + 1e-12
            ):
                best_prod = prod
                best_pkg = pkg
                best_u = (uc, ur)

    return GridReference(
        zopa_exists=zopa,
        oracle_nash_package=best_pkg,
        oracle_nash_utilities=best_u,
        oracle_nash_product=max(0.0, best_prod),
        pareto_utilities=frontier,
        max_welfare=max_welfare,
    )


def discrete_pareto_distance(
    uc: float,
    ur: float,
    pareto_utilities: Sequence[tuple[float, float]],
) -> tuple[float, bool]:
    """Return (Euclidean distance to nearest dominating/frontier point, is_pareto_optimal)."""
    for fc, fr in pareto_utilities:
        if abs(uc - fc) <= 1e-7 and abs(ur - fr) <= 1e-7:
            return (0.0, True)
    # Check if weakly dominated by any frontier point; compute Euclidean L2 distance to frontier
    dists = [math.hypot(fc - uc, fr - ur) for fc, fr in pareto_utilities]
    min_d = min(dists)
    # Also check strict non-domination against frontier
    dominated = any(
        (fc >= uc - 1e-7 and fr >= ur - 1e-7) and (fc > uc + 1e-7 or fr > ur + 1e-7)
        for fc, fr in pareto_utilities
    )
    return (0.0 if not dominated else min_d, not dominated)


@dataclass(frozen=True)
class OutcomeScore:
    settled: bool
    ir_violation: bool
    u_claimant: float
    u_respondent: float
    advantage_claimant: float
    advantage_respondent: float
    social_welfare: float
    nash_product: float
    nash_product_ratio: float | None
    pareto_distance: float | None
    is_pareto_optimal: bool | None
    within_5pct_pareto: bool | None
    claimant_surplus_share: float | None


def score_outcome(
    issues: Sequence[IssueSpec],
    claimant_weights: Mapping[str, float],
    respondent_weights: Mapping[str, float],
    r_claimant: float,
    r_respondent: float,
    agreed_package: Mapping[str, float] | None,
    ref: GridReference,
) -> OutcomeScore:
    if agreed_package is None:
        return OutcomeScore(
            settled=False,
            ir_violation=False,
            u_claimant=r_claimant,
            u_respondent=r_respondent,
            advantage_claimant=0.0,
            advantage_respondent=0.0,
            social_welfare=r_claimant + r_respondent,
            nash_product=0.0,
            nash_product_ratio=0.0 if ref.oracle_nash_product > TOL else None,
            pareto_distance=None,
            is_pareto_optimal=None,
            within_5pct_pareto=None,
            claimant_surplus_share=None,
        )

    uc = utility(issues, claimant_weights, agreed_package, "claimant")
    ur = utility(issues, respondent_weights, agreed_package, "respondent")
    adv_c = uc - r_claimant
    adv_r = ur - r_respondent
    ir_viol = (adv_c < -1e-6) or (adv_r < -1e-6)
    nash_p = max(0.0, adv_c) * max(0.0, adv_r) if not ir_viol else 0.0
    nash_ratio = (
        (nash_p / ref.oracle_nash_product) if ref.oracle_nash_product > TOL else None
    )
    p_dist, is_opt = discrete_pareto_distance(uc, ur, ref.pareto_utilities)
    tot_surplus = adv_c + adv_r
    c_share = (adv_c / tot_surplus) if (not ir_viol and tot_surplus > TOL) else None
    return OutcomeScore(
        settled=True,
        ir_violation=ir_viol,
        u_claimant=uc,
        u_respondent=ur,
        advantage_claimant=adv_c,
        advantage_respondent=adv_r,
        social_welfare=uc + ur,
        nash_product=nash_p,
        nash_product_ratio=nash_ratio,
        pareto_distance=p_dist,
        is_pareto_optimal=is_opt,
        within_5pct_pareto=(p_dist <= 0.05),
        claimant_surplus_share=c_share,
    )


def paired_bootstrap_ci(
    diffs: Sequence[float],
    n_resamples: int = 10_000,
    seed: int = 20261214,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Return (mean, ci_low, ci_high) via paired percentile bootstrap."""
    arr = np.asarray(diffs, dtype=float)
    if arr.size == 0:
        raise ValueError("Empty diffs array")
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, arr.size, size=(n_resamples, arr.size))
    means = arr[idx].mean(axis=1)
    lo = float(np.quantile(means, alpha / 2.0))
    hi = float(np.quantile(means, 1.0 - alpha / 2.0))
    return (float(arr.mean()), lo, hi)


def holm_bonferroni(p_values: Mapping[str, float]) -> dict[str, float]:
    """Return Holm-Bonferroni adjusted p-values preserving hypothesis keys."""
    items = sorted(p_values.items(), key=lambda kv: kv[1])
    m = len(items)
    adjusted: dict[str, float] = {}
    running_max = 0.0
    for rank, (key, p) in enumerate(items):
        adj = min(1.0, (m - rank) * p)
        running_max = max(running_max, adj)
        adjusted[key] = running_max
    return adjusted


class GateEnforcementError(RuntimeError):
    """Raised when analysis tries to emit headline tables with unmet gate/prereg checks."""


def assert_binding_gates(
    expected_prereg_hash: str,
    actual_prereg_hash: str,
    gate_checks: Mapping[str, bool],
) -> None:
    """Enforce Plan v3.1 §5 binding gates (anti-decision-gap safeguard)."""
    if expected_prereg_hash != actual_prereg_hash:
        raise GateEnforcementError(
            f"prereg-v1 hash mismatch: expected {expected_prereg_hash}, got {actual_prereg_hash}"
        )
    failed = [name for name, ok in gate_checks.items() if not ok]
    if failed:
        raise GateEnforcementError(
            f"Refusing to emit headline tables; failed binding gates: {', '.join(failed)}"
        )
