# Pre-Registration: External Benchmarking of Agent-Mediate (`prereg-v1`)

- **Tag:** `prereg-v1` (committed across all three benchmark repositories prior to any Stage 1 or Stage 2 run)
- **Date locked:** 2026-12-14
- **Plan baseline:** Implementation Plan v3.1 + Pre-`prereg-v1` Dual Review Reconciliation
- **System under test (frozen, read-only):**
  - Package: `@agent-mediate/core@0.3.0` (npm) and `agent-mediate==0.3.0` (PyPI)
  - Rules version: `RULES_VERSION = "1.5.0"`
  - Rules hash: `d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5`
  - Core configuration: unmodified `DEFAULT_CONFIG` (`maxRounds = 6`, `proposalFromRound = 2`, `stallThreshold = 0.05`, `stallWindow = 2`, `proposalBasis = "declared"`, `feeMode = "FILER_PAYS"`).
  - **Zero modifications** to `pieterjooste/agent-mediate` code, rules, or live production services during benchmarking.

---

## 1. Publication Pre-Commitment & Anti-Decision-Gap Enforcement

1. **Results will be published regardless of outcome.** Hypotheses will not be reshaped, narrowed, or dropped post hoc to obtain favorable results. Unflattering outcomes (for example, deal-loss rates under mutual strategic shading in voluntary mode, or walk-away violations under full-range determination) will be reported prominently alongside favorable outcomes.
2. **Deviation logging:** Any change made after `prereg-v1` is tagged (including Stage 2's cost-blind locking of `R` and exact OpenRouter model slugs before scored runs) must be appended to `DEVIATIONS.md` in the affected repository with date, rationale, and impact.
3. **Artifact-derived binding code gates (`a2a_dispute_bench.analysis.emit_gated_stage_report`):**
   - Expected digests are read directly from git (`git show prereg-v1:docs/preregistration.md` and `git show prereg-v1:scenarios/MANIFEST.sha256`), never supplied as caller arguments.
   - All frozen scenario and corpus files listed in `scenarios/MANIFEST.sha256` are re-hashed on disk before any headline report is emitted.
   - Gate pass/fail status is computed directly from machine-generated artifacts (pytest JUnit XML + `competitors.json` for Gate 0; 30-dispute HTTP/PyPI integrity JSONL for Gate 1; 3-task pilot JSON for Gate 2) — never from hand-edited boolean manifests.
   - Every headline output file is stamped with the `prereg-v1` commit SHAs of `a2a-dispute-bench`, `agent-mediate-anac-bench`, and `agent-mediate-agenticpay-bench`.

---

## 2. Pre-Registered Hypotheses & Multiplicity Families

Because Stage 1 requires zero API keys whereas Stage 2 depends on external LLM API execution, Holm–Bonferroni family-wise error-rate control ($\alpha = 0.05$) is partitioned into **two fixed stage families**:
- **Stage 1 confirmatory family (`m = 4`):** **{H1a, H1b, H2, H3}**
- **Stage 2 confirmatory family (`m = 2`):** **{H4 × Model Family 1, H4 × Model Family 2}**
- **H5** is descriptive (95% bootstrap CI only; no hypothesis test).

| ID | Confirmatory Hypothesis | Primary Suite & Metric | Primary Test & Scalar $p$-Value |
|---|---|---|---|
| **H1a** | At its ex-ante EGTA equilibrium, **voluntary-only** Agent-Mediate (`determinationConsent: false`) achieves a higher mean on-grid Nash-product ratio vs Oracle-Nash than the ex-ante equilibrium of the **ANL deployment game** at **ANL's best-performing step budget among `{20, 100, 500}`** | `S-Syn` ZOPA-positive scenarios (`N = 85`, seeds `1..85`); on-grid Nash-product ratio vs Oracle-Nash (`0.0` on no-deal or IR violation). Conservative tie-break: AM's **lowest** Nash-ratio equilibrium found vs ANL's **highest** | Paired by scenario (`N = 85`); 10,000-resample paired bootstrap 95% CI + two-sided Wilcoxon signed-rank (`p_H1a`) + Stage 1 Holm |
| **H1b** | Same primary comparison as H1a (`S-Syn` ZOPA-positive vs ANL best budget in `{20, 100, 500}`), with **final-offer determination** (`determinationConsent: true`, full-range `determinationBounds` primary; per-issue bounds at `W_i` reported as sensitivity), with IR-safe final-offer de-bluffing in the strategy space | `S-Syn` ZOPA-positive (`N = 85`); on-grid Nash-product ratio vs Oracle-Nash, **co-reported with walk-away (IR) violation rate** for both primary and sensitivity bounds | Paired by scenario (`N = 85`); 10,000-resample paired bootstrap 95% CI + two-sided Wilcoxon signed-rank (`p_H1b`) + Stage 1 Holm |
| **H2** | On **integrative** CaSiNo dialogues (distinct priority rankings across parties), ex-ante equilibrium Agent-Mediate exceeds human CaSiNo outcomes on **both** exact on-grid `% Pareto-optimal` and mean `joint points` | `S-CaSiNo` integrative subset (`30` ordered profiles across `779` dialogues; `6` identical-priority distributive profiles across `251` dialogues reported separately). Walk-aways score `10` joint pts (`5 + 5`) and `0` on unconditional Pareto-optimality | **Intersection–Union Test (IUT):** per-dialogue paired diff (`AM profile expectation − human dialogue`), 10,000-resample **profile-cluster bootstrap** + two-sided Wilcoxon signed-rank on the `30` profile-mean diffs; `p_H2 = max(p_Pareto, p_points)` (`>= 0.5` if either mean diff `<= 0`) + Stage 1 Holm |
| **H3** | **Matched-twin equivalence test:** on Round-2 pre-submission `viewFor(state, observer)` snapshots (`proposalFromRound = 2`, before either party submits), the stronger attacker among {L2 Logistic Regression, Gradient-Boosted Trees} cannot predict **declared ZOPA existence** with ROC-AUC `>= 0.60` | `S-H3` matched twins (`scenarios/s_h3_twins.jsonl`: `1,000` observer configs = `500` claimant + `500` respondent, seeds `1001..2000`, Twin `+` vs Twin `−` differing only in counterparty declared walk-away, `× K = 5` secrets = `10,000` observer views) | `GroupKFold(5)` grouped by `twinPairId`; 10,000-resample twin-cluster bootstrap with attacker selection (`max AUC`) **inside** each replicate; `p_H3 = min(1, 2 * Pr*(max_AUC* >= 0.60))` (so unadjusted `p_H3 < 0.05` iff 95% two-sided CI upper bound `< 0.60`) + Stage 1 Holm |
| **H4** | Within each tested LLM family, unmodified AgenticPay contract-mode `GlobalScore` is higher when the LLM acts through `agent-mediate==0.3.0` tools with signed mandates (**A3**) than in native AgenticPay chat (**A1**) | `S-AgenticPay` (`12` bilateral `text_only/` tasks × fixed `R` reps); `ΔGlobalScore = GlobalScore(A3) − GlobalScore(A1)` (primary = discounted unmodified scorer; undiscounted co-reported) | Paired by `task × rep` (`12 * R` pairs) per model family; paired bootstrap 95% CI + two-sided Wilcoxon signed-rank + Stage 2 Holm (`m = 2`) |
| **H5** *(descriptive)* | Equilibrium cost of strategic shading: share of ZOPA-positive scenarios ending without agreement across `AM-Eq-Voluntary` and `AM-Eq-Determination` (primary & sensitivity) | Deal-loss rate on ZOPA-positive scenarios (`S-Syn`, `S-ANL`, `S-CaSiNo`) | 10,000-resample bootstrap 95% CI only (descriptive) |

Secondary / exploratory analyses (explicitly labeled non-confirmatory): `S-ANL` and `S-CaSiNo` efficiency vs ANL budgets `{10, 20, 100, 500}` / `{20, 200}`; H3 true-ZOPA label, Rounds `3+` views, and unpaired `ΔAUC` (`full view` vs `own inputs only` on `scenarios/s_h3_robustness.jsonl`, checking upper 95% CI `< 0.05`); cross-protocol common-observer preference reconstruction.

---

## 3. Frozen Scenario Suites, Seeds, and Exclusions

All Stage 1 scenario suites are generated, validated against `schema/scenario.v1.schema.json`, and locked in `scenarios/MANIFEST.sha256` inside the `prereg-v1` commit before any mechanism run:

| Suite | File | Size & Seeds | Construction & Scope |
|---|---|---|---|
| **S-Syn** | `scenarios/s_syn.jsonl` | `100` scenarios (`seeds 1..85` ZOPA-positive, `86..100` no-ZOPA traps) | Evenly stratified across `m ∈ {1, 2, 3, 4, 5}` (`17` ZOPA + `3` trap per `m`); `100–1,000` discrete on-grid outcomes; opposing linear additive utilities |
| **S-ANL** | `scenarios/s_anl.jsonl` | `30` scenarios (`seeds 101..115` `anl2024` 1D zero-sum pies, `116..130` multi-pie monotonic linear divisions) | Verified `< 1e-12` equivalent to `negmas==0.18.0` `LinearAdditiveUtilityFunction` (`agent-mediate-anac-bench/scripts/generate_s_anl.py`) |
| **S-CaSiNo** | `scenarios/s_casino.jsonl` + `data/casino.json` | `36` ordered priority profiles weighted onto `1,030` human dialogues | `3` issues × `{0,1,2,3}` (`64` outcomes); `High/Med/Low = 5/4/3` pts/unit; `walk-away = 5` pts (`r = 5/36`, `0.0` snapping error). Integrative (`30` profiles / `779` dialogues) and identical-priority distributive (`6` profiles / `251` dialogues) reported separately |
| **S-H3** | `scenarios/s_h3_twins.jsonl` + `scenarios/s_h3_robustness.jsonl` | `1,000` matched-twin pairs (`2,000` records, `seeds 1001..2000`) + `1,000` unpaired records (`seeds 2001..3000`) | Balanced `500` claimant-observer + `500` respondent-observer across `m ∈ {1..5}`; uniform draws over EGTA `{m} × {weight_report}` |
| **S-AgenticPay** *(Stage 2)* | `PINNED_COMMIT.txt` (`1ff4e1a2686eac6a07ff559df6d50329c6fd9f69`) | `12` bilateral `text_only/` tasks (`3` per domain) | E-commerce, Food Delivery, Ride-hailing, Apartment Rental; unmodified contract-mode MAUT scorer (`_calculate_z_max`); `user_product_preference` fixed to ground truth (`docs/mapping.md`). **Privacy guard:** public `Issue("price")` bounds come strictly from public listing/domain ranges, never from private `buyer_max_price` / `seller_min_price` |

**Explicitly out of scope:** unordered categorical or curved non-linear 1D `TableFun` domains, ANL 2025 sequential multi-deal trees, multilateral (`> 2` party) disputes.

---

## 4. Arms, Frozen Competitor Roster, and Protocol Semantics

### 4.1 Stage 1 Arms & Mandatory Caveats
1. **Oracle-Nash** *(Trust model: Omniscient)* — exact on-grid Nash product maximizer (tie-broken by joint welfare).
2. **SAO Finalists** *(Trust model: No trusted party)* — frozen **8-agent incomplete-information roster** (`agent-mediate-anac-bench/competitors.json`):
   - `6` ANL 2026 finalists: `MirageV145` (1st), `PerikosV3` (2nd), `AaNanteLucky` (3rd), `AgentNexus_2.0`, `Anchor`, `Snake`
   - `2` NegMAS pure-utility incomplete-information baselines: `MiCRO`, `Boulware`
   - **SAO mechanics:** `SAOMechanism(n_steps=B, time_limit=None)`, full Cartesian round-robin in **both seat orders** (`First`/`Second`), `R = 5` repetitions per cell on `S-Syn` / `S-ANL` and `R = 10` on `S-CaSiNo`, budgets `B ∈ {10, 20, 100, 500}` on `S-Syn`/`S-ANL` and `B ∈ {20, 200}` on `S-CaSiNo`.
   - **Mandatory disclosure:** ANL 2026 finalists were originally designed for the combined `opp_anl2026` objective (normalized advantage + preference-concealing share), whereas our shootout evaluates efficiency and raw individual advantage `E[u − r]`, and restricts the deployment game to the 8-agent CPU-compatible incomplete-information roster. Both caveats will be disclosed prominently alongside the secondary top-single-agent results (which include pure-utility `MiCRO` and `Boulware`).
3. **Validated Klein Single-Text Mediator** *(Trust model: Sees accept/reject votes only)* — `anac_bench.single_text.run_klein_single_text` (`max_steps = 200`, neutral midpoint start, unit + share-proportional `{5%, 10%, 25%}` 1-issue and 2-issue mutations, IR gate), replacing buggy `negmas.st.HillClimbingSTMechanism`. Co-reports frontier reach rate (`%` ending on the exact discrete Pareto frontier).
4. **Split-the-Difference Mediator** *(Trust model: Sees sealed offers)* — single sealed per-issue offer per side; settles at grid-snapped per-issue midpoint iff offers cross on all issues.
5. **Human Outcomes** *(Trust model: No trusted party)* — CaSiNo `1,030`-dialogue outcomes.
6. **AM-Honest** *(Trust model: Operator sees sealed inputs)* — truthful declarations, linear concession to `W_true`, `K = 5` secrets.
7. **AM-Eq-Voluntary** *(H1a, Trust model: Operator sees sealed inputs)* — ex-ante EGTA equilibrium, `determinationConsent: false`.
8. **AM-Eq-Determination** *(H1b, Trust model: Operator sees sealed inputs)* — ex-ante EGTA equilibrium, `determinationConsent: true`; **primary** = full-range `mandate.bounds` & `determinationBounds`, **sensitivity** = per-issue bounds at `W_i`; walk-away violation rates reported for both.
9. **AM-Deviation Set** *(Trust model: Operator sees sealed inputs)* — unilateral deviations (`liar(0.05..0.5)`, `anchor`, `staller`, `weightLiar`, `informedWeightLiar`) against honest play and against the equilibrium profile (`ε`-regret check).

### 4.2 Fixed Secrets, Agent-Mediate Acceptance Rule, and Integrity Subsample
- **Deterministic `K = 5` secrets & salts (`k ∈ {0, 1, 2, 3, 4}`):**
  - `proposalSecret_k = sha256("a2a-dispute-bench/prereg-v1/proposal-secret/" + str(k))` (64-char hex)
  - `auditSalt_k = sha256("a2a-dispute-bench/prereg-v1/audit-salt/" + str(k))` (64-char hex)
  - Both `proposalKey = deriveProposalKey(proposalSecret_k, claimantDid, respondentDid, contractHash)` and `auditSalt_k` are passed to `createDispute`.
- **Fixed rational proposal-acceptance policy (all AM strategies):** In every bargaining round with an open proposal, a party submits `"accept"` iff its **true** utility of the shown proposal terms satisfies `U_true(shown) >= r_true - 1e-9` and lies within its active `mandate.bounds` (falling back to `"reject"` on `MANDATE_VIOLATION`); post-settlement Pareto improvements (`RESPOND_IMPROVEMENT`) are accepted iff within mandate and `U_true(imp) >= U_true(base) - 1e-9`.
- **Integrity subsample (`N = 30` disputes):** run against the unchanged local `agent-mediate` dev server (`PROPOSAL_SECRET = proposalSecret_0`, `X402_PAY_TO` unset, `GEMINI_API_KEY` unset) via PyPI `agent-mediate==0.3.0` with fresh `did:key` pairs per dispute. Gate 1 requires `30/30` (`100%`) offline `Ed25519Signature2026` + `RULES_HASH` verification and `100%` exact term parity with `am-runner.mjs`.

### 4.3 Ex-Ante EGTA Game Formulation, Strategy Space, and Solver Rules
- **Game level:** **One ex-ante asymmetric bimatrix game per suite** (`S-Syn`, `S-ANL`, `S-CaSiNo`) and per regime (voluntary, determination-primary, determination-sensitivity, ANL deployment game). On `S-CaSiNo`, the ex-ante game is solved over the empirical `1,030`-dialogue profile prior (before parties observe whether opponent priorities match), then scored separately on integrative vs distributive dialogues.
- **Payoff definition (identical across AM and ANL deployment games):** Seat payoff = mean **raw individual advantage** `u_true − r_true` (in `[0, 1]` normalized utility; `0.0` on no-deal, negative when full-range determination awards below `r_true`) averaged across all scenarios in the suite `× K = 5` secrets (or `× R` SAO reps).
- **AM strategy space:**
  - Walk-away shading `m ∈ {0, 0.05, 0.10, 0.20, 0.35}` via scalar Rule 0.2b (`r_decl = r_true + m * (1 - r_true)`, mapped via Rule 0.2a).
  - Weight report (`mapping.map_declared_weights`): `{truthful, permuted (rank-reversed), concentrated (0.90 top issue)}` on `S-Syn` / `S-ANL` (`5 × 3 = 15` voluntary strategies/side); all `6` priority orders + `concentrated` on `S-CaSiNo` (`5 × 7 = 35` voluntary strategies/side).
  - Final-offer de-bluffing (determination regime only): `λ ∈ {0, 0.5, 1.0}` (`{hold, half_debluff, full_debluff}`), radially scaling own-shares from `lastOffer` toward `r_true` when `U_true(lastOffer) > r_true` and snapping in own favor (`15 × 3 = 45` strategies/side on `S-Syn`/`S-ANL`; `35 × 3 = 105` on `S-CaSiNo`). Guarantees per-issue no-retraction, seat symmetry, and `U_true(finalOffer) >= r_true`.
- **Deterministic solver & conservative equilibrium selection:**
  1. Merge payoff-identical duplicate strategies (`tol = 1e-12`) and iteratively eliminate strictly dominated strategies (`eps = 1e-9`).
  2. Solve the reduced asymmetric bimatrix game via exact `nashpy` `support_enumeration()` if `max(m_C, m_R) <= 12`; otherwise run `lemke_howson()` across all initial dropped labels `0 .. (m_C + m_R - 1)` unioned with pure-strategy Nash enumeration and discrete-time replicator dynamics (`10,000` steps from uniform start). *(Note: when `> 12` undominated strategies remain, Lemke–Howson + pure scan + replicator dynamics is not guaranteed to find every connected component of equilibria; selection is over the **found** equilibrium set.)*
  3. **Confirmatory tie-break:** If multiple equilibria are found, evaluate **Agent-Mediate's lowest on-grid Nash-ratio equilibrium** against **the ANL deployment game's highest on-grid Nash-ratio equilibrium**. Co-report the uniform-start replicator attractor, role-averaged symmetric equilibrium, and **`ε`-regret** against `AM-Deviation` (and unfrozen builtins for ANL).

### 4.4 Stage 2 (AgenticPay LLM Comparison) Specification & Cost-Blind `R` Rule
- **Arms:** **A1** native AgenticPay chat (`max_rounds = 20`); **A3** same LLM acting strictly through `agent-mediate==0.3.0` tools with signed mandates in **voluntary mode (`determinationConsent: false`)** as primary, `temperature = 0.0` across both A1 and A3, frozen system/tool prompts committed prior to scored runs (**headline**); **A2** exact numeric translation (ceiling).
- **Model families (2):** Gemini Flash + one non-Google model family via OpenRouter. Exact OpenRouter model slugs are locked and logged in `agent-mediate-agenticpay-bench/DEVIATIONS.md` **at Gate 2 before any scored full run**.
- **3-task pilot & cost-blind repetition rule:**
  1. Run a 3-task pilot across A1/A2/A3; verify A1 reproduces unmodified AgenticPay outputs identically.
  2. Project 12-task full cost purely from pilot token/USD telemetry (blind to score differences): if projected cost at `R = 5` is `≤ $15`, lock `R = 5` for all 12 tasks; else if projected cost at `R = 3` is `≤ $20`, lock `R = 3` for all 12 tasks; if `R = 3` projects `> $20`, **stop and report**. Log `R` in `DEVIATIONS.md` before launching the 12-task run.
- **Malformed tool calls in A3:** At most `1` structured repair retry per malformed turn; unparseable runs are reported separately and never counted as successes.

---

## 5. Unified Scorer Edge Rules, Overhead, Leakage, and Trust Disclosure

1. **Scorer edge rules (`a2a_dispute_bench.scorer.score_outcome`):**
   - No-deal (`agreed_package is None`): `u_p = r_p`, `advantage_p = 0.0`, `ir_violation = False`, `nash_product = 0.0`, `nash_product_ratio = 0.0` when `oracle_nash_product > 1e-9` (`None` otherwise).
   - Settled deal violating either party's true walk-away (`u_p - r_p < -1e-6`): `ir_violation = True`, `nash_product = 0.0`, and `nash_product_ratio = 0.0`.
   - Scenarios with `oracle_nash_product <= 1e-9` (no-ZOPA traps or boundary-zero ZOPAs): excluded from `nash_product_ratio` means (`None`), with excluded counts always co-reported.
2. **Protocol-faithful overhead:** bargaining messages, total state-machine commands/mutations, LLM calls/tokens/USD (Stage 2), and wall-clock time on identical hardware — never comparing Agent-Mediate rounds 1:1 with SAO steps.
3. **Leakage:** **H3** (matched-twin Round-2 `viewFor` equivalence test) is **confirmatory**. Cross-protocol common-observer reconstruction (`kendall_optimality` + reservation MAE in `agent-mediate-anac-bench/docs/concealment.md`) is **exploratory/descriptive** and never uses ANAC "Concealing" branding.
4. **Trust-model column:** Mandatory in every comparative table (*Omniscient* / *No trusted party* / *Sees accept/reject only* / *Sees sealed offers* / *Operator sees sealed private inputs*).
