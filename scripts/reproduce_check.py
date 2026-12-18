#!/usr/bin/env python3
"""One-command reproducibility & integrity verifier across Stage 0, Stage 1, Stage 2, and Stage 3a."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from a2a_dispute_bench.adapters import evaluate_seed_leaderboard
from a2a_dispute_bench.analysis import (
    verify_gate1_integrity_artifact,
    verify_gate2_pilot_artifact,
    verify_prereg_and_manifest_from_git,
    read_git_tag_commit,
)
from a2a_dispute_bench.schema import validate_scenario

BENCH_ROOT = Path(__file__).resolve().parents[1]
ANAC_ROOT = BENCH_ROOT.parent / "agent-mediate-anac-bench"
AP_ROOT = BENCH_ROOT.parent / "agent-mediate-agenticpay-bench"


def _verify_manifest_file(repo_root: Path, manifest_rel: str) -> int:
    mpath = repo_root / manifest_rel
    checked = 0
    for line in mpath.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        expected, rel = s.split(None, 1)
        actual = hashlib.sha256((repo_root / rel.strip()).read_bytes()).hexdigest()
        if actual != expected:
            raise RuntimeError(f"SHA-256 mismatch on {rel}: expected {expected}, got {actual}")
        checked += 1
    return checked


def main() -> int:
    prereg = verify_prereg_and_manifest_from_git(repo_root=BENCH_ROOT, tag="prereg-v1")
    anac_sha = read_git_tag_commit(ANAC_ROOT, tag="prereg-v1")
    ap_sha = read_git_tag_commit(AP_ROOT, tag="prereg-v1")
    seed_checked = _verify_manifest_file(BENCH_ROOT, "scenarios/DISPUTE_SEED_MANIFEST.sha256")

    gate1 = verify_gate1_integrity_artifact(BENCH_ROOT / "results" / "stage1" / "integrity_subsample.jsonl")
    gate2 = verify_gate2_pilot_artifact(AP_ROOT / "results" / "stage2" / "gate2_pilot.json")

    s1_rep = json.loads((BENCH_ROOT / "results" / "stage1" / "stage1_gated_report.json").read_text(encoding="utf-8"))
    s2_rep = json.loads((BENCH_ROOT / "results" / "stage2" / "stage2_gated_report.json").read_text(encoding="utf-8"))
    if s1_rep.get("status") != "GATES_PASSED" or s2_rep.get("status") != "GATES_PASSED":
        raise RuntimeError("Stage 1 or Stage 2 gated report is not GATES_PASSED")

    seed_path = BENCH_ROOT / "scenarios" / "s_dispute_seed.jsonl"
    for line in seed_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            validate_scenario(json.loads(line))

    board = evaluate_seed_leaderboard(seed_path, repo_root=BENCH_ROOT)
    summary = {
        "status": "ALL_CHECKS_PASSED",
        "prereg_v1_commits": {
            "a2a-dispute-bench": prereg["commit_sha"],
            "agent-mediate-anac-bench": anac_sha,
            "agent-mediate-agenticpay-bench": ap_sha,
        },
        "prereg_sha256": prereg["prereg_sha256"],
        "frozen_manifest_sha256": prereg["manifest_sha256"],
        "dispute_seed_manifest_entries": seed_checked,
        "gate_1_verified_disputes": gate1["verified_disputes"],
        "gate_2_fixed_repetitions": gate2["fixed_repetitions"],
        "stage1_status": s1_rep["status"],
        "stage2_status": s2_rep["status"],
        "s_dispute_adapters_verified": len(board["entries"]),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
