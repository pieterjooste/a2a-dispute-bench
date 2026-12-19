# `a2a-dispute-bench`

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25416872.svg)](https://doi.org/10.5281/zenodo.25416872)

Neutral, open benchmark suite, preference-mapping specification, exact discrete on-grid Pareto / Oracle-Nash scorer, artifact-derived pre-registration binding gates (`prereg-v1`), and arbiter-adapter harness for bilateral agent-to-agent (A2A) commercial dispute resolution.

- **Archival Zenodo DOI (`v0.1.0`):** `10.5281/zenodo.25416872` (all versions / Concept DOI [Digital Object Identifier]: `10.5281/zenodo.25416871`)
- **Harness & code licence:** Apache-2.0 (`LICENSE`)
- **Scenario & dataset licence:** CC-BY-4.0 (Creative Commons Attribution 4.0, `DATA_LICENSE`)
- **Pre-registration tag:** `prereg-v1` (`docs/preregistration.md`, locked prior to all Stage 1 and Stage 2 runs)
- **Deviations log:** `DEVIATIONS.md`
- **Add your arbiter:** `SUBMIT.md`
- **Full technical manuscript:** [`docs/benchmark_report.md`](docs/benchmark_report.md)

---

## 1. Repository & Licence Architecture

To keep the public A2A dispute benchmark strictly permissive (`Apache-2.0` / `CC-BY-4.0`) while benchmarking against copyleft academic baselines, evaluation is partitioned across three sibling repositories:

| Repository | Licence | Scope |
|---|---|---|
| **`a2a-dispute-bench`** *(this repo)* | **Apache-2.0** (code) / **CC-BY-4.0** (data) | `scenario/v1` JSON (JavaScript Object Notation) Schema, frozen Stage 1 suites (`S-Syn`, `S-ANL`, `S-CaSiNo`, `S-H3`), commercial A2A dispute seed suite (`S-Dispute`), exact discrete on-grid scorer, anti-decision-gap binding gate verifier, `ArbiterAdapter` interface, Agent-Mediate (Core + HTTP [Hypertext Transfer Protocol] / Ed25519) & Split-the-Difference adapters, and leaderboard (`leaderboard/leaderboard.v1.json`) |
| **`agent-mediate-anac-bench`** | **AGPL-3.0-or-later** (GNU Affero General Public Licence v3.0) | Stage 1 ANL (Automated Negotiation League) 2026 SAO (Stacked Alternating-Offers) finalists + NegMAS (Negotiations Managed by Agent Simulations) tournament (`negmas==0.18.0`, `anl==0.1.13`; runtime `--no-deps` `anl-agents`), validated Klein single-text mediator, ex-ante EGTA (Empirical Game-Theoretic Analysis) equilibrium solver (`H1a`, `H1b`, `H2`, `H5`), and `H3` matched-twin `PartyView` leakage evaluation |
| **`agent-mediate-agenticpay-bench`** | **MIT** (Massachusetts Institute of Technology Licence) | Stage 2 NeurIPS 2026 `AgenticPay` bilateral multi-issue contract comparison (`A1` direct LLM [Large Language Model] chat vs `A3` mediated LLM tools vs `A2` exact numeric ceiling across `google/gemini-3.8-flash` and `openai/gpt-4.1-mini`) and held upstream `AgentMediateEnv(BaseEnv)` adapter |

---

## 2. Commercial A2A Post-Contract Dispute Seed Leaderboard (`S-Dispute`, `v0.1.0`)

`scenarios/s_dispute_seed.jsonl` contains `15` schema-validated post-contract commercial A2A disputes (`5` SLA [Service-Level Agreement] credit + remediation, `5` partial refund + redelivery, `5` x402 [HTTP 402 agent-payment protocol] / ERC-8183 [Ethereum milestone escrow standard] USDC [USD Coin] escrow partial release; `12` ZOPA-positive [Zone of Possible Agreement] + `3` `no-zone-trap` cases, including `mandate-conflict` tiers):

| Adapter | Trust Model | Behaviour | ZOPA Nash Ratio (95% CI) | ZOPA Deal % | ZOPA Exact Pareto-Optimal % | Walk-Away (IR) Violations | No-Zone Trap False Deals | Crypto Verified |
|---|---|---|---|---:|---:|---:|---:|---|
| `oracle-nash` *(reference ceiling)* | Omniscient (non-competing upper bound) | — | `1.0000` (`[1.0000, 1.0000]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | N/A |
| `agent-mediate-core-v0.3.0-honest` *(author reference entry)* | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | Truthful | `0.8881` (`[0.7929, 0.9649]`) | `100.0%` | `75.0%` | `0.0%` | `0.0%` | N/A |
| `agent-mediate-http-v0.3.0-honest` *(author reference entry)* | Operator sees sealed private inputs (PyPI `agent-mediate==0.3.0` + Ed25519 signed outcome) | Truthful | `0.8811` (`[0.7622, 0.9736]`) | `100.0%` | `75.0%` | `0.0%` | `0.0%` | **`15/15`** |
| `agent-mediate-core-v0.3.0-shaded-m0.20` *(author reference entry)* | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | Symmetric shading `m = 0.20` | `0.9019` (`[0.8017, 0.9869]`) | `100.0%` | `75.0%` | `0.0%` | `0.0%` | N/A |
| `agent-mediate-core-v0.3.0-det-walkaway-bounded` *(author reference entry)* | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | Shaded `m = 0.20`, half-debluff | `0.9019` (`[0.8017, 0.9869]`) | `100.0%` | `75.0%` | `0.0%` | `0.0%` | N/A |
| `split-the-difference-honest` | Sees sealed offers | Truthful offers | `0.3389` (`[0.1265, 0.5751]`) | `58.3%` | `25.0%` | `0.0%` | `0.0%` | N/A |
| `split-the-difference-m0.20-0.20` | Sees sealed offers | Shaded offers `0.20` | `0.2639` (`[0.0278, 0.5139]`) | `33.3%` | `25.0%` | `0.0%` | `0.0%` | N/A |

> **Caveats:** The seed scenarios were written by the Agent-Mediate author and are scored on the Nash objective Agent-Mediate optimizes; `n = 15`; Agent-Mediate rows are author-submitted reference entries (truthful or fixed symmetric shading, not equilibrium play). Treat this as a starting point for third-party adapters, not as evidence of superiority. Numbers are generated from [`leaderboard/leaderboard.v1.json`](leaderboard/leaderboard.v1.json).

---

## 3. Summary of Pre-Registered External Benchmark Findings (`prereg-v1`)

Five confirmatory hypotheses were pre-registered and tested as six Holm–Bonferroni-corrected comparisons (`H4` once per LLM family); **one is supported, five are not**. Full analysis lives in [`docs/benchmark_report.md`](docs/benchmark_report.md); machine-generated reports live in `results/stage1/STAGE1_RESULTS.md` and `results/stage2/STAGE2_RESULTS.md`.

- **`H2` — Supported (`p_Holm = 6.9e-6`):** On integrative CaSiNo (Campsite Negotiation corpus) profiles (`30` profiles / `773` dialogues), equilibrium Agent-Mediate reached `100.0%` vs `55.5%` exact Pareto-optimal outcomes and `39.85` vs `38.00` joint points versus human negotiators. Algorithmic baselines also beat humans here (validated single-text mediator with truthful voting: `100.0%` / `39.57`; 200-step ANL SAO: `72.3%` / `39.28`).
- **`H1a` — Not supported:** Equilibrium voluntary Agent-Mediate scored `0.710` vs ANL deployment equilibrium at 500 steps `0.799` mean Nash ratio (two-sided Wilcoxon `p = 0.998`; median per-scenario difference `+0.001`). The gap comes from `25.9%` deal loss under mutual walk-away shading (Myerson–Satterthwaite). It also trails 20-step ANL (`0.728`).
- **`H1b` — Not supported (significantly worse, `p_Holm = 0.026`):** Full-range binding determination scored `0.696`, with `27.1%` below-walk-away awards. With determination bounded at walk-aways (pre-registered sensitivity arm): `0.736` vs `0.799`, 95% CI (Confidence Interval) `[−0.167, +0.035]`, `p = 0.37`, `0.0%` violations, `7.7` vs `438.7` messages.
- **`H3` — Not supported:** A matched-twin attacker predicts from the Round-2 view whether walk-aways overlap with AUC (Area Under the ROC Curve) `0.761` (target `< 0.60`). An exploratory ablation traces the leak to a range mismatch between reflected shortfalls and real zone widths (not the clamp alone). Linear rescaling passes the matched-twin test (`AUC = 0.552`) but still fails the unpaired robustness check; full Round-2 privacy needs a protocol design change.
- **`H4` — Not supported (both models):** Gemini 3.8 Flash tool-calling through Agent-Mediate (`A3`) scored `42.87` vs direct chat (`A1`) `45.67` (tie, `p_Holm = 0.62`); `gpt-4.1-mini` scored `−0.31` vs `35.06` (worse): it made no deals through Agent-Mediate (`0/36`; zero below-walk-away outcomes), while in direct chat `14/36` agreements were below a principal's walk-away. The truthful exact-translation ceiling (`A2`, no LLM) scores `94.95`. Both `A1` and `A3` used `max_tokens = 2048` per call; front-loading full preference normalization into Round 1 truncated `7/36` Gemini `A3` runs (plus `5` host-sleep timeouts). In an exploratory per-call uncapped `A3` re-run (`A3′`, not pre-registered; `A1` kept at its native `2,048`/call), Gemini via Agent-Mediate scored `62.49` vs `45.67` (task-cluster 95% CI `[−4.7, +40.2]`); see manuscript §3.3.

---

## 4. One-Command Setup & Verification

```bash
npm ci
uv venv --python 3.11 .venv
uv sync --extra dev
.venv/bin/pytest -q
.venv/bin/python scripts/reproduce_check.py
```

---

## 5. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **A1 / A2 / A3 / A3′** | Stage 2 experimental arms: native LLM chat (`A1`), exact numeric ceiling (`A2`), mediated LLM tools at `2,048` tokens/call (`A3`), and exploratory uncapped per-call ablation (`A3′`). |
| **A2A** | Agent-to-Agent. |
| **AGPL-3.0 / CC-BY-4.0 / MIT** | GNU Affero General Public Licence v3.0 / Creative Commons Attribution 4.0 / Massachusetts Institute of Technology Licence. |
| **ANAC / ANL** | Automated Negotiating Agents Competition / Automated Negotiation League. |
| **AUC** | Area Under the Receiver Operating Characteristic Curve (`0.50` = chance, `1.00` = perfect). |
| **CaSiNo** | Campsite Negotiation human bargaining corpus (NAACL 2021). |
| **CI** | Confidence Interval (95% bootstrap). |
| **DOI** | Digital Object Identifier (Zenodo release archive). |
| **Ed25519** | Edwards-curve Digital Signature Algorithm (`Ed25519Signature2026`). |
| **EGTA** | Empirical Game-Theoretic Analysis. |
| **ERC-8183** | Ethereum Request for Comments 8183 (agent milestone escrow standard). |
| **H1a, H1b, H2, H3, H4, H5** | Pre-registered benchmark hypotheses (`H1a–H4` confirmatory; `H5` descriptive deal loss). |
| **HTTP / JSON / PyPI** | Hypertext Transfer Protocol / JavaScript Object Notation / Python Package Index. |
| **IR** | Individual Rationality (respecting a principal's walk-away reservation utility). |
| **LLM** | Large Language Model. |
| **NegMAS** | Negotiations Managed by Agent Simulations (Python negotiation library). |
| **S-Syn / S-ANL / S-CaSiNo / S-H3 / S-Dispute** | Benchmark scenario suites (synthetic 1–5 issue, divide-the-pie, CaSiNo, H3 privacy twins, and commercial A2A seed disputes). |
| **SAO** | Stacked Alternating-Offers protocol (`SAOMechanism`). |
| **SLA** | Service-Level Agreement. |
| **USDC** | USD Coin (US-dollar stablecoin). |
| **x402** | HTTP `402 Payment Required` open agent-payment protocol. |
| **ZOPA** | Zone of Possible Agreement. |
