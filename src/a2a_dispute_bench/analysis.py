"""Artifact-derived binding-gate analysis and pre-registered statistical tests (Plan v3.1 §5, prereg-v1).

Implements anti-decision-gap enforcement (Agarwal & Sharma, NeurIPS 2026 IAB Workshop):
- Expected pre-registration digest and scenario manifest are read directly from `git show prereg-v1:...`
  (never passed as self-reported caller strings or booleans).
- Gate 0, Gate 1, and Gate 2 are computed directly from machine-generated test/run artifacts:
  * Gate 0: pytest JUnit XML reports across the three repositories + frozen `competitors.json` (>= 6).
  * Gate 1: Stage 1 HTTP/PyPI integrity-subsample JSONL (>= 30 disputes, 100% offline signature +
    RULES_HASH verification and 100% exact term parity with `am-runner.mjs`).
  * Gate 2: Stage 2 3-task pilot JSON (exact A1 score reproduction, cost projection <= $20, fixed R in {3, 5}).
- Statistical tests:
  * `evaluate_paired_difference`: 1:1 scenario-paired bootstrap 95% CI (10,000 resamples) + Wilcoxon signed-rank.
  * `evaluate_casino_h2_iut`: dialogue-level differences with profile-cluster bootstrap + profile-mean Wilcoxon
    signed-rank (no pseudo-replication) and intersection-union test p_H2 = max(p_pareto, p_points).
  * `flatten_party_view_features` & `evaluate_h3_matched_twins`: full Round-2 `viewFor` semantic feature flattener
    (stripping IDs/hashes) + twin-cluster bootstrap equivalence test (H0: max-attacker AUC >= 0.60 vs H1: AUC < 0.60,
    with attacker selection inside every bootstrap replicate).
  * Two separate Holm-Bonferroni families: Stage 1 `{H1a, H1b, H2, H3}` and Stage 2 `{H4_family_1, H4_family_2}`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
from scipy.stats import rankdata, wilcoxon

from .scorer import GateEnforcementError, holm_bonferroni, paired_bootstrap_ci

REPO_ROOT = Path(__file__).resolve().parents[2]
PREREG_REL_PATH = "docs/preregistration.md"
MANIFEST_REL_PATH = "scenarios/MANIFEST.sha256"
EXPECTED_RULES_HASH = "d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5"

# Known action vocabulary from @agent-mediate/core disclosure.ts nextActionsFor()
KNOWN_NEXT_ACTIONS: tuple[str, ...] = (
    "join_dispute",
    "wait_for_change",
    "withdraw",
    "submit_evidence",
    "close_evidence",
    "confirm_issues",
    "reject_issues",
    "submit_offer",
    "update_mandate",
    "submit_final_offer",
    "get_outcome",
)


def compute_bytes_sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def read_git_tag_commit(repo_root: Path, tag: str = "prereg-v1") -> str:
    try:
        out = subprocess.check_output(
            ["git", "-C", str(repo_root), "rev-parse", f"{tag}^{{commit}}"],
            stderr=subprocess.PIPE,
            text=True,
        ).strip()
    except subprocess.CalledProcessError as exc:
        raise GateEnforcementError(
            f"Missing git tag {tag!r} in {repo_root}: {exc.stderr.strip()}"
        ) from exc
    if len(out) < 7:
        raise GateEnforcementError(f"Invalid commit hash for {tag!r} in {repo_root}: {out!r}")
    return out


def read_git_tag_blob(repo_root: Path, tag: str, rel_path: str) -> bytes:
    try:
        return subprocess.check_output(
            ["git", "-C", str(repo_root), "show", f"{tag}:{rel_path}"],
            stderr=subprocess.PIPE,
        )
    except subprocess.CalledProcessError as exc:
        err = exc.stderr.decode("utf-8", errors="replace").strip()
        raise GateEnforcementError(
            f"Cannot read {tag}:{rel_path} in {repo_root}: {err}"
        ) from exc


def verify_prereg_and_manifest_from_git(
    repo_root: Path = REPO_ROOT,
    tag: str = "prereg-v1",
) -> dict[str, str]:
    """Verify working-tree preregistration.md and scenarios/MANIFEST.sha256 against git tag."""
    commit_sha = read_git_tag_commit(repo_root, tag=tag)
    tagged_prereg = read_git_tag_blob(repo_root, tag, PREREG_REL_PATH)
    expected_prereg_sha = compute_bytes_sha256(tagged_prereg)
    live_prereg_path = repo_root / PREREG_REL_PATH
    if not live_prereg_path.exists():
        raise GateEnforcementError(f"Missing {live_prereg_path}")
    actual_prereg_sha = compute_file_sha256(live_prereg_path)
    if actual_prereg_sha != expected_prereg_sha:
        raise GateEnforcementError(
            f"{PREREG_REL_PATH} drifted from {tag}: tag={expected_prereg_sha}, working_tree={actual_prereg_sha}"
        )

    tagged_manifest_bytes = read_git_tag_blob(repo_root, tag, MANIFEST_REL_PATH)
    expected_manifest_sha = compute_bytes_sha256(tagged_manifest_bytes)
    live_manifest_path = repo_root / MANIFEST_REL_PATH
    if not live_manifest_path.exists():
        raise GateEnforcementError(f"Missing {live_manifest_path}")
    actual_manifest_sha = compute_file_sha256(live_manifest_path)
    if actual_manifest_sha != expected_manifest_sha:
        raise GateEnforcementError(
            f"{MANIFEST_REL_PATH} drifted from {tag}: tag={expected_manifest_sha}, working_tree={actual_manifest_sha}"
        )

    entries_checked = 0
    for line in tagged_manifest_bytes.decode("utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split(None, 1)
        if len(parts) != 2:
            raise GateEnforcementError(f"Malformed manifest line: {line!r}")
        expected_hash, rel_file = parts[0], parts[1].strip()
        target = repo_root / rel_file
        if not target.exists():
            raise GateEnforcementError(f"Frozen scenario file missing on disk: {target}")
        disk_hash = compute_file_sha256(target)
        if disk_hash != expected_hash:
            raise GateEnforcementError(
                f"Frozen scenario file {rel_file} modified after {tag}: expected {expected_hash}, got {disk_hash}"
            )
        entries_checked += 1

    if entries_checked == 0:
        raise GateEnforcementError(f"{MANIFEST_REL_PATH} contains zero scenario entries")

    return {
        "tag": tag,
        "commit_sha": commit_sha,
        "prereg_sha256": actual_prereg_sha,
        "manifest_sha256": actual_manifest_sha,
        "manifest_entries": str(entries_checked),
    }


def verify_gate0_artifacts(
    junit_xml_paths: Sequence[Path],
    competitors_json_path: Path,
    min_total_tests: int = 15,
    min_competitors: int = 6,
) -> dict[str, Any]:
    """Compute Gate 0 directly from pytest JUnit XML outputs and frozen competitors.json."""
    if not junit_xml_paths:
        raise GateEnforcementError("Gate 0 requires at least one pytest JUnit XML artifact")
    total_tests = 0
    per_suite: dict[str, int] = {}
    for xml_path in junit_xml_paths:
        if not xml_path.exists():
            raise GateEnforcementError(f"Gate 0 JUnit XML missing: {xml_path}")
        root = ET.parse(xml_path).getroot()
        suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
        if not suites:
            raise GateEnforcementError(f"Gate 0 JUnit XML has no <testsuite>: {xml_path}")
        file_tests = 0
        for s in suites:
            t = int(s.attrib.get("tests", "0"))
            f = int(s.attrib.get("failures", "0"))
            e = int(s.attrib.get("errors", "0"))
            sk = int(s.attrib.get("skipped", "0"))
            if f > 0 or e > 0 or sk > 0:
                raise GateEnforcementError(
                    f"Gate 0 test failure/error/skip in {xml_path.name}: tests={t}, failures={f}, errors={e}, skipped={sk}"
                )
            file_tests += t
        if file_tests == 0:
            raise GateEnforcementError(f"Gate 0 JUnit XML ran 0 tests: {xml_path}")
        per_suite[xml_path.name] = file_tests
        total_tests += file_tests

    if total_tests < min_total_tests:
        raise GateEnforcementError(
            f"Gate 0 total executed tests ({total_tests}) < minimum ({min_total_tests})"
        )

    if not competitors_json_path.exists():
        raise GateEnforcementError(f"Gate 0 competitors.json missing: {competitors_json_path}")
    comp_data = json.loads(competitors_json_path.read_text(encoding="utf-8"))
    comps = comp_data.get("competitors", [])
    if len(comps) < min_competitors:
        raise GateEnforcementError(
            f"Gate 0 frozen competitors ({len(comps)}) < minimum ({min_competitors})"
        )
    anl2026_count = sum(1 for c in comps if "anl2026" in c.get("class_path", ""))
    if anl2026_count < 2:
        raise GateEnforcementError(
            f"Gate 0 requires >= 2 ANL 2026 finalists, found {anl2026_count}"
        )

    return {
        "gate_0_passed": True,
        "total_tests": total_tests,
        "per_junit_file": per_suite,
        "frozen_competitors": len(comps),
        "anl2026_finalists": anl2026_count,
    }


def verify_gate1_integrity_artifact(
    integrity_jsonl_path: Path,
    min_disputes: int = 30,
) -> dict[str, Any]:
    """Compute Gate 1 directly from the Stage 1 HTTP/PyPI integrity-subsample JSONL."""
    if not integrity_jsonl_path.exists():
        raise GateEnforcementError(f"Gate 1 integrity JSONL missing: {integrity_jsonl_path}")
    rows = [
        json.loads(line)
        for line in integrity_jsonl_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if len(rows) < min_disputes:
        raise GateEnforcementError(
            f"Gate 1 integrity subsample has {len(rows)} disputes (< {min_disputes})"
        )
    seen_ids: set[str] = set()
    for idx, r in enumerate(rows):
        did = str(r.get("dispute_id", ""))
        if not did or did in seen_ids:
            raise GateEnforcementError(f"Gate 1 duplicate or empty dispute_id at row {idx}: {did!r}")
        seen_ids.add(did)
        if r.get("signature_verified") is not True:
            raise GateEnforcementError(f"Gate 1 offline signature verification failed on {did}")
        if r.get("rules_hash") != EXPECTED_RULES_HASH:
            raise GateEnforcementError(
                f"Gate 1 RULES_HASH mismatch on {did}: {r.get('rules_hash')!r}"
            )
        if r.get("terms_match_am_runner") is not True:
            raise GateEnforcementError(f"Gate 1 term parity vs am-runner failed on {did}")

    return {
        "gate_1_passed": True,
        "verified_disputes": len(rows),
    }


def verify_gate2_pilot_artifact(pilot_json_path: Path) -> dict[str, Any]:
    """Compute Gate 2 directly from the Stage 2 3-task pilot JSON output."""
    if not pilot_json_path.exists():
        raise GateEnforcementError(f"Gate 2 pilot JSON missing: {pilot_json_path}")
    data = json.loads(pilot_json_path.read_text(encoding="utf-8"))
    if data.get("a1_reproduces_agenticpay") is not True:
        raise GateEnforcementError("Gate 2 failed: A1 did not reproduce unmodified AgenticPay scorer")
    if int(data.get("pilot_tasks_completed", 0)) < 3:
        raise GateEnforcementError("Gate 2 failed: fewer than 3 pilot tasks completed")
    proj_r5 = float(data.get("projected_full_cost_r5_usd", 999.0))
    proj_r3 = float(data.get("projected_full_cost_r3_usd", 999.0))
    chosen_r = int(data.get("fixed_repetitions", 0))
    expected_r = 5 if proj_r5 <= 15.0 else (3 if proj_r3 <= 20.0 else 0)
    if expected_r == 0:
        raise GateEnforcementError(
            f"Gate 2 stop rule triggered: projected R=3 cost ${proj_r3:.2f} exceeds $20.00 cap"
        )
    if chosen_r != expected_r:
        raise GateEnforcementError(
            f"Gate 2 cost-blind R rule violated: expected R={expected_r} (proj_r5=${proj_r5:.2f}, proj_r3=${proj_r3:.2f}), got R={chosen_r}"
        )
    return {
        "gate_2_passed": True,
        "fixed_repetitions": chosen_r,
        "projected_full_cost_r5_usd": proj_r5,
        "projected_full_cost_r3_usd": proj_r3,
    }


@dataclass(frozen=True)
class PairedHypothesisResult:
    hypothesis_id: str
    n_units: int
    mean_diff: float
    ci_low: float
    ci_high: float
    wilcoxon_stat: float | None
    p_value_raw: float
    p_value_holm: float | None = None
    details: dict[str, Any] | None = None


def evaluate_paired_difference(
    hypothesis_id: str,
    arm_a: Sequence[float],
    arm_b: Sequence[float],
    *,
    n_resamples: int = 10_000,
    seed: int = 20261214,
) -> PairedHypothesisResult:
    """Evaluate 1:1 independent paired difference (arm_a - arm_b) via bootstrap CI & Wilcoxon."""
    a = np.asarray(arm_a, dtype=float)
    b = np.asarray(arm_b, dtype=float)
    if a.shape != b.shape or a.size == 0:
        raise ValueError("arm_a and arm_b must be non-empty arrays of identical shape")

    diffs = a - b
    mean_d, lo, hi = paired_bootstrap_ci(diffs, n_resamples=n_resamples, seed=seed)
    nonzero = diffs[np.abs(diffs) > 1e-12]
    if nonzero.size == 0:
        w_stat = 0.0
        p_raw = 1.0
    else:
        res = wilcoxon(nonzero, alternative="two-sided", zero_method="wilcox")
        w_stat = float(res.statistic)
        p_raw = float(res.pvalue)

    return PairedHypothesisResult(
        hypothesis_id=hypothesis_id,
        n_units=int(diffs.size),
        mean_diff=mean_d,
        ci_low=lo,
        ci_high=hi,
        wilcoxon_stat=w_stat,
        p_value_raw=p_raw,
    )


def evaluate_casino_h2_iut(
    dialogue_profile_ids: Sequence[str],
    human_pareto_opt: Sequence[float],
    am_pareto_opt_by_profile: Mapping[str, float],
    human_joint_points: Sequence[float],
    am_joint_points_by_profile: Mapping[str, float],
    *,
    n_resamples: int = 10_000,
    seed: int = 20261214,
) -> PairedHypothesisResult:
    """Evaluate H2 on integrative CaSiNo dialogues without pseudo-replication (prereg-v1 §2 & §5).

    - Computes exact per-dialogue differences (AM profile expectation minus human dialogue outcome).
    - Runs a profile-cluster bootstrap (resampling the unique integrative profiles with replacement
      and carrying all their dialogues) for 95% CIs.
    - Runs two-sided Wilcoxon signed-rank on the profile-level mean differences (N = 30 profiles).
    - Combines % Pareto-optimal and joint points via an Intersection-Union Test:
      p_H2 = max(p_pareto, p_points).
    """
    n_diag = len(dialogue_profile_ids)
    if n_diag == 0 or len(human_pareto_opt) != n_diag or len(human_joint_points) != n_diag:
        raise ValueError("Dialogue arrays must be non-empty and equal length")

    clusters_pareto: dict[str, list[float]] = defaultdict(list)
    clusters_points: dict[str, list[float]] = defaultdict(list)
    for pid, h_po, h_pts in zip(dialogue_profile_ids, human_pareto_opt, human_joint_points):
        clusters_pareto[pid].append(float(am_pareto_opt_by_profile[pid]) - float(h_po))
        clusters_points[pid].append(float(am_joint_points_by_profile[pid]) - float(h_pts))

    profile_keys = sorted(clusters_pareto.keys())
    k_profiles = len(profile_keys)
    if k_profiles < 2:
        raise ValueError("Need >= 2 profile clusters for H2 cluster bootstrap")

    pareto_arrays = [np.asarray(clusters_pareto[k], dtype=float) for k in profile_keys]
    points_arrays = [np.asarray(clusters_points[k], dtype=float) for k in profile_keys]
    counts = np.asarray([arr.size for arr in pareto_arrays], dtype=float)
    sums_pareto = np.asarray([arr.sum() for arr in pareto_arrays], dtype=float)
    sums_points = np.asarray([arr.sum() for arr in points_arrays], dtype=float)

    mean_pareto = float(sums_pareto.sum() / counts.sum())
    mean_points = float(sums_points.sum() / counts.sum())

    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k_profiles, size=(n_resamples, k_profiles))
    boot_counts = counts[idx].sum(axis=1)
    boot_pareto = sums_pareto[idx].sum(axis=1) / boot_counts
    boot_points = sums_points[idx].sum(axis=1) / boot_counts

    ci_pareto = (float(np.quantile(boot_pareto, 0.025)), float(np.quantile(boot_pareto, 0.975)))
    ci_points = (float(np.quantile(boot_points, 0.025)), float(np.quantile(boot_points, 0.975)))

    prof_means_pareto = sums_pareto / counts
    prof_means_points = sums_points / counts

    def _wilcox(arr: np.ndarray) -> tuple[float, float]:
        nz = arr[np.abs(arr) > 1e-12]
        if nz.size == 0:
            return (0.0, 1.0)
        r = wilcoxon(nz, alternative="two-sided", zero_method="wilcox")
        return (float(r.statistic), float(r.pvalue))

    w_pareto, p_pareto = _wilcox(prof_means_pareto)
    w_points, p_points = _wilcox(prof_means_points)
    # Intersection-Union Test: requires BOTH metrics to show AM > Human; if either mean <= 0,
    # its one-direction support fails so p >= 0.5 in that direction. Under two-sided conservative IUT:
    if mean_pareto <= 0 or mean_points <= 0:
        p_iut = max(p_pareto, p_points, 0.5)
    else:
        p_iut = max(p_pareto, p_points)

    return PairedHypothesisResult(
        hypothesis_id="H2",
        n_units=k_profiles,
        mean_diff=mean_pareto,
        ci_low=ci_pareto[0],
        ci_high=ci_pareto[1],
        wilcoxon_stat=w_pareto,
        p_value_raw=p_iut,
        details={
            "n_dialogues": n_diag,
            "n_profile_clusters": k_profiles,
            "pareto_opt_diff": {
                "mean": mean_pareto,
                "ci_low": ci_pareto[0],
                "ci_high": ci_pareto[1],
                "wilcoxon_stat": w_pareto,
                "p_value_raw": p_pareto,
            },
            "joint_points_diff": {
                "mean": mean_points,
                "ci_low": ci_points[0],
                "ci_high": ci_points[1],
                "wilcoxon_stat": w_points,
                "p_value_raw": p_points,
            },
        },
    )


def flatten_party_view_features(view: Mapping[str, Any], max_issues: int = 5) -> dict[str, float]:
    """Flatten every semantic numeric/boolean/action field of `viewFor(state, party)` for H3.

    Strips identifier, free-text, and cryptographic hash/salt strings (`disputeId`, `yourId`,
    `counterpartId`, `contractHash`, `proposalKeyCommitment`, `yourDeclaredVerification`, `claim`,
    `evidence`, `untrusted`) while preserving all numeric, boolean, mandate, offer, history,
    proposal, and `nextActions` signals padded deterministically to `max_issues = 5`.
    """
    you = str(view.get("you", "claimant"))
    issues = list(view.get("issues") or [])
    barg = view.get("bargaining") or {}
    mandate = view.get("yourMandate") or {}
    m_bounds = mandate.get("bounds") or {}
    d_bounds = mandate.get("determinationBounds") or {}
    my_priv = barg.get("yourPrivate") or {}
    my_weights = my_priv.get("weights") or {}
    my_walk = my_priv.get("walkaway") or {}
    open_prop = (barg.get("openProposal") or {}).get("terms") or {}
    history = list(barg.get("yourHistory") or [])
    r1_offer = (history[0].get("offer") if history else None) or {}
    next_actions = set(view.get("nextActions") or [])

    def _own_share(iss: Mapping[str, Any], val: float) -> float:
        span = float(iss["max"]) - float(iss["min"])
        if span <= 0:
            return 0.0
        cs = (
            (float(val) - float(iss["min"])) / span
            if iss.get("claimantPrefers") == "higher"
            else (float(iss["max"]) - float(val)) / span
        )
        return cs if you == "claimant" else 1.0 - cs

    feats: dict[str, float] = {
        "is_claimant": 1.0 if you == "claimant" else 0.0,
        "num_issues": float(len(issues)),
        "round": float(barg.get("round", 0)),
        "determination_enabled": 1.0 if view.get("determinationEnabled") else 0.0,
        "gap_disclosure_enabled": 1.0 if view.get("gapDisclosureEnabled") else 0.0,
        "has_open_proposal": 1.0 if bool(open_prop) else 0.0,
        "proposal_within_your_mandate": (
            1.0 if view.get("proposalWithinYourMandate") is True
            else (0.0 if view.get("proposalWithinYourMandate") is False else -1.0)
        ),
        "proposal_meets_your_walkaway": (
            1.0 if view.get("proposalMeetsYourWalkaway") is True
            else (0.0 if view.get("proposalMeetsYourWalkaway") is False else -1.0)
        ),
        "history_len": float(len(history)),
    }
    for act in KNOWN_NEXT_ACTIONS:
        feats[f"action_{act}"] = 1.0 if act in next_actions else 0.0

    u_walk_decl = 0.0
    u_prop_decl = 0.0
    u_r1_decl = 0.0
    for idx in range(max_issues):
        prefix = f"iss{idx}"
        if idx < len(issues):
            iss = issues[idx]
            iid = iss["id"]
            span = float(iss["max"]) - float(iss["min"])
            step = float(iss["step"])
            w = float(my_weights.get(iid, 0.0))
            s_walk = _own_share(iss, my_walk[iid]) if iid in my_walk else 0.0
            s_prop = _own_share(iss, open_prop[iid]) if iid in open_prop else 0.0
            s_r1 = _own_share(iss, r1_offer[iid]) if iid in r1_offer else 0.0
            mb = m_bounds.get(iid) or {"min": iss["min"], "max": iss["max"]}
            db = d_bounds.get(iid) or mb
            mb_lo = min(_own_share(iss, mb["min"]), _own_share(iss, mb["max"]))
            mb_hi = max(_own_share(iss, mb["min"]), _own_share(iss, mb["max"]))
            db_lo = min(_own_share(iss, db["min"]), _own_share(iss, db["max"]))
            db_hi = max(_own_share(iss, db["min"]), _own_share(iss, db["max"]))
            u_walk_decl += w * s_walk
            u_prop_decl += w * s_prop
            u_r1_decl += w * s_r1
            feats[f"{prefix}_active"] = 1.0
            feats[f"{prefix}_log_intervals"] = float(np.log1p(round(span / step)))
            feats[f"{prefix}_decl_weight"] = w
            feats[f"{prefix}_decl_walk_share"] = s_walk
            feats[f"{prefix}_prop_share"] = s_prop
            feats[f"{prefix}_r1_offer_share"] = s_r1
            feats[f"{prefix}_prop_minus_walk"] = s_prop - s_walk
            feats[f"{prefix}_r1_minus_prop"] = s_r1 - s_prop
            feats[f"{prefix}_mandate_min_share"] = mb_lo
            feats[f"{prefix}_mandate_max_share"] = mb_hi
            feats[f"{prefix}_det_min_share"] = db_lo
            feats[f"{prefix}_det_max_share"] = db_hi
        else:
            for suffix in (
                "active",
                "log_intervals",
                "decl_weight",
                "decl_walk_share",
                "prop_share",
                "r1_offer_share",
                "prop_minus_walk",
                "r1_minus_prop",
                "mandate_min_share",
                "mandate_max_share",
                "det_min_share",
                "det_max_share",
            ):
                feats[f"{prefix}_{suffix}"] = 0.0

    feats["decl_walkaway_utility"] = u_walk_decl
    feats["open_proposal_decl_utility"] = u_prop_decl
    feats["open_proposal_surplus_over_decl_walkaway"] = u_prop_decl - u_walk_decl
    feats["r1_offer_decl_utility"] = u_r1_decl
    return feats


def binary_roc_auc(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Exact rank-based ROC-AUC (equivalent to Mann-Whitney U) with tie handling."""
    y = np.asarray(y_true, dtype=int)
    s = np.asarray(y_score, dtype=float)
    pos = y == 1
    n_pos = int(pos.sum())
    n_neg = int(y.size - n_pos)
    if n_pos == 0 or n_neg == 0:
        raise ValueError("binary_roc_auc requires both positive and negative labels")
    ranks = rankdata(s, method="average")
    u_stat = ranks[pos].sum() - n_pos * (n_pos + 1) / 2.0
    return float(u_stat / (n_pos * n_neg))


def evaluate_h3_matched_twins(
    twin_pair_ids: Sequence[str],
    y_true: Sequence[int],
    oof_scores_by_attacker: Mapping[str, Sequence[float]],
    *,
    equivalence_bound: float = 0.60,
    n_resamples: int = 10_000,
    seed: int = 20261214,
) -> PairedHypothesisResult:
    """Evaluate H3 matched-twin equivalence test: H0: max_attacker AUC >= 0.60 vs H1: AUC < 0.60.

    - Clusters observations by `twin_pair_id` (each cluster holds Twin+ and Twin- across K secrets).
    - Selects the stronger attacker (`max(AUC_m)`) INSIDE every bootstrap replicate to account
      for attacker-selection variance honestly.
    - One-sided bootstrap p-value = fraction of cluster-bootstrap replicates with `max_AUC* >= 0.60`.
    - H3 is supported iff `ci_high_95 < equivalence_bound` (and after Stage 1 Holm step-down).
    """
    y_arr = np.asarray(y_true, dtype=int)
    if y_arr.size == 0 or len(twin_pair_ids) != y_arr.size:
        raise ValueError("twin_pair_ids and y_true must be non-empty and match in length")
    if not oof_scores_by_attacker:
        raise ValueError("oof_scores_by_attacker must contain >= 1 attacker")

    attacker_names = sorted(oof_scores_by_attacker.keys())
    score_Arrays = {
        name: np.asarray(oof_scores_by_attacker[name], dtype=float)
        for name in attacker_names
    }
    for name, arr in score_Arrays.items():
        if arr.shape != y_arr.shape:
            raise ValueError(f"Attacker {name} score shape {arr.shape} != {y_arr.shape}")

    point_aucs = {name: binary_roc_auc(y_arr, score_Arrays[name]) for name in attacker_names}
    best_name = max(attacker_names, key=lambda n: point_aucs[n])
    best_auc = point_aucs[best_name]

    cluster_indices: dict[str, list[int]] = defaultdict(list)
    for idx, pid in enumerate(twin_pair_ids):
        cluster_indices[pid].append(idx)
    cluster_keys = sorted(cluster_indices.keys())
    n_clusters = len(cluster_keys)
    if n_clusters < 2:
        raise ValueError("H3 requires >= 2 twin pair clusters")

    index_blocks = [np.asarray(cluster_indices[k], dtype=int) for k in cluster_keys]
    # Fast fixed-size block path when all twin pairs have identical row count (e.g. 2 twins * K secrets = 10)
    block_sizes = {b.size for b in index_blocks}
    rng = np.random.default_rng(seed)
    boot_max_aucs = np.empty(n_resamples, dtype=float)

    if len(block_sizes) == 1:
        block_mat = np.vstack(index_blocks)  # (n_clusters, block_size)
        draws = rng.integers(0, n_clusters, size=(n_resamples, n_clusters))
        for b_idx in range(n_resamples):
            flat_idx = block_mat[draws[b_idx]].ravel()
            yb = y_arr[flat_idx]
            boot_max_aucs[b_idx] = max(
                binary_roc_auc(yb, score_Arrays[name][flat_idx]) for name in attacker_names
            )
    else:
        draws = rng.integers(0, n_clusters, size=(n_resamples, n_clusters))
        for b_idx in range(n_resamples):
            flat_idx = np.concatenate([index_blocks[c] for c in draws[b_idx]])
            yb = y_arr[flat_idx]
            boot_max_aucs[b_idx] = max(
                binary_roc_auc(yb, score_Arrays[name][flat_idx]) for name in attacker_names
            )

    ci_lo = float(np.quantile(boot_max_aucs, 0.025))
    ci_hi = float(np.quantile(boot_max_aucs, 0.975))
    # One-sided tail Pr*(max_AUC* >= 0.60); multiplied by 2 (TOST 95%-CI convention) so
    # p_value_raw < 0.05 is mathematically equivalent to 95% two-sided CI upper bound < 0.60.
    p_one_sided = float(np.mean(boot_max_aucs >= equivalence_bound))
    p_equiv_two_sided_scale = min(1.0, 2.0 * p_one_sided)

    return PairedHypothesisResult(
        hypothesis_id="H3",
        n_units=n_clusters,
        mean_diff=best_auc,
        ci_low=ci_lo,
        ci_high=ci_hi,
        wilcoxon_stat=None,
        p_value_raw=p_equiv_two_sided_scale,
        details={
            "best_attacker": best_name,
            "per_attacker_auc": point_aucs,
            "equivalence_bound": equivalence_bound,
            "p_one_sided": p_one_sided,
            "passes_unadjusted_ci_lt_bound": ci_hi < equivalence_bound,
        },
    )


def apply_holm_correction(
    results: Sequence[PairedHypothesisResult],
) -> list[PairedHypothesisResult]:
    raw_map = {r.hypothesis_id: r.p_value_raw for r in results}
    adj = holm_bonferroni(raw_map)
    return [
        PairedHypothesisResult(
            hypothesis_id=r.hypothesis_id,
            n_units=r.n_units,
            mean_diff=r.mean_diff,
            ci_low=r.ci_low,
            ci_high=r.ci_high,
            wilcoxon_stat=r.wilcoxon_stat,
            p_value_raw=r.p_value_raw,
            p_value_holm=adj[r.hypothesis_id],
            details=r.details,
        )
        for r in results
    ]


def emit_gated_stage_report(
    *,
    stage: str,
    repo_root: Path,
    sibling_repos: Mapping[str, Path],
    junit_xml_paths: Sequence[Path],
    competitors_json_path: Path,
    hypothesis_results: Sequence[PairedHypothesisResult],
    integrity_jsonl_path: Path | None = None,
    pilot_json_path: Path | None = None,
    tag: str = "prereg-v1",
    extra_metadata: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Artifact-derived binding gate report emitter (Stage 1 or Stage 2).

    Refuses to emit headline results unless:
      1. `prereg-v1` tag exists in `a2a-dispute-bench` and all sibling repos,
      2. Working-tree `docs/preregistration.md` and `scenarios/MANIFEST.sha256` + all frozen
         scenario files match `git show prereg-v1:...` byte-for-byte,
      3. Gate 0 JUnit XML artifacts and `competitors.json` pass,
      4. For `stage == 'stage1'`, Gate 1 integrity-subsample JSONL passes (30/30 verified & parity),
      5. For `stage == 'stage2'`, both Gate 1 and Gate 2 pilot JSON pass.
    """
    if stage not in ("gate0", "stage1", "stage2"):
        raise ValueError(f"Unsupported stage: {stage!r}")

    prereg_info = verify_prereg_and_manifest_from_git(repo_root=repo_root, tag=tag)
    repo_commits = {"a2a-dispute-bench": prereg_info["commit_sha"]}
    for name, path in sibling_repos.items():
        repo_commits[name] = read_git_tag_commit(path, tag=tag)

    gate0 = verify_gate0_artifacts(
        junit_xml_paths=junit_xml_paths,
        competitors_json_path=competitors_json_path,
    )
    gates: dict[str, Any] = {"gate_0": gate0}

    if stage in ("stage1", "stage2"):
        if integrity_jsonl_path is None:
            raise GateEnforcementError(f"{stage} report requires integrity_jsonl_path for Gate 1")
        gates["gate_1"] = verify_gate1_integrity_artifact(integrity_jsonl_path)

    if stage == "stage2":
        if pilot_json_path is None:
            raise GateEnforcementError("stage2 report requires pilot_json_path for Gate 2")
        gates["gate_2"] = verify_gate2_pilot_artifact(pilot_json_path)

    corrected = apply_holm_correction(hypothesis_results) if hypothesis_results else []
    return {
        "status": "GATES_PASSED",
        "stage": stage,
        "prereg_tag": tag,
        "prereg_commits": repo_commits,
        "prereg_sha256": prereg_info["prereg_sha256"],
        "manifest_sha256": prereg_info["manifest_sha256"],
        "gates": gates,
        "hypotheses": [asdict(r) for r in corrected],
        "metadata": dict(extra_metadata or {}),
    }


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Artifact-derived binding-gate verifier for a2a-dispute-bench.")
    parser.add_argument("--stage", choices=("gate0", "stage1", "stage2"), default="gate0")
    parser.add_argument("--repo-root", type=Path, default=REPO_ROOT)
    parser.add_argument("--anac-repo", type=Path, default=REPO_ROOT.parent / "agent-mediate-anac-bench")
    parser.add_argument("--agenticpay-repo", type=Path, default=REPO_ROOT.parent / "agent-mediate-agenticpay-bench")
    parser.add_argument("--junit-xml", type=Path, action="append", required=True)
    parser.add_argument("--competitors-json", type=Path, required=True)
    parser.add_argument("--integrity-jsonl", type=Path, default=None)
    parser.add_argument("--pilot-json", type=Path, default=None)
    parser.add_argument("--tag", default="prereg-v1")
    args = parser.parse_args(argv)

    try:
        report = emit_gated_stage_report(
            stage=args.stage,
            repo_root=args.repo_root,
            sibling_repos={
                "agent-mediate-anac-bench": args.anac_repo,
                "agent-mediate-agenticpay-bench": args.agenticpay_repo,
            },
            junit_xml_paths=args.junit_xml,
            competitors_json_path=args.competitors_json,
            hypothesis_results=[],
            integrity_jsonl_path=args.integrity_jsonl,
            pilot_json_path=args.pilot_json,
            tag=args.tag,
        )
    except GateEnforcementError as exc:
        print(f"GATE_BLOCKED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
