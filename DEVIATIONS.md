# DEVIATIONS.md — `a2a-dispute-bench`

Every methodological deviation from pre-registration (`prereg-v1`) or prior internal benchmarks (`agent-mediate/packages/bench/results/core.md`) is recorded here with date and rationale.

## Pre-Registered Intentional Differences vs `agent-mediate/packages/bench/results/core.md` (Locked at `prereg-v1`, 2026-12-14)
1. **Scalar-utility walk-away shading (`r_decl = r + m * (1 - r)`):** Unlike `core.md`'s internal `liar(m)` (which shifts each issue's own-share coordinate by `+m`, capping at `1.0`), `a2a-dispute-bench` applies shading in scalar reservation-utility space and maps to an on-grid package via Rule 0.2a (`docs/mapping.md`). Numbers are therefore **not** directly comparable to `core.md`'s per-issue shading table.
2. **Exact discrete on-grid Pareto frontier and Oracle-Nash:** Unlike `sim.ts`'s `paretoGap` (which measures against the continuous fractional-knapsack frontier), all arms in `a2a-dispute-bench` are scored strictly against the exact discrete on-grid Pareto frontier and discrete on-grid Oracle-Nash point.
3. **Full-range primary determination arm + per-issue sensitivity arm + IR-safe final-offer de-bluffing:** On scalar-reservation domains (`S-Syn`, `S-ANL`, `S-CaSiNo`), the primary determination arm uses full-range `determinationBounds` (reporting walk-away violation rate honestly), while per-issue `walkaway`-bounded `determinationBounds` (`sim.ts`'s `principalDeterminationBounds`) runs as a sensitivity check. Final-offer modes (`hold`, `half_debluff`, `full_debluff`) scale own-shares radially toward `r_true` rather than holding `lastOffer` identically.
4. **Matched-twin pre-settlement `PartyView` equivalence test for H3:** Rather than testing ungrouped ZOPA classification on small `S-Syn`, H3 uses 1,000 matched-twin observer pairs (`scenarios/s_h3_twins.jsonl`) holding observer inputs fixed across ZOPA/no-ZOPA counterparty twins, evaluated with `GroupKFold(5)` on flattened `viewFor(state, party)` features (`upper 95% CI < 0.60`).

## Post-`prereg-v1` Deviations
*(None yet.)*
