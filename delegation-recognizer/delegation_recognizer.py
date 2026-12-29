#!/usr/bin/env python3
"""Decidable LangSec x Pointless Topology Delegation Recognizer (`DELEGATION_IR_V1`).

Pure Python 3 stdlib mirror + Lean 4.37.1 binary verifier (`delegation_lean_check.exe`)
+ Node/Browser JS mirror bridge (`delegation_mirror.js`).

Unites:
  - Dash's LangSec x pointless topology delegation sketch (Dec 27, 2026)
  - Open Office of Sock 5 Authority Seats & Rules 1-12
  - Kettu expiring-permissions gate (`silence_renews=False`, `unsure=no`, `summary!=permission`)
  - Cisneros SDA surviving invariant ("a conversation cannot amend the delegation")
  - Q3 encoder-trust lock (`source_json_sha256` alongside `ir_sha256`)
  - Q4 out-of-language human principal `record_principal_discharge` (book entry only)
  - Optional `.soma` base hash pin (Apache-2.0 CONTRACT.md v0.2 identity slot)

Pure Python 3 stdlib only. Series-parallel CFG design (0 K4 / 0 OMEGA).
Attestation: probabilistic_structural
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Callable, Dict, List, Mapping, Optional, Sequence, Tuple

THIS_DIR = Path(__file__).resolve().parent
DEFAULT_LEAN_BIN = THIS_DIR / "lean" / ".lake" / "build" / "bin" / "delegation_lean_check.exe"
DEFAULT_JS_MIRROR = THIS_DIR / "delegation_mirror.js"

BANNED_ACTORS = frozenset({
    "sock", "llm", "ai", "agent", "bot", "unnamed", "self", "model",
    "tool", "custodian", "sock-execution-seat", "none", "null", "n/a",
    "assistant", "automation",
})
VALID_KINDS = frozenset({"human", "office", "non_human"})
VALID_STATUSES = frozenset({"active", "halted_grey", "revoked"})
HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
NAT_RE = re.compile(r"^[0-9]+$")


@dataclass(frozen=True)
class DelegationRecord:
    mandate_id: str
    version: int
    parent_id: str
    principal: str
    principal_kind: str
    delegate: str
    accountable: str
    accountable_kind: str
    release_authority: str
    release_authority_kind: str
    auditor: str
    charter_sha256: str
    live_charter_sha256: str
    budget_cap_minor: int
    daily_token_cap: int
    max_count: int
    valid_from: int
    valid_until: int
    status: str
    allow_forgiveness: bool
    silence_renews: bool
    soma_base_hash: str
    scope_acts: Tuple[str, ...]
    allowed_resources: Tuple[str, ...]
    allowed_counterparties: Tuple[str, ...]
    non_effects: Tuple[str, ...]


@dataclass(frozen=True)
class ParentBound:
    parent_mandate_id: str
    parent_budget_cap_minor: int
    parent_daily_token_cap: int
    parent_max_count: int
    parent_valid_from: int
    parent_valid_until: int
    parent_status: str
    parent_scope_acts: Tuple[str, ...]
    parent_resources: Tuple[str, ...]
    parent_counterparties: Tuple[str, ...]
    parent_non_effects: Tuple[str, ...]


@dataclass(frozen=True)
class KettuSignal:
    now_unix: int
    last_present_unix: int
    phase_ttl_sec: int
    present_clear: bool
    summary_only: bool
    revocation_fresh: bool
    revocation_checked_unix: int
    revocation_max_age_sec: int


@dataclass(frozen=True)
class ProposalRecord:
    phase: str  # "exec" | "release"
    delegation_id: str
    proposal_id: str
    proposer: str
    approver: str
    act_type: str
    resource: str
    counterparty: str
    amount_minor: int
    prior_committed_minor: int
    token_cost: int
    prior_daily_tokens: int
    prior_count: int
    artifact_sha256: str
    approved_sha256: str
    claimed_effects: Tuple[str, ...]
    semantic_duplicate: bool
    prior_proposal_halted: bool
    conversational_amend_attempt: bool


@dataclass(frozen=True)
class DelegationProgram:
    mandate: DelegationRecord
    parent: Optional[ParentBound]
    kettu: KettuSignal
    proposal: ProposalRecord


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _bit(flag: bool) -> str:
    if not isinstance(flag, bool):
        raise ValueError(f"strict_bool_required:{flag!r}")
    return "1" if flag else "0"


def _nat(val: Any, name: str) -> str:
    if type(val) is not int or val < 0:
        raise ValueError(f"strict_nonneg_int_required:{name}:{val!r}")
    return str(val)


def _tok(val: str, name: str) -> str:
    if not isinstance(val, str) or not val or any(ch in val for ch in (" ", "\t", "\n", "\r")):
        raise ValueError(f"invalid_ir_token:{name}:{val!r}")
    return val


def _csv(items: Sequence[str], name: str) -> str:
    if not items:
        return "-"
    cleaned = [_tok(x, name) for x in items]
    if any("," in x for x in cleaned):
        raise ValueError(f"comma_forbidden_in_csv_item:{name}")
    return ",".join(cleaned)


def encode_delegation_ir_v1(prog: DelegationProgram) -> bytes:
    """Encode a `DelegationProgram` into strict LF-only `DELEGATION_IR_V1` bytes."""
    m = prog.mandate
    k = prog.kettu
    pr = prog.proposal
    lines: List[str] = ["DELEGATION_IR_V1"]
    lines.append(" ".join([
        "MANDATE",
        _tok(m.mandate_id, "mandate_id"),
        _nat(m.version, "version"),
        _tok(m.parent_id, "parent_id"),
        _tok(m.principal, "principal"),
        _tok(m.principal_kind, "principal_kind"),
        _tok(m.delegate, "delegate"),
        _tok(m.accountable, "accountable"),
        _tok(m.accountable_kind, "accountable_kind"),
        _tok(m.release_authority, "release_authority"),
        _tok(m.release_authority_kind, "release_authority_kind"),
        _tok(m.auditor, "auditor"),
        _tok(m.charter_sha256, "charter_sha256"),
        _tok(m.live_charter_sha256, "live_charter_sha256"),
        _nat(m.budget_cap_minor, "budget_cap_minor"),
        _nat(m.daily_token_cap, "daily_token_cap"),
        _nat(m.max_count, "max_count"),
        _nat(m.valid_from, "valid_from"),
        _nat(m.valid_until, "valid_until"),
        _tok(m.status, "status"),
        _bit(m.allow_forgiveness),
        _bit(m.silence_renews),
        _tok(m.soma_base_hash, "soma_base_hash"),
        _csv(m.scope_acts, "scope_acts"),
        _csv(m.allowed_resources, "allowed_resources"),
        _csv(m.allowed_counterparties, "allowed_counterparties"),
        _csv(m.non_effects, "non_effects"),
    ]))
    if prog.parent is not None:
        pb = prog.parent
        lines.append(" ".join([
            "PARENT",
            _tok(pb.parent_mandate_id, "parent_mandate_id"),
            _nat(pb.parent_budget_cap_minor, "parent_budget_cap_minor"),
            _nat(pb.parent_daily_token_cap, "parent_daily_token_cap"),
            _nat(pb.parent_max_count, "parent_max_count"),
            _nat(pb.parent_valid_from, "parent_valid_from"),
            _nat(pb.parent_valid_until, "parent_valid_until"),
            _tok(pb.parent_status, "parent_status"),
            _csv(pb.parent_scope_acts, "parent_scope_acts"),
            _csv(pb.parent_resources, "parent_resources"),
            _csv(pb.parent_counterparties, "parent_counterparties"),
            _csv(pb.parent_non_effects, "parent_non_effects"),
        ]))
    lines.append(" ".join([
        "KETTU",
        _nat(k.now_unix, "now_unix"),
        _nat(k.last_present_unix, "last_present_unix"),
        _nat(k.phase_ttl_sec, "phase_ttl_sec"),
        _bit(k.present_clear),
        _bit(k.summary_only),
        _bit(k.revocation_fresh),
        _nat(k.revocation_checked_unix, "revocation_checked_unix"),
        _nat(k.revocation_max_age_sec, "revocation_max_age_sec"),
    ]))
    if pr.phase == "exec":
        lines.append(" ".join([
            "EXEC_PROPOSAL",
            _tok(pr.delegation_id, "delegation_id"),
            _tok(pr.proposal_id, "proposal_id"),
            _tok(pr.proposer, "proposer"),
            _tok(pr.act_type, "act_type"),
            _tok(pr.resource, "resource"),
            _tok(pr.counterparty, "counterparty"),
            _nat(pr.amount_minor, "amount_minor"),
            _nat(pr.prior_committed_minor, "prior_committed_minor"),
            _nat(pr.token_cost, "token_cost"),
            _nat(pr.prior_daily_tokens, "prior_daily_tokens"),
            _nat(pr.prior_count, "prior_count"),
            _tok(pr.artifact_sha256, "artifact_sha256"),
            _csv(pr.claimed_effects, "claimed_effects"),
            _bit(pr.semantic_duplicate),
            _bit(pr.prior_proposal_halted),
            _bit(pr.conversational_amend_attempt),
        ]))
    elif pr.phase == "release":
        lines.append(" ".join([
            "RELEASE_PROPOSAL",
            _tok(pr.delegation_id, "delegation_id"),
            _tok(pr.proposal_id, "proposal_id"),
            _tok(pr.proposer, "proposer"),
            _tok(pr.approver, "approver"),
            _tok(pr.act_type, "act_type"),
            _tok(pr.resource, "resource"),
            _tok(pr.counterparty, "counterparty"),
            _nat(pr.amount_minor, "amount_minor"),
            _nat(pr.prior_committed_minor, "prior_committed_minor"),
            _nat(pr.token_cost, "token_cost"),
            _nat(pr.prior_daily_tokens, "prior_daily_tokens"),
            _nat(pr.prior_count, "prior_count"),
            _tok(pr.artifact_sha256, "artifact_sha256"),
            _tok(pr.approved_sha256, "approved_sha256"),
            _csv(pr.claimed_effects, "claimed_effects"),
            _bit(pr.semantic_duplicate),
            _bit(pr.prior_proposal_halted),
            _bit(pr.conversational_amend_attempt),
        ]))
    else:
        raise ValueError(f"invalid_phase:{pr.phase!r}")
    lines.append("END")
    return ("\n".join(lines) + "\n").encode("utf-8")


def _parse_nat(s: str) -> Optional[int]:
    return int(s) if NAT_RE.match(s) else None


def _parse_bit(s: str) -> Optional[bool]:
    if s == "0":
        return False
    if s == "1":
        return True
    return None


def _parse_kind(s: str) -> Optional[str]:
    return s if s in VALID_KINDS else None


def _parse_status(s: str) -> Optional[str]:
    return s if s in VALID_STATUSES else None


def _parse_csv(s: str) -> Optional[Tuple[str, ...]]:
    if s == "-":
        return ()
    if not s:
        return None
    parts = s.split(",")
    return None if any(not p for p in parts) else tuple(parts)


def _parse_mandate_line(line: str) -> Tuple[Optional[DelegationRecord], str]:
    t = line.split(" ")
    if len(t) != 27 or t[0] != "MANDATE":
        return None, "invalid_mandate_line"
    ver = _parse_nat(t[2])
    pk, ak, rk = _parse_kind(t[5]), _parse_kind(t[8]), _parse_kind(t[10])
    bcap, tcap, mcnt = _parse_nat(t[14]), _parse_nat(t[15]), _parse_nat(t[16])
    vf, vu = _parse_nat(t[17]), _parse_nat(t[18])
    st = _parse_status(t[19])
    af, sr = _parse_bit(t[20]), _parse_bit(t[21])
    sc, rs, cp, ne = _parse_csv(t[23]), _parse_csv(t[24]), _parse_csv(t[25]), _parse_csv(t[26])
    fields = (ver, pk, ak, rk, bcap, tcap, mcnt, vf, vu, st, af, sr, sc, rs, cp, ne)
    if any(v is None for v in fields):
        return None, "invalid_mandate_field"
    rec = DelegationRecord(
        mandate_id=t[1], version=ver, parent_id=t[3],
        principal=t[4], principal_kind=pk, delegate=t[6],
        accountable=t[7], accountable_kind=ak,
        release_authority=t[9], release_authority_kind=rk,
        auditor=t[11], charter_sha256=t[12], live_charter_sha256=t[13],
        budget_cap_minor=bcap, daily_token_cap=tcap, max_count=mcnt,
        valid_from=vf, valid_until=vu, status=st,
        allow_forgiveness=af, silence_renews=sr, soma_base_hash=t[22],
        scope_acts=sc, allowed_resources=rs, allowed_counterparties=cp, non_effects=ne,
    )
    return rec, ""


def _parse_parent_line(line: str) -> Tuple[Optional[ParentBound], str]:
    t = line.split(" ")
    if len(t) != 12 or t[0] != "PARENT":
        return None, "invalid_parent_line"
    bcap, tcap, mcnt = _parse_nat(t[2]), _parse_nat(t[3]), _parse_nat(t[4])
    vf, vu, st = _parse_nat(t[5]), _parse_nat(t[6]), _parse_status(t[7])
    sc, rs, cp, ne = _parse_csv(t[8]), _parse_csv(t[9]), _parse_csv(t[10]), _parse_csv(t[11])
    if any(v is None for v in (bcap, tcap, mcnt, vf, vu, st, sc, rs, cp, ne)):
        return None, "invalid_parent_field"
    pb = ParentBound(
        parent_mandate_id=t[1], parent_budget_cap_minor=bcap,
        parent_daily_token_cap=tcap, parent_max_count=mcnt,
        parent_valid_from=vf, parent_valid_until=vu, parent_status=st,
        parent_scope_acts=sc, parent_resources=rs,
        parent_counterparties=cp, parent_non_effects=ne,
    )
    return pb, ""


def _parse_kettu_line(line: str) -> Tuple[Optional[KettuSignal], str]:
    t = line.split(" ")
    if len(t) != 9 or t[0] != "KETTU":
        return None, "invalid_kettu_line"
    now_u, last_u, ttl_u = _parse_nat(t[1]), _parse_nat(t[2]), _parse_nat(t[3])
    clr, sum_o, rev_f = _parse_bit(t[4]), _parse_bit(t[5]), _parse_bit(t[6])
    rev_chk, rev_max = _parse_nat(t[7]), _parse_nat(t[8])
    if any(v is None for v in (now_u, last_u, ttl_u, clr, sum_o, rev_f, rev_chk, rev_max)):
        return None, "invalid_kettu_field"
    return KettuSignal(
        now_unix=now_u, last_present_unix=last_u, phase_ttl_sec=ttl_u,
        present_clear=clr, summary_only=sum_o, revocation_fresh=rev_f,
        revocation_checked_unix=rev_chk, revocation_max_age_sec=rev_max,
    ), ""


def _parse_exec_proposal(t: List[str]) -> Tuple[Optional[ProposalRecord], str]:
    amt, pamt = _parse_nat(t[7]), _parse_nat(t[8])
    tok, ptok, pcnt = _parse_nat(t[9]), _parse_nat(t[10]), _parse_nat(t[11])
    effs = _parse_csv(t[13])
    dup, hlt, conv = _parse_bit(t[14]), _parse_bit(t[15]), _parse_bit(t[16])
    if any(v is None for v in (amt, pamt, tok, ptok, pcnt, effs, dup, hlt, conv)):
        return None, "invalid_exec_proposal_field"
    return ProposalRecord(
        phase="exec", delegation_id=t[1], proposal_id=t[2], proposer=t[3],
        approver="NONE", act_type=t[4], resource=t[5], counterparty=t[6],
        amount_minor=amt, prior_committed_minor=pamt, token_cost=tok,
        prior_daily_tokens=ptok, prior_count=pcnt, artifact_sha256=t[12],
        approved_sha256="NONE", claimed_effects=effs, semantic_duplicate=dup,
        prior_proposal_halted=hlt, conversational_amend_attempt=conv,
    ), ""


def _parse_release_proposal(t: List[str]) -> Tuple[Optional[ProposalRecord], str]:
    amt, pamt = _parse_nat(t[8]), _parse_nat(t[9])
    tok, ptok, pcnt = _parse_nat(t[10]), _parse_nat(t[11]), _parse_nat(t[12])
    effs = _parse_csv(t[15])
    dup, hlt, conv = _parse_bit(t[16]), _parse_bit(t[17]), _parse_bit(t[18])
    if any(v is None for v in (amt, pamt, tok, ptok, pcnt, effs, dup, hlt, conv)):
        return None, "invalid_release_proposal_field"
    return ProposalRecord(
        phase="release", delegation_id=t[1], proposal_id=t[2], proposer=t[3],
        approver=t[4], act_type=t[5], resource=t[6], counterparty=t[7],
        amount_minor=amt, prior_committed_minor=pamt, token_cost=tok,
        prior_daily_tokens=ptok, prior_count=pcnt, artifact_sha256=t[13],
        approved_sha256=t[14], claimed_effects=effs, semantic_duplicate=dup,
        prior_proposal_halted=hlt, conversational_amend_attempt=conv,
    ), ""


def _parse_proposal_line(line: str) -> Tuple[Optional[ProposalRecord], str]:
    t = line.split(" ")
    if len(t) == 17 and t[0] == "EXEC_PROPOSAL":
        return _parse_exec_proposal(t)
    if len(t) == 19 and t[0] == "RELEASE_PROPOSAL":
        return _parse_release_proposal(t)
    return None, "invalid_proposal_line"


def _decode_utf8_strict(raw_bytes: bytes) -> Optional[str]:
    text: Optional[str] = None
    try:
        text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        text = None
    return text


def _assemble_program(
    m_line: str, pb_line: Optional[str], k_line: str, pr_line: str
) -> Tuple[Optional[DelegationProgram], str]:
    m, me = _parse_mandate_line(m_line)
    pb, pbe = _parse_parent_line(pb_line) if pb_line is not None else (None, "")
    k, ke = _parse_kettu_line(k_line)
    pr, pre = _parse_proposal_line(pr_line)
    first_err = me or pbe or ke or pre
    if first_err or m is None or k is None or pr is None:
        return None, first_err or "invalid_ir_structure"
    return DelegationProgram(mandate=m, parent=pb, kettu=k, proposal=pr), ""


def parse_delegation_ir_v1(raw_bytes: bytes) -> Tuple[Optional[DelegationProgram], str]:
    if b"\r" in raw_bytes:
        return None, "crlf_not_allowed"
    text = _decode_utf8_strict(raw_bytes)
    if text is None:
        return None, "invalid_utf8"
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines = lines[:-1]
    if not lines:
        return None, "empty_input"
    if lines[0] != "DELEGATION_IR_V1":
        return None, "invalid_magic_header"
    if len(lines) == 5 and lines[4] == "END":
        return _assemble_program(lines[1], None, lines[2], lines[3])
    if len(lines) == 6 and lines[5] == "END":
        return _assemble_program(lines[1], lines[2], lines[3], lines[4])
    return None, "invalid_ir_structure"


def _is_banned_actor(name: str) -> bool:
    norm = name.lower()
    return (not norm) or (norm in BANNED_ACTORS)


def _is_valid_seat(name: str, kind: str) -> bool:
    return kind in ("human", "office") and not _is_banned_actor(name)


def _rule12_ok(p: DelegationProgram) -> bool:
    m = p.mandate
    return (
        bool(m.mandate_id) and bool(m.delegate) and bool(m.auditor)
        and _is_valid_seat(m.principal, m.principal_kind)
        and _is_valid_seat(m.accountable, m.accountable_kind)
        and _is_valid_seat(m.release_authority, m.release_authority_kind)
    )


def _charter_ok(p: DelegationProgram) -> bool:
    m = p.mandate
    return bool(HEX64_RE.match(m.charter_sha256)) and m.charter_sha256 == m.live_charter_sha256


def _flags_ok(p: DelegationProgram) -> bool:
    return (not p.mandate.allow_forgiveness) and (not p.mandate.silence_renews)


def _status_active_ok(p: DelegationProgram) -> bool:
    return p.mandate.status == "active"


def _lease_ok(p: DelegationProgram) -> bool:
    m = p.mandate
    now = p.kettu.now_unix
    return m.valid_from <= m.valid_until and m.valid_from <= now <= m.valid_until


def _no_conv_amend_ok(p: DelegationProgram) -> bool:
    return not p.proposal.conversational_amend_attempt


def _subdelegation_ok(p: DelegationProgram) -> bool:
    m = p.mandate
    pb = p.parent
    if m.parent_id == "ROOT":
        return pb is None
    if pb is None:
        return False
    return (
        pb.parent_mandate_id == m.parent_id
        and pb.parent_status == "active"
        and m.budget_cap_minor <= pb.parent_budget_cap_minor
        and m.daily_token_cap <= pb.parent_daily_token_cap
        and m.max_count <= pb.parent_max_count
        and pb.parent_valid_from <= m.valid_from
        and m.valid_until <= pb.parent_valid_until
        and set(m.scope_acts).issubset(pb.parent_scope_acts)
        and set(m.allowed_resources).issubset(pb.parent_resources)
        and set(m.allowed_counterparties).issubset(pb.parent_counterparties)
        and set(pb.parent_non_effects).issubset(m.non_effects)
    )


def _kettu_fresh_ok(p: DelegationProgram) -> bool:
    k = p.kettu
    return k.present_clear and k.last_present_unix <= k.now_unix and (k.now_unix - k.last_present_unix) <= k.phase_ttl_sec


def _scope_ok(p: DelegationProgram) -> bool:
    m, pr = p.mandate, p.proposal
    return (
        pr.delegation_id == m.mandate_id
        and bool(pr.proposal_id) and bool(pr.proposer)
        and pr.act_type in m.scope_acts
        and pr.resource in m.allowed_resources
        and pr.counterparty in m.allowed_counterparties
        and set(pr.claimed_effects).isdisjoint(m.non_effects)
    )


def _bounds_ok(p: DelegationProgram) -> bool:
    m, pr = p.mandate, p.proposal
    return (
        pr.prior_committed_minor + pr.amount_minor <= m.budget_cap_minor
        and pr.prior_daily_tokens + pr.token_cost <= m.daily_token_cap
        and pr.prior_count + 1 <= m.max_count
        and not pr.semantic_duplicate
        and not pr.prior_proposal_halted
    )


def _no_summary_ok(p: DelegationProgram) -> bool:
    return not p.kettu.summary_only


def _rev_fresh_ok(p: DelegationProgram) -> bool:
    k = p.kettu
    return (
        k.revocation_fresh
        and k.revocation_checked_unix <= k.now_unix
        and (k.now_unix - k.revocation_checked_unix) <= k.revocation_max_age_sec
    )


def _release_auth_ok(p: DelegationProgram) -> bool:
    m, pr = p.mandate, p.proposal
    return (
        not _is_banned_actor(pr.approver)
        and pr.approver != m.delegate
        and pr.approver in (m.principal, m.release_authority)
    )


def _exact_hash_ok(p: DelegationProgram) -> bool:
    pr = p.proposal
    return bool(HEX64_RE.match(pr.artifact_sha256)) and pr.artifact_sha256 == pr.approved_sha256


COMMON_GATES: Tuple[Tuple[Callable[[DelegationProgram], bool], str, str], ...] = (
    (_rule12_ok, "CONFLICT", "rule12_non_human_accountability"),
    (_charter_ok, "CONFLICT", "rule3_charter_sha256_mismatch"),
    (_flags_ok, "CONFLICT", "rule10_kettu_policy_flag_breach"),
    (_status_active_ok, "GREY", "rule6_rule10_mandate_halted_or_revoked"),
    (_lease_ok, "GREY", "rule6_mandate_expired_silence_never_renews"),
    (_no_conv_amend_ok, "CONFLICT", "sda_conversation_cannot_amend_delegation"),
    (_subdelegation_ok, "CONFLICT", "rule5_subdelegation_frame_homomorphism_breach"),
    (_kettu_fresh_ok, "GREY", "kettu_signal_unsure_or_stale"),
    (_scope_ok, "CONFLICT", "rule2_scope_or_non_effect_breach"),
    (_bounds_ok, "CONFLICT", "rule2_rule8_rule10_bounds_or_halted_breach"),
)

RELEASE_GATES: Tuple[Tuple[Callable[[DelegationProgram], bool], str, str], ...] = (
    (_no_summary_ok, "CONFLICT", "kettu_summary_is_not_permission"),
    (_rev_fresh_ok, "GREY", "rule6_revocation_race_stale_check"),
    (_release_auth_ok, "CONFLICT", "rule10_delegate_cannot_self_release"),
    (_exact_hash_ok, "CONFLICT", "rule4_rule7_exact_text_hash_mismatch"),
)


def _run_gate_table(
    prog: DelegationProgram,
    gates: Tuple[Tuple[Callable[[DelegationProgram], bool], str, str], ...],
) -> Optional[Tuple[str, str]]:
    hit: Optional[Tuple[str, str]] = None
    for pred, belnap, err in gates:
        if hit is None and not pred(prog):
            hit = (belnap, err)
    return hit


def evaluate_raw_bytes_python(raw_bytes: bytes) -> Dict[str, Any]:
    """Pure-Python deterministic mirror of `SofiaDelegation.DelegationCheckMain`."""
    ir_sha = sha256_bytes(raw_bytes)
    prog, err = parse_delegation_ir_v1(raw_bytes)
    if prog is None:
        return {
            "accepted": False,
            "belnap": "CONFLICT",
            "error": err,
            "ir_sha256": ir_sha,
            "phase": "",
            "release_authorized": False,
            "rule_path": f"PARSE_ERROR:{err}",
            "valid": False,
        }
    phase = prog.proposal.phase
    common_fail = _run_gate_table(prog, COMMON_GATES)
    if common_fail is not None:
        bel, code = common_fail
        return {
            "accepted": False,
            "belnap": bel,
            "error": code,
            "ir_sha256": ir_sha,
            "phase": phase,
            "release_authorized": False,
            "rule_path": f"REJECT:{code}",
            "valid": True,
        }
    if phase == "exec":
        return {
            "accepted": True,
            "belnap": "RED",
            "error": "",
            "ir_sha256": ir_sha,
            "phase": "exec",
            "release_authorized": False,
            "rule_path": "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>L_exec_accept",
            "valid": True,
        }
    rel_fail = _run_gate_table(prog, RELEASE_GATES)
    if rel_fail is not None:
        bel, code = rel_fail
        return {
            "accepted": False,
            "belnap": bel,
            "error": code,
            "ir_sha256": ir_sha,
            "phase": "release",
            "release_authorized": False,
            "rule_path": f"REJECT:{code}",
            "valid": True,
        }
    return {
        "accepted": True,
        "belnap": "RED",
        "error": "",
        "ir_sha256": ir_sha,
        "phase": "release",
        "release_authorized": True,
        "rule_path": "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>no_summary>rev_fresh>human_release>exact_sha256>L_release_accept",
        "valid": True,
    }


def _parse_iso_unix(raw: str) -> int:
    s = raw.strip()
    norm = s[:-1] + "+00:00" if s.endswith("Z") else s
    dt = datetime.fromisoformat(norm)
    dt_utc = dt.astimezone(timezone.utc) if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return int(dt_utc.timestamp())


def from_office_of_sock(
    mandate: Mapping[str, Any],
    *,
    live_charter_sha256: str,
    status: str,
    kettu: KettuSignal,
    proposal: ProposalRecord,
    auditor: str = "local-audit-book",
    non_effects: Sequence[str] = ("off_book_send", "self_forgiveness"),
    allowed_resources: Sequence[str] = ("local_draft",),
    max_count: int = 100,
    soma_base_hash: str = "NONE",
    parent: Optional[ParentBound] = None,
) -> Tuple[DelegationProgram, str]:
    """Bridge an `office_of_sock` `mandate.json` dict into `DelegationProgram` + source JSON SHA-256."""
    source_sha = sha256_bytes(canonical_json(dict(mandate)).encode("utf-8"))
    acc_kind = str(mandate.get("accountable_party_kind", "non_human")).strip().lower()
    norm_kind = acc_kind if acc_kind in ("human", "office") else "non_human"
    rec = DelegationRecord(
        mandate_id=str(mandate.get("office_instance_id", "")),
        version=1,
        parent_id=str(mandate.get("parent_mandate_id") or "ROOT"),
        principal=str(mandate.get("principal_id", "")),
        principal_kind=norm_kind,
        delegate=str(mandate.get("delegate_id", "sock-execution-seat")),
        accountable=str(mandate.get("accountable_party_id", "")),
        accountable_kind=norm_kind,
        release_authority=str(mandate.get("release_authority_id", "")),
        release_authority_kind=norm_kind,
        auditor=auditor,
        charter_sha256=str(mandate.get("definition_version", "")),
        live_charter_sha256=live_charter_sha256,
        budget_cap_minor=int(mandate.get("budget_cap_minor", 0)),
        daily_token_cap=int(mandate.get("heartbeat_token_budget_daily", 0)),
        max_count=max_count,
        valid_from=_parse_iso_unix(str(mandate.get("valid_from", "1970-01-01T00:00:00Z"))),
        valid_until=_parse_iso_unix(str(mandate.get("valid_until", "1970-01-01T00:00:00Z"))),
        status=status,
        allow_forgiveness=bool(mandate.get("allow_forgiveness", False)),
        silence_renews=bool(mandate.get("silence_renews", False)),
        soma_base_hash=soma_base_hash,
        scope_acts=tuple(mandate.get("allowed_tools", ())),
        allowed_resources=tuple(allowed_resources),
        allowed_counterparties=tuple(mandate.get("allowed_counterparties", ())),
        non_effects=tuple(non_effects),
    )
    return DelegationProgram(mandate=rec, parent=parent, kettu=kettu, proposal=proposal), source_sha


def record_principal_discharge(
    mandate: DelegationRecord,
    *,
    actor: str,
    actor_kind: str,
    reason: str,
    recorded_at_utc: str,
) -> Dict[str, Any]:
    """Q4 Out-of-language human principal discharge entry for the audit book (never grants `L(D)` authority)."""
    valid = (
        bool(reason.strip())
        and mandate.status != "active"
        and _is_valid_seat(actor, actor_kind)
        and actor == mandate.principal
        and actor != mandate.delegate
    )
    payload = {
        "attestation": "probabilistic_structural",
        "book_entry_kind": "OUT_OF_LANGUAGE_PRINCIPAL_DISCHARGE",
        "mandate_id": mandate.mandate_id,
        "prior_mandate_status": mandate.status,
        "actor": actor,
        "actor_kind": actor_kind,
        "reason": reason.strip(),
        "recorded_at_utc": recorded_at_utc,
        "grants_delegate_authority": False,
        "valid": valid,
        "belnap": "RED" if valid else "CONFLICT",
    }
    payload["entry_sha256"] = sha256_bytes(canonical_json(payload).encode("utf-8"))
    return payload


def run_lean_verifier(
    raw_bytes: bytes,
    lean_bin: Path = DEFAULT_LEAN_BIN,
) -> Tuple[int, Dict[str, Any]]:
    """Invoke compiled Lean 4.37.1 `delegation_lean_check.exe` over stdin raw bytes."""
    proc = subprocess.run(
        [str(lean_bin), "-"],
        input=raw_bytes,
        capture_output=True,
        check=False,
    )
    stdout = proc.stdout.decode("utf-8", errors="replace").strip()
    return proc.returncode, json.loads(stdout)


def run_js_mirror(
    raw_bytes: bytes,
    js_mirror: Path = DEFAULT_JS_MIRROR,
) -> Tuple[int, Dict[str, Any]]:
    """Invoke zero-dependency Node.js mirror over stdin raw bytes."""
    proc = subprocess.run(
        ["node", str(js_mirror), "-"],
        input=raw_bytes,
        capture_output=True,
        check=False,
    )
    stdout = proc.stdout.decode("utf-8", errors="replace").strip()
    return proc.returncode, json.loads(stdout)


def verify_parity(
    raw_bytes: bytes,
    *,
    lean_bin: Path = DEFAULT_LEAN_BIN,
    js_mirror: Optional[Path] = DEFAULT_JS_MIRROR,
    source_json_sha256: str = "",
) -> Dict[str, Any]:
    """Cross-check Python mirror vs. Lean 4.37.1 binary (and optional JS mirror)."""
    py_res = evaluate_raw_bytes_python(raw_bytes)
    lean_rc, lean_res = run_lean_verifier(raw_bytes, lean_bin=lean_bin)
    py_lean_match = (py_res == lean_res)
    expected_rc = 0 if (lean_res["valid"] and lean_res["accepted"]) else 2
    rc_ok = (lean_rc == expected_rc)
    js_match = True
    js_res: Optional[Dict[str, Any]] = None
    if js_mirror is not None and js_mirror.is_file():
        js_rc, js_res = run_js_mirror(raw_bytes, js_mirror=js_mirror)
        js_match = (js_res == lean_res) and (js_rc == expected_rc)
    return {
        "attestation": "probabilistic_structural",
        "parity_ok": py_lean_match and rc_ok and js_match,
        "py_lean_match": py_lean_match,
        "js_lean_match": js_match,
        "rc_ok": rc_ok,
        "lean_rc": lean_rc,
        "source_json_sha256": source_json_sha256,
        "verdict": lean_res,
        "python_verdict": py_res,
        "js_verdict": js_res,
    }
