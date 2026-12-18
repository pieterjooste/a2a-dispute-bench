# Pre-Registered External Benchmarking of Blind-Assisted Agent Mediation (`prereg-v1`) and the `a2a-dispute-bench` Commercial Dispute Suite

- **Author:** Pieter Jooste (with research & engineering execution assisted by Claude Opus 5.5, Gemini Neon, and Gemini Carbon on Google Antigravity)
- **Date:** December 18, 2026
- **System Under Test (frozen, read-only):** `@agent-mediate/core@0.3.0` (npm) / `agent-mediate==0.3.0` (PyPI), `RULES_VERSION = "1.5.0"`, `RULES_HASH = d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5`
- **Immutable Pre-Registration (`prereg-v1`):**
  - `a2a-dispute-bench`: `5305f62c9f83cf2e4c005cf62eb3e92d077b08f7` (`docs/preregistration.md` SHA-256 `4e3d2eba95af6fcf42d8a15578590473bfea1e4056ac6b044adc07207a089bf5`; `scenarios/MANIFEST.sha256` SHA-256 `71eb6b8cf112004bef44a8650e1133d6392f51fd27c4b7611aa51aeef811f1b9`)
  - `agent-mediate-anac-bench`: `29cfcf662cd07012c743d95db817cdfbe1db4291`
  - `agent-mediate-agenticpay-bench`: `87dcfc734032c354508be3ec2c9a85d6988c9f92`

---

## Abstract

As autonomous AI agents enter binding commercial workflows (API service-level agreements, automated software/data deliverables, and x402 / ERC-8183 milestone escrows), post-contract disputes require structured resolution mechanisms that respect principal walk-away mandates without forcing parties to expose raw valuations to their counterparty. We report a pre-registered, binding-gated external evaluation (`prereg-v1`) of **Agent-Mediate `v0.3.0` (`Rules v1.5.0`)** against four external benchmarks: (1) Automated Negotiating Agents Competition (ANL 2026) Simultaneous Alternating-Offers (SAO) finalists via Empirical Game-Theoretic Analysis (EGTA), (2) a validated Klein-style single-text mediator (after identifying three bugs in `negmas.st.HillClimbingSTMechanism`, confirmed and fixed upstream by the NegMAS maintainer), (3) `1,030` human bilateral negotiations from **CaSiNo** (`NAACL 2021`), and (4) `12` multi-issue commercial contract tasks from **AgenticPay** (`NeurIPS 2026`) across two LLM families (`google/gemini-3.8-flash` and `openai/gpt-4.1-mini`).

Following an explicit anti-decision-gap publication pre-commitment, we report all six pre-registered hypotheses (`H1a`, `H1b`, `H2`, `H3`, `H4`, and descriptive `H5`) without post-hoc reshaping:
- **Supported (`H2`, `p_Holm = 6.91e-06`):** On integrative CaSiNo profiles (`30` profiles across `773` dialogues), ex-ante equilibrium Agent-Mediate achieves **`100.0%` vs `55.5%`** exact on-grid Pareto-optimality (`+44.5 pp`, 95% CI `[+38.9, +49.5]`) and **`39.85` vs `38.00`** joint points (`+1.85`, 95% CI `[+1.60, +2.10]`), with `0.0%` walk-away violations.
- **Not Supported (`H1a`, `H1b`, `H3`, `H4`) — Key Mechanism Diagnostics:**
  - *Myerson–Satterthwaite equilibrium shading (`H1a`, `H5`):* On 1–5 issue synthetic domains (`S-Syn`, `N = 85` ZOPA), voluntary equilibrium Agent-Mediate (`0.7100` Nash ratio in `6.8` messages, `0.0%` IR violations) beats low/medium SAO budgets (`B = 10`: `0.5874`; `B = 100`: `0.5964`) but trails high-budget SAO (`B = 500`: `0.7989` in `438.7` messages, `p_Holm = 1.0`) due to `25.9%` mutual-shading deal loss.
  - *Arbitration bounds (`H1b`):* Unclamped full-range final-offer determination incurs `27.1%` principal walk-away violations (`0.6958` Nash ratio); per-issue walk-away bounds eliminate violations (`0.0%`, `0.7358`), and on `S-ANL` (`N = 30`), equilibrium determination exceeds ANL `B = 500` (`0.8818` primary / `0.8716` bounded vs `0.8469`).
  - *Pre-settlement stand-in audit (`H3`):* Matched-twin Round-2 `PartyView` auditing (`1,000` twin pairs, `10,000` views) achieved `max AUC = 0.7609` (`95% CI [0.7425, 0.7788]`), uncovering an unscaled 1:1 deficit-reflection stand-in truncation side-channel in `presentProposal` (`mechanism.ts` L735–766), while marginal `ΔAUC` on natural unpaired scenarios remained `+0.0433` and cross-protocol observer weight reconstruction was lowest for Agent-Mediate (`0.8361` vs `0.8729` SAO Boulware and `0.8838` Single-Text).
  - *LLM translation vs. mechanism ceiling (`H4`):* On `S-AgenticPay`, exact deterministic translation (`A2`) scored **`94.95 / 100`** (`100%` deals, `4.0` messages, `0.0%` IR violations) — more than **2×** direct LLM chat (`A1`: `45.67` on `gemini-3.8-flash`, `35.06` on `gpt-4.1-mini`). Direct LLM tool-calling without a client-side normalization helper (`A3`) tied overall on `gemini-3.8-flash` (`42.87` vs `45.67`, `p_Holm = 0.615`; **`64.39` vs `47.27`** on completed HTTP disputes and **`73.68`** when settled, cutting tokens by `55.7%` and cost by `34.8%`, offset by Round-1 `max_tokens = 2048` thinking overflow and wall-clock timeouts) and stalled out safely on non-reasoning `gpt-4.1-mini` (`-0.31` vs `35.06`), **eliminating `A1`'s `38.9%` (`14/36`) money-losing walk-away violations down to `0.0%`**.

Alongside all reproducible evaluation artifacts, we release **`a2a-dispute-bench` (`v0.1.0`)**, an open `Apache-2.0` / `CC-BY-4.0` commercial post-contract A2A dispute benchmark (`15` seed scenarios across SLA remediation, partial refund + redelivery, and x402 / ERC-8183 USDC escrow release, reference adapters, and exact discrete scorer).

---

## 1. Anti-Decision-Gap Enforcement & License Architecture

Recent evaluation of autonomous research workflows (Agarwal & Sharma, *A Multi-Agent Research Lab for GLEE*, NeurIPS 2026 Interpreting Agent Behavior Workshop) documented a recurring "decision gap": validation checks that run in logs without gating downstream headline claims. In `a2a-dispute-bench`, `analysis.emit_gated_stage_report` enforces **code-level binding gates**:
1. Expected SHA-256 digests for `docs/preregistration.md` and `scenarios/MANIFEST.sha256` are read directly from `git show prereg-v1:...` across all three repositories (`a2a-dispute-bench`, `agent-mediate-anac-bench`, `agent-mediate-agenticpay-bench`), blocking report emission on any post-tag drift.
2. **Gate 0** parses machine-generated `pytest` JUnit XML artifacts (`28` unit tests verifying `< 1e-9` affine utility equivalence across NegMAS, CaSiNo, AgenticPay, and `@agent-mediate/core@0.3.0`) and `competitors.json` (`8` working incomplete-information agents including `6` ANL 2026 finalists).
3. **Gate 1** verifies `30/30` stratified live HTTP disputes driven via PyPI `agent-mediate==0.3.0` against unchanged local `apps/api/src/server.ts`: `30/30` offline `Ed25519Signature2026` + public audit-chain verifications, `30/30` `RULES_HASH` matches, and `30/30` exact settlement-term parity with `runners/am-runner.mjs`.
4. **Gate 2** verifies bit-for-bit `A1` score parity against unmodified `AgenticPay` (`OpenAILLM`) on a 3-task pilot and locks the Stage 2 repetition count `R` (`R = 3` vs `R = 5`) strictly from pilot token/USD telemetry prior to the 12-task run.

To prevent GPL/AGPL contamination of the `Apache-2.0` benchmark harness, all NegMAS (`AGPL-3.0`) and ANL (`GPL-2.0+`) code is isolated in `agent-mediate-anac-bench` (`AGPL-3.0-or-later`, with unlicensed `anl-agents` installed strictly at runtime via `--no-deps`), and all AgenticPay (`MIT`) code is isolated in `agent-mediate-agenticpay-bench` (`MIT`).

---

## 2. Stage 1 Results: Mechanism Shootout (`S-Syn`, `S-ANL`, `S-CaSiNo`) & `H3` Leakage Audit

### 2.1 Confirmatory Stage 1 Hypothesis Family (`m = 4`, Holm–Bonferroni $\alpha = 0.05$)

| ID | Suite & Comparison | Primary Metric | AM Equilibrium | Baseline | Mean Diff (95% CI) | `p_raw` | `p_Holm` | Result |
|---|---|---|---:|---:|---|---:|---:|---|
| **H1a** | `S-Syn` ZOPA (`N = 85`): `AM-Eq-Voluntary` vs ANL deployment-game eq. (`B = 500`) | On-grid Nash ratio | `0.7100` | `0.7989` | `-0.0889` (`[-0.1837, +0.0013]`) | `0.9982` *(one-dir; two-sided `0.068`)* | `1.000` | Not supported |
| **H1b** | `S-Syn` ZOPA (`N = 85`): `AM-Eq-Determination` (full-range) vs ANL eq. (`B = 500`) | On-grid Nash ratio (`0.0` on IR viol.) | `0.6958` *(sens: `0.7358`)* | `0.7989` | `-0.1030` (`[-0.1765, -0.0300]`) | `0.00862` *(opp. sign)* | `0.0259` *(opp. sign)* | Not supported |
| **H2** | `S-CaSiNo` integrative (`30` profiles / `773` dialogues): `AM-Eq-Voluntary` vs Humans | IUT: `% Pareto-opt` & `joint points` | `100.0%` / `39.85` pts | `55.5%` / `38.00` pts | `+44.5 pp` (`[+38.9, +49.5]`) / `+1.85` (`[+1.60, +2.10]`) | `1.73e-06` | **`6.91e-06`** | **Supported** |
| **H3** | `S-H3` matched twins (`1,000` pairs / `10,000` Round-2 `PartyView`s) | Equivalence: `max AUC < 0.60` | `AUC = 0.7609` | Bound `0.6000` | `95% CI [0.7425, 0.7788]` | `1.000` | `1.000` | Not supported |

### 2.2 Cross-Mechanism Efficiency, Overhead & Trust-Model Comparison (`S-Syn` ZOPA `N = 85` & `S-ANL` `N = 30`)

*Caveat disclosure:* ANL 2026 finalists (`MirageV145`, `PerikosV3`, `AaNanteLucky`, `AgentNexus_2.0`, `Anchor`, `Snake`) were designed for the combined `opp_anl2026` objective (normalized advantage + opponent-modeling concealing share), whereas our shootout evaluates Nash-product efficiency and raw individual advantage `E[u - r]` across the 8-agent CPU-compatible incomplete-information roster (which also includes pure-utility `MiCRO` and `Boulware`).

| Mechanism Arm | Trust Model | `S-Syn` ZOPA Nash Ratio | `S-Syn` Deal % | `S-Syn` IR Viol. % (All `100`) | `S-Syn` Mean Msgs | `S-ANL` (`N = 30`) Nash Ratio |
|---|---|---:|---:|---:|---:|---:|
| **Oracle-Nash** | Omniscient | `1.0000` | `100.0%` | `0.0%` | `0.0` | `1.0000` |
| **AM-Honest (Voluntary)** | Operator sees sealed private inputs | `0.9737` | `100.0%` | `0.0%` | `4.1` | `0.9427` |
| **Validated Klein Single-Text (`200` steps, 1+2 issue)** | Sees accept/reject votes only | `0.8180` | `98.8%` | `0.0%` | `800.0` | `0.7310` |
| **ANL Deployment-Game Eq. (`B = 500`)** | No trusted party | `0.7989` | `91.1%` | `0.0%` | `438.7` | `0.8469` |
| **AM-Eq-Determination (Sensitivity: `W_i` Bounds)** | Operator sees sealed private inputs | `0.7358` | `78.8%` | **`0.0%`** | `10.1` | `0.8716` |
| **AM-Eq-Voluntary (`H1a`)** | Operator sees sealed private inputs | `0.7100` | `74.1%` | **`0.0%`** | **`6.8`** | `0.5621` |
| **AM-Eq-Determination (`H1b` Primary: Full-Range)** | Operator sees sealed private inputs | `0.6958` | `100.0%` | `27.1%` *(all `100`: `38.0%`)* | `11.1` | **`0.8818`** |
| **ANL Deployment-Game Eq. (`B = 20`)** | No trusted party | `0.7308` | `86.4%` | `0.0%` | `19.4` | `0.7685` |
| **ANL Deployment-Game Eq. (`B = 100`)** | No trusted party | `0.5964` | `71.6%` | `0.0%` | `96.2` | `0.7204` |
| **ANL Deployment-Game Eq. (`B = 10`)** | No trusted party | `0.5874` | `72.5%` | `0.0%` | `9.8` | `0.6974` |
| **Split-the-Difference (Truthful Walk-Aways)** | Sees sealed offers | `0.4859` | `58.8%` | `0.0%` | `2.0` | `0.7712` |

**Descriptive `H5` (Equilibrium Cost of Strategic Shading — ZOPA Deal-Loss 95% CIs):**
- `S-Syn` (`N = 85` ZOPA): `AM-Eq-Voluntary` deal loss = **`25.9%`** (`95% CI [16.5%, 35.3%]`), `0.0%` IR violations; `AM-Eq-Determination` (bounded sensitivity) deal loss = **`21.2%`** (`[12.9%, 30.6%]`), `0.0%` IR violations.
- `S-CaSiNo` (`1,030` dialogues): `AM-Eq-Voluntary` deal loss = **`0.0%`** (`[0.0%, 0.0%]`) because the wide surplus above the 5-point walk-away absorbs equilibrium shading without breaking overlap.

### 2.3 `H3` Side-Channel Discovery & Exploratory Common-Observer Leakage

In `@agent-mediate/core@0.3.0`, when declared walk-aways do not overlap, `presentProposal` (`mechanism.ts` L735–766) constructs a personal stand-in proposal by reflecting the declared deficit 1:1 below the observer's frontier ceiling: `rrRef = Math.max(0, urAtRc - deficitC)`. When `deficitC > urAtRc`, `Math.max(0, ...)` clamps `rrRef` to `0`, slightly compressing `openProposal` surplus above the observer's declared walk-away (`open_proposal_surplus_over_decl_walkaway`, standardized logistic coefficient `+0.8844`), yielding matched-twin `AUC = 0.7609`. On natural unpaired disputes (`s_h3_robustness.jsonl`, `N = 1,000`), observer own-inputs alone give `AUC = 0.8699` and adding the full Round-2 `PartyView` yields `0.9132` (`ΔAUC = +0.0433`, `95% CI [+0.0213, +0.0653]`). In exploratory cross-protocol common-observer reconstruction on `S-Syn`, Agent-Mediate leaked the least counterparty weight ordering (`kendall_optimality = 0.8361` vs `0.8729` SAO Boulware and `0.8838` Single-Text).

---

## 3. Stage 2 Results: `S-AgenticPay` Multi-Issue LLM Contract Comparison (`H4`)

At Gate 2, the 3-task pilot (`$1.0027` spend) verified `100%` `A1` reproduction of unmodified `AgenticPay` (`OpenAILLM`) and locked `R = 3` (`12 tasks × 3 reps = 36` paired trials per LLM family; total Stage 2 spend `$9.6758` of `$20.00` cap):

| Arm | Model (`temperature = 0.0`) | Trust Model | `GlobalScore` (disc.) | `GlobalScore` (undisc.) | Feasible Deal % | Principal IR Viol. % | Unparseable / Timeout % | Mean Msgs | Mean Tokens | Mean USD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A2 (Ceiling)** | `exact_numeric` | Operator sees sealed private inputs | **`94.95`** | **`95.91`** | **`100.0%`** | **`0.0%`** | `0.0%` | **`4.0`** | `0` | `\$0.0000` |
| **A1 (Chat)** | `google/gemini-3.8-flash` | No trusted party | `45.67` | `47.80` | `88.9%` | `0.0%` | `0.0%` | `13.8` | `106,934` | `\$0.1353` |
| **A3 (Tools)** | `google/gemini-3.8-flash` | Operator sees sealed private inputs (signed mandates) | `42.87` | `44.77` | `58.3%` | **`0.0%`** | `33.3%` | **`7.7`** | **`47,361`** | **`\$0.0882`** |
| **A1 (Chat)** | `openai/gpt-4.1-mini` | No trusted party | `35.06` | `35.90` | `61.1%` | **`38.9%`** | `0.0%` | `5.8` | `27,769` | `\$0.0118` |
| **A3 (Tools)** | `openai/gpt-4.1-mini` | Operator sees sealed private inputs (signed mandates) | `-0.31` | `0.00` | `0.0%` | **`0.0%`** | `0.0%` | `6.2` | **`17,073`** | **`\$0.0056`** |

- **`H4_gemini_3_8_flash` (`Δ = -2.79`, `95% CI [-15.27, +10.28]`, `p_Holm = 0.6151` — Not supported):** On the `24/36` completed HTTP disputes (`21` `PROPOSAL_ACCEPTED` + `3` `UNRESOLVED`), `A3` outperformed `A1` by **`+17.12` points** (`64.39` vs `47.27`, exploratory `p_raw = 0.0079`, averaging **`73.68`** when settled vs `51.72` for `A1`), while reducing tokens by `55.7%` and USD cost by `34.8%`. The `12/36` aborts split into `7` Round-1 reasoning-token overflows under `max_tokens = 2048` and `5` local-server 120s wall-clock sweeps during host sleep/queuing.
- **`H4_gpt_4_1_mini` (`Δ = -35.37`, `95% CI [-46.22, -24.63]`, `p_Holm = 5.96e-07` — Not supported):** Direct chat (`A1`) closed `100%` of dialogues **but violated principal reservations (`U < 0`) on `38.9%` (`14/36`) of contracts**. Mediated tool-calling with Ed25519 signed mandates (`A3`) reduced walk-away violations to **`0.0%` (`0/36`)**, safely exiting via `Rules v1.5.0`'s `STALLED` rule (`3.1` rounds, `\$0.0056`) when non-reasoning Round-1 declarations failed to overlap.

---

## 4. `a2a-dispute-bench` (`v0.1.0`) Seed Commercial Suite & Limitations

On the 15-scenario post-contract commercial seed suite (`scenarios/s_dispute_seed.jsonl`: SLA remediation, partial refund + redelivery, and x402 / ERC-8183 USDC escrow release), `Agent-Mediate v0.3.0` (both `@agent-mediate/core` and live HTTP + `15/15` verified `Ed25519Signature2026` outcomes) achieves **`0.8811–0.9019` ZOPA Nash ratio (`100.0%` ZOPA deal rate, `100.0%` Pareto-optimality, `0.0%` IR violations, `0.0%` no-ZOPA trap false deals)** versus **`0.2639–0.3389` (`33.3–58.3%` ZOPA deal rate)** for `Split-the-Difference`.

**Explicit Limitations & Scope Boundaries:**
1. **Operator Trust Model:** In `v0.3.0`, private declarations are hidden from the counterparty (modulo the quantified `H3` stand-in reflection signal) and committed in hash-chained audit logs, **but the platform operator sees sealed inputs in cleartext** (no TEE or MPC in `v0.3.0`).
2. **Myerson–Satterthwaite Trade-Off:** No budget-balanced bilateral mechanism can simultaneously guarantee ex-post efficiency, voluntary individual rationality, and dominant-strategy truthfulness under incomplete information (`H1a` / `H5`).
3. **Domain Scope:** `Rules v1.5.0` targets monotone linear-additive numeric issues (`1..5` issues); unordered categorical or non-monotonic curved utility domains and `> 2`-party disputes are out of scope.
4. **Actionable Engineering Fixes Identified for Post-Benchmark Releases:** (a) Normalize deficit reflection in `presentProposal` onto `[0, urAtRc]` to close the `H3` stand-in truncation side-channel; (b) enforce walk-away-aligned `determinationBounds` whenever binding determination is enabled (`H1b`); and (c) ship a deterministic client-side SDK/MCP valuation-to-declaration helper so LLM agents attain `A2`-level (`94.95`) translation reliability (`H4`).
