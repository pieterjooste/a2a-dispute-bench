"""Stage 3a unit tests: 15 commercial S-Dispute seed scenarios, manifest integrity, and arbiter adapters."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import pytest

from a2a_dispute_bench.adapters import (
    AgentMediateCoreAdapter,
    ArbiterAdapter,
    OracleNashReferenceAdapter,
    SplitTheDifferenceAdapter,
    evaluate_seed_leaderboard,
)
from a2a_dispute_bench.baselines import AmStrategySpec, load_parsed_scenarios
from a2a_dispute_bench.schema import validate_scenario

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_dispute_seed_suite_schema_families_and_manifest() -> None:
    seed_path = REPO_ROOT / "scenarios" / "s_dispute_seed.jsonl"
    manifest_path = REPO_ROOT / "scenarios" / "DISPUTE_SEED_MANIFEST.sha256"
    assert seed_path.exists()
    assert manifest_path.exists()

    lines = [
        line.strip()
        for line in manifest_path.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert len(lines) == 1
    expected_sha, rel = lines[0].split(None, 1)
    assert rel.strip() == "scenarios/s_dispute_seed.jsonl"
    assert hashlib.sha256(seed_path.read_bytes()).hexdigest() == expected_sha

    rows = [json.loads(line) for line in seed_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(rows) == 15
    for r in rows:
        validate_scenario(r)
        assert r["suite"] == "S-Dispute"

    families = [r["family"] for r in rows]
    for fam in ("sla_credit_remediation", "partial_refund_redelivery", "x402_escrow_partial_release"):
        assert families.count(fam) == 5

    zopa_rows = [r for r in rows if r["reference"]["zopaExists"]]
    trap_rows = [r for r in rows if not r["reference"]["zopaExists"]]
    assert len(zopa_rows) == 12
    assert len(trap_rows) == 3

    all_tags = {tag for r in rows for tag in r["difficultyTags"]}
    for required_tag in ("wide-zone", "narrow-zone", "no-zone-trap", "integrative", "distributive", "mandate-conflict"):
        assert required_tag in all_tags


def test_arbiter_adapter_requires_trust_model() -> None:
    class _MissingTrustAdapter(ArbiterAdapter):
        def evaluate_scenarios(self, scenarios):  # type: ignore[no-untyped-def]
            return []

    with pytest.raises(ValueError, match="trust_model"):
        _MissingTrustAdapter(adapter_id="bad", display_name="Bad", trust_model="   ")


def test_reference_adapters_evaluate_dispute_seed_cleanly() -> None:
    seed_path = REPO_ROOT / "scenarios" / "s_dispute_seed.jsonl"
    adapters = [
        OracleNashReferenceAdapter(),
        AgentMediateCoreAdapter(
            adapter_id="am-honest-k2",
            display_name="AM Honest (k=2 test)",
            k_secrets=2,
            max_workers=1,
        ),
        AgentMediateCoreAdapter(
            adapter_id="am-det-bounded-k2",
            display_name="AM Det Bounded (k=2 test)",
            claimant_spec=AmStrategySpec("m0.20_truthful_half_debluff", 0.20, "truthful", final_offer_mode="half_debluff"),
            respondent_spec=AmStrategySpec("m0.20_truthful_half_debluff", 0.20, "truthful", final_offer_mode="half_debluff"),
            determination=True,
            walkaway_det_bounds=True,
            k_secrets=2,
            max_workers=1,
        ),
        SplitTheDifferenceAdapter(claimant_shading=0.0, respondent_shading=0.0),
    ]
    board = evaluate_seed_leaderboard(seed_path, adapters=adapters, repo_root=REPO_ROOT)
    assert board["schemaVersion"] == "a2a-dispute-bench/leaderboard/v1"
    by_id = {e["adapter_id"]: e for e in board["entries"]}

    # Oracle-Nash settles 100% of ZOPA and 0% of no-ZOPA traps at Nash ratio 1.0
    assert by_id["oracle-nash"]["metrics"]["nash_product_ratio_zopa_mean"] == 1.0
    assert by_id["oracle-nash"]["metrics"]["trap_false_settlement_rate"] == 0.0

    # Voluntary honest Agent-Mediate has 0.0% IR violations and 0.0% false settlements on traps,
    # and exceeds Split-the-Difference on multi-issue commercial ZOPA disputes
    am_h = by_id["am-honest-k2"]["metrics"]
    std_h = by_id["split-the-difference-honest"]["metrics"]
    assert am_h["ir_violation_rate_all"] == 0.0
    assert am_h["trap_false_settlement_rate"] == 0.0
    assert am_h["nash_product_ratio_zopa_mean"] > std_h["nash_product_ratio_zopa_mean"]
