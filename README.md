# `a2a-dispute-bench`

Neutral, open benchmark suite, preference-mapping specification, exact discrete on-grid Pareto / Oracle-Nash scorer, artifact-derived pre-registration binding gates (`prereg-v1`), and arbiter-adapter harness for bilateral agent-to-agent (A2A) commercial dispute resolution.

- **Harness & code license:** Apache-2.0 (`LICENSE`)
- **Scenario & dataset license:** CC-BY-4.0 (`DATA_LICENSE`)
- **Pre-registration tag:** `prereg-v1` (`docs/preregistration.md`, locked prior to all Stage 1 and Stage 2 runs)
- **Deviations log:** `DEVIATIONS.md`
- **Add your arbiter:** `SUBMIT.md`

---

## 1. Repository & License Architecture

To keep the public A2A dispute benchmark strictly permissive (`Apache-2.0` / `CC-BY-4.0`) while benchmarking against copyleft academic baselines, evaluation is partitioned across three sibling repositories:

| Repository | License | Scope |
|---|---|---|
| **`a2a-dispute-bench`** *(this repo)* | **Apache-2.0** (code) / **CC-BY-4.0** (data) | `scenario/v1` JSON Schema, frozen Stage 1 suites (`S-Syn`, `S-ANL`, `S-CaSiNo`, `S-H3`), commercial A2A dispute seed suite (`S-Dispute`), exact discrete on-grid scorer, anti-decision-gap binding gate verifier, `ArbiterAdapter` interface, Agent-Mediate (Core + HTTP/Ed25519) & Split-the-Difference adapters, and leaderboard (`leaderboard/leaderboard.v1.json`) |
| **`agent-mediate-anac-bench`** | **AGPL-3.0-or-later** | Stage 1 ANL 2026 SAO finalists + NegMAS tournament (`negmas==0.18.0`, `anl==0.1.13`; runtime `--no-deps` `anl-agents`), validated Klein single-text mediator, ex-ante EGTA equilibrium solver (`H1a`, `H1b`, `H2`, `H5`), and `H3` matched-twin `PartyView` leakage evaluation |
| **`agent-mediate-agenticpay-bench`** | **MIT** | Stage 2 NeurIPS 2026 `AgenticPay` bilateral multi-issue contract comparison (`A1` direct LLM chat vs `A3` mediated LLM tools vs `A2` exact numeric ceiling across `google/gemini-3.8-flash` and `openai/gpt-4.1-mini`) and held upstream `AgentMediateEnv(BaseEnv)` adapter |

---

## 2. Commercial A2A Post-Contract Dispute Seed Leaderboard (`S-Dispute`, `v0.1.0`)

`scenarios/s_dispute_seed.jsonl` contains `15` schema-validated post-contract commercial A2A disputes (`5` SLA credit + remediation, `5` partial refund + redelivery, `5` x402 / ERC-8183 USDC escrow partial release; `12` ZOPA-positive + `3` `no-zone-trap` cases, including `mandate-conflict` tiers):

| Adapter | Trust Model | ZOPA Nash Ratio (95% CI) | ZOPA Deal % | ZOPA Pareto-Opt % | IR Viol. % | No-ZOPA Trap False Deal % | Crypto Verified |
|---|---|---|---:|---:|---:|---:|---|
| `oracle-nash` *(reference ceiling)* | Omniscient (non-competing upper bound) | `1.0000` (`[1.0000, 1.0000]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | N/A |
| `agent-mediate-core-v0.3.0-honest` | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | `0.8881` (`[0.8087, 0.9482]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | Core deterministic |
| `agent-mediate-http-v0.3.0-honest` | Operator sees sealed private inputs (`agent-mediate==0.3.0` + Ed25519) | `0.8811` (`[0.8058, 0.9430]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | **`15/15` (`100%`)** |
| `agent-mediate-core-v0.3.0-shaded-m0.20` | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | `0.9019` (`[0.8229, 0.9587]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | Core deterministic |
| `agent-mediate-core-v0.3.0-det-walkaway-bounded` | Operator sees sealed private inputs (`@agent-mediate/core@0.3.0`) | `0.9019` (`[0.8229, 0.9587]`) | `100.0%` | `100.0%` | `0.0%` | `0.0%` | Core deterministic |
| `split-the-difference-honest` | Sees sealed offers | `0.3389` (`[0.1408, 0.5446]`) | `58.3%` | `25.0%` | `0.0%` | `0.0%` | N/A |
| `split-the-difference-m0.20-0.20` | Sees sealed offers | `0.2639` (`[0.0680, 0.4912]`) | `33.3%` | `16.7%` | `0.0%` | `0.0%` | N/A |

---

## 3. Summary of Pre-Registered External Benchmark Findings (`prereg-v1`)

Full machine-verified reports live in `results/stage1/STAGE1_RESULTS.md` and `results/stage2/STAGE2_RESULTS.md`:

- **H2 (Integrative CaSiNo vs. Humans, `30` profiles / `773` integrative dialogues) — Supported (`p_Holm = 6.91e-06`):** Ex-ante equilibrium Agent-Mediate (`Rules v1.5.0`) reached **`100.0%` vs `55.5%`** exact on-grid Pareto-optimality (`+44.5 pp`, `95% CI [+38.9, +49.5]`) and **`39.85` vs `38.00`** joint points (`+1.85`, `95% CI [+1.60, +2.10]`), with `0.0%` IR violations.
- **H1a & H1b (`S-Syn` ZOPA `N = 85` vs. ANL 2026 Deployment-Game Equilibrium at Best Budget `B = 500`) — Not supported:**
  - `AM-Eq-Voluntary` (`0.7100` vs `0.7989` at `B = 500`, `p_Holm = 1.0`, beating `B = 10` `0.5874` and `B = 100` `0.5964` in `6.8` vs `438.7` messages) reflects the classic **Myerson–Satterthwaite voluntary shading cost (`H5`: `25.9%` deal loss, `0.0%` IR violations)** under mutual `(0.20, 0.35)` equilibrium shading.
  - `AM-Eq-Determination` primary full-range (`0.6958` vs `0.7989`) incurred `27.1%` full-range walk-away violations; per-issue walk-away bounds restored `0.0%` IR violations (`0.7358`), and on `S-ANL` (`N = 30`), equilibrium determination exceeded ANL `B = 500` (`0.8818` primary / `0.8716` bounded vs `0.8469`).
- **H3 (Matched-Twin Pre-Settlement Round-2 `PartyView` ZOPA Audit, `10,000` views) — Not supported (`max AUC = 0.7609`, `95% CI [0.7425, 0.7788]`):** Identified an unscaled 1:1 deficit-reflection stand-in truncation side-channel in `@agent-mediate/core@0.3.0` `presentProposal`. On natural unpaired disputes, marginal `ΔAUC` over own inputs was `+0.0433`, and cross-protocol observer weight reconstruction remained lowest for Agent-Mediate (`0.8361` vs `0.8729` SAO Boulware and `0.8838` Single-Text).
- **H4 (`S-AgenticPay` Multi-Issue Commercial Contracts, `12 tasks × 3 reps` per LLM family) — Not supported overall:** Exact numeric translation (`A2`) achieved **`94.95 / 100`** (`100%` deals, `4.0` messages, `0.0%` IR violations) — more than **2×** direct LLM chat (`A1`: `45.67` on `google/gemini-3.8-flash`, `35.06` on `openai/gpt-4.1-mini`). When `gemini-3.8-flash` completed tool submission without hitting `max_tokens = 2048` Round-1 reasoning overflow or host-clock round sweep (`24/36` trials), `A3` beat `A1` (`64.39` vs `47.27`, `+17.12`, `73.68` when settled) while cutting tokens by `55.7%` and cost by `34.8%`. On non-reasoning `gpt-4.1-mini`, `A3` eliminated `A1`'s **`38.9%` (`14/36`) walk-away (IR) violations** down to **`0.0%`**, safely exiting via `STALLED` in `3.1` rounds.

---

## 4. One-Command Setup & Verification

```bash
npm ci
uv venv --python 3.11 .venv
uv sync --extra dev
.venv/bin/pytest -q
.venv/bin/python scripts/reproduce_check.py
```
