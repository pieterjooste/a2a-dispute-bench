"""Unit tests for Stage 1 neutral baselines, batch deduplication, and Gate 1 case stratification."""

from __future__ import annotations

from pathlib import Path

from a2a_dispute_bench.baselines import (
    AmBatchRunner,
    AmStrategySpec,
    build_party_strategy_payload,
    load_parsed_scenarios,
    make_am_job,
    run_oracle_nash,
    run_split_the_difference,
    snap_nearest_even,
)
from a2a_dispute_bench.integrity import select_30_integrity_cases
from a2a_dispute_bench.mapping import IssueSpec

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_oracle_nash_and_split_the_difference_on_s_syn() -> None:
    s_syn = load_parsed_scenarios(REPO_ROOT / "scenarios" / "s_syn.jsonl")
    assert len(s_syn) == 100

    # Even half-step snapping check (0..3 grid, step=1: 0.5 -> 0, 1.5 -> 2, 2.5 -> 2)
    iss = IssueSpec("x", "X", "u", 0, 3, 1, "higher")
    assert snap_nearest_even(iss, 0.5) == 0
    assert snap_nearest_even(iss, 1.5) == 2
    assert snap_nearest_even(iss, 2.5) == 2

    # ZOPA-positive 1D scenario syn-001 must settle at Nash ratio 1.0 under Oracle-Nash
    pkg_on, sc_on, _ = run_oracle_nash(s_syn[0])
    assert pkg_on is not None
    assert sc_on.settled is True
    assert abs((sc_on.nash_product_ratio or 0.0) - 1.0) < 1e-9

    # No-ZOPA trap syn-086 must not settle under Oracle-Nash or truthful Split-the-Difference
    trap = s_syn[85]
    assert trap.ref.zopa_exists is False
    pkg_trap_on, sc_trap_on, _ = run_oracle_nash(trap)
    pkg_trap_std, sc_trap_std, _ = run_split_the_difference(trap)
    assert pkg_trap_on is None and not sc_trap_on.settled
    assert pkg_trap_std is None and not sc_trap_std.settled


def test_am_batch_runner_dedup_and_30_case_stratification() -> None:
    s_syn = load_parsed_scenarios(REPO_ROOT / "scenarios" / "s_syn.jsonl")
    cases = select_30_integrity_cases(s_syn)
    assert len(cases) == 30
    issue_counts = {len(c["scenario"].specs) for c in cases}
    assert issue_counts == {1, 2, 3, 4, 5}

    # On 1D syn-001, truthful vs concentrated produce identical job payloads and must return identical terms
    scn_1d = s_syn[0]
    s_truth = build_party_strategy_payload(scn_1d, "claimant", AmStrategySpec("t", 0.0, "truthful"))
    s_conc = build_party_strategy_payload(scn_1d, "claimant", AmStrategySpec("c", 0.0, "concentrated"))
    r_truth = build_party_strategy_payload(scn_1d, "respondent", AmStrategySpec("rt", 0.0, "truthful"))
    j1 = make_am_job(job_id="j1", scn=scn_1d, secret_index=0, claimant_strategy=s_truth, respondent_strategy=r_truth)
    j2 = make_am_job(job_id="j2", scn=scn_1d, secret_index=0, claimant_strategy=s_conc, respondent_strategy=r_truth)
    runner = AmBatchRunner(max_workers=1)
    res = runner.run_jobs([j1, j2])
    assert len(res) == 2
    assert res[0]["jobId"] == "j1" and res[1]["jobId"] == "j2"
    assert res[0]["terms"] == res[1]["terms"]
