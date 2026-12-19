# Submitting an Arbiter or Mechanism to `a2a-dispute-bench`

`a2a-dispute-bench` is a neutral, open benchmark (`Apache-2.0` code / `CC-BY-4.0` [Creative Commons Attribution 4.0] scenarios) for bilateral agent-to-agent (A2A) post-contract commercial dispute resolution across SLA (Service-Level Agreement) remediation, partial refund + redelivery, and x402 (HTTP 402 agent-payment protocol) / ERC-8183 (Ethereum milestone escrow standard) USDC (USD Coin) escrow disputes.

We welcome adapters from any A2A dispute, negotiation, escrow, or arbitration project (direct negotiation protocols, single-text mediators, cryptographic MPC [Multi-Party Computation] / TEE [Trusted Execution Environment] mediators, LLM [Large Language Model] arbiters, and on-chain escrow resolvers).

---

## 1. Mandatory Benchmark Rules

1. **Explicit Trust-Model Disclosure (`trust_model`):** Every leaderboard entry MUST declare what private party information the mechanism or operator observes:
   - `No trusted party` (peer-to-peer messages only; no third party sees sealed valuations),
   - `Sees accept/reject votes only` (single-text hill-climbing mediators),
   - `Sees sealed offers` (offer-crossing / split-the-difference mechanisms),
   - `Operator sees sealed private inputs` (centralized mediators without TEE/MPC),
   - `Operator sees sealed inputs inside attested TEE / MPC` (when verifiable hardware/cryptographic proof is verified offline),
   - `Omniscient (non-competing upper bound)` (reserved strictly for `Oracle-Nash`).
2. **Unified Exact Discrete On-Grid Scorer (`a2a_dispute_bench.scorer.score_outcome`):**
   - All Pareto frontiers and `Oracle-Nash` benchmarks are computed strictly over the discrete enumerated grid (`min + k * step`), never via continuous approximations.
   - **No-deal (`agreed_package is None`):** `u_p = r_p`, individual advantage `0.0`, `ir_violation = False`, `nash_product_ratio = 0.0` on ZOPA-positive (Zone of Possible Agreement) scenarios.
   - **Principal Walk-Away (IR, Individual Rationality) Violation (`u_p - r_p < -1e-6`):** `ir_violation = True`, `nash_product_ratio = 0.0`.
   - **No-ZOPA Traps (`zopaExists == false`):** excluded from `nash_product_ratio` means; any forced settlement on a no-ZOPA trap is flagged in `trap_false_settlement_rate` and `ir_violation_rate_all`.
3. **Protocol-Faithful Overhead:** Report `mean_bargaining_messages`, `mean_state_machine_commands`, LLM calls/tokens/USD (United States Dollars, if LLM-powered), and `mean_wall_clock_ms` — never equate multi-party bundled rounds 1:1 with single-offer alternating steps.

---

## 2. Implementing Your `ArbiterAdapter` (~40 Lines of Python)

Subclass `a2a_dispute_bench.adapters.ArbiterAdapter`:

```python
from typing import Sequence
from a2a_dispute_bench.adapters import AdapterTrialOutcome, ArbiterAdapter
from a2a_dispute_bench.baselines import ParsedScenario
from a2a_dispute_bench.scorer import score_outcome


class MyArbiterAdapter(ArbiterAdapter):
    def __init__(self) -> None:
        super().__init__(
            adapter_id="my-arbiter-v1",
            display_name="My A2A Arbiter v1.0",
            trust_model="Sees sealed offers",  # Mandatory disclosure!
            version="1.0.0",
        )

    def evaluate_scenarios(self, scenarios: Sequence[ParsedScenario]) -> list[AdapterTrialOutcome]:
        outcomes: list[AdapterTrialOutcome] = []
        for scn in scenarios:
            # IMPORTANT: Never pass counterparty true weights/reservations to a party's agent!
            agreed_terms, msg_count, cmd_count, elapsed_ms = run_my_protocol(scn)
            sc = score_outcome(
                scn.specs,
                scn.claimant_weights,
                scn.respondent_weights,
                scn.r_claimant,
                scn.r_respondent,
                agreed_terms,
                ref=scn.ref,
            )
            outcomes.append(
                AdapterTrialOutcome(
                    scenario_id=scn.scenario_id,
                    trial_index=0,
                    agreed_package=agreed_terms,
                    score=sc,
                    bargaining_messages=msg_count,
                    commands=cmd_count,
                    wall_clock_ms=elapsed_ms,
                )
            )
        return outcomes
```

---

## 3. Running & Verifying Locally in One Command

```bash
npm ci
uv venv --python 3.11 .venv
uv sync --extra dev
.venv/bin/pytest -q
.venv/bin/python -m a2a_dispute_bench.adapters \
  --scenarios scenarios/s_dispute_seed.jsonl \
  --out leaderboard/leaderboard.v1.json
```

To also verify a live HTTP arbiter (including offline `Ed25519Signature2026` outcome verification for `AgentMediateHttpAdapter`), pass `--http-base-url http://localhost:8080`.

---

## 4. Opening a Leaderboard Pull Request

1. Add your adapter (under `Apache-2.0` or a compatible permissive dependency; GPL [GNU General Public Licence] / AGPL [Affero GPL] dependencies must live in a separate sibling runner repo and submit reproducible JSONL [JSON Lines] outputs).
2. Include unit tests verifying zero cross-party private-input leakage and `0.0%` false settlements on `no-zone-trap` scenarios (or honest reporting of binding-arbitration IR violations).
3. Run `python scripts/reproduce_check.py` and attach the updated `leaderboard/leaderboard.v1.json` diff in your PR (Pull Request).

---

## 5. Abbreviations

| Abbreviation | Full Term |
|---|---|
| **A2A** | Agent-to-Agent |
| **AGPL / GPL** | GNU Affero General Public Licence / GNU General Public Licence |
| **CC-BY-4.0** | Creative Commons Attribution 4.0 International Licence |
| **Ed25519** | Edwards-curve Digital Signature Algorithm (`Ed25519Signature2026`) |
| **ERC-8183** | Ethereum Request for Comments 8183 (agent milestone escrow standard) |
| **HTTP** | Hypertext Transfer Protocol |
| **IR** | Individual Rationality (respecting each principal's walk-away reservation utility) |
| **JSONL** | JavaScript Object Notation Lines (one JSON object per line) |
| **LLM** | Large Language Model |
| **MPC / TEE** | Multi-Party Computation / Trusted Execution Environment |
| **PR** | Pull Request |
| **SLA** | Service-Level Agreement |
| **USD / USDC** | United States Dollar / USD Coin (dollar-pegged stablecoin) |
| **x402** | HTTP `402 Payment Required` open agent-payment protocol |
| **ZOPA** | Zone of Possible Agreement |
