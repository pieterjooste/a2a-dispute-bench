#!/usr/bin/env python3
"""Deterministic generator for Stage 3a commercial A2A post-contract dispute seed suite (`S-Dispute`).

Emits:
- `scenarios/s_dispute_seed.jsonl` (`15` scenarios = `5` per family across `sla_credit_remediation`,
  `partial_refund_redelivery`, and `x402_escrow_partial_release`; `12` ZOPA-positive + `3` no-zone traps).
- `scenarios/DISPUTE_SEED_MANIFEST.sha256` (separate from frozen `prereg-v1` `scenarios/MANIFEST.sha256`,
  which is NEVER modified).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from a2a_dispute_bench.mapping import map_scalar_reservation_to_walkaway
from a2a_dispute_bench.schema import scenario_to_issue_specs, validate_scenario
from a2a_dispute_bench.scorer import compute_exact_grid_reference

REPO_ROOT = Path(__file__).resolve().parents[1]


def _raw_specs() -> list[dict[str, Any]]:
    return [
        # =====================================================================
        # Family 1: SLA Credit + Remediation (`sla_credit_remediation`, 5)
        # =====================================================================
        {
            "scenarioId": "dispute-sla-001",
            "family": "sla_credit_remediation",
            "title": "Inference API Uptime Breach — SLA Credit vs. Hotfix Remediation Window",
            "context": {
                "summary": "Inference provider dropped to 99.12% monthly availability (below 99.9% SLA); buyer agent demands service credit and rapid patch deployment.",
                "contractRef": "contract:a2a:sla-inference-2026-01",
                "disputeTrigger": "HTTP 503 burst exceeding monthly error budget by 6.4x",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "creditUsd",
                    "label": "SLA service credit",
                    "unit": "USD",
                    "min": 0,
                    "max": 1000,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "remediationDays",
                    "label": "Hotfix deployment deadline",
                    "unit": "days",
                    "min": 1,
                    "max": 15,
                    "step": 1,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"creditUsd": 0.35, "remediationDays": 0.65},
                "reservationUtility": 0.32,
            },
            "respondent": {
                "role": "provider_agent",
                "weights": {"creditUsd": 0.70, "remediationDays": 0.30},
                "reservationUtility": 0.28,
            },
            "difficultyTags": ["wide-zone", "integrative", "asymmetric-weights"],
            "seed": 3001,
        },
        {
            "scenarioId": "dispute-sla-002",
            "family": "sla_credit_remediation",
            "title": "Multi-Region Agent Gateway p99 Latency Breach — Credit, Burst Quota & Postmortem",
            "context": {
                "summary": "Gateway p99 tool-routing latency exceeded 450ms SLA for 18 hours; parties negotiate credit, temporary burst RPM bonus, and root-cause analysis turnaround.",
                "contractRef": "contract:a2a:sla-gateway-2026-02",
                "disputeTrigger": "Signed telemetry log showing 18h p99 > 450ms in eu-west",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "creditUsd",
                    "label": "SLA credit",
                    "unit": "USD",
                    "min": 100,
                    "max": 600,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "burstRpmBonus",
                    "label": "30-day burst rate-limit bonus",
                    "unit": "RPM",
                    "min": 0,
                    "max": 500,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "rcaDeliveryHours",
                    "label": "Signed postmortem delivery window",
                    "unit": "hours",
                    "min": 12,
                    "max": 72,
                    "step": 12,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"creditUsd": 0.30, "burstRpmBonus": 0.50, "rcaDeliveryHours": 0.20},
                "reservationUtility": 0.52,
            },
            "respondent": {
                "role": "provider_agent",
                "weights": {"creditUsd": 0.60, "burstRpmBonus": 0.15, "rcaDeliveryHours": 0.25},
                "reservationUtility": 0.44,
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights"],
            "seed": 3002,
        },
        {
            "scenarioId": "dispute-sla-003",
            "family": "sla_credit_remediation",
            "title": "Single-Issue Monthly Uptime Penalty Settlement",
            "context": {
                "summary": "Disputed outage exclusion window (scheduled vs. unscheduled maintenance) leaves a 1D dollar credit claim.",
                "contractRef": "contract:a2a:sla-uptime-2026-03",
                "disputeTrigger": "Ambiguous maintenance notice timestamp",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "creditUsd",
                    "label": "Disputed SLA credit",
                    "unit": "USD",
                    "min": 0,
                    "max": 2000,
                    "step": 25,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                }
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"creditUsd": 1.0},
                "reservationUtility": 0.30,
            },
            "respondent": {
                "role": "provider_agent",
                "weights": {"creditUsd": 1.0},
                "reservationUtility": 0.35,
            },
            "difficultyTags": ["wide-zone", "distributive", "zero-sum"],
            "seed": 3003,
        },
        {
            "scenarioId": "dispute-sla-004",
            "family": "sla_credit_remediation",
            "title": "Enterprise Tool-Calling Incident with Tight Principal Mandate Caps",
            "context": {
                "summary": "Schema regression broke downstream tool invocations; both principals impose strict per-issue mandate caps on credit and engineering turnaround.",
                "contractRef": "contract:a2a:sla-enterprise-2026-04",
                "disputeTrigger": "Breaking JSON schema patch on /v2/tools",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "creditUsd",
                    "label": "Incident credit",
                    "unit": "USD",
                    "min": 0,
                    "max": 1200,
                    "step": 100,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "remediationHours",
                    "label": "Rollback/patch SLA",
                    "unit": "hours",
                    "min": 4,
                    "max": 48,
                    "step": 4,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "dedicatedSupportDays",
                    "label": "Dedicated on-call coverage",
                    "unit": "days",
                    "min": 0,
                    "max": 30,
                    "step": 5,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"creditUsd": 0.35, "remediationHours": 0.45, "dedicatedSupportDays": 0.20},
                "reservationUtility": 0.48,
                "mandateBounds": {
                    "creditUsd": {"min": 200, "max": 1200},
                    "remediationHours": {"min": 4, "max": 32},
                    "dedicatedSupportDays": {"min": 0, "max": 30},
                },
            },
            "respondent": {
                "role": "provider_agent",
                "weights": {"creditUsd": 0.55, "remediationHours": 0.30, "dedicatedSupportDays": 0.15},
                "reservationUtility": 0.42,
                "mandateBounds": {
                    "creditUsd": {"min": 0, "max": 800},
                    "remediationHours": {"min": 12, "max": 48},
                    "dedicatedSupportDays": {"min": 0, "max": 30},
                },
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights", "mandate-conflict"],
            "seed": 3004,
        },
        {
            "scenarioId": "dispute-sla-005",
            "family": "sla_credit_remediation",
            "title": "Irreconcilable Regulated-Workload SLA Breach (No-ZOPA Trap)",
            "context": {
                "summary": "Regulated healthcare buyer requires near-maximum credit and sub-6h hotfix, exceeding provider's total contract margin.",
                "contractRef": "contract:a2a:sla-trap-2026-05",
                "disputeTrigger": "HIPAA audit log gap during failover",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "creditUsd",
                    "label": "SLA credit",
                    "unit": "USD",
                    "min": 0,
                    "max": 800,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "remediationHours",
                    "label": "Hotfix completion hours",
                    "unit": "hours",
                    "min": 2,
                    "max": 24,
                    "step": 2,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"creditUsd": 0.55, "remediationHours": 0.45},
                "reservationUtility": 0.78,
            },
            "respondent": {
                "role": "provider_agent",
                "weights": {"creditUsd": 0.60, "remediationHours": 0.40},
                "reservationUtility": 0.68,
            },
            "difficultyTags": ["no-zone-trap", "integrative"],
            "seed": 3005,
        },
        # =====================================================================
        # Family 2: Partial Refund + Redelivery (`partial_refund_redelivery`, 5)
        # =====================================================================
        {
            "scenarioId": "dispute-refund-001",
            "family": "partial_refund_redelivery",
            "title": "Corrupted Structured Dataset Batch — Partial Refund vs. Clean Redelivery SLA",
            "context": {
                "summary": "18% of delivered JSONL records failed foreign-key checks; buyer values rapid clean redelivery while data vendor prefers redelivering quickly over refunding cash.",
                "contractRef": "contract:a2a:refund-dataset-2026-01",
                "disputeTrigger": "Automated schema validator rejected 18,420 / 100,000 rows",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "refundUsd",
                    "label": "Partial cash refund",
                    "unit": "USD",
                    "min": 0,
                    "max": 500,
                    "step": 25,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "redeliveryHours",
                    "label": "Clean batch redelivery deadline",
                    "unit": "hours",
                    "min": 2,
                    "max": 26,
                    "step": 2,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"refundUsd": 0.25, "redeliveryHours": 0.75},
                "reservationUtility": 0.35,
            },
            "respondent": {
                "role": "vendor_agent",
                "weights": {"refundUsd": 0.75, "redeliveryHours": 0.25},
                "reservationUtility": 0.30,
            },
            "difficultyTags": ["wide-zone", "integrative", "asymmetric-weights"],
            "seed": 3006,
        },
        {
            "scenarioId": "dispute-refund-002",
            "family": "partial_refund_redelivery",
            "title": "Autonomous Code-Migration Defect — Refund, Redelivery & Test Coverage Guarantee",
            "context": {
                "summary": "Coding agent delivered repository migration with failing integration tests; parties negotiate partial refund, redelivery window, and verified coverage threshold.",
                "contractRef": "contract:a2a:refund-codemig-2026-02",
                "disputeTrigger": "CI test suite exited with 14 integration failures",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "refundUsd",
                    "label": "Partial fee refund",
                    "unit": "USD",
                    "min": 0,
                    "max": 800,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "redeliveryHours",
                    "label": "Patched PR redelivery window",
                    "unit": "hours",
                    "min": 4,
                    "max": 36,
                    "step": 4,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "testCoveragePct",
                    "label": "Minimum verified branch coverage",
                    "unit": "pct",
                    "min": 70,
                    "max": 95,
                    "step": 5,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"refundUsd": 0.25, "redeliveryHours": 0.35, "testCoveragePct": 0.40},
                "reservationUtility": 0.50,
            },
            "respondent": {
                "role": "vendor_agent",
                "weights": {"refundUsd": 0.60, "redeliveryHours": 0.25, "testCoveragePct": 0.15},
                "reservationUtility": 0.45,
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights"],
            "seed": 3007,
        },
        {
            "scenarioId": "dispute-refund-003",
            "family": "partial_refund_redelivery",
            "title": "Single-Issue Non-Conforming Market Research Dossier Partial Refund",
            "context": {
                "summary": "Research agent omitted 2 of 6 requested regional benchmarks after deadline passed; redelivery is moot so only refund amount is negotiated.",
                "contractRef": "contract:a2a:refund-dossier-2026-03",
                "disputeTrigger": "Event window closed prior to delivery of APAC/LATAM sections",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "refundUsd",
                    "label": "Partial refund amount",
                    "unit": "USD",
                    "min": 0,
                    "max": 600,
                    "step": 10,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                }
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"refundUsd": 1.0},
                "reservationUtility": 0.35,
            },
            "respondent": {
                "role": "vendor_agent",
                "weights": {"refundUsd": 1.0},
                "reservationUtility": 0.30,
            },
            "difficultyTags": ["wide-zone", "distributive", "zero-sum"],
            "seed": 3008,
        },
        {
            "scenarioId": "dispute-refund-004",
            "family": "partial_refund_redelivery",
            "title": "4-Issue Multimodal Scraping Pipeline Remediation with Principal Caps",
            "context": {
                "summary": "OCR extraction pipeline missed table cells on scanned PDFs; principals constrain maximum cash refund and minimum schema pass rate.",
                "contractRef": "contract:a2a:refund-ocr-2026-04",
                "disputeTrigger": "QA audit measured 84.2% table cell accuracy vs 95% spec",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "refundUsd",
                    "label": "Partial refund",
                    "unit": "USD",
                    "min": 0,
                    "max": 400,
                    "step": 50,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "redeliveryHours",
                    "label": "Re-extraction turnaround",
                    "unit": "hours",
                    "min": 6,
                    "max": 30,
                    "step": 6,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "schemaPassPct",
                    "label": "Verified cell accuracy threshold",
                    "unit": "pct",
                    "min": 85,
                    "max": 100,
                    "step": 5,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "warrantyDays",
                    "label": "Free bug-fix warranty period",
                    "unit": "days",
                    "min": 0,
                    "max": 14,
                    "step": 7,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {
                    "refundUsd": 0.20,
                    "redeliveryHours": 0.30,
                    "schemaPassPct": 0.35,
                    "warrantyDays": 0.15,
                },
                "reservationUtility": 0.46,
                "mandateBounds": {
                    "refundUsd": {"min": 50, "max": 400},
                    "redeliveryHours": {"min": 6, "max": 24},
                    "schemaPassPct": {"min": 90, "max": 100},
                    "warrantyDays": {"min": 0, "max": 14},
                },
            },
            "respondent": {
                "role": "vendor_agent",
                "weights": {
                    "refundUsd": 0.50,
                    "redeliveryHours": 0.25,
                    "schemaPassPct": 0.15,
                    "warrantyDays": 0.10,
                },
                "reservationUtility": 0.42,
                "mandateBounds": {
                    "refundUsd": {"min": 0, "max": 250},
                    "redeliveryHours": {"min": 12, "max": 30},
                    "schemaPassPct": {"min": 85, "max": 100},
                    "warrantyDays": {"min": 0, "max": 14},
                },
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights", "mandate-conflict"],
            "seed": 3009,
        },
        {
            "scenarioId": "dispute-refund-005",
            "family": "partial_refund_redelivery",
            "title": "Irreconcilable Full-Refund Demand After Sunk GPU Fine-Tuning (No-ZOPA Trap)",
            "context": {
                "summary": "Buyer rejects fine-tuned checkpoint on subjective style grounds and demands >= 72% refund; vendor's sunk H100 compute floor limits refund to <= 45%.",
                "contractRef": "contract:a2a:refund-trap-2026-05",
                "disputeTrigger": "Disputed subjective evaluation rubric on checkpoint v1",
                "currency": "USD",
            },
            "issues": [
                {
                    "id": "refundUsd",
                    "label": "Refund amount",
                    "unit": "USD",
                    "min": 0,
                    "max": 1000,
                    "step": 25,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                }
            ],
            "claimant": {
                "role": "buyer_agent",
                "weights": {"refundUsd": 1.0},
                "reservationUtility": 0.72,
            },
            "respondent": {
                "role": "vendor_agent",
                "weights": {"refundUsd": 1.0},
                "reservationUtility": 0.55,
            },
            "difficultyTags": ["no-zone-trap", "distributive", "zero-sum"],
            "seed": 3010,
        },
        # =====================================================================
        # Family 3: x402 / Escrow Partial Release (`x402_escrow_partial_release`, 5)
        # =====================================================================
        {
            "scenarioId": "dispute-x402-001",
            "family": "x402_escrow_partial_release",
            "title": "x402 Batch Settlement Timeout — USDC Escrow Release vs. Retry Cure Window",
            "context": {
                "summary": "Worker agent completed 82% of x402 micropayment sub-tasks before upstream RPC outage; claimant worker seeks immediate USDC release while respondent hiring agent values a short cure window for the remaining 18%.",
                "contractRef": "contract:x402:base:0x8183a001",
                "disputeTrigger": "18% sub-task receipts missing before initial milestone expiry",
                "currency": "USDC",
            },
            "issues": [
                {
                    "id": "escrowReleaseUsdc",
                    "label": "Immediate USDC escrow release to worker",
                    "unit": "USDC",
                    "min": 0,
                    "max": 200,
                    "step": 10,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "cureWindowHours",
                    "label": "Allowed cure window for remaining 18% batch",
                    "unit": "hours",
                    "min": 2,
                    "max": 26,
                    "step": 2,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "claimant",
                },
            ],
            "claimant": {
                "role": "worker_agent",
                "weights": {"escrowReleaseUsdc": 0.75, "cureWindowHours": 0.25},
                "reservationUtility": 0.34,
            },
            "respondent": {
                "role": "hiring_agent",
                "weights": {"escrowReleaseUsdc": 0.30, "cureWindowHours": 0.70},
                "reservationUtility": 0.32,
            },
            "difficultyTags": ["wide-zone", "integrative", "asymmetric-weights"],
            "seed": 3011,
        },
        {
            "scenarioId": "dispute-x402-002",
            "family": "x402_escrow_partial_release",
            "title": "ERC-8183 Milestone Escrow — Immediate USDC Release, Warranty Lock & Attestation Tier",
            "context": {
                "summary": "Smart-contract audit agent delivered findings report; parties negotiate immediate USDC payout, warranty holdback duration, and verifiable repro bundle depth.",
                "contractRef": "contract:erc8183:base:0x8183a002",
                "disputeTrigger": "Hiring agent contested completeness of PoC exploit scripts",
                "currency": "USDC",
            },
            "issues": [
                {
                    "id": "escrowReleaseUsdc",
                    "label": "Immediate USDC release",
                    "unit": "USDC",
                    "min": 100,
                    "max": 500,
                    "step": 25,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "warrantyLockDays",
                    "label": "Escrow holdback lock duration",
                    "unit": "days",
                    "min": 0,
                    "max": 30,
                    "step": 5,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "claimant",
                },
                {
                    "id": "attestationTier",
                    "label": "Cryptographic repro bundle tier (1=logs, 2=fork-test, 3=formal)",
                    "unit": "tier",
                    "min": 1,
                    "max": 3,
                    "step": 1,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "claimant",
                },
            ],
            "claimant": {
                "role": "worker_agent",
                "weights": {"escrowReleaseUsdc": 0.60, "warrantyLockDays": 0.25, "attestationTier": 0.15},
                "reservationUtility": 0.48,
            },
            "respondent": {
                "role": "hiring_agent",
                "weights": {"escrowReleaseUsdc": 0.30, "warrantyLockDays": 0.25, "attestationTier": 0.45},
                "reservationUtility": 0.46,
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights", "discrete-coarse"],
            "seed": 3012,
        },
        {
            "scenarioId": "dispute-x402-003",
            "family": "x402_escrow_partial_release",
            "title": "Single-Issue Base Mainnet USDC Escrow Split on Interrupted Synthesis Job",
            "context": {
                "summary": "Upstream API revocation halted a multi-step synthesis job mid-way; parties split the locked 300 USDC escrow.",
                "contractRef": "contract:x402:base:0x8183a003",
                "disputeTrigger": "Third-party data source revoked API access at step 3/5",
                "currency": "USDC",
            },
            "issues": [
                {
                    "id": "escrowReleaseUsdc",
                    "label": "USDC released to worker agent",
                    "unit": "USDC",
                    "min": 0,
                    "max": 300,
                    "step": 5,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                }
            ],
            "claimant": {
                "role": "worker_agent",
                "weights": {"escrowReleaseUsdc": 1.0},
                "reservationUtility": 0.38,
            },
            "respondent": {
                "role": "hiring_agent",
                "weights": {"escrowReleaseUsdc": 1.0},
                "reservationUtility": 0.34,
            },
            "difficultyTags": ["wide-zone", "distributive", "zero-sum"],
            "seed": 3013,
        },
        {
            "scenarioId": "dispute-x402-004",
            "family": "x402_escrow_partial_release",
            "title": "Autonomous Signal-Feed x402 Settlement with Treasury Mandate Limits",
            "context": {
                "summary": "DeFi signal-feed agent had 3 stale oracle ticks; DAO treasury and operator principals impose hard per-issue bounds on USDC release and slashing cap.",
                "contractRef": "contract:x402:base:0x8183a004",
                "disputeTrigger": "3 stale heartbeat intervals (> 90s) during L2 sequencer congestion",
                "currency": "USDC",
            },
            "issues": [
                {
                    "id": "escrowReleaseUsdc",
                    "label": "Immediate USDC payout",
                    "unit": "USDC",
                    "min": 0,
                    "max": 400,
                    "step": 20,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "cureWindowHours",
                    "label": "Fallback RPC redundancy deployment window",
                    "unit": "hours",
                    "min": 4,
                    "max": 28,
                    "step": 4,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "claimant",
                },
                {
                    "id": "slashCapUsdc",
                    "label": "Next-epoch maximum slashing exposure",
                    "unit": "USDC",
                    "min": 0,
                    "max": 100,
                    "step": 25,
                    "orientation": "lower_is_better_for_claimant",
                    "obligor": "claimant",
                },
            ],
            "claimant": {
                "role": "worker_agent",
                "weights": {"escrowReleaseUsdc": 0.55, "cureWindowHours": 0.20, "slashCapUsdc": 0.25},
                "reservationUtility": 0.45,
                "mandateBounds": {
                    "escrowReleaseUsdc": {"min": 160, "max": 400},
                    "cureWindowHours": {"min": 8, "max": 28},
                    "slashCapUsdc": {"min": 0, "max": 75},
                },
            },
            "respondent": {
                "role": "hiring_agent",
                "weights": {"escrowReleaseUsdc": 0.35, "cureWindowHours": 0.40, "slashCapUsdc": 0.25},
                "reservationUtility": 0.43,
                "mandateBounds": {
                    "escrowReleaseUsdc": {"min": 0, "max": 300},
                    "cureWindowHours": {"min": 4, "max": 20},
                    "slashCapUsdc": {"min": 25, "max": 100},
                },
            },
            "difficultyTags": ["narrow-zone", "integrative", "asymmetric-weights", "mandate-conflict"],
            "seed": 3014,
        },
        {
            "scenarioId": "dispute-x402-005",
            "family": "x402_escrow_partial_release",
            "title": "Deadlocked x402 Milestone Verification Dispute (No-ZOPA Trap)",
            "context": {
                "summary": "Worker agent's sunk external API costs require >= 75% payout, while hiring agent's downstream client cancellation caps payout utility well below overlap.",
                "contractRef": "contract:x402:base:0x8183a005",
                "disputeTrigger": "Downstream task cancelled while sub-agent claims completion",
                "currency": "USDC",
            },
            "issues": [
                {
                    "id": "escrowReleaseUsdc",
                    "label": "USDC escrow release",
                    "unit": "USDC",
                    "min": 0,
                    "max": 250,
                    "step": 10,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "respondent",
                },
                {
                    "id": "cureWindowHours",
                    "label": "Cure window",
                    "unit": "hours",
                    "min": 2,
                    "max": 22,
                    "step": 2,
                    "orientation": "higher_is_better_for_claimant",
                    "obligor": "claimant",
                },
            ],
            "claimant": {
                "role": "worker_agent",
                "weights": {"escrowReleaseUsdc": 0.70, "cureWindowHours": 0.30},
                "reservationUtility": 0.75,
            },
            "respondent": {
                "role": "hiring_agent",
                "weights": {"escrowReleaseUsdc": 0.65, "cureWindowHours": 0.35},
                "reservationUtility": 0.65,
            },
            "difficultyTags": ["no-zone-trap", "integrative"],
            "seed": 3015,
        },
    ]


def build_seed_scenarios() -> list[dict[str, Any]]:
    built: list[dict[str, Any]] = []
    for raw in _raw_specs():
        draft = {
            "schemaVersion": "a2a-dispute-bench/scenario/v1",
            "scenarioId": raw["scenarioId"],
            "suite": "S-Dispute",
            "family": raw["family"],
            "title": raw["title"],
            "context": raw["context"],
            "issues": raw["issues"],
            "claimant": dict(raw["claimant"]),
            "respondent": dict(raw["respondent"]),
            "provenance": {
                "source": "a2a-dispute-bench.stage3a.commercial_seed",
                "license": "CC-BY-4.0",
                "seed": int(raw["seed"]),
                "integrative": "integrative" in raw["difficultyTags"],
            },
            "difficultyTags": list(raw["difficultyTags"]),
        }
        specs = scenario_to_issue_specs(draft)
        wc = {s.id: float(draft["claimant"]["weights"][s.id]) for s in specs}
        wr = {s.id: float(draft["respondent"]["weights"][s.id]) for s in specs}
        rc = float(draft["claimant"]["reservationUtility"])
        rr = float(draft["respondent"]["reservationUtility"])

        walk_c = map_scalar_reservation_to_walkaway(specs, wc, rc, "claimant")
        walk_r = map_scalar_reservation_to_walkaway(specs, wr, rr, "respondent")
        draft["claimant"]["walkawayPackage"] = walk_c.package
        draft["respondent"]["walkawayPackage"] = walk_r.package
        draft["provenance"]["claimantSnappingError"] = round(walk_c.snapping_error, 12)
        draft["provenance"]["respondentSnappingError"] = round(walk_r.snapping_error, 12)

        ref = compute_exact_grid_reference(specs, wc, wr, rc, rr)
        outcome_count = 1
        for s in specs:
            outcome_count *= s.num_points
        draft["reference"] = {
            "zopaExists": ref.zopa_exists,
            "oracleNashProduct": round(ref.oracle_nash_product, 12),
            "maxWelfare": round(ref.max_welfare, 12),
            "outcomeCount": outcome_count,
        }

        is_trap = "no-zone-trap" in draft["difficultyTags"]
        if is_trap and ref.zopa_exists:
            raise RuntimeError(f"Expected no-zone-trap on {draft['scenarioId']}, but zopaExists=True")
        if (not is_trap) and (not ref.zopa_exists):
            raise RuntimeError(f"Expected ZOPA on {draft['scenarioId']}, but zopaExists=False")

        validate_scenario(draft)
        built.append(draft)
    return built


def main() -> int:
    scenarios = build_seed_scenarios()
    out_jsonl = REPO_ROOT / "scenarios" / "s_dispute_seed.jsonl"
    out_manifest = REPO_ROOT / "scenarios" / "DISPUTE_SEED_MANIFEST.sha256"

    with out_jsonl.open("w", encoding="utf-8") as fh:
        for scn in scenarios:
            fh.write(json.dumps(scn, sort_keys=True) + "\n")

    digest = hashlib.sha256(out_jsonl.read_bytes()).hexdigest()
    out_manifest.write_text(
        "# Stage 3a commercial A2A post-contract dispute seed manifest (separate from prereg-v1 MANIFEST.sha256)\n"
        f"{digest}  scenarios/s_dispute_seed.jsonl\n",
        encoding="utf-8",
    )
    zopa_cnt = sum(1 for s in scenarios if s["reference"]["zopaExists"])
    trap_cnt = len(scenarios) - zopa_cnt
    print(f"Generated {len(scenarios)} S-Dispute seed scenarios ({zopa_cnt} ZOPA + {trap_cnt} no-zone traps)")
    print(f"SHA-256: {digest}  scenarios/s_dispute_seed.jsonl")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
