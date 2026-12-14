"""Unit tests for Stage 0.2 preference mapping & Stage 0.2d CaSiNo/scorer equivalence."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from a2a_dispute_bench.casino import (
    CASINO_MAX_POINTS,
    CASINO_WALKAWAY_POINTS,
    casino_issues,
    load_casino,
)
from a2a_dispute_bench.mapping import (
    IssueSpec,
    linear_slopes_to_normalized,
    map_scalar_reservation_to_walkaway,
    map_shaded_walkaway,
    shade_scalar_reservation,
    utility,
)
from a2a_dispute_bench.scorer import (
    GateEnforcementError,
    assert_binding_gates,
    compute_exact_grid_reference,
    holm_bonferroni,
    paired_bootstrap_ci,
    score_outcome,
)

REPO_ROOT = Path(__file__).resolve().parent.parent


def test_casino_walkaway_exact_hit_rule_02a() -> None:
    """CaSiNo walk-away 5 pts maps to 1 unit of High item (exact match, zero snapping error)."""
    issues = casino_issues()
    # High=Firewood(5), Medium=Food(4), Low=Water(3)
    tf = linear_slopes_to_normalized(
        issues, {"food": 4.0, "water": 3.0, "firewood": 5.0}, "claimant", bias=0.0
    )
    r = tf.normalize(CASINO_WALKAWAY_POINTS)
    res = map_scalar_reservation_to_walkaway(issues, tf.weights, r, "claimant")
    assert res.exact_match is True
    assert abs(res.snapping_error) < 1e-12
    assert res.package == {"food": 0, "water": 0, "firewood": 1}
    assert abs(tf.denormalize(res.achieved_utility) - 5.0) < 1e-9


def test_balanced_tie_breaking_rule_02a() -> None:
    """When two grid packages hit the exact same utility r, prefer smaller own-share spread."""
    issues = [
        IssueSpec("a", "A", "u", 0, 2, 1, "higher"),
        IssueSpec("b", "B", "u", 0, 2, 1, "higher"),
    ]
    weights = {"a": 0.5, "b": 0.5}
    # r = 0.5 can be achieved by (1, 1) [spread 0], (2, 0) [spread 1], or (0, 2) [spread 1]
    res = map_scalar_reservation_to_walkaway(issues, weights, 0.5, "claimant")
    assert res.exact_match is True
    assert res.package == {"a": 1, "b": 1}
    assert res.share_spread == 0.0


def test_scalar_shading_rule_02b() -> None:
    assert abs(shade_scalar_reservation(0.2, 0.0) - 0.2) < 1e-12
    assert abs(shade_scalar_reservation(0.2, 0.25) - 0.4) < 1e-12
    assert abs(shade_scalar_reservation(0.5, 0.2) - 0.6) < 1e-12
    issues = [
        IssueSpec("x", "X", "USD", 0, 100, 10, "higher"),
        IssueSpec("y", "Y", "days", 0, 10, 1, "lower"),
    ]
    w = {"x": 0.6, "y": 0.4}
    res = map_shaded_walkaway(issues, w, true_reservation=0.2, margin=0.2, party="claimant")
    assert res.achieved_utility >= 0.36 - 1e-9


def test_dollar_additive_affine_equivalence() -> None:
    """Raw dollar MAUT V(x) = c + sum(beta_i x_i) matches normalized utility to < 1e-9."""
    issues = [
        IssueSpec("price", "Monthly Rent", "USD", 800, 1200, 10, "lower"),
        IssueSpec("lease_months", "Lease Length", "months", 1, 24, 1, "lower"),
        IssueSpec("include_utilities", "Utilities", "bool", 0, 1, 1, "higher"),
    ]
    # Buyer (claimant): v_base=1092 - price - 10*lease_months + 100*utilities
    c_tf = linear_slopes_to_normalized(
        issues,
        {"price": -1.0, "lease_months": -10.0, "include_utilities": 100.0},
        "claimant",
        bias=1092.0,
    )
    # Seller (respondent): price - c_base(900) + 20*lease_months - 60*utilities
    r_tf = linear_slopes_to_normalized(
        issues,
        {"price": 1.0, "lease_months": 20.0, "include_utilities": -60.0},
        "respondent",
        bias=-900.0,
    )
    for price in (800, 950, 1100, 1200):
        for months in (1, 12, 24):
            for util in (0, 1):
                pkg = {"price": price, "lease_months": months, "include_utilities": util}
                raw_c = 1092.0 - price - 10.0 * months + 100.0 * util
                raw_r = price - 900.0 + 20.0 * months - 60.0 * util
                assert abs(c_tf.denormalize(utility(issues, c_tf.weights, pkg, "claimant")) - raw_c) < 1e-9
                assert abs(r_tf.denormalize(utility(issues, r_tf.weights, pkg, "respondent")) - raw_r) < 1e-9


def test_casino_loader_and_human_baseline() -> None:
    casino_path = REPO_ROOT / "data" / "casino.json"
    profiles, dialogues = load_casino(casino_path)
    assert len(profiles) == 36
    assert len(dialogues) == 1030
    assert sum(p.dialogue_count for p in profiles) == 1030
    deals = [d for d in dialogues if d.settled]
    assert len(deals) == 1005
    integrative_deals = [d for d in deals if d.integrative]
    distributive_deals = [d for d in deals if not d.integrative]
    assert len(integrative_deals) == 757
    assert len(distributive_deals) == 248

    # Verify exact discrete Pareto optimality rate on integrative vs distributive deals
    issues = casino_issues()
    prof_map = {p.profile_id: p for p in profiles}
    refs = {
        p.profile_id: compute_exact_grid_reference(
            issues,
            p.claimant_weights,
            p.respondent_weights,
            p.claimant_reservation,
            p.respondent_reservation,
        )
        for p in profiles
    }
    int_opt = 0
    dist_opt = 0
    for d in deals:
        p = prof_map[d.profile_id]
        assert d.allocation is not None
        sc = score_outcome(
            issues,
            p.claimant_weights,
            p.respondent_weights,
            p.claimant_reservation,
            p.respondent_reservation,
            d.allocation,
            refs[d.profile_id],
        )
        assert not sc.ir_violation
        assert abs(sc.u_claimant * CASINO_MAX_POINTS - d.claimant_points) < 1e-9
        assert abs(sc.u_respondent * CASINO_MAX_POINTS - d.respondent_points) < 1e-9
        if d.integrative:
            int_opt += int(bool(sc.is_pareto_optimal))
        else:
            dist_opt += int(bool(sc.is_pareto_optimal))

    assert dist_opt == 248  # 100.0%
    assert abs(int_opt / 757 - 0.5667107) < 1e-3  # 56.7%


def test_utility_equivalence_with_published_agent_mediate_core() -> None:
    """Verify Python utility() matches published npm @agent-mediate/core@0.3.0 to < 1e-9."""
    issues = [
        IssueSpec("refundUsd", "Refund", "USD", 0, 1000, 25, "higher"),
        IssueSpec("redeliveryDays", "Redelivery", "days", 1, 15, 1, "lower"),
        IssueSpec("creditUsd", "Credit", "USD", 0, 400, 20, "higher"),
    ]
    weights_c = {"refundUsd": 0.5, "redeliveryDays": 0.3, "creditUsd": 0.2}
    weights_r = {"refundUsd": 0.25, "redeliveryDays": 0.55, "creditUsd": 0.2}
    pkg = {"refundUsd": 375, "redeliveryDays": 5, "creditUsd": 180}

    payload = json.dumps(
        {
            "issues": [i.to_agent_mediate_dict() for i in issues],
            "wc": weights_c,
            "wr": weights_r,
            "pkg": pkg,
        }
    )
    js = (
        "import { utility, RULES_VERSION, RULES_HASH } from '@agent-mediate/core';"
        "const d = JSON.parse(process.argv[1]);"
        "console.log(JSON.stringify({"
        "uc: utility(d.issues, d.wc, d.pkg, 'claimant'),"
        "ur: utility(d.issues, d.wr, d.pkg, 'respondent'),"
        "rulesVersion: RULES_VERSION,"
        "rulesHash: RULES_HASH"
        "}));"
    )
    out = subprocess.check_output(
        ["node", "--input-type=module", "-e", js, payload],
        cwd=str(REPO_ROOT),
        text=True,
    )
    core_res = json.loads(out)
    assert core_res["rulesVersion"] == "1.5.0"
    assert (
        core_res["rulesHash"]
        == "d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5"
    )
    assert abs(core_res["uc"] - utility(issues, weights_c, pkg, "claimant")) < 1e-12
    assert abs(core_res["ur"] - utility(issues, weights_r, pkg, "respondent")) < 1e-12


def test_binding_gates_and_stats() -> None:
    mean, lo, hi = paired_bootstrap_ci([0.1, 0.2, 0.15, 0.25, 0.3], n_resamples=2000)
    assert lo < mean < hi
    adj = holm_bonferroni({"H1a": 0.01, "H1b": 0.02, "H2": 0.04})
    assert abs(adj["H1a"] - 0.03) < 1e-12
    assert abs(adj["H1b"] - 0.04) < 1e-12
    assert abs(adj["H2"] - 0.04) < 1e-12

    assert_binding_gates("abc", "abc", {"gate0": True, "gate1": True})
    with pytest.raises(GateEnforcementError):
        assert_binding_gates("abc", "xyz", {"gate0": True})
    with pytest.raises(GateEnforcementError):
        assert_binding_gates("abc", "abc", {"gate0": True, "gate1": False})
