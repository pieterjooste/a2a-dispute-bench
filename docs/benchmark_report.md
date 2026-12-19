# Pre-Registered External Benchmarking of Blind-Assisted Agent Mediation (`prereg-v1`) and the `a2a-dispute-bench` Commercial Dispute Suite

- **Author:** Pieter Jooste (research and engineering execution assisted by Claude Opus 5.5, Gemini Neon, and Gemini Carbon on Google Antigravity)
- **Version:** Draft v2.3, 19 December 2026 (supersedes the 18 December draft; see §7 Errata)
- **Archival DOI (`a2a-dispute-bench` `v0.1.0`):** `10.5281/zenodo.25416872` (Concept DOI [Digital Object Identifier]: `10.5281/zenodo.25416871`; https://zenodo.org/records/25416872)
- **System under test (frozen, read-only):** `@agent-mediate/core@0.3.0` (npm) / `agent-mediate==0.3.0` (PyPI, Python Package Index), `RULES_VERSION = "1.5.0"`, `RULES_HASH = d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5`
- **Immutable pre-registration (`prereg-v1`):**
  - `a2a-dispute-bench`: `5305f62c9f83cf2e4c005cf62eb3e92d077b08f7` (`docs/preregistration.md` SHA-256 `4e3d2eba95af6fcf42d8a15578590473bfea1e4056ac6b044adc07207a089bf5`; `scenarios/MANIFEST.sha256` SHA-256 `71eb6b8cf112004bef44a8650e1133d6392f51fd27c4b7611aa51aeef811f1b9`)
  - `agent-mediate-anac-bench`: `29cfcf662cd07012c743d95db817cdfbe1db4291`
  - `agent-mediate-agenticpay-bench`: `87dcfc734032c354508be3ec2c9a85d6988c9f92`
- **Traceability:** Every reported number comes directly from the machine-generated result files listed in §8. Exploratory and post-hoc analyses are explicitly labelled.

---

> **Plain-English Summary (Four Key Takeaways)**
> 1. **Strong on multi-issue trade-offs (`H2` — supported):** When two parties value different issues differently (food, water, and firewood in the human CaSiNo dataset), Agent-Mediate finds an exact Pareto-optimal trade `100.0%` of the time versus `55.5%` for human negotiators — even when both sides strategically exaggerate their walk-aways. (Other exact-utility algorithms also outperform humans here.)
> 2. **Strategic bluffing causes deal loss (`H1a`, `H1b`, `H5` — not supported):** On tight synthetic disputes, mutual walk-away shading causes `25.9%` of feasible disputes to walk away in voluntary mode (`0.710` vs `0.799` for 500-step competition bots). Forcing an unbounded final-offer award eliminates walk-aways but violates a principal's walk-away limit `27.1%` of the time. **Bounding the award at each party's walk-away** eliminates those violations (`0.0%`) and brings efficiency statistically level with 500-step bots (`0.736` vs `0.799`, `p = 0.37`) in `7.7` messages instead of `438.7`.
> 3. **Privacy audit caught a real Round-2 leak (`H3` — not supported):** A classifier looking only at a party's own inputs and its Round-2 mediator view predicts whether walk-aways overlap with `0.761` AUC (Area Under the Curve; target `< 0.60`). Follow-up testing traced the cause to a range mismatch in no-zone stand-in proposals: linear rescaling fixes the matched-twin test (`0.552`), while full privacy across arbitrary dispute priors requires a protocol redesign.
> 4. **LLM translation is the bottleneck (`H4` — not supported):** On NeurIPS 2026 AgenticPay contracts, exact numeric input into Agent-Mediate reaches `94.95 / 100` (ceiling), more than double direct LLM-to-LLM chat (`45.67` on Gemini 3.8 Flash; `35.06` on gpt-4.1-mini, which signed below-walk-away deals `38.9%` of the time). Asking an LLM to normalize dollar weights and grid walk-aways inside one `2,048`-token Round-1 tool call tied direct chat on Gemini (`42.87`) and stalled out with `0/36` deals on gpt-4.1-mini. In an exploratory re-run removing the per-call token cap on Agent-Mediate tool calls, Gemini jumped to `62.49` (`+16.8` over direct chat; not confirmatory).

---

## Abstract

As autonomous AI (Artificial Intelligence) agents enter binding commercial workflows — API (Application Programming Interface) SLAs (Service-Level Agreements), automated data deliverables, and x402 / ERC-8183 milestone escrows — post-contract disputes need resolution mechanisms that respect each principal's walk-away mandate without exposing private valuations to the counterparty. We report a pre-registered, code-gated evaluation (`prereg-v1`) of **Agent-Mediate `v0.3.0` (`Rules v1.5.0`)** against four external benchmarks: (1) ANL (Automated Negotiation League) 2026 SAO (Stacked Alternating-Offers) finalists, analysed as an empirical deployment game; (2) a validated Klein-style single-text mediator (built after we identified three bugs in `negmas.st.HillClimbingSTMechanism`, since confirmed and fixed upstream by the NegMAS maintainer); (3) `1,030` human negotiations from **CaSiNo** (Campsite Negotiation corpus, NAACL [North American Chapter of the Association for Computational Linguistics] 2021); and (4) `12` multi-issue contract tasks from **AgenticPay** (NeurIPS [Conference on Neural Information Processing Systems] 2026) across two LLM (Large Language Model) families (`google/gemini-3.8-flash` and `openai/gpt-4.1-mini`).

We pre-registered **five confirmatory hypotheses tested as six Holm–Bonferroni-corrected comparisons** (`H4` is tested once per LLM family), plus one descriptive measure (`H5`). **One comparison is supported; five are not:**

- **Supported — `H2` (`p_Holm = 6.9e-6`):** On integrative CaSiNo profiles (`30` profiles, `773` dialogues), equilibrium Agent-Mediate reaches **`100.0%` vs `55.5%`** exact Pareto-optimal outcomes and **`39.85` vs `38.00`** joint points, with zero walk-away (IR, Individual Rationality) violations. Algorithmic baselines also beat humans here: the validated single-text mediator (truthful voting) reaches `100.0%` / `39.57`, and 200-step SAO reaches `72.3%` / `39.28`.
- **Not supported — `H1a` / `H1b` (vs ANL at 500 steps):** With both sides shading at equilibrium, voluntary Agent-Mediate scores `0.710` vs `0.799` mean Nash-product ratio on synthetic 1–5 issue disputes (two-sided Wilcoxon `p = 0.998`). Its **median** per-scenario difference is `+0.001` and it scores higher in `43` of `82` non-tied scenarios; the mean gap comes from **`25.9%` deal loss** under mutual shading (the Myerson–Satterthwaite efficiency trade-off). Full-range binding determination eliminates deal loss but forces below-walk-away awards in **`27.1%`** of runs (`0.696`, significantly *worse* than ANL, `p_Holm = 0.026`). With determination bounded at each party's walk-away (pre-registered sensitivity arm), Agent-Mediate is **statistically indistinguishable** from 500-step ANL (`0.736` vs `0.799`, 95% CI [Confidence Interval] `[−0.167, +0.035]`, `p = 0.37`) with **`0.0%`** violations and `7.7` vs `438.7` messages. Against 20-step ANL (`0.728`, `37.7` messages), voluntary Agent-Mediate is slightly lower.
- **Not supported — `H3` (counterparty privacy):** A matched-twin attacker predicts from the Round-2 `PartyView` whether a ZOPA (Zone of Possible Agreement) exists with **AUC `0.761`** (target `< 0.60`). An exploratory ablation (§2.4) locates the cause in a **range mismatch**: the stand-in reflects the shortfall 1:1, but shortfalls and real zone widths span different ranges. Dropping the `Math.max(0, …)` clamp alone barely changes AUC (`0.757`). Linearly rescaling the shortfall onto the zone-width range passes the matched-twin test (`0.552`) but still fails the pre-registered unpaired robustness check.
- **Not supported — `H4` (LLM tool-calling vs direct LLM chat on AgenticPay):** Gemini 3.8 Flash: `42.87` vs `45.67` (`p_Holm = 0.62`, statistical tie). gpt-4.1-mini: `−0.31` vs `35.06` (`p_Holm = 6.0e-7`, worse): through Agent-Mediate it reached **no deals (`0/36`)**, while in direct chat it closed all 36 dialogues but **`14/36` (`38.9%`) were below a principal's walk-away**. The exact-translation ceiling (`A2`: truthful, non-LLM) scores **`94.95`**, bounding what better translation could achieve. Both `A1` and `A3` ran under AgenticPay's `2,048`-token per-call cap, which truncated `7/36` Gemini Round-1 declarations when front-loading full preference normalization into a single tool call (plus `5` host-sleep server timeouts). In an exploratory per-call uncapped ablation on `A3` (§3.3), Gemini via Agent-Mediate scored `62.49` vs `45.67` for direct chat (`+16.8`; task-cluster 95% CI `[−4.7, +40.2]`, not confirmatory; `A1` remained at its native `2,048`/call cap).

We also release **`a2a-dispute-bench` `v0.1.0`** (Apache-2.0 code / CC-BY-4.0 [Creative Commons Attribution 4.0] data): `15` author-built seed scenarios for post-contract commercial A2A (Agent-to-Agent) disputes, an exact discrete scorer, and a neutral adapter interface with mandatory trust-model disclosure.

---

## Abbreviations and Notation

| Abbreviation / Symbol | Full Term / Meaning |
|---|---|
| **A1 / A2 / A3 / A3′** | Stage 2 AgenticPay experimental arms: **A1** = native direct LLM-to-LLM chat; **A2** = exact numeric translation ceiling (no LLM, truthful); **A3** = LLM acting via Agent-Mediate tools with signed mandates (`max_tokens = 2048`/call); **A3′** = exploratory uncapped per-call ablation of A3 (`max_tokens = None`). |
| **A2A** | Agent-to-Agent (autonomous software agents interacting directly). |
| **AGPL-3.0 / GPL-2.0+ / MIT** | Software licences: GNU Affero General Public License v3.0 / GNU General Public License v2.0 or later / Massachusetts Institute of Technology Licence. |
| **AM** | Agent-Mediate (`@agent-mediate/core@0.3.0` / `agent-mediate==0.3.0`, `Rules v1.5.0`). Variants: `AM-Honest` (truthful declarations), `AM-Eq-Voluntary` (equilibrium shading, voluntary settlement only), `AM-Eq-Determination` (equilibrium shading with final-offer binding determination). |
| **ANAC / ANL** | Automated Negotiating Agents Competition / Automated Negotiation League (annual bilateral negotiation benchmark). |
| **API** | Application Programming Interface. |
| **AUC** | Area Under the Receiver Operating Characteristic (ROC) Curve (`0.50` = random guess; `1.00` = perfect separation). `ΔAUC` = change in AUC when adding protocol views to an observer's own inputs. |
| **B** | Maximum negotiation step budget in SAO alternating-offers runs (`B ∈ {10, 20, 100, 200, 500}`). |
| **CaSiNo** | Campsite Negotiation dialogue corpus (Chawla et al., NAACL 2021; `1,030` human negotiations over food, water, and firewood). |
| **CC-BY-4.0** | Creative Commons Attribution 4.0 International data licence. |
| **CI** | Confidence Interval (95% bootstrap interval unless stated otherwise). |
| **CPU** | Central Processing Unit (denotes agents runnable without GPU/PyTorch/TensorFlow). |
| **DOI** | Digital Object Identifier (Zenodo release archive). |
| **Ed25519 / Ed25519Signature2026** | Edwards-curve Digital Signature Algorithm (cryptographic signature format used on Agent-Mediate mandates and outcomes). |
| **EGTA** | Empirical Game-Theoretic Analysis (solving equilibrium strategy profiles from simulated payoff matrices). |
| **ERC-8183** | Ethereum Request for Comments 8183 (milestone-based agent job and escrow standard). |
| **GLEE** | Framework and Benchmark for Language-based Economic Environments (Shapira et al., 2024; NeurIPS 2026 workshop follow-up citing the "decision gap"). |
| **H1a, H1b, H2, H3, H4, H5** | Pre-registered hypotheses: `H1a` voluntary vs ANL; `H1b` determination vs ANL; `H2` integrative CaSiNo vs humans; `H3` Round-2 matched-twin privacy; `H4` AgenticPay LLM comparison; `H5` descriptive shading deal-loss rate. |
| **HTTP** | Hypertext Transfer Protocol. |
| **IR** | Individual Rationality (a deal is IR-valid iff neither party settles worse than its true walk-away reservation utility `r`). |
| **IUT** | Intersection–Union Test (composite hypothesis passes only if *every* component test passes; `p = max(p_i)`). |
| **JSON / JSONL / XML** | JavaScript Object Notation / JSON Lines (one JSON object per line) / Extensible Markup Language. |
| **JUnit** | Machine-readable XML test-result format emitted by `pytest`. |
| **K** | Number of deterministic proposal-split secrets per dispute (`K = 5` in Stage 1). |
| **LLM** | Large Language Model. |
| **m** | Walk-away shading margin (`r_decl = r_true + m · (1 − r_true)`, grid `m ∈ {0, 0.05, 0.10, 0.20, 0.35}`). |
| **MAE** | Mean Absolute Error (used for reservation-value reconstruction error; lower = more leakage). |
| **MPC / TEE** | Multi-Party Computation / Trusted Execution Environment (cryptographic or hardware confidential compute; not yet present in `v0.3.0`). |
| **NAACL / NeurIPS** | North American Chapter of the Association for Computational Linguistics / Conference on Neural Information Processing Systems. |
| **NegMAS** | Negotiations Managed by Agent Simulations (Python negotiation framework maintained by Dr. Yasser Mohammad). |
| **npm / PyPI** | Node Package Manager / Python Package Index. |
| **p_raw / p_Holm** | Unadjusted two-sided p-value / Holm–Bonferroni family-wise error-adjusted p-value (`α = 0.05`). |
| **pp** | Percentage points (arithmetic difference between two percentages). |
| **R** | Number of repetitions per task in Stage 2 (`R = 3`, locked cost-blind at Gate 2). |
| **S-Syn / S-ANL / S-CaSiNo / S-H3 / S-Dispute** | Benchmark scenario suites: `S-Syn` (100 synthetic 1–5 issue domains), `S-ANL` (30 divide-the-pie domains), `S-CaSiNo` (36 CaSiNo priority profiles), `S-H3` (1,000 matched-twin pairs + 1,000 unpaired), `S-Dispute` (15 commercial A2A seed disputes). |
| **SAO** | Stacked Alternating-Offers protocol (`SAOMechanism`; unmediated sequential offer exchange). |
| **SD** | Standard Deviation. |
| **SHA-256** | Secure Hash Algorithm 256-bit (cryptographic file-integrity digest). |
| **SLA** | Service-Level Agreement. |
| **USD / USDC** | United States Dollar / USD Coin (dollar-pegged stablecoin used in x402 / ERC-8183 escrows). |
| **x402** | HTTP `402 Payment Required` open agent-payment and escrow protocol. |
| **ZOPA** | Zone of Possible Agreement (non-empty set of outcomes strictly acceptable to both parties' true walk-aways). |
| **ε-regret** | Maximum unilateral utility gain achievable by deviating to an out-of-grid strategy against the equilibrium profile. |

---

## 1. Pre-Registration Enforcement and License Architecture

Recent work on autonomous research workflows (Agarwal & Sharma, *A Multi-Agent Research Lab for GLEE*, NeurIPS 2026 Interpreting Agent Behavior workshop) describes a **"decision gap"**: validation checks that appear in logs without blocking headline claims. In `a2a-dispute-bench`, `analysis.emit_gated_stage_report` enforces code-level binding gates:

1. **Immutable git-tag verification:** Expected SHA-256 digests of `docs/preregistration.md` and `scenarios/MANIFEST.sha256` are read directly from `git show prereg-v1:…` across all three repositories; report emission fails immediately on any post-tag drift.
2. **Gate 0 (unit equivalence and competitor roster):** Parses machine-generated `pytest` JUnit XML outputs verifying `< 1e-9` affine utility equivalence across NegMAS, CaSiNo, AgenticPay, and `@agent-mediate/core@0.3.0`, alongside `competitors.json` (`8` CPU-compatible incomplete-information agents including `6` ANL 2026 finalists). Stage 1 Gate 0 verified `23` tests (`17 + 5 + 1`, 15 Dec), Stage 2 Gate 0 verified `28` tests (`17 + 5 + 6`, 17 Dec, after adding Stage 2 runner tests), and the complete suite now runs `31` tests (`20 + 5 + 6`, after adding Stage 3a seed/adapter tests) — all passing with `0` failures and `0` skipped.
3. **Gate 1 (live HTTP and cryptographic parity):** Verifies `30/30` stratified live HTTP disputes via PyPI `agent-mediate==0.3.0` against the unchanged local server: `30/30` offline `Ed25519Signature2026` + hash-chained audit-log verifications, `30/30` `RULES_HASH` matches, and `30/30` exact term parity with `runners/am-runner.mjs`.
4. **Gate 2 (AgenticPay scorer parity and cost-blind `R` lock):** Verifies `A1` scorer parity against unmodified AgenticPay (`OpenAILLM`) by replaying recorded completions (`6/6` within `1e-12`), and locks the Stage 2 repetition count strictly from pilot cost telemetry (`R = 3`).

**License isolation:** All NegMAS (`AGPL-3.0`) and ANL (`GPL-2.0+`) code is isolated in `agent-mediate-anac-bench` (`AGPL-3.0-or-later`; `anl-agents` has no declared licence and is installed at runtime with `--no-deps`, never vendored). All AgenticPay (`MIT`) code is isolated in `agent-mediate-agenticpay-bench` (`MIT`).

---

## 2. Stage 1: Mechanism Comparison (`S-Syn`, `S-ANL`, `S-CaSiNo`) and `H3` Privacy Audit

### 2.1 Confirmatory Stage 1 Family (`m = 4`, Holm–Bonferroni `α = 0.05`; two-sided Wilcoxon tests as pre-registered)

| ID | Suite & Comparison | Primary Metric | Agent-Mediate | Baseline | Mean Diff (95% CI) | `p_raw` | `p_Holm` | Decision |
|---|---|---|---:|---:|---|---:|---:|---|
| **H1a** | `S-Syn` ZOPA (`N = 85`): `AM-Eq-Voluntary` vs ANL deployment eq. (best budget `B = 500`) | On-grid Nash ratio | `0.7100` | `0.7989` | `−0.0889` (`[−0.1837, +0.0013]`) | `0.998` | `1.000` | Not supported |
| **H1b** | Same, `AM-Eq-Determination` (full-range, primary) | On-grid Nash ratio (`0` on IR violation) | `0.6958` | `0.7989` | `−0.1030` (`[−0.1765, −0.0300]`) | `0.0086` | `0.0259` | Not supported (significant, **opposite** direction) |
| **H2** | `S-CaSiNo` integrative (`30` profiles / `773` dialogues): `AM-Eq-Voluntary` vs humans | IUT: exact Pareto-optimal % & joint points | `100.0%` / `39.85` | `55.5%` / `38.00` | `+44.5 pp` (`[+38.9, +49.5]`) / `+1.85` (`[+1.60, +2.10]`) | `1.7e-6` | **`6.9e-6`** | **Supported** |
| **H3** | `S-H3` matched twins (`1,000` pairs / `10,000` Round-2 views) | Equivalence: `max AUC < 0.60` | `0.7609` | bound `0.60` | CI `[0.7425, 0.7788]` | `1.000` | `1.000` | Not supported |

**Distributional detail (exploratory, same paired data):**
- **`H1a`:** The median per-scenario difference is `+0.0013`; Agent-Mediate scores higher in `43` and lower in `39` of `82` non-tied scenarios. The mean gap is driven entirely by the disputes that fail to settle under mutual shading (deal rate `74.1%` vs `96.5%`).
- **`H1b` sensitivity (per-issue determination bounds at walk-away):** `0.7358` vs `0.7989`, mean diff `−0.063` (`[−0.167, +0.035]`), `p = 0.366`, median `+0.029`, higher in `53` of `83` non-tied scenarios, `0.0%` walk-away (IR) violations.

### 2.2 Cross-Mechanism Comparison (`S-Syn` ZOPA `N = 85`; `S-ANL` `N = 30`)

*Mandatory caveats:* (a) ANL 2026 finalists (`MirageV145`, `PerikosV3`, `AaNanteLucky`, `AgentNexus_2.0`, `Anchor`, `Snake`) were designed for the combined `opp_anl2026` objective (normalized advantage plus preference concealment), whereas we score Nash-product efficiency and raw advantage `E[u − r]`; the deployment game uses the 8-agent CPU-compatible roster, which also includes pure-utility `MiCRO` and `Boulware`. (b) Rows mix **equilibrium** play with **truthful** play; truthful rows are upper bounds on what those mechanisms achieve against strategic parties. (c) Message counts are protocol-faithful totals and should never be compared 1:1 across protocols as "rounds".

| Mechanism Arm | Trust Model | Behaviour | `S-Syn` Nash Ratio | `S-Syn` Deal % | `S-Syn` Walk-Away (IR) Viol. % | `S-Syn` Messages | `S-ANL` Nash Ratio |
|---|---|---|---:|---:|---:|---:|---:|
| Oracle-Nash | Omniscient | — | `1.0000` | `100.0%` | `0.0%` | `0.0` | `1.0000` |
| AM-Honest (voluntary) | Operator sees sealed private inputs | Truthful | `0.9656` | `100.0%` | `0.0%` | `5.0` | `0.9502` |
| ANL deployment eq. (`B = 500`) | No trusted party | Equilibrium | `0.7989` | `96.5%` | `0.0%` | `438.7` | `0.8469` |
| AM-Eq-Determination (bounded, sensitivity) | Operator sees sealed private inputs | Equilibrium | `0.7358` | `76.5%` | `0.0%` | `7.7` | `0.8716` |
| ANL deployment eq. (`B = 20`) | No trusted party | Equilibrium | `0.7284` | `95.3%` | `0.0%` | `37.7` | `0.6463` |
| **AM-Eq-Voluntary (`H1a`)** | Operator sees sealed private inputs | Equilibrium | `0.7100` | `74.1%` | `0.0%` | `6.8` | `0.7461` |
| AM-Eq-Determination (full-range, `H1b` primary) | Operator sees sealed private inputs | Equilibrium | `0.6958` | `100.0%` | **`27.1%`** | `9.0` | `0.8818` *(IR `3.3%`)* |
| Validated Klein single-text (frontier reach `75.8%`) | Sees accept/reject votes only | Truthful voting | `0.6699` | `89.4%` | `0.0%` | `142.0` | `0.7095` |
| ANL deployment eq. (`B = 100`) | No trusted party | Equilibrium | `0.5964` | `84.7%` | `0.0%` | `198.9` | `0.5708` |
| ANL deployment eq. (`B = 10`) | No trusted party | Equilibrium | `0.5874` | `84.7%` | `0.0%` | `18.3` | `0.6845` |
| Split-the-difference | Sees sealed offers | Truthful offers | `0.3308` | `51.8%` | `0.0%` | `2.0` | `0.5872` |

*Notes.* Walk-away (IR) violation rates are computed across all `100` `S-Syn` scenarios including `15` no-zone traps, where full-range determination forces an award in every run. The ANL deployment-game equilibrium is **non-monotonic in budget** (`B = 20` > `B = 100` on both suites): on `S-Syn`, the deployment equilibria are `(Boulware, Anchor)` at `B = 10` and `B = 20`, shifting to defensive `(Anchor, MirageV145)` at `B = 100`, before fine-grid pure-utility `(MiCRO, MiCRO)` dominates at `B = 500` (also `(MiCRO, MiCRO)` on `S-ANL` at `B = 500`). At `B = 500` on `S-Syn`, out-of-roster `ε`-regret against unfrozen NegMAS builtins (`{Linear, Conceder, NashSeeker}`) is `0.0000`; secondary top-single-finalist self-play (`Anchor`) achieves `0.6800` (`94.1%` deals, `979.2` messages) and the 8-agent round-robin mean is `0.3710` (`59.2%` deals). `S-ANL` comparisons are exploratory and untested.

### 2.3 `H5` (Descriptive): Cost of Strategic Shading and Equilibrium Diagnostics

| Suite | Regime | ZOPA Deal Loss (95% CI) | Walk-Away (IR) Viol. (all) | Selected Equilibrium (Claimant / Respondent) | Out-of-Grid `ε`-Regret | Symmetric-Eq. Nash Ratio | Replicator Attractor |
|---|---|---|---:|---|---:|---:|---:|
| `S-Syn` | Voluntary | `25.9%` (`[16.5, 35.3]`) | `0.0%` | `m = 0.20` truthful / `m = 0.35` truthful | `0.0000` | `0.585` | `0.710` |
| `S-Syn` | Determination, full-range | `0.0%` | `27.1%` | mixed, `m = 0.35` (hold / half-debluff / concentrated) | `0.0273` | `0.776` | `0.746` |
| `S-Syn` | Determination, bounded | `23.5%` (`[15.3, 32.9]`) | `0.0%` | `m = 0.35` truthful hold / same | `0.0001` | `0.736` | `0.736` |
| `S-ANL` | Voluntary | `21.9%` (`[11.4, 33.6]`) | `0.0%` | mixed `m = 0.20` / `0.35` truthful | `0.0000` | `0.760` | `0.860` |
| `S-ANL` | Determination, full-range | `0.0%` | `3.3%` | `m = 0.35` truthful hold / same | `0.0317` | `0.882` | `0.882` |
| `S-ANL` | Determination, bounded | `10.0%` (`[0.0, 23.3]`) | `0.0%` | `m = 0.35` truthful hold / same | `0.0002` | `0.872` | `0.872` |
| `S-CaSiNo` | Voluntary | `0.0%` | `0.0%` | `m = 0.35` truthful / same | `0.0000` | `0.986`* | `0.986`* |
| `S-CaSiNo` | Determination (both) | `0.0%` | `0.0%` | `m = 0.35` truthful hold / same | `0.0943` | `0.986`* | `0.986`* |

*\*On `S-CaSiNo`, the ex-ante game is solved over all `36` dialogue-weighted profiles (`0.986` overall; `0.982` on the `30` integrative profiles).*

**Key disclosures:**
1. **Equilibria sit at the edge of the strategy grid.** Almost every selected equilibrium uses the largest pre-registered shading level (`m = 0.35`). Out-of-grid `ε`-regret (unilateral deviations including `liar(0.5)`) is `≈ 0` in voluntary mode, but non-trivial in determination mode (`0.027–0.094`), so `H5` deal-loss estimates may be lower bounds. Future grids should extend to `m ≥ 0.50`.
2. **Conservative equilibrium selection.** Per `prereg-v1`, Agent-Mediate is evaluated at its *lowest* found equilibrium. On `S-ANL` voluntary, found equilibria span `0.746–0.864`; we report `0.746`.
3. **Deviation robustness (exploratory).** Against honest play on `S-Syn`, `anchor` and `staller` deviations gain nothing (`0.000`); walk-away shading gains up to `+0.069` (`liar(0.35)`); uninformed weight misreporting loses (`−0.084`); informed weight misreporting (requiring knowledge of the counterparty's weights) gains `+0.040`.
4. **Symmetric shading vs secret-split dispersion on wide-ZOPA domains.** On integrative CaSiNo, `AM-Eq-Voluntary` achieves a slightly higher Nash ratio than `AM-Honest` (`0.9820` vs `0.9575`) despite slightly lower joint points (`39.85` vs `40.13`). `Oracle-Nash` evaluates the symmetric 50-50 (`α = 0.5`) Nash product with respect to `r_true = 5/36`, whereas Agent-Mediate draws secret asymmetric bargaining weights `split = α_k ≠ 0.5` across `K = 5` secrets. When `r_decl = 5/36` (`AM-Honest`), the wide declared zone lets asymmetric `α_k` shift a shared middle-priority item by one discrete unit on some secrets; symmetric `m = 0.35` shading narrows the declared zone around the midpoint, pinning `α_k` closer to the 50-50 split (the same effect accounts for `0.9019` vs `0.8881` on wide-ZOPA `S-Dispute` scenarios in §4).

**CaSiNo context for `H2` (integrative subset, `30` profiles / `773` human dialogues):**

| Arm | Trust Model | Behaviour | Exact Pareto-Optimal % | Mean Joint Points | Deal % |
|---|---|---|---:|---:|---:|
| Oracle-Nash | Omniscient | — | `100.0%` | `40.20` | `100.0%` |
| AM-Honest | Operator sees sealed private inputs | Truthful | `100.0%` | `40.13` | `100.0%` |
| **AM-Eq-Voluntary (`H2`)** | Operator sees sealed private inputs | Equilibrium | `100.0%` | `39.85` | `100.0%` |
| Validated Klein single-text | Sees accept/reject votes only | Truthful voting | `100.0%` | `39.57` | `100.0%` |
| ANL deployment eq. (`B = 200`) | No trusted party | Equilibrium | `72.3%` | `39.28` | `100.0%` |
| **CaSiNo humans** | No trusted party | Human chat | `55.5%` | `38.00` | `97.9%` |
| ANL deployment eq. (`B = 20`) | No trusted party | Equilibrium | `27.3%` | `36.81` | `100.0%` |
| Split-the-difference | Sees sealed offers | Truthful offers | `0.0%` | `37.00` | `100.0%` |

On the identical-priority (distributive) subset (`6` profiles, `257` dialogues), every complete split is Pareto-optimal; humans reach `96.5%` (walk-aways score `0`) and all algorithmic arms reach `100.0%`. Because the CaSiNo walk-away (`5` points of `36`) sits far below typical outcomes, shading never breaks overlap there; `0.0%` `H5` deal loss on CaSiNo therefore does not generalise to tight-margin disputes.

### 2.4 `H3`: Round-2 Privacy Audit and Exploratory Ablation

**Confirmatory result.** At the start of Round 2, before either side submits, an attacker observing one party's own inputs and its `PartyView` predicts whether the declared walk-aways overlap with `AUC = 0.7609` (gradient-boosted trees; L2 logistic regression `0.7296`). The dominant feature is the shown proposal's surplus over the observer's declared walk-away (standardized logistic coefficient `+0.88`). In `@agent-mediate/core@0.3.0`, when declared walk-aways do not overlap, `presentProposal` shows each side a stand-in proposal whose pseudo-zone width equals the declared shortfall (reflected 1:1 below the observer's frontier ceiling `urAtRc`). When walk-aways do overlap, the real proposal reflects the actual zone width. The two cases are indistinguishable only if shortfalls and zone widths follow the same distribution under the deployment prior — which the mechanism cannot guarantee and `S-H3` twins do not have.

**Exploratory robustness check (pre-registered criterion: `ΔAUC` upper 95% CI `< 0.05`) — also fails:** On `1,000` unpaired scenarios, own inputs alone give `AUC = 0.7907` and own inputs + Round-2 view give `0.8340` (`ΔAUC = +0.0433`, 95% CI `[+0.0213, +0.0653]`).

**Exploratory ablation (not pre-registered; throwaway patched copies of `@agent-mediate/core@0.3.0`, identical pipeline; `agent-mediate-anac-bench/scripts/run_h3_ablation.py`):**

| Variant of No-Zone Stand-In | Matched-Twin Max AUC (95% CI) | Passes `< 0.60`? | Unpaired `ΔAUC` (95% CI) |
|---|---|---|---|
| `baseline` (`v0.3.0`, reproduces confirmatory run) | `0.7609` (`[0.7425, 0.7788]`) | No | `+0.0433` (`[+0.0213, +0.0653]`) |
| `noclamp` (drop `Math.max(0, …)`) | `0.7566` (`[0.7379, 0.7749]`) | No | `+0.0425` (`[+0.0201, +0.0641]`) |
| `smooth` (exponential map onto `(0, urAtRc]`) | `0.7973` (`[0.7808, 0.8135]`) | No (worse) | `+0.0611` (`[+0.0375, +0.0853]`) |
| `linear_rescale` (shortfall range `(0, 1 − urAtRc]` mapped linearly onto `[0, urAtRc]`) | `0.5518` (`[0.5354, 0.5685]`) | **Yes** | `+0.0414` (`[+0.0227, +0.0660]`) |
| `indep_split` (width keyed to secret `split`, independent of shortfall) | `0.5973` (`[0.5814, 0.6132]`) | No (borderline) | `+0.0526` (`[+0.0343, +0.0699]`) |
| `own_only` (reference bound: shown terms never depend on counterparty walk-away) | `0.5051` (`[0.4989, 0.5140]`) | **Yes** | `+0.0085` (`[−0.0052, +0.0220]`) |

**Interpretation:**
- **Range mismatch, not the clamp.** Dropping the clamp changes AUC by only `−0.004`. In the observer's counterparty-utility units, the shortfall spans `(0, 1 − urAtRc]` while a real zone's width spans `[0, urAtRc]`. Reflecting 1:1 produces stand-in surpluses on a different range than real proposals.
- **Linear rescaling fixes the matched-twin channel.** Linearly mapping `(0, 1 − urAtRc]` onto `[0, urAtRc]` passes the confirmatory criterion (`0.5518`, CI upper `0.5685`). An exponential map makes the leak worse (`0.7973`), showing that exact functional form matters.
- **The unpaired robustness check still fails.** On natural unpaired scenarios, `linear_rescale` leaves `ΔAUC` unchanged (`+0.0414`, CI upper `0.0660 > 0.05`) because matching *ranges* does not match the *distributions* of shortfalls and zone widths under a given prior. Only the `own_only` reference bound passes both criteria, and that bound requires a different reveal/settlement step to be deployable.
- **Bottom line.** `linear_rescale` is a cheap, worthwhile `v0.4.0` candidate that closes the matched-twin channel; full Round-2 privacy across priors needs a protocol design change. The `presentProposal` docstring (*"X can't tell from existence, shape or position … whether a zone exists"*) overstates `v0.3.0`'s guarantee.

**Exploratory common-observer reconstruction (`S-Syn`, `68` multi-issue ZOPA scenarios; no CIs; descriptive only):**

| Observer's Information | Trust Model | Weight-Order Reconstruction (`kendall_optimality`, higher = more leakage) | Reservation MAE (lower = more leakage) |
|---|---|---:|---:|
| Prior only (no protocol information) | None (prior only) | `0.8570` | `0.1259` |
| Agent-Mediate Round-2 view | Operator sees sealed private inputs | `0.8361` | `0.1165` |
| SAO (`B = 100`) vs `MirageV145` | No trusted party | `0.8612` | `0.1268` |
| SAO (`B = 100`) vs `Boulware` | No trusted party | `0.8729` | `0.0991` |
| Validated Klein single-text | Sees accept/reject votes only | `0.8838` | `0.1261` |
| Split-the-difference | Sees sealed offers | `0.8570` | `0.1085` |

All protocols sit close to the prior-only baseline on weight order; Agent-Mediate's view yields no weight-order reconstruction above the prior, and reduces reservation-estimation error by `~7.5%` relative to the prior (less than `Boulware` and split-the-difference, more than Klein and `MirageV145`).

---

## 3. Stage 2: AgenticPay LLM Comparison (`H4`)

### 3.1 Confirmatory Result

Gate 2 locked `R = 3` (`12` tasks × `3` repetitions = `36` paired trials per model family). Total confirmatory Stage 2 spend (3-task pilot + 180 full trials): `$9.6758`.

| Arm | Model (`temperature = 0`) | Trust Model | `GlobalScore` (Discounted) | `GlobalScore` (Undiscounted) | Feasible Deal % | Walk-Away (IR) Viol. % | Unparseable / Timeout % | Messages | Tokens | USD / Dispute |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **A2 (ceiling; truthful exact translation, no LLM)** | — | Operator sees sealed private inputs | `94.95` | `95.91` | `100.0%` | `0.0%` | `0.0%` | `4.0` | `0` | `$0.0000` |
| A1 (direct chat) | `gemini-3.8-flash` | No trusted party | `45.67` | `47.80` | `88.9%` | `0.0%` | `0.0%` | `13.8` | `106,934` | `$0.1353` |
| A3 (LLM via Agent-Mediate tools) | `gemini-3.8-flash` | Operator sees sealed private inputs (signed mandates) | `42.87` | `44.77` | `58.3%` | `0.0%` | `33.3%` | `7.7` | `47,361` | `$0.0882` |
| A1 (direct chat) | `gpt-4.1-mini` | No trusted party | `35.06` | `35.90` | `61.1%` | **`38.9%`** | `0.0%` | `5.8` | `27,769` | `$0.0118` |
| A3 (LLM via Agent-Mediate tools) | `gpt-4.1-mini` | Operator sees sealed private inputs (signed mandates) | `−0.31` | `0.00` | `0.0%` | `0.0%` | `0.0%` | `6.2` | `17,073` | `$0.0056` |

| Hypothesis | Mean Δ (`A3 − A1`) | 95% CI (Pair Bootstrap, Pre-Registered) | 95% CI (Task-Cluster Bootstrap, Sensitivity) | Tasks with `A3 > A1` | `p_Holm` | Decision |
|---|---:|---|---|---:|---:|---|
| `H4_gemini_3_8_flash` | `−2.79` | `[−15.27, +10.28]` | `[−14.71, +7.99]` | `5/12` | `0.615` | Not supported (tie) |
| `H4_gpt_4_1_mini` | `−35.37` | `[−46.22, −24.63]` | `[−53.86, −18.23]` | `0/12` | `6.0e-7` | Not supported (`A3` worse) |

Because the 36 pairs are 12 tasks × 3 temperature-0 repetitions, the task-cluster bootstrap is the more conservative interval; both conclusions are unchanged. Gemini `A3` is unstable across repetitions (mean within-task sample SD [Standard Deviation, `ddof = 1`] `35.7` vs `5.4` for `A1`; population SD [`ddof = 0`] `29.1` vs `4.4`).

- **`gpt-4.1-mini`:** Through Agent-Mediate it reached **no deals** (`36/36` ended `UNRESOLVED: STALLED` after `~3.1` rounds). The signed mandates prevented any below-walk-away outcome, but the arm delivered no commercial value. In direct chat it closed every dialogue, and `14/36` (`38.9%`) agreements were below at least one principal's walk-away.
- **`A2` is not a competing arm:** It applies truthful, exact numeric translation without an LLM and without strategic behaviour, showing the headroom between today's LLM translation and the mechanism's ceiling.

### 3.2 Failure-Mode and Harness Diagnostics (see `DEVIATIONS.md`)

1. **`max_tokens = 2048` per-call cap under front-loaded Round-1 normalization:** Both `A1` and `A3` ran with `temperature = 0.0` and `max_tokens = 2048` per LLM call (in `A1`, unmodified AgenticPay `BuyerAgent.respond()` and `SellerAgent.respond()` explicitly pass `temperature=0.0, max_tokens=2048`). In `A1`, reasoning spreads across `~13.8` incremental single-offer chat calls (`mean = 1,218` completion tokens/call, with raw-text fallback if `<message>` truncates). In `A3`, Round 1 packs weight normalization (`sum = 1.0`), discrete grid walk-away selection, and an opening offer into a single `tool_choice`-required call, causing `7` of `12` Gemini `A3` failures (`finish_reason = 'length'` before emitting `tool_calls`).
2. **Host-sleep timeouts:** `5` Gemini `A3` disputes expired under the unchanged server's 120 s round timeout while the host laptop slept or queued requests (`wall_clock_sec` `736–1,380` s). These are harness failures, not model failures. Per `prereg-v1`, all `12` rows remain in the primary analysis and are penalised.

**Post-hoc, conditional on completion (not pre-registered; survivorship-biased):** On the `24/36` Gemini `A3` disputes that completed without a tool or timeout failure, `A3` averaged `64.39` vs `47.27` for `A1` on the same `task × rep` pairs. Because completion is itself an outcome of the arm, this comparison does not estimate a causal effect.

### 3.3 Exploratory Ablation: `A3′` (Gemini, Per-Call `max_tokens` Uncapped on `A3`)

**Not pre-registered, not part of the Holm family; the confirmatory `H4` result above stands.** `A3′` tests whether Gemini's Round-1 failures were driven by the `2,048`-token per-call ceiling by re-running Gemini `A3` with `max_tokens = None` and the host kept awake (`caffeinate -i`), paired against the existing confirmatory `A1` rows (`max_tokens = 2048` per call in unmodified AgenticPay; `35/35` completed `A3′` HTTP disputes verified `Ed25519Signature2026` + `RULES_HASH`). Note the per-call asymmetry in `A3′`'s favour (`A3′` uncapped per call vs `A1` `2,048`/call, though `A3′` still consumes `43.4%` fewer total tokens across a dispute). 36 trials cost `$5.0134` (plus a `$0.3931` 3-trial cost pilot whose rows were lost to a harness write issue; cumulative OpenRouter spend across Stage 2 + pilot + `A3′` = `$15.0823`; see `DEVIATIONS.md`).

| Arm (`gemini-3.8-flash`) | Trust Model | `GlobalScore` | Feasible Deal % | Walk-Away (IR) Viol. % | Unparseable / Timeout | Messages | Tokens (Reasoning) | USD / Dispute |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A1 direct chat, `max_tokens = 2048`/turn (confirmatory) | No trusted party | `45.67` | `88.9%` | `0.0%` | `0/36` | `13.8` | `106,934` (`14,169`) | `$0.1353` |
| A3 tools, `max_tokens = 2048`/turn (confirmatory) | Operator sees sealed private inputs | `42.87` | `58.3%` | `0.0%` | `12/36` | `7.7` | `47,361` (`17,144`) | `$0.0882` |
| **A3′ tools, uncapped/turn (exploratory)** | Operator sees sealed private inputs | **`62.49`** | `80.6%` | `0.0%` | `1/36` | `9.7` | `60,487` (`30,799`) | `$0.1393` |

| Exploratory Comparison | Mean Δ | 95% CI (Pair Bootstrap) | 95% CI (Task-Cluster Bootstrap) | Tasks with `A3′ > A1` | Wilcoxon `p` (Two-Sided, Unadjusted) |
|---|---:|---|---|---:|---:|
| `A3′ − A1` | `+16.82` | `[+0.56, +32.53]` | `[−4.65, +40.24]` | `9/12` | `0.077` |
| `A3′ − A3` (effect of uncapping `A3` + awake host) | `+19.61` | `[+1.19, +37.15]` | — | — | `0.046` |

**Reading.** Uncapping per-call `max_tokens` on `A3` (with the host kept awake) eliminated all `finish_reason = 'length'` failures and lifted Gemini's mediated score from `42.87` to `62.49` (`+16.8` over confirmatory `A1`, `0.0%` walk-away violations, `43.4%` fewer total tokens at `+3.0%` USD). The pair bootstrap excludes zero, but the more conservative task-cluster interval and the Wilcoxon test do not, and `A1` was not re-run uncapped. This is a suggestive, exploratory result: front-loading full preference normalization into one `2,048`-token Round-1 call was the primary failure driver for Gemini, and a new pre-registered test (ideally pairing uncapped `max_tokens` across both arms or testing a client-side valuation helper) is needed before claiming that mediated tool-calling beats direct chat. The one remaining failure was a server round timeout (`INVALID_STATE` after 3 Round-1 LLM calls took `163.8` s against the 120 s round limit). `gpt-4.1-mini` was not re-run because its `A3` failures were stalls, not truncations.

---

## 4. `a2a-dispute-bench` `v0.1.0` Commercial Seed Suite (`S-Dispute`)

On `15` author-built seed scenarios (`12` with a zone of agreement, `3` no-zone traps; spanning SLA remediation, partial refund + redelivery, and x402 / ERC-8183 USDC escrow release):

| Adapter | Trust Model | Behaviour | ZOPA Nash Ratio (95% CI) | ZOPA Deal % | Exact Pareto-Optimal (ZOPA) | Walk-Away (IR) Viol. | Trap False Deals | Ed25519 Verified |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Oracle-Nash (reference ceiling) | Omniscient | — | `1.0000` (`[1.000, 1.000]`) | `100%` | `100%` | `0%` | `0%` | — |
| Agent-Mediate core | Operator sees sealed private inputs | Truthful | `0.8881` (`[0.793, 0.965]`) | `100%` | `75%` | `0%` | `0%` | — |
| Agent-Mediate HTTP | Operator sees sealed private inputs | Truthful | `0.8811` (`[0.762, 0.974]`) | `100%` | `75%` | `0%` | `0%` | `15/15` |
| Agent-Mediate core, symmetric shading `m = 0.20` | Operator sees sealed private inputs | Shaded (`m = 0.20`) | `0.9019` (`[0.802, 0.987]`) | `100%` | `75%` | `0%` | `0%` | — |
| Agent-Mediate core, shaded `m = 0.20` + bounded determination | Operator sees sealed private inputs | Shaded (`m = 0.20`, half-debluff) | `0.9019` (`[0.802, 0.987]`) | `100%` | `75%` | `0%` | `0%` | — |
| Split-the-difference | Sees sealed offers | Truthful offers | `0.3389` (`[0.127, 0.575]`) | `58.3%` | `25%` | `0%` | `0%` | — |
| Split-the-difference, shading `0.20` | Sees sealed offers | Shaded (`0.20`) | `0.2639` (`[0.028, 0.514]`) | `33.3%` | `25%` | `0%` | `0%` | — |

**Caveats.** The scenarios were written by the Agent-Mediate author and are scored on the Nash objective Agent-Mediate optimizes; `n = 15`; the only non-reference baseline is split-the-difference; Agent-Mediate entries are author-submitted reference entries, not equilibrium play. Treat the seed suite as an open starting point for third-party adapters, not as evidence of superiority.

---

## 5. Limitations

1. **Operator trust model.** Private declarations are hidden from the counterparty (subject to the `H3` leak) and committed in hash-chained audit logs, but the `v0.3.0` operator sees sealed inputs in cleartext (no TEE or MPC).
2. **Myerson–Satterthwaite trade-off.** No budget-balanced bilateral mechanism guarantees ex-post efficiency, voluntary individual rationality, and truthful incentives simultaneously; `H1a` / `H5` quantify that cost for Agent-Mediate's voluntary mode.
3. **Strategy-space boundary.** Equilibria sit at the edge of the shading grid (`m = 0.35`, §2.3).
4. **Domain scope.** Monotone linear-additive numeric issues (1–5 issues), two parties. Categorical, non-monotone, and multi-party disputes are out of scope.
5. **Stage 2 scale.** 12 tasks, two LLM families, `temperature = 0`, one prompt version; per-call `max_tokens = 2048` front-loading sensitivity on Round 1 and 5 host-sleep timeouts (§3.2).
6. **Seed suite scope.** Author-built and small (`n = 15`, §4).

## 6. Engineering Hypotheses for Post-Benchmark Releases (Untested)

1. **`H3`:** (a) Short term, linearly rescale the shortfall onto the zone-width range in `presentProposal` (passes the matched-twin criterion in our ablation at `AUC = 0.552`); (b) longer term, Round-2 shown terms that do not depend on the counterparty's walk-away, with a separate reveal/settlement step (the only ablation variant that also passed the unpaired robustness check at `ΔAUC = +0.0085`). Either change must be re-tested under a new pre-registration.
2. **`H1b`:** Default `determinationBounds` to declared walk-aways whenever `determinationConsent: true` (the bounded arm had `0.0%` violations in every suite).
3. **`H4`:** Provide a deterministic client-side helper that converts raw linear valuations into normalized declarations, so LLMs do not normalize weights inside a single tool call. Whether this lets LLM agents approach the `A2` ceiling (`94.95`) is an open question for a future pre-registered test.

## 7. Errata (vs. 18 December Draft v1)

The 18 December draft contained transcription errors relative to the machine-generated result files. All have been corrected above:
- **§2.2 table:** Klein single-text (`0.8180 / 98.8% / 800` → `0.6699 / 89.4% / 142.0`), `AM-Honest` (`0.9737` → `0.9656`; `S-ANL 0.9427` → `0.9502`), ANL budgets' deal rates and message counts (Draft v1's message column mixed steps and messages), `AM-Eq-Voluntary` `S-ANL` (`0.5621` → `0.7461`), split-the-difference (`0.4859` → `0.3308`; `S-ANL 0.7712` → `0.5872`), and Agent-Mediate determination message counts.
- **`H1a`:** Draft v1's annotation *"one-directional; two-sided `0.068`"* was wrong; `p_raw = 0.998` is the pre-registered two-sided Wilcoxon p-value.
- **`H5` bounded-determination deal loss:** `21.2%` → `23.5%`.
- **`H3` unpaired AUCs:** `0.8699 / 0.9132` → `0.7907 / 0.8340` (`ΔAUC = +0.0433` was correct). Draft v1 blamed the clamp alone; the ablation (§2.4) shows the cause is the range mismatch, and linear rescaling passes matched-twin `< 0.60` but not unpaired robustness.
- **Common-observer comparison:** Now includes the prior-only baseline; *"leaked the least"* is withdrawn.
- **Seed suite:** ZOPA Pareto-optimality `100%` → `75%`; `agent-mediate-core-v0.3.0-det-walkaway-bounded` behaviour corrected to shaded (`m = 0.20`, half-debluff).
- **Gate 0 test counts:** Clarified all three verified stages (`23` at Stage 1 Gate 0, `28` at Stage 2 Gate 0, `31` in the full current suite).
- **CaSiNo integrative count:** `prereg-v1` text says `779` / `251`; the hash-locked frozen data and all analyses use `773` / `257` (`DEVIATIONS.md`).
- **Stage 2 backtick formatting:** Fixed literal `\$` escapes inside code spans so dollar values render cleanly.

## 8. Machine-Generated Result Files

- **Stage 1:** `a2a-dispute-bench/results/stage1/stage1_gated_report.json`; `agent-mediate-anac-bench/results/stage1/{STAGE1_RESULTS.md, am_egta.json, sao_and_baselines.json, leakage_h3.json}`
- **H3 ablation:** `agent-mediate-anac-bench/results/exploratory/h3_ablation_results.json`
- **Stage 2:** `a2a-dispute-bench/results/stage2/stage2_gated_report.json`; `agent-mediate-agenticpay-bench/results/stage2/full_trials.jsonl`
- **A3′ ablation:** `agent-mediate-agenticpay-bench/results/stage2_exploratory/{a3_uncapped_trials.jsonl, a3_uncapped_summary.json}`
- **Seed suite:** `a2a-dispute-bench/leaderboard/leaderboard.v1.json`, `results/stage3a/dispute_seed_runs.jsonl`
