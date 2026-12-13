#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Winnipeg Independent Cafe & Micro-Roaster Margin + Winter Reserve Engine (`winnipeg_cafe_engine.py`)
Attestation: probabilistic_structural | 100% Zero-Dependency Offline Python 3

Implements two practical tools for Winnipeg specialty coffee shops and micro-roasters:

1. Supplier Cost-Creep vs. -30C Blizzard Radar (Sequential Page's CUSUM + Transient Blip Shield):
   - Distinguishes a isolated 1-day winter blizzard / holiday foot-traffic drop from a
     persistent supplier price hike (oat milk, dairy, cups/lids, green-bean freight) or
     bar milk/espresso dial-in waste bleed.

2. Two Winter Cash Envelopes Solver (`B*` in CAD via Mulberry32(42) 1,000-World Weibull Sim):
   - Models Winnipeg Jan/Feb cold-snap walk-in revenue dips, biweekly barista payroll +
     rent + Manitoba Hydro, wholesale cafe net-30 payment delays, and heavy-tailed
     Weibull(k=0.75) commercial espresso boiler / grinder / roaster repairs.
   - Splits total cash on hand into:
       * Envelope 1: Untouchable Winter Payroll, Rent & Boiler Floor `B*` (<=5% shortfall)
       * Envelope 2: Safe Green-Bean Pallet & Equipment Working Capital (`max(0, Cash - B*)`)

Run:
    python3 winnipeg_cafe_engine.py
    python3 winnipeg_cafe_engine.py --json
"""
from __future__ import annotations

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


def audit_cafe_daily_margins(
    daily_net_cad: Sequence[float],
    baseline_days: int = 12,
) -> Dict[str, Any]:
    """
    Separate isolated 1-day winter weather blips from permanent supplier cost hikes
    using baseline median/MAD +Winsorized lower-sided Page's Tabular CUSUM.
    """
    vals = [float(x) for x in daily_net_cad]
    if len(vals) < 10 or any(not math.isfinite(v) for v in vals):
        raise ValueError("Require at least 10 finite daily/weekly observations.")

    b_n = min(max(5, baseline_days), len(vals) // 2)
    base = sorted(vals[:b_n])
    mu0 = base[b_n // 2]
    abs_devs = sorted(abs(v - mu0) for v in base)
    mad = abs_devs[b_n // 2]
    sigma = max(12.0, 1.4826 * mad, 0.035 * abs(mu0))

    slack_k = 0.5 * sigma
    thresh_h = 4.0 * sigma
    # Clamp single-day shock contribution at 2.8*sigma so a 1-day -35C blizzard cannot trip H=4.0*sigma alone!
    max_single_step = 2.8 * sigma

    cusum_neg = 0.0
    weather_blip_days: List[int] = []
    first_bleed_day: Optional[int] = None
    streak = 0

    for idx, v in enumerate(vals):
        day_num = idx + 1
        drop = mu0 - v
        step_contrib = min(max_single_step, max(-2.0 * sigma, drop - slack_k))
        cusum_neg = max(0.0, cusum_neg + step_contrib)

        if drop > 1.5 * sigma:
            streak += 1
        else:
            if streak == 1 and len(weather_blip_days) < 10 and (idx > 0 and (mu0 - vals[idx - 1]) > 3.5 * sigma):
                weather_blip_days.append(day_num - 1)
            streak = 0

        if cusum_neg > thresh_h and streak >= 2 and first_bleed_day is None:
            first_bleed_day = day_num

    recent_avg = sum(vals[-5:]) / 5.0
    est_daily_leak = max(0.0, mu0 - recent_avg) if first_bleed_day is not None else 0.0

    return {
        "n_days": len(vals),
        "baseline_daily_cad": round(mu0, 2),
        "recent_5day_avg_cad": round(recent_avg, 2),
        "weather_blip_days": weather_blip_days,
        "permanent_bleed_detected": first_bleed_day is not None,
        "first_bleed_day": first_bleed_day,
        "estimated_daily_leak_cad": round(est_daily_leak, 2),
        "estimated_monthly_leak_cad": round(est_daily_leak * 30.0, 2),
    }


def solve_winnipeg_cafe_winter_envelopes(
    cash_on_hand_cad: float = 24_000.0,
    weekly_net_inflow_cad: float = 9_600.0,
    weekly_payroll_rent_hydro_cad: float = 8_700.0,
    winter_cold_snap_dip_pct: float = 18.0,
    wholesale_late_pay_prob: float = 0.15,
    boiler_roaster_repair_scale_cad: float = 2_400.0,
    n_sims: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Solve across 1,000 26-week Winnipeg winter trajectories (Mulberry32(42)) for:
      - Envelope 1 (B*): Untouchable Winter Payroll, Rent & Boiler-Repair Floor (<=5% shortfall)
      - Envelope 2: Safe Green-Bean Pallet & Roastery Working Capital Float
    """
    if cash_on_hand_cad < 0.0 or weekly_net_inflow_cad <= 0.0 or weekly_payroll_rent_hydro_cad <= 0.0 or n_sims < 50:
        raise ValueError("Invalid positive CAD parameters.")

    H = 26
    dip_frac = max(0.0, min(0.60, winter_cold_snap_dip_pct / 100.0))
    rng = Mulberry32(seed)
    req_buffers: List[float] = []
    min_bals: List[float] = []

    for _ in range(n_sims):
        delayed = [0.0] * (H + 5)
        cash = cash_on_hand_cad
        min_c = cash
        cum = 0.0
        min_cum = 0.0

        for wk in range(1, H + 1):
            # Weeks 3..10 represent peak Jan/Feb Winnipeg -30C deep-freeze walk-in slowdown
            season_mult = (1.0 - dip_frac * (0.65 + 0.70 * rng.random())) if (3 <= wk <= 10) else (0.94 + 0.16 * rng.random())
            gross_in = weekly_net_inflow_cad * season_mult

            # Wholesale cafe Net-30 invoice lag (25% of revenue subject to 3-week delay)
            if rng.random() < wholesale_late_pay_prob:
                delayed[wk + 3] += 0.28 * gross_in
                inflow = 0.72 * gross_in + delayed[wk]
            else:
                inflow = gross_in + delayed[wk]

            # Heavy-tailed Weibull(k=0.75) espresso boiler / grinder / roaster drum motor repair
            repair = 0.0
            if rng.random() < 0.055:
                u = min(0.9999, max(1e-6, rng.random()))
                repair = min(
                    boiler_roaster_repair_scale_cad * 8.0,
                    boiler_roaster_repair_scale_cad * ((-math.log(1.0 - u)) ** (1.0 / 0.75)),
                )

            net_d = inflow - weekly_payroll_rent_hydro_cad - repair
            cum += net_d
            if cum < min_cum:
                min_cum = cum
            cash += net_d
            if cash < min_c:
                min_c = cash

        req_buffers.append(max(0.0, -min_cum))
        min_bals.append(min_c)

    req_sorted = sorted(req_buffers)
    target_idx = min(n_sims - 1, int(round(0.95 * n_sims)))
    raw_b = req_sorted[target_idx]
    b_star_cad = float(math.ceil((raw_b + 50.0) / 100.0) * 100.0) if raw_b > 0.0 else 0.0
    safe_bean_float_cad = max(0.0, cash_on_hand_cad - b_star_cad)
    gap_cad = max(0.0, b_star_cad - cash_on_hand_cad)
    p_shortfall = sum(1 for m in min_bals if m < 0.0) / float(n_sims)

    return {
        "cash_on_hand_cad": round(cash_on_hand_cad),
        "winter_payroll_floor_b_star_cad": round(b_star_cad),
        "safe_green_bean_float_cad": round(safe_bean_float_cad),
        "reserve_gap_cad": round(gap_cad),
        "p_winter_overdraft_6m": round(p_shortfall, 4),
        "is_winter_sheltered": p_shortfall <= 0.05,
    }


def build_demo_report() -> Dict[str, Any]:
    demo_cafe_series = [
        738, 752, 729, 745, 734, 758, 741, 748, 736, 751, 743, 732,
        749, 744, 737, 310, 746, 739, 754, 735, 747, 742, 738,
        542, 528, 539, 531, 544, 526, 537, 533, 541, 529, 535, 538, 532,
    ]
    return {
        "module": "winnipeg-coffee-charter-pilot",
        "attestation": "probabilistic_structural",
        "margin_radar": audit_cafe_daily_margins(demo_cafe_series),
        "winter_envelopes": solve_winnipeg_cafe_winter_envelopes(),
    }


def main() -> None:
    rep = build_demo_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return
    mr = rep["margin_radar"]
    we = rep["winter_envelopes"]
    print("=== WINNIPEG INDEPENDENT CAFE & ROASTER AUDIT ===")
    print(
        f"[1] Margin Radar: Baseline = ${mr['baseline_daily_cad']}/day | "
        f"1-Day Blizzard Blips Ignored = Day(s) {mr['weather_blip_days']} | "
        f"Permanent Hike Caught = Day {mr['first_bleed_day']} "
        f"(-${mr['estimated_monthly_leak_cad']:,.0f}/mo leak)"
    )
    print(
        f"[2] Two Winter Envelopes: Envelope 1 (Payroll/Boiler Floor B*) = ${we['winter_payroll_floor_b_star_cad']:,} CAD | "
        f"Envelope 2 (Safe Green-Bean Float) = ${we['safe_green_bean_float_cad']:,} CAD | "
        f"6-Month Overdraft Risk = {we['p_winter_overdraft_6m']*100:.1f}%"
    )


if __name__ == "__main__":
    main()
