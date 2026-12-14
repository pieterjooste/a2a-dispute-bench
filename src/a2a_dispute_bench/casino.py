"""CaSiNo (Chawla et al., NAACL 2021, CC-BY-4.0) corpus importer and 36-profile aggregator.

Separates integrative dialogues (distinct priority rankings) from purely distributive
dialogues (identical priority rankings, where every complete split is trivially Pareto-optimal).
"""

from __future__ import annotations

import itertools
import json
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .mapping import (
    IssueSpec,
    linear_slopes_to_normalized,
    map_scalar_reservation_to_walkaway,
    utility,
)

CASINO_ITEMS = ("Food", "Water", "Firewood")
CASINO_POINTS = {"High": 5, "Medium": 4, "Low": 3}
CASINO_WALKAWAY_POINTS = 5.0
CASINO_MAX_POINTS = 3 * (5 + 4 + 3)  # 36 points
CASINO_UNITS = 3


def casino_issues() -> list[IssueSpec]:
    """Claimant = mturk_agent_1 (units received, 0..3); Respondent = mturk_agent_2 (3 - x)."""
    return [
        IssueSpec(
            id=item.lower(),
            label=f"{item} packages (agent 1 share)",
            unit="packages",
            min=0,
            max=CASINO_UNITS,
            step=1,
            claimant_prefers="higher",
            obligor="respondent",
        )
        for item in CASINO_ITEMS
    ]


@dataclass(frozen=True)
class CaSiNoProfile:
    profile_id: str
    claimant_points_per_unit: dict[str, int]
    respondent_points_per_unit: dict[str, int]
    claimant_weights: dict[str, float]
    respondent_weights: dict[str, float]
    claimant_reservation: float
    respondent_reservation: float
    claimant_walkaway: dict[str, float]
    respondent_walkaway: dict[str, float]
    integrative: bool
    dialogue_count: int
    deal_count: int


@dataclass(frozen=True)
class CaSiNoDialogue:
    dialogue_id: str
    profile_id: str
    integrative: bool
    settled: bool
    claimant_points: float
    respondent_points: float
    claimant_utility: float
    respondent_utility: float
    allocation: dict[str, int] | None


def _value2issue_to_points(value2issue: dict[str, str]) -> dict[str, int]:
    return {item.lower(): CASINO_POINTS[level] for level, item in value2issue.items()}


def _profile_key(c_pts: dict[str, int], r_pts: dict[str, int]) -> str:
    c_str = "".join(str(c_pts[i.lower()]) for i in CASINO_ITEMS)
    r_str = "".join(str(r_pts[i.lower()]) for i in CASINO_ITEMS)
    return f"C{c_str}_R{r_str}"


def load_casino(casino_json_path: str | Path) -> tuple[list[CaSiNoProfile], list[CaSiNoDialogue]]:
    raw: list[dict[str, Any]] = json.loads(Path(casino_json_path).read_text(encoding="utf-8"))
    issues = casino_issues()
    dialogues: list[CaSiNoDialogue] = []
    profile_counts: Counter[str] = Counter()
    profile_deals: Counter[str] = Counter()
    profile_pts: dict[str, tuple[dict[str, int], dict[str, int]]] = {}

    for entry in raw:
        pinfo = entry["participant_info"]
        a1 = pinfo["mturk_agent_1"]
        a2 = pinfo["mturk_agent_2"]
        c_pts = _value2issue_to_points(a1["value2issue"])
        r_pts = _value2issue_to_points(a2["value2issue"])
        pid = _profile_key(c_pts, r_pts)
        integrative = c_pts != r_pts
        profile_counts[pid] += 1
        profile_pts[pid] = (c_pts, r_pts)

        walked = any(msg.get("text") == "Walk-Away" for msg in entry["chat_logs"])
        allocation: dict[str, int] | None = None
        if not walked:
            profile_deals[pid] += 1
            for msg in reversed(entry["chat_logs"]):
                if msg.get("text") == "Submit-Deal":
                    td = msg.get("task_data") or {}
                    submitter = msg.get("id")
                    if submitter == "mturk_agent_1":
                        a1_map = td.get("issue2youget") or {}
                    else:
                        a1_map = td.get("issue2theyget") or {}
                    if a1_map:
                        allocation = {item.lower(): int(a1_map[item]) for item in CASINO_ITEMS}
                    break

        p1 = float(a1["outcomes"]["points_scored"])
        p2 = float(a2["outcomes"]["points_scored"])
        dialogues.append(
            CaSiNoDialogue(
                dialogue_id=str(entry["dialogue_id"]),
                profile_id=pid,
                integrative=integrative,
                settled=not walked,
                claimant_points=p1,
                respondent_points=p2,
                claimant_utility=p1 / CASINO_MAX_POINTS,
                respondent_utility=p2 / CASINO_MAX_POINTS,
                allocation=allocation,
            )
        )

    profiles: list[CaSiNoProfile] = []
    for pid in sorted(profile_pts.keys()):
        c_pts, r_pts = profile_pts[pid]
        # Agent 1 utility: sum(c_pts[i] * x_i); Agent 2 utility: sum(r_pts[i] * (3 - x_i)) = 36 - sum(r_pts[i] * x_i)
        c_tf = linear_slopes_to_normalized(
            issues, {k: float(v) for k, v in c_pts.items()}, "claimant", bias=0.0
        )
        r_tf = linear_slopes_to_normalized(
            issues,
            {k: -float(v) for k, v in r_pts.items()},
            "respondent",
            bias=float(CASINO_UNITS * sum(r_pts.values())),
        )
        r_c = c_tf.normalize(CASINO_WALKAWAY_POINTS)
        r_r = r_tf.normalize(CASINO_WALKAWAY_POINTS)
        w_c = map_scalar_reservation_to_walkaway(issues, c_tf.weights, r_c, "claimant")
        w_r = map_scalar_reservation_to_walkaway(issues, r_tf.weights, r_r, "respondent")
        profiles.append(
            CaSiNoProfile(
                profile_id=pid,
                claimant_points_per_unit=c_pts,
                respondent_points_per_unit=r_pts,
                claimant_weights=c_tf.weights,
                respondent_weights=r_tf.weights,
                claimant_reservation=r_c,
                respondent_reservation=r_r,
                claimant_walkaway=w_c.package,
                respondent_walkaway=w_r.package,
                integrative=(c_pts != r_pts),
                dialogue_count=profile_counts[pid],
                deal_count=profile_deals[pid],
            )
        )

    return profiles, dialogues
