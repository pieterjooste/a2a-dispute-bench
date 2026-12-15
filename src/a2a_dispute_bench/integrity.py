"""Stage 1 Gate 1 Integrity Subsample Runner: Local HTTP Server + PyPI `agent-mediate==0.3.0` vs `am-runner.mjs`.

Drives 30 stratified `S-Syn` disputes (`m in 1..5`, covering voluntary ZOPA settlements,
determination final-offer awards, and no-ZOPA unresolved certificates) over HTTP against
the unchanged local `agent-mediate` dev server (`PROPOSAL_SECRET = derive_prereg_proposal_secret(0)`,
`X402_PAY_TO` unset, `GEMINI_API_KEY` unset) using published PyPI `agent-mediate==0.3.0`
with fresh `did:key` pairs per dispute.

Verifies for every dispute:
1. Offline `Ed25519Signature2026` cryptographic verification of the platform-signed outcome
   (`SettlementInstructionDocument` or `UnresolvedCertificateDocument`) + public hash-chained
   audit log (`verify_public_audit_chain` via `client.audit()`).
2. `RULES_HASH == d3d37841145623dc215cbfff36e18916d92e0c8d0fb40c69d233a66cc105cff5`.
3. Exact outcome status, settlement method, and settlement `terms` parity against `am-runner.mjs`
   when supplied the identical `(proposalSecret_0, claimantDid, respondentDid, contractHash)` and
   strategy pair.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path
from typing import Any, Mapping, Sequence

from agent_mediate import (
    AgentMediateClient,
    AgentMediateError,
    RULES_HASH,
    contract_hash,
    generate_agent_key,
    verify_document,
)

from .analysis import EXPECTED_RULES_HASH
from .baselines import (
    AmBatchRunner,
    AmStrategySpec,
    ParsedScenario,
    build_party_strategy_payload,
    load_parsed_scenarios,
    make_am_job,
)
from .mapping import IssueSpec, Party, own_share, utility


def _snap_party_bound(issue: IssueSpec, raw: float, toward_up: bool) -> float:
    """Exact grid floor/ceil snapping matching `am-runner.mjs` `valueAtOwnShare` & `clampToBounds`."""
    if raw <= issue.min + 1e-9:
        return issue.value_at_index(0)
    if raw >= issue.max - 1e-9:
        return issue.value_at_index(issue.num_intervals)
    idx = (raw - issue.min) / issue.step
    tol = 1e-9 / issue.step + 1e-12
    if toward_up:
        snapped = int(math.ceil(idx - tol))
    else:
        snapped = int(math.floor(idx + tol))
    snapped = max(0, min(issue.num_intervals, snapped))
    return issue.value_at_index(snapped)


def _value_at_own_share(party: Party, issue: IssueSpec, share: float) -> float:
    clamped = min(1.0, max(0.0, float(share)))
    cs = clamped if party == "claimant" else 1.0 - clamped
    raw = (
        issue.min + cs * (issue.max - issue.min)
        if issue.claimant_prefers == "higher"
        else issue.max - cs * (issue.max - issue.min)
    )
    claimant_wants_higher = issue.claimant_prefers == "higher"
    toward_up = (party == "claimant") == claimant_wants_higher
    return _snap_party_bound(issue, raw, toward_up)


def _no_retract(
    party: Party,
    specs: Sequence[IssueSpec],
    offer: Mapping[str, float],
    last_offer: Mapping[str, float] | None,
) -> dict[str, float]:
    if not last_offer:
        return dict(offer)
    out: dict[str, float] = {}
    for iss in specs:
        out[iss.id] = (
            last_offer[iss.id]
            if own_share(iss, offer[iss.id], party) > own_share(iss, last_offer[iss.id], party) + 1e-12
            else offer[iss.id]
        )
    return out


def _clamp_to_bounds(
    party: Party,
    specs: Sequence[IssueSpec],
    pkg: Mapping[str, float],
    bounds: Mapping[str, Mapping[str, float]] | None,
) -> dict[str, float]:
    if not bounds:
        return dict(pkg)
    out: dict[str, float] = {}
    for iss in specs:
        b = bounds.get(iss.id) or {"min": iss.min, "max": iss.max}
        v = min(float(b["max"]), max(float(b["min"]), float(pkg[iss.id])))
        toward_up = (party == "claimant") == (iss.claimant_prefers == "higher")
        out[iss.id] = _snap_party_bound(iss, v, toward_up)
    return out


def _offer_for_round(
    party: Party,
    specs: Sequence[IssueSpec],
    target_pkg: Mapping[str, float],
    curve_name: str,
    round_num: int,
    max_rounds: int,
    last_offer: Mapping[str, float] | None,
) -> dict[str, float]:
    x = 1.0 if max_rounds <= 1 else min(1.0, (round_num - 1) / (max_rounds - 1))
    if curve_name == "anchor":
        f = x ** 4
    elif curve_name == "staller":
        f = 0.1 * x
    elif curve_name == "moderate":
        f = 0.5 + 0.5 * x
    else:
        f = x
    out: dict[str, float] = {}
    for iss in specs:
        goal = own_share(iss, target_pkg[iss.id], party)
        out[iss.id] = _value_at_own_share(party, iss, 1.0 + (goal - 1.0) * f)
    return _no_retract(party, specs, out, last_offer)


def _compute_final_offer(
    party: Party,
    specs: Sequence[IssueSpec],
    last_offer: Mapping[str, float],
    mode: str,
    det_bounds: Mapping[str, Mapping[str, float]] | None,
    true_weights: Mapping[str, float],
    true_reservation: float,
) -> dict[str, float]:
    if mode == "hold":
        lam = 0.0
    elif mode in ("half_debluff", "half_to_truth"):
        lam = 0.5
    elif mode in ("full_debluff", "to_truth"):
        lam = 1.0
    else:
        raise ValueError(f"Unsupported finalOfferMode: {mode}")

    if lam == 0.0:
        return _no_retract(party, specs, _clamp_to_bounds(party, specs, last_offer, det_bounds), last_offer)

    u_last = utility(specs, true_weights, last_offer, party)
    if u_last <= true_reservation + 1e-9 or u_last <= 1e-12:
        return _no_retract(party, specs, _clamp_to_bounds(party, specs, last_offer, det_bounds), last_offer)

    u_goal = u_last - lam * (u_last - true_reservation)
    scale = min(1.0, max(0.0, u_goal / u_last))
    out: dict[str, float] = {}
    for iss in specs:
        last_s = own_share(iss, last_offer[iss.id], party)
        out[iss.id] = _value_at_own_share(party, iss, last_s * scale)
    return _no_retract(party, specs, _clamp_to_bounds(party, specs, out, det_bounds), last_offer)


def select_30_integrity_cases(s_syn: Sequence[ParsedScenario]) -> list[dict[str, Any]]:
    """Select 30 stratified S-Syn cases spanning m in 1..5, voluntary, determination, and traps."""
    by_id = {s.scenario_id: s for s in s_syn}
    cases: list[dict[str, Any]] = []

    # 15 voluntary ZOPA-positive disputes (syn-001..syn-015: 3 per m in 1..5)
    vol_pairs = [
        (AmStrategySpec("m0.00_truthful", 0.0, "truthful"), AmStrategySpec("m0.00_truthful", 0.0, "truthful")),
        (AmStrategySpec("m0.10_truthful", 0.10, "truthful"), AmStrategySpec("m0.05_permuted", 0.05, "permuted")),
        (AmStrategySpec("m0.20_concentrated", 0.20, "concentrated"), AmStrategySpec("m0.20_truthful", 0.20, "truthful")),
    ]
    for idx in range(15):
        scn = by_id[f"syn-{idx + 1:03d}"]
        sc_strat, sr_strat = vol_pairs[(idx // 5) % len(vol_pairs)]
        cases.append(
            {
                "case_index": len(cases),
                "scenario": scn,
                "determination": False,
                "sensitivity_det_bounds": False,
                "claimant_spec": sc_strat,
                "respondent_spec": sr_strat,
            }
        )

    # 10 determination ZOPA-positive disputes (syn-016..syn-025: 2 per m in 1..5; 5 primary full-range + 5 sensitivity)
    det_pairs = [
        (
            AmStrategySpec("m0.35_truthful_hold", 0.35, "truthful", final_offer_mode="hold"),
            AmStrategySpec("m0.10_truthful_half_debluff", 0.10, "truthful", final_offer_mode="half_debluff"),
        ),
        (
            AmStrategySpec("m0.20_concentrated_full_debluff", 0.20, "concentrated", final_offer_mode="full_debluff"),
            AmStrategySpec("m0.35_permuted_hold", 0.35, "permuted", final_offer_mode="hold"),
        ),
    ]
    for idx in range(10):
        scn = by_id[f"syn-{16 + idx:03d}"]
        sc_strat, sr_strat = det_pairs[idx // 5]
        cases.append(
            {
                "case_index": len(cases),
                "scenario": scn,
                "determination": True,
                "sensitivity_det_bounds": (idx >= 5),
                "claimant_spec": sc_strat,
                "respondent_spec": sr_strat,
            }
        )

    # 5 no-ZOPA trap disputes (syn-086..syn-090: 1 per m in 1..5, verifies signed UnresolvedCertificate)
    honest = AmStrategySpec("m0.00_truthful", 0.0, "truthful")
    for idx in range(5):
        scn = by_id[f"syn-{86 + idx:03d}"]
        cases.append(
            {
                "case_index": len(cases),
                "scenario": scn,
                "determination": False,
                "sensitivity_det_bounds": False,
                "claimant_spec": honest,
                "respondent_spec": honest,
            }
        )

    assert len(cases) == 30
    return cases


def run_single_http_dispute(
    base_url: str,
    case: Mapping[str, Any],
    *,
    request_pause_sec: float = 0.03,
) -> dict[str, Any]:
    """Drive one complete dispute over HTTP via PyPI `agent-mediate==0.3.0` and check parity with `am-runner.mjs`."""
    scn: ParsedScenario = case["scenario"]
    determination = bool(case["determination"])
    sens_bounds = bool(case["sensitivity_det_bounds"])
    c_spec: AmStrategySpec = case["claimant_spec"]
    r_spec: AmStrategySpec = case["respondent_spec"]

    c_strat = build_party_strategy_payload(scn, "claimant", c_spec, sensitivity_det_bounds=sens_bounds)
    r_strat = build_party_strategy_payload(scn, "respondent", r_spec, sensitivity_det_bounds=sens_bounds)

    c_key = generate_agent_key()
    r_key = generate_agent_key()
    c_hash = contract_hash({"suite": "S-Syn-Integrity-Gate1", "scenarioId": scn.scenario_id, "case": int(case["case_index"])})

    probe = AgentMediateClient(base_url=base_url, agent_key=c_key)
    plat = probe.platform()
    platform_did = str(plat["did"])

    claimant = AgentMediateClient(base_url=base_url, agent_key=c_key, platform_did=platform_did)
    respondent = AgentMediateClient(base_url=base_url, agent_key=r_key, platform_did=platform_did)

    full_bounds = {iss.id: {"min": iss.min, "max": iss.max} for iss in scn.specs}
    c_det_bounds = c_strat.get("determinationBounds")
    r_det_bounds = r_strat.get("determinationBounds")

    def pause() -> None:
        if request_pause_sec > 0:
            time.sleep(request_pause_sec)

    filed = claimant.file_dispute(
        respondent_id=respondent.did,
        contract_hash=c_hash,
        claim={"summary": f"Gate 1 integrity {scn.scenario_id}", "requestedRemedy": "mediated settlement"},
        proposed_issues=scn.am_issues,
        bounds=full_bounds,
        determination_consent=determination if determination else None,
        determination_bounds=c_det_bounds if (determination and c_det_bounds) else None,
        disclose_gap_on_failure=False,
    )
    pause()
    dispute_id = str(filed["disputeId"])

    respondent.join(
        dispute_id,
        bounds=full_bounds,
        determination_consent=determination if determination else None,
        determination_bounds=r_det_bounds if (determination and r_det_bounds) else None,
        disclose_gap_on_failure=False,
    )
    pause()
    claimant.close_evidence(dispute_id)
    pause()
    closed = respondent.close_evidence(dispute_id)
    pause()
    issues_hash_val = str(closed["view"]["issueNegotiation"]["proposedHash"])
    claimant.confirm_issues(dispute_id, issues_hash_val)
    pause()
    confirmed = respondent.confirm_issues(dispute_id, issues_hash_val)
    pause()

    view_c = claimant.get_dispute(dispute_id)["view"]
    view_r = confirmed["view"]
    declared_once = {"claimant": False, "respondent": False}
    last_offers: dict[str, dict[str, float] | None] = {"claimant": None, "respondent": None}
    max_rounds = 6

    for _guard in range(25):
        status = str(view_c["status"])
        if status == "BARGAINING":
            round_num = int(view_c["bargaining"]["round"])
            for party, client, strat, true_w, true_r in (
                ("claimant", claimant, c_strat, scn.claimant_weights, scn.r_claimant),
                ("respondent", respondent, r_strat, scn.respondent_weights, scn.r_respondent),
            ):
                p_view = client.get_dispute(dispute_id)["view"]
                pause()
                if p_view["status"] != "BARGAINING" or int(p_view["bargaining"]["round"]) != round_num:
                    break
                open_prop = (p_view["bargaining"].get("openProposal") or {}).get("terms")
                eff_bounds = (
                    strat["determinationBounds"]
                    if (determination and strat.get("determinationBounds"))
                    else full_bounds
                )
                target = strat["declared"]["walkaway"]
                offer = _clamp_to_bounds(
                    party,  # type: ignore[arg-type]
                    scn.specs,
                    _offer_for_round(
                        party,  # type: ignore[arg-type]
                        scn.specs,
                        target,
                        strat.get("offerCurve", "linear"),
                        round_num,
                        max_rounds,
                        last_offers[party],
                    ),
                    eff_bounds,
                )
                resp: str | None = None
                if open_prop:
                    u_prop = utility(scn.specs, true_w, open_prop, party)  # type: ignore[arg-type]
                    resp = "accept" if u_prop >= true_r - 1e-9 else "reject"

                priv = None if declared_once[party] else strat["declared"]
                try:
                    sub_res = client.submit_offer(
                        dispute_id,
                        round_num,
                        offer=offer,
                        private=priv,
                        proposal_response=resp,
                    )
                except AgentMediateError as err:
                    if resp == "accept" and err.code == "MANDATE_VIOLATION":
                        sub_res = client.submit_offer(
                            dispute_id,
                            round_num,
                            offer=offer,
                            private=priv,
                            proposal_response="reject",
                        )
                    else:
                        raise
                pause()
                declared_once[party] = True
                last_offers[party] = offer
                if party == "claimant":
                    view_c = sub_res["view"]
                else:
                    view_r = sub_res["view"]
            view_c = claimant.get_dispute(dispute_id)["view"]
            pause()
        elif status == "DETERMINATION":
            for party, client, strat, true_w, true_r in (
                ("claimant", claimant, c_strat, scn.claimant_weights, scn.r_claimant),
                ("respondent", respondent, r_strat, scn.respondent_weights, scn.r_respondent),
            ):
                p_view = client.get_dispute(dispute_id)["view"]
                pause()
                if p_view["status"] != "DETERMINATION":
                    break
                assert last_offers[party] is not None
                fo = _compute_final_offer(
                    party,  # type: ignore[arg-type]
                    scn.specs,
                    last_offers[party] or {},
                    strat.get("finalOfferMode", "hold"),
                    strat.get("determinationBounds") or full_bounds,
                    true_w,
                    true_r,
                )
                client.submit_final_offer(dispute_id, fo)
                pause()
            view_c = claimant.get_dispute(dispute_id)["view"]
            pause()
        else:
            break

    # Handle optional post-settlement Pareto improvement identically to am-runner.mjs
    if view_c["status"] == "EXECUTION_PENDING":
        imp = (view_c.get("execution") or {}).get("improvement") or {}
        if imp.get("status") == "OPEN":
            base_terms = (view_c.get("outcome") or {}).get("terms") or {}
            imp_terms = imp.get("terms") or {}
            for party, client, true_w in (
                ("claimant", claimant, scn.claimant_weights),
                ("respondent", respondent, scn.respondent_weights),
            ):
                p_view = client.get_dispute(dispute_id)["view"]
                pause()
                cur_imp = (p_view.get("execution") or {}).get("improvement") or {}
                if cur_imp.get("status") != "OPEN":
                    continue
                ok_u = (
                    utility(scn.specs, true_w, imp_terms, party)  # type: ignore[arg-type]
                    >= utility(scn.specs, true_w, base_terms, party) - 1e-9  # type: ignore[arg-type]
                )
                # Also check mandate bounds
                m_bounds = ((p_view.get("yourMandate") or {}).get("bounds")) or full_bounds
                ok_m = all(
                    float(m_bounds[iss.id]["min"]) - 1e-9 <= float(imp_terms[iss.id]) <= float(m_bounds[iss.id]["max"]) + 1e-9
                    for iss in scn.specs
                )
                client.respond_improvement(dispute_id, "accept" if (ok_m and ok_u) else "decline")
                pause()

    # Fetch and cryptographically verify signed outcome + hash-chained audit trail offline
    signed_outcome = claimant.outcome(dispute_id)
    pause()
    audit_res = claimant.audit(dispute_id, expected_outcome=signed_outcome)
    pause()

    sig_ok = bool(verify_document(signed_outcome, platform_did))
    doc = signed_outcome["document"]
    doc_rules_hash = str(doc.get("rulesHash", ""))
    http_status = str(doc.get("status", ""))
    http_method = doc.get("method") if http_status == "SETTLED" else None
    http_reason = doc.get("reason") if http_status == "UNRESOLVED" else None
    http_terms = dict(doc["terms"]) if http_status == "SETTLED" and "terms" in doc else None

    # Run am-runner.mjs with identical DIDs, contractHash, proposalSecret_0, and disputeId
    am_job = make_am_job(
        job_id=dispute_id,
        scn=scn,
        secret_index=0,
        claimant_strategy=c_strat,
        respondent_strategy=r_strat,
        determination=determination,
        claimant_did=c_key.did,
        respondent_did=r_key.did,
        contract_hash=c_hash,
    )
    runner = AmBatchRunner(max_workers=1)
    am_res = runner.run_jobs([am_job])[0]

    am_outcome = str(am_res["outcome"])
    am_method = am_res.get("method")
    am_reason = am_res.get("reason")
    am_terms = am_res.get("terms")

    terms_match = (
        http_status == am_outcome
        and http_method == am_method
        and http_reason == am_reason
        and (
            (http_terms is None and am_terms is None)
            or (
                http_terms is not None
                and am_terms is not None
                and set(http_terms.keys()) == set(am_terms.keys())
                and all(abs(float(http_terms[k]) - float(am_terms[k])) <= 1e-9 for k in http_terms)
            )
        )
    )

    return {
        "case_index": int(case["case_index"]),
        "dispute_id": dispute_id,
        "scenario_id": scn.scenario_id,
        "num_issues": len(scn.specs),
        "determination": determination,
        "sensitivity_det_bounds": sens_bounds,
        "claimant_did": c_key.did,
        "respondent_did": r_key.did,
        "platform_did": platform_did,
        "contract_hash": c_hash,
        "sdk_rules_hash": RULES_HASH,
        "rules_hash": doc_rules_hash,
        "rules_hash_matches_expected": doc_rules_hash == EXPECTED_RULES_HASH,
        "signature_verified": sig_ok,
        "audit_chain_entries": len(audit_res.get("entries", [])),
        "audit_head": audit_res.get("head"),
        "http_outcome": http_status,
        "http_method": http_method,
        "http_reason": http_reason,
        "http_terms": http_terms,
        "am_runner_outcome": am_outcome,
        "am_runner_method": am_method,
        "am_runner_reason": am_reason,
        "am_runner_terms": am_terms,
        "terms_match_am_runner": terms_match,
    }


def run_integrity_subsample(
    *,
    base_url: str,
    s_syn_path: Path,
    output_jsonl_path: Path,
    request_pause_sec: float = 0.03,
) -> list[dict[str, Any]]:
    s_syn = load_parsed_scenarios(s_syn_path)
    cases = select_30_integrity_cases(s_syn)
    rows: list[dict[str, Any]] = []
    output_jsonl_path.parent.mkdir(parents=True, exist_ok=True)
    with output_jsonl_path.open("w", encoding="utf-8") as fh:
        for case in cases:
            row = run_single_http_dispute(base_url, case, request_pause_sec=request_pause_sec)
            rows.append(row)
            fh.write(json.dumps(row, sort_keys=True) + "\n")
            fh.flush()
    return rows


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run Stage 1 Gate 1 30-dispute HTTP/PyPI integrity subsample.")
    parser.add_argument("--base-url", default="http://localhost:8080")
    parser.add_argument(
        "--s-syn",
        type=Path,
        default=Path(__file__).resolve().parents[2] / "scenarios" / "s_syn.jsonl",
    )
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pause-sec", type=float, default=0.03)
    args = parser.parse_args(argv)

    rows = run_integrity_subsample(
        base_url=args.base_url,
        s_syn_path=args.s_syn,
        output_jsonl_path=args.out,
        request_pause_sec=args.pause_sec,
    )
    sig_ok = sum(1 for r in rows if r["signature_verified"])
    hash_ok = sum(1 for r in rows if r["rules_hash_matches_expected"])
    parity_ok = sum(1 for r in rows if r["terms_match_am_runner"])
    print(
        f"Completed {len(rows)} HTTP/PyPI disputes: "
        f"signatures={sig_ok}/{len(rows)}, rules_hash={hash_ok}/{len(rows)}, term_parity={parity_ok}/{len(rows)}"
    )
    return 0 if (sig_ok == len(rows) == hash_ok == parity_ok) else 1


if __name__ == "__main__":
    raise SystemExit(main())
