#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Farato-Brikama Co-op, GMD-CFA Corridor & Grant Readiness Engine (`gambia_coop_corridor_engine.py`)
Attestation: probabilistic_structural | 100% Zero-Dependency Offline Python 3

Implements four operational & financial safeguards for partner enterprises in
Farato & Brikama (West Coast Region, The Gambia):

1. Belnap 4-State Zero-Riba Osusu, Shop & Diaspora Milestone Gate:
   - Blocks riba (interest > 0%) entries in FALSE (F), prompting zero-riba
     Murabaha (transparent cost-plus) or Mudarabah (profit-share) terms.
   - Blocks payouts exceeding approved milestone / osusu caps in FALSE (F).
   - Holds entries lacking verified supplier invoices/photos in UNKNOWN (0)
     so unverified claims never slip into cleared books.
   - Quarantines duplicate receipt IDs, NaNs, or negative numbers in CONTRADICTORY (⊤).

2. Brikama <-> Seleti <-> Casamance (GMD <-> CFA XOF) Corridor & Street-FX CUSUM Radar:
   - Computes exact GMD lost to informal border-changer FX spreads vs. fair mid-rate
     (~120.0 GMD per 1,000 XOF) alongside transport/checkpoint fees.
   - Runs Page's lower-sided Tabular CUSUM across corridor trips to flag creeping
     FX/checkpoint margin bleed early.

3. Family Compound Sanctuary Reserve Solver B* (GMD & USD):
   - 1,000-world Mulberry32(42) 26-week Monte Carlo modeling weekly compound rice/food
     & NAWEC CashPower tokens, Term school fees (Week 6), 3-week client payment delays,
     backup generator fuel drag, and Weibull(k=0.75) solar/inverter/equipment repairs.
   - Solves in 1 closed-form pass for the untouchable Compound Sanctuary Floor B*
     (<=5.0% 6-month shortfall) and Safe Business Working Capital Float.

4. Non-Custodial 11D Print Hub Virtual Pledge & Receipt Book (v2):
   - Two-Rail Non-Custodial Firewall: virtual pledge & receipt book ONLY (never holds,
     pools, or forwards funds; money moves directly on regulated rails like Wave,
     AfriMoney, QMoney, Bank, direct supplier payment, or WIDU).
   - Exact integer minor units (`bututs`, 1 GMD = 100 bututs) with zero floats in hashes.
   - Pinned `non_effects`, 5-seat Booked Delegation (`record_custody`, no AI/outsider
     authority seats), 7-field `DELEGATION_IR_V1` / Kettu (`EXEC != RELEASE`,
     `unsure = no`, `summary != permission`, `silence_renews = False`), Cisneros SDA
     (`conversational_amend_attempt = False`), and Q4 principal-only `FORGIVEN`
     `discharge_record` (`grants_delegate_authority = False`).

Run:
    python3 gambia_coop_corridor_engine.py
    python3 gambia_coop_corridor_engine.py --json
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple


HEX64_RE = re.compile(r"^[0-9a-f]{64}$")
DEFAULT_VALID_UNTIL_UNIX: int = 1804032000  # 2027-03-03T00:00:00Z (post-TEFConnect Mar 1, 2027 window)


class Mulberry32:
    """Bit-exact 32-bit PRNG matching JavaScript Math.imul."""

    def __init__(self, seed: int = 42) -> None:
        self.state = seed & 0xFFFFFFFF

    def random(self) -> float:
        self.state = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF))) & 0xFFFFFFFF
        t = (t ^ (t >> 14)) & 0xFFFFFFFF
        return t / 4294967296.0


def _belnap_contradiction_reason(
    rid: str,
    amt: float,
    cap_raw: Any,
    riba_raw: Any,
    seen_receipt_ids: Optional[set],
) -> Optional[str]:
    reason: Optional[str] = None
    cap_f = None if cap_raw is None else float(cap_raw)
    riba_f = 0.0 if riba_raw is None else float(riba_raw)
    if not math.isfinite(amt) or amt <= 0.0:
        reason = "Corrupted, zero, or negative Dalasi (GMD) amount—quarantined."
    elif seen_receipt_ids is not None and rid and rid in seen_receipt_ids:
        reason = f"Duplicate receipt tag '{rid}'—quarantined against double-payout."
    elif cap_f is not None and (not math.isfinite(cap_f) or cap_f <= 0.0):
        reason = "Invalid or non-positive milestone budget cap—quarantined."
    elif not math.isfinite(riba_f) or riba_f < 0.0 or riba_f > 500.0:
        reason = "Corrupted interest/markup field—quarantined."
    return reason


def _belnap_false_reason(
    mode: str,
    amt: float,
    cap_f: Optional[float],
    riba_f: float,
) -> Optional[str]:
    reason: Optional[str] = None
    if riba_f > 0.0 or mode == "interest_loan":
        reason = (
            f"Interest-bearing debt ({riba_f:.1f}% APR) blocked under zero-riba co-op rule—"
            "re-quote as fixed Murabaha cost-plus or Mudarabah profit-share."
        )
    elif cap_f is not None and amt > cap_f:
        reason = f"Amount D{amt:,.0f} exceeds approved cap D{cap_f:,.0f}—trim quote or split milestone."
    return reason


def _belnap_missing_fields(
    rid: str,
    party: str,
    cap_f: Optional[float],
    invoice_ok: Any,
) -> List[str]:
    checks = (
        (not rid, "receipt tag"),
        (not party, "member/supplier code"),
        (cap_f is None, "approved milestone cap"),
        (invoice_ok is not True, "supplier invoice / milestone photo proof"),
    )
    return [label for is_missing, label in checks if is_missing]


def classify_entry_belnap(
    entry: Dict[str, Any],
    seen_receipt_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """Classify a co-op, osusu, or diaspora-pledge entry into Belnap {TRUE, FALSE, UNKNOWN, CONTRADICTORY}."""
    rid = str(entry.get("receipt_id", "")).strip()
    party = str(entry.get("party_code", "")).strip()
    mode = str(entry.get("contract_mode", "osusu_share")).strip()

    raw_amt = entry.get("amount_gmd")
    if raw_amt is None:
        raise ValueError("amount_gmd is required.")
    amt = float(raw_amt)
    cap_raw = entry.get("budget_cap_gmd")
    riba_raw = entry.get("riba_apr_pct", 0.0)

    contra = _belnap_contradiction_reason(rid, amt, cap_raw, riba_raw, seen_receipt_ids)
    cap_f = None if cap_raw is None else float(cap_raw)
    riba_f = 0.0 if riba_raw is None else float(riba_raw)
    false_reason = None if contra is not None else _belnap_false_reason(mode, amt, cap_f, riba_f)
    missing = [] if (contra is not None or false_reason is not None) else _belnap_missing_fields(
        rid, party, cap_f, entry.get("invoice_verified")
    )

    if contra is not None:
        result = {"receipt_id": rid, "belnap": "CONTRADICTORY", "reason": contra, "cleared": False}
    elif false_reason is not None:
        result = {"receipt_id": rid, "belnap": "FALSE", "reason": false_reason, "cleared": False}
    elif missing:
        result = {
            "receipt_id": rid,
            "belnap": "UNKNOWN",
            "reason": "Hold unverified — missing: " + ", ".join(missing) + ".",
            "cleared": False,
        }
    else:
        if seen_receipt_ids is not None and rid:
            seen_receipt_ids.add(rid)
        result = {
            "receipt_id": rid,
            "belnap": "TRUE",
            "reason": f"Zero-riba verified ({mode}, D{amt:,.0f} <= D{cap_f:,.0f} cap, proof attached).",
            "cleared": True,
        }
    return result


def audit_coop_ledger(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Audit a batch of co-op/pledge entries and compute a SHA-256 receipt over cleared TRUE items."""
    seen: set = set()
    cleared_gmd = hold_gmd = blocked_gmd = conflict_gmd = 0.0
    cleared_records: List[Dict[str, Any]] = []
    evaluated: List[Dict[str, Any]] = []

    for e in entries:
        verdict = classify_entry_belnap(e, seen_receipt_ids=seen)
        raw_amt = e.get("amount_gmd", 0.0)
        amt = float(raw_amt) if (raw_amt is not None and math.isfinite(float(raw_amt)) and float(raw_amt) > 0) else 0.0
        row = dict(e)
        row.update(verdict)
        evaluated.append(row)

        b = verdict["belnap"]
        if b == "TRUE":
            cleared_gmd += amt
            cleared_records.append(
                {
                    "receipt_id": e.get("receipt_id"),
                    "party_code": e.get("party_code"),
                    "contract_mode": e.get("contract_mode", "osusu_share"),
                    "amount_gmd": round(amt, 2),
                    "budget_cap_gmd": round(float(e["budget_cap_gmd"]), 2),
                }
            )
        elif b == "UNKNOWN":
            hold_gmd += amt
        elif b == "FALSE":
            blocked_gmd += amt
        else:
            conflict_gmd += amt

    canonical_json = json.dumps(cleared_records, sort_keys=True, separators=(",", ":"))
    batch_sha256 = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    return {
        "cleared_true_gmd": round(cleared_gmd, 2),
        "unknown_hold_gmd": round(hold_gmd, 2),
        "false_blocked_gmd": round(blocked_gmd, 2),
        "contradictory_conflict_gmd": round(conflict_gmd, 2),
        "cleared_count": len(cleared_records),
        "cleared_sha256": batch_sha256,
        "evaluated_entries": evaluated,
    }


def audit_corridor_fx_cusum(
    trips: Sequence[Dict[str, Any]],
    fair_gmd_per_1000_xof: float = 120.0,
    target_margin_pct: float = 22.0,
    margin_sigma_pct: float = 4.0,
) -> Dict[str, Any]:
    """
    Audit Brikama <-> Casamance (GMD <-> CFA XOF) cross-border trips for street-FX
    spread loss and Page's lower-sided Tabular CUSUM net-margin bleed.
    """
    if len(trips) == 0:
        raise ValueError("trips must be non-empty.")
    if fair_gmd_per_1000_xof <= 0.0 or margin_sigma_pct <= 0.0:
        raise ValueError("FX rate and sigma must be positive.")

    slack_k = 0.5 * margin_sigma_pct
    thresh_h = 4.0 * margin_sigma_pct
    cusum_neg = 0.0
    first_alarm: Optional[str] = None
    total_fx_bleed_gmd = 0.0
    rows: List[Dict[str, Any]] = []

    for idx, t in enumerate(trips):
        tid = str(t.get("trip_id", f"Trip-{idx+1}"))
        cost_gmd = float(t["cost_gmd"])
        rev_xof = float(t["revenue_xof"])
        street_rate = float(t["street_gmd_per_1000_xof"])
        fees_gmd = float(t.get("transport_fees_gmd", 0.0))

        if cost_gmd <= 0.0 or rev_xof < 0.0 or street_rate <= 0.0 or fees_gmd < 0.0:
            raise ValueError(f"Invalid trip numbers: {t!r}")

        gross_gmd = (rev_xof / 1000.0) * street_rate
        fx_bleed_gmd = max(0.0, (rev_xof / 1000.0) * (fair_gmd_per_1000_xof - street_rate))
        total_fx_bleed_gmd += fx_bleed_gmd

        net_profit_gmd = gross_gmd - cost_gmd - fees_gmd
        margin_pct = (net_profit_gmd / cost_gmd) * 100.0

        cusum_neg = max(0.0, cusum_neg + (target_margin_pct - slack_k) - margin_pct)
        is_alarm = cusum_neg > thresh_h
        if is_alarm and first_alarm is None:
            first_alarm = tid

        rows.append(
            {
                "trip_id": tid,
                "gross_gmd": round(gross_gmd, 2),
                "net_profit_gmd": round(net_profit_gmd, 2),
                "margin_pct": round(margin_pct, 2),
                "fx_bleed_gmd": round(fx_bleed_gmd, 2),
                "cusum_neg": round(cusum_neg, 3),
                "alarm": is_alarm,
            }
        )

    return {
        "fair_gmd_per_1000_xof": fair_gmd_per_1000_xof,
        "target_margin_pct": target_margin_pct,
        "cusum_threshold_h": round(thresh_h, 2),
        "total_fx_bleed_gmd": round(total_fx_bleed_gmd, 2),
        "margin_bleed_alarm": first_alarm is not None,
        "first_alarm_trip": first_alarm,
        "trips": rows,
    }


def solve_compound_sanctuary_buffer(
    total_cash_gmd: float = 145_000.0,
    weekly_compound_care_gmd: float = 6_500.0,
    term_school_fees_gmd: float = 18_000.0,
    term_due_week: int = 6,
    weekly_node_net_margin_gmd: float = 9_200.0,
    client_delay_prob: float = 0.14,
    fuel_cashpower_shock_pct: float = 0.20,
    inverter_repair_scale_gmd: float = 8_500.0,
    gmd_per_usd: float = 72.0,
    n_sims: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Solve in 1 closed-form Mulberry32 Monte Carlo pass for the untouchable Family
    Compound Sanctuary Reserve B* (<=5.0% 26-week shortfall probability) and
    Max Safe Shop/Co-op Working Capital Float = max(0, total_cash_gmd - B*).
    """
    if total_cash_gmd < 0.0 or weekly_compound_care_gmd <= 0.0 or gmd_per_usd <= 0.0 or n_sims < 50:
        raise ValueError("Invalid positive scale parameters.")

    H = 26
    rng = Mulberry32(seed)
    req_buffers: List[float] = []
    min_bals: List[float] = []

    for _ in range(n_sims):
        delayed_payouts = [0.0] * (H + 4)
        cash = total_cash_gmd
        min_c = cash
        cum = 0.0
        min_cum = 0.0

        for wk in range(1, H + 1):
            compound_need = weekly_compound_care_gmd + (term_school_fees_gmd if wk == term_due_week else 0.0)
            power_drag = weekly_node_net_margin_gmd * 0.25 * fuel_cashpower_shock_pct * (0.8 + 0.4 * rng.random())

            gross_margin = weekly_node_net_margin_gmd * (0.75 + 0.50 * rng.random())
            if rng.random() < client_delay_prob:
                delayed_payouts[wk + 3] += 0.85 * gross_margin
                inflow = delayed_payouts[wk]
            else:
                inflow = gross_margin + delayed_payouts[wk]

            repair = 0.0
            if rng.random() < 0.06:
                u = min(0.9999, max(1e-6, rng.random()))
                repair = min(
                    inverter_repair_scale_gmd * 9.0,
                    inverter_repair_scale_gmd * ((-math.log(1.0 - u)) ** (1.0 / 0.75)),
                )

            net_delta = inflow - compound_need - power_drag - repair
            cum += net_delta
            if cum < min_cum:
                min_cum = cum
            cash += net_delta
            if cash < min_c:
                min_c = cash

        req_buffers.append(max(0.0, -min_cum))
        min_bals.append(min_c)

    req_sorted = sorted(req_buffers)
    target_idx = min(n_sims - 1, int(round(0.95 * n_sims)))
    raw_b_star = req_sorted[target_idx]
    # Round up to clean 500 GMD note increment (+100 GMD safety cushion)
    b_star_gmd = float(math.ceil((raw_b_star + 100.0) / 500.0) * 500.0) if raw_b_star > 0.0 else 0.0
    safe_working_float_gmd = max(0.0, total_cash_gmd - b_star_gmd)
    gap_gmd = max(0.0, b_star_gmd - total_cash_gmd)
    p_shortfall = sum(1 for m in min_bals if m < 0.0) / float(n_sims)

    return {
        "total_cash_gmd": round(total_cash_gmd),
        "compound_sanctuary_b_star_gmd": round(b_star_gmd),
        "compound_sanctuary_b_star_usd": round(b_star_gmd / gmd_per_usd, 2),
        "max_safe_working_float_gmd": round(safe_working_float_gmd),
        "max_safe_working_float_usd": round(safe_working_float_gmd / gmd_per_usd, 2),
        "sanctuary_gap_gmd": round(gap_gmd),
        "p_compound_shortfall_6m": round(p_shortfall, 4),
        "is_compound_sheltered": p_shortfall <= 0.05,
    }


def build_demo_report() -> Dict[str, Any]:
    demo_entries = [
        {"receipt_id": "GM-BRK-201", "party_code": "KAFO-FATOU-03", "contract_mode": "osusu_share", "amount_gmd": 15_000.0, "budget_cap_gmd": 20_000.0, "riba_apr_pct": 0.0, "invoice_verified": True},
        {"receipt_id": "GM-FAR-202", "party_code": "SOLAR-LIFEPO4-01", "contract_mode": "murabaha_cost_plus", "amount_gmd": 42_000.0, "budget_cap_gmd": 45_000.0, "riba_apr_pct": 0.0, "invoice_verified": True},
        {"receipt_id": "GM-FAR-203", "party_code": "MASON-ROOF-07", "contract_mode": "diaspora_escrow", "amount_gmd": 28_000.0, "budget_cap_gmd": 30_000.0, "riba_apr_pct": 0.0, "invoice_verified": False},
        {"receipt_id": "GM-BRK-204", "party_code": "MICROLOAN-SHARK", "contract_mode": "interest_loan", "amount_gmd": 25_000.0, "budget_cap_gmd": 30_000.0, "riba_apr_pct": 28.0, "invoice_verified": True},
        {"receipt_id": "GM-BRK-201", "party_code": "KAFO-FATOU-03", "contract_mode": "osusu_share", "amount_gmd": 15_000.0, "budget_cap_gmd": 20_000.0, "riba_apr_pct": 0.0, "invoice_verified": True},
    ]
    demo_trips = [
        {"trip_id": "Wk1-Cashew-Ziguinchor", "cost_gmd": 24_000.0, "revenue_xof": 265_000.0, "street_gmd_per_1000_xof": 119.0, "transport_fees_gmd": 2_100.0},
        {"trip_id": "Wk2-SmokedFish-Seleti", "cost_gmd": 24_000.0, "revenue_xof": 262_000.0, "street_gmd_per_1000_xof": 118.5, "transport_fees_gmd": 2_200.0},
        {"trip_id": "Wk3-BadChanger-Seleti", "cost_gmd": 24_000.0, "revenue_xof": 255_000.0, "street_gmd_per_1000_xof": 108.0, "transport_fees_gmd": 2_800.0},
        {"trip_id": "Wk4-BadChanger-Seleti", "cost_gmd": 24_000.0, "revenue_xof": 252_000.0, "street_gmd_per_1000_xof": 107.0, "transport_fees_gmd": 2_900.0},
    ]
    b_audit = solve_compound_sanctuary_buffer()
    ph_audit = audit_11d_print_hub_pool(
        DEFAULT_PRINT_HUB_MILESTONES,
        pool_budget_bututs=36_000_000,
        b_star_sheltered=b_audit["is_compound_sheltered"],
        b_star_gmd=b_audit["compound_sanctuary_b_star_gmd"],
        safe_float_gmd=b_audit["max_safe_working_float_gmd"],
        admin_skim_bututs=0,
    )
    return {
        "dossier": "013-gambia-kombo-coop",
        "attestation": "probabilistic_structural",
        "coop_ledger_audit": audit_coop_ledger(demo_entries),
        "corridor_fx_audit": audit_corridor_fx_cusum(demo_trips),
        "compound_sanctuary_audit": b_audit,
        "print_hub_11d_audit": ph_audit,
    }


# ---------------------------------------------------------------------------
# 4. Non-Custodial 11D Print Hub Virtual Pledge & Receipt Book (v2)
# ---------------------------------------------------------------------------
PRINT_HUB_PLACEHOLDER_NOTICE = (
    "SAMPLE PLACEHOLDER — Swap all default GMD figures with actual stamped "
    "pro-forma invoices from Brikama / Westfield / Kairaba Ave suppliers before submitting."
)

PRINT_HUB_NON_EFFECTS: Tuple[str, ...] = (
    "hold_funds",
    "forward_funds",
    "hold_payment_creds",
    "unilateral_fund_freeze",
    "self_release",
    "off_book_amend",
)

PRINT_HUB_DEFINITION_V2: Dict[str, Any] = {
    "schema": "sweetbrier.gambia.printhub.11d.v2",
    "non_custodial_mode": "VIRTUAL_PLEDGE_AND_RECEIPT_BOOK_ONLY",
    "minor_unit": "butut",
    "minor_units_per_gmd": 100,
    "zero_riba_required": True,
    "admin_skim_allowed_bututs": 0,
    "commingling_allowed": False,
    "non_effects": list(PRINT_HUB_NON_EFFECTS),
    "settlement_requires": [
        "phase_eq_release",
        "invoice_verified",
        "witness_released",
        "proof_ref",
        "present_clear_true",
        "summary_only_false",
        "lease_unexpired",
        "approver_neq_execution",
        "artifact_hash_match",
    ],
    "delegation_seats_required": [
        "decision",
        "execution",
        "release",
        "accountability",
        "record_custody",
    ],
    "non_human_accountability_blocked": True,
    "kettu_silence_renews": False,
    "kettu_unsure_equals_no": True,
    "kettu_summary_is_permission": False,
    "sda_conversational_amend_allowed": False,
    "exec_authorizes_release": False,
    "stage2_requires": ["b_star_sheltered_le_5pct", "all_active_stage1_settled"],
    "forgiveness_requires": [
        "non_execution_authority",
        "forgiveness_reason",
        "grants_delegate_authority_false",
    ],
    "cycle_beta1_must_equal": 0,
}

# Legacy alias retained for callers importing PRINT_HUB_DEFINITION_V1
PRINT_HUB_DEFINITION_V1 = PRINT_HUB_DEFINITION_V2

DEFINITION_VERSION_SHA256: str = hashlib.sha256(
    json.dumps(PRINT_HUB_DEFINITION_V2, sort_keys=True, separators=(",", ":")).encode("utf-8")
).hexdigest()

_DEFAULT_DELEGATION: Dict[str, str] = {
    "decision": "FOUNDER-LEAD",
    "execution": "SHOP-OPERATOR",
    "release": "COOP-WITNESS",
    "accountability": "FOUNDER-LEAD",
    "record_custody": "LOCAL-OFFLINE-BOOK",
}


def _default_milestone(
    mid: str,
    title: str,
    stage: int,
    funding_source: str,
    supplier_code: str,
    amount_bututs: int,
    cap_bututs: int,
    state: str = "PLEDGED",
) -> Dict[str, Any]:
    return {
        "milestone_id": mid,
        "title": title,
        "stage": stage,
        "funding_source": funding_source,
        "supplier_code": supplier_code,
        "amount_bututs": amount_bututs,
        "cap_bututs": cap_bututs,
        "amount_gmd": round(amount_bututs / 100.0, 2),
        "cap_gmd": round(cap_bututs / 100.0, 2),
        "riba_apr_pct": 0.0,
        "state": state,
        "phase": "exec",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "artifact_sha256": "",
        "approved_sha256": "",
        "present_clear": False,
        "summary_only": False,
        "valid_until_unix": DEFAULT_VALID_UNTIL_UNIX,
        "approver_seat": "COOP-WITNESS",
        "claimed_effects": [],
        "conversational_amend_attempt": False,
        "external_rail_ref_sha256": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    }


DEFAULT_PRINT_HUB_MILESTONES: List[Dict[str, Any]] = [
    _default_milestone(
        "M0-QUOTES",
        "Milestone #0: Kairaba Ave & Brikama Stamped Quote Hunt",
        0,
        "MICRO-BOUNTY-M0",
        "SCOUT-TEAM-FB",
        250_000,
        300_000,
        state="PLEDGE_HELD_BY_SENDER",
    ),
    _default_milestone(
        "S1-COPIER",
        "Stage 1: Heavy-Duty A4/A3 Copier + Spare Toner + Paper Float",
        1,
        "TEF-GRANT-2027",
        "KAIRABA-OFFICE-01",
        9_500_000,
        10_500_000,
    ),
    _default_milestone(
        "S1-FINISH",
        "Stage 1: Laminator + Spiral Comb Binder (School/USET Core)",
        1,
        "TEF-GRANT-2027",
        "WESTFIELD-STAT-02",
        2_200_000,
        2_500_000,
    ),
    _default_milestone(
        "S1-HEATPRESS",
        "Stage 1: T-Shirt Heat Press + Sublimation Starter + Blank Tees",
        1,
        "TEF-GRANT-2027",
        "FAJARA-APPAREL-03",
        5_800_000,
        6_500_000,
    ),
    _default_milestone(
        "S1-SOLAR",
        "Stage 1: Solar + LiFePO4 Battery + Inverter Backup (NAWEC Shield)",
        1,
        "TEF-GRANT-2027",
        "BRIKAMA-SOLAR-04",
        11_500_000,
        12_500_000,
    ),
    _default_milestone(
        "S2-BANNER",
        "Stage 2: Large-Format Banner & Vinyl Printer (Outsource Wholesale First)",
        2,
        "WIDU-MATCH-2027",
        "KAIRABA-MEDIA-05",
        18_000_000,
        20_000_000,
    ),
]

_REQUIRED_SEATS = ("decision", "execution", "release", "accountability", "record_custody")
_NON_EFFECTS_SET = frozenset(PRINT_HUB_NON_EFFECTS)
_FORBIDDEN_AUTHORITY_ACTORS = frozenset(
    {
        "",
        "ai",
        "llm",
        "bot",
        "agent",
        "model",
        "llm-agent",
        "ai-agent",
        "none",
        "null",
        "n/a",
        "unnamed",
        "sock",
        "tool",
        "self",
        "assistant",
        "automation",
        "vivian",
        "christopher",
        "vivian-duguay",
        "christopher-vivian-duguay",
        "sweetbrier",
        "uh-oh-technique",
        "sofia",
    }
)


def _canonical_sha256(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _safe_float(raw: Any, default: float = math.nan) -> float:
    if raw is None or isinstance(raw, bool):
        return default
    try:
        return float(raw)
    except (TypeError, ValueError):
        return default


def _parse_bututs(bututs_raw: Any, gmd_raw: Any) -> Optional[int]:
    result: Optional[int] = None
    if bututs_raw is not None and not isinstance(bututs_raw, bool):
        if isinstance(bututs_raw, int):
            result = bututs_raw
    elif gmd_raw is not None and not isinstance(gmd_raw, bool):
        fval = _safe_float(gmd_raw)
        if math.isfinite(fval):
            result = int(round(fval * 100.0))
    return result


def _parse_optional_unix(raw: Any) -> Optional[int]:
    result: Optional[int] = None
    if raw is not None and not isinstance(raw, bool):
        if isinstance(raw, int):
            result = raw
        elif isinstance(raw, float) and math.isfinite(raw) and raw.is_integer():
            result = int(raw)
    return result


def _is_hex64(value: str) -> bool:
    return bool(HEX64_RE.match(value))


def _is_forbidden_authority(value: str) -> bool:
    low = value.strip().lower()
    return low in _FORBIDDEN_AUTHORITY_ACTORS or low.startswith(("llm-", "ai-", "bot-", "agent-"))


def detect_cycle_beta1(edges: Sequence[tuple]) -> int:
    """
    Compute the directed-graph cycle indicator (first Betti number on active
    cycle edges, returning >= 1 whenever any self-loop or directed cycle exists).
    """
    adj: Dict[str, List[str]] = {}
    nodes: set = set()
    self_loops = 0
    for src_raw, dst_raw in edges:
        src = str(src_raw).strip()
        dst = str(dst_raw).strip()
        if src and dst:
            nodes.add(src)
            nodes.add(dst)
            if src == dst:
                self_loops += 1
            adj.setdefault(src, []).append(dst)

    in_deg: Dict[str, int] = {n: 0 for n in nodes}
    for nbrs in adj.values():
        for v in nbrs:
            in_deg[v] = in_deg.get(v, 0) + 1

    queue = [n for n, d in in_deg.items() if d == 0]
    visited = 0
    while queue:
        u = queue.pop()
        visited += 1
        for v in adj.get(u, []):
            in_deg[v] -= 1
            if in_deg[v] == 0:
                queue.append(v)

    cyclic_nodes = len(nodes) - visited
    if cyclic_nodes == 0:
        return self_loops
    return max(1, self_loops + 1)


def _find_cyclic_nodes(edges: Sequence[tuple]) -> set:
    adj_map: Dict[str, set] = {}
    all_nodes: set = set()
    for u, v in edges:
        all_nodes.add(u)
        all_nodes.add(v)
        adj_map.setdefault(u, set()).add(v)
    cyclic_nodes: set = set()
    for node in all_nodes:
        stack = list(adj_map.get(node, ()))
        visited: set = set()
        found = False
        while stack and not found:
            cur = stack.pop()
            if cur == node:
                found = True
            elif cur not in visited:
                visited.add(cur)
                stack.extend(adj_map.get(cur, ()))
        if found:
            cyclic_nodes.add(node)
    return cyclic_nodes


def _check_delegation_seats_v2(delegation: Any) -> List[str]:
    flags: List[str] = []
    if not isinstance(delegation, dict):
        flags.append("DELEGATION_MISSING")
    else:
        for seat in _REQUIRED_SEATS:
            val = str(delegation.get(seat, "") or "").strip()
            if not val:
                flags.append(f"DELEGATION_SEAT_MISSING:{seat}")
        acct = str(delegation.get("accountability", "") or "").strip()
        if _is_forbidden_authority(acct):
            flags.append("ACCOUNTABILITY_INVALID_SEAT")
        dec = str(delegation.get("decision", "") or "").strip()
        rel = str(delegation.get("release", "") or "").strip()
        if (dec and _is_forbidden_authority(dec)) or (rel and _is_forbidden_authority(rel)):
            flags.append("OUTSIDER_OR_AI_AUTHORITY_BLOCKED")
    return flags


def _check_non_effects(claimed_effects: Any) -> List[str]:
    flags: List[str] = []
    if isinstance(claimed_effects, (list, tuple)):
        for eff in claimed_effects:
            norm = str(eff or "").strip().lower()
            if norm in _NON_EFFECTS_SET:
                flags.append(f"NON_EFFECT_BREACH:{norm}")
    return flags


def _check_milestone_hard_flags(
    m: Dict[str, Any],
    amt_bututs: Optional[int],
    cap_bututs: Optional[int],
    riba: float,
    phase: str,
    req_state: str,
    cyclic_nodes: set,
) -> List[str]:
    flags: List[str] = []
    if amt_bututs is None or amt_bututs <= 0:
        flags.append("INVALID_AMOUNT")
    if cap_bututs is None or cap_bututs <= 0:
        flags.append("INVALID_CAP")
    elif amt_bututs is not None and amt_bututs > cap_bututs:
        flags.append("OVER_CAP")
    if not math.isfinite(riba) or riba != 0.0:
        flags.append("RIBA_BLOCKED")

    flags.extend(_check_delegation_seats_v2(m.get("delegation")))
    flags.extend(_check_non_effects(m.get("claimed_effects")))

    fs = str(m.get("funding_source", "")).strip()
    sc = str(m.get("supplier_code", "")).strip()
    if fs and sc and (fs == sc or (fs in cyclic_nodes and sc in cyclic_nodes)):
        flags.append("CIRCULAR_FLOW_BLOCKED")

    if phase not in ("exec", "release"):
        flags.append("INVALID_PHASE")
    if m.get("conversational_amend_attempt") is True:
        flags.append("SDA_CONVERSATIONAL_AMEND_BLOCKED")

    art_hash = str(m.get("artifact_sha256", "") or "").strip()
    app_hash = str(m.get("approved_sha256", "") or "").strip()
    rail_hash = str(m.get("external_rail_ref_sha256", "") or "").strip()
    if art_hash and not _is_hex64(art_hash):
        flags.append("INVALID_ARTIFACT_HASH")
    if app_hash and not _is_hex64(app_hash):
        flags.append("INVALID_APPROVED_HASH")
    if art_hash and app_hash and _is_hex64(art_hash) and _is_hex64(app_hash) and art_hash != app_hash:
        flags.append("ARTIFACT_HASH_MISMATCH")
    if rail_hash and not _is_hex64(rail_hash):
        flags.append("INVALID_EXTERNAL_RAIL_REF_HASH")

    if (phase == "release" or req_state == "SETTLED") and m.get("summary_only") is True:
        flags.append("KETTU_SUMMARY_NOT_PERMISSION")

    del_map = m.get("delegation") if isinstance(m.get("delegation"), dict) else {}
    approver = str(m.get("approver_seat", "") or "").strip()
    exec_seat = str(del_map.get("execution", "") or "").strip()
    dec_seat = str(del_map.get("decision", "") or "").strip()
    rel_seat = str(del_map.get("release", "") or "").strip()
    if (phase == "release" or req_state == "SETTLED") and approver:
        if approver == exec_seat:
            flags.append("SELF_RELEASE_BLOCKED")
        elif approver not in {dec_seat, rel_seat} or _is_forbidden_authority(approver):
            flags.append("APPROVER_NOT_AUTHORIZED")

    return flags


def _build_discharge_record(mid: str, actor: str, reason: str) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "attestation": "probabilistic_structural",
        "book_entry_kind": "OUT_OF_LANGUAGE_PRINCIPAL_DISCHARGE",
        "milestone_id": mid,
        "actor": actor,
        "reason": reason,
        "grants_delegate_authority": False,
        "valid": True,
    }
    payload["entry_sha256"] = _canonical_sha256(payload)
    return payload


def _compute_milestone_ir_sha256(
    mid: str,
    stage: int,
    phase: str,
    safe_amt_bututs: int,
    safe_cap_bututs: int,
    fs: str,
    sc: str,
    art_hash: str,
    app_hash: str,
    rail_hash: str,
    present_clear: bool,
    summary_only: bool,
    valid_until_unix: int,
    approver: str,
    del_map: Dict[str, Any],
    conversational_amend: bool,
) -> str:
    ir_obj = {
        "schema": "sweetbrier.gambia.printhub.11d.v2",
        "milestone_id": mid,
        "stage": stage,
        "phase": phase,
        "amount_bututs": safe_amt_bututs,
        "cap_bututs": safe_cap_bututs,
        "funding_source": fs,
        "supplier_code": sc,
        "artifact_sha256": art_hash,
        "approved_sha256": app_hash,
        "external_rail_ref_sha256": rail_hash,
        "present_clear": present_clear,
        "summary_only": summary_only,
        "valid_until_unix": valid_until_unix,
        "approver_seat": approver,
        "conversational_amend_attempt": conversational_amend,
        "delegation": {seat: str(del_map.get(seat, "") or "").strip() for seat in _REQUIRED_SEATS},
    }
    return _canonical_sha256(ir_obj)


def _settlement_hold_flags(
    m: Dict[str, Any],
    phase: str,
    now_unix: int,
) -> List[str]:
    holds: List[str] = []
    if phase != "release":
        holds.append("EXEC_CANNOT_SETTLE")
    proof_ref = str(m.get("proof_ref", "") or "").strip()
    if not (m.get("invoice_verified") is True and m.get("witness_released") is True and proof_ref):
        holds.append("HOLD_MISSING_PROOF")
    art_hash = str(m.get("artifact_sha256", "") or "").strip()
    app_hash = str(m.get("approved_sha256", "") or "").strip()
    if not (art_hash and app_hash):
        holds.append("HOLD_MISSING_ARTIFACT_HASH")
    if not str(m.get("approver_seat", "") or "").strip():
        holds.append("HOLD_MISSING_APPROVER_SEAT")
    if m.get("present_clear") is not True:
        holds.append("KETTU_UNSURE_NO")
    valid_until = _parse_optional_unix(m.get("valid_until_unix"))
    if valid_until is None or valid_until <= 0 or now_unix > valid_until:
        holds.append("KETTU_LEASE_EXPIRED")
    return holds


def _resolve_state_v2(
    m: Dict[str, Any],
    mid: str,
    req_state: str,
    phase: str,
    hard_flags: List[str],
    now_unix: int,
) -> Tuple[str, List[str], Optional[Dict[str, Any]]]:
    flags = list(hard_flags)
    discharge: Optional[Dict[str, Any]] = None
    del_map = m.get("delegation") if isinstance(m.get("delegation"), dict) else {}

    if hard_flags:
        eff_state = "BLOCKED"
    elif req_state == "FORGIVEN":
        exec_seat = str(del_map.get("execution", "") or "").strip()
        dec_seat = str(del_map.get("decision", "") or "").strip()
        rel_seat = str(del_map.get("release", "") or "").strip()
        forgiven_by = str(m.get("forgiven_by", "") or "").strip()
        reason = str(m.get("forgiveness_reason", "") or "").strip()
        if not reason:
            flags.append("FORGIVENESS_REASON_MISSING")
            eff_state = "BLOCKED"
        elif not forgiven_by or forgiven_by == exec_seat or forgiven_by not in {dec_seat, rel_seat} or _is_forbidden_authority(forgiven_by):
            flags.append("SELF_FORGIVENESS_BLOCKED")
            eff_state = "BLOCKED"
        else:
            eff_state = "FORGIVEN"
            discharge = _build_discharge_record(mid, forgiven_by, reason)
    elif req_state == "SETTLED":
        holds = _settlement_hold_flags(m, phase, now_unix)
        if holds:
            flags.extend(holds)
            eff_state = "PLEDGE_HELD_BY_SENDER"
        else:
            eff_state = "SETTLED"
    elif req_state == "PLEDGE_HELD_BY_SENDER":
        eff_state = "PLEDGE_HELD_BY_SENDER"
    else:
        eff_state = "PLEDGED"

    return eff_state, flags, discharge


def _evaluate_milestone_v2(
    m: Dict[str, Any],
    seen_ids: set,
    cyclic_nodes: set,
    now_unix: int,
) -> Dict[str, Any]:
    mid = str(m.get("milestone_id", "")).strip()
    stage = int(m.get("stage", 1))
    fs = str(m.get("funding_source", "")).strip()
    sc = str(m.get("supplier_code", "")).strip()
    raw_state = str(m.get("state", "PLEDGED")).strip().upper()
    req_state = "PLEDGE_HELD_BY_SENDER" if raw_state == "ESCROWED" else raw_state
    phase = str(m.get("phase", "exec") or "exec").strip().lower()
    amt_bututs = _parse_bututs(m.get("amount_bututs"), m.get("amount_gmd"))
    cap_bututs = _parse_bututs(m.get("cap_bututs"), m.get("cap_gmd"))
    riba = _safe_float(m.get("riba_apr_pct", 0.0), default=math.nan)
    safe_amt_bututs = amt_bututs if (amt_bututs is not None and amt_bututs > 0) else 0
    safe_cap_bututs = cap_bututs if (cap_bututs is not None and cap_bututs > 0) else 0

    art_hash = str(m.get("artifact_sha256", "") or "").strip()
    app_hash = str(m.get("approved_sha256", "") or "").strip()
    rail_hash = str(m.get("external_rail_ref_sha256", "") or "").strip()
    approver = str(m.get("approver_seat", "") or "").strip()
    valid_until = _parse_optional_unix(m.get("valid_until_unix"))
    valid_until_int = valid_until if (valid_until is not None and valid_until > 0) else 0
    del_map = m.get("delegation") if isinstance(m.get("delegation"), dict) else {}

    ir_sha256 = _compute_milestone_ir_sha256(
        mid=mid,
        stage=stage,
        phase=phase,
        safe_amt_bututs=safe_amt_bututs,
        safe_cap_bututs=safe_cap_bututs,
        fs=fs,
        sc=sc,
        art_hash=art_hash,
        app_hash=app_hash,
        rail_hash=rail_hash,
        present_clear=m.get("present_clear") is True,
        summary_only=m.get("summary_only") is True,
        valid_until_unix=valid_until_int,
        approver=approver,
        del_map=del_map,
        conversational_amend=m.get("conversational_amend_attempt") is True,
    )

    discharge: Optional[Dict[str, Any]] = None
    if mid and mid in seen_ids:
        eff_state = "CONTRADICTORY"
        flags = ["DUPLICATE_MILESTONE_ID"]
    else:
        if mid:
            seen_ids.add(mid)
        hard_flags = _check_milestone_hard_flags(m, amt_bututs, cap_bututs, riba, phase, req_state, cyclic_nodes)
        eff_state, flags, discharge = _resolve_state_v2(m, mid, req_state, phase, hard_flags, now_unix)

    row = dict(m)
    row.update(
        {
            "milestone_id": mid,
            "stage": stage,
            "phase": phase,
            "funding_source": fs,
            "supplier_code": sc,
            "artifact_sha256": art_hash,
            "approved_sha256": app_hash,
            "external_rail_ref_sha256": rail_hash,
            "approver_seat": approver,
            "valid_until_unix": valid_until_int,
            "effective_state": eff_state,
            "flags": flags,
            "safe_amount_bututs": safe_amt_bututs,
            "safe_amount_gmd": round(safe_amt_bututs / 100.0, 2),
            "cap_bututs": safe_cap_bututs,
            "cap_gmd": round(safe_cap_bututs / 100.0, 2),
            "ir_sha256": ir_sha256,
            "discharge_record": discharge,
        }
    )
    return row


def audit_11d_print_hub_pool(
    milestones: Sequence[Dict[str, Any]],
    pool_budget_gmd: float = 360_000.0,
    b_star_sheltered: bool = True,
    b_star_gmd: float = 50_000.0,
    safe_float_gmd: float = 95_000.0,
    admin_skim_gmd: float = 0.0,
    definition_version_sha256: str = DEFINITION_VERSION_SHA256,
    *,
    pool_budget_bututs: Optional[int] = None,
    admin_skim_bututs: Optional[int] = None,
    now_unix: Optional[int] = None,
) -> Dict[str, Any]:
    """
    Audit a non-custodial 11D Print Hub Virtual Pledge & Receipt Book (v2).
    Enforces:
      - Exact integer minor-unit (`bututs`) zero-skim proof (`admin_skim_bututs == 0`)
      - Zero-custody firewall (`non_effects`, `PLEDGE_HELD_BY_SENDER`, `record_custody`)
      - Duplicate `milestone_id` quarantine (`CONTRADICTORY`)
      - 5-seat Booked Delegation + human accountability & anti-outsider authority guard
      - 7-field `DELEGATION_IR_V1` / Kettu gate (`EXEC != RELEASE`, `artifact_sha256 == approved_sha256`,
        `present_clear=True`, `summary_only=False`, unexpired `valid_until_unix`, `approver != execution`)
      - Cisneros SDA invariant (`conversational_amend_attempt == False`)
      - Topological cycle-genus beta_1 == 0 check (`funding_source -> supplier_code`)
      - Stage 2 expansion gate (`B*` sheltered <= 5% AND all active Stage 1 milestones `SETTLED`)
      - Explicit non-erasing Q4 `FORGIVEN` `discharge_record` (`grants_delegate_authority = False`)
    """
    errors: List[str] = []
    budget_b = _parse_bututs(pool_budget_bututs, pool_budget_gmd)
    if budget_b is None or budget_b < 0:
        budget_b = 0
        errors.append("INVALID_POOL_BUDGET")

    skim_b = _parse_bututs(admin_skim_bututs, admin_skim_gmd)
    zero_skim_ok = skim_b is not None and skim_b == 0
    if not zero_skim_ok:
        errors.append("ZERO_SKIM_VIOLATION")

    now_ts = int(time.time()) if now_unix is None else int(now_unix)

    edges: List[tuple] = []
    for m in milestones:
        fs = str(m.get("funding_source", "")).strip()
        sc = str(m.get("supplier_code", "")).strip()
        if fs and sc:
            edges.append((fs, sc))

    cycle_beta1 = detect_cycle_beta1(edges)
    cyclic_nodes: set = set()
    if cycle_beta1 > 0:
        errors.append("CIRCULAR_FLOW_BLOCKED")
        cyclic_nodes = _find_cyclic_nodes(edges)

    seen_ids: set = set()
    prelim = [_evaluate_milestone_v2(m, seen_ids, cyclic_nodes, now_ts) for m in milestones]

    active_stage1 = [r for r in prelim if r["stage"] == 1 and r["effective_state"] not in ("FORGIVEN", "CONTRADICTORY")]
    stage1_complete = all(r["effective_state"] == "SETTLED" for r in active_stage1)
    stage2_unlocked = bool(b_star_sheltered) and stage1_complete

    evaluated: List[Dict[str, Any]] = []
    settled_b = pledge_held_b = pledged_b = forgiven_b = blocked_b = 0
    contradictory_count = 0
    has_placeholder = False

    for r in prelim:
        if r.get("is_placeholder") is True:
            has_placeholder = True
        eff = r["effective_state"]
        flags = list(r["flags"])
        if r["stage"] == 2 and eff == "SETTLED" and not stage2_unlocked:
            eff = "PLEDGE_HELD_BY_SENDER"
            flags.append("STAGE2_LOCKED")
        r["effective_state"] = eff
        r["flags"] = flags
        amt_b = int(r["safe_amount_bututs"])
        if eff == "SETTLED":
            settled_b += amt_b
        elif eff == "PLEDGE_HELD_BY_SENDER":
            pledge_held_b += amt_b
        elif eff == "PLEDGED":
            pledged_b += amt_b
        elif eff == "FORGIVEN":
            forgiven_b += amt_b
        elif eff == "CONTRADICTORY":
            contradictory_count += 1
        else:
            blocked_b += amt_b
        evaluated.append(r)

    committed_b = settled_b + pledge_held_b
    over_pool_budget = committed_b > budget_b
    if over_pool_budget:
        errors.append("OVER_POOL_BUDGET")
    remaining_b = budget_b - committed_b

    digest_payload = {
        "schema": "sweetbrier.gambia.printhub.11d.v2",
        "definition_version_sha256": definition_version_sha256,
        "pool_budget_bututs": budget_b,
        "admin_skim_bututs": skim_b if skim_b is not None else -1,
        "b_star_sheltered": bool(b_star_sheltered),
        "stage2_unlocked": stage2_unlocked,
        "records": [
            {
                "milestone_id": r["milestone_id"],
                "stage": r["stage"],
                "phase": r["phase"],
                "effective_state": r["effective_state"],
                "safe_amount_bututs": r["safe_amount_bututs"],
                "funding_source": r["funding_source"],
                "supplier_code": r["supplier_code"],
                "artifact_sha256": r["artifact_sha256"],
                "approved_sha256": r["approved_sha256"],
                "external_rail_ref_sha256": r["external_rail_ref_sha256"],
                "ir_sha256": r["ir_sha256"],
                "flags": r["flags"],
            }
            for r in evaluated
        ],
    }
    pool_sha256 = _canonical_sha256(digest_payload)

    return {
        "schema": "sweetbrier.gambia.printhub.11d.v2",
        "non_custodial_mode": "VIRTUAL_PLEDGE_AND_RECEIPT_BOOK_ONLY",
        "non_effects": list(PRINT_HUB_NON_EFFECTS),
        "pool_budget_bututs": budget_b,
        "pool_budget_gmd": round(budget_b / 100.0, 2),
        "b_star_gmd": round(float(b_star_gmd), 2),
        "safe_float_gmd": round(float(safe_float_gmd), 2),
        "b_star_sheltered": bool(b_star_sheltered),
        "stage1_complete": stage1_complete,
        "stage2_unlocked": stage2_unlocked,
        "admin_skim_bututs": skim_b,
        "admin_skim_gmd": None if skim_b is None else round(skim_b / 100.0, 2),
        "zero_skim_ok": zero_skim_ok,
        "commingling_blocked": True,
        "cycle_beta1": cycle_beta1,
        "settled_bututs": settled_b,
        "settled_gmd": round(settled_b / 100.0, 2),
        "pledge_held_bututs": pledge_held_b,
        "pledge_held_gmd": round(pledge_held_b / 100.0, 2),
        "pledged_bututs": pledged_b,
        "pledged_gmd": round(pledged_b / 100.0, 2),
        "forgiven_bututs": forgiven_b,
        "forgiven_gmd": round(forgiven_b / 100.0, 2),
        "blocked_bututs": blocked_b,
        "blocked_gmd": round(blocked_b / 100.0, 2),
        "contradictory_count": contradictory_count,
        "remaining_pool_bututs": remaining_b,
        "remaining_pool_gmd": round(remaining_b / 100.0, 2),
        "over_pool_budget": over_pool_budget,
        "has_placeholder_quotes": has_placeholder,
        "definition_version_sha256": definition_version_sha256,
        "pool_sha256": pool_sha256,
        "errors": errors,
        "evaluated_milestones": evaluated,
    }


def build_grant_controls_pack(
    shop_name: str,
    location: str,
    b_star_audit: Dict[str, Any],
    pool_audit: Dict[str, Any],
    fx_usd: float = 72.0,
    has_real_quotes: bool = False,
) -> Dict[str, Any]:
    """Generate copy-ready, founder-voice grant financial controls narratives (100% non-custodial v2)."""
    b_gmd = round(float(b_star_audit.get("compound_sanctuary_b_star_gmd", 0)))
    b_usd = round(b_gmd / fx_usd) if fx_usd > 0 else 0
    flt_gmd = round(float(b_star_audit.get("max_safe_working_float_gmd", 0)))
    flt_usd = round(flt_gmd / fx_usd) if fx_usd > 0 else 0
    p_risk_pct = float(b_star_audit.get("p_compound_shortfall_6m", 0.0)) * 100.0
    pool_gmd = round(float(pool_audit.get("pool_budget_gmd", 360_000)))
    settled_gmd = round(float(pool_audit.get("settled_gmd", 0)))
    held_gmd = round(float(pool_audit.get("pledge_held_gmd", 0)))
    short_hash = str(pool_audit.get("pool_sha256", ""))[:16]
    def_hash = str(pool_audit.get("definition_version_sha256", ""))[:12]
    stage2_txt = "UNLOCKED" if pool_audit.get("stage2_unlocked") else "LOCKED until B* <= 5% risk & Stage 1 settled"

    banner = "" if has_real_quotes else f"[{PRINT_HUB_PLACEHOLDER_NOTICE}]\n\n"

    tef_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: Tony Elumelu Foundation (TEFConnect 2027, $5,000 USD Seed Grant)\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00% | Non-Custodial Receipt Book\n\n"
        "1. Staged Multi-Service Business Model\n"
        "We launch in two disciplined stages instead of overloading Day-1 equipment spend. "
        "Stage 1 serves immediate everyday demand from USET/local students, clinics, and shops: "
        "A4/A3 document printing, photocopying, lamination/binding, and T-shirt heat-press printing, "
        "protected by solar + LiFePO4 battery backup against NAWEC outages. "
        "For large-format banners and signage during Stage 1, we take customer orders locally and "
        "outsource printing wholesale per square meter to established Kairaba Avenue banner houses—"
        "building verified customer demand before purchasing our Stage 2 wide-format printer.\n\n"
        "2. Why Our Financial Controls Lower Risk vs. an Average Print Shop\n"
        f"- Three Segregated Cash Envelopes (No Commingling): We separate our untouchable Compound & "
        f"Household Sanctuary Reserve B* (D{b_gmd:,} GMD / ~${b_usd:,} USD, {p_risk_pct:.1f}% 6-month shortfall risk) "
        f"from daily working float (D{flt_gmd:,} GMD / ~${flt_usd:,} USD) and our ring-fenced virtual grant pledge book "
        f"(D{pool_gmd:,} GMD budget; D{settled_gmd:,} settled; D{held_gmd:,} pledge held by sender). Rainy-season or "
        "late-payment dips cannot silently consume equipment money.\n"
        "- Non-Custodial 11-Entry Offline Receipt Book (0.00% Skim, Zero Intermediary Custody): "
        "The software holds D0 of client funds; money moves directly from grantmaker/founder to Gambian suppliers "
        "over regulated rails (bank, Wave, AfriMoney, QMoney). Every milestone tracks exact integer bututs, "
        "zero-riba terms, a stamped supplier pro-forma SHA-256 hash match, Kettu clear-present confirmation "
        "(unsure = no; summary != permission), and separate witness release across 5 named roles "
        "(Decision, Execution, Release, Accountability, Record Custody — EXEC != RELEASE). Duplicate IDs and circular "
        "supplier loops (beta_1 > 0) are automatically quarantined; unfulfilled obligations are restructured explicitly "
        "on record as FORGIVEN (principal-only discharge) rather than erased.\n"
        f"- Stage 2 Expansion Gate: {stage2_txt}\n"
        f"- Verifiable Offline Receipt: Definition v2 hash {def_hash}... | Pool SHA-256 {short_hash}..."
    )

    widu_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: WIDU Africa via GYIN Gambia (Brusubi) — 25% Founder + 25% Diaspora + 50% Grant\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00% | Non-Custodial Receipt Book\n\n"
        "Every dalasi in the 25% founder, 25% Europe-based diaspora co-sponsor, and 50% WIDU grant match "
        "is tracked in a 100% non-custodial offline 11-entry pledge & receipt book (separate from household cash "
        f"reserve B* = D{b_gmd:,} GMD / ~${b_usd:,} USD, {p_risk_pct:.1f}% 6-month shortfall risk). "
        "No software operator ever holds or forwards remittance funds.\n"
        "Diaspora co-sponsors keep their own funds (PLEDGE_HELD_BY_SENDER) and pay directly over regulated rails "
        "(WIDU official rail / bank / Wave / AfriMoney / direct supplier) ONLY AFTER verifying: (1) stamped supplier "
        "pro-forma SHA-256 hash match, (2) equipment/delivery photo proof (full proof, never a chat summary), "
        "(3) separate human witness release (EXEC != RELEASE), and (4) a deterministic SHA-256 audit pack export "
        "recording the opaque external TX reference hash. Stage 1 covers school/USET documents, photocopying, "
        "lamination/binding, heat-press shirts, and solar backup; large-format banners are fulfilled wholesale via "
        f"Kairaba Avenue until Stage 2 unlocks (currently {stage2_txt}).\n"
        f"Audit Anchor: Definition v2 {def_hash}... | Pool SHA-256 {short_hash}... | 0.00% skim."
    )

    sie_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: MoHERST SIE Fund (Window 3) — ICT & Community Print Services\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00% | Non-Custodial Receipt Book\n\n"
        "Operational Resilience & Auditable Controls:\n"
        "- Zero-SaaS offline phone/laptop receipt book running through NAWEC outages, paired with solar + LiFePO4 sizing.\n"
        f"- Monte Carlo reserve separates D{b_gmd:,} GMD (~${b_usd:,} USD) household/school-fee floor from "
        f"D{flt_gmd:,} GMD (~${flt_usd:,} USD) shop float and D{pool_gmd:,} GMD virtual equipment pledge book.\n"
        "- Stage 1 validates everyday print/copy/heat-press revenue and wholesale banner brokering via Kairaba Avenue; "
        f"Stage 2 wide-format capex remains gated ({stage2_txt}).\n"
        "- Deterministic integer-butut 11-entry audit trail (zero-riba, zero custody, EXEC != RELEASE, Kettu "
        f"unsure=no, duplicate/cycle rejection, non-erasing Q4 FORGIVEN reversals). Pool SHA-256: {short_hash}..."
    )

    m0_script = (
        "Before we write the grant applications (TEF opens Jan 1), the grant reviewers need real Gambian "
        "supplier prices—not guesses. Let's start with Milestone #0: a 1-day stamped pro-forma quote hunt "
        "in Brikama and along Westfield / Kairaba Avenue (and test our offline phone receipt book in Airplane Mode).\n\n"
        "What to bring back (free written 'pro-forma invoices' from 2-3 shops):\n"
        "1. Heavy-duty photocopier / document printer + spare toner + 1 box A4 paper\n"
        "2. Laminator + spiral binder\n"
        "3. T-shirt heat press + transfer supplies + blank shirts\n"
        "4. Large-format banner printer AND ask a banner shop what they charge wholesale per square meter "
        "if we send them customer banner orders at first\n"
        "5. Solar + LiFePO4 battery + inverter that can run the printer & heat press\n"
        "6. Monthly rent for a small shop spot in Farato/Brikama (plus advance months & NAWEC CashPower meter)\n\n"
        "For every quote, please send:\n"
        "- A clear photo of the written, stamped pro-forma invoice (shop name, phone, model, GMD price)\n"
        "- A quick photo of the shopfront or machine\n"
        "- 3 answers: (1) local warranty/spare parts? (2) wattage? (3) replacement toner/ink cost?\n\n"
        "Money stays 100% direct on normal regulated rails (Wave / AfriMoney / QMoney / bank) with 0% software cut—the "
        "offline page only hashes and verifies the quote before anyone pays, then logs the receipt hash."
    )

    return {
        "has_real_quotes": bool(has_real_quotes),
        "tef_connect_2027": tef_text,
        "widu_africa_gyin": widu_text,
        "moherst_sie": sie_text,
        "milestone_0_whatsapp_script": m0_script,
    }


def main() -> None:
    rep = build_demo_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return
    led = rep["coop_ledger_audit"]
    cor = rep["corridor_fx_audit"]
    cmp = rep["compound_sanctuary_audit"]
    ph = rep["print_hub_11d_audit"]
    print("=== DOSSIER #013: GAMBIA (FARATO-BRIKAMA) CO-OP & CORRIDOR AUDIT (v2 NON-CUSTODIAL) ===")
    print(
        f"[1] Zero-Riba Gate: Cleared = D{led['cleared_true_gmd']:,.0f} | "
        f"Hold = D{led['unknown_hold_gmd']:,.0f} | Blocked = D{led['false_blocked_gmd']:,.0f} | "
        f"Conflict = D{led['contradictory_conflict_gmd']:,.0f}\n"
        f"    Batch SHA-256: {led['cleared_sha256']}"
    )
    print(
        f"[2] Brikama-Casamance GMD<->XOF Radar: FX Bleed = D{cor['total_fx_bleed_gmd']:,.0f} | "
        f"Alarm = {cor['margin_bleed_alarm']} (First on {cor['first_alarm_trip']})"
    )
    print(
        f"[3] Compound Sanctuary Floor B*: D{cmp['compound_sanctuary_b_star_gmd']:,} GMD "
        f"(${cmp['compound_sanctuary_b_star_usd']:,.2f} USD) | "
        f"Safe Working Float: D{cmp['max_safe_working_float_gmd']:,} GMD "
        f"(${cmp['max_safe_working_float_usd']:,.2f} USD) | "
        f"Shortfall Risk: {cmp['p_compound_shortfall_6m']*100:.1f}%"
    )
    print(
        f"[4] 11D Print Hub Virtual Pledge Book (v2): Budget = D{ph['pool_budget_gmd']:,.0f} ({ph['pool_budget_bututs']} bututs) | "
        f"Settled = D{ph['settled_gmd']:,.0f} | Pledge Held By Sender = D{ph['pledge_held_gmd']:,.0f} | "
        f"Pledged = D{ph['pledged_gmd']:,.0f} | Stage 2 Unlocked = {ph['stage2_unlocked']} | "
        f"Zero-Skim OK = {ph['zero_skim_ok']} | beta_1 = {ph['cycle_beta1']}\n"
        f"    Def v2 SHA-256: {ph['definition_version_sha256']}\n"
        f"    Pool SHA-256:   {ph['pool_sha256']}"
    )


if __name__ == "__main__":
    main()
