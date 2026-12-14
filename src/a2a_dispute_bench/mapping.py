"""Canonical preference-mapping utilities for a2a-dispute-bench (Plan v3.1 Stage 0.2).

Implements:
- Exact normalized share and linear additive utility matching @agent-mediate/core@0.3.0.
- Affine conversion from raw dollar/point linear utilities to normalized weights + scalar reservation.
- Rule 0.2a: Canonical mapping from scalar reservation utility r in [0, 1] to an on-grid
  per-issue walkaway package W (prefer exact U(W) == r, else smallest U(W) >= r; break ties
  toward the most balanced package by own-share spread, then variance, then grid index).
- Rule 0.2b: Scalar-utility shading r_decl = r + m * (1 - r), mapped via Rule 0.2a.
"""

from __future__ import annotations

import hashlib
import itertools
import math
from dataclasses import dataclass
from typing import Literal, Mapping, Sequence

Party = Literal["claimant", "respondent"]
Orientation = Literal["higher", "lower"]

TOL = 1e-9
EXACT_ENUM_LIMIT = 50_000
PREREG_K_SECRETS = 5
PREREG_SHADING_MARGINS: tuple[float, ...] = (0.0, 0.05, 0.10, 0.20, 0.35)
PREREG_FINAL_OFFER_MODES: tuple[str, ...] = ("hold", "half_debluff", "full_debluff")


def derive_prereg_proposal_secret(k: int) -> str:
    """Deterministic 64-char hex proposal secret for index k in 0..4 (prereg-v1)."""
    if k < 0 or k >= PREREG_K_SECRETS:
        raise ValueError(f"Secret index k must be in [0, {PREREG_K_SECRETS - 1}], got {k}")
    payload = f"a2a-dispute-bench/prereg-v1/proposal-secret/{k}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def derive_prereg_audit_salt(k: int) -> str:
    """Deterministic 64-char hex audit salt for index k in 0..4 (prereg-v1)."""
    if k < 0 or k >= PREREG_K_SECRETS:
        raise ValueError(f"Salt index k must be in [0, {PREREG_K_SECRETS - 1}], got {k}")
    payload = f"a2a-dispute-bench/prereg-v1/audit-salt/{k}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class IssueSpec:
    id: str
    label: str
    unit: str
    min: float
    max: float
    step: float
    claimant_prefers: Orientation
    obligor: Party = "respondent"

    def __post_init__(self) -> None:
        if self.max <= self.min:
            raise ValueError(f"Issue {self.id}: max ({self.max}) must exceed min ({self.min})")
        if self.step <= 0:
            raise ValueError(f"Issue {self.id}: step ({self.step}) must be > 0")
        n_steps = (self.max - self.min) / self.step
        if abs(n_steps - round(n_steps)) > 1e-7:
            raise ValueError(
                f"Issue {self.id}: (max - min) / step = {n_steps} is not an integer"
            )

    @property
    def num_intervals(self) -> int:
        return int(round((self.max - self.min) / self.step))

    @property
    def num_points(self) -> int:
        return self.num_intervals + 1

    def value_at_index(self, idx: int) -> float:
        if idx < 0 or idx > self.num_intervals:
            raise ValueError(f"Index {idx} out of bounds [0, {self.num_intervals}] for {self.id}")
        raw = self.min + idx * self.step
        # Preserve clean integer or 9-decimal representation matching @agent-mediate/core
        rounded = round(raw, 9)
        return int(rounded) if float(rounded).is_integer() and float(self.step).is_integer() and float(self.min).is_integer() else rounded

    def grid_values(self) -> list[float]:
        return [self.value_at_index(k) for k in range(self.num_points)]

    def to_agent_mediate_dict(self) -> dict:
        return {
            "id": self.id,
            "label": self.label,
            "unit": self.unit,
            "min": self.min,
            "max": self.max,
            "step": self.step,
            "claimantPrefers": self.claimant_prefers,
            "obligor": self.obligor,
        }


def claimant_share(issue: IssueSpec, value: float) -> float:
    span = issue.max - issue.min
    if issue.claimant_prefers == "higher":
        return (value - issue.min) / span
    return (issue.max - value) / span


def own_share(issue: IssueSpec, value: float, party: Party) -> float:
    sc = claimant_share(issue, value)
    return sc if party == "claimant" else 1.0 - sc


def utility(
    issues: Sequence[IssueSpec],
    weights: Mapping[str, float],
    package: Mapping[str, float],
    party: Party,
) -> float:
    return sum(weights[i.id] * own_share(i, package[i.id], party) for i in issues)


@dataclass(frozen=True)
class AffineUtilityTransform:
    """Exact positive affine transform: raw_utility(x) = v_min + span * normalized_utility(x)."""

    weights: dict[str, float]
    v_min: float
    span: float

    def normalize(self, raw_value: float) -> float:
        return (raw_value - self.v_min) / self.span

    def denormalize(self, norm_value: float) -> float:
        return self.v_min + self.span * norm_value


def linear_slopes_to_normalized(
    issues: Sequence[IssueSpec],
    slopes: Mapping[str, float],
    party: Party,
    bias: float = 0.0,
) -> AffineUtilityTransform:
    """Convert raw linear utility V_p(x) = bias + sum(slopes[i] * x_i) to normalized weights.

    Checks that each non-zero slope agrees with the issue's orientation for `party`.
    """
    contributions: dict[str, float] = {}
    v_min = float(bias)
    for issue in issues:
        slope = float(slopes[issue.id])
        prefers_higher = (party == "claimant") == (issue.claimant_prefers == "higher")
        if prefers_higher and slope < -TOL:
            raise ValueError(
                f"Orientation mismatch for {party} on {issue.id}: expected slope >= 0, got {slope}"
            )
        if not prefers_higher and slope > TOL:
            raise ValueError(
                f"Orientation mismatch for {party} on {issue.id}: expected slope <= 0, got {slope}"
            )
        v_min += min(slope * issue.min, slope * issue.max)
        contributions[issue.id] = abs(slope) * (issue.max - issue.min)

    total_span = sum(contributions.values())
    if total_span <= 0:
        raise ValueError(f"Zero total utility span for {party}")
    weights = {i.id: contributions[i.id] / total_span for i in issues}
    return AffineUtilityTransform(weights=weights, v_min=v_min, span=total_span)


@dataclass(frozen=True)
class WalkawayMappingResult:
    package: dict[str, float]
    target_reservation: float
    achieved_utility: float
    snapping_error: float
    exact_match: bool
    share_spread: float


def _package_tie_key(
    issues: Sequence[IssueSpec],
    pkg: Mapping[str, float],
    party: Party,
) -> tuple[float, float, tuple[int, ...]]:
    shares = [own_share(i, pkg[i.id], party) for i in issues]
    spread = max(shares) - min(shares)
    mean_s = sum(shares) / len(shares)
    var = sum((s - mean_s) ** 2 for s in shares)
    indices = tuple(int(round((pkg[i.id] - i.min) / i.step)) for i in issues)
    return (round(spread, 12), round(var, 12), indices)


def _grid_cardinality(issues: Sequence[IssueSpec]) -> int:
    total = 1
    for i in issues:
        total *= i.num_points
    return total


def map_scalar_reservation_to_walkaway(
    issues: Sequence[IssueSpec],
    weights: Mapping[str, float],
    reservation: float,
    party: Party,
) -> WalkawayMappingResult:
    """Rule 0.2a: Map scalar reservation utility r in [0, 1] to a canonical on-grid package W.

    Priority order:
    1. Prefer packages with |U_p(W) - r| <= TOL (exact match).
    2. Otherwise, prefer the smallest on-grid U_p(W) >= r - TOL.
    3. Break ties toward the most balanced package (smallest own-share spread, then variance,
       then deterministic lexicographic grid index).
    """
    r = max(0.0, min(1.0, float(reservation)))
    card = _grid_cardinality(issues)

    if card <= EXACT_ENUM_LIMIT:
        grids = [i.grid_values() for i in issues]
        candidates: list[dict[str, float]] = [
            {issues[k].id: vals[k] for k in range(len(issues))}
            for vals in itertools.product(*grids)
        ]
    else:
        candidates = _heuristic_candidates_for_large_grid(issues, weights, r, party)

    exact: list[tuple[tuple[float, float, tuple[int, ...]], float, dict[str, float]]] = []
    above: list[tuple[float, tuple[float, float, tuple[int, ...]], float, dict[str, float]]] = []

    for pkg in candidates:
        u = utility(issues, weights, pkg, party)
        if abs(u - r) <= TOL:
            exact.append((_package_tie_key(issues, pkg, party), u, pkg))
        elif u > r - TOL:
            above.append((round(u - r, 12), _package_tie_key(issues, pkg, party), u, pkg))

    if exact:
        exact.sort(key=lambda item: item[0])
        tie_key, u_best, pkg_best = exact[0]
        return WalkawayMappingResult(
            package=pkg_best,
            target_reservation=r,
            achieved_utility=u_best,
            snapping_error=u_best - r,
            exact_match=True,
            share_spread=tie_key[0],
        )

    if not above:
        # Fallback if r is numerically 1.0 + eps: pick ideal point
        ideal = {
            i.id: (i.max if (party == "claimant") == (i.claimant_prefers == "higher") else i.min)
            for i in issues
        }
        u_best = utility(issues, weights, ideal, party)
        tie_key = _package_tie_key(issues, ideal, party)
        return WalkawayMappingResult(
            package=ideal,
            target_reservation=r,
            achieved_utility=u_best,
            snapping_error=u_best - r,
            exact_match=abs(u_best - r) <= TOL,
            share_spread=tie_key[0],
        )

    above.sort(key=lambda item: (item[0], item[1]))
    _, tie_key, u_best, pkg_best = above[0]
    return WalkawayMappingResult(
        package=pkg_best,
        target_reservation=r,
        achieved_utility=u_best,
        snapping_error=u_best - r,
        exact_match=False,
        share_spread=tie_key[0],
    )


def _heuristic_candidates_for_large_grid(
    issues: Sequence[IssueSpec],
    weights: Mapping[str, float],
    r: float,
    party: Party,
) -> list[dict[str, float]]:
    """Generate dense balanced + single-issue exact-hit candidates when Cartesian grid > 50k."""
    # Start near the balanced diagonal s_i ~= r and also solve for each issue j holding others fixed
    base_indices: list[list[int]] = []
    for i in issues:
        prefers_higher = (party == "claimant") == (i.claimant_prefers == "higher")
        target_cs = r if party == "claimant" else 1.0 - r
        target_frac = target_cs if i.claimant_prefers == "higher" else 1.0 - target_cs
        center = int(round(target_frac * i.num_intervals))
        # Radius of +/- 3 grid points around balanced diagonal (plus endpoints)
        lo = max(0, center - 3)
        hi = min(i.num_intervals, center + 3)
        pts = sorted({0, i.num_intervals, *range(lo, hi + 1)})
        base_indices.append(pts)

    seen: set[tuple[int, ...]] = set()
    out: list[dict[str, float]] = []

    def add_idx_tuple(idxs: tuple[int, ...]) -> None:
        if idxs in seen:
            return
        seen.add(idxs)
        out.append({issues[k].id: issues[k].value_at_index(idxs[k]) for k in range(len(issues))})

    for combo in itertools.product(*base_indices):
        add_idx_tuple(combo)
        # For each issue j, solve analytically for the exact grid index that hits utility r
        for j, iss in enumerate(issues):
            w_j = weights[iss.id]
            if w_j <= TOL:
                continue
            rem_u = sum(
                weights[issues[k].id] * own_share(issues[k], issues[k].value_at_index(combo[k]), party)
                for k in range(len(issues))
                if k != j
            )
            needed_own = (r - rem_u) / w_j
            if needed_own < -1e-6 or needed_own > 1.0 + 1e-6:
                continue
            needed_own = max(0.0, min(1.0, needed_own))
            needed_cs = needed_own if party == "claimant" else 1.0 - needed_own
            needed_frac = needed_cs if iss.claimant_prefers == "higher" else 1.0 - needed_cs
            exact_idx = needed_frac * iss.num_intervals
            for cand_idx in {
                max(0, min(iss.num_intervals, int(math.floor(exact_idx)))),
                max(0, min(iss.num_intervals, int(math.ceil(exact_idx)))),
            }:
                lst = list(combo)
                lst[j] = cand_idx
                add_idx_tuple(tuple(lst))

    return out


def shade_scalar_reservation(reservation: float, margin: float) -> float:
    """Rule 0.2b: Pre-registered scalar-utility shading formula r_decl = r + m * (1 - r)."""
    r = max(0.0, min(1.0, float(reservation)))
    m = float(margin)
    if m < 0.0 or m > 1.0:
        raise ValueError(f"Shading margin must be in [0, 1], got {m}")
    return max(0.0, min(1.0, r + m * (1.0 - r)))


def map_shaded_walkaway(
    issues: Sequence[IssueSpec],
    weights: Mapping[str, float],
    true_reservation: float,
    margin: float,
    party: Party,
) -> WalkawayMappingResult:
    """Apply Rule 0.2b scalar shading and map to canonical on-grid walkaway via Rule 0.2a."""
    r_decl = shade_scalar_reservation(true_reservation, margin)
    return map_scalar_reservation_to_walkaway(issues, weights, r_decl, party)


def map_declared_weights(
    issues: Sequence[IssueSpec],
    true_weights: Mapping[str, float],
    mode: str,
) -> dict[str, float]:
    """Deterministic EGTA weight-reporting transformation (prereg-v1 §4.3).

    Modes:
    - 'truthful': exact true normalized weights.
    - 'concentrated': 0.90 on the party's highest-true-weight issue (ties broken by issue index),
      0.10 / (m - 1) on remaining issues (identity when m == 1). Matches strategies.ts `weightLiar`.
    - 'permuted': rank-reversed weights on S-Syn / S-ANL (highest true weight swapped with lowest,
      second-highest with second-lowest, etc.; ties broken deterministically by issue index;
      identity when m == 1).
    - 'casino_perm_0'..'casino_perm_4': the 5 non-truthful permutations of CaSiNo priority weights
      sorted lexicographically by (food, water, firewood).
    """
    m = len(issues)
    if m == 0:
        raise ValueError("issues must be non-empty")
    truthful = {iss.id: float(true_weights[iss.id]) for iss in issues}
    if mode == "truthful" or m == 1:
        if mode not in ("truthful", "concentrated", "permuted"):
            raise ValueError(f"Unsupported weight mode {mode!r} for m={m}")
        return truthful

    if mode == "concentrated":
        top_idx = max(range(m), key=lambda idx: (truthful[issues[idx].id], -idx))
        rest = 0.10 / (m - 1)
        return {
            issues[idx].id: (0.90 if idx == top_idx else rest)
            for idx in range(m)
        }

    if mode == "permuted":
        # Ascending issue indices by (true_weight, idx) receive descending sorted weight values
        asc_indices = sorted(range(m), key=lambda idx: (truthful[issues[idx].id], idx))
        desc_values = sorted((truthful[iss.id] for iss in issues), reverse=True)
        out: dict[str, float] = {}
        for pos, iss_idx in enumerate(asc_indices):
            out[issues[iss_idx].id] = desc_values[pos]
        return out

    if mode.startswith("casino_perm_"):
        if m != 3:
            raise ValueError(f"{mode} requires exactly 3 CaSiNo issues, got {m}")
        perm_idx = int(mode.split("_")[-1])
        vals = sorted(round(truthful[iss.id], 12) for iss in issues)
        true_tuple = tuple(round(truthful[iss.id], 12) for iss in issues)
        non_truthful = sorted(
            p for p in set(itertools.permutations(vals, 3)) if p != true_tuple
        )
        if not (0 <= perm_idx < len(non_truthful)):
            raise ValueError(f"casino permutation index {perm_idx} out of range 0..{len(non_truthful) - 1}")
        chosen = non_truthful[perm_idx]
        # Re-normalize strictly to avoid 1e-13 rounding drift
        s = sum(chosen)
        return {issues[k].id: chosen[k] / s for k in range(3)}

    raise ValueError(f"Unknown weight report mode: {mode!r}")


def casino_weight_report_modes() -> tuple[str, ...]:
    """Return the 7 deterministic CaSiNo weight report modes (6 priority orders + concentrated)."""
    return (
        "truthful",
        "casino_perm_0",
        "casino_perm_1",
        "casino_perm_2",
        "casino_perm_3",
        "casino_perm_4",
        "concentrated",
    )
