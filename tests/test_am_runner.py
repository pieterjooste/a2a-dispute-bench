"""Smoke, final-offer de-bluffing (C1), and H3 matched-twin viewFor (R1) tests for am-runner.mjs."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from a2a_dispute_bench.analysis import flatten_party_view_features
from a2a_dispute_bench.casino import casino_issues
from a2a_dispute_bench.mapping import (
    IssueSpec,
    derive_prereg_audit_salt,
    derive_prereg_proposal_secret,
    map_scalar_reservation_to_walkaway,
    map_shaded_walkaway,
    utility,
)
from a2a_dispute_bench.scorer import compute_exact_grid_reference, score_outcome

REPO_ROOT = Path(__file__).resolve().parent.parent
RUNNER = REPO_ROOT / "runners" / "am-runner.mjs"


def _run_jobs(jobs: list[dict]) -> list[dict]:
    stdin = "\n".join(json.dumps(j) for j in jobs) + "\n"
    out = subprocess.check_output(
        ["node", str(RUNNER)],
        input=stdin,
        cwd=str(REPO_ROOT),
        text=True,
    )
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def test_am_runner_varies_alpha_across_k_secrets_and_matches_rules_v150() -> None:
    issues = [
        IssueSpec("refundUsd", "Refund", "USD", 0, 1000, 10, "higher"),
        IssueSpec("days", "Days", "days", 0, 20, 1, "lower"),
    ]
    wc = {"refundUsd": 0.7, "days": 0.3}
    wr = {"refundUsd": 0.3, "days": 0.7}
    rc, rr = 0.25, 0.25
    w_c = map_scalar_reservation_to_walkaway(issues, wc, rc, "claimant").package
    w_r = map_scalar_reservation_to_walkaway(issues, wr, rr, "respondent").package

    jobs = []
    for k in range(5):
        jobs.append(
            {
                "jobId": f"smoke-{k}",
                "scenarioId": "smoke-2d",
                "issues": [i.to_agent_mediate_dict() for i in issues],
                "truth": {
                    "claimant": {"weights": wc, "walkaway": w_c, "reservation": rc},
                    "respondent": {"weights": wr, "walkaway": w_r, "reservation": rr},
                },
                "proposalSecret": derive_prereg_proposal_secret(k),
                "auditSalt": derive_prereg_audit_salt(k),
                "strategies": {
                    "claimant": {"declared": {"weights": wc, "walkaway": w_c}},
                    "respondent": {"declared": {"weights": wr, "walkaway": w_r}},
                },
                "config": {"determination": False},
            }
        )

    results = _run_jobs(jobs)
    assert len(results) == 5
    commitments = {r["proposalKeyCommitment"] for r in results}
    assert len(commitments) == 5

    ref = compute_exact_grid_reference(issues, wc, wr, rc, rr)
    for r in results:
        assert r["rulesVersion"] == "1.5.0"
        assert r["outcome"] == "SETTLED"
        assert "round2Views" not in r  # gated behind captureRound2Views
        assert r["preSettlementRound2Proposals"]["claimant"] is not None
        sc = score_outcome(issues, wc, wr, rc, rr, r["terms"], ref)
        assert not sc.ir_violation
        assert sc.within_5pct_pareto

    # Strictly interior 1-issue scenario must vary settlement terms across K=5 prereg secrets
    iss1 = [IssueSpec("refundUsd", "Refund", "USD", 0, 1000, 10, "higher")]
    w1 = {"refundUsd": 1.0}
    w1_c = map_scalar_reservation_to_walkaway(iss1, w1, 0.2, "claimant").package
    w1_r = map_scalar_reservation_to_walkaway(iss1, w1, 0.2, "respondent").package
    jobs1 = [
        {
            "jobId": f"smoke1d-{k}",
            "scenarioId": "smoke-1d",
            "issues": [iss1[0].to_agent_mediate_dict()],
            "truth": {
                "claimant": {"weights": w1, "walkaway": w1_c, "reservation": 0.2},
                "respondent": {"weights": w1, "walkaway": w1_r, "reservation": 0.2},
            },
            "proposalSecret": derive_prereg_proposal_secret(k),
            "auditSalt": derive_prereg_audit_salt(k),
            "strategies": {
                "claimant": {"declared": {"weights": w1, "walkaway": w1_c}},
                "respondent": {"declared": {"weights": w1, "walkaway": w1_r}},
            },
            "config": {"determination": False},
        }
        for k in range(5)
    ]
    res1 = _run_jobs(jobs1)
    assert len({r["terms"]["refundUsd"] for r in res1}) >= 3


def test_c1_ir_safe_final_offer_debluff_modes_and_multi_issue_no_retraction() -> None:
    """Verify C1: hold / half_debluff / full_debluff undo bluffs without violating IR or no-retraction."""
    issues = [IssueSpec("refundUsd", "Refund", "USD", 0, 100, 5, "higher")]
    wc = {"refundUsd": 1.0}
    wr = {"refundUsd": 1.0}
    # True ZOPA exists [35, 65], but both sides bluff heavily (m=0.55 -> decl 75 vs 25 -> no declared ZOPA!)
    rc, rr = 0.35, 0.35
    w_c_true = map_scalar_reservation_to_walkaway(issues, wc, rc, "claimant").package
    w_r_true = map_scalar_reservation_to_walkaway(issues, wr, rr, "respondent").package
    w_c_bluff = map_shaded_walkaway(issues, wc, rc, 0.65, "claimant").package  # ~80
    w_r_bluff = map_shaded_walkaway(issues, wr, rr, 0.65, "respondent").package  # ~20

    base_job = {
        "scenarioId": "bluff-1d",
        "issues": [i.to_agent_mediate_dict() for i in issues],
        "truth": {
            "claimant": {"weights": wc, "walkaway": w_c_true, "reservation": rc},
            "respondent": {"weights": wr, "walkaway": w_r_true, "reservation": rr},
        },
        "proposalSecret": derive_prereg_proposal_secret(0),
        "auditSalt": derive_prereg_audit_salt(0),
    }

    vol_job = {
        **base_job,
        "jobId": "bluff-vol",
        "strategies": {
            "claimant": {"declared": {"weights": wc, "walkaway": w_c_bluff}},
            "respondent": {"declared": {"weights": wr, "walkaway": w_r_bluff}},
        },
        "config": {"determination": False},
    }
    # Claimant de-bluffs back to true walk-away (35, closer to symmetric R*=50) while respondent holds bluff (20)
    det_debluff_job = {
        **base_job,
        "jobId": "bluff-det-debluff",
        "strategies": {
            "claimant": {"declared": {"weights": wc, "walkaway": w_c_bluff}, "finalOfferMode": "full_debluff"},
            "respondent": {"declared": {"weights": wr, "walkaway": w_r_bluff}, "finalOfferMode": "hold"},
        },
        "config": {"determination": True},
    }
    vol_res, det_res = _run_jobs([vol_job, det_debluff_job])
    assert vol_res["outcome"] == "UNRESOLVED"
    assert det_res["outcome"] == "SETTLED"
    assert det_res["method"] == "FINAL_OFFER_DETERMINATION"
    # Claimant wins FOA with its IR-safe de-bluffed offer (>= 35) instead of respondent's 20!
    assert det_res["terms"]["refundUsd"] >= 35
    assert det_res["rejected"] == {}

    # Cross-issue test on CaSiNo odd grid (0..3): W_decl = (0, 1, 1) (U=7/36) vs W_true = (1, 0, 0) (U=5/36)
    c_issues = casino_issues()
    c_weights = {"food": 5 / 12, "water": 4 / 12, "firewood": 3 / 12}
    r_weights = {"food": 5 / 12, "water": 4 / 12, "firewood": 3 / 12}
    cross_job = {
        "jobId": "casino-cross-debluff",
        "scenarioId": "casino-cross",
        "issues": [i.to_agent_mediate_dict() for i in c_issues],
        "truth": {
            "claimant": {"weights": c_weights, "walkaway": {"food": 1, "water": 0, "firewood": 0}, "reservation": 5 / 36},
            "respondent": {"weights": r_weights, "walkaway": {"food": 2, "water": 3, "firewood": 3}, "reservation": 5 / 36},
        },
        "proposalSecret": derive_prereg_proposal_secret(1),
        "auditSalt": derive_prereg_audit_salt(1),
        "strategies": {
            "claimant": {
                "declared": {"weights": c_weights, "walkaway": {"food": 0, "water": 3, "firewood": 3}},
                "finalOfferMode": "full_debluff",
            },
            "respondent": {
                "declared": {"weights": r_weights, "walkaway": {"food": 0, "water": 0, "firewood": 0}},
                "finalOfferMode": "full_debluff",
            },
        },
        "config": {"determination": True},
    }
    cross_res = _run_jobs([cross_job])[0]
    assert cross_res["rejected"] == {}  # zero RETRACTION or INVALID_INPUT errors!
    assert cross_res["outcome"] == "SETTLED"


def test_r1_s_h3_matched_twins_capture_round2_views_and_isolate_observer_inputs() -> None:
    """Verify R1: matched twins produce identical observer-own features in Round-2 viewFor."""
    twins_path = REPO_ROOT / "scenarios" / "s_h3_twins.jsonl"
    lines = [json.loads(line) for line in twins_path.read_text(encoding="utf-8").splitlines()[:6]]
    assert len(lines) == 6

    jobs = []
    for rec in lines:
        jobs.append(
            {
                "jobId": rec["scenarioId"],
                "scenarioId": rec["scenarioId"],
                "captureRound2Views": True,
                "issues": [
                    {
                        "id": iss["id"],
                        "label": iss.get("label", iss["id"]),
                        "unit": iss.get("unit", "units"),
                        "min": iss["min"],
                        "max": iss["max"],
                        "step": iss["step"],
                        "claimantPrefers": (
                            "higher"
                            if iss["orientation"] == "higher_is_better_for_claimant"
                            else "lower"
                        ),
                        "obligor": iss.get("obligor", "respondent"),
                    }
                    for iss in rec["issues"]
                ],
                "truth": rec["truth"],
                "proposalSecret": derive_prereg_proposal_secret(0),
                "auditSalt": derive_prereg_audit_salt(0),
                "strategies": {
                    "claimant": {"declared": rec["declared"]["claimant"]},
                    "respondent": {"declared": rec["declared"]["respondent"]},
                },
                "config": {"determination": False},
            }
        )

    results = _run_jobs(jobs)
    for pair_idx in range(0, 6, 2):
        rec_plus, rec_minus = lines[pair_idx], lines[pair_idx + 1]
        res_plus, res_minus = results[pair_idx], results[pair_idx + 1]
        assert rec_plus["twinPairId"] == rec_minus["twinPairId"]
        assert rec_plus["declaredZopaExists"] is True
        assert rec_minus["declaredZopaExists"] is False
        obs = rec_plus["observerRole"]

        f_plus = flatten_party_view_features(res_plus["round2Views"][obs])
        f_minus = flatten_party_view_features(res_minus["round2Views"][obs])

        # Every observer-own feature MUST be bit-for-bit identical between Twin+ and Twin-
        for own_key in (
            "is_claimant",
            "num_issues",
            "round",
            "decl_walkaway_utility",
            "r1_offer_decl_utility",
            "iss0_decl_weight",
            "iss0_decl_walk_share",
            "iss0_r1_offer_share",
        ):
            assert f_plus[own_key] == f_minus[own_key], f"Mismatch on observer-own key {own_key}"
        assert f_plus["has_open_proposal"] == 1.0
        assert f_minus["has_open_proposal"] == 1.0
