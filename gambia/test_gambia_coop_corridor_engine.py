#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""Tests for Farato–Brikama Co-op, Corridor & 11D Print Hub Pool engine."""
from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import gambia_coop_corridor_engine as eng  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Backwards Compatibility Tests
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
# 3. Helper to build a valid milestone
# ---------------------------------------------------------------------------
def _make_milestone(**overrides):
    base = {
        "milestone_id": "S1-TEST",
        "title": "Test Equipment",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "KAIRABA-SUP-01",
        "amount_gmd": 25_000.0,
        "cap_gmd": 30_000.0,
        "riba_apr_pct": 0.0,
        "state": "SETTLED",
        "invoice_verified": True,
        "witness_released": True,
        "proof_ref": "PROFORMA-001.jpg",
        "is_placeholder": False,
        "delegation": {
            "decision": "FOUNDER-LEAD",
            "execution": "SHOP-OPERATOR",
            "release": "COOP-WITNESS",
            "accountability": "FOUNDER-LEAD",
            "custody": "SHARED-11D-BOOK",
        },
        "forgiven_by": None,
        "forgiveness_reason": "",
    }
    base.update(overrides)
    return base


# ---------------------------------------------------------------------------
# 4. 11D Print Hub Pool Invariants
# ---------------------------------------------------------------------------
def test_zero_skim_violation():
    m = _make_milestone()
    res = eng.audit_11d_print_hub_pool([m], admin_skim_gmd=500.0)
    assert res["zero_skim_ok"] is False
    assert "ZERO_SKIM_VIOLATION" in res["errors"]

    res_cent = eng.audit_11d_print_hub_pool([m], admin_skim_gmd=0.01)
    assert res_cent["zero_skim_ok"] is False
    assert "ZERO_SKIM_VIOLATION" in res_cent["errors"]


def test_duplicate_milestone_id_quarantined():
    m1 = _make_milestone(milestone_id="M-DUP", amount_gmd=10_000.0, cap_gmd=15_000.0)
    m2 = _make_milestone(milestone_id="M-DUP", amount_gmd=10_000.0, cap_gmd=15_000.0)
    res = eng.audit_11d_print_hub_pool([m1, m2])
    assert res["settled_gmd"] == 10_000.0
    assert res["contradictory_count"] == 1
    assert res["evaluated_milestones"][1]["effective_state"] == "CONTRADICTORY"


@pytest.mark.parametrize(
    "bad_delegation",
    [
        {"decision": "F", "execution": "E", "release": "R", "accountability": "F"},  # missing custody
        {"decision": "F", "execution": "E", "release": "R", "accountability": "", "custody": "C"},
        {"decision": "F", "execution": "E", "release": "R", "accountability": "AI", "custody": "C"},
        {"decision": "F", "execution": "E", "release": "R", "accountability": "llm-agent", "custody": "C"},
    ],
)
def test_delegation_5_seats_and_accountability_guard(bad_delegation):
    m = _make_milestone(delegation=bad_delegation, state="SETTLED")
    res = eng.audit_11d_print_hub_pool([m])
    assert res["settled_gmd"] == 0.0
    assert res["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert any("DELEGATION" in f or "ACCOUNTABILITY" in f for f in res["evaluated_milestones"][0]["flags"])


def test_riba_cap_and_non_positive_blocked():
    m_riba = _make_milestone(milestone_id="M-RIBA", riba_apr_pct=18.0)
    m_cap = _make_milestone(milestone_id="M-CAP", amount_gmd=40_000.0, cap_gmd=30_000.0)
    m_neg = _make_milestone(milestone_id="M-NEG", amount_gmd=-500.0)
    m_nan = _make_milestone(milestone_id="M-NAN", amount_gmd=math.nan)
    res = eng.audit_11d_print_hub_pool([m_riba, m_cap, m_neg, m_nan])
    assert res["settled_gmd"] == 0.0
    for row in res["evaluated_milestones"]:
        assert row["effective_state"] == "BLOCKED"


def test_invoice_and_witness_release_gate_clamps_to_escrowed():
    m_no_inv = _make_milestone(milestone_id="M-NOINV", invoice_verified=False)
    m_no_wit = _make_milestone(milestone_id="M-NOWIT", witness_released=False)
    m_no_ref = _make_milestone(milestone_id="M-NOREF", proof_ref="   ")
    res = eng.audit_11d_print_hub_pool([m_no_inv, m_no_wit, m_no_ref])
    assert res["settled_gmd"] == 0.0
    assert res["escrowed_gmd"] == 75_000.0
    for row in res["evaluated_milestones"]:
        assert row["effective_state"] == "ESCROWED"
        assert "HOLD_MISSING_PROOF" in row["flags"]


def test_stage2_expansion_gate_locks_until_bstar_and_stage1_settled():
    s1 = _make_milestone(milestone_id="S1-A", stage=1, state="ESCROWED", invoice_verified=False)
    s2 = _make_milestone(milestone_id="S2-BAN", stage=2, state="SETTLED")

    # Locked: Stage 1 not settled
    r1 = eng.audit_11d_print_hub_pool([s1, s2], b_star_sheltered=True)
    assert r1["stage2_unlocked"] is False
    assert r1["evaluated_milestones"][1]["effective_state"] == "ESCROWED"
    assert "STAGE2_LOCKED" in r1["evaluated_milestones"][1]["flags"]

    # Locked: B* not sheltered even when Stage 1 settled
    s1_done = _make_milestone(milestone_id="S1-A", stage=1, state="SETTLED")
    r2 = eng.audit_11d_print_hub_pool([s1_done, s2], b_star_sheltered=False)
    assert r2["stage2_unlocked"] is False
    assert "STAGE2_LOCKED" in r2["evaluated_milestones"][1]["flags"]

    # Unlocked: BOTH B* sheltered AND all active Stage 1 settled
    r3 = eng.audit_11d_print_hub_pool([s1_done, s2], b_star_sheltered=True)
    assert r3["stage2_unlocked"] is True
    assert r3["evaluated_milestones"][1]["effective_state"] == "SETTLED"
    assert r3["settled_gmd"] == 50_000.0


def test_forgiveness_axis11_blocks_self_forgive_and_allows_authorized():
    m_self = _make_milestone(
        milestone_id="M-SELF",
        state="FORGIVEN",
        forgiven_by="SHOP-OPERATOR",  # equals execution seat
        forgiveness_reason="Supplier cancelled order",
    )
    m_noreason = _make_milestone(
        milestone_id="M-NOREASON",
        state="FORGIVEN",
        forgiven_by="FOUNDER-LEAD",
        forgiveness_reason="  ",
    )
    res_bad = eng.audit_11d_print_hub_pool([m_self, m_noreason], b_star_sheltered=True)
    assert res_bad["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "SELF_FORGIVENESS_BLOCKED" in res_bad["evaluated_milestones"][0]["flags"]
    assert res_bad["evaluated_milestones"][1]["effective_state"] == "BLOCKED"
    assert "FORGIVENESS_REASON_MISSING" in res_bad["evaluated_milestones"][1]["flags"]
    assert res_bad["stage2_unlocked"] is False

    m_ok = _make_milestone(
        milestone_id="M-FORG-OK",
        stage=1,
        amount_gmd=15_000.0,
        state="FORGIVEN",
        forgiven_by="COOP-WITNESS",
        forgiveness_reason="Supplier out of stock; tranche released back to pool",
    )
    # Re-attempting to settle an already-forgiven milestone ID must be quarantined!
    m_re_settle = _make_milestone(
        milestone_id="M-FORG-OK",
        stage=1,
        amount_gmd=15_000.0,
        state="SETTLED",
    )
    s2 = _make_milestone(milestone_id="S2-OK", stage=2, amount_gmd=20_000.0, state="SETTLED")

    res = eng.audit_11d_print_hub_pool([m_ok, m_re_settle, s2], b_star_sheltered=True)
    by_idx = res["evaluated_milestones"]
    assert by_idx[0]["effective_state"] == "FORGIVEN"
    assert by_idx[1]["effective_state"] == "CONTRADICTORY"
    assert res["forgiven_gmd"] == 15_000.0
    # Forgiven Stage 1 item + quarantined duplicate do NOT block Stage 2 unlock
    assert res["stage2_unlocked"] is True
    assert by_idx[2]["effective_state"] == "SETTLED"


def test_circular_flow_beta1_blocked():
    m_self_deal = _make_milestone(
        milestone_id="M-LOOP1",
        funding_source="ENTITY-X",
        supplier_code="ENTITY-X",
    )
    r1 = eng.audit_11d_print_hub_pool([m_self_deal])
    assert r1["cycle_beta1"] >= 1
    assert r1["evaluated_milestones"][0]["effective_state"] == "BLOCKED"
    assert "CIRCULAR_FLOW_BLOCKED" in r1["evaluated_milestones"][0]["flags"]

    m_a = _make_milestone(milestone_id="M-A", funding_source="FUND-A", supplier_code="SUP-B")
    m_b = _make_milestone(milestone_id="M-B", funding_source="SUP-B", supplier_code="FUND-A")
    r2 = eng.audit_11d_print_hub_pool([m_a, m_b])
    assert r2["cycle_beta1"] >= 1
    assert r2["settled_gmd"] == 0.0
    assert any("CIRCULAR_FLOW_BLOCKED" in row["flags"] for row in r2["evaluated_milestones"])


def test_ring_fenced_pool_conservation_and_over_budget():
    m1 = _make_milestone(milestone_id="M1", amount_gmd=60_000.0, cap_gmd=65_000.0, state="SETTLED")
    m2 = _make_milestone(milestone_id="M2", amount_gmd=50_000.0, cap_gmd=55_000.0, state="ESCROWED", invoice_verified=False)
    m3 = _make_milestone(milestone_id="M3", amount_gmd=10_000.0, cap_gmd=15_000.0, state="PLEDGED", invoice_verified=False, witness_released=False)

    res = eng.audit_11d_print_hub_pool([m1, m2, m3], pool_budget_gmd=100_000.0, b_star_gmd=50_000.0, safe_float_gmd=95_000.0)
    assert res["pool_budget_gmd"] == 100_000.0
    assert res["settled_gmd"] == 60_000.0
    assert res["escrowed_gmd"] == 50_000.0
    assert res["pledged_gmd"] == 10_000.0
    assert res["over_pool_budget"] is True
    assert res["commingling_blocked"] is True
    assert res["definition_version_sha256"] == eng.DEFINITION_VERSION_SHA256
    assert len(res["pool_sha256"]) == 64

    res_det = eng.audit_11d_print_hub_pool([m1, m2, m3], pool_budget_gmd=100_000.0, b_star_gmd=50_000.0, safe_float_gmd=95_000.0)
    assert res_det["pool_sha256"] == res["pool_sha256"]


# ---------------------------------------------------------------------------
# 5. Grant Controls Pack Generator
# ---------------------------------------------------------------------------
def test_build_grant_controls_pack_placeholder_and_real_modes():
    b_audit = eng.solve_compound_sanctuary_buffer()
    p_audit = eng.audit_11d_print_hub_pool(eng.DEFAULT_PRINT_HUB_MILESTONES, b_star_sheltered=b_audit["is_compound_sheltered"])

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
    assert "100%" in pack_ph["tef_connect_2027"]
    assert "Kairaba" in pack_ph["tef_connect_2027"]
    assert p_audit["pool_sha256"][:16] in pack_ph["tef_connect_2027"]
    assert f"D{b_audit['compound_sanctuary_b_star_gmd']:,}" in pack_ph["tef_connect_2027"]
    assert "25%" in pack_ph["widu_africa_gyin"]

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
