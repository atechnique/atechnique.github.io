#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
OPEN-SOURCE CIVIC & B2B ALADDIN — UNIFIED ASSET-LIABILITY RISK ENGINE (`aladdin_alm_engine.py`)
Attestation: probabilistic_structural | Zero Cloud / Zero AI-API Dependency

Unifies both halves of balance-sheet risk management for Winnipeg households,
independent contractors, local B2B shops, credit-union / co-op treasuries, and
equity stewards:

1. LIABILITY & WORKING-CAPITAL SIDE ("People's Aladdin" — 26-Week SimDesign Engine):
   - 1,000 heavy-tailed 26-week trajectories using cross-platform Mulberry32 PRNG
     (bit-identical between Python CLI and Browser JS).
   - 4 shock channels: Energy/Freight Pass-Through, Debt/Lease Rate Step-Up,
     Income Volatility & Late-Payout Lag, and Weibull(k < 1) Emergency Repairs.
   - 1-pass closed-form Sovereign Buffer Solver B* guaranteeing 6-month shortfall
     probability P(Cash < $0) <= 5.0% while earning 4.25% Fractional T-Bill yield.
   - Bounded [0, 100] Shock Resilience Score + exact 100.0%-sum Attribution Dict.

2. ASSET & TREASURY SIDE ("Equity Veteran Tail-Risk Desk" — McNeil-Frey-Embrechts):
   - 4-sleeve portfolio (CA Dividend/TSX, US Broad Equity, Real Assets/Energy,
     4.25% Short-Duration Sovereign T-Bills) with covariance matrix aggregation.
   - Exact closed-form Variance-Matched Student-t(nu) vs. Gaussian VaR & Expected
     Shortfall (CVaR_95 / CVaR_99), isolating pure fat-tail excess kurtosis risk.
   - 4-Seat Deterministic Risk Committee & Belnap 4-State Pre-Allocation Gate
     coupling Operating Reserve >= B* (Tab 1) directly to Portfolio Tail Risk (Tab 2).

Run:
    python3 aladdin_alm_engine.py
    python3 aladdin_alm_engine.py --json
"""
from __future__ import annotations

import json
import math
import sys
from typing import Any, Dict, List, Tuple

HORIZON_WEEKS: int = 26
DEFAULT_N_SIMS: int = 1000
SOVEREIGN_TBILL_APY: float = 0.0425
SAFETY_RUIN_CEILING: float = 0.05


class Mulberry32:
    """Bit-exact 32-bit PRNG matching JavaScript Math.imul for cross-language reproducibility."""

    def __init__(self, seed: int = 42) -> None:
        self.state = seed & 0xFFFFFFFF

    def random(self) -> float:
        self.state = (self.state + 0x6D2B79F5) & 0xFFFFFFFF
        t = self.state
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t = (t ^ (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF))) & 0xFFFFFFFF
        t = (t ^ (t >> 14)) & 0xFFFFFFFF
        return t / 4294967296.0

    def std_normal(self) -> float:
        u1 = max(1e-12, self.random())
        u2 = self.random()
        return math.sqrt(-2.0 * math.log(u1)) * math.cos(2.0 * math.pi * u2)


ALADDIN_PRESETS: Dict[str, Dict[str, Any]] = {
    "osborne_coffee_shop": {
        "preset_id": "osborne_coffee_shop",
        "title": "Osborne / Corydon Independent Shop — Freight, Lease Renewal & -35C Freeze",
        "entity_kind": "Independent B2B Shop",
        "weekly_inflow_cad": 9400.0,
        "weekly_essentials_cad": 8650.0,
        "fuel_grocery_share": 0.28,
        "liquid_reserve_cad": 9500.0,
        "tbill_allocation_pct": 0.55,
        "fuel_freight_shock_pct": 0.22,
        "rate_rent_jump_weekly_cad": 240.0,
        "income_volatility_cv": 0.14,
        "late_payout_prob_weekly": 0.07,
        "emergency_weekly_prob": 0.050,
        "weibull_k": 0.78,
        "weibull_scale_cad": 1250.0,
    },
    "supply_chain_buffer": {
        "preset_id": "supply_chain_buffer",
        "title": "Prairie Food-Hub & Ag Supply Depot — Diesel, Flour & Reefer Tail Buffer",
        "entity_kind": "Food Hub / Ag Co-op",
        "weekly_inflow_cad": 18500.0,
        "weekly_essentials_cad": 16900.0,
        "fuel_grocery_share": 0.44,
        "liquid_reserve_cad": 24000.0,
        "tbill_allocation_pct": 0.65,
        "fuel_freight_shock_pct": 0.28,
        "rate_rent_jump_weekly_cad": 320.0,
        "income_volatility_cv": 0.14,
        "late_payout_prob_weekly": 0.08,
        "emergency_weekly_prob": 0.060,
        "weibull_k": 0.74,
        "weibull_scale_cad": 2400.0,
    },
    "parish_coop_treasury": {
        "preset_id": "parish_coop_treasury",
        "title": "Parish Hall, Union Local & Co-op Treasury — Winter Surge & Boiler Shield",
        "entity_kind": "Civic / Co-op Treasury",
        "weekly_inflow_cad": 4800.0,
        "weekly_essentials_cad": 4450.0,
        "fuel_grocery_share": 0.36,
        "liquid_reserve_cad": 8200.0,
        "tbill_allocation_pct": 0.70,
        "fuel_freight_shock_pct": 0.24,
        "rate_rent_jump_weekly_cad": 60.0,
        "income_volatility_cv": 0.15,
        "late_payout_prob_weekly": 0.06,
        "emergency_weekly_prob": 0.045,
        "weibull_k": 0.75,
        "weibull_scale_cad": 980.0,
    },
    "rideshare_contractor": {
        "preset_id": "rideshare_contractor",
        "title": "Winnipeg Trades & Indie Contractor — Fuel, Invoice Lag & Equipment Shield",
        "entity_kind": "Independent Contractor",
        "weekly_inflow_cad": 1180.0,
        "weekly_essentials_cad": 990.0,
        "fuel_grocery_share": 0.42,
        "liquid_reserve_cad": 1450.0,
        "tbill_allocation_pct": 0.80,
        "fuel_freight_shock_pct": 0.30,
        "rate_rent_jump_weekly_cad": 25.0,
        "income_volatility_cv": 0.18,
        "late_payout_prob_weekly": 0.09,
        "emergency_weekly_prob": 0.065,
        "weibull_k": 0.72,
        "weibull_scale_cad": 520.0,
    },
    "wpg_household": {
        "preset_id": "wpg_household",
        "title": "Winnipeg Family Household — Heating, Grocery & -35C Furnace Stress Test",
        "entity_kind": "Household",
        "weekly_inflow_cad": 1520.0,
        "weekly_essentials_cad": 1360.0,
        "fuel_grocery_share": 0.30,
        "liquid_reserve_cad": 2100.0,
        "tbill_allocation_pct": 0.60,
        "fuel_freight_shock_pct": 0.25,
        "rate_rent_jump_weekly_cad": 45.0,
        "income_volatility_cv": 0.06,
        "late_payout_prob_weekly": 0.05,
        "emergency_weekly_prob": 0.055,
        "weibull_k": 0.76,
        "weibull_scale_cad": 440.0,
    },
}


# 4-Sleeve Annualized Expected Return, Volatility, and Correlation Matrix (6-month = 0.5 yr scaling)
ASSET_SLEEVES: List[Dict[str, Any]] = [
    {"id": "ca_div_tsx", "name": "Canadian Dividend & TSX Value", "mu_ann": 0.078, "vol_ann": 0.145},
    {"id": "us_equity", "name": "US Broad & Growth Equity", "mu_ann": 0.092, "vol_ann": 0.185},
    {"id": "real_asset", "name": "Prairie Real Assets, Energy & Ag", "mu_ann": 0.072, "vol_ann": 0.210},
    {"id": "sovereign_tbill", "name": "Short-Duration Sovereign T-Bills", "mu_ann": 0.0425, "vol_ann": 0.008},
]

SLEEVE_CORR: List[List[float]] = [
    [1.00, 0.74, 0.62, 0.02],
    [0.74, 1.00, 0.45, -0.04],
    [0.62, 0.45, 1.00, 0.05],
    [0.02, -0.04, 0.05, 1.00],
]


def _clamp(val: float, lo: float, hi: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"Expected finite number, got {val!r}")
    return max(lo, min(hi, float(val)))


def evaluate_operating_shock(raw_state: Dict[str, Any], n_sims: int = DEFAULT_N_SIMS, seed: int = 42) -> Dict[str, Any]:
    """Run all 4 SimDesign stages on 26-week operating cashflows and solve exact Sovereign Buffer B*."""
    if isinstance(n_sims, bool) or not isinstance(n_sims, int) or n_sims < 50:
        raise ValueError("n_sims must be an integer >= 50.")

    inflow0 = _clamp(raw_state.get("weekly_inflow_cad", 1520.0), 50.0, 500000.0)
    outflow0 = _clamp(raw_state.get("weekly_essentials_cad", 1360.0), 50.0, 500000.0)
    fg_share = _clamp(raw_state.get("fuel_grocery_share", 0.30), 0.05, 0.85)
    b_cur = _clamp(raw_state.get("liquid_reserve_cad", 2100.0), 0.0, 5000000.0)
    tbill_pct = _clamp(raw_state.get("tbill_allocation_pct", 0.60), 0.0, 1.0)
    shock_pct = _clamp(raw_state.get("fuel_freight_shock_pct", 0.25), 0.0, 1.50)
    rate_jump = _clamp(raw_state.get("rate_rent_jump_weekly_cad", 45.0), 0.0, 50000.0)
    inc_cv = _clamp(raw_state.get("income_volatility_cv", 0.08), 0.0, 0.75)
    p_late = _clamp(raw_state.get("late_payout_prob_weekly", 0.05), 0.0, 0.50)
    p_emerg = _clamp(raw_state.get("emergency_weekly_prob", 0.055), 0.0, 0.50)
    weibull_k = _clamp(raw_state.get("weibull_k", 0.76), 0.45, 3.00)
    w_scale = _clamp(raw_state.get("weibull_scale_cad", 440.0), 25.0, 100000.0)

    rng = Mulberry32(seed)
    base_margin = inflow0 - outflow0
    fg_base = outflow0 * fg_share
    inc_std = inflow0 * inc_cv
    inv_k = 1.0 / weibull_k
    w_cap = w_scale * 11.0

    weekly_rf = (1.0 + SOVEREIGN_TBILL_APY) ** (1.0 / 52.0) - 1.0
    r_eff = tbill_pct * weekly_rf
    growth = 1.0 + r_eff
    disc_factors = [growth ** (-(t + 1)) for t in range(HORIZON_WEEKS)]

    tot_e = tot_r = tot_i = tot_w = 0.0
    min_balances: List[float] = []
    shortfalls: List[float] = []
    req_buffers: List[float] = []
    week_matrix: List[List[float]] = [[] for _ in range(HORIZON_WEEKS + 1)]

    for _ in range(n_sims):
        world_mult = max(0.75, 1.0 + rng.std_normal() * 0.10)
        delayed_rec = [0.0] * (HORIZON_WEEKS + 3)
        cash = b_cur
        min_c = b_cur
        disc_cum = 0.0
        min_disc_cum = 0.0
        week_matrix[0].append(b_cur)

        for t in range(HORIZON_WEEKS):
            pump_noise = (rng.random() + rng.random()) * 0.02
            e_drag = fg_base * (shock_pct * world_mult + pump_noise)
            r_drag = rate_jump
            inc_noise = ((rng.random() + rng.random() + rng.random() - 1.5) * 2.0 * inc_std) if inc_std > 0.0 else 0.0
            late_dip = 0.0
            if rng.random() < p_late:
                late_dip = 0.42 * inflow0
                delayed_rec[t + 2] += 0.21 * inflow0
            net_inc = inc_noise - late_dip + delayed_rec[t]
            i_drag = max(0.0, -net_inc)

            w_drag = 0.0
            if rng.random() < p_emerg:
                u = min(0.99995, max(1e-6, rng.random()))
                w_drag = min(w_cap, w_scale * ((-math.log(1.0 - u)) ** inv_k))

            tot_e += e_drag
            tot_r += r_drag
            tot_i += i_drag
            tot_w += w_drag

            d_t = base_margin + net_inc - e_drag - r_drag - w_drag
            disc_cum += disc_factors[t] * d_t
            if disc_cum < min_disc_cum:
                min_disc_cum = disc_cum

            cash = (cash * growth + d_t) if cash > 0.0 else (cash + d_t)
            if cash < min_c:
                min_c = cash
            week_matrix[t + 1].append(cash)

        min_balances.append(min_c)
        shortfalls.append(max(0.0, -min_c))
        req_buffers.append(max(0.0, -min_disc_cum))

    sf_sorted = sorted(shortfalls)
    req_sorted = sorted(req_buffers)
    min_sorted = sorted(min_balances)

    p_sf = sum(1 for m in min_balances if m < 0.0) / float(n_sims)
    tail_idx = max(0, int(0.95 * n_sims))
    cvar_95 = sum(sf_sorted[tail_idx:]) / max(1, n_sims - tail_idx)

    target_idx = min(n_sims - 1, int(round((1.0 - SAFETY_RUIN_CEILING) * n_sims)))
    raw_b_star = req_sorted[target_idx]
    b_star = float(math.ceil((raw_b_star + 1.0) / 10.0) * 10.0) if raw_b_star > 0.0 else 0.0
    b_gap = max(0.0, round(b_star - b_cur, 2))

    # Explainable [0, 100] Resilience Score + exact 100.0%-sum attribution dictionary
    monthly_ess = max(1.0, 4.0 * outflow0)
    ruin_pen = min(55.0, p_sf * 110.0)
    tail_pen = min(25.0, 25.0 * (cvar_95 / monthly_ess))
    gap_pen = min(20.0, 20.0 * (b_gap / max(1.0, b_star))) if b_star > 0.0 else 0.0
    score = round(max(0.0, min(100.0, 100.0 - (ruin_pen + tail_pen + gap_pen))), 1)

    avg_drags = {
        "energy_freight_pass_through": round(tot_e / n_sims, 2),
        "rate_lease_renewal_step_up": round(tot_r / n_sims, 2),
        "income_volatility_late_payout": round(tot_i / n_sims, 2),
        "weibull_heavy_tail_repairs": round(tot_w / n_sims, 2),
    }
    tot_drag = sum(avg_drags.values())
    if tot_drag > 1e-6:
        attr_pct = {k: round((v / tot_drag) * 100.0, 1) for k, v in avg_drags.items()}
        top_k = max(attr_pct, key=lambda k: attr_pct[k])
        attr_pct[top_k] = round(attr_pct[top_k] + round(100.0 - sum(attr_pct.values()), 1), 1)
    else:
        attr_pct = {k: 25.0 for k in avg_drags}

    fan_p05: List[float] = []
    fan_p50: List[float] = []
    fan_p95: List[float] = []
    for wk_vals in week_matrix:
        ws = sorted(wk_vals)
        fan_p05.append(round(ws[max(0, int(0.05 * n_sims))], 2))
        fan_p50.append(round(ws[n_sims // 2], 2))
        fan_p95.append(round(ws[min(n_sims - 1, int(0.95 * n_sims))], 2))

    tbill_yield_6m = round(b_cur * tbill_pct * ((1.0 + SOVEREIGN_TBILL_APY) ** 0.5 - 1.0), 2)

    return {
        "title": str(raw_state.get("title", "Custom Operating Scenario")),
        "resilience_score_0_100": score,
        "p_shortfall_6m": round(p_sf, 4),
        "p_shortfall_pct": round(p_sf * 100.0, 2),
        "cvar_95_shortfall_cad": round(cvar_95, 2),
        "p05_min_cash_cad": round(min_sorted[max(0, int(0.05 * n_sims))], 2),
        "current_reserve_cad": round(b_cur, 2),
        "sovereign_buffer_b_star_cad": round(b_star, 2),
        "buffer_gap_cad": b_gap,
        "weekly_savings_step_cad": round(b_gap / float(HORIZON_WEEKS), 2),
        "tbill_yield_6m_cad": tbill_yield_6m,
        "is_operating_sheltered": p_sf <= SAFETY_RUIN_CEILING,
        "attribution_pct": attr_pct,
        "attribution_cad_6m": avg_drags,
        "fan_chart_26w": {"p05": fan_p05, "p50": fan_p50, "p95": fan_p95},
    }


# --- Exact Analytical Student-t Quantile & Expected Shortfall (McNeil, Frey & Embrechts 2015) ---

def _betacf(a: float, b: float, x: float) -> float:
    """Lentz continued fraction for regularized incomplete beta I_x(a, b)."""
    qab = a + b
    qap = a + 1.0
    qam = a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < 1e-30:
        d = 1e-30
    d = 1.0 / d
    h = d
    for m in range(1, 200):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < 1e-30:
            d = 1e-30
        c = 1.0 + aa / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-14:
            break
    return h


def _betainc_reg(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    lbeta = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
    bt = math.exp(lbeta + a * math.log(x) + b * math.log(1.0 - x))
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def student_t_cdf(t_val: float, df: float) -> float:
    if t_val == 0.0:
        return 0.5
    x = df / (df + t_val * t_val)
    ib = 0.5 * _betainc_reg(0.5 * df, 0.5, x)
    return ib if t_val < 0.0 else (1.0 - ib)


def student_t_ppf(q: float, df: float) -> float:
    """Exact left-tail quantile q in (0, 0.5) via bisection to 1e-13."""
    if q <= 0.0 or q >= 1.0:
        raise ValueError("q must lie in (0, 1)")
    if q == 0.5:
        return 0.0
    target = q if q < 0.5 else (1.0 - q)
    lo, hi = -250.0, 0.0
    for _ in range(70):
        mid = 0.5 * (lo + hi)
        if student_t_cdf(mid, df) < target:
            lo = mid
        else:
            hi = mid
    return lo if q < 0.5 else -lo


def student_t_pdf(t_val: float, df: float) -> float:
    lc = math.lgamma(0.5 * (df + 1.0)) - math.lgamma(0.5 * df) - 0.5 * math.log(df * math.pi)
    return math.exp(lc - 0.5 * (df + 1.0) * math.log1p((t_val * t_val) / df))


def evaluate_portfolio_alm_gate(
    portfolio_cad: float,
    raw_weights: List[float],
    df_tail: float = 3.8,
    max_loss_budget_pct: float = 0.14,
    operating_liquid_reserve_cad: float = 9500.0,
    sovereign_buffer_b_star_cad: float = 9500.0,
) -> Dict[str, Any]:
    """
    Evaluate 6-month (0.5-year) portfolio VaR & Expected Shortfall (CVaR_99) under
    Gaussian vs. Variance-Matched Student-t(df) and run the 4-Seat Belnap ALM Gate.
    """
    cap = _clamp(portfolio_cad, 1000.0, 1e9)
    df = _clamp(df_tail, 2.5, 50.0)
    loss_cap_pct = _clamp(max_loss_budget_pct, 0.02, 0.60)
    op_res = _clamp(operating_liquid_reserve_cad, 0.0, 1e8)
    b_star = _clamp(sovereign_buffer_b_star_cad, 0.0, 1e8)

    if len(raw_weights) != 4 or any(isinstance(w, bool) or float(w) < 0.0 for w in raw_weights):
        raise ValueError("raw_weights must be 4 non-negative sleeve weights.")
    w_sum = sum(float(w) for w in raw_weights)
    if w_sum <= 0.0:
        raise ValueError("At least one sleeve weight must be > 0.")
    w = [float(x) / w_sum for x in raw_weights]

    # 6-month (0.5 yr) expected return & covariance
    horizon_yr = 0.5
    mu_6m = sum(w[i] * ASSET_SLEEVES[i]["mu_ann"] * horizon_yr for i in range(4))
    cov_6m = [
        [
            SLEEVE_CORR[i][j] * ASSET_SLEEVES[i]["vol_ann"] * ASSET_SLEEVES[j]["vol_ann"] * horizon_yr
            for j in range(4)
        ]
        for i in range(4)
    ]
    var_6m = sum(w[i] * w[j] * cov_6m[i][j] for i in range(4) for j in range(4))
    sigma_6m = math.sqrt(max(1e-12, var_6m))

    # Marginal variance contribution -> exact 100.0% Risk Attribution across 4 sleeves
    marg_var = [w[i] * sum(cov_6m[i][j] * w[j] for j in range(4)) for i in range(4)]
    risk_attr = {
        ASSET_SLEEVES[i]["id"]: round((marg_var[i] / max(1e-12, var_6m)) * 100.0, 1)
        for i in range(4)
    }
    top_sleeve = max(risk_attr, key=lambda k: risk_attr[k])
    risk_attr[top_sleeve] = round(risk_attr[top_sleeve] + round(100.0 - sum(risk_attr.values()), 1), 1)

    # Tail risk at q = 0.01 (99% confidence, where fat tails diverge sharply from Gaussian)
    q = 0.01
    z_99 = -2.3263478740408408
    phi_z99 = math.exp(-0.5 * z_99 * z_99) / math.sqrt(2.0 * math.pi)
    gauss_var99_pct = max(0.0, -(mu_6m + sigma_6m * z_99))
    gauss_cvar99_pct = max(0.0, -mu_6m + sigma_6m * (phi_z99 / q))

    # Variance-matched Student-t(df): scale = sigma * sqrt((df - 2) / df)
    scale_t = sigma_6m * math.sqrt((df - 2.0) / df)
    t_q = student_t_ppf(q, df)
    ft_q = student_t_pdf(t_q, df)
    stud_var99_pct = max(0.0, -(mu_6m + scale_t * t_q))
    stud_cvar99_pct = max(0.0, -mu_6m + scale_t * (ft_q / q) * ((df + t_q * t_q) / (df - 1.0)))

    tail_multiplier = stud_cvar99_pct / max(1e-9, gauss_cvar99_pct)

    # 4-Seat Deterministic Risk Committee & Belnap 4-State Pre-Allocation Gate
    volatile_max = max(w[0], w[1], w[2])
    seat_buffer_ok = op_res >= b_star
    seat_tail_ok = stud_cvar99_pct <= loss_cap_pct
    seat_conc_ok = volatile_max <= 0.65
    gaussian_illusion_split = (gauss_cvar99_pct <= loss_cap_pct) and (stud_cvar99_pct > loss_cap_pct)

    if not seat_buffer_ok:
        belnap_state = "FALSE (HOLD — FUND OPERATING BUFFER B* FIRST)"
        gate_color = "red"
        gate_reason = (
            f"Operating reserve (${op_res:,.0f}) is below your 6-month Sovereign Buffer floor "
            f"B* (${b_star:,.0f}). Shelter working capital before taking market drawdown risk."
        )
    elif gaussian_illusion_split:
        belnap_state = "CONTRADICTORY (⊤ — GAUSSIAN ILLUSION QUARANTINE)"
        gate_color = "violet"
        gate_reason = (
            f"A standard Normal spreadsheet claims 99% CVaR is safe ({gauss_cvar99_pct*100:.1f}% <= "
            f"{loss_cap_pct*100:.1f}% cap), while fat-tailed Student-t(df={df:.1f}) CVaR breaches at "
            f"{stud_cvar99_pct*100:.1f}% (${stud_cvar99_pct*cap:,.0f}). Quarantined!"
        )
    elif not seat_tail_ok or not seat_conc_ok:
        belnap_state = "FALSE (HOLD — EXCEEDS TAIL OR CONCENTRATION CAP)"
        gate_color = "amber"
        gate_reason = (
            f"Heavy-tail 99% CVaR ({stud_cvar99_pct*100:.1f}%) or single-sleeve concentration "
            f"({volatile_max*100:.0f}% vs 65% cap) exceeds policy limits."
        )
    else:
        belnap_state = "TRUE (APPROVED — ALM & FAT-TAIL BUDGET BALANCED)"
        gate_color = "green"
        gate_reason = (
            f"Operating reserve covers B* (${b_star:,.0f}), single-sleeve cap holds ({volatile_max*100:.0f}%), "
            f"and fat-tailed 99% CVaR ({stud_cvar99_pct*100:.1f}% / ${stud_cvar99_pct*cap:,.0f}) fits within your "
            f"{loss_cap_pct*100:.1f}% loss budget."
        )

    # Bounded [0, 100] Portfolio ALM Discipline Score
    alm_score = round(
        max(
            0.0,
            min(
                100.0,
                100.0
                - (0.0 if seat_buffer_ok else 40.0)
                - max(0.0, (stud_cvar99_pct - loss_cap_pct) * 220.0)
                - max(0.0, (volatile_max - 0.65) * 100.0),
            ),
        ),
        1,
    )

    return {
        "portfolio_cad": round(cap, 2),
        "normalized_weights": {ASSET_SLEEVES[i]["id"]: round(w[i], 4) for i in range(4)},
        "expected_return_6m_pct": round(mu_6m * 100.0, 2),
        "volatility_6m_pct": round(sigma_6m * 100.0, 2),
        "gaussian_var99_cad": round(gauss_var99_pct * cap, 2),
        "gaussian_cvar99_pct": round(gauss_cvar99_pct * 100.0, 2),
        "gaussian_cvar99_cad": round(gauss_cvar99_pct * cap, 2),
        "student_t_df": df,
        "student_t_var99_cad": round(stud_var99_pct * cap, 2),
        "student_t_cvar99_pct": round(stud_cvar99_pct * 100.0, 2),
        "student_t_cvar99_cad": round(stud_cvar99_pct * cap, 2),
        "fat_tail_cvar_multiplier": round(tail_multiplier, 3),
        "risk_attribution_pct": risk_attr,
        "alm_discipline_score_0_100": alm_score,
        "belnap_gate_state": belnap_state,
        "gate_color": gate_color,
        "gate_reason": gate_reason,
        "seats": {
            "operating_buffer_covered": seat_buffer_ok,
            "fat_tail_cvar_within_budget": seat_tail_ok,
            "concentration_within_65pct": seat_conc_ok,
            "gaussian_illusion_triggered": gaussian_illusion_split,
        },
    }


def build_report() -> Dict[str, Any]:
    op = evaluate_operating_shock(ALADDIN_PRESETS["osborne_coffee_shop"])
    alm_exposed = evaluate_portfolio_alm_gate(
        portfolio_cad=100000.0,
        raw_weights=[0.35, 0.35, 0.20, 0.10],
        df_tail=3.5,
        max_loss_budget_pct=0.25,
        operating_liquid_reserve_cad=op["sovereign_buffer_b_star_cad"],
        sovereign_buffer_b_star_cad=op["sovereign_buffer_b_star_cad"],
    )
    return {
        "dossier": "011-aladdin-alm",
        "attestation": "probabilistic_structural",
        "operating_shock_osborne_shop": op,
        "treasury_alm_gaussian_illusion_demo": alm_exposed,
    }


def main() -> None:
    rep = build_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return

    op = rep["operating_shock_osborne_shop"]
    alm = rep["treasury_alm_gaussian_illusion_demo"]
    print("=== OPEN-SOURCE CIVIC & B2B ALADDIN: UNIFIED ALM AUDIT ===")
    print(
        f"[Tab 1] {op['title']}:\n"
        f"    Resilience Score = {op['resilience_score_0_100']}/100 | "
        f"6M Shortfall Risk = {op['p_shortfall_pct']}% | CVaR_95 = ${op['cvar_95_shortfall_cad']:,.2f}\n"
        f"    Current Reserve = ${op['current_reserve_cad']:,.0f} -> "
        f"Sovereign Buffer B* = ${op['sovereign_buffer_b_star_cad']:,.0f} "
        f"(Gap = ${op['buffer_gap_cad']:,.0f})"
    )
    print(f"    Attribution (%): {op['attribution_pct']}")
    print(
        f"\n[Tab 2] $100k Treasury/Equity Portfolio (df={alm['student_t_df']}):\n"
        f"    Gaussian 99% CVaR = {alm['gaussian_cvar99_pct']}% (${alm['gaussian_cvar99_cad']:,.2f}) vs. "
        f"Student-t 99% CVaR = {alm['student_t_cvar99_pct']}% (${alm['student_t_cvar99_cad']:,.2f}) "
        f"[{alm['fat_tail_cvar_multiplier']}x fat-tail expansion]\n"
        f"    Belnap ALM Gate -> {alm['belnap_gate_state']}\n"
        f"    Reason: {alm['gate_reason']}"
    )


if __name__ == "__main__":
    main()
