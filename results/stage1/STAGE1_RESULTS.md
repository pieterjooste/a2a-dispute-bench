# Stage 1 Benchmark Report — Agent-Mediate `v0.3.0` (`Rules v1.5.0`) vs ANAC/NegMAS, Single-Text, Baselines & CaSiNo Humans

- **Binding Gate Status:** `GATES_PASSED` (`stage = stage1`, `tag = prereg-v1`)
- **Locked `prereg-v1` Commits:**
  - `a2a-dispute-bench`: `5305f62c9f83cf2e4c005cf62eb3e92d077b08f7`
  - `agent-mediate-anac-bench`: `29cfcf662cd07012c743d95db817cdfbe1db4291`
  - `agent-mediate-agenticpay-bench`: `87dcfc734032c354508be3ec2c9a85d6988c9f92`
- **Verified `preregistration.md` SHA-256:** `4e3d2eba95af6fcf42d8a15578590473bfea1e4056ac6b044adc07207a089bf5`
- **Verified `scenarios/MANIFEST.sha256` SHA-256:** `71eb6b8cf112004bef44a8650e1133d6392f51fd27c4b7611aa51aeef811f1b9`
- **Gate 0 Artifact Check:** `23` unit tests passing across 3 JUnit XMLs; `8` frozen incomplete-info competitors (`6` ANL 2026 finalists).
- **Gate 1 HTTP/PyPI Integrity Check:** `30/30` (`100%`) live local HTTP disputes via PyPI `agent-mediate==0.3.0` passed offline `Ed25519Signature2026` + public audit-chain verification, `RULES_HASH` verification (`d3d37841...cff5`), and `100%` exact term parity with `am-runner.mjs`.

> **Mandatory ANL Caveat (`prereg-v1` §4.1):** ANL 2026 finalists were originally designed for the combined `opp_anl2026` objective (normalized advantage + preference-concealing share), whereas our shootout evaluates raw individual advantage `E[u − r]` and on-grid Nash-product efficiency across the 8-agent CPU-compatible incomplete-information roster (which includes pure-utility `MiCRO` and `Boulware`).

---

## 1. Stage 1 Confirmatory Hypothesis Family (`m = 4`, Holm–Bonferroni `alpha = 0.05`)

| ID | Hypothesis Summary | Effect / Statistic (`95% CI`) | Raw `p` | Holm `p` | Outcome |
|---|---|---|---|---|---|
| **H1a** | `AM-Eq-Voluntary` > ANL Deployment Eq at best budget (`B=500`) on `S-Syn` ZOPA (`N=85`) | `ΔNashRatio = -0.0889` (`[-0.1837, +0.0013]`; `0.7100` vs `0.7989`) | `0.9982` | `1` | **Not supported** (Myerson–Satterthwaite `25.9%` deal loss under mutual shading; `0.0%` IR violations; beats ANL at `B=10` `0.5874` & `B=100` `0.5964`) |
| **H1b** | `AM-Eq-Determination` (full-range primary) > ANL Deployment Eq (`B=500`) on `S-Syn` ZOPA (`N=85`) | `ΔNashRatio = -0.1030` (`[-0.1765, -0.0300]`; `0.6958` vs `0.7989`) | `0.008619` *(two-sided, opposite sign)* | `0.02586` *(opposite sign)* | **Not supported — rejected in opposite direction** (`27.1%` full-range IR violations scored `0.0`; sensitivity per-issue `W_i` bounds reaches `0.7358` with `0.0%` IR violations; on `S-ANL` `AM-Eq-Determination` beats ANL `B=500` `0.8818` vs `0.8469`) |
| **H2** | `AM-Eq` > CaSiNo Humans on integrative dialogues (`30` profiles / `773` dialogues) on **both** `% Pareto` & `joint pts` (IUT) | `ΔPareto = +44.5 pp` (`[+38.9, +49.5]`); `ΔPts = +1.85` (`[+1.60, +2.10]`) | `1.728e-06` | **`6.911e-06`** | **Supported (`p_Holm = 6.91e-06`)** (`100.0%` vs `55.5%` Pareto-optimal; `39.85` vs `38.00` joint pts; `0.0%` deal loss & `0.0%` IR violations) |
| **H3** | Matched-twin Round-2 `PartyView` `max(AUC_LR, AUC_GBDT) < 0.60` (`1,000` twin pairs, `10,000` views) | `max AUC = 0.7609` (`[0.7425, 0.7788]`, `hist_gbdt`) | `1` | `1` | **Not supported (audit finding!)** — unscaled reflection deficit in `presentProposal` (`open_proposal_surplus_over_decl_walkaway`) distinguishes stand-ins on matched twins; unpaired `ΔAUC = +0.0433` |

---

## 2. Primary Mechanism Shootout Table: `S-Syn` (`100` domains: `85` ZOPA + `15` no-ZOPA traps)

| Arm | Trust Model | Nash Ratio (ZOPA) | Mean `E[u − r]` | ZOPA Deal Rate | No-ZOPA Trap Deal Rate | IR Violation Rate | `% Pareto-Opt` (all) | Mean Messages | Mutations / Steps | CPU ms / run |
|---|---|---|---|---|---|---|---|---|---|---|
| **Oracle-Nash** | Omniscient | `1.0000` | `0.2450` | `100.0%` | `0.0%` | `0.0%` | `85.0%` | `0.0` | `0.0` | `0.00` |
| **AM-Honest (Voluntary)** | Operator sees sealed inputs | `0.9656` | `0.2441` | `100.0%` | `0.0%` | `0.0%` | `85.0%` | `5.0` | `11.0` | `0.16` |
| **AM-Eq-Voluntary (H1a)** | Operator sees sealed inputs | `0.7100` | `0.2155` | `74.1%` | `0.0%` | `0.0%` | `63.0%` | `6.8` | `12.8` | `0.16` |
| **AM-Eq-Determination (Primary, H1b)** | Operator sees sealed inputs | `0.6958` | `0.1891` | `100.0%` | `100.0%` | `27.1%` | `82.6%` | `9.0` | `15.0` | `0.20` |
| **AM-Eq-Determination (Sensitivity, `W_i` bounds)** | Operator sees sealed inputs | `0.7358` | `0.2136` | `76.5%` | `0.0%` | `0.0%` | `65.0%` | `7.7` | `13.7` | `0.19` |
| **SAO ANL Deployment Eq (`B=10`)** | No trusted party | `0.5874` | `0.1988` | `84.7%` | `0.0%` | `0.0%` | `37.0%` | `18.3` | `9.6` | `13.42` |
| **SAO ANL Deployment Eq (`B=20`)** | No trusted party | `0.7284` | `0.2177` | `95.3%` | `0.0%` | `0.0%` | `51.0%` | `37.7` | `19.4` | `19.89` |
| **SAO ANL Deployment Eq (`B=100`)** | No trusted party | `0.5964` | `0.2077` | `84.7%` | `0.0%` | `0.0%` | `54.8%` | `198.9` | `99.9` | `70.37` |
| **SAO ANL Deployment Eq (`B=500`)** **(Best ANL, H1a/b ref)** | No trusted party | `0.7989` | `0.2347` | `96.5%` | `0.0%` | `0.0%` | `82.0%` | `438.7` | `220.0` | `320.46` |
| SAO Population Round-Robin Mean (`B=500`) | No trusted party | `0.3710` | `0.1519` | `59.2%` | `0.0%` | `0.0%` | `38.7%` | `978.7` | `489.7` | `320.46` |
| SAO Top Single Finalist Self-Play (`Anchor`, `B=500`) | No trusted party | `0.6800` | `0.2341` | `94.1%` | `0.0%` | `0.0%` | `70.0%` | `979.2` | `490.2` | `320.46` |
| **Validated Klein Single-Text** (frontier reach `75.8%`) | Sees accept/reject votes only | `0.6699` | `0.2151` | `89.4%` | `0.0%` | `0.0%` | `57.6%` | `142.0` | `46.7` | `0.15` |
| **Split-the-Difference** (`W_true`) | Sees sealed offers | `0.3308` | `0.0869` | `51.8%` | `0.0%` | `0.0%` | `18.0%` | `2.0` | `2.0` | `0.01` |

---

## 3. Secondary Suite: `S-ANL` (`30` divide-the-pie domains: `15` 1D zero-sum + `15` multi-pie monotonic)

| Arm | Trust Model | Nash Ratio | Mean `E[u − r]` | Deal Rate | IR Violation Rate | `% Pareto-Opt` | Mean Messages | Mutations / Steps |
|---|---|---|---|---|---|---|---|---|
| **Oracle-Nash** | Omniscient | `1.0000` | `0.2914` | `100.0%` | `0.0%` | `100.0%` | `0.0` | `0.0` |
| **AM-Honest (Voluntary)** | Operator sees sealed inputs | `0.9502` | `0.2906` | `100.0%` | `0.0%` | `100.0%` | `4.0` | `10.0` |
| **AM-Eq-Voluntary** | Operator sees sealed inputs | `0.7461` | `0.2507` | `78.1%` | `0.0%` | `78.1%` | `5.7` | `11.7` |
| **AM-Eq-Determination (Primary)** | Operator sees sealed inputs | `0.8818` | `0.2889` | `100.0%` | `3.3%` | `100.0%` | `8.0` | `14.0` |
| **AM-Eq-Determination (Sensitivity, `W_i` bounds)** | Operator sees sealed inputs | `0.8716` | `0.2728` | `90.0%` | `0.0%` | `90.0%` | `7.9` | `13.9` |
| **SAO ANL Deployment Eq (`B=10`)** | No trusted party | `0.6845` | `0.2595` | `93.3%` | `0.0%` | `66.7%` | `17.8` | `9.5` |
| **SAO ANL Deployment Eq (`B=20`)** | No trusted party | `0.6463` | `0.2784` | `96.7%` | `0.0%` | `90.0%` | `36.6` | `19.0` |
| **SAO ANL Deployment Eq (`B=100`)** | No trusted party | `0.5708` | `0.2705` | `96.7%` | `0.0%` | `80.0%` | `195.2` | `98.4` |
| **SAO ANL Deployment Eq (`B=500`)** | No trusted party | `0.8469` | `0.2860` | `100.0%` | `0.0%` | `100.0%` | `192.5` | `96.8` |
| **Validated Klein Single-Text** | Sees accept/reject votes only | `0.7095` | `0.2648` | `98.0%` | `0.0%` | `78.0%` | `68.5` | `22.2` |
| **Split-the-Difference** (`W_true`) | Sees sealed offers | `0.5872` | `0.1533` | `66.7%` | `0.0%` | `53.3%` | `2.0` | `2.0` |

---

## 4. Human Comparison Suite: `S-CaSiNo` (`1,030` dialogues across `36` profiles — Integrative vs Identical-Priority Distributive)

| Arm | Trust Model | Subset | Nash Ratio | Deal Rate | IR Viol | `% Pareto-Opt` (uncond) | Mean Joint Points |
|---|---|---|---|---|---|---|---|
| **Oracle-Nash** | Omniscient | Integrative (`30` prof / `773` diag) | `1.0000` | `100.0%` | `0.0%` | `100.0%` | `40.20` |
| **Oracle-Nash** | Omniscient | Identical-Priority (`6` prof / `257` diag) | `1.0000` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **CaSiNo Humans (H2 baseline)** | No trusted party | Integrative (`30` prof / `773` diag) | `0.8646` | `97.9%` | `0.0%` | `55.5%` | `38.00` |
| **CaSiNo Humans (H2 baseline)** | No trusted party | Identical-Priority (`6` prof / `257` diag) | `0.9247` | `96.5%` | `0.0%` | `96.5%` | `35.09` |
| **AM-Honest (Voluntary)** | Operator sees sealed inputs | Integrative (`30` prof / `773` diag) | `0.9575` | `100.0%` | `0.0%` | `100.0%` | `40.13` |
| **AM-Honest (Voluntary)** | Operator sees sealed inputs | Identical-Priority (`6` prof / `257` diag) | `0.9600` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **AM-Eq-Voluntary (H2 primary)** | Operator sees sealed inputs | Integrative (`30` prof / `773` diag) | `0.9820` | `100.0%` | `0.0%` | `100.0%` | `39.85` |
| **AM-Eq-Voluntary (H2 primary)** | Operator sees sealed inputs | Identical-Priority (`6` prof / `257` diag) | `0.9988` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **AM-Eq-Determination (Primary)** | Operator sees sealed inputs | Integrative (`30` prof / `773` diag) | `0.9820` | `100.0%` | `0.0%` | `100.0%` | `39.85` |
| **AM-Eq-Determination (Primary)** | Operator sees sealed inputs | Identical-Priority (`6` prof / `257` diag) | `0.9988` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **SAO ANL Deployment Eq (`B=20`)** | No trusted party | Integrative (`30` prof / `773` diag) | `0.7968` | `100.0%` | `0.0%` | `27.3%` | `36.81` |
| **SAO ANL Deployment Eq (`B=20`)** | No trusted party | Identical-Priority (`6` prof / `257` diag) | `0.9763` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **SAO ANL Deployment Eq (`B=200`)** | No trusted party | Integrative (`30` prof / `773` diag) | `0.9494` | `100.0%` | `0.0%` | `72.3%` | `39.28` |
| **SAO ANL Deployment Eq (`B=200`)** | No trusted party | Identical-Priority (`6` prof / `257` diag) | `1.0000` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **Validated Klein Single-Text** | Sees accept/reject votes only | Integrative (`30` prof / `773` diag) | `0.8137` | `100.0%` | `0.0%` | `100.0%` | `39.57` |
| **Validated Klein Single-Text** | Sees accept/reject votes only | Identical-Priority (`6` prof / `257` diag) | `0.7870` | `100.0%` | `0.0%` | `100.0%` | `36.00` |
| **Split-the-Difference** (`W_true`) | Sees sealed offers | Integrative (`30` prof / `773` diag) | `0.7474` | `100.0%` | `0.0%` | `0.0%` | `37.00` |
| **Split-the-Difference** (`W_true`) | Sees sealed offers | Identical-Priority (`6` prof / `257` diag) | `0.7870` | `100.0%` | `0.0%` | `100.0%` | `36.00` |

---

## 5. Descriptive Hypothesis H5: Equilibrium Cost of Strategic Shading (`10,000`-Resample Bootstrap `95% CI`)

| Suite | Regime | ZOPA Deal-Loss Rate (`95% CI`) | Overall IR Violation Rate | Equilibrium Support (Claimant / Respondent) | Out-of-Grid Non-Omniscient `ε`-Regret |
|---|---|---|---|---|---|
| `S-Syn` | `voluntary` | `25.9%` (`[16.5%, 35.3%]`) | `0.0%` | C: `m0.20_truthful:1.00` / R: `m0.35_truthful:1.00` | `0.0000` |
| `S-Syn` | `determination_primary` | `0.0%` (`[0.0%, 0.0%]`) | `27.1%` | C: `m0.35_truthful_hold:0.26`, `m0.35_truthful_half_debluff:0.73`, `m0.35_concentrated_hold:0.02` / R: `m0.35_truthful_hold:0.06`, `m0.35_truthful_half_debluff:0.34`, `m0.35_concentrated_hold:0.60` | `0.0273` |
| `S-Syn` | `determination_sensitivity` | `23.5%` (`[15.3%, 32.9%]`) | `0.0%` | C: `m0.35_truthful_hold:1.00` / R: `m0.35_truthful_hold:1.00` | `0.0001` |
| `S-ANL` | `voluntary` | `21.9%` (`[11.4%, 33.6%]`) | `0.0%` | C: `m0.20_truthful:0.53`, `m0.35_truthful:0.47` / R: `m0.20_truthful:0.21`, `m0.35_truthful:0.79` | `0.0000` |
| `S-ANL` | `determination_primary` | `0.0%` (`[0.0%, 0.0%]`) | `3.3%` | C: `m0.35_truthful_hold:1.00` / R: `m0.35_truthful_hold:1.00` | `0.0317` |
| `S-ANL` | `determination_sensitivity` | `10.0%` (`[0.0%, 23.3%]`) | `0.0%` | C: `m0.35_truthful_hold:1.00` / R: `m0.35_truthful_hold:1.00` | `0.0002` |
| `S-CaSiNo` | `voluntary` | `0.0%` (`[0.0%, 0.0%]`) | `0.0%` | C: `m0.35_truthful:1.00` / R: `m0.35_truthful:1.00` | `0.0000` |
| `S-CaSiNo` | `determination_primary` | `0.0%` (`[0.0%, 0.0%]`) | `0.0%` | C: `m0.35_truthful_hold:1.00` / R: `m0.35_truthful_hold:1.00` | `0.0943` |
| `S-CaSiNo` | `determination_sensitivity` | `0.0%` (`[0.0%, 0.0%]`) | `0.0%` | C: `m0.35_truthful_hold:1.00` / R: `m0.35_truthful_hold:1.00` | `0.0943` |

---

## 6. Confirmatory H3 & Exploratory Cross-Protocol Common-Observer Reconstruction

### 6.1 Confirmatory H3 Audit Finding (`presentProposal` Unscaled Reflection Asymmetry)
- **Matched-twin test (`1,000` twin pairs, `10,000` Round-2 pre-submission `viewFor` snapshots):** `HistGradientBoostingClassifier` achieved `AUC = 0.7609` (`95% CI [0.7425, 0.7788]`), L2 Logistic Regression achieved `AUC = 0.7296` (`p_H3 = 1.0`, equivalence bound `< 0.60` **not met**).
- **Pinpointed feature attribution:** Standardized L2 logistic regression identifies `open_proposal_surplus_over_decl_walkaway` (`coef = +0.8844`) as the dominant leakage channel.
- **Exact mathematical root cause in `@agent-mediate/core@0.3.0` (`mechanism.ts` L735–766):** When no declared ZOPA exists, `presentProposal` computes `deficit = r_opp - u_opp_at_r_obs ∈ (0, 1 - u_opp_at_r_obs]` and reflects it **1:1 without domain rescaling** (`r_opp_ref = max(0, u_opp_at_r_obs - deficit)`). Whenever `u_opp_at_r_obs > 0.5` (e.g., `0.75`), a stand-in's reflected surplus `u_opp_at_r_obs - r_opp_ref` is strictly capped at `1 - u_opp_at_r_obs = 0.25`, whereas real ZOPA proposals span `[0, 0.75]`; conversely when `u_opp_at_r_obs < 0.5`, `max(0, ...)` clamps `r_opp_ref` at `0`.
- **Natural unpaired scenario impact (`scenarios/s_h3_robustness.jsonl`, `5,000` views):** Observer own inputs alone already yield `AUC = 0.7907`; adding the full Round-2 `PartyView` yields `AUC = 0.8340`, a small marginal `ΔAUC = +0.0433` (`95% CI [+0.0213, +0.0653]`; true-ZOPA `ΔAUC = +0.0344`).

### 6.2 Exploratory Cross-Protocol Common-Observer Reconstruction (`S-Syn` ZOPA, `N = 85`; no ANAC branding)

| Protocol / Observer Arm | Trust Model | Counterparty Weight `kendall_optimality` (`m >= 2`, `N = 68`) | Counterparty Reservation 5-Fold CV MAE (`N = 85`) |
|---|---|---|---|
| `empirical_prior_baseline` | None (prior only) | `0.8570` | `0.1259` |
| `sao_B100_vs_MirageV145` | No trusted party | `0.8612` | `0.1268` |
| `sao_B100_vs_Boulware` | No trusted party | `0.8729` | `0.0991` |
| `validated_klein_single_text` | Sees accept/reject votes only | `0.8838` | `0.1261` |
| `split_the_difference` | Sees sealed offers | `0.8570` | `0.1085` |
| `agent_mediate_round2_pre_settlement_view` | Operator sees sealed private inputs; counterparty sees PartyView only | `0.8361` | `0.1165` |


*(Update 2026-12-19: see `agent-mediate-anac-bench/results/exploratory/h3_ablation_results.json` and `docs/benchmark_report.md` §2.4 for the follow-up H3 ablation showing the range mismatch — not the clamp alone — drives the matched-twin signal.)*

---

## 7. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **AM** | Agent-Mediate (`@agent-mediate/core@0.3.0` / `agent-mediate==0.3.0`, `Rules v1.5.0`). |
| **ANAC / ANL** | Automated Negotiating Agents Competition / Automated Negotiation League. |
| **AUC** | Area Under the Receiver Operating Characteristic Curve (`ΔAUC` = marginal change). |
| **B** | SAO maximum negotiation step budget (`B ∈ {10, 20, 100, 200, 500}`). |
| **CaSiNo** | Campsite Negotiation human bargaining corpus (NAACL 2021). |
| **CI / CV** | Confidence Interval (95% bootstrap) / Cross-Validation (`5-Fold CV`). |
| **CPU** | Central Processing Unit. |
| **Ed25519** | Edwards-curve Digital Signature Algorithm (`Ed25519Signature2026`). |
| **GBDT / LR** | Gradient-Boosted Decision Trees (`HistGradientBoostingClassifier`) / L2 Logistic Regression. |
| **H1a, H1b, H2, H3, H5** | Pre-registered Stage 1 hypotheses (`H1a–H3` confirmatory; `H5` descriptive shading deal loss). |
| **HTTP / PyPI / XML** | Hypertext Transfer Protocol / Python Package Index / Extensible Markup Language (`JUnit`). |
| **IR** | Individual Rationality (respecting a party's walk-away reservation utility `r`). |
| **IUT** | Intersection–Union Test (`p = max(p_Pareto, p_points)`). |
| **MAE** | Mean Absolute Error. |
| **NegMAS** | Negotiations Managed by Agent Simulations (Python negotiation library). |
| **pp / pts** | Percentage points / CaSiNo score points (`0–36` per party). |
| **S-Syn / S-ANL / S-CaSiNo** | Frozen Stage 1 scenario suites (synthetic 1–5 issue, divide-the-pie, and CaSiNo). |
| **SAO** | Stacked Alternating-Offers protocol (`SAOMechanism`). |
| **SHA-256** | Secure Hash Algorithm 256-bit digest. |
| **ZOPA** | Zone of Possible Agreement. |
