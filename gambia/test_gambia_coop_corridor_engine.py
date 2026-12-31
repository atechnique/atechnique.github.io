#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""Tests for Farato–Brikama Co-op, Corridor & Non-Custodial 11D v2 Print Hub Pledge Book."""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gambia_coop_corridor_engine as eng  # noqa: E402

SAMPLE_HASH_A = hashlib.sha256(b"PROFORMA-001.jpg").hexdigest()
SAMPLE_HASH_B = hashlib.sha256(b"PROFORMA-002-TAMPERED.jpg").hexdigest()
SAMPLE_RAIL_HASH = hashlib.sha256(b"WAVE-TX-20270105-001").hexdigest()
TEST_NOW_UNIX = 1798761600  # 2027-01-01T00:00:00Z


# ---------------------------------------------------------------------------
# 1. Backwards Compatibility Tests (Tabs 1-3)
# ---------------------------------------------------------------------------
def test_backwards_compat_classify_and_audit_coop():
    demo = eng.build_demo_report()
    assert demo["dossier"] == "013-gambia-kombo-coop"
    led = demo["coop_ledger_audit"]
    assert led["cleared_true_gmd"] == 57_000.0
    assert led["unknown_hold_gmd"] == 28_000.0
    assert led["false_blocked_gmd"] == 25_000.0
    assert led["contradictory_conflict_gmd"] == 15_000.0
    assert len(led["cleared_sha256"]) == 64

    cor = demo["corridor_fx_audit"]
    assert cor["margin_bleed_alarm"] is True
    assert cor["first_alarm_trip"] == "Wk3-BadChanger-Seleti"

    cmp = demo["compound_sanctuary_audit"]
    assert cmp["compound_sanctuary_b_star_gmd"] >= 0
    assert 0.0 <= cmp["p_compound_shortfall_6m"] <= 1.0

    ph = demo["print_hub_11d_audit"]
    assert ph["schema"] == "sweetbrier.gambia.printhub.11d.v2"
    assert ph["non_custodial_mode"] == "VIRTUAL_PLEDGE_AND_RECEIPT_BOOK_ONLY"
    assert ph["pledge_held_bututs"] == 250_000
    assert ph["pledge_held_gmd"] == 2_500.0


def test_backwards_compat_belnap_edge_cases():
    seen = set()
    ok = eng.classify_entry_belnap(
        {
            "receipt_id": "R-1",
            "party_code": "P-1",
            "contract_mode": "osusu_share",
            "amount_gmd": 1000.0,
            "budget_cap_gmd": 1500.0,
            "riba_apr_pct": 0.0,
            "invoice_verified": True,
        },
        seen_receipt_ids=seen,
    )
    assert ok["belnap"] == "TRUE"
    assert ok["cleared"] is True

    dup = eng.classify_entry_belnap(
        {
            "receipt_id": "R-1",
            "party_code": "P-1",
            "amount_gmd": 1000.0,
            "budget_cap_gmd": 1500.0,
            "invoice_verified": True,
        },
        seen_receipt_ids=seen,
    )
    assert dup["belnap"] == "CONTRADICTORY"


# ---------------------------------------------------------------------------
# 2. Cycle Detection (beta_1)
# ---------------------------------------------------------------------------
def test_detect_cycle_beta1_dag_and_cycles():
    assert eng.detect_cycle_beta1([]) == 0
    assert eng.detect_cycle_beta1([("TEF", "SUP-A"), ("TEF", "SUP-B"), ("SUP-A", "SUB-C")]) == 0
    assert eng.detect_cycle_beta1([("SUP-A", "SUP-A")]) >= 1
    assert eng.detect_cycle_beta1([("A", "B"), ("B", "A")]) >= 1
    assert eng.detect_cycle_beta1([("A", "B"), ("B", "C"), ("C", "A")]) >= 1


# ---------------------------------------------------------------------------
# 3. Helper to build a valid v2 releasable milestone
# ---------------------------------------------------------------------------
def _make_milestone(**overrides):
    base = {
        "milestone_id": "S1-TEST",
        "title": "Test Equipment",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "KAIRABA-SUP-01",
        "amount_bututs": 2_500_000,
        "cap_bututs": 3_000_000,
        "riba_apr_pct": 0.0,
        "state": "SETTLED",
        "phase": "release",
        "invoice_verified": True,
        "witness_released": True,
        "proof_ref": "PROFORMA-001.jpg",
        "artifact_sha256": SAMPLE_HASH_A,
        "approved_sha256": SAMPLE_HASH_A,
        "present_clear": True,
        "summary_only": False,
        "valid_until_unix": eng.DEFAULT_VALID_UNTIL_UNIX,
        "approver_seat": "COOP-WITNESS",
        "claimed_effects": [],
        "conversational_amend_attempt": False,
        "external_rail_ref_sha256": SAMPLE_RAIL_HASH,
        "is_placeholder": False,
        "delegation": {
            "decision": "FOUNDER-LEAD",
            "execution": "SHOP-OPERATOR",
            "release": "COOP-WITNESS",
            "accountability": "FOUNDER-LEAD",
            "record_custody": "LOCAL-OFFLINE-BOOK",
        },
        "forgiven_by": None,
        "forgiveness_reason": "",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# 4. 11D v2 Non-Custodial, Integer Bututs & DELEGATION_IR_V1 / Kettu Invariants
# ---------------------------------------------------------------------------
def test_zero_skim_violation_exact_bututs():
    m = _make_milestone()
    res = eng.audit_11d_print_hub_pool([m], admin_skim_bututs=50_000, now_unix=TEST_NOW_UNIX)
    assert res["zero_skim_ok"] is False
    assert "ZERO_SKIM_VIOLATION" in res["errors"]

    res_one_butut = eng.audit_11d_print_hub_pool([m], admin_skim_bututs=1, now_unix=TEST_NOW_UNIX)
    assert res_one_butut["zero_skim_ok"] is False
    assert "ZERO_SKIM_VIOLATION" in res_one_butut["errors"]

    res_float_cent = eng.audit_11d_print_hub_pool([m], admin_skim_gmd=0.01, now_unix=TEST_NOW_UNIX)
    assert res_float_cent["zero_skim_ok"] is False
    assert res_float_cent["admin_skim_bututs"] == 1


def test_duplicate_milestone_id_quarantined():
    m1 = _make_milestone(milestone_id="M-DUP", amount_bututs=1_000_000, cap_bututs=1_500_000)
    m2 = _make_milestone(milestone_id="M-DUP", amount_bututs=1_000_000, cap_bututs=1_500_000)
    res = eng.audit_11d_print_hub_pool([m1, m2], now_unix=TEST_NOW_UNIX)
    assert res["settled_bututs"] == 1_000_000
    assert res["settled_gmd"] == 10_000.0
    assert res["contradictory_count"] == 1
    assert res["evaluated_milestones"][1]["effective_state"] == "CONTRADICTORY"


@pytest.mark.parametrize(
    "bad_delegation",
    [
        {"decision": "F", "execution": "E", "release": "R", "accountability": "F"},  # missing record_custody
        {"decision": "F", "execution": "E", "release": "R", "accountability": "F", "custody": "C"},  # legacy custody rejected
        {"decision": "F", "execution": "E", "release": "R", "accountability": "", "record_custody": "C"},
        {"decision": "F", "execution": "E", "release": "R", "accountability": "AI", "record_custody": "C"},
        {"decision": "F", "execution": "E", "release": "R", "accountability": "llm-agent", "record_custody": "C"},
        {"decision": "Vivian", "execution": "E", "release": "R", "accountability": "F", "record_custody": "C"},
        {"decision": "F", "execution": "E", "release": "Sofia", "accountability": "F", "record_custody": "C"},
        {"decision": "F", "execution": "E", "release": "R", "accountability": "Vivian-Duguay", "record_custody": "C"},
    ],
)
def test_delegation_5_seats_record_custody_and_anti_outsider_guard(bad_delegation):
    m = _make_milestone(delegation=bad_delegation, state="SETTLED")
    res = eng.audit_11d_print_hub_pool([m], now_unix=TEST_NOW_UNIX)
    assert res["settled_bututs"] == 0
    assert res["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert any(
        ("DELEGATION" in f or "ACCOUNTABILITY" in f or "OUTSIDER_OR_AI" in f)
        for f in res["evaluated_milestones"][0]["flags"]
    )


def test_non_effects_breach_blocks_constructive_custody():
    for forbidden in ("hold_funds", "forward_funds", "hold_payment_creds", "unilateral_fund_freeze", "self_release", "off_book_amend"):
        m = _make_milestone(milestone_id=f"M-{forbidden}", claimed_effects=[forbidden])
        res = eng.audit_11d_print_hub_pool([m], now_unix=TEST_NOW_UNIX)
        row = res["evaluated_milestones"][0]
        assert row["effective_state"] == "BLOCKED"
        assert f"NON_EFFECT_BREACH:{forbidden}" in row["flags"]


def test_exec_cannot_settle_and_self_release_blocked():
    m_exec = _make_milestone(milestone_id="M-EXEC", phase="exec", state="SETTLED")
    r_exec = eng.audit_11d_print_hub_pool([m_exec], now_unix=TEST_NOW_UNIX)
    assert r_exec["settled_bututs"] == 0
    assert r_exec["evaluated_milestones"][0]["effective_state"] == "PLEDGE_HELD_BY_SENDER"
    assert "EXEC_CANNOT_SETTLE" in r_exec["evaluated_milestones"][0]["flags"]

    m_self = _make_milestone(milestone_id="M-SELFREL", phase="release", approver_seat="SHOP-OPERATOR")
    r_self = eng.audit_11d_print_hub_pool([m_self], now_unix=TEST_NOW_UNIX)
    assert r_self["settled_bututs"] == 0
    assert r_self["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "SELF_RELEASE_BLOCKED" in r_self["evaluated_milestones"][0]["flags"]


def test_kettu_unsure_summary_lease_and_sda_amend():
    # Kettu unsure = no -> holds in PLEDGE_HELD_BY_SENDER
    m_unsure = _make_milestone(milestone_id="M-UNSURE", present_clear=False)
    # Kettu summary != permission -> BLOCKED
    m_summary = _make_milestone(milestone_id="M-SUMMARY", summary_only=True)
    # Kettu silence_renews = false -> expired lease holds in PLEDGE_HELD_BY_SENDER
    m_expired = _make_milestone(milestone_id="M-EXPIRED", valid_until_unix=TEST_NOW_UNIX - 1)
    # Cisneros SDA conversational amend -> BLOCKED
    m_sda = _make_milestone(milestone_id="M-SDA", conversational_amend_attempt=True)

    res = eng.audit_11d_print_hub_pool([m_unsure, m_summary, m_expired, m_sda], now_unix=TEST_NOW_UNIX)
    rows = res["evaluated_milestones"]
    assert res["settled_bututs"] == 0
    assert rows[0]["effective_state"] == "PLEDGE_HELD_BY_SENDER"
    assert "KETTU_UNSURE_NO" in rows[0]["flags"]
    assert rows[1]["effective_state"] == "BLOCKED"
    assert "KETTU_SUMMARY_NOT_PERMISSION" in rows[1]["flags"]
    assert rows[2]["effective_state"] == "PLEDGE_HELD_BY_SENDER"
    assert "KETTU_LEASE_EXPIRED" in rows[2]["flags"]
    assert rows[3]["effective_state"] == "BLOCKED"
    assert "SDA_CONVERSATIONAL_AMEND_BLOCKED" in rows[3]["flags"]


def test_artifact_hash_drift_and_raw_pii_rail_ref_rejected():
    m_drift = _make_milestone(milestone_id="M-DRIFT", artifact_sha256=SAMPLE_HASH_A, approved_sha256=SAMPLE_HASH_B)
    m_raw_phone = _make_milestone(milestone_id="M-PII", external_rail_ref_sha256="+220-700-1234")
    res = eng.audit_11d_print_hub_pool([m_drift, m_raw_phone], now_unix=TEST_NOW_UNIX)
    assert res["settled_bututs"] == 0
    assert res["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "ARTIFACT_HASH_MISMATCH" in res["evaluated_milestones"][0]["flags"]
    assert res["evaluated_milestones"][1]["effective_state"] == "BLOCKED"
    assert "INVALID_EXTERNAL_RAIL_REF_HASH" in res["evaluated_milestones"][1]["flags"]


def test_riba_cap_and_non_positive_blocked():
    m_riba = _make_milestone(milestone_id="M-RIBA", riba_apr_pct=18.0)
    m_cap = _make_milestone(milestone_id="M-CAP", amount_bututs=4_000_000, cap_bututs=3_000_000)
    m_neg = _make_milestone(milestone_id="M-NEG", amount_bututs=-50_000)
    m_nan = _make_milestone(milestone_id="M-NAN", amount_bututs=None, amount_gmd=math.nan)
    res = eng.audit_11d_print_hub_pool([m_riba, m_cap, m_neg, m_nan], now_unix=TEST_NOW_UNIX)
    assert res["settled_bututs"] == 0
    for row in res["evaluated_milestones"]:
        assert row["effective_state"] == "BLOCKED"


def test_invoice_and_witness_release_gate_clamps_to_pledge_held():
    m_no_inv = _make_milestone(milestone_id="M-NOINV", invoice_verified=False)
    m_no_wit = _make_milestone(milestone_id="M-NOWIT", witness_released=False)
    m_no_ref = _make_milestone(milestone_id="M-NOREF", proof_ref="   ")
    res = eng.audit_11d_print_hub_pool([m_no_inv, m_no_wit, m_no_ref], now_unix=TEST_NOW_UNIX)
    assert res["settled_bututs"] == 0
    assert res["pledge_held_bututs"] == 7_500_000
    assert res["pledge_held_gmd"] == 75_000.0
    for row in res["evaluated_milestones"]:
        assert row["effective_state"] == "PLEDGE_HELD_BY_SENDER"
        assert "HOLD_MISSING_PROOF" in row["flags"]


def test_stage2_expansion_gate_locks_until_bstar_and_stage1_settled():
    s1 = _make_milestone(milestone_id="S1-A", stage=1, state="PLEDGE_HELD_BY_SENDER", invoice_verified=False)
    s2 = _make_milestone(milestone_id="S2-BAN", stage=2, state="SETTLED")

    r1 = eng.audit_11d_print_hub_pool([s1, s2], b_star_sheltered=True, now_unix=TEST_NOW_UNIX)
    assert r1["stage2_unlocked"] is False
    assert r1["evaluated_milestones"][1]["effective_state"] == "PLEDGE_HELD_BY_SENDER"
    assert "STAGE2_LOCKED" in r1["evaluated_milestones"][1]["flags"]

    s1_done = _make_milestone(milestone_id="S1-A", stage=1, state="SETTLED")
    r2 = eng.audit_11d_print_hub_pool([s1_done, s2], b_star_sheltered=False, now_unix=TEST_NOW_UNIX)
    assert r2["stage2_unlocked"] is False
    assert "STAGE2_LOCKED" in r2["evaluated_milestones"][1]["flags"]

    r3 = eng.audit_11d_print_hub_pool([s1_done, s2], b_star_sheltered=True, now_unix=TEST_NOW_UNIX)
    assert r3["stage2_unlocked"] is True
    assert r3["evaluated_milestones"][1]["effective_state"] == "SETTLED"
    assert r3["settled_bututs"] == 5_000_000
    assert r3["settled_gmd"] == 50_000.0


def test_forgiveness_q4_discharge_blocks_self_forgive_and_emits_record():
    m_self = _make_milestone(
        milestone_id="M-SELF",
        state="FORGIVEN",
        forgiven_by="SHOP-OPERATOR",
        forgiveness_reason="Supplier cancelled order",
    )
    m_noreason = _make_milestone(
        milestone_id="M-NOREASON",
        state="FORGIVEN",
        forgiven_by="FOUNDER-LEAD",
        forgiveness_reason="  ",
    )
    res_bad = eng.audit_11d_print_hub_pool([m_self, m_noreason], b_star_sheltered=True, now_unix=TEST_NOW_UNIX)
    assert res_bad["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "SELF_FORGIVENESS_BLOCKED" in res_bad["evaluated_milestones"][0]["flags"]
    assert res_bad["evaluated_milestones"][1]["effective_state"] == "BLOCKED"
    assert "FORGIVENESS_REASON_MISSING" in res_bad["evaluated_milestones"][1]["flags"]
    assert res_bad["stage2_unlocked"] is False

    m_ok = _make_milestone(
        milestone_id="M-FORG-OK",
        stage=1,
        amount_bututs=1_500_000,
        state="FORGIVEN",
        forgiven_by="COOP-WITNESS",
        forgiveness_reason="Supplier out of stock; pledge released back to sender",
    )
    m_re_settle = _make_milestone(
        milestone_id="M-FORG-OK",
        stage=1,
        amount_bututs=1_500_000,
        state="SETTLED",
    )
    s2 = _make_milestone(milestone_id="S2-OK", stage=2, amount_bututs=2_000_000, state="SETTLED")

    res = eng.audit_11d_print_hub_pool([m_ok, m_re_settle, s2], b_star_sheltered=True, now_unix=TEST_NOW_UNIX)
    by_idx = res["evaluated_milestones"]
    assert by_idx[0]["effective_state"] == "FORGIVEN"
    dr = by_idx[0]["discharge_record"]
    assert dr is not None
    assert dr["book_entry_kind"] == "OUT_OF_LANGUAGE_PRINCIPAL_DISCHARGE"
    assert dr["grants_delegate_authority"] is False
    assert dr["actor"] == "COOP-WITNESS"
    assert len(dr["entry_sha256"]) == 64

    assert by_idx[1]["effective_state"] == "CONTRADICTORY"
    assert res["forgiven_bututs"] == 1_500_000
    assert res["stage2_unlocked"] is True
    assert by_idx[2]["effective_state"] == "SETTLED"


def test_circular_flow_beta1_blocked():
    m_self_deal = _make_milestone(
        milestone_id="M-LOOP1",
        funding_source="ENTITY-X",
        supplier_code="ENTITY-X",
    )
    r1 = eng.audit_11d_print_hub_pool([m_self_deal], now_unix=TEST_NOW_UNIX)
    assert r1["cycle_beta1"] >= 1
    assert r1["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "CIRCULAR_FLOW_BLOCKED" in r1["evaluated_milestones"][0]["flags"]

    m_a = _make_milestone(milestone_id="M-A", funding_source="FUND-A", supplier_code="SUP-B")
    m_b = _make_milestone(milestone_id="M-B", funding_source="SUP-B", supplier_code="FUND-A")
    r2 = eng.audit_11d_print_hub_pool([m_a, m_b], now_unix=TEST_NOW_UNIX)
    assert r2["cycle_beta1"] >= 1
    assert r2["settled_bututs"] == 0
    assert any("CIRCULAR_FLOW_BLOCKED" in row["flags"] for row in r2["evaluated_milestones"])


def test_ring_fenced_pool_conservation_and_over_budget():
    m1 = _make_milestone(milestone_id="M1", amount_bututs=6_000_000, cap_bututs=6_500_000, state="SETTLED")
    m2 = _make_milestone(milestone_id="M2", amount_bututs=5_000_000, cap_bututs=5_500_000, state="PLEDGE_HELD_BY_SENDER", invoice_verified=False)
    m3 = _make_milestone(milestone_id="M3", amount_bututs=1_000_000, cap_bututs=1_500_000, state="PLEDGED", invoice_verified=False, witness_released=False)

    res = eng.audit_11d_print_hub_pool(
        [m1, m2, m3],
        pool_budget_bututs=10_000_000,
        b_star_gmd=50_000.0,
        safe_float_gmd=95_000.0,
        now_unix=TEST_NOW_UNIX,
    )
    assert res["pool_budget_bututs"] == 10_000_000
    assert res["settled_bututs"] == 6_000_000
    assert res["pledge_held_bututs"] == 5_000_000
    assert res["pledged_bututs"] == 1_000_000
    assert res["over_pool_budget"] is True
    assert res["commingling_blocked"] is True
    assert res["definition_version_sha256"] == eng.DEFINITION_VERSION_SHA256
    assert len(res["pool_sha256"]) == 64

    res_det = eng.audit_11d_print_hub_pool(
        [m1, m2, m3],
        pool_budget_bututs=10_000_000,
        b_star_gmd=50_000.0,
        safe_float_gmd=95_000.0,
        now_unix=TEST_NOW_UNIX,
    )
    assert res_det["pool_sha256"] == res["pool_sha256"]


# ---------------------------------------------------------------------------
# 5. Grant Controls Pack Generator (Non-Custodial v2)
# ---------------------------------------------------------------------------
def test_build_grant_controls_pack_placeholder_and_real_modes():
    b_audit = eng.solve_compound_sanctuary_buffer()
    p_audit = eng.audit_11d_print_hub_pool(
        eng.DEFAULT_PRINT_HUB_MILESTONES,
        b_star_sheltered=b_audit["is_compound_sheltered"],
        now_unix=TEST_NOW_UNIX,
    )

    pack_ph = eng.build_grant_controls_pack(
        shop_name="Farato-Brikama Community Print Hub",
        location="Farato & Brikama, West Coast Region, The Gambia",
        b_star_audit=b_audit,
        pool_audit=p_audit,
        fx_usd=72.0,
        has_real_quotes=False,
    )
    assert pack_ph["has_real_quotes"] is False
    for key in ("tef_connect_2027", "widu_africa_gyin", "moherst_sie", "milestone_0_whatsapp_script"):
        assert isinstance(pack_ph[key], str) and len(pack_ph[key]) > 80
    assert "SAMPLE PLACEHOLDER" in pack_ph["tef_connect_2027"]
    assert "0.00%" in pack_ph["tef_connect_2027"]
    assert "Non-Custodial" in pack_ph["tef_connect_2027"]
    assert "Record Custody" in pack_ph["tef_connect_2027"]
    assert "PLEDGE_HELD_BY_SENDER" in pack_ph["widu_africa_gyin"]
    assert "ESCROWED" not in pack_ph["widu_africa_gyin"]
    assert p_audit["pool_sha256"][:16] in pack_ph["tef_connect_2027"]
    assert f"D{b_audit['compound_sanctuary_b_star_gmd']:,}" in pack_ph["tef_connect_2027"]

    pack_real = eng.build_grant_controls_pack(
        shop_name="Farato-Brikama Community Print Hub",
        location="Farato & Brikama, West Coast Region, The Gambia",
        b_star_audit=b_audit,
        pool_audit=p_audit,
        fx_usd=72.0,
        has_real_quotes=True,
    )
    assert pack_real["has_real_quotes"] is True
    assert "SAMPLE PLACEHOLDER" not in pack_real["tef_connect_2027"]
    assert "SAMPLE PLACEHOLDER" not in pack_real["widu_africa_gyin"]
    assert "SAMPLE PLACEHOLDER" not in pack_real["moherst_sie"]


# ---------------------------------------------------------------------------
# 6. HTML Strict CSP, Zero Inline Handlers & Bit-Exact Python <-> JS Parity
# ---------------------------------------------------------------------------
def test_html_csp_and_python_js_bit_exact_parity():
    html_path = HERE / "index.html"
    html_text = html_path.read_text(encoding="utf-8")

    # Strict CSP & offline invariants
    assert "default-src 'none'" in html_text
    assert not re.search(r"\bonclick\s*=", html_text, flags=re.IGNORECASE)
    assert eng.DEFINITION_VERSION_SHA256 in html_text

    # Extract exact JS core block from shipped index.html and verify via Node.js
    m = re.search(
        r"/\*\s*__GAMBIA_V2_CORE_START__\s*\*/(.*?)/\*\s*__GAMBIA_V2_CORE_END__\s*\*/",
        html_text,
        flags=re.DOTALL,
    )
    assert m is not None, "Missing __GAMBIA_V2_CORE_START__/__GAMBIA_V2_CORE_END__ markers in index.html"
    js_core = m.group(1)

    node_bin = shutil.which("node")
    if not node_bin:
        pytest.skip("node not installed")

    mixed_batch = [
        _make_milestone(milestone_id="M-OK-1", stage=1, amount_bututs=2_500_000, cap_bututs=3_000_000),
        _make_milestone(milestone_id="M-EXEC-HOLD", stage=1, phase="exec", state="SETTLED"),
        _make_milestone(milestone_id="M-KETTU-UNSURE", stage=1, present_clear=False),
        _make_milestone(milestone_id="M-KETTU-SUMMARY", stage=1, summary_only=True),
        _make_milestone(milestone_id="M-FORG", stage=1, state="FORGIVEN", forgiven_by="COOP-WITNESS", forgiveness_reason="Réorientation — supplier cancelled"),
        _make_milestone(milestone_id="M-NON-EFF", stage=1, claimed_effects=["hold_funds"]),
        _make_milestone(milestone_id="S2-LOCKED", stage=2, state="SETTLED"),
    ]

    py_default = eng.audit_11d_print_hub_pool(
        eng.DEFAULT_PRINT_HUB_MILESTONES,
        pool_budget_bututs=36_000_000,
        admin_skim_bututs=0,
        b_star_sheltered=True,
        now_unix=TEST_NOW_UNIX,
    )
    py_mixed = eng.audit_11d_print_hub_pool(
        mixed_batch,
        pool_budget_bututs=36_000_000,
        admin_skim_bututs=0,
        b_star_sheltered=True,
        now_unix=TEST_NOW_UNIX,
    )

    driver = (
        js_core
        + "\nconst input = JSON.parse(require('fs').readFileSync(0, 'utf8'));\n"
        + "const out = {\n"
        + "  sha_empty: sha256Hex(''),\n"
        + "  sha_abc: sha256Hex('abc'),\n"
        + "  def_sha: PH_DEF_SHA,\n"
        + "  default_res: auditPrintHubPoolCore(defaultPhMilestones(), { pool_budget_bututs: 36000000, admin_skim_bututs: 0, b_star_sheltered: true, now_unix: input.now_unix }),\n"
        + "  mixed_res: auditPrintHubPoolCore(input.mixed, { pool_budget_bututs: 36000000, admin_skim_bututs: 0, b_star_sheltered: true, now_unix: input.now_unix }),\n"
        + "};\n"
        + "process.stdout.write(JSON.stringify(out));\n"
    )
    proc = subprocess.run(
        [node_bin, "-e", driver],
        input=json.dumps({"now_unix": TEST_NOW_UNIX, "mixed": mixed_batch}).encode("utf-8"),
        capture_output=True,
        check=True,
    )
    js_out = json.loads(proc.stdout.decode("utf-8"))

    # Pure-JS FIPS 180-4 SHA-256 test vectors
    assert js_out["sha_empty"] == hashlib.sha256(b"").hexdigest()
    assert js_out["sha_abc"] == hashlib.sha256(b"abc").hexdigest()
    assert js_out["def_sha"] == eng.DEFINITION_VERSION_SHA256

    # Bit-exact parity on default Print Hub milestones
    assert js_out["default_res"]["pool_sha256"] == py_default["pool_sha256"]
    assert js_out["default_res"]["pledge_held_bututs"] == py_default["pledge_held_bututs"]

    # Bit-exact parity on hostile mixed batch (including Unicode FORGIVEN discharge_record!)
    assert js_out["mixed_res"]["pool_sha256"] == py_mixed["pool_sha256"]
    for js_row, py_row in zip(js_out["mixed_res"]["evaluated_milestones"], py_mixed["evaluated_milestones"]):
        assert js_row["effective_state"] == py_row["effective_state"]
        assert js_row["flags"] == py_row["flags"]
        assert js_row["ir_sha256"] == py_row["ir_sha256"]
        if py_row["discharge_record"] is not None:
            assert js_row["discharge_record"]["entry_sha256"] == py_row["discharge_record"]["entry_sha256"]
