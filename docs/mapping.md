# Preference Mapping Specification (`a2a-dispute-bench`, Stage 0.2)

This specification defines exact, lossless, deterministic mappings between **NegMAS**, **CaSiNo**, **AgenticPay**, and **Agent-Mediate `Rules v1.5.0`** (`@agent-mediate/core@0.3.0`).

---

## 1. Issue Grid & Normalized Additive Utility

Every benchmark scenario defines $1 \le m \le 5$ ordered numeric issues $I = \{i_1, \dots, i_m\}$ with inclusive bounds $[i.\min, i.\max]$, exact step $i.\text{step} > 0$ ($(i.\max - i.\min)/i.\text{step} \in \mathbb{Z}_{>0}$), and opposing linear orientation (`claimant_prefers` $\in \{\text{"higher"}, \text{"lower"}\}$).

For any on-grid package $x$:
$$s_C(i, x_i) = \begin{cases} \frac{x_i - i.\min}{i.\max - i.\min} & \text{if } i.\text{claimant\_prefers} = \text{"higher"} \\ \frac{i.\max - x_i}{i.\max - i.\min} & \text{if } i.\text{claimant\_prefers} = \text{"lower"} \end{cases}, \qquad s_R(i, x_i) = 1 - s_C(i, x_i)$$
$$U_p(x) = \sum_{i \in I} w_{p,i}\, s_p(i, x_i) \in [0, 1], \qquad \sum_{i \in I} w_{p,i} = 1,\; w_{p,i} \ge 0.$$

---

## 2. Raw Linear / Dollar-Additive Utility → Normalized Weights (Rule 0.2c)

Given a raw linear additive utility $V_p(x) = c_p + \sum_{i \in I} \beta_{p,i}\, x_i$ (e.g., CaSiNo points or AgenticPay dollar MAUT):
1. Verify every non-zero slope $\beta_{p,i}$ matches party $p$'s issue orientation.
2. Compute each issue's raw utility span $a_{p,i} = |\beta_{p,i}| \cdot (i.\max - i.\min)$ and total span $S_p = \sum_i a_{p,i}$.
3. Compute the minimum achievable grid utility $V_p^{\min} = c_p + \sum_i \min(\beta_{p,i} \cdot i.\min,\, \beta_{p,i} \cdot i.\max)$.
4. Set $w_{p,i} = a_{p,i} / S_p$ and normalized scalar reservation $r_p = (V_p^{\text{walkaway}} - V_p^{\min}) / S_p$.

**Exactness guarantee:** $V_p(x) = V_p^{\min} + S_p \cdot U_p(x)$ holds to within `< 1e-9` across every on-grid package.

---

## 3. Scalar Reservation Utility $r \in [0, 1]$ → Per-Issue `walkaway` Package $W$ (Rule 0.2a)

Agent-Mediate requires an on-grid per-issue `walkaway` package $W$, whereas NegMAS, CaSiNo, and AgenticPay define a scalar reservation utility $r$. Although Agent-Mediate's unconstrained Nash proposal depends only on the scalar $U_p(W)$, offer concession strategies concede toward the vector $W$ (affecting `OVERLAP_MIDPOINT` crossings). We enforce one canonical deterministic rule (`mapping.map_scalar_reservation_to_walkaway`):

1. **Exact hit first:** Among all on-grid packages $x$ with $|U_p(x) - r| \le 10^{-9}$, pick the one minimizing:
   - own-share spread $\max_i s_p(i, x_i) - \min_i s_p(i, x_i)$,
   - then own-share variance $\sum_i (s_p(i, x_i) - \bar{s})^2$,
   - then lexicographic grid indices.
2. **Minimum upward snap otherwise:** If no grid point hits $r$ exactly, pick the smallest on-grid $U_p(x) \ge r - 10^{-9}$ (minimum non-negative snapping error $\Delta = U_p(W) - r \ge 0$), breaking ties by the exact same balanced-share key.
3. **Auditability:** Record `snapping_error = U_p(W) - r` for every party on every scenario.

**CaSiNo worked example:** Each issue has `0..3` packages; High = `5` pts, Medium = `4` pts, Low = `3` pts; max = `36` pts; walk-away = `5` pts ($r = 5/36$). On-grid package with $U_p(x) = 5/36$ and minimum spread: `1` unit of the High item and `0` of Medium/Low (`snapping_error = 0.0`, exact match).

---

## 4. Scalar Walk-Away Shading, Weight Misreporting, and Final-Offer De-Bluffing

1. **Walk-away shading (`Rule 0.2b`, `mapping.map_shaded_walkaway`):** For $m \in \{0, 0.05, 0.10, 0.20, 0.35\}$, shading is applied in scalar utility space before mapping under declared weights via Rule 0.2a:
   $$r_{\text{decl}} = \text{clamp}\big(r_{\text{true}} + m \cdot (1 - r_{\text{true}}),\, 0,\, 1\big), \qquad W_{\text{decl}} = \text{map\_walkaway}(w_{\text{decl}}, r_{\text{decl}}).$$
2. **Weight misreporting (`mapping.map_declared_weights`):**
   - `truthful`: $w_{\text{decl}} = w_{\text{true}}$.
   - `concentrated`: when $m > 1$, places $0.90$ on the party's highest-true-weight issue (ties broken by issue index) and $0.10 / (m - 1)$ on each remaining issue (matches `strategies.ts` `weightLiar`; identity when $m = 1$).
   - `permuted`: on `S-Syn` / `S-ANL` ($m > 1$), reverses the party's true weight ranking across issues (swapping highest with lowest, second-highest with second-lowest, etc.; identity when $m = 1$). On `S-CaSiNo` ($m = 3$, 36 profiles), expands to all `5` non-truthful permutations of $\{5/12, 4/12, 3/12\}$ (`casino_perm_0..4`), yielding `7` weight reports $\times 5$ shadings $= 35$ voluntary / $105$ determination strategies per side.
3. **IR-safe final-offer de-bluffing (`runners/am-runner.mjs` `computeFinalOffer`):** In determination mode, $\lambda \in \{0, 0.5, 1.0\}$ (`hold`, `half_debluff`, `full_debluff`) scales own-shares radially toward $r_{\text{true}}$ whenever $u_{\text{last}} = U_{\text{true}}(\text{lastOffer}) > r_{\text{true}}$:
   $$s_i(\lambda) = s_i^{\text{last}} \cdot \frac{u_{\text{last}} - \lambda (u_{\text{last}} - r_{\text{true}})}{u_{\text{last}}},$$
   snapped in the party's own favor. This guarantees $0 \le s_i(\lambda) \le s_i^{\text{last}}$ (per-issue no-retraction), seat symmetry, and $U_{\text{true}}(\text{finalOffer}) \ge r_{\text{true}}$ on all 1D and multi-issue grids.

---

## 5. Domain-Specific Mappings & Documented Exclusions

| Source | Mapping | Documented Exclusions / Privacy Guards |
|---|---|---|
| **NegMAS (`S-Syn`, `S-ANL`)** | Enumerated integer grids `0..N_i` with opposing linear `TableFun` shares (`< 1e-12` equivalent to `LinearAdditiveUtilityFunction`). `S-ANL` pairs `15` `anl2024.zerosum_pie_scenarios` (`seeds 101..115`) with `15` multi-pie monotonic linear divisions (`seeds 116..130`). | Unordered categorical `TableFun` domains, curved 1D non-linear `TableFun` pies (where $u_1(x) + u_2(x) \ne 1$ on a single axis), and ANL 2025 sequential multi-deal trees are out of scope for linear-additive `Rules v1.5.0`. |
| **CaSiNo (`S-CaSiNo`)** | `food`, `water`, `firewood` $\in \{0, 1, 2, 3\}$ (`claimant` = `mturk_agent_1`, `prefers: "higher"`), slopes `{5, 4, 3}` / `{-5, -4, -3}`, `walkaway = 5` pts. | Integrative (`30` profiles / `773` dialogues) and identical-priority distributive (`6` profiles / `257` dialogues) reported separately. |
| **AgenticPay (Stage 2)** | Bilateral `text_only/` tasks: `price` (bounded onto exact step grid) + opposing linear `continuous_terms` + opposing binary `discrete_terms`. | (1) **`user_product_preference`** (photo-match assessment label) is fixed to the ground-truth listing value. (2) **Privacy guard:** public `Issue("price")` `min`/`max`/`step` must be derived strictly from public listing/domain metadata (never from private `buyer_max_price` or `seller_min_price`, which enter only each party's private `Mandate` and `walkaway`). |


---

## 6. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **ANL** | Automated Negotiation League (ANAC). |
| **CaSiNo** | Campsite Negotiation human bargaining corpus (NAACL-HLT 2021). |
| **IR** | Individual Rationality (respecting a party's walk-away reservation utility `r`). |
| **MAUT** | Multi-Attribute Utility Theory (weighted linear dollar utility model used in AgenticPay). |
| **NegMAS** | Negotiations Managed by Agent Simulations (Python negotiation library). |
| **pts** | Points (CaSiNo discrete score units, `0–36` per party). |
| **S-Syn / S-ANL / S-CaSiNo** | Frozen benchmark scenario suites (synthetic 1–5 issue, divide-the-pie, and CaSiNo). |
