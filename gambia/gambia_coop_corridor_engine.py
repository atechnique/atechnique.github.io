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
    return {
        "dossier": "013-gambia-kombo-coop",
        "attestation": "probabilistic_structural",
        "coop_ledger_audit": audit_coop_ledger(demo_entries),
        "corridor_fx_audit": audit_corridor_fx_cusum(demo_trips),
        "compound_sanctuary_audit": solve_compound_sanctuary_buffer(),
    }


def main() -> None:
    rep = build_demo_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return
    led = rep["coop_ledger_audit"]
    cor = rep["corridor_fx_audit"]
    cmp = rep["compound_sanctuary_audit"]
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


if __name__ == "__main__":
    main()
