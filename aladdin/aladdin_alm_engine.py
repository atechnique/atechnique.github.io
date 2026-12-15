#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
UNIFIED ASSET-LIABILITY, HEAVY-TAILED QUEUE & REGIME-SENSING MATH KERNEL v2.0
(`aladdin_alm_engine.py`)
Attestation: probabilistic_structural | Zero Cloud / Zero exec() / Bit-Exact JS Parity

NOTE (Decision-Support Notice): Quantitative simulation & treasury stress-testing
research kernel only. Outputs do not constitute registered investment, legal, or
fiduciary financial advice.

Three Unified Mathematical Layers:
  LAYER 1 — Semiring-Cyberstride Regime Sensing (via sibling `obb_semiring_cyberstride.py`):
    * Scale-invariant 5-regime Harrison-Stevens Class-II DLM + Viterbi changepoints
      + bounded top-K 3-semiring supplier Kleene closure.
  LAYER 2 — Scale-Invariant Heavy-Tailed M/G/c Receivables & Fulfillment Queue:
    * Exact unit-mean normalization (identical behavior from ms queries to Net-60 invoices).
    * Pure-stdlib conjugate Gamma-Poisson + regularized Weibull MLE/Laplace posterior
      (bit-exact with `aladdin_kernel.js`) PLUS optional JAX x64 + NumPyro NUTS verifier.
    * Allen-Cunneen / Kingman heavy-tailed waiting-time & Cash-Conversion-Cycle quantiles
      (`c_s^2`, `E[W_q]`, `p50`, `p95`, `P(rho >= 1)`), catching heavy-tail wait blowups
      even when `rho < 1`.
  LAYER 3 — Coupled Operating + Treasury ALM Engine v2.0:
    * 2,500-world seeded `Mulberry32` simulation with exact JS parity (`aladdin_kernel.js`).
    * Shared Student-t(df) systematic macro factor `Z_macro` linking operating shocks and
      4-sleeve portfolio drawdowns (**wrong-way risk**) + **crisis correlation contagion**.
    * Revenue-conserving heavy-tailed AR settlement lag (explicit `ending_ar_pipeline_cad`
      and separate `credit_default_rate`; zero phantom 50% late-invoice deletion).
    * Variance-matched Student-t operating revenue shocks (no bounded 3-uniform clipping)
      and unclipped Weibull catastrophic tail support (`50x` numeric safety guard).
    * Asymmetric cash financing: positive reserves earn configurable T-Bill APY; negative
      cash pays configurable credit-line/overdraft APR (captured in `CVaR_95`).
    * Analytical Variance-Matched Student-t vs. Gaussian `CVaR_99` + Coupled Joint
      Balance-Sheet `CVaR_99` & Wrong-Way Surcharge + 4-Seat Belnap Pre-Allocation Gate.

Run:
    python3 aladdin_alm_engine.py
    python3 aladdin_alm_engine.py --json
    python3 aladdin_alm_engine.py --unified-demo
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

KERNEL_VERSION: str = "2.0.0"
HORIZON_WEEKS: int = 26
DEFAULT_N_SIMS: int = 2500
DEFAULT_TBILL_APY: float = 0.0425
DEFAULT_CREDIT_LINE_APR: float = 0.12
SAFETY_RUIN_CEILING: float = 0.05
WEIBULL_K_MIN: float = 0.30
WEIBULL_K_MAX: float = 8.00


# ==============================================================================
# BIT-EXACT CROSS-PLATFORM PRNG & DISTRIBUTIONS (Matches `aladdin_kernel.js`)
# ==============================================================================

class Mulberry32:
    """Bit-exact 32-bit PRNG matching JavaScript Math.imul for Python/JS parity."""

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

    def gamma(self, shape: float, scale: float = 1.0) -> float:
        """Marsaglia-Tsang Gamma(shape, scale) using Mulberry32 (bit-exact with JS)."""
        if shape <= 0.0 or scale <= 0.0:
            raise ValueError("Gamma shape and scale must be > 0.")
        if shape < 1.0:
            u = max(1e-12, self.random())
            return self.gamma(shape + 1.0, scale) * (u ** (1.0 / shape))
        d = shape - (1.0 / 3.0)
        c = 1.0 / math.sqrt(9.0 * d)
        while True:
            x = self.std_normal()
            v = 1.0 + c * x
            if v <= 0.0:
                continue
            v = v * v * v
            u = max(1e-12, self.random())
            x2 = x * x
            if u < 1.0 - 0.0331 * x2 * x2:
                return d * v * scale
            if math.log(u) < 0.5 * x2 + d * (1.0 - v + math.log(v)):
                return d * v * scale

    def unit_student_t(self, df: float) -> float:
        """Variance-matched Student-t(df) with E[X]=0, Var(X)=1 for df > 2."""
        if df >= 100.0:
            return self.std_normal()
        z = self.std_normal()
        chi2 = self.gamma(0.5 * df, 2.0)
        raw_t = z / math.sqrt(max(1e-12, chi2 / df))
        return raw_t * math.sqrt((df - 2.0) / df)


def _clamp(val: float, lo: float, hi: float) -> float:
    if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(float(val)):
        raise ValueError(f"Expected finite number, got {val!r}")
    return max(lo, min(hi, float(val)))


# ==============================================================================
# PRESETS & DEFAULT MARKET CALIBRATION
# ==============================================================================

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
        "ar_invoice_share": 0.42,
        "ar_base_delay_weeks": 1.8,
        "ar_weibull_k": 0.85,
        "ar_queue_rho": 0.58,
        "credit_default_rate": 0.02,
        "emergency_weekly_prob": 0.050,
        "weibull_k": 0.78,
        "weibull_scale_cad": 1250.0,
        "op_tail_df": 4.5,
        "wrong_way_corr": 0.45,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": DEFAULT_CREDIT_LINE_APR,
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
        "ar_invoice_share": 0.45,
        "ar_base_delay_weeks": 2.2,
        "ar_weibull_k": 0.78,
        "ar_queue_rho": 0.68,
        "credit_default_rate": 0.025,
        "emergency_weekly_prob": 0.060,
        "weibull_k": 0.74,
        "weibull_scale_cad": 2400.0,
        "op_tail_df": 4.2,
        "wrong_way_corr": 0.50,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": DEFAULT_CREDIT_LINE_APR,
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
        "ar_invoice_share": 0.35,
        "ar_base_delay_weeks": 1.6,
        "ar_weibull_k": 0.90,
        "ar_queue_rho": 0.48,
        "credit_default_rate": 0.015,
        "emergency_weekly_prob": 0.045,
        "weibull_k": 0.75,
        "weibull_scale_cad": 980.0,
        "op_tail_df": 5.0,
        "wrong_way_corr": 0.35,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": DEFAULT_CREDIT_LINE_APR,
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
        "ar_invoice_share": 0.48,
        "ar_base_delay_weeks": 2.4,
        "ar_weibull_k": 0.72,
        "ar_queue_rho": 0.65,
        "credit_default_rate": 0.03,
        "emergency_weekly_prob": 0.065,
        "weibull_k": 0.72,
        "weibull_scale_cad": 520.0,
        "op_tail_df": 4.0,
        "wrong_way_corr": 0.50,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": 0.145,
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
        "ar_invoice_share": 0.30,
        "ar_base_delay_weeks": 1.2,
        "ar_weibull_k": 1.05,
        "ar_queue_rho": 0.40,
        "credit_default_rate": 0.01,
        "emergency_weekly_prob": 0.055,
        "weibull_k": 0.76,
        "weibull_scale_cad": 440.0,
        "op_tail_df": 5.5,
        "wrong_way_corr": 0.35,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": 0.135,
    },
}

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


# ==============================================================================
# LAYER 2: SCALE-INVARIANT HEAVY-TAILED BAYESIAN M/G/c QUEUE ENGINE
# ==============================================================================

def weibull_moments(k: float, scale: float) -> Tuple[float, float]:
    """
    Overflow-safe Weibull(shape=k, scale=scale) mean and squared CV `c_s^2`.
    Uses `math.lgamma` with `k >= WEIBULL_K_MIN` so heavy tails never overflow to `inf`.
    """
    k_safe = _clamp(k, WEIBULL_K_MIN, WEIBULL_K_MAX)
    s_safe = max(1e-12, float(scale))
    lg1 = math.lgamma(1.0 + 1.0 / k_safe)
    lg2 = math.lgamma(1.0 + 2.0 / k_safe)
    mean_s = s_safe * math.exp(lg1)
    cs2 = max(0.0, math.exp(lg2 - 2.0 * lg1) - 1.0)
    return mean_s, cs2


def erlang_c_wait_prob(num_servers: int, rho: float) -> float:
    """Exact Erlang-C probability of waiting `P(W_q > 0)` in log-space for any `c >= 1`."""
    c = max(1, int(num_servers))
    if rho <= 0.0:
        return 0.0
    if rho >= 1.0:
        return 1.0
    a = c * rho
    # Compute terms relative to `a^c / (c! * (1 - rho))` in log-space for numerical safety
    log_num = c * math.log(a) - math.lgamma(c + 1.0) - math.log(1.0 - rho)
    log_terms = [log_num]
    for k in range(c):
        log_terms.append((k * math.log(a) - math.lgamma(k + 1.0)) if k > 0 else 0.0)
    m = max(log_terms)
    log_den = m + math.log(sum(math.exp(lt - m) for lt in log_terms))
    return max(0.0, min(1.0, math.exp(log_num - log_den)))


def allen_cunneen_wait(
    num_servers: int,
    rho: float,
    mean_service: float,
    cs2: float,
    ca2: float = 1.0,
) -> float:
    """
    Allen-Cunneen / Kingman heavy-tailed M/G/c expected queue wait `E[W_q]`:
        E[W_q] = [ C(c, c*rho) / (c * mu * (1 - rho)) ] * (c_a^2 + c_s^2) / 2
    Catches heavy-tailed AR/fulfillment wait explosions even when `rho < 1`.
    """
    if rho <= 1e-12:
        return 0.0
    if rho >= 0.995:
        return float("inf")
    p_wait = erlang_c_wait_prob(num_servers, rho)
    mu = 1.0 / max(1e-12, mean_service)
    return (p_wait / (num_servers * mu * (1.0 - rho))) * 0.5 * (ca2 + cs2)


def _weibull_profile_logpost(u_log_k: float, norm_times: Sequence[float], prior_sd: float = 1.25) -> Tuple[float, float]:
    """Regularized profile log-posterior over `u = log(k)` on unit-mean normalized times."""
    k = math.exp(u_log_k)
    n = len(norm_times)
    sum_xk = 0.0
    sum_log_x = 0.0
    for x in norm_times:
        lx = math.log(x)
        sum_log_x += lx
        sum_xk += math.exp(k * lx)
    eta = max(1e-12, (sum_xk / n) ** (1.0 / k))
    ll = n * math.log(k) - n * k * math.log(eta) + (k - 1.0) * sum_log_x - n
    # Weakly informative LogNormal(0, prior_sd) prior on k (centered at k=1 exponential)
    lp = -0.5 * (u_log_k / prior_sd) ** 2
    return ll + lp, eta


def evaluate_bayesian_queue_mgc(
    arrival_counts: Sequence[float],
    service_times: Sequence[float],
    num_servers: int = 1,
    service_to_arrival_unit_scale: float = 1.0,
    n_posterior_draws: int = 2000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Scale-Invariant Heavy-Tailed Bayesian M/G/c Queue Engine (Pure Stdlib, Bit-Exact with JS).

    Fixes all 4 audited `bayesian-queue` limitations:
      1. Exact unit-mean normalization (identical posteriors on 0.05s queries or 45-day Net-60 invoices).
      2. Overflow-safe `k >= 0.30` using `math.lgamma` (zero float32 Gamma blowups).
      3. Computes BOTH traffic-intensity stability `P(rho >= 1)` AND Allen-Cunneen heavy-tail
         waiting-time quantiles (`E[W_q]`, `p50`, `p95`, `c_s^2`, `heavy_tail_wait_multiplier`).
      4. Zero `exec()` — deterministic algebraic/Laplace posterior with optional NUTS cross-check.
    """
    arr = [float(x) for x in arrival_counts]
    srv = [float(x) for x in service_times]
    if len(arr) < 2 or any(not math.isfinite(x) or x < 0.0 for x in arr):
        raise ValueError("arrival_counts must have >= 2 finite non-negative observations.")
    if len(srv) < 3 or any(not math.isfinite(x) or x <= 0.0 for x in srv):
        raise ValueError("service_times must have >= 3 finite strictly positive observations.")
    c = max(1, int(num_servers))
    unit_scale = _clamp(service_to_arrival_unit_scale, 1e-9, 1e9)
    n_draws = max(200, int(n_posterior_draws))

    # 1. Exact empirical scale normalization -> 100% unit/currency/time-scale invariant
    mean_s_emp = sum(srv) / len(srv)
    norm_s = [x / mean_s_emp for x in srv]

    # Arrival empirical dispersion c_a^2 (handles bursty arrivals beyond pure Poisson!)
    mean_arr = sum(arr) / len(arr)
    var_arr = sum((x - mean_arr) ** 2 for x in arr) / max(1, len(arr) - 1)
    ca2 = max(0.25, min(10.0, var_arr / max(mean_arr, 1e-9))) if mean_arr > 0.0 else 1.0

    # 2. Exact Golden-Section maximization of unimodal profile log-posterior over u = log(k)
    u_lo = math.log(WEIBULL_K_MIN)
    u_hi = math.log(WEIBULL_K_MAX)
    phi = (math.sqrt(5.0) - 1.0) * 0.5
    a, b = u_lo, u_hi
    x1 = b - phi * (b - a)
    x2 = a + phi * (b - a)
    f1, _ = _weibull_profile_logpost(x1, norm_s)
    f2, _ = _weibull_profile_logpost(x2, norm_s)
    for _ in range(55):
        if f1 < f2:
            a = x1
            x1 = x2
            f1 = f2
            x2 = a + phi * (b - a)
            f2, _ = _weibull_profile_logpost(x2, norm_s)
        else:
            b = x2
            x2 = x1
            f2 = f1
            x1 = b - phi * (b - a)
            f1, _ = _weibull_profile_logpost(x1, norm_s)
    u_hat = 0.5 * (a + b)
    lp_hat, eta_hat = _weibull_profile_logpost(u_hat, norm_s)
    k_hat = math.exp(u_hat)

    # Observed Fisher Information curvature at u_hat for Laplace posterior sd(log k)
    eps = 1e-3
    lp_p, _ = _weibull_profile_logpost(min(u_hi, u_hat + eps), norm_s)
    lp_m, _ = _weibull_profile_logpost(max(u_lo, u_hat - eps), norm_s)
    h_u = max(1.0, -(lp_p - 2.0 * lp_hat + lp_m) / (eps * eps))
    sd_u = min(0.65, 1.0 / math.sqrt(h_u))
    # Asymptotic Weibull scale precision: I(log eta) = n * k^2
    sd_log_eta = min(0.65, 1.0 / math.sqrt(max(1.0, len(norm_s) * k_hat * k_hat)))

    # Conjugate Gamma-Poisson arrival posterior with scale-adaptive weak prior
    alpha_post = 1.0 + sum(arr)
    beta_post = (1.0 / max(mean_arr, 1e-3)) + len(arr)

    rng = Mulberry32(seed)
    rho_draws: List[float] = []
    k_draws: List[float] = []
    cs2_draws: List[float] = []
    wait_draws: List[float] = []
    total_time_draws: List[float] = []
    mm_wait_draws: List[float] = []

    for _ in range(n_draws):
        lam_r = rng.gamma(alpha_post, 1.0 / beta_post)
        u_r = _clamp(u_hat + rng.std_normal() * sd_u, u_lo, u_hi)
        k_r = math.exp(u_r)
        eta_r = eta_hat * math.exp(_clamp(rng.std_normal() * sd_log_eta, -1.5, 1.5))
        mean_s_r, cs2_r = weibull_moments(k_r, mean_s_emp * eta_r)
        rho_r = (lam_r * mean_s_r * unit_scale) / float(c)
        wq_r = allen_cunneen_wait(c, rho_r, mean_s_r, cs2_r, ca2=ca2)
        wq_mm_r = allen_cunneen_wait(c, rho_r, mean_s_r, cs2=1.0, ca2=1.0)
        rho_draws.append(rho_r)
        k_draws.append(k_r)
        cs2_draws.append(cs2_r)
        wait_draws.append(wq_r)
        total_time_draws.append(wq_r + mean_s_r if math.isfinite(wq_r) else float("inf"))
        mm_wait_draws.append(wq_mm_r)

    rho_s = sorted(rho_draws)
    k_s = sorted(k_draws)
    cs2_s = sorted(cs2_draws)
    finite_waits = sorted(w for w in wait_draws if math.isfinite(w))
    finite_totals = sorted(w for w in total_time_draws if math.isfinite(w))
    finite_mm = sorted(w for w in mm_wait_draws if math.isfinite(w))

    def _pct(sorted_arr: List[float], q: float) -> Optional[float]:
        if not sorted_arr:
            return None
        idx = min(len(sorted_arr) - 1, max(0, int(q * len(sorted_arr))))
        return sorted_arr[idx]

    p_sat = sum(1 for r in rho_draws if r >= 1.0) / float(n_draws)
    rho_med = _pct(rho_s, 0.50) or 0.0
    rho_p95 = _pct(rho_s, 0.95) or 0.0
    k_med = _pct(k_s, 0.50) or k_hat
    cs2_med = _pct(cs2_s, 0.50) or 1.0
    wait_p50 = _pct(finite_waits, 0.50)
    wait_p95 = _pct(finite_waits, 0.95)
    total_p50 = _pct(finite_totals, 0.50)
    total_p95 = _pct(finite_totals, 0.95)
    mm_p50 = _pct(finite_mm, 0.50)

    heavy_tail_wait_mult = (
        round(wait_p50 / max(1e-12, mm_p50), 3)
        if (wait_p50 is not None and mm_p50 is not None and mm_p50 > 1e-12)
        else None
    )

    if p_sat >= 0.05:
        q_status = "SATURATED_CRITICAL"
    elif wait_p95 is None or (wait_p95 > 2.5 * mean_s_emp) or (rho_p95 >= 0.88):
        q_status = "HEAVY_TAIL_WAIT_WARNING"
    elif rho_med >= 0.72 or cs2_med >= 2.0:
        q_status = "ELEVATED_CONGESTION"
    else:
        q_status = "STABLE_FLOW"

    return {
        "inference_method": "scale_invariant_laplace_conjugate",
        "num_servers": c,
        "empirical_arrival_rate": round(mean_arr, 6),
        "arrival_dispersion_ca2": round(ca2, 4),
        "empirical_mean_service_time": round(mean_s_emp, 6),
        "weibull_k_map": round(k_hat, 4),
        "weibull_k_median": round(k_med, 4),
        "weibull_k_hdi95": [round(_pct(k_s, 0.025) or k_hat, 4), round(_pct(k_s, 0.975) or k_hat, 4)],
        "weibull_scale_map": round(mean_s_emp * eta_hat, 6),
        "service_cs2_median": round(cs2_med, 4),
        "rho_median": round(rho_med, 4),
        "rho_p95": round(rho_p95, 4),
        "rho_hdi95": [round(_pct(rho_s, 0.025) or 0.0, 4), round(_pct(rho_s, 0.975) or 0.0, 4)],
        "p_saturation": round(p_sat, 4),
        "expected_wait_p50": round(wait_p50, 6) if wait_p50 is not None else None,
        "expected_wait_p95": round(wait_p95, 6) if wait_p95 is not None else None,
        "total_settlement_p50": round(total_p50, 6) if total_p50 is not None else None,
        "total_settlement_p95": round(total_p95, 6) if total_p95 is not None else None,
        "heavy_tail_vs_mmc_wait_multiplier": heavy_tail_wait_mult,
        "queue_regime_status": q_status,
        "attestation": "probabilistic_structural",
    }


def fit_queue_posterior_nuts(
    arrival_counts: Sequence[float],
    service_times: Sequence[float],
    num_servers: int = 1,
    service_to_arrival_unit_scale: float = 1.0,
    num_warmup: int = 400,
    num_samples: int = 800,
    num_chains: int = 1,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Optional Full JAX x64 + NumPyro NUTS Posterior Calibration Worker.
    Fixes `bayesian_queue_verifier.py` bugs:
      - Enables `jax_enable_x64=True` (prevents float32 `gamma(1 + 1/k)` overflow),
      - Normalizes `service_times` by empirical mean (scale-invariant priors),
      - Shifts `k = WEIBULL_K_MIN + k_excess` (safe support),
      - Computes Allen-Cunneen waiting-time quantiles alongside `P(rho >= 1)`,
      - Zero `exec()` / zero LLM code evaluation.
    """
    import jax
    jax.config.update("jax_enable_x64", True)
    import jax.numpy as jnp
    import numpyro
    import numpyro.distributions as dist
    from numpyro.infer import MCMC, NUTS

    arr = jnp.asarray([float(x) for x in arrival_counts], dtype=jnp.float64)
    srv = jnp.asarray([float(x) for x in service_times], dtype=jnp.float64)
    mean_s_emp = float(jnp.mean(srv))
    norm_s = srv / mean_s_emp
    mean_arr = float(jnp.mean(arr))
    c = max(1, int(num_servers))
    unit_scale = _clamp(service_to_arrival_unit_scale, 1e-9, 1e9)

    def _model(arr_obs: Any, norm_s_obs: Any) -> None:
        lam = numpyro.sample(
            "lambda_",
            dist.Gamma(concentration=1.0, rate=1.0 / max(mean_arr, 1e-3)),
        )
        with numpyro.plate("N_arrivals", arr_obs.shape[0]):
            numpyro.sample("obs_arrivals", dist.Poisson(lam), obs=arr_obs)

        k_excess = numpyro.sample("k_excess", dist.LogNormal(0.0, 0.75))
        k = numpyro.deterministic("weibull_k", WEIBULL_K_MIN + k_excess)
        eta = numpyro.sample("weibull_scale_norm", dist.LogNormal(0.0, 0.5))
        with numpyro.plate("N_service", norm_s_obs.shape[0]):
            numpyro.sample(
                "obs_service",
                dist.Weibull(scale=eta, concentration=k),
                obs=norm_s_obs,
            )
        mean_norm = eta * jnp.exp(jax.scipy.special.gammaln(1.0 + 1.0 / k))
        numpyro.deterministic("rho", (lam * mean_s_emp * mean_norm * unit_scale) / float(c))

    mcmc = MCMC(
        NUTS(_model),
        num_warmup=num_warmup,
        num_samples=num_samples,
        num_chains=num_chains,
        progress_bar=False,
    )
    mcmc.run(jax.random.PRNGKey(seed), arr, norm_s)
    samples = mcmc.get_samples()
    rho_list = [float(x) for x in samples["rho"]]
    k_list = [float(x) for x in samples["weibull_k"]]
    eta_list = [float(x) for x in samples["weibull_scale_norm"]]

    var_arr = float(jnp.var(arr, ddof=1)) if arr.shape[0] > 1 else mean_arr
    ca2 = max(0.25, min(10.0, var_arr / max(mean_arr, 1e-9))) if mean_arr > 0.0 else 1.0

    waits: List[float] = []
    cs2s: List[float] = []
    for r_i, k_i, e_i in zip(rho_list, k_list, eta_list):
        ms_i, cs2_i = weibull_moments(k_i, mean_s_emp * e_i)
        cs2s.append(cs2_i)
        w_i = allen_cunneen_wait(c, r_i, ms_i, cs2_i, ca2=ca2)
        if math.isfinite(w_i):
            waits.append(w_i)

    rho_s = sorted(rho_list)
    k_s = sorted(k_list)
    cs2_s = sorted(cs2s)
    waits.sort()
    n_tot = len(rho_s)
    p_sat = sum(1 for r in rho_s if r >= 1.0) / float(max(1, n_tot))
    return {
        "inference_method": "jax_x64_numpyro_nuts",
        "num_servers": c,
        "empirical_mean_service_time": round(mean_s_emp, 6),
        "weibull_k_median": round(k_s[n_tot // 2], 4),
        "weibull_k_hdi95": [round(k_s[int(0.025 * n_tot)], 4), round(k_s[min(n_tot - 1, int(0.975 * n_tot))], 4)],
        "service_cs2_median": round(cs2_s[n_tot // 2], 4),
        "rho_median": round(rho_s[n_tot // 2], 4),
        "rho_hdi95": [round(rho_s[int(0.025 * n_tot)], 4), round(rho_s[min(n_tot - 1, int(0.975 * n_tot))], 4)],
        "p_saturation": round(p_sat, 4),
        "expected_wait_p50": round(waits[len(waits) // 2], 6) if waits else None,
        "expected_wait_p95": round(waits[min(len(waits) - 1, int(0.95 * len(waits)))], 6) if waits else None,
        "attestation": "probabilistic_structural",
    }


# ==============================================================================
# LAYER 3: COUPLED OPERATING + TREASURY ALM ENGINE v2.0
# ==============================================================================

def _cholesky_4x4(mat: List[List[float]]) -> List[List[float]]:
    """Pure-stdlib Cholesky lower-triangular factor `L` (`L L^T = mat`) for 4x4 SPD matrices."""
    n = len(mat)
    L = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = sum(L[i][k] * L[j][k] for k in range(j))
            if i == j:
                L[i][j] = math.sqrt(max(1e-12, mat[i][i] - s))
            else:
                L[i][j] = (mat[i][j] - s) / L[j][j]
    return L


def _blend_crisis_corr(base_corr: List[List[float]], stress_blend: float, crisis_rho: float = 0.85) -> List[List[float]]:
    """
    Stress-blends off-diagonal correlations among risky sleeves (indices 0, 1, 2) toward
    `crisis_rho` during macro tail shocks while keeping Sovereign T-Bills (index 3) decoupled.
    """
    b = _clamp(stress_blend, 0.0, 1.0)
    out = [row[:] for row in base_corr]
    for i in range(3):
        for j in range(3):
            if i != j:
                out[i][j] = (1.0 - b) * base_corr[i][j] + b * max(base_corr[i][j], crisis_rho)
    return out


def evaluate_operating_shock(
    raw_state: Dict[str, Any],
    n_sims: int = DEFAULT_N_SIMS,
    seed: int = 42,
    return_world_state: bool = False,
) -> Dict[str, Any]:
    """
    v2.0 26-Week Coupled Heavy-Tailed Operating Cashflow & Sovereign Buffer Solver (`B*`).

    Remediations verified vs. v1:
      - Exact bit-level parity with `aladdin_kernel.js` (no hidden w_scale drift, exact top_k rounding).
      - Revenue-conserving heavy-tailed AR settlement queue + explicit `credit_default_rate`
        and `ending_ar_pipeline_cad` (zero phantom 50% late-invoice deletion).
      - Unclipped Student-t(op_tail_df) revenue shocks + shared systematic macro shock `Z_macro`.
      - Asymmetric financing: positive balances earn `sovereign_tbill_apy`, negative cash pays
        `credit_line_apr` (captured directly in `cvar_95_shortfall_cad` and `overdraft_interest_cvar95_cad`).
    """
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
    ar_share = _clamp(raw_state.get("ar_invoice_share", 0.42), 0.05, 0.90)
    ar_base_delay = _clamp(raw_state.get("ar_base_delay_weeks", 1.8), 0.5, 12.0)
    ar_weibull_k = _clamp(raw_state.get("ar_weibull_k", 0.85), WEIBULL_K_MIN, 4.0)
    ar_queue_rho = _clamp(raw_state.get("ar_queue_rho", 0.55), 0.05, 0.96)
    credit_def_rate = _clamp(raw_state.get("credit_default_rate", 0.02), 0.0, 0.35)
    p_emerg = _clamp(raw_state.get("emergency_weekly_prob", 0.055), 0.0, 0.50)
    weibull_k = _clamp(raw_state.get("weibull_k", 0.76), 0.40, 3.00)
    w_scale = _clamp(raw_state.get("weibull_scale_cad", 440.0), 25.0, 250000.0)
    op_tail_df = _clamp(raw_state.get("op_tail_df", 4.5), 2.6, 50.0)
    rho_ww = _clamp(raw_state.get("wrong_way_corr", 0.45), 0.0, 0.90)
    tbill_apy = _clamp(raw_state.get("sovereign_tbill_apy", DEFAULT_TBILL_APY), 0.0, 0.25)
    credit_apr = _clamp(raw_state.get("credit_line_apr", DEFAULT_CREDIT_LINE_APR), 0.0, 0.45)
    regime_stress = _clamp(raw_state.get("regime_stress_weight", 0.0), 0.0, 1.0)

    rng = Mulberry32(seed)
    base_margin = inflow0 - outflow0
    fg_base = outflow0 * fg_share
    inc_std = inflow0 * inc_cv
    inv_k = 1.0 / weibull_k
    w_cap = w_scale * 50.0  # Numerical overflow guard only (unclipped 99.9%+ Weibull tail)

    # Queue congestion amplifier for AR settlement times from Allen-Cunneen scaling
    _, cs2_ar = weibull_moments(ar_weibull_k, 1.0)
    ar_inv_k = 1.0 / ar_weibull_k
    ar_gamma_inv = 1.0 / math.exp(math.lgamma(1.0 + ar_inv_k))
    congestion_mult = 1.0 + min(
        4.0,
        0.25 * (1.0 + cs2_ar) * (ar_queue_rho / max(0.04, 1.0 - ar_queue_rho)),
    )
    eff_ar_delay_scale = ar_base_delay * congestion_mult * ar_gamma_inv

    weekly_rf = (1.0 + tbill_apy) ** (1.0 / 52.0) - 1.0
    r_eff = tbill_pct * weekly_rf
    growth = 1.0 + r_eff
    weekly_borrow = (1.0 + credit_apr) ** (1.0 / 52.0) - 1.0
    borrow_growth = 1.0 + weekly_borrow
    disc_factors = [growth ** (-(t + 1)) for t in range(HORIZON_WEEKS)]

    # Decompose operating revenue shock into systematic macro factor + idiosyncratic Student-t
    macro_load = rho_ww * (1.0 + 0.15 * regime_stress)
    macro_load = min(0.92, macro_load)
    idio_load = math.sqrt(max(0.0, 1.0 - macro_load * macro_load))

    tot_e = tot_r = tot_i = tot_w = 0.0
    tot_invoiced_late = tot_recovered_in_h = tot_ending_ar = tot_credit_def = 0.0
    min_balances: List[float] = []
    shortfalls: List[float] = []
    req_buffers: List[float] = []
    overdraft_interests: List[float] = []
    world_macros: List[float] = []
    week_matrix: List[List[float]] = [[] for _ in range(HORIZON_WEEKS + 1)]

    for _ in range(n_sims):
        # Shared Student-t systematic macro shock Z_macro (negative = macro/demand crisis!)
        z_macro = rng.unit_student_t(op_tail_df)
        world_macros.append(z_macro)

        # In negative macro crises (z_macro < 0), freight/energy pressure rises smoothly (no 0.75 floor)
        world_mult = math.exp(max(-0.60, min(1.50, -0.14 * z_macro + 0.08 * rng.std_normal())))
        delayed_rec = [0.0] * (HORIZON_WEEKS + 22)
        cash = b_cur
        min_c = b_cur
        disc_cum = 0.0
        min_disc_cum = 0.0
        od_interest = 0.0
        week_matrix[0].append(b_cur)

        # Macro stress modestly lifts weekly late-payout probability (wrong-way AR contagion)
        world_p_late = min(0.65, p_late * (1.0 + max(0.0, -z_macro) * 0.25))

        for t in range(HORIZON_WEEKS):
            pump_noise = (rng.random() + rng.random()) * 0.02
            e_drag = fg_base * (shock_pct * world_mult + pump_noise)
            r_drag = rate_jump

            # Unclipped variance-matched Student-t operating revenue shock coupled to Z_macro
            if inc_std > 0.0:
                eps_t = rng.unit_student_t(op_tail_df)
                inc_noise = inc_std * (macro_load * (z_macro / math.sqrt(HORIZON_WEEKS)) * 2.5 + idio_load * eps_t)
            else:
                inc_noise = 0.0

            # Revenue-conserving heavy-tailed M/G/c AR settlement lag + separate bad debt
            late_dip = 0.0
            if rng.random() < world_p_late:
                late_dip = ar_share * inflow0
                bad_debt = late_dip * credit_def_rate
                recoverable = late_dip - bad_debt
                u_ar = min(0.9999, max(1e-6, rng.random()))
                lag_raw = eff_ar_delay_scale * ((-math.log(1.0 - u_ar)) ** ar_inv_k)
                lag_w = max(1, min(20, int(math.floor(lag_raw + 0.5))))
                tot_invoiced_late += late_dip
                tot_credit_def += bad_debt
                if t + lag_w < HORIZON_WEEKS:
                    delayed_rec[t + lag_w] += recoverable
                    tot_recovered_in_h += recoverable
                else:
                    tot_ending_ar += recoverable

            net_inc = inc_noise - late_dip + delayed_rec[t]
            i_drag = max(0.0, -net_inc)

            w_drag = 0.0
            if rng.random() < p_emerg:
                u = min(0.99998, max(1e-6, rng.random()))
                w_drag = min(w_cap, w_scale * ((-math.log(1.0 - u)) ** inv_k))

            tot_e += e_drag
            tot_r += r_drag
            tot_i += i_drag
            tot_w += w_drag

            d_t = base_margin + net_inc - e_drag - r_drag - w_drag
            disc_cum += disc_factors[t] * d_t
            if disc_cum < min_disc_cum:
                min_disc_cum = disc_cum

            # Asymmetric financing: positive reserve earns T-Bill yield; deficit pays credit-line APR
            if cash >= 0.0:
                cash = cash * growth + d_t
            else:
                int_charge = (-cash) * weekly_borrow
                od_interest += int_charge
                cash = cash * borrow_growth + d_t

            if cash < min_c:
                min_c = cash
            week_matrix[t + 1].append(cash)

        min_balances.append(min_c)
        shortfalls.append(max(0.0, -min_c))
        req_buffers.append(max(0.0, -min_disc_cum))
        overdraft_interests.append(od_interest)

    sf_sorted = sorted(shortfalls)
    req_sorted = sorted(req_buffers)
    min_sorted = sorted(min_balances)
    od_sorted = sorted(overdraft_interests)

    p_sf = sum(1 for m in min_balances if m < 0.0) / float(n_sims)
    tail_idx = max(0, int(0.95 * n_sims))
    cvar_95 = sum(sf_sorted[tail_idx:]) / max(1, n_sims - tail_idx)
    od_cvar_95 = sum(od_sorted[tail_idx:]) / max(1, n_sims - tail_idx)

    target_idx = min(n_sims - 1, int(round((1.0 - SAFETY_RUIN_CEILING) * n_sims)))
    raw_b_star = req_sorted[target_idx]
    b_star = float(math.ceil((raw_b_star + 1.0) / 10.0) * 10.0) if raw_b_star > 0.0 else 0.0
    b_gap = max(0.0, round(b_star - b_cur, 2))

    monthly_ess = max(1.0, 4.0 * outflow0)
    ruin_pen = min(55.0, p_sf * 110.0)
    tail_pen = min(25.0, 25.0 * (cvar_95 / monthly_ess))
    gap_pen = min(20.0, 20.0 * (b_gap / max(1.0, b_star))) if b_star > 0.0 else 0.0
    score = round(max(0.0, min(100.0, 100.0 - (ruin_pen + tail_pen + gap_pen))), 1)

    avg_drags = {
        "energy_freight_pass_through": round(tot_e / n_sims, 2),
        "rate_lease_renewal_step_up": round(tot_r / n_sims, 2),
        "income_volatility_ar_queue_lag": round(tot_i / n_sims, 2),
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

    tbill_yield_6m = round(b_cur * tbill_pct * ((1.0 + tbill_apy) ** 0.5 - 1.0), 2)
    avg_late_inv = tot_invoiced_late / n_sims
    avg_rec_h = tot_recovered_in_h / n_sims
    avg_end_ar = tot_ending_ar / n_sims
    avg_def = tot_credit_def / n_sims

    result: Dict[str, Any] = {
        "kernel_version": KERNEL_VERSION,
        "n_sims": n_sims,
        "seed": seed,
        "title": str(raw_state.get("title", "Custom Operating Scenario")),
        "resilience_score_0_100": score,
        "p_shortfall_6m": round(p_sf, 4),
        "p_shortfall_pct": round(p_sf * 100.0, 2),
        "cvar_95_shortfall_cad": round(cvar_95, 2),
        "overdraft_interest_cvar95_cad": round(od_cvar_95, 2),
        "p05_min_cash_cad": round(min_sorted[max(0, int(0.05 * n_sims))], 2),
        "current_reserve_cad": round(b_cur, 2),
        "sovereign_buffer_b_star_cad": round(b_star, 2),
        "buffer_gap_cad": b_gap,
        "weekly_savings_step_cad": round(b_gap / float(HORIZON_WEEKS), 2),
        "tbill_yield_6m_cad": tbill_yield_6m,
        "sovereign_tbill_apy": round(tbill_apy, 4),
        "credit_line_apr": round(credit_apr, 4),
        "is_operating_sheltered": p_sf <= SAFETY_RUIN_CEILING,
        "ar_conservation_audit": {
            "avg_deferred_invoiced_cad": round(avg_late_inv, 2),
            "avg_collected_in_horizon_cad": round(avg_rec_h, 2),
            "avg_ending_ar_pipeline_cad": round(avg_end_ar, 2),
            "avg_credit_defaults_cad": round(avg_def, 2),
            "conservation_residual_cad": round(avg_late_inv - (avg_rec_h + avg_end_ar + avg_def), 6),
            "queue_congestion_multiplier": round(congestion_mult, 3),
        },
        "attribution_pct": attr_pct,
        "attribution_cad_6m": avg_drags,
        "fan_chart_26w": {"p05": fan_p05, "p50": fan_p50, "p95": fan_p95},
    }
    if return_world_state:
        result["_world_state"] = {
            "world_macros": world_macros,
            "operating_shortfalls": shortfalls,
            "op_tail_df": op_tail_df,
            "wrong_way_corr": rho_ww,
            "regime_stress_weight": regime_stress,
        }
    return result


# --- Exact Analytical Student-t Quantile & Expected Shortfall (McNeil, Frey & Embrechts 2015) ---

def _betacf(a: float, b: float, x: float) -> float:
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
    coupled_world_state: Optional[Dict[str, Any]] = None,
    crisis_corr_target: float = 0.85,
    sovereign_tbill_apy: float = DEFAULT_TBILL_APY,
    seed: int = 104729,
) -> Dict[str, Any]:
    """
    Evaluate 6-month (0.5-year) portfolio VaR & Expected Shortfall (`CVaR_99`) under
    Gaussian vs. Variance-Matched Student-t(df), PLUS Coupled Joint Macro-Operating
    Wrong-Way Stress with Crisis Correlation Contagion, and run the 4-Seat Belnap Gate.
    """
    cap = _clamp(portfolio_cad, 1000.0, 1e9)
    df = _clamp(df_tail, 2.5, 50.0)
    loss_cap_pct = _clamp(max_loss_budget_pct, 0.02, 0.60)
    op_res = _clamp(operating_liquid_reserve_cad, 0.0, 1e8)
    b_star = _clamp(sovereign_buffer_b_star_cad, 0.0, 1e8)
    tbill_apy = _clamp(sovereign_tbill_apy, 0.0, 0.25)
    c_rho = _clamp(crisis_corr_target, 0.50, 0.98)

    if len(raw_weights) != 4 or any(isinstance(w, bool) or float(w) < 0.0 for w in raw_weights):
        raise ValueError("raw_weights must be 4 non-negative sleeve weights.")
    w_sum = sum(float(w) for w in raw_weights)
    if w_sum <= 0.0:
        raise ValueError("At least one sleeve weight must be > 0.")
    w = [float(x) / w_sum for x in raw_weights]

    sleeves = [dict(s) for s in ASSET_SLEEVES]
    sleeves[3]["mu_ann"] = tbill_apy

    horizon_yr = 0.5
    mu_6m = sum(w[i] * sleeves[i]["mu_ann"] * horizon_yr for i in range(4))
    cov_6m = [
        [
            SLEEVE_CORR[i][j] * sleeves[i]["vol_ann"] * sleeves[j]["vol_ann"] * horizon_yr
            for j in range(4)
        ]
        for i in range(4)
    ]
    var_6m = sum(w[i] * w[j] * cov_6m[i][j] for i in range(4) for j in range(4))
    sigma_6m = math.sqrt(max(1e-12, var_6m))

    # Crisis-contagion covariance (blending risky sleeve correlations toward crisis_rho)
    regime_stress = float((coupled_world_state or {}).get("regime_stress_weight", 0.0))
    crisis_corr = _blend_crisis_corr(SLEEVE_CORR, stress_blend=max(0.65, regime_stress), crisis_rho=c_rho)
    cov_crisis_6m = [
        [
            crisis_corr[i][j] * sleeves[i]["vol_ann"] * sleeves[j]["vol_ann"] * horizon_yr
            for j in range(4)
        ]
        for i in range(4)
    ]
    var_crisis_6m = sum(w[i] * w[j] * cov_crisis_6m[i][j] for i in range(4) for j in range(4))
    sigma_crisis_6m = math.sqrt(max(1e-12, var_crisis_6m))

    marg_var = [w[i] * sum(cov_6m[i][j] * w[j] for j in range(4)) for i in range(4)]
    risk_attr = {
        sleeves[i]["id"]: round((marg_var[i] / max(1e-12, var_6m)) * 100.0, 1)
        for i in range(4)
    }
    top_sleeve = max(risk_attr, key=lambda k: risk_attr[k])
    risk_attr[top_sleeve] = round(risk_attr[top_sleeve] + round(100.0 - sum(risk_attr.values()), 1), 1)

    q = 0.01
    z_99 = -2.3263478740408408
    phi_z99 = math.exp(-0.5 * z_99 * z_99) / math.sqrt(2.0 * math.pi)
    gauss_var99_pct = max(0.0, -(mu_6m + sigma_6m * z_99))
    gauss_cvar99_pct = max(0.0, -mu_6m + sigma_6m * (phi_z99 / q))

    scale_t = sigma_6m * math.sqrt((df - 2.0) / df)
    t_q = student_t_ppf(q, df)
    ft_q = student_t_pdf(t_q, df)
    stud_var99_pct = max(0.0, -(mu_6m + scale_t * t_q))
    stud_cvar99_pct = max(0.0, -mu_6m + scale_t * (ft_q / q) * ((df + t_q * t_q) / (df - 1.0)))

    # Crisis-contagion analytical Student-t CVaR_99
    scale_t_crisis = sigma_crisis_6m * math.sqrt((df - 2.0) / df)
    crisis_cvar99_pct = max(0.0, -mu_6m + scale_t_crisis * (ft_q / q) * ((df + t_q * t_q) / (df - 1.0)))
    tail_multiplier = stud_cvar99_pct / max(1e-9, gauss_cvar99_pct)

    # Coupled Joint Macro-Operating Wrong-Way Stress (when Tab 1 world_state is provided)
    joint_stress: Optional[Dict[str, Any]] = None
    if coupled_world_state and coupled_world_state.get("world_macros"):
        macros: List[float] = coupled_world_state["world_macros"]
        op_sfs: List[float] = coupled_world_state["operating_shortfalls"]
        n_w = len(macros)
        rho_ww = _clamp(coupled_world_state.get("wrong_way_corr", 0.45), 0.0, 0.90)
        chol_base = _cholesky_4x4(SLEEVE_CORR)
        chol_crisis = _cholesky_4x4(crisis_corr)
        vols_6m = [s["vol_ann"] * math.sqrt(horizon_yr) for s in sleeves]
        mus_6m = [s["mu_ann"] * horizon_yr for s in sleeves]

        rng_p = Mulberry32(seed)
        port_losses: List[float] = []
        joint_losses: List[float] = []
        indep_joint_losses: List[float] = []
        # Deterministic cyclic offset separates operating and portfolio worlds for independent baseline
        shift = max(1, (n_w * 37) // 100)

        for idx in range(n_w):
            zm = macros[idx]
            # Heavy-tail Student-t common mixing scale for the portfolio sleeves
            chi2_p = rng_p.gamma(0.5 * df, 2.0)
            t_mix = math.sqrt((df - 2.0) / max(1e-12, chi2_p))
            # Crisis contagion triggers when macro factor enters left tail (< -1.5) or Cyberstride flags step
            in_crisis = (zm < -1.5) or (regime_stress >= 0.60)
            L = chol_crisis if in_crisis else chol_base
            # Couple risky sleeves' first principal factor directly to Tab 1 systematic Z_macro
            idio_0 = rng_p.std_normal()
            z_raw = [
                rho_ww * zm + math.sqrt(max(0.0, 1.0 - rho_ww * rho_ww)) * idio_0,
                rng_p.std_normal(),
                rng_p.std_normal(),
                rng_p.std_normal(),
            ]
            # Correlate via Cholesky and scale risky sleeves by common Student-t mixing factor
            port_ret = 0.0
            for i in range(4):
                corr_z = sum(L[i][j] * z_raw[j] for j in range(i + 1))
                shock_i = (corr_z * t_mix) if i < 3 else corr_z
                port_ret += w[i] * (mus_6m[i] + vols_6m[i] * shock_i)
            p_loss = max(0.0, -port_ret * cap)
            port_losses.append(p_loss)
            joint_losses.append(p_loss + op_sfs[idx])
            indep_joint_losses.append(p_loss + op_sfs[(idx + shift) % n_w])

        tail_99_idx = max(0, int(0.99 * n_w))
        tail_95_idx = max(0, int(0.95 * n_w))
        pl_s = sorted(port_losses)
        jl_s = sorted(joint_losses)
        il_s = sorted(indep_joint_losses)

        mc_port_cvar99 = sum(pl_s[tail_99_idx:]) / max(1, n_w - tail_99_idx)
        joint_cvar99 = sum(jl_s[tail_99_idx:]) / max(1, n_w - tail_99_idx)
        indep_cvar99 = sum(il_s[tail_99_idx:]) / max(1, n_w - tail_99_idx)
        joint_cvar95 = sum(jl_s[tail_95_idx:]) / max(1, n_w - tail_95_idx)
        ww_surcharge = max(0.0, joint_cvar99 - indep_cvar99)
        joint_stress = {
            "n_coupled_worlds": n_w,
            "wrong_way_corr": round(rho_ww, 3),
            "crisis_corr_target": round(c_rho, 3),
            "crisis_analytical_cvar99_pct": round(crisis_cvar99_pct * 100.0, 2),
            "mc_portfolio_cvar99_cad": round(mc_port_cvar99, 2),
            "coupled_joint_cvar95_cad": round(joint_cvar95, 2),
            "coupled_joint_cvar99_cad": round(joint_cvar99, 2),
            "independent_joint_cvar99_cad": round(indep_cvar99, 2),
            "wrong_way_surcharge_cad": round(ww_surcharge, 2),
            "wrong_way_multiplier": round(joint_cvar99 / max(1.0, indep_cvar99), 3),
        }

    # Effective fat-tail risk includes crisis correlation pressure when regime stress is active
    effective_tail_cvar_pct = (
        max(stud_cvar99_pct, crisis_cvar99_pct) if regime_stress >= 0.50 else stud_cvar99_pct
    )

    volatile_max = max(w[0], w[1], w[2])
    seat_buffer_ok = op_res >= b_star
    seat_tail_ok = effective_tail_cvar_pct <= loss_cap_pct
    seat_conc_ok = volatile_max <= 0.65
    gaussian_illusion_split = (gauss_cvar99_pct <= loss_cap_pct) and (effective_tail_cvar_pct > loss_cap_pct)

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
            f"{effective_tail_cvar_pct*100:.1f}% (${effective_tail_cvar_pct*cap:,.0f}). Quarantined!"
        )
    elif not seat_tail_ok or not seat_conc_ok:
        belnap_state = "FALSE (HOLD — EXCEEDS TAIL OR CONCENTRATION CAP)"
        gate_color = "amber"
        gate_reason = (
            f"Heavy-tail 99% CVaR ({effective_tail_cvar_pct*100:.1f}%) or single-sleeve concentration "
            f"({volatile_max*100:.0f}% vs 65% cap) exceeds policy limits."
        )
    else:
        belnap_state = "TRUE (PASS — WITHIN SIMULATED ALM & FAT-TAIL BUDGET)"
        gate_color = "green"
        gate_reason = (
            f"Operating reserve covers B* (${b_star:,.0f}), single-sleeve cap holds ({volatile_max*100:.0f}%), "
            f"and fat-tailed 99% CVaR ({effective_tail_cvar_pct*100:.1f}% / ${effective_tail_cvar_pct*cap:,.0f}) fits within your "
            f"{loss_cap_pct*100:.1f}% simulated loss budget."
        )

    alm_score = round(
        max(
            0.0,
            min(
                100.0,
                100.0
                - (0.0 if seat_buffer_ok else 40.0)
                - max(0.0, (effective_tail_cvar_pct - loss_cap_pct) * 220.0)
                - max(0.0, (volatile_max - 0.65) * 100.0),
            ),
        ),
        1,
    )

    return {
        "kernel_version": KERNEL_VERSION,
        "portfolio_cad": round(cap, 2),
        "normalized_weights": {sleeves[i]["id"]: round(w[i], 4) for i in range(4)},
        "expected_return_6m_pct": round(mu_6m * 100.0, 2),
        "volatility_6m_pct": round(sigma_6m * 100.0, 2),
        "crisis_volatility_6m_pct": round(sigma_crisis_6m * 100.0, 2),
        "gaussian_var99_cad": round(gauss_var99_pct * cap, 2),
        "gaussian_cvar99_pct": round(gauss_cvar99_pct * 100.0, 2),
        "gaussian_cvar99_cad": round(gauss_cvar99_pct * cap, 2),
        "student_t_df": df,
        "student_t_var99_cad": round(stud_var99_pct * cap, 2),
        "student_t_cvar99_pct": round(stud_cvar99_pct * 100.0, 2),
        "student_t_cvar99_cad": round(stud_cvar99_pct * cap, 2),
        "crisis_student_t_cvar99_pct": round(crisis_cvar99_pct * 100.0, 2),
        "crisis_student_t_cvar99_cad": round(crisis_cvar99_pct * cap, 2),
        "effective_tail_cvar99_pct": round(effective_tail_cvar_pct * 100.0, 2),
        "fat_tail_cvar_multiplier": round(tail_multiplier, 3),
        "coupled_wrong_way_stress": joint_stress,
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
        "decision_support_notice": (
            "Quantitative risk simulation output only; not registered investment, legal, or fiduciary advice."
        ),
    }


# ==============================================================================
# UNIFIED 3-LAYER PIPELINE: CYBERSTRIDE -> BAYESIAN M/G/c QUEUE -> COUPLED ALM
# ==============================================================================

def _load_cyberstride_module() -> Optional[Any]:
    candidates = [
        Path(__file__).resolve().parent.parent / "cyberstride" / "obb_semiring_cyberstride.py",
        Path(__file__).resolve().parent / "obb_semiring_cyberstride.py",
    ]
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("sweetbrier_cyberstride_v2", str(path))
            if spec and spec.loader:
                mod = importlib.util.module_from_spec(spec)
                sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                return mod
    return None


def run_unified_treasury_pipeline(
    shop_name: str,
    cashflow_series: Sequence[float],
    capability: float,
    potentiality: float,
    arrival_counts: Sequence[float],
    settlement_times: Sequence[float],
    num_servers: int = 2,
    service_to_arrival_unit_scale: float = 1.0 / 7.0,
    alm_state: Optional[Dict[str, Any]] = None,
    portfolio_cad: float = 100000.0,
    portfolio_weights: Optional[List[float]] = None,
    df_tail: float = 3.5,
    max_loss_budget_pct: float = 0.25,
    lower_is_worse: bool = True,
    days_per_week: float = 7.0,
    use_nuts_mcmc: bool = False,
    n_sims: int = DEFAULT_N_SIMS,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    End-to-End Sovereign v2 Math Kernel Pipeline:
      1. Semiring-Cyberstride Class-II DLM + Viterbi Changepoints -> live drift, volatility & regime stress.
      2. Scale-Invariant Bayesian M/G/c Queue -> posterior `rho`, Weibull `(k, scale)`, Allen-Cunneen wait.
      3. Coupled Operating + Portfolio ALM v2 -> exact `B*`, revenue-conserving AR lag, overdraft CVaR,
         and Joint Macro-Operating Wrong-Way Stress + 4-Seat Belnap Gate.
    """
    cs_mod = _load_cyberstride_module()
    if cs_mod is None:
        raise RuntimeError("Sibling obb_semiring_cyberstride.py not found.")

    cs_rep = cs_mod.run_semiring_cyberstride(
        shop_name=shop_name,
        series=cashflow_series,
        capability=capability,
        potentiality=potentiality,
        lower_is_worse=lower_is_worse,
        days_per_week=days_per_week,
    )
    supplier_audit = cs_mod.audit_supplier_network_three_semirings()

    q_rep = evaluate_bayesian_queue_mgc(
        arrival_counts=arrival_counts,
        service_times=settlement_times,
        num_servers=num_servers,
        service_to_arrival_unit_scale=service_to_arrival_unit_scale,
        seed=seed,
    )
    nuts_rep: Optional[Dict[str, Any]] = None
    if use_nuts_mcmc:
        nuts_rep = fit_queue_posterior_nuts(
            arrival_counts=arrival_counts,
            service_times=settlement_times,
            num_servers=num_servers,
            service_to_arrival_unit_scale=service_to_arrival_unit_scale,
            seed=seed,
        )

    # Fuse Layer 1 (Cyberstride) + Layer 2 (Bayesian Queue) into Layer 3 (Coupled ALM)
    base = dict(ALADDIN_PRESETS["osborne_coffee_shop"])
    if alm_state:
        base.update(alm_state)
    base["title"] = f"{shop_name} — Unified Cyberstride + Bayesian Queue + Coupled ALM v2"

    # Inject Cyberstride empirical volatility & structural-break stress
    tel = cs_rep.dlm_telemetry
    base["income_volatility_cv"] = round(max(0.05, min(0.55, tel["empirical_cv"])), 4)
    base["regime_stress_weight"] = round(min(1.0, tel["step_pressure"]), 4)
    if tel["adverse_shift_pct"] > 5.0:
        base["fuel_freight_shock_pct"] = round(
            max(float(base.get("fuel_freight_shock_pct", 0.20)), min(0.85, tel["adverse_shift_pct"] / 100.0)),
            4,
        )

    # Inject Bayesian Queue posterior into AR settlement dynamics
    base["ar_weibull_k"] = round(_clamp(q_rep["weibull_k_median"], WEIBULL_K_MIN, 4.0), 4)
    base["ar_queue_rho"] = round(_clamp(q_rep["rho_median"], 0.05, 0.96), 4)
    mean_delay_weeks = q_rep["empirical_mean_service_time"] * service_to_arrival_unit_scale
    base["ar_base_delay_weeks"] = round(_clamp(mean_delay_weeks, 0.5, 12.0), 4)

    op_rep = evaluate_operating_shock(base, n_sims=n_sims, seed=seed, return_world_state=True)
    world_state = op_rep.pop("_world_state")

    weights = portfolio_weights if portfolio_weights is not None else [0.35, 0.35, 0.20, 0.10]
    alm_rep = evaluate_portfolio_alm_gate(
        portfolio_cad=portfolio_cad,
        raw_weights=weights,
        df_tail=df_tail,
        max_loss_budget_pct=max_loss_budget_pct,
        operating_liquid_reserve_cad=op_rep["current_reserve_cad"],
        sovereign_buffer_b_star_cad=op_rep["sovereign_buffer_b_star_cad"],
        coupled_world_state=world_state,
        sovereign_tbill_apy=float(base.get("sovereign_tbill_apy", DEFAULT_TBILL_APY)),
        seed=seed + 104687,
    )

    payload = {
        "kernel_version": KERNEL_VERSION,
        "shop_name": shop_name,
        "attestation": "probabilistic_structural",
        "layer1_cyberstride": {
            "dominant_regime_recent": cs_rep.dominant_regime_recent,
            "viterbi_changepoints": cs_rep.viterbi_changepoints,
            "dlm_telemetry": cs_rep.dlm_telemetry,
            "beer_triple_index": cs_rep.beer_triple_index,
            "algedonic_alert_count": len(cs_rep.algedonic_alerts),
            "supplier_network_3semiring": supplier_audit,
            "cyberstride_sha256": cs_rep.provenance_sha256,
        },
        "layer2_bayesian_queue": q_rep,
        "layer2_nuts_crosscheck": nuts_rep,
        "layer3_operating_alm": op_rep,
        "layer3_portfolio_alm": alm_rep,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()
    payload["unified_provenance_sha256"] = digest
    return payload


def build_report() -> Dict[str, Any]:
    op = evaluate_operating_shock(
        ALADDIN_PRESETS["osborne_coffee_shop"],
        n_sims=DEFAULT_N_SIMS,
        seed=42,
        return_world_state=True,
    )
    world_state = op.pop("_world_state")
    alm_exposed = evaluate_portfolio_alm_gate(
        portfolio_cad=100000.0,
        raw_weights=[0.35, 0.35, 0.20, 0.10],
        df_tail=3.5,
        max_loss_budget_pct=0.25,
        operating_liquid_reserve_cad=op["sovereign_buffer_b_star_cad"],
        sovereign_buffer_b_star_cad=op["sovereign_buffer_b_star_cad"],
        coupled_world_state=world_state,
    )
    return {
        "dossier": "011-aladdin-alm-v2",
        "kernel_version": KERNEL_VERSION,
        "attestation": "probabilistic_structural",
        "operating_shock_osborne_shop": op,
        "treasury_alm_gaussian_illusion_demo": alm_exposed,
    }


def main() -> None:
    if "--unified-demo" in sys.argv:
        rng = Mulberry32(2026)
        series = [
            360.0 if d == 18 else (820.0 + rng.std_normal() * 18.0 if d < 25 else 575.0 + rng.std_normal() * 18.0)
            for d in range(40)
        ]
        # Net-30/60 B2B invoice arrivals (per week) & heavy-tailed settlement days
        arr = [12, 15, 11, 14, 16, 13, 18, 12, 14, 15, 17, 13]
        srv_days = [8.0, 14.0, 19.0, 26.0, 31.0, 48.0, 11.0, 62.0, 17.0, 29.0, 5.0, 88.0, 22.0, 35.0, 15.0]
        rep = run_unified_treasury_pipeline(
            shop_name="Osborne / Sargent B2B Roastery & Bakery",
            cashflow_series=series,
            capability=900.0,
            potentiality=1100.0,
            arrival_counts=arr,
            settlement_times=srv_days,
            num_servers=60,
            service_to_arrival_unit_scale=1.0 / 7.0,
            use_nuts_mcmc=("--nuts" in sys.argv),
        )
        print(json.dumps(rep, indent=2))
        return

    rep = build_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return

    op = rep["operating_shock_osborne_shop"]
    alm = rep["treasury_alm_gaussian_illusion_demo"]
    ww = alm["coupled_wrong_way_stress"]
    print(f"=== UNIFIED ALM MATH KERNEL v{KERNEL_VERSION} (PROBABILISTIC_STRUCTURAL) ===")
    print(
        f"[Tab 1] {op['title']} ({op['n_sims']} worlds):\n"
        f"    Resilience Score = {op['resilience_score_0_100']}/100 | "
        f"6M Shortfall Risk = {op['p_shortfall_pct']}% | CVaR_95 = ${op['cvar_95_shortfall_cad']:,.2f}\n"
        f"    Overdraft Interest CVaR_95 = ${op['overdraft_interest_cvar95_cad']:,.2f} "
        f"(LOC APR={op['credit_line_apr']*100:.1f}%)\n"
        f"    Current Reserve = ${op['current_reserve_cad']:,.0f} -> "
        f"Sovereign Buffer B* = ${op['sovereign_buffer_b_star_cad']:,.0f} "
        f"(Gap = ${op['buffer_gap_cad']:,.0f})\n"
        f"    AR Revenue Conservation Residual = ${op['ar_conservation_audit']['conservation_residual_cad']:.6f} "
        f"(Ending AR Pipeline = ${op['ar_conservation_audit']['avg_ending_ar_pipeline_cad']:,.2f})"
    )
    print(f"    Attribution (%): {op['attribution_pct']}")
    print(
        f"\n[Tab 2] $100k Treasury/Equity Portfolio (df={alm['student_t_df']}):\n"
        f"    Gaussian 99% CVaR = {alm['gaussian_cvar99_pct']}% (${alm['gaussian_cvar99_cad']:,.2f}) vs. "
        f"Student-t 99% CVaR = {alm['student_t_cvar99_pct']}% (${alm['student_t_cvar99_cad']:,.2f}) "
        f"[{alm['fat_tail_cvar_multiplier']}x fat-tail expansion]\n"
        f"    Coupled Wrong-Way Joint 99% CVaR = ${ww['coupled_joint_cvar99_cad']:,.2f} vs. "
        f"Independent = ${ww['independent_joint_cvar99_cad']:,.2f} "
        f"(Wrong-Way Surcharge = +${ww['wrong_way_surcharge_cad']:,.2f}, {ww['wrong_way_multiplier']}x)\n"
        f"    Belnap ALM Gate -> {alm['belnap_gate_state']}\n"
        f"    Reason: {alm['gate_reason']}"
    )


if __name__ == "__main__":
    main()
