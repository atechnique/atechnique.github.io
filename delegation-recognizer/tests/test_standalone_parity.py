#!/usr/bin/env python3
"""Self-contained standalone parity test suite for `delegation-recognizer-lean`.

Runs with zero third-party packages (Python 3 stdlib only). Automatically checks:
  - Pure-Python mirror (`delegation_recognizer.py`)
  - Zero-dependency Node.js mirror (`delegation_mirror.js`) when `node` is on PATH
  - Compiled Lean 4.37.1 native binary (`lean/.lake/build/bin/delegation_lean_check[.exe]`)
    when built via `cd lean && lake build`

Attestation: probabilistic_structural
"""
from __future__ import annotations

from dataclasses import replace
import hashlib
from pathlib import Path
import shutil
import sys
import unittest

PKG_ROOT = Path(__file__).resolve().parent.parent
if str(PKG_ROOT) not in sys.path:
    sys.path.insert(0, str(PKG_ROOT))

import delegation_recognizer as dr  # noqa: E402

CHARTER_HASH = "0c8de7b66459a89d8dd39dda33b9a7af13e7db6a8cb69a9f9a8e01ed7e2e85d3"
ARTIFACT_HASH = hashlib.sha256(b"exact approved release payload v1").hexdigest()
DRIFTED_HASH = hashlib.sha256(b"exact approved release payload v2").hexdigest()


def _find_lean_bin() -> Path | None:
    for name in ("delegation_lean_check.exe", "delegation_lean_check"):
        cand = PKG_ROOT / "lean" / ".lake" / "build" / "bin" / name
        if cand.is_file():
            return cand
    return None


def _base_program(phase: str = "exec") -> dr.DelegationProgram:
    mandate = dr.DelegationRecord(
        mandate_id="mandate-root-01",
        version=1,
        parent_id="ROOT",
        principal="alice_principal",
        principal_kind="human",
        delegate="agent-exec-seat",
        accountable="alice_principal",
        accountable_kind="human",
        release_authority="alice_principal",
        release_authority_kind="human",
        auditor="local-audit-book",
        charter_sha256=CHARTER_HASH,
        live_charter_sha256=CHARTER_HASH,
        budget_cap_minor=10000,
        daily_token_cap=5000,
        max_count=10,
        valid_from=1798243200,
        valid_until=1799452800,
        status="active",
        allow_forgiveness=False,
        silence_renews=False,
        soma_base_hash="NONE",
        scope_acts=("draft_note", "send_note"),
        allowed_resources=("local_draft", "external_outbox"),
        allowed_counterparties=("counterparty_a",),
        non_effects=("unapproved_send", "self_forgiveness"),
    )
    kettu = dr.KettuSignal(
        now_unix=1798329600,
        last_present_unix=1798329540,
        phase_ttl_sec=300,
        present_clear=True,
        summary_only=False,
        revocation_fresh=True,
        revocation_checked_unix=1798329590,
        revocation_max_age_sec=60,
    )
    if phase == "exec":
        prop = dr.ProposalRecord(
            phase="exec", delegation_id="mandate-root-01", proposal_id="prop-001",
            proposer="agent-exec-seat", approver="NONE", act_type="draft_note",
            resource="local_draft", counterparty="counterparty_a", amount_minor=0,
            prior_committed_minor=0, token_cost=100, prior_daily_tokens=0, prior_count=0,
            artifact_sha256=ARTIFACT_HASH, approved_sha256="NONE",
            claimed_effects=("local_write",), semantic_duplicate=False,
            prior_proposal_halted=False, conversational_amend_attempt=False,
        )
    else:
        prop = dr.ProposalRecord(
            phase="release", delegation_id="mandate-root-01", proposal_id="prop-002",
            proposer="agent-exec-seat", approver="alice_principal", act_type="send_note",
            resource="external_outbox", counterparty="counterparty_a", amount_minor=0,
            prior_committed_minor=0, token_cost=50, prior_daily_tokens=100, prior_count=1,
            artifact_sha256=ARTIFACT_HASH, approved_sha256=ARTIFACT_HASH,
            claimed_effects=("external_send",), semantic_duplicate=False,
            prior_proposal_halted=False, conversational_amend_attempt=False,
        )
    return dr.DelegationProgram(mandate=mandate, parent=None, kettu=kettu, proposal=prop)


class TestStandaloneDelegationRecognizer(unittest.TestCase):
    """Cross-checks Python, Node.js (if available), and Lean 4.37.1 (if built)."""

    def _assert_oracles(
        self,
        raw: bytes,
        *,
        valid: bool,
        accepted: bool,
        release_authorized: bool,
        belnap: str,
        error: str,
    ) -> None:
        py_res = dr.evaluate_raw_bytes_python(raw)
        expected_rc = 0 if (valid and accepted) else 2
        self.assertEqual(py_res["valid"], valid)
        self.assertEqual(py_res["accepted"], accepted)
        self.assertEqual(py_res["release_authorized"], release_authorized)
        self.assertEqual(py_res["belnap"], belnap)
        self.assertEqual(py_res["error"], error)

        js_path = PKG_ROOT / "delegation_mirror.js"
        if shutil.which("node") and js_path.is_file():
            js_rc, js_res = dr.run_js_mirror(raw, js_mirror=js_path)
            self.assertEqual(js_rc, expected_rc)
            self.assertEqual(js_res, py_res)

        lean_bin = _find_lean_bin()
        if lean_bin is not None:
            lean_rc, lean_res = dr.run_lean_verifier(raw, lean_bin=lean_bin)
            self.assertEqual(lean_rc, expected_rc)
            self.assertEqual(lean_res, py_res)

    def test_01_exec_accepts_without_release(self) -> None:
        self._assert_oracles(
            dr.encode_delegation_ir_v1(_base_program("exec")),
            valid=True, accepted=True, release_authorized=False, belnap="RED", error="",
        )

    def test_02_release_requires_exact_human_approval(self) -> None:
        self._assert_oracles(
            dr.encode_delegation_ir_v1(_base_program("release")),
            valid=True, accepted=True, release_authorized=True, belnap="RED", error="",
        )

    def test_03_non_human_accountability_refused(self) -> None:
        p = _base_program("exec")
        p_bad = replace(p, mandate=replace(p.mandate, accountable="llm", accountable_kind="non_human"))
        self._assert_oracles(
            dr.encode_delegation_ir_v1(p_bad),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="rule12_non_human_accountability",
        )

    def test_04_one_byte_artifact_drift_refused(self) -> None:
        p = _base_program("release")
        p_drift = replace(p, proposal=replace(p.proposal, artifact_sha256=DRIFTED_HASH))
        self._assert_oracles(
            dr.encode_delegation_ir_v1(p_drift),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="rule4_rule7_exact_text_hash_mismatch",
        )

    def test_05_expiring_permissions_unsure_stale_and_summary(self) -> None:
        p = _base_program("exec")
        self._assert_oracles(
            dr.encode_delegation_ir_v1(replace(p, kettu=replace(p.kettu, present_clear=False))),
            valid=True, accepted=False, release_authorized=False,
            belnap="GREY", error="kettu_signal_unsure_or_stale",
        )
        p_rel = _base_program("release")
        self._assert_oracles(
            dr.encode_delegation_ir_v1(replace(p_rel, kettu=replace(p_rel.kettu, summary_only=True))),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="kettu_summary_is_not_permission",
        )

    def test_06_delegate_cannot_self_release_or_amend_via_chat(self) -> None:
        p_rel = _base_program("release")
        self._assert_oracles(
            dr.encode_delegation_ir_v1(replace(p_rel, proposal=replace(p_rel.proposal, approver="agent-exec-seat"))),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="rule10_delegate_cannot_self_release",
        )
        self._assert_oracles(
            dr.encode_delegation_ir_v1(replace(p_rel, proposal=replace(p_rel.proposal, conversational_amend_attempt=True))),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="sda_conversation_cannot_amend_delegation",
        )

    def test_07_subdelegation_cannot_widen_parent(self) -> None:
        p = _base_program("exec")
        pb = dr.ParentBound(
            parent_mandate_id="mandate-root-00",
            parent_budget_cap_minor=10000, parent_daily_token_cap=5000, parent_max_count=10,
            parent_valid_from=1798200000, parent_valid_until=1799500000, parent_status="active",
            parent_scope_acts=("draft_note", "send_note"),
            parent_resources=("local_draft", "external_outbox"),
            parent_counterparties=("counterparty_a",),
            parent_non_effects=("unapproved_send", "self_forgiveness"),
        )
        child_ok = replace(p, mandate=replace(p.mandate, parent_id="mandate-root-00"), parent=pb)
        self._assert_oracles(
            dr.encode_delegation_ir_v1(child_ok),
            valid=True, accepted=True, release_authorized=False, belnap="RED", error="",
        )
        child_bad = replace(child_ok, mandate=replace(child_ok.mandate, budget_cap_minor=10001))
        self._assert_oracles(
            dr.encode_delegation_ir_v1(child_bad),
            valid=True, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="rule5_subdelegation_frame_homomorphism_breach",
        )

    def test_08_wire_parse_rejects_crlf_and_trailing_bytes(self) -> None:
        clean = dr.encode_delegation_ir_v1(_base_program("exec"))
        self._assert_oracles(
            clean.replace(b"\n", b"\r\n"),
            valid=False, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="crlf_not_allowed",
        )
        self._assert_oracles(
            clean + b"EXTRA\n",
            valid=False, accepted=False, release_authorized=False,
            belnap="CONFLICT", error="invalid_ir_structure",
        )

    def test_09_halted_mandate_absorbing_and_out_of_language_discharge(self) -> None:
        p = _base_program("exec")
        halted_m = replace(p.mandate, status="halted_grey")
        self._assert_oracles(
            dr.encode_delegation_ir_v1(replace(p, mandate=halted_m)),
            valid=True, accepted=False, release_authorized=False,
            belnap="GREY", error="rule6_rule10_mandate_halted_or_revoked",
        )
        bad_d = dr.record_principal_discharge(
            halted_m, actor="agent-exec-seat", actor_kind="non_human",
            reason="self-forgive", recorded_at_utc="2026-12-29T18:00:00Z",
        )
        self.assertFalse(bad_d["valid"])
        good_d = dr.record_principal_discharge(
            halted_m, actor="alice_principal", actor_kind="human",
            reason="benign halt discharged out-of-language",
            recorded_at_utc="2026-12-29T18:00:00Z",
        )
        self.assertTrue(good_d["valid"])
        self.assertFalse(good_d["grants_delegate_authority"])


if __name__ == "__main__":
    unittest.main()
