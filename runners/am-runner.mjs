#!/usr/bin/env node
/**
 * am-runner.mjs — Published-core Agent-Mediate runner for a2a-dispute-bench (Plan v3.1 + prereg-v1 review).
 *
 * Uses strictly published `@agent-mediate/core@0.3.0` (Apache-2.0) — zero internal monorepo imports.
 * Verified design invariants:
 *  1. Passes BOTH per-k `proposalKey = deriveProposalKey(proposalSecret, claimantDid, respondentDid, contractHash)`
 *     AND distinct per-k `auditSalt` into `createDispute`.
 *  2. Uses unmodified core `DEFAULT_CONFIG` (`maxRounds: 6`, `proposalFromRound: 2`, `stallThreshold: 0.05`,
 *     `stallWindow: 2`) unless explicitly overridden in `job.config`.
 *  3. Supports full-range primary `determinationBounds` AND optional per-issue `determinationBounds` sensitivity.
 *  4. Supports 3 IR-safe, seat-symmetric final-offer modes (`hold`, `half_debluff`, `full_debluff`, corresponding
 *     to λ ∈ {0, 0.5, 1.0} radial own-share de-bluffing from `lastOffer` toward `r_true`) — never peeks at hidden
 *     `state.determination.reference`, never concedes below `r_true`, and strictly satisfies per-issue no-retraction.
 *  5. Emits lightweight `preSettlementRound2Proposals` always, and full `round2Views: { claimant, respondent }`
 *     via core `viewFor(state, party)` at the top of Round 2 (before any submission) when `job.captureRound2Views`
 *     is true (for H3 leakage evaluation).
 *
 * Usage: node runners/am-runner.mjs < jobs.jsonl > results.jsonl
 */
import { createInterface } from "node:readline";
import {
  DEFAULT_CONFIG,
  RULES_HASH,
  RULES_VERSION,
  apply,
  claimantShare,
  createDispute,
  deriveProposalKey,
  issuesHash,
  partyProposal,
  snap,
  utility,
  viewFor,
  withinMandate,
} from "@agent-mediate/core";

const T0 = Date.UTC(2026, 11, 14, 12, 0, 0);

function ownShare(party, issue, val) {
  const s = claimantShare(issue, val);
  return party === "claimant" ? s : 1 - s;
}

function valueAtOwnShare(party, issue, share) {
  const clamped = Math.min(1, Math.max(0, share));
  const cs = party === "claimant" ? clamped : 1 - clamped;
  const raw = issue.claimantPrefers === "higher"
    ? issue.min + cs * (issue.max - issue.min)
    : issue.max - cs * (issue.max - issue.min);
  const claimantWantsHigher = issue.claimantPrefers === "higher";
  const towardUp = (party === "claimant") === claimantWantsHigher;
  return snap(issue, raw, towardUp ? "ceil" : "floor");
}

function noRetract(party, issues, offer, last) {
  if (!last) return offer;
  const out = {};
  for (const iss of issues) {
    out[iss.id] = ownShare(party, iss, offer[iss.id]) > ownShare(party, iss, last[iss.id])
      ? last[iss.id]
      : offer[iss.id];
  }
  return out;
}

function clampToBounds(party, issues, pkg, bounds) {
  if (!bounds) return pkg;
  const out = {};
  for (const iss of issues) {
    const b = bounds[iss.id] ?? { min: iss.min, max: iss.max };
    const v = Math.min(b.max, Math.max(b.min, pkg[iss.id]));
    const claimantWantsHigher = iss.claimantPrefers === "higher";
    const towardUp = (party === "claimant") === claimantWantsHigher;
    out[iss.id] = snap(iss, v, towardUp ? "ceil" : "floor");
  }
  return out;
}

function offerForRound(party, issues, targetPkg, curveName, round, maxRounds, lastOffer) {
  const x = maxRounds <= 1 ? 1 : Math.min(1, (round - 1) / (maxRounds - 1));
  let f = x;
  if (curveName === "anchor") f = x ** 4;
  else if (curveName === "staller") f = 0.1 * x;
  else if (curveName === "moderate") f = 0.5 + 0.5 * x;

  const out = {};
  for (const iss of issues) {
    const goal = ownShare(party, iss, targetPkg[iss.id]);
    out[iss.id] = valueAtOwnShare(party, iss, 1 + (goal - 1) * f);
  }
  return noRetract(party, issues, out, lastOffer);
}

/**
 * IR-safe, seat-symmetric final-offer de-bluffing (λ ∈ {0, 0.5, 1.0}):
 * Scales own-shares radially toward true reservation `rTrue` when `uLast > rTrue`:
 *   s_i(λ) = s_i_last * (uLast - λ * (uLast - rTrue)) / uLast
 * Snapping in own favor guarantees 0 <= s_i(λ) <= s_i_last (per-issue no-retraction)
 * and U_true(finalOffer) >= rTrue on all 1D and multi-issue grids.
 */
function computeFinalOffer(party, issues, lastOffer, mode, detBounds, truthParty) {
  let lambda = 0.0;
  if (mode === "hold") {
    lambda = 0.0;
  } else if (mode === "half_debluff" || mode === "half_to_truth") {
    lambda = 0.5;
  } else if (mode === "full_debluff" || mode === "to_truth") {
    lambda = 1.0;
  } else {
    throw new Error(`Unknown finalOfferMode: ${mode}`);
  }

  if (lambda === 0.0) {
    return noRetract(party, issues, clampToBounds(party, issues, lastOffer, detBounds), lastOffer);
  }

  const uLast = utility(issues, truthParty.weights, lastOffer, party);
  const rTrue = truthParty.reservation;
  if (uLast <= rTrue + 1e-9 || uLast <= 1e-12) {
    return noRetract(party, issues, clampToBounds(party, issues, lastOffer, detBounds), lastOffer);
  }

  const uGoal = uLast - lambda * (uLast - rTrue);
  const scale = Math.min(1.0, Math.max(0.0, uGoal / uLast));
  const out = {};
  for (const iss of issues) {
    const lastS = ownShare(party, iss, lastOffer[iss.id]);
    out[iss.id] = valueAtOwnShare(party, iss, lastS * scale);
  }
  return noRetract(party, issues, clampToBounds(party, issues, out, detBounds), lastOffer);
}

function fullRangeBounds(issues) {
  return Object.fromEntries(issues.map((i) => [i.id, { min: i.min, max: i.max }]));
}

function runJob(job) {
  const issues = job.issues;
  const maxRounds = job.config?.maxRounds ?? DEFAULT_CONFIG.maxRounds;
  const proposalFromRound = job.config?.proposalFromRound ?? DEFAULT_CONFIG.proposalFromRound;
  const stallThreshold = job.config?.stallThreshold ?? DEFAULT_CONFIG.stallThreshold;
  const stallWindow = job.config?.stallWindow ?? DEFAULT_CONFIG.stallWindow;
  const determination = Boolean(job.config?.determination);
  const applyParetoImprovement = job.config?.applyParetoImprovement !== false;
  const captureRound2Views = Boolean(job.captureRound2Views);
  const claimantId = job.claimantDid ?? "did:key:z6MkBenchClaimant";
  const respondentId = job.respondentDid ?? "did:key:z6MkBenchRespondent";
  const contractHash = job.contractHash ?? "c".repeat(64);
  const auditSalt = job.auditSalt;
  const proposalSecret = job.proposalSecret;

  if (!auditSalt || auditSalt.length < 32) {
    throw new Error("auditSalt (>= 32 chars) is required per job");
  }
  if (!proposalSecret || proposalSecret.length < 32) {
    throw new Error("proposalSecret (>= 32 chars) is required per job");
  }

  const proposalKey = deriveProposalKey(proposalSecret, claimantId, respondentId, contractHash);
  const fullBounds = fullRangeBounds(issues);

  const makeMandate = (p) => {
    const strat = job.strategies[p];
    const bounds = strat.mandateBounds ?? fullBounds;
    const m = {
      id: `m-${job.jobId}-${p}`,
      principalId: `principal:${p}`,
      agentId: p === "claimant" ? claimantId : respondentId,
      bounds,
      expiresAt: T0 + 1e10,
    };
    if (determination) {
      m.determinationConsent = true;
      if (strat.determinationBounds) {
        m.determinationBounds = strat.determinationBounds;
      }
    }
    return m;
  };

  let now = T0;
  let commands = 0;
  let bargainingMessages = 0;
  const rejected = {};

  const created = createDispute(
    {
      id: String(job.jobId),
      auditSalt,
      proposalKey,
      claimantId,
      claimantMandate: makeMandate("claimant"),
      respondentId,
      contractHash,
      claim: { summary: job.scenarioId ?? "benchmark", requestedRemedy: "mediated settlement" },
      feePaid: true,
      discloseGapOnFailure: false,
      config: {
        maxRounds,
        proposalFromRound,
        stallThreshold,
        stallWindow,
      },
    },
    now,
  );
  if (!created.ok) throw new Error(`createDispute failed: ${created.error.code} ${created.error.message}`);
  let state = created.state;

  const send = (cmd) => {
    commands += 1;
    const res = apply(state, cmd, now);
    if (res.ok) state = res.state;
    else rejected[res.error.code] = (rejected[res.error.code] ?? 0) + 1;
    return res;
  };
  const must = (cmd) => {
    const res = send(cmd);
    if (!res.ok) throw new Error(`${cmd.type} failed: ${res.error.code} ${res.error.message}`);
  };

  must({
    type: "JOIN",
    actor: "respondent",
    respondentId,
    mandate: makeMandate("respondent"),
    feePaid: true,
    discloseGapOnFailure: false,
  });
  must({ type: "CLOSE_EVIDENCE", actor: "claimant" });
  must({ type: "CLOSE_EVIDENCE", actor: "respondent" });
  must({ type: "PROPOSE_ISSUES", actor: "system", issues });
  must({ type: "CONFIRM_ISSUES", actor: "claimant", issuesHash: issuesHash(issues) });
  must({ type: "CONFIRM_ISSUES", actor: "respondent", issuesHash: issuesHash(issues) });

  const declaredOnce = { claimant: false, respondent: false };
  const preSettlementRound2Proposals = { claimant: null, respondent: null };
  let round2Views = null;

  for (let guard = 0; guard < 200; guard++) {
    if (state.status === "BARGAINING") {
      const b = state.bargaining;
      const round = b.round;
      if (round === 2 && b.proposal) {
        if (preSettlementRound2Proposals.claimant === null) {
          preSettlementRound2Proposals.claimant = partyProposal(b.proposal, "claimant")?.terms ?? null;
        }
        if (preSettlementRound2Proposals.respondent === null) {
          preSettlementRound2Proposals.respondent = partyProposal(b.proposal, "respondent")?.terms ?? null;
        }
        if (captureRound2Views && round2Views === null) {
          round2Views = {
            claimant: viewFor(state, "claimant"),
            respondent: viewFor(state, "respondent"),
          };
        }
      }
      for (const p of ["claimant", "respondent"]) {
        if (state.status !== "BARGAINING" || state.bargaining.round !== round) break;
        const strat = job.strategies[p];
        if (strat.offerCurve === "ghost" && round > 1) continue;
        const shown = partyProposal(state.bargaining.proposal, p)?.terms ?? null;
        const last = state.bargaining.lastOffer[p];
        const target = strat.offerTarget ?? strat.declared.walkaway;
        const effBounds = determination && strat.determinationBounds
          ? strat.determinationBounds
          : (strat.mandateBounds ?? fullBounds);
        const offer = clampToBounds(
          p,
          issues,
          offerForRound(p, issues, target, strat.offerCurve ?? "linear", round, maxRounds, last),
          effBounds,
        );

        let resp;
        if (shown) {
          const uProp = utility(issues, job.truth[p].weights, shown, p);
          const rTrue = job.truth[p].reservation;
          resp = uProp >= rTrue - 1e-9 ? "accept" : "reject";
        }

        const submit = (proposalResponse) => {
          bargainingMessages += 1;
          return send({
            type: "SUBMIT_ROUND",
            actor: p,
            round,
            offer,
            ...(declaredOnce[p] ? {} : { private: strat.declared }),
            ...(shown ? { proposalResponse: proposalResponse ?? "reject" } : {}),
          });
        };

        let r = submit(resp);
        if (!r.ok && resp === "accept" && r.error.code === "MANDATE_VIOLATION") {
          r = submit("reject");
        }
        if (r.ok) declaredOnce[p] = true;
      }
      if (state.status === "BARGAINING" && state.bargaining.round === round) {
        now = state.bargaining.roundDeadline;
        send({ type: "TICK", actor: "system" });
      }
    } else if (state.status === "DETERMINATION") {
      const b = state.bargaining;
      for (const p of ["claimant", "respondent"]) {
        if (state.status !== "DETERMINATION") break;
        const strat = job.strategies[p];
        const fo = computeFinalOffer(
          p,
          issues,
          b.lastOffer[p],
          strat.finalOfferMode ?? "hold",
          strat.determinationBounds ?? strat.mandateBounds ?? fullBounds,
          job.truth[p],
        );
        bargainingMessages += 1;
        send({ type: "SUBMIT_FINAL_OFFER", actor: p, offer: fo });
      }
      if (state.status === "DETERMINATION") {
        now = state.determination.deadline;
        send({ type: "TICK", actor: "system" });
      }
    } else {
      break;
    }
  }

  if (applyParetoImprovement && state.status === "EXECUTION_PENDING" && state.execution?.improvement?.status === "OPEN") {
    const baseTerms = state.outcome?.kind === "SETTLED" ? state.outcome.terms : null;
    const impTerms = state.execution.improvement.terms;
    if (baseTerms) {
      for (const p of ["claimant", "respondent"]) {
        if (job.strategies[p].offerCurve === "ghost" || state.execution?.improvement?.status !== "OPEN") continue;
        const okMandate = withinMandate(state.issues, state.parties[p].mandate, impTerms);
        const okUtil =
          utility(issues, job.truth[p].weights, impTerms, p) >=
          utility(issues, job.truth[p].weights, baseTerms, p) - 1e-9;
        bargainingMessages += 1;
        send({ type: "RESPOND_IMPROVEMENT", actor: p, response: okMandate && okUtil ? "accept" : "decline" });
      }
    }
  }

  if (!["EXECUTION_PENDING", "HONORED", "UNRESOLVED"].includes(state.status)) {
    throw new Error(`Dispute ${job.jobId} failed to terminate cleanly: ${state.status}`);
  }

  const outcome = state.outcome;
  return {
    jobId: job.jobId,
    scenarioId: job.scenarioId,
    rulesVersion: RULES_VERSION,
    rulesHash: RULES_HASH,
    status: state.status,
    outcome: outcome.kind,
    method: outcome.kind === "SETTLED" ? outcome.method : null,
    reason: outcome.kind === "UNRESOLVED" ? outcome.reason : null,
    roundsCompleted: outcome.roundsCompleted,
    terms: outcome.kind === "SETTLED" ? outcome.terms : null,
    paretoImproved: state.execution?.improvement?.status === "ACCEPTED",
    commands,
    bargainingMessages,
    rejected,
    preSettlementRound2Proposals,
    ...(captureRound2Views ? { round2Views } : {}),
    proposalKeyCommitment: state.proposalKeyCommitment ?? null,
  };
}

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
for await (const line of rl) {
  const trimmed = line.trim();
  if (!trimmed) continue;
  const res = runJob(JSON.parse(trimmed));
  process.stdout.write(`${JSON.stringify(res)}\n`);
}
