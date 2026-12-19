# Stage 2 Gated Benchmark Results: AgenticPay LLM Comparison (`prereg-v1`)

- **Gate Status:** `GATES_PASSED` (`Gate 0`, `Gate 1`, and `Gate 2` artifact-verified)
- **Immutable `prereg-v1` Commits:**
  - `a2a-dispute-bench`: `5305f62c9f83cf2e4c005cf62eb3e92d077b08f7`
  - `agent-mediate-anac-bench`: `29cfcf662cd07012c743d95db817cdfbe1db4291`
  - `agent-mediate-agenticpay-bench`: `87dcfc734032c354508be3ec2c9a85d6988c9f92`
- **Locked Repetition Count (Gate 2 cost-blind rule):** `R = 3` (`12 tasks × 3 reps = 36` paired trials per model family)
- **Total Stage 2 OpenRouter Spend (Pilot + Full):** `$9.6758` (hard cap `$20.00`)
- **Cryptographic Integrity on Completed A2/A3 HTTP Disputes:** `96/96` (`100%` `Ed25519Signature2026` + `RULES_HASH` verified)

---

## 1. Stage 2 Confirmatory Family (`m = 2`, Holm–Bonferroni $\alpha = 0.05$)

| Hypothesis | Model Family (`temperature = 0.0`) | Pairs (`12 × R`) | Mean `GlobalScore(A1)` | Mean `GlobalScore(A3)` | Mean `Δ(A3 - A1)` | 95% Paired Bootstrap CI | Wilcoxon `W` | `p_raw` | `p_Holm` | Decision |
|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| `H4_gemini_3_8_flash` | `google/gemini-3.8-flash` | `36` | `45.67` | `42.87` | `-2.79` | `[-15.27, +10.28]` | `301.0` | `0.6151` | `0.6151` | Not supported |
| `H4_gpt_4_1_mini` | `openai/gpt-4.1-mini` | `36` | `35.06` | `-0.31` | `-35.37` | `[-46.22, -24.63]` | `3.0` | `2.982e-07` | `5.964e-07` | Not supported |

---

## 2. Full Protocol, Trust-Model, Overhead, and Failure Comparison

| Arm | Model | Trust Model | `GlobalScore` (disc.) | `GlobalScore` (undisc.) | Feasible Deal % | IR Viol. % | Unparseable % (Retries) | Mean Msgs | Mean Tokens | Mean USD / Dispute | Mean Wall (s) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **A2 (Exact Numeric Ceiling)** | `exact_numeric` | Operator sees sealed private inputs (exact numeric ceiling) | `94.95` | `95.91` | `100.0%` | `0.0%` | `0.0% (0)` | `4.0` | `0` | `$0.0000` | `0.24` |
| **A1** | `google/gemini-3.8-flash` | No trusted party (direct unstructured chat) | `45.67` | `47.80` | `88.9%` | `0.0%` | `0.0% (0)` | `13.8` | `106934` | `$0.1353` | `347.66` |
| **A3** | `google/gemini-3.8-flash` | Operator sees sealed private inputs (Ed25519 signed mandates) | `42.87` | `44.77` | `58.3%` | `0.0%` | `33.3% (66)` | `7.7` | `47361` | `$0.0882` | `299.18` |
| **A1** | `openai/gpt-4.1-mini` | No trusted party (direct unstructured chat) | `35.06` | `35.90` | `61.1%` | `38.9%` | `0.0% (0)` | `5.8` | `27769` | `$0.0118` | `52.02` |
| **A3** | `openai/gpt-4.1-mini` | Operator sees sealed private inputs (Ed25519 signed mandates) | `-0.31` | `0.00` | `0.0%` | `0.0%` | `0.0% (6)` | `6.2` | `17073` | `$0.0056` | `13.17` |

---

## 3. Co-Reported Sensitivity Diagnostics (Non-Confirmatory)

| Model Family | Primary `ΔGlobalScore` (disc., `strong_match`) | Undiscounted `ΔGlobalScore` (`gamma = 1.0`) | Conservative `mismatch_or_uncertain` `ΔGlobalScore` |
|---|---:|---:|---:|
| `google/gemini-3.8-flash` | `-2.79` (`[-15.27, +10.28]`) | `-3.04` (`[-15.98, +10.43]`) | `-9.12` (`[-20.94, +3.33]`) |
| `openai/gpt-4.1-mini` | `-35.37` (`[-46.22, -24.63]`) | `-35.90` (`[-46.90, -25.01]`) | `-35.37` (`[-46.22, -24.63]`) |

---

## 4. Per-Domain Mean `GlobalScore` Breakdown (`3 tasks × R` per domain)

| Domain | A2 Ceiling | `gemini-3.8-flash` A1 | `gemini-3.8-flash` A3 | `gpt-4.1-mini` A1 | `gpt-4.1-mini` A3 |
|---|---:|---:|---:|---:|---:|
| `ecommerce` | `95.92` | `60.82` | `57.47` | `60.37` | `-0.30` |
| `ride_hailing` | `93.23` | `25.20` | `40.14` | `-0.18` | `-0.30` |
| `food_delivery` | `94.87` | `52.57` | `30.04` | `41.40` | `-0.35` |
| `apartment_rental` | `95.78` | `44.08` | `43.85` | `38.65` | `-0.30` |

---

## 5. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **A1 / A2 / A3** | Stage 2 experimental arms: native AgenticPay LLM chat (`A1`), exact numeric translation ceiling (`A2`), and mediated LLM tool-calling with signed mandates (`A3`). |
| **CI** | Confidence Interval (95% paired bootstrap). |
| **disc. / undisc.** | Discounted (`gamma = 0.99`, primary) / Undiscounted (`gamma = 1.0`). |
| **Ed25519** | Edwards-curve Digital Signature Algorithm (`Ed25519Signature2026`). |
| **H4** | Pre-registered Stage 2 LLM contract-negotiation hypothesis (`A3 > A1`). |
| **HTTP** | Hypertext Transfer Protocol. |
| **IR** | Individual Rationality (respecting a principal's walk-away reservation utility). |
| **LLM** | Large Language Model. |
| **p_raw / p_Holm** | Unadjusted two-sided Wilcoxon p-value / Holm–Bonferroni family-wise error-adjusted p-value. |
| **R** | Locked number of repetitions per task (`R = 3`). |
| **USD** | United States Dollar. |
