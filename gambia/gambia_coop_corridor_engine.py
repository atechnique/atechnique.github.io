#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Farato-Brikama Co-op, GMD-CFA Corridor & Grant Readiness Engine (`gambia_coop_corridor_engine.py`)
Attestation: probabilistic_structural | 100% Zero-Dependency Offline Python 3

Implements three operational & financial safeguards for partner enterprises in
Farato & Brikama (West Coast Region, The Gambia):

1. Belnap 4-State Zero-Riba Osusu, Shop & Diaspora Milestone Escrow Gate:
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

Run:
    python3 gambia_coop_corridor_engine.py
    python3 gambia_coop_corridor_engine.py --json
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from typing import Any, Dict, List, Optional, Sequence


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


def classify_entry_belnap(
    entry: Dict[str, Any],
    seen_receipt_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """Classify a co-op, osusu, or diaspora-escrow entry into Belnap {TRUE, FALSE, UNKNOWN, CONTRADICTORY}."""
    rid = str(entry.get("receipt_id", "")).strip()
    party = str(entry.get("party_code", "")).strip()
    mode = str(entry.get("contract_mode", "osusu_share")).strip()

    raw_amt = entry.get("amount_gmd")
    if raw_amt is None:
        raise ValueError("amount_gmd is required.")
    amt = float(raw_amt)
    if not math.isfinite(amt) or amt <= 0.0:
        return {
            "receipt_id": rid,
            "belnap": "CONTRADICTORY",
            "reason": "Corrupted, zero, or negative Dalasi (GMD) amount—quarantined.",
            "cleared": False,
        }

    if seen_receipt_ids is not None and rid and rid in seen_receipt_ids:
        return {
            "receipt_id": rid,
            "belnap": "CONTRADICTORY",
            "reason": f"Duplicate receipt tag '{rid}'—quarantined against double-payout.",
            "cleared": False,
        }

    cap = entry.get("budget_cap_gmd")
    if cap is not None:
        cap_f = float(cap)
        if not math.isfinite(cap_f) or cap_f <= 0.0:
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": "Invalid or non-positive milestone budget cap—quarantined.",
                "cleared": False,
            }
    else:
        cap_f = None

    riba_apr = entry.get("riba_apr_pct", 0.0)
    if riba_apr is not None:
        riba_f = float(riba_apr)
        if not math.isfinite(riba_f) or riba_f < 0.0 or riba_f > 500.0:
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": "Corrupted interest/markup field—quarantined.",
                "cleared": False,
            }
    else:
        riba_f = 0.0

    # FALSE (F): Riba interest (>0%) or over milestone budget cap
    if riba_f > 0.0 or mode == "interest_loan":
        return {
            "receipt_id": rid,
            "belnap": "FALSE",
            "reason": (
                f"Interest-bearing debt ({riba_f:.1f}% APR) blocked under zero-riba co-op rule—"
                "re-quote as fixed Murabaha cost-plus or Mudarabah profit-share."
            ),
            "cleared": False,
        }

    if cap_f is not None and amt > cap_f:
        return {
            "receipt_id": rid,
            "belnap": "FALSE",
            "reason": f"Amount D{amt:,.0f} exceeds approved cap D{cap_f:,.0f}—trim quote or split milestone.",
            "cleared": False,
        }

    # UNKNOWN (0): Missing verification inputs (never guess!)
    invoice_ok = entry.get("invoice_verified")
    missing: List[str] = []
    if not rid:
        missing.append("receipt tag")
    if not party:
        missing.append("member/supplier code")
    if cap_f is None:
        missing.append("approved milestone cap")
    if invoice_ok is not True:
        missing.append("supplier invoice / milestone photo proof")

    if missing:
        return {
            "receipt_id": rid,
            "belnap": "UNKNOWN",
            "reason": "Hold in escrow—missing: " + ", ".join(missing) + ".",
            "cleared": False,
        }

    if seen_receipt_ids is not None and rid:
        seen_receipt_ids.add(rid)

    return {
        "receipt_id": rid,
        "belnap": "TRUE",
        "reason": f"Zero-riba verified ({mode}, D{amt:,.0f} <= D{cap_f:,.0f} cap, proof attached).",
        "cleared": True,
    }


def audit_coop_ledger(entries: Sequence[Dict[str, Any]]) -> Dict[str, Any]:
    """Audit a batch of co-op/escrow entries and compute a SHA-256 receipt over cleared TRUE items."""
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
        pool_budget_gmd=360_000.0,
        b_star_sheltered=b_audit["is_compound_sheltered"],
        b_star_gmd=b_audit["compound_sanctuary_b_star_gmd"],
        safe_float_gmd=b_audit["max_safe_working_float_gmd"],
        admin_skim_gmd=0.0,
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
# 4. Ring-Fenced 11D Print Hub Project Pool & Grant Controls Pack
# ---------------------------------------------------------------------------
PRINT_HUB_PLACEHOLDER_NOTICE = (
    "SAMPLE PLACEHOLDER — Swap all default GMD figures with actual stamped "
    "pro-forma invoices from Brikama / Westfield / Kairaba Ave suppliers before submitting."
)

PRINT_HUB_DEFINITION_V1: Dict[str, Any] = {
    "schema": "sweetbrier.gambia.printhub.11d.v1",
    "zero_riba_required": True,
    "admin_skim_allowed_gmd": 0.0,
    "commingling_allowed": False,
    "settlement_requires": ["invoice_verified", "witness_released", "proof_ref"],
    "delegation_seats_required": ["decision", "execution", "release", "accountability", "custody"],
    "non_human_accountability_blocked": True,
    "stage2_requires": ["b_star_sheltered_le_5pct", "all_active_stage1_settled"],
    "forgiveness_requires": ["non_execution_authority", "forgiveness_reason"],
    "cycle_beta1_must_equal": 0,
}

DEFINITION_VERSION_SHA256: str = hashlib.sha256(
    json.dumps(PRINT_HUB_DEFINITION_V1, sort_keys=True, separators=(",", ":")).encode("utf-8")
).hexdigest()

_DEFAULT_DELEGATION: Dict[str, str] = {
    "decision": "FOUNDER-LEAD",
    "execution": "SHOP-OPERATOR",
    "release": "COOP-WITNESS",
    "accountability": "FOUNDER-LEAD",
    "custody": "SHARED-11D-BOOK",
}

DEFAULT_PRINT_HUB_MILESTONES: List[Dict[str, Any]] = [
    {
        "milestone_id": "M0-QUOTES",
        "title": "Milestone #0: Kairaba Ave & Brikama Stamped Quote Hunt",
        "stage": 0,
        "funding_source": "MICRO-BOUNTY-M0",
        "supplier_code": "SCOUT-TEAM-FB",
        "amount_gmd": 2_500.0,
        "cap_gmd": 3_000.0,
        "riba_apr_pct": 0.0,
        "state": "ESCROWED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
    {
        "milestone_id": "S1-COPIER",
        "title": "Stage 1: Heavy-Duty A4/A3 Copier + Spare Toner + Paper Float",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "KAIRABA-OFFICE-01",
        "amount_gmd": 95_000.0,
        "cap_gmd": 105_000.0,
        "riba_apr_pct": 0.0,
        "state": "PLEDGED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
    {
        "milestone_id": "S1-FINISH",
        "title": "Stage 1: Laminator + Spiral Comb Binder (School/USET Core)",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "WESTFIELD-STAT-02",
        "amount_gmd": 22_000.0,
        "cap_gmd": 25_000.0,
        "riba_apr_pct": 0.0,
        "state": "PLEDGED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
    {
        "milestone_id": "S1-HEATPRESS",
        "title": "Stage 1: T-Shirt Heat Press + Sublimation Starter + Blank Tees",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "FAJARA-APPAREL-03",
        "amount_gmd": 58_000.0,
        "cap_gmd": 65_000.0,
        "riba_apr_pct": 0.0,
        "state": "PLEDGED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
    {
        "milestone_id": "S1-SOLAR",
        "title": "Stage 1: Solar + LiFePO4 Battery + Inverter Backup (NAWEC Shield)",
        "stage": 1,
        "funding_source": "TEF-GRANT-2027",
        "supplier_code": "BRIKAMA-SOLAR-04",
        "amount_gmd": 115_000.0,
        "cap_gmd": 125_000.0,
        "riba_apr_pct": 0.0,
        "state": "PLEDGED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
    {
        "milestone_id": "S2-BANNER",
        "title": "Stage 2: Large-Format Banner & Vinyl Printer (Outsource Wholesale First)",
        "stage": 2,
        "funding_source": "WIDU-MATCH-2027",
        "supplier_code": "KAIRABA-MEDIA-05",
        "amount_gmd": 180_000.0,
        "cap_gmd": 200_000.0,
        "riba_apr_pct": 0.0,
        "state": "PLEDGED",
        "invoice_verified": False,
        "witness_released": False,
        "proof_ref": "",
        "is_placeholder": True,
        "delegation": dict(_DEFAULT_DELEGATION),
        "forgiven_by": None,
        "forgiveness_reason": "",
    },
]

_REQUIRED_SEATS = ("decision", "execution", "release", "accountability", "custody")
_FORBIDDEN_ACCOUNTABILITY = {"", "ai", "llm", "bot", "agent", "model", "llm-agent", "ai-agent", "none", "n/a", "unnamed"}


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
        if not src or not dst:
            continue
        nodes.add(src)
        nodes.add(dst)
        if src == dst:
            self_loops += 1
        adj.setdefault(src, []).append(dst)

    # Kahn's topological sort counts nodes participating in directed cycles
    in_deg: Dict[str, int] = {n: 0 for n in nodes}
    for u, nbrs in adj.items():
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
    # At least 1 cycle whenever cyclic_nodes > 0 or self_loops > 0
    return max(1, self_loops + (1 if cyclic_nodes > 0 else 0))


def _check_delegation_seats(delegation: Any) -> List[str]:
    flags: List[str] = []
    if not isinstance(delegation, dict):
        return ["DELEGATION_MISSING"]
    for seat in _REQUIRED_SEATS:
        val = str(delegation.get(seat, "") or "").strip()
        if not val:
            flags.append(f"DELEGATION_SEAT_MISSING:{seat}")
    acct = str(delegation.get("accountability", "") or "").strip().lower()
    if acct in _FORBIDDEN_ACCOUNTABILITY or acct.startswith("llm-") or acct.startswith("ai-"):
        flags.append("ACCOUNTABILITY_INVALID_SEAT")
    return flags


def audit_11d_print_hub_pool(
    milestones: Sequence[Dict[str, Any]],
    pool_budget_gmd: float = 360_000.0,
    b_star_sheltered: bool = True,
    b_star_gmd: float = 50_000.0,
    safe_float_gmd: float = 95_000.0,
    admin_skim_gmd: float = 0.0,
    definition_version_sha256: str = DEFINITION_VERSION_SHA256,
) -> Dict[str, Any]:
    """
    Audit a ring-fenced 11D Print Hub Grant / Diaspora Milestone Pool.
    Enforces:
      - Exact cent zero-skim proof (admin_skim_gmd == 0)
      - Duplicate milestone_id quarantine (CONTRADICTORY)
      - 5-seat Booked Delegation + human accountability guard
      - Zero-riba, positive finite amount, and approved cap checks
      - Invoice + witness release + proof_ref gate (clamps unverified SETTLED -> ESCROWED)
      - Topological cycle-genus beta_1 == 0 check (funding_source -> supplier_code)
      - Stage 2 expansion gate (B* sheltered <= 5% AND all active Stage 1 milestones SETTLED)
      - Explicit non-erasing Axis 11 FORGIVEN discharge (no self-forgiveness, reason required)
    """
    errors: List[str] = []
    zero_skim_ok = math.isfinite(float(admin_skim_gmd)) and round(float(admin_skim_gmd) * 100) == 0
    if not zero_skim_ok:
        errors.append("ZERO_SKIM_VIOLATION")

    # Build flow graph for cycle detection (funding_source -> supplier_code)
    seen_ids: set = set()
    edges: List[tuple] = []
    for m in milestones:
        fs = str(m.get("funding_source", "")).strip()
        sc = str(m.get("supplier_code", "")).strip()
        if fs and sc:
            edges.append((fs, sc))

    cycle_beta1 = detect_cycle_beta1(edges)
    # Identify nodes participating in any cycle so only affected edges/rows get flagged
    cyclic_nodes: set = set()
    if cycle_beta1 > 0:
        errors.append("CIRCULAR_FLOW_BLOCKED")
        adj_map: Dict[str, set] = {}
        all_nodes: set = set()
        for u, v in edges:
            all_nodes.add(u)
            all_nodes.add(v)
            adj_map.setdefault(u, set()).add(v)
        for node in all_nodes:
            # BFS/DFS to check if node can reach itself
            stack = list(adj_map.get(node, ()))
            visited: set = set()
            while stack:
                cur = stack.pop()
                if cur == node:
                    cyclic_nodes.add(node)
                    break
                if cur not in visited:
                    visited.add(cur)
                    stack.extend(adj_map.get(cur, ()))

    # First pass: evaluate Stage 0/1/2 rows independently of Stage 2 lock
    prelim: List[Dict[str, Any]] = []
    for m in milestones:
        mid = str(m.get("milestone_id", "")).strip()
        stage = int(m.get("stage", 1))
        fs = str(m.get("funding_source", "")).strip()
        sc = str(m.get("supplier_code", "")).strip()
        req_state = str(m.get("state", "PLEDGED")).strip().upper()
        delegation = m.get("delegation")
        proof_ref = str(m.get("proof_ref", "") or "").strip()
        invoice_ok = m.get("invoice_verified") is True
        witness_ok = m.get("witness_released") is True
        forgiven_by = str(m.get("forgiven_by", "") or "").strip()
        forgiveness_reason = str(m.get("forgiveness_reason", "") or "").strip()
        flags: List[str] = []

        raw_amt = m.get("amount_gmd")
        try:
            amt = float(raw_amt) if raw_amt is not None else math.nan
        except (TypeError, ValueError):
            amt = math.nan
        raw_cap = m.get("cap_gmd")
        try:
            cap = float(raw_cap) if raw_cap is not None else math.nan
        except (TypeError, ValueError):
            cap = math.nan
        raw_riba = m.get("riba_apr_pct", 0.0)
        try:
            riba = float(raw_riba) if raw_riba is not None else 0.0
        except (TypeError, ValueError):
            riba = math.nan

        if mid and mid in seen_ids:
            flags.append("DUPLICATE_MILESTONE_ID")
            eff_state = "CONTRADICTORY"
            safe_amt = amt if (math.isfinite(amt) and amt > 0) else 0.0
            row = dict(m)
            row.update({"effective_state": eff_state, "flags": flags, "safe_amount_gmd": round(safe_amt, 2)})
            prelim.append(row)
            continue
        if mid:
            seen_ids.add(mid)

        # Numeric, zero-riba, and cap validation
        if not math.isfinite(amt) or amt <= 0.0:
            flags.append("INVALID_AMOUNT")
        if not math.isfinite(cap) or cap <= 0.0:
            flags.append("INVALID_CAP")
        elif math.isfinite(amt) and amt > cap:
            flags.append("OVER_CAP")
        if not math.isfinite(riba) or riba != 0.0:
            flags.append("RIBA_BLOCKED")

        # Delegation & accountability checks
        flags.extend(_check_delegation_seats(delegation))

        # Cycle check
        if fs and sc and (fs == sc or (fs in cyclic_nodes and sc in cyclic_nodes)):
            flags.append("CIRCULAR_FLOW_BLOCKED")

        if any(
            f.startswith(("INVALID_", "OVER_CAP", "RIBA_BLOCKED", "DELEGATION_", "ACCOUNTABILITY_", "CIRCULAR_FLOW_BLOCKED"))
            for f in flags
        ):
            eff_state = "BLOCKED"
        elif req_state == "FORGIVEN":
            exec_seat = str((delegation or {}).get("execution", "") or "").strip()
            dec_seat = str((delegation or {}).get("decision", "") or "").strip()
            rel_seat = str((delegation or {}).get("release", "") or "").strip()
            if not forgiveness_reason:
                flags.append("FORGIVENESS_REASON_MISSING")
                eff_state = "BLOCKED"
            elif not forgiven_by or forgiven_by == exec_seat or forgiven_by not in {dec_seat, rel_seat}:
                flags.append("SELF_FORGIVENESS_BLOCKED")
                eff_state = "BLOCKED"
            else:
                eff_state = "FORGIVEN"
        elif req_state == "SETTLED":
            if invoice_ok and witness_ok and proof_ref:
                eff_state = "SETTLED"
            else:
                flags.append("HOLD_MISSING_PROOF")
                eff_state = "ESCROWED"
        elif req_state == "ESCROWED":
            eff_state = "ESCROWED"
        else:
            eff_state = "PLEDGED"

        safe_amt = amt if (math.isfinite(amt) and amt > 0.0) else 0.0
        row = dict(m)
        row.update(
            {
                "stage": stage,
                "effective_state": eff_state,
                "flags": flags,
                "safe_amount_gmd": round(safe_amt, 2),
            }
        )
        prelim.append(row)

    # Check Stage 2 expansion gate: B* sheltered AND all active (non-FORGIVEN, non-quarantined duplicate) Stage 1 rows SETTLED
    active_stage1 = [r for r in prelim if r["stage"] == 1 and r["effective_state"] not in ("FORGIVEN", "CONTRADICTORY")]
    stage1_complete = all(r["effective_state"] == "SETTLED" for r in active_stage1)
    stage2_unlocked = bool(b_star_sheltered) and stage1_complete

    # Second pass: apply Stage 2 lock if gate is closed
    evaluated: List[Dict[str, Any]] = []
    settled_gmd = escrowed_gmd = pledged_gmd = forgiven_gmd = blocked_gmd = 0.0
    contradictory_count = 0
    has_placeholder = False

    for r in prelim:
        if r.get("is_placeholder") is True:
            has_placeholder = True
        eff = r["effective_state"]
        flags = list(r["flags"])
        if r["stage"] == 2 and eff == "SETTLED" and not stage2_unlocked:
            eff = "ESCROWED"
            flags.append("STAGE2_LOCKED")
        r["effective_state"] = eff
        r["flags"] = flags
        amt = float(r["safe_amount_gmd"])
        if eff == "SETTLED":
            settled_gmd += amt
        elif eff == "ESCROWED":
            escrowed_gmd += amt
        elif eff == "PLEDGED":
            pledged_gmd += amt
        elif eff == "FORGIVEN":
            forgiven_gmd += amt
        elif eff == "CONTRADICTORY":
            contradictory_count += 1
        else:
            blocked_gmd += amt
        evaluated.append(r)

    committed_gmd = settled_gmd + escrowed_gmd
    over_pool_budget = committed_gmd > float(pool_budget_gmd)
    if over_pool_budget:
        errors.append("OVER_POOL_BUDGET")
    remaining_pool_gmd = float(pool_budget_gmd) - committed_gmd

    digest_payload = {
        "definition_version_sha256": definition_version_sha256,
        "pool_budget_gmd": round(float(pool_budget_gmd), 2),
        "admin_skim_gmd": round(float(admin_skim_gmd), 2),
        "b_star_sheltered": bool(b_star_sheltered),
        "stage2_unlocked": stage2_unlocked,
        "records": [
            {
                "milestone_id": r.get("milestone_id"),
                "stage": r.get("stage"),
                "effective_state": r.get("effective_state"),
                "safe_amount_gmd": r.get("safe_amount_gmd"),
                "funding_source": r.get("funding_source"),
                "supplier_code": r.get("supplier_code"),
                "flags": r.get("flags"),
            }
            for r in evaluated
        ],
    }
    pool_sha256 = hashlib.sha256(
        json.dumps(digest_payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    return {
        "pool_budget_gmd": round(float(pool_budget_gmd), 2),
        "b_star_gmd": round(float(b_star_gmd), 2),
        "safe_float_gmd": round(float(safe_float_gmd), 2),
        "b_star_sheltered": bool(b_star_sheltered),
        "stage1_complete": stage1_complete,
        "stage2_unlocked": stage2_unlocked,
        "admin_skim_gmd": round(float(admin_skim_gmd), 2),
        "zero_skim_ok": zero_skim_ok,
        "commingling_blocked": True,
        "cycle_beta1": cycle_beta1,
        "settled_gmd": round(settled_gmd, 2),
        "escrowed_gmd": round(escrowed_gmd, 2),
        "pledged_gmd": round(pledged_gmd, 2),
        "forgiven_gmd": round(forgiven_gmd, 2),
        "blocked_gmd": round(blocked_gmd, 2),
        "contradictory_count": contradictory_count,
        "remaining_pool_gmd": round(remaining_pool_gmd, 2),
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
    """Generate copy-ready, founder-voice grant financial controls narratives."""
    b_gmd = round(float(b_star_audit.get("compound_sanctuary_b_star_gmd", 0)))
    b_usd = round(b_gmd / fx_usd) if fx_usd > 0 else 0
    flt_gmd = round(float(b_star_audit.get("max_safe_working_float_gmd", 0)))
    flt_usd = round(flt_gmd / fx_usd) if fx_usd > 0 else 0
    p_risk_pct = float(b_star_audit.get("p_compound_shortfall_6m", 0.0)) * 100.0
    pool_gmd = round(float(pool_audit.get("pool_budget_gmd", 360_000)))
    settled_gmd = round(float(pool_audit.get("settled_gmd", 0)))
    escrowed_gmd = round(float(pool_audit.get("escrowed_gmd", 0)))
    short_hash = str(pool_audit.get("pool_sha256", ""))[:16]
    def_hash = str(pool_audit.get("definition_version_sha256", ""))[:12]
    stage2_txt = "UNLOCKED" if pool_audit.get("stage2_unlocked") else "LOCKED until B* <= 5% risk & Stage 1 settled"

    banner = ""
    if not has_real_quotes:
        banner = (
            f"[{PRINT_HUB_PLACEHOLDER_NOTICE}]\n\n"
        )

    tef_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: Tony Elumelu Foundation (TEFConnect 2027, $5,000 USD Seed Grant)\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00%\n\n"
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
        f"from daily working float (D{flt_gmd:,} GMD / ~${flt_usd:,} USD) and our ring-fenced grant equipment pool "
        f"(D{pool_gmd:,} GMD budget; D{settled_gmd:,} settled; D{escrowed_gmd:,} escrowed). Rainy-season or "
        "late-payment dips cannot silently consume equipment money.\n"
        "- Receipt-Gated 11-Entry Offline Book (0.00% Skim): Every payout requires a unique receipt ID, "
        "zero-riba terms, a stamped supplier pro-forma invoice, and separate witness release across 5 named roles "
        "(Decision, Execution, Release, Accountability, Custody). Duplicate IDs and circular supplier loops "
        "(beta_1 > 0) are automatically quarantined; unfulfilled obligations are restructured explicitly on record "
        "as FORGIVEN rather than erased.\n"
        f"- Stage 2 Expansion Gate: {stage2_txt}\n"
        f"- Verifiable Offline Receipt: Definition v1 hash {def_hash}... | Pool SHA-256 {short_hash}..."
    )

    widu_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: WIDU Africa via GYIN Gambia (Brusubi) — 25% Founder + 25% Diaspora + 50% Grant\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00%\n\n"
        "Every dalasi in the 25% founder, 25% Europe-based diaspora co-sponsor, and 50% WIDU grant match "
        "sits in a ring-fenced, milestone-locked offline 11-entry ledger (zero commingling with household cash "
        f"reserve B* = D{b_gmd:,} GMD / ~${b_usd:,} USD, {p_risk_pct:.1f}% 6-month shortfall risk).\n"
        "Diaspora co-sponsors can verify each milestone without traveling: no tranche flips from ESCROWED to "
        "SETTLED without (1) stamped supplier pro-forma invoice, (2) equipment/delivery photo proof, "
        "(3) separate witness release, and (4) a deterministic SHA-256 audit pack export. "
        "Stage 1 covers school/USET documents, photocopying, lamination/binding, heat-press shirts, and solar backup; "
        "large-format banners are fulfilled wholesale via Kairaba Avenue until Stage 2 unlocks "
        f"(currently {stage2_txt}).\n"
        f"Audit Anchor: Definition {def_hash}... | Pool SHA-256 {short_hash}... | 0.00% skim."
    )

    sie_text = (
        f"{banner}{shop_name} — {location}\n"
        "TARGET: MoHERST SIE Fund (Window 3) — ICT & Community Print Services\n"
        "OWNERSHIP: 100% Gambian founder-owned | Platform / Admin Skim: 0.00%\n\n"
        "Operational Resilience & Auditable Controls:\n"
        f"- Zero-SaaS offline phone/laptop ledger running through NAWEC outages, paired with solar + LiFePO4 sizing.\n"
        f"- Monte Carlo cash buffer separates D{b_gmd:,} GMD (~${b_usd:,} USD) household/school-fee floor from "
        f"D{flt_gmd:,} GMD (~${flt_usd:,} USD) shop float and D{pool_gmd:,} GMD equipment pool.\n"
        "- Stage 1 validates everyday print/copy/heat-press revenue and wholesale banner brokering via Kairaba Avenue; "
        f"Stage 2 wide-format capex remains gated ({stage2_txt}).\n"
        f"- Deterministic 11-entry audit trail (zero-riba, duplicate/cycle rejection, non-erasing FORGIVEN reversals). "
        f"Pool SHA-256: {short_hash}..."
    )

    m0_script = (
        "Before we write the grant applications (TEF opens Jan 1), the grant reviewers need real Gambian "
        "supplier prices—not guesses. So I'd like to hire you for our very first paid job (Milestone #0): "
        "a 1-day quote hunt in Brikama and along Westfield / Kairaba Avenue.\n\n"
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
        "Once you send the stamped quote photos, I'll release D[AMOUNT] for your transport + scouting work "
        "right away, and we'll put your real numbers straight into the grant budget."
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
    print("=== DOSSIER #013: GAMBIA (FARATO-BRIKAMA) CO-OP & CORRIDOR AUDIT ===")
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
        f"[4] 11D Print Hub Pool: Budget = D{ph['pool_budget_gmd']:,.0f} | "
        f"Settled = D{ph['settled_gmd']:,.0f} | Escrowed = D{ph['escrowed_gmd']:,.0f} | "
        f"Pledged = D{ph['pledged_gmd']:,.0f} | Stage 2 Unlocked = {ph['stage2_unlocked']} | "
        f"Zero-Skim OK = {ph['zero_skim_ok']} | beta_1 = {ph['cycle_beta1']}\n"
        f"    Pool SHA-256: {ph['pool_sha256']}"
    )


if __name__ == "__main__":
    main()
