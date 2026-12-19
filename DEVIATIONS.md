# DEVIATIONS.md — `a2a-dispute-bench`

Every methodological deviation from pre-registration (`prereg-v1`) or prior internal benchmarks (`agent-mediate/packages/bench/results/core.md`) is recorded here with date and rationale.

## Pre-Registered Intentional Differences vs `agent-mediate/packages/bench/results/core.md` (Locked at `prereg-v1`, 2026-12-14)
1. **Scalar-utility walk-away shading (`r_decl = r + m * (1 - r)`):** Unlike `core.md`'s internal `liar(m)` (which shifts each issue's own-share coordinate by `+m`, capping at `1.0`), `a2a-dispute-bench` applies shading in scalar reservation-utility space and maps to an on-grid package via Rule 0.2a (`docs/mapping.md`). Numbers are therefore **not** directly comparable to `core.md`'s per-issue shading table.
2. **Exact discrete on-grid Pareto frontier and Oracle-Nash:** Unlike `sim.ts`'s `paretoGap` (which measures against the continuous fractional-knapsack frontier), all arms in `a2a-dispute-bench` are scored strictly against the exact discrete on-grid Pareto frontier and discrete on-grid Oracle-Nash point.
3. **Full-range primary determination arm + per-issue sensitivity arm + IR-safe final-offer de-bluffing:** On scalar-reservation domains (`S-Syn`, `S-ANL`, `S-CaSiNo`), the primary determination arm uses full-range `determinationBounds` (reporting walk-away violation rate honestly), while per-issue `walkaway`-bounded `determinationBounds` (`sim.ts`'s `principalDeterminationBounds`) runs as a sensitivity check. Final-offer modes (`hold`, `half_debluff`, `full_debluff`) scale own-shares radially toward `r_true` rather than holding `lastOffer` identically.
4. **Matched-twin pre-settlement `PartyView` equivalence test for H3:** Rather than testing ungrouped ZOPA classification on small `S-Syn`, H3 uses 1,000 matched-twin observer pairs (`scenarios/s_h3_twins.jsonl`) holding observer inputs fixed across ZOPA/no-ZOPA counterparty twins, evaluated with `GroupKFold(5)` on flattened `viewFor(state, party)` features (`upper 95% CI < 0.60`).

## Post-`prereg-v1` Deviations

### 1. Erratum (2026-12-19): CaSiNo integrative / distributive dialogue counts in the `prereg-v1` text
- `docs/preregistration.md` (§2 H2 row, §3 S-CaSiNo row) and `docs/mapping.md` state `779` integrative / `251` distributive dialogues. The hash-locked frozen inputs (`scenarios/s_casino.jsonl` profile weights and `data/casino.json`, both in `scenarios/MANIFEST.sha256` at `prereg-v1`) contain **`773` / `257`**. This is recomputed directly with `a2a_dispute_bench.casino.load_casino` (profiles are integrative iff the two parties' points-per-unit differ).
- **Impact:** none on the analysis. Every Stage 1 computation used the frozen data (`773` / `257`). The prereg text figure was a typo made when the document was written. `docs/preregistration.md` stays byte-identical to `prereg-v1`; `docs/mapping.md` and `docs/related-work.md` are corrected.

### 2. Manuscript correction (2026-12-19): `docs/benchmark_report.md` draft v2
- The 18 December draft contained numbers that did not match the machine-generated result files (§2.2 cross-mechanism table, H1a p-value annotation, H5 bounded deal loss, H3 unpaired AUCs, seed-suite Pareto rate, Gate 0 test count). Draft v2 regenerates every number from the result files and lists each correction in §7 Errata. No analysis code or result artifact changed.
- Draft v2 also adds two clearly labelled exploratory addenda run after `prereg-v1`: the H3 `presentProposal` ablation (`agent-mediate-anac-bench/scripts/run_h3_ablation.py`) and the Stage 2 A3′ uncapped re-run (`agent-mediate-agenticpay-bench/scripts/run_exploratory_a3_uncapped.py`).
