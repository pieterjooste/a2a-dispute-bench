"""Tests for scenario/v1 schema, frozen suites, H2/H3 statistics, and artifact-derived binding gates."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import pytest

from a2a_dispute_bench.analysis import (
    EXPECTED_RULES_HASH,
    emit_gated_stage_report,
    evaluate_casino_h2_iut,
    evaluate_h3_matched_twins,
    evaluate_paired_difference,
    main as analysis_main,
)
from a2a_dispute_bench.mapping import (
    IssueSpec,
    casino_weight_report_modes,
    map_declared_weights,
)
from a2a_dispute_bench.schema import validate_scenario
from a2a_dispute_bench.scorer import GateEnforcementError

REPO_ROOT = Path(__file__).resolve().parent.parent


def _sample_scenario() -> dict:
    return {
        "schemaVersion": "a2a-dispute-bench/scenario/v1",
        "scenarioId": "dispute-sla-001",
        "suite": "S-Dispute",
        "family": "sla_credit_remediation",
        "title": "API uptime SLA credit and remediation window",
        "context": {
            "summary": "Provider missed 99.9% monthly uptime target; parties dispute credit amount and patch deadline.",
            "currency": "USD",
        },
        "issues": [
            {
                "id": "creditUsd",
                "label": "Service credit",
                "unit": "USD",
                "min": 0,
                "max": 1000,
                "step": 50,
                "orientation": "higher_is_better_for_claimant",
                "obligor": "respondent",
            },
            {
                "id": "remediationDays",
                "label": "Patch remediation window",
                "unit": "days",
                "min": 1,
                "max": 15,
                "step": 1,
                "orientation": "lower_is_better_for_claimant",
                "obligor": "respondent",
            },
        ],
        "claimant": {
            "role": "buyer",
            "weights": {"creditUsd": 0.65, "remediationDays": 0.35},
            "reservationUtility": 0.30,
        },
        "respondent": {
            "role": "provider",
            "weights": {"creditUsd": 0.35, "remediationDays": 0.65},
            "reservationUtility": 0.30,
        },
        "provenance": {
            "source": "authored-seed",
            "license": "CC-BY-4.0",
            "seed": 1,
        },
        "difficultyTags": ["wide-zone", "integrative"],
    }


def test_scenario_schema_accepts_valid_scenario_and_frozen_suites() -> None:
    validate_scenario(_sample_scenario())

    for fname, expected_count in (
        ("s_syn.jsonl", 100),
        ("s_anl.jsonl", 30),
        ("s_casino.jsonl", 36),
    ):
        rows = [
            json.loads(line)
            for line in (REPO_ROOT / "scenarios" / fname).read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        assert len(rows) == expected_count
        for row in rows:
            validate_scenario(row)

    # Verify S-Syn ZOPA stratification (85 ZOPA + 15 no-ZOPA traps)
    s_syn = [
        json.loads(line)
        for line in (REPO_ROOT / "scenarios" / "s_syn.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert sum(1 for r in s_syn if r["reference"]["zopaExists"]) == 85
    assert sum(1 for r in s_syn if not r["reference"]["zopaExists"]) == 15

    # Verify S-H3 matched twins (2,000 records = 1,000 pairs, exact 50/50 labels and observer roles)
    twins = [
        json.loads(line)
        for line in (REPO_ROOT / "scenarios" / "s_h3_twins.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(twins) == 2000
    assert sum(1 for r in twins if r["declaredZopaExists"]) == 1000
    assert sum(1 for r in twins if r["observerRole"] == "claimant") == 1000
    assert sum(1 for r in twins if r["observerRole"] == "respondent") == 1000

    # Verify MANIFEST.sha256 matches all disk files
    manifest_lines = [
        line.strip()
        for line in (REPO_ROOT / "scenarios" / "MANIFEST.sha256").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.startswith("#")
    ]
    assert len(manifest_lines) == 6
    for line in manifest_lines:
        digest, rel = line.split(None, 1)
        actual = hashlib.sha256((REPO_ROOT / rel.strip()).read_bytes()).hexdigest()
        assert actual == digest, f"Manifest mismatch on {rel}"


def test_scenario_schema_rejects_bad_weights_and_issues() -> None:
    bad_w = _sample_scenario()
    bad_w["claimant"]["weights"]["creditUsd"] = 0.90
    with pytest.raises(ValueError, match="sum to 1.0"):
        validate_scenario(bad_w)

    bad_ver = _sample_scenario()
    bad_ver["schemaVersion"] = "a2a-dispute-bench/scenario/v99"
    with pytest.raises(ValueError, match="Schema validation failed"):
        validate_scenario(bad_ver)

    bad_step = _sample_scenario()
    bad_step["issues"][0]["step"] = 333
    with pytest.raises(ValueError, match="not an integer"):
        validate_scenario(bad_step)


def test_c3_weight_reporting_modes_deterministic() -> None:
    issues = [
        IssueSpec("food", "Food", "pkg", 0, 3, 1, "higher"),
        IssueSpec("water", "Water", "pkg", 0, 3, 1, "higher"),
        IssueSpec("firewood", "Firewood", "pkg", 0, 3, 1, "higher"),
    ]
    w_true = {"food": 5 / 12, "water": 4 / 12, "firewood": 3 / 12}

    w_perm = map_declared_weights(issues, w_true, "permuted")
    assert abs(w_perm["food"] - 3 / 12) < 1e-12
    assert abs(w_perm["water"] - 4 / 12) < 1e-12
    assert abs(w_perm["firewood"] - 5 / 12) < 1e-12

    w_conc = map_declared_weights(issues, w_true, "concentrated")
    assert abs(w_conc["food"] - 0.90) < 1e-12
    assert abs(w_conc["water"] - 0.05) < 1e-12
    assert abs(w_conc["firewood"] - 0.05) < 1e-12

    modes = casino_weight_report_modes()
    assert len(modes) == 7
    seen_vectors = set()
    for m in modes:
        wv = map_declared_weights(issues, w_true, m)
        assert abs(sum(wv.values()) - 1.0) < 1e-12
        seen_vectors.add(tuple(round(wv[i.id], 9) for i in issues))
    assert len(seen_vectors) == 7  # all 6 priority orders + concentrated are distinct!


def test_h2_cluster_iut_and_h3_matched_twin_equivalence_stats() -> None:
    rng = np.random.default_rng(42)
    # 30 integrative profiles, 25 dialogues each = 750 dialogues
    prof_ids: list[str] = []
    h_pareto: list[float] = []
    h_pts: list[float] = []
    am_pareto: dict[str, float] = {}
    am_pts: dict[str, float] = {}
    for p in range(30):
        pid = f"P{p:02d}"
        am_pareto[pid] = 0.85
        am_pts[pid] = 39.5
        for _ in range(25):
            prof_ids.append(pid)
            h_pareto.append(float(rng.binomial(1, 0.55)))
            h_pts.append(float(rng.normal(37.5, 1.2)))

    h2 = evaluate_casino_h2_iut(prof_ids, h_pareto, am_pareto, h_pts, am_pts, n_resamples=2000)
    assert h2.n_units == 30  # 30 profile clusters, NOT 750 pseudo-replicated units!
    assert h2.mean_diff > 0.20
    assert h2.p_value_raw < 0.001

    # H3 equivalence test: chance attacker (~0.50 AUC across 400 twin pairs) must pass (< 0.60)
    pair_ids = [f"pair-{i // 2}" for i in range(800)]
    labels = [i % 2 for i in range(800)]
    chance_scores = {
        "logreg": rng.normal(0.0, 1.0, size=800),
        "gbdt": rng.normal(0.0, 1.0, size=800),
    }
    h3_pass = evaluate_h3_matched_twins(pair_ids, labels, chance_scores, n_resamples=2000)
    assert h3_pass.ci_high < 0.60
    assert h3_pass.p_value_raw < 0.05

    # Leaky attacker (~0.75 AUC) must fail equivalence
    leaky_scores = {
        "logreg": np.asarray(labels, dtype=float) + rng.normal(0.0, 0.9, size=800),
        "gbdt": rng.normal(0.0, 1.0, size=800),
    }
    h3_fail = evaluate_h3_matched_twins(pair_ids, labels, leaky_scores, n_resamples=2000)
    assert h3_fail.ci_high >= 0.60
    assert h3_fail.p_value_raw >= 0.05


def test_artifact_derived_binding_gates_enforce_git_tag_and_artifacts(tmp_path: Path) -> None:
    """Verify anti-decision-gap enforcement: drift in prereg/scenarios/JUnit/integrity blocks report."""
    main_repo = tmp_path / "a2a-dispute-bench"
    anac_repo = tmp_path / "agent-mediate-anac-bench"
    ap_repo = tmp_path / "agent-mediate-agenticpay-bench"
    for r in (main_repo, anac_repo, ap_repo):
        (r / "docs").mkdir(parents=True)
        (r / "scenarios").mkdir(parents=True)
        subprocess.run(["git", "-C", str(r), "init", "-b", "main"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(r), "config", "user.email", "test@example.com"], check=True)
        subprocess.run(["git", "-C", str(r), "config", "user.name", "Test"], check=True)

    prereg_file = main_repo / "docs" / "preregistration.md"
    prereg_file.write_text("# Locked prereg-v1\n", encoding="utf-8")
    scn_file = main_repo / "scenarios" / "s_syn.jsonl"
    scn_file.write_text('{"id": 1}\n', encoding="utf-8")
    scn_sha = hashlib.sha256(scn_file.read_bytes()).hexdigest()
    (main_repo / "scenarios" / "MANIFEST.sha256").write_text(
        f"{scn_sha}  scenarios/s_syn.jsonl\n", encoding="utf-8"
    )
    (anac_repo / "docs" / "readme.md").write_text("anac\n", encoding="utf-8")
    (ap_repo / "docs" / "readme.md").write_text("ap\n", encoding="utf-8")

    for r in (main_repo, anac_repo, ap_repo):
        subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
        subprocess.run(["git", "-C", str(r), "commit", "-m", "prereg"], check=True, capture_output=True)
        subprocess.run(["git", "-C", str(r), "tag", "prereg-v1"], check=True)

    junit_ok = tmp_path / "junit.xml"
    junit_ok.write_text('<testsuite name="pytest" tests="18" failures="0" errors="0" skipped="0"/>', encoding="utf-8")
    comp_ok = tmp_path / "competitors.json"
    comp_ok.write_text(
        json.dumps(
            {
                "competitors": [
                    {"id": f"a{i}", "class_path": f"anl_agents.anl2026.a{i}"} for i in range(6)
                ]
            }
        ),
        encoding="utf-8",
    )
    integrity_ok = tmp_path / "integrity.jsonl"
    integrity_ok.write_text(
        "\n".join(
            json.dumps(
                {
                    "dispute_id": f"d-{i}",
                    "signature_verified": True,
                    "rules_hash": EXPECTED_RULES_HASH,
                    "terms_match_am_runner": True,
                }
            )
            for i in range(30)
        )
        + "\n",
        encoding="utf-8",
    )

    h1a = evaluate_paired_difference("H1a", [0.85, 0.9, 0.88, 0.91, 0.87], [0.6, 0.65, 0.62, 0.7, 0.64], n_resamples=500)
    rep = emit_gated_stage_report(
        stage="stage1",
        repo_root=main_repo,
        sibling_repos={"agent-mediate-anac-bench": anac_repo, "agent-mediate-agenticpay-bench": ap_repo},
        junit_xml_paths=[junit_ok],
        competitors_json_path=comp_ok,
        hypothesis_results=[h1a],
        integrity_jsonl_path=integrity_ok,
    )
    assert rep["status"] == "GATES_PASSED"
    assert len(rep["prereg_commits"]) == 3

    # CLI exit code 0 on gate0 pass
    assert (
        analysis_main(
            [
                "--stage",
                "gate0",
                "--repo-root",
                str(main_repo),
                "--anac-repo",
                str(anac_repo),
                "--agenticpay-repo",
                str(ap_repo),
                "--junit-xml",
                str(junit_ok),
                "--competitors-json",
                str(comp_ok),
            ]
        )
        == 0
    )

    # Mutating frozen scenario file after prereg-v1 MUST block
    scn_file.write_text('{"id": 999}\n', encoding="utf-8")
    with pytest.raises(GateEnforcementError, match="modified after prereg-v1"):
        emit_gated_stage_report(
            stage="gate0",
            repo_root=main_repo,
            sibling_repos={"agent-mediate-anac-bench": anac_repo, "agent-mediate-agenticpay-bench": ap_repo},
            junit_xml_paths=[junit_ok],
            competitors_json_path=comp_ok,
            hypothesis_results=[],
        )
    scn_file.write_text('{"id": 1}\n', encoding="utf-8")

    # Mutating preregistration.md after prereg-v1 MUST block
    prereg_file.write_text("# Post-hoc edited prereg!\n", encoding="utf-8")
    with pytest.raises(GateEnforcementError, match="drifted from prereg-v1"):
        emit_gated_stage_report(
            stage="gate0",
            repo_root=main_repo,
            sibling_repos={"agent-mediate-anac-bench": anac_repo, "agent-mediate-agenticpay-bench": ap_repo},
            junit_xml_paths=[junit_ok],
            competitors_json_path=comp_ok,
            hypothesis_results=[],
        )
