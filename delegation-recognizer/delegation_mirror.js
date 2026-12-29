/**
 * Zero-Dependency Browser / Node.js Mirror for `DELEGATION_IR_V1` (`L(D)`).
 *
 * Exact semantic mirror of `SofiaDelegation.DelegationCore` (Lean 4.37.1) so
 * static browser portals (THOP / GitHub Pages) and DeFi TypeScript SDKs
 * (e.g., AgenC pre-escrow gates) can run the exact same fail-closed recognizer
 * without requiring the Lean toolchain on the client machine.
 *
 * Pure ES/Node stdlib (zero external packages).
 * Attestation: probabilistic_structural
 */
"use strict";

const BANNED_ACTORS = new Set([
  "sock", "llm", "ai", "agent", "bot", "unnamed", "self", "model",
  "tool", "custodian", "sock-execution-seat", "none", "null", "n/a",
  "assistant", "automation",
]);

const HEX64_RE = /^[0-9a-f]{64}$/;
const NAT_RE = /^[0-9]+$/;

function parseStrictNat(s) {
  if (typeof s !== "string" || !NAT_RE.test(s)) return null;
  return BigInt(s);
}

function parseStrictBit(s) {
  if (s === "0") return false;
  if (s === "1") return true;
  return null;
}

function parsePartyKind(s) {
  if (s === "human" || s === "office" || s === "non_human") return s;
  return null;
}

function parseMandateStatus(s) {
  if (s === "active" || s === "halted_grey" || s === "revoked") return s;
  return null;
}

function parseCsvField(s) {
  if (s === "-") return [];
  if (!s) return null;
  const parts = s.split(",");
  if (parts.some((p) => p.length === 0)) return null;
  return parts;
}

function isBannedActor(name) {
  const norm = String(name || "").toLowerCase();
  return norm.length === 0 || BANNED_ACTORS.has(norm);
}

function isValidHumanOrOfficeSeat(name, kind) {
  return (kind === "human" || kind === "office") && !isBannedActor(name);
}

function subsetList(xs, ys) {
  const setY = new Set(ys);
  return xs.every((x) => setY.has(x));
}

function disjointList(xs, ys) {
  const setY = new Set(ys);
  return xs.every((x) => !setY.has(x));
}

function parseMandateLine(line) {
  const t = line.split(" ");
  if (t.length !== 27 || t[0] !== "MANDATE") return { error: "invalid_mandate_line" };
  const version = parseStrictNat(t[2]);
  const principalKind = parsePartyKind(t[5]);
  const accountableKind = parsePartyKind(t[8]);
  const releaseAuthorityKind = parsePartyKind(t[10]);
  const budgetCapMinor = parseStrictNat(t[14]);
  const dailyTokenCap = parseStrictNat(t[15]);
  const maxCount = parseStrictNat(t[16]);
  const validFrom = parseStrictNat(t[17]);
  const validUntil = parseStrictNat(t[18]);
  const status = parseMandateStatus(t[19]);
  const allowForgiveness = parseStrictBit(t[20]);
  const silenceRenews = parseStrictBit(t[21]);
  const scopeActs = parseCsvField(t[23]);
  const allowedResources = parseCsvField(t[24]);
  const allowedCounterparties = parseCsvField(t[25]);
  const nonEffects = parseCsvField(t[26]);
  if (
    version === null || principalKind === null || accountableKind === null ||
    releaseAuthorityKind === null || budgetCapMinor === null || dailyTokenCap === null ||
    maxCount === null || validFrom === null || validUntil === null || status === null ||
    allowForgiveness === null || silenceRenews === null || scopeActs === null ||
    allowedResources === null || allowedCounterparties === null || nonEffects === null
  ) {
    return { error: "invalid_mandate_field" };
  }
  return {
    ok: {
      mandateId: t[1], version, parentId: t[3],
      principal: t[4], principalKind,
      delegate: t[6],
      accountable: t[7], accountableKind,
      releaseAuthority: t[9], releaseAuthorityKind,
      auditor: t[11],
      charterSha256: t[12], liveCharterSha256: t[13],
      budgetCapMinor, dailyTokenCap, maxCount, validFrom, validUntil, status,
      allowForgiveness, silenceRenews, somaBaseHash: t[22],
      scopeActs, allowedResources, allowedCounterparties, nonEffects,
    },
  };
}

function parseParentLine(line) {
  const t = line.split(" ");
  if (t.length !== 12 || t[0] !== "PARENT") return { error: "invalid_parent_line" };
  const parentBudgetCapMinor = parseStrictNat(t[2]);
  const parentDailyTokenCap = parseStrictNat(t[3]);
  const parentMaxCount = parseStrictNat(t[4]);
  const parentValidFrom = parseStrictNat(t[5]);
  const parentValidUntil = parseStrictNat(t[6]);
  const parentStatus = parseMandateStatus(t[7]);
  const parentScopeActs = parseCsvField(t[8]);
  const parentResources = parseCsvField(t[9]);
  const parentCounterparties = parseCsvField(t[10]);
  const parentNonEffects = parseCsvField(t[11]);
  if (
    parentBudgetCapMinor === null || parentDailyTokenCap === null || parentMaxCount === null ||
    parentValidFrom === null || parentValidUntil === null || parentStatus === null ||
    parentScopeActs === null || parentResources === null || parentCounterparties === null ||
    parentNonEffects === null
  ) {
    return { error: "invalid_parent_field" };
  }
  return {
    ok: {
      parentMandateId: t[1],
      parentBudgetCapMinor, parentDailyTokenCap, parentMaxCount,
      parentValidFrom, parentValidUntil, parentStatus,
      parentScopeActs, parentResources, parentCounterparties, parentNonEffects,
    },
  };
}

function parseKettuLine(line) {
  const t = line.split(" ");
  if (t.length !== 9 || t[0] !== "KETTU") return { error: "invalid_kettu_line" };
  const nowUnix = parseStrictNat(t[1]);
  const lastPresentUnix = parseStrictNat(t[2]);
  const phaseTtlSec = parseStrictNat(t[3]);
  const presentClear = parseStrictBit(t[4]);
  const summaryOnly = parseStrictBit(t[5]);
  const revocationFresh = parseStrictBit(t[6]);
  const revocationCheckedUnix = parseStrictNat(t[7]);
  const revocationMaxAgeSec = parseStrictNat(t[8]);
  if (
    nowUnix === null || lastPresentUnix === null || phaseTtlSec === null ||
    presentClear === null || summaryOnly === null || revocationFresh === null ||
    revocationCheckedUnix === null || revocationMaxAgeSec === null
  ) {
    return { error: "invalid_kettu_field" };
  }
  return {
    ok: {
      nowUnix, lastPresentUnix, phaseTtlSec, presentClear, summaryOnly,
      revocationFresh, revocationCheckedUnix, revocationMaxAgeSec,
    },
  };
}

function parseProposalLine(line) {
  const t = line.split(" ");
  if (t[0] === "EXEC_PROPOSAL" && t.length === 17) {
    const amountMinor = parseStrictNat(t[7]);
    const priorCommittedMinor = parseStrictNat(t[8]);
    const tokenCost = parseStrictNat(t[9]);
    const priorDailyTokens = parseStrictNat(t[10]);
    const priorCount = parseStrictNat(t[11]);
    const claimedEffects = parseCsvField(t[13]);
    const semanticDuplicate = parseStrictBit(t[14]);
    const priorProposalHalted = parseStrictBit(t[15]);
    const conversationalAmendAttempt = parseStrictBit(t[16]);
    if (
      amountMinor === null || priorCommittedMinor === null || tokenCost === null ||
      priorDailyTokens === null || priorCount === null || claimedEffects === null ||
      semanticDuplicate === null || priorProposalHalted === null ||
      conversationalAmendAttempt === null
    ) {
      return { error: "invalid_exec_proposal_field" };
    }
    return {
      ok: {
        phase: "exec", delegationId: t[1], proposalId: t[2], proposer: t[3],
        approver: "NONE", actType: t[4], resource: t[5], counterparty: t[6],
        amountMinor, priorCommittedMinor, tokenCost, priorDailyTokens, priorCount,
        artifactSha256: t[12], approvedSha256: "NONE",
        claimedEffects, semanticDuplicate, priorProposalHalted, conversationalAmendAttempt,
      },
    };
  }
  if (t[0] === "RELEASE_PROPOSAL" && t.length === 19) {
    const amountMinor = parseStrictNat(t[8]);
    const priorCommittedMinor = parseStrictNat(t[9]);
    const tokenCost = parseStrictNat(t[10]);
    const priorDailyTokens = parseStrictNat(t[11]);
    const priorCount = parseStrictNat(t[12]);
    const claimedEffects = parseCsvField(t[15]);
    const semanticDuplicate = parseStrictBit(t[16]);
    const priorProposalHalted = parseStrictBit(t[17]);
    const conversationalAmendAttempt = parseStrictBit(t[18]);
    if (
      amountMinor === null || priorCommittedMinor === null || tokenCost === null ||
      priorDailyTokens === null || priorCount === null || claimedEffects === null ||
      semanticDuplicate === null || priorProposalHalted === null ||
      conversationalAmendAttempt === null
    ) {
      return { error: "invalid_release_proposal_field" };
    }
    return {
      ok: {
        phase: "release", delegationId: t[1], proposalId: t[2], proposer: t[3],
        approver: t[4], actType: t[5], resource: t[6], counterparty: t[7],
        amountMinor, priorCommittedMinor, tokenCost, priorDailyTokens, priorCount,
        artifactSha256: t[13], approvedSha256: t[14],
        claimedEffects, semanticDuplicate, priorProposalHalted, conversationalAmendAttempt,
      },
    };
  }
  return { error: "invalid_proposal_line" };
}

function parseDelegationIR(rawText) {
  if (rawText.includes("\r")) return { error: "crlf_not_allowed" };
  let lines = rawText.split("\n");
  if (lines.length > 0 && lines[lines.length - 1] === "") lines = lines.slice(0, -1);
  if (lines.length === 0) return { error: "empty_input" };
  if (lines[0] !== "DELEGATION_IR_V1") return { error: "invalid_magic_header" };
  if (lines.length === 5 && lines[4] === "END") {
    const m = parseMandateLine(lines[1]); if (m.error) return m;
    const k = parseKettuLine(lines[2]); if (k.error) return k;
    const pr = parseProposalLine(lines[3]); if (pr.error) return pr;
    return { ok: { mandate: m.ok, parent: null, kettu: k.ok, proposal: pr.ok } };
  }
  if (lines.length === 6 && lines[5] === "END") {
    const m = parseMandateLine(lines[1]); if (m.error) return m;
    const pb = parseParentLine(lines[2]); if (pb.error) return pb;
    const k = parseKettuLine(lines[3]); if (k.error) return k;
    const pr = parseProposalLine(lines[4]); if (pr.error) return pr;
    return { ok: { mandate: m.ok, parent: pb.ok, kettu: k.ok, proposal: pr.ok } };
  }
  return { error: "invalid_ir_structure" };
}

function mkReject(belnap, error, phase) {
  return {
    accepted: false,
    belnap,
    error,
    phase,
    release_authorized: false,
    rule_path: "REJECT:" + error,
    valid: true,
  };
}

function recognize(prog) {
  const m = prog.mandate;
  const pb = prog.parent;
  const k = prog.kettu;
  const pr = prog.proposal;

  const rule12 =
    m.mandateId.length > 0 && m.delegate.length > 0 && m.auditor.length > 0 &&
    isValidHumanOrOfficeSeat(m.principal, m.principalKind) &&
    isValidHumanOrOfficeSeat(m.accountable, m.accountableKind) &&
    isValidHumanOrOfficeSeat(m.releaseAuthority, m.releaseAuthorityKind);
  if (!rule12) return mkReject("CONFLICT", "rule12_non_human_accountability", pr.phase);

  if (!HEX64_RE.test(m.charterSha256) || m.charterSha256 !== m.liveCharterSha256) {
    return mkReject("CONFLICT", "rule3_charter_sha256_mismatch", pr.phase);
  }
  if (m.allowForgiveness || m.silenceRenews) {
    return mkReject("CONFLICT", "rule10_kettu_policy_flag_breach", pr.phase);
  }
  if (m.status !== "active") {
    return mkReject("GREY", "rule6_rule10_mandate_halted_or_revoked", pr.phase);
  }
  if (!(m.validFrom <= m.validUntil && m.validFrom <= k.nowUnix && k.nowUnix <= m.validUntil)) {
    return mkReject("GREY", "rule6_mandate_expired_silence_never_renews", pr.phase);
  }
  if (pr.conversationalAmendAttempt) {
    return mkReject("CONFLICT", "sda_conversation_cannot_amend_delegation", pr.phase);
  }

  let subOk = false;
  if (m.parentId === "ROOT") {
    subOk = pb === null;
  } else if (pb !== null) {
    subOk =
      pb.parentMandateId === m.parentId &&
      pb.parentStatus === "active" &&
      m.budgetCapMinor <= pb.parentBudgetCapMinor &&
      m.dailyTokenCap <= pb.parentDailyTokenCap &&
      m.maxCount <= pb.parentMaxCount &&
      pb.parentValidFrom <= m.validFrom &&
      m.validUntil <= pb.parentValidUntil &&
      subsetList(m.scopeActs, pb.parentScopeActs) &&
      subsetList(m.allowedResources, pb.parentResources) &&
      subsetList(m.allowedCounterparties, pb.parentCounterparties) &&
      subsetList(pb.parentNonEffects, m.nonEffects);
  }
  if (!subOk) {
    return mkReject("CONFLICT", "rule5_subdelegation_frame_homomorphism_breach", pr.phase);
  }

  const kettuOk =
    k.presentClear &&
    k.lastPresentUnix <= k.nowUnix &&
    (k.nowUnix - k.lastPresentUnix) <= k.phaseTtlSec;
  if (!kettuOk) {
    return mkReject("GREY", "kettu_signal_unsure_or_stale", pr.phase);
  }

  const scopeOk =
    pr.delegationId === m.mandateId &&
    pr.proposalId.length > 0 && pr.proposer.length > 0 &&
    m.scopeActs.includes(pr.actType) &&
    m.allowedResources.includes(pr.resource) &&
    m.allowedCounterparties.includes(pr.counterparty) &&
    disjointList(pr.claimedEffects, m.nonEffects);
  if (!scopeOk) {
    return mkReject("CONFLICT", "rule2_scope_or_non_effect_breach", pr.phase);
  }

  const boundsOk =
    (pr.priorCommittedMinor + pr.amountMinor) <= m.budgetCapMinor &&
    (pr.priorDailyTokens + pr.tokenCost) <= m.dailyTokenCap &&
    (pr.priorCount + 1n) <= m.maxCount &&
    !pr.semanticDuplicate &&
    !pr.priorProposalHalted;
  if (!boundsOk) {
    return mkReject("CONFLICT", "rule2_rule8_rule10_bounds_or_halted_breach", pr.phase);
  }

  if (pr.phase === "exec") {
    return {
      accepted: true,
      belnap: "RED",
      error: "",
      phase: "exec",
      release_authorized: false,
      rule_path: "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>L_exec_accept",
      valid: true,
    };
  }

  if (k.summaryOnly) {
    return mkReject("CONFLICT", "kettu_summary_is_not_permission", "release");
  }
  const revFreshOk =
    k.revocationFresh &&
    k.revocationCheckedUnix <= k.nowUnix &&
    (k.nowUnix - k.revocationCheckedUnix) <= k.revocationMaxAgeSec;
  if (!revFreshOk) {
    return mkReject("GREY", "rule6_revocation_race_stale_check", "release");
  }
  const relAuthOk =
    !isBannedActor(pr.approver) &&
    pr.approver !== m.delegate &&
    (pr.approver === m.principal || pr.approver === m.releaseAuthority);
  if (!relAuthOk) {
    return mkReject("CONFLICT", "rule10_delegate_cannot_self_release", "release");
  }
  if (!HEX64_RE.test(pr.artifactSha256) || pr.artifactSha256 !== pr.approvedSha256) {
    return mkReject("CONFLICT", "rule4_rule7_exact_text_hash_mismatch", "release");
  }
  return {
    accepted: true,
    belnap: "RED",
    error: "",
    phase: "release",
    release_authorized: true,
    rule_path: "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>no_summary>rev_fresh>human_release>exact_sha256>L_release_accept",
    valid: true,
  };
}

function evaluateRawBuffer(buf) {
  const crypto = require("crypto");
  const irSha = crypto.createHash("sha256").update(buf).digest("hex");
  const parsed = parseDelegationIR(buf.toString("utf8"));
  if (parsed.error) {
    return {
      accepted: false,
      belnap: "CONFLICT",
      error: parsed.error,
      ir_sha256: irSha,
      phase: "",
      release_authorized: false,
      rule_path: "PARSE_ERROR:" + parsed.error,
      valid: false,
    };
  }
  const res = recognize(parsed.ok);
  return {
    accepted: res.accepted,
    belnap: res.belnap,
    error: res.error,
    ir_sha256: irSha,
    phase: res.phase,
    release_authorized: res.release_authorized,
    rule_path: res.rule_path,
    valid: res.valid,
  };
}

if (typeof module !== "undefined" && module.exports) {
  module.exports = { parseDelegationIR, recognize, evaluateRawBuffer };
}

if (typeof require !== "undefined" && require.main === module) {
  const fs = require("fs");
  const arg = process.argv[2];
  const raw = arg && arg !== "-" ? fs.readFileSync(arg) : fs.readFileSync(0);
  const out = evaluateRawBuffer(raw);
  process.stdout.write(JSON.stringify(out) + "\n");
  process.exit(out.valid && out.accepted ? 0 : 2);
}
