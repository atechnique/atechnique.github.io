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

KERNEL_VERSION: str = "2.2.0"
HORIZON_WEEKS: int = 26
DEFAULT_N_SIMS: int = 2500
DEFAULT_TBILL_APY: float = 0.0425
DEFAULT_CREDIT_LINE_APR: float = 0.12
SAFETY_RUIN_CEILING: float = 0.05
WEIBULL_K_MIN: float = 0.30
WEIBULL_K_MAX: float = 8.00
DEFAULT_PRIOR_STRENGTH_WEEKS: float = 20.0
DEFAULT_FORGETTING_FACTOR: float = 1.0
BAYESIAN_LATE_SEED_XOR: int = 0x9E3779B9
BAYESIAN_EMERG_SEED_XOR: int = 0x85EBCA6B
BAYESIAN_NIG_SEED_XOR: int = 0xC2B2AE35
BAYESIAN_WEIBULL_SEED_XOR: int = 0x27D4EB2F
BAYESIAN_REGIME_SEED_XOR: int = 0x165667B1
WEIBULL_GRID_K_POINTS: int = 17
WEIBULL_GRID_SCALE_POINTS: int = 19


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

    def beta(self, alpha: float, beta: float) -> float:
        """Exact Beta(alpha, beta) draw via two Mulberry32 Gamma draws (bit-exact with JS)."""
        if alpha <= 0.0 or beta <= 0.0:
            raise ValueError("Beta alpha and beta must be > 0.")
        g1 = self.gamma(alpha, 1.0)
        g2 = self.gamma(beta, 1.0)
        tot = g1 + g2
        return (g1 / tot) if tot > 0.0 else (alpha / (alpha + beta))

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
    horizon_weeks: int = HORIZON_WEEKS,
    bayesian_updates: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    v2.1 Coupled Heavy-Tailed Operating Cashflow & Sovereign Buffer Solver (`B*`).

    Phase 1 Bayesian Layer 3 Upgrade:
      - Optional conjugate Beta-Bernoulli updating on `late_payout_prob_weekly` and
        `emergency_weekly_prob` with power-prior forgetting factor `gamma` and exact
        analytical 90% credible intervals via `_betainc_reg`.
      - When `observed_weeks > 0`, draws world-level `(p_late_s, p_emerg_s)` from their
        Beta posteriors via dedicated CRN-coupled secondary PRNG streams so parameter
        uncertainty sits INSIDE the 5% ruin ceiling without perturbing macro/shock RNG.
      - Bit-exact cold-start invariant: when `bayesian_updates` is None or `observed_weeks == 0`,
        zero extra PRNG calls occur and all numeric outputs match v2.0.0 bit-for-bit.
    """
    if isinstance(n_sims, bool) or not isinstance(n_sims, int) or n_sims < 50:
        raise ValueError("n_sims must be an integer >= 50.")
    h_weeks = max(4, min(104, int(horizon_weeks)))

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

    bayes_cfg = bayesian_updates if bayesian_updates is not None else raw_state.get("bayesian_updates")
    bayes_info: Optional[Dict[str, Any]] = None
    late_bayes_active = False
    emerg_bayes_active = False
    nig_bayes_active = False
    weibull_bayes_active = False
    bma_bayes_active = False
    sample_posterior = True
    late_a = late_b = emerg_a = emerg_b = 1.0
    late_post_mean = p_late
    emerg_post_mean = p_emerg
    nig_mu_n = inflow0 - outflow0
    nig_kappa_n = DEFAULT_PRIOR_STRENGTH_WEEKS
    nig_alpha_n = 10.0
    nig_beta_n = 9.0 * max(1.0, inflow0 * max(0.01, inc_cv)) ** 2
    nig_sigma_rms = max(1.0, inflow0 * max(0.01, inc_cv))
    weibull_grid_cdf: List[float] = []
    weibull_grid_pairs: List[Tuple[float, float]] = []
    weibull_k_post_mean = weibull_k
    weibull_scale_post_mean = w_scale
    bma_cdf: List[float] = []
    bma_params: List[Tuple[float, float, float]] = []
    bma_plugin_shift = 0.0
    bma_plugin_vol_mult = 1.0
    bma_plugin_shock_mult = 1.0
    param_rng_late: Optional[Mulberry32] = None
    param_rng_emerg: Optional[Mulberry32] = None
    param_rng_nig: Optional[Mulberry32] = None
    param_rng_weibull: Optional[Mulberry32] = None
    param_rng_regime: Optional[Mulberry32] = None
    if bayes_cfg is not None:
        bayes_info, bayes_runtime = _resolve_layer3_posteriors(
            inflow0=inflow0,
            outflow0=outflow0,
            inc_cv=inc_cv,
            p_late_prior=p_late,
            p_emerg_prior=p_emerg,
            weibull_k_prior=weibull_k,
            w_scale_prior=w_scale,
            bayesian_updates=bayes_cfg,
        )
        sample_posterior = bool(bayes_info["sample_posterior"])
        late_ch = bayes_info["channels"]["late_payout_prob_weekly"]
        emerg_ch = bayes_info["channels"]["emergency_weekly_prob"]
        late_bayes_active = bool(late_ch["channel_active"])
        emerg_bayes_active = bool(emerg_ch["channel_active"])
        late_a = float(late_ch["alpha_post"])
        late_b = float(late_ch["beta_post"])
        late_post_mean = float(late_ch["posterior_mean"])
        emerg_a = float(emerg_ch["alpha_post"])
        emerg_b = float(emerg_ch["beta_post"])
        emerg_post_mean = float(emerg_ch["posterior_mean"])
        if late_bayes_active and sample_posterior:
            param_rng_late = Mulberry32((seed ^ BAYESIAN_LATE_SEED_XOR) & 0xFFFFFFFF)
        if emerg_bayes_active and sample_posterior:
            param_rng_emerg = Mulberry32((seed ^ BAYESIAN_EMERG_SEED_XOR) & 0xFFFFFFFF)

        nig_rt = bayes_runtime.get("nig")
        if nig_rt is not None:
            nig_bayes_active = True
            nig_mu_n = float(nig_rt["mu_n"])
            nig_kappa_n = float(nig_rt["kappa_n"])
            nig_alpha_n = float(nig_rt["alpha_n"])
            nig_beta_n = float(nig_rt["beta_n"])
            nig_sigma_rms = float(nig_rt["sigma_rms"])
            if sample_posterior:
                param_rng_nig = Mulberry32((seed ^ BAYESIAN_NIG_SEED_XOR) & 0xFFFFFFFF)

        weib_rt = bayes_runtime.get("weibull_grid")
        if weib_rt is not None:
            weibull_bayes_active = True
            weibull_grid_cdf = weib_rt["cdf"]
            weibull_grid_pairs = weib_rt["pairs"]
            weibull_k_post_mean = float(weib_rt["k_mean"])
            weibull_scale_post_mean = float(weib_rt["scale_mean"])
            if sample_posterior:
                param_rng_weibull = Mulberry32((seed ^ BAYESIAN_WEIBULL_SEED_XOR) & 0xFFFFFFFF)

        bma_rt = bayes_runtime.get("cyberstride_bma")
        if bma_rt is not None:
            bma_bayes_active = True
            bma_cdf = bma_rt["cdf"]
            bma_params = bma_rt["params"]
            bma_plugin_shift = float(bma_rt["plugin_shift"])
            bma_plugin_vol_mult = float(bma_rt["plugin_vol_mult"])
            bma_plugin_shock_mult = float(bma_rt["plugin_shock_mult"])
            if sample_posterior:
                param_rng_regime = Mulberry32((seed ^ BAYESIAN_REGIME_SEED_XOR) & 0xFFFFFFFF)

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
    disc_factors = [growth ** (-(t + 1)) for t in range(h_weeks)]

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
    world_macros_gauss: List[float] = []
    week_matrix: List[List[float]] = [[] for _ in range(h_weeks + 1)]

    for _ in range(n_sims):
        # Shared Student-t systematic macro shock Z_macro + exact unit-normal latent (zero RNG order drift!)
        z_macro_gauss = rng.std_normal()
        if op_tail_df >= 100.0:
            z_macro = z_macro_gauss
        else:
            chi2_m = rng.gamma(0.5 * op_tail_df, 2.0)
            z_macro = (z_macro_gauss / math.sqrt(max(1e-12, chi2_m / op_tail_df))) * math.sqrt((op_tail_df - 2.0) / op_tail_df)
        world_macros.append(z_macro)
        world_macros_gauss.append(z_macro_gauss)

        # In negative macro crises (z_macro < 0), freight/energy pressure rises smoothly (no 0.75 floor)
        world_mult = math.exp(max(-0.60, min(1.50, -0.14 * z_macro + 0.08 * rng.std_normal())))
        delayed_rec = [0.0] * (h_weeks + 22)
        cash = b_cur
        min_c = b_cur
        disc_cum = 0.0
        min_disc_cum = 0.0
        od_interest = 0.0
        week_matrix[0].append(b_cur)

        # Macro stress modestly lifts weekly late-payout probability (wrong-way AR contagion)
        if late_bayes_active:
            p_late_world = param_rng_late.beta(late_a, late_b) if param_rng_late is not None else late_post_mean
            late_cap = max(0.65, p_late_world)
            world_p_late = min(late_cap, p_late_world * (1.0 + max(0.0, -z_macro) * 0.25))
        else:
            world_p_late = min(0.65, p_late * (1.0 + max(0.0, -z_macro) * 0.25))

        if emerg_bayes_active:
            world_p_emerg = param_rng_emerg.beta(emerg_a, emerg_b) if param_rng_emerg is not None else emerg_post_mean
        else:
            world_p_emerg = p_emerg

        world_base_margin = base_margin
        world_inc_std = inc_std
        world_shock_pct = shock_pct
        world_w_scale = w_scale
        world_inv_k = inv_k
        world_w_cap = w_cap

        if nig_bayes_active:
            if param_rng_nig is not None:
                tau_w = param_rng_nig.gamma(nig_alpha_n, 1.0 / nig_beta_n)
                sig_w = _clamp(1.0 / math.sqrt(max(1e-12, tau_w)), 0.01 * inflow0, 1.25 * inflow0)
                mu_w = _clamp(
                    nig_mu_n + (sig_w / math.sqrt(nig_kappa_n)) * param_rng_nig.std_normal(),
                    -2.0 * outflow0,
                    2.0 * inflow0,
                )
            else:
                sig_w = _clamp(nig_sigma_rms, 0.01 * inflow0, 1.25 * inflow0)
                mu_w = _clamp(nig_mu_n, -2.0 * outflow0, 2.0 * inflow0)
            world_base_margin = mu_w
            world_inc_std = sig_w

        if weibull_bayes_active:
            if param_rng_weibull is not None:
                k_w, s_w = _sample_discrete_cdf(weibull_grid_cdf, weibull_grid_pairs, param_rng_weibull.random())
            else:
                k_w, s_w = weibull_k_post_mean, weibull_scale_post_mean
            world_inv_k = 1.0 / k_w
            world_w_scale = s_w
            world_w_cap = s_w * 50.0

        if bma_bayes_active:
            if param_rng_regime is not None:
                b_shift, b_v_mult, b_s_mult = _sample_discrete_cdf(bma_cdf, bma_params, param_rng_regime.random())
            else:
                b_shift, b_v_mult, b_s_mult = bma_plugin_shift, bma_plugin_vol_mult, bma_plugin_shock_mult
            world_base_margin = _clamp(world_base_margin + b_shift, -2.5 * outflow0, 2.5 * inflow0)
            world_inc_std = world_inc_std * b_v_mult
            world_shock_pct = _clamp(world_shock_pct * b_s_mult, 0.0, 1.50)

        for t in range(h_weeks):
            pump_noise = (rng.random() + rng.random()) * 0.02
            e_drag = fg_base * (world_shock_pct * world_mult + pump_noise)
            r_drag = rate_jump

            # Unclipped variance-matched Student-t operating revenue shock coupled to Z_macro
            if world_inc_std > 0.0:
                eps_t = rng.unit_student_t(op_tail_df)
                inc_noise = world_inc_std * (macro_load * (z_macro / math.sqrt(h_weeks)) * 2.5 + idio_load * eps_t)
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
                if t + lag_w < h_weeks:
                    delayed_rec[t + lag_w] += recoverable
                    tot_recovered_in_h += recoverable
                else:
                    tot_ending_ar += recoverable

            net_inc = inc_noise - late_dip + delayed_rec[t]
            i_drag = max(0.0, -net_inc)

            w_drag = 0.0
            if rng.random() < world_p_emerg:
                u = min(0.99998, max(1e-6, rng.random()))
                w_drag = min(world_w_cap, world_w_scale * ((-math.log(1.0 - u)) ** world_inv_k))

            tot_e += e_drag
            tot_r += r_drag
            tot_i += i_drag
            tot_w += w_drag

            d_t = world_base_margin + net_inc - e_drag - r_drag - w_drag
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

    tbill_yield_6m = round(b_cur * tbill_pct * ((1.0 + tbill_apy) ** (h_weeks / 52.0) - 1.0), 2)
    avg_late_inv = tot_invoiced_late / n_sims
    avg_rec_h = tot_recovered_in_h / n_sims
    avg_end_ar = tot_ending_ar / n_sims
    avg_def = tot_credit_def / n_sims

    result: Dict[str, Any] = {
        "kernel_version": KERNEL_VERSION,
        "horizon_weeks": h_weeks,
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
        "weekly_savings_step_cad": round(b_gap / float(h_weeks), 2),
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
    if bayes_info is not None:
        result["bayesian_ledger"] = bayes_info
    if return_world_state:
        result["_world_state"] = {
            "world_macros": world_macros,
            "world_macros_gauss": world_macros_gauss,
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


def beta_ppf(q: float, alpha: float, beta: float) -> float:
    """Exact analytical Beta(alpha, beta) quantile via 64-step bisection on `_betainc_reg`."""
    if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(float(q)):
        raise ValueError("q must be a finite number in [0, 1].")
    if alpha <= 0.0 or beta <= 0.0:
        raise ValueError("Beta alpha and beta must be > 0.")
    if q <= 0.0:
        return 0.0
    if q >= 1.0:
        return 1.0
    lo, hi = 0.0, 1.0
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        if _betainc_reg(alpha, beta, mid) < q:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def compute_beta_conjugate_posterior(
    prior_mean: float,
    prior_strength_weeks: float = DEFAULT_PRIOR_STRENGTH_WEEKS,
    observed_weeks: int = 0,
    observed_events: float = 0.0,
    event_history: Optional[Sequence[Any]] = None,
    discount_factor: float = DEFAULT_FORGETTING_FACTOR,
) -> Dict[str, Any]:
    """
    Exact conjugate Beta-Bernoulli posterior with optional power-prior forgetting factor `gamma`.
    Supports either aggregate `(observed_weeks, observed_events)` OR weekly binary `event_history`.
    Zero silent coercion: raises explicit ValueError on invalid counts or out-of-range parameters.
    """
    if isinstance(prior_mean, bool) or not isinstance(prior_mean, (int, float)) or not math.isfinite(float(prior_mean)):
        raise ValueError("prior_mean must be a finite number in [0, 1].")
    p_in = float(prior_mean)
    if p_in < 0.0 or p_in > 1.0:
        raise ValueError(f"prior_mean must lie in [0, 1], got {p_in}")

    if isinstance(prior_strength_weeks, bool) or not isinstance(prior_strength_weeks, (int, float)) or not math.isfinite(float(prior_strength_weeks)):
        raise ValueError("prior_strength_weeks must be a finite number in [2, 500].")
    n0 = float(prior_strength_weeks)
    if n0 < 2.0 or n0 > 500.0:
        raise ValueError(f"prior_strength_weeks must lie in [2, 500], got {n0}")

    if isinstance(discount_factor, bool) or not isinstance(discount_factor, (int, float)) or not math.isfinite(float(discount_factor)):
        raise ValueError("discount_factor must be a finite number in (0.5, 1.0].")
    gamma = float(discount_factor)
    if gamma <= 0.50 or gamma > 1.0:
        raise ValueError(f"discount_factor must lie in (0.5, 1.0], got {gamma}")

    p0 = max(1e-4, min(1.0 - 1e-4, p_in))
    alpha_0 = max(1e-3, p0 * n0)
    beta_0 = max(1e-3, (1.0 - p0) * n0)

    if event_history is not None:
        n_obs_raw = len(event_history)
        k_obs_raw = 0.0
        n_eff = 0.0
        k_eff = 0.0
        for idx, raw_y in enumerate(event_history):
            if isinstance(raw_y, bool):
                y = 1 if raw_y else 0
            elif isinstance(raw_y, (int, float)) and not isinstance(raw_y, bool) and raw_y in (0, 1):
                y = int(raw_y)
            else:
                raise ValueError(f"event_history entries must be binary (0 or 1), got {raw_y!r}")
            age = (n_obs_raw - 1) - idx
            w = (gamma ** age) if gamma < 1.0 else 1.0
            n_eff += w
            if y == 1:
                k_obs_raw += 1.0
                k_eff += w
        source_kind = "weekly_binary_history"
    else:
        if isinstance(observed_weeks, bool) or not isinstance(observed_weeks, int) or observed_weeks < 0:
            raise ValueError(f"observed_weeks must be a non-negative integer, got {observed_weeks!r}")
        if isinstance(observed_events, bool) or not isinstance(observed_events, (int, float)) or not math.isfinite(float(observed_events)):
            raise ValueError(f"observed_events must be a finite number, got {observed_events!r}")
        k_in = float(observed_events)
        if k_in < 0.0 or k_in > float(observed_weeks) + 1e-9:
            raise ValueError(f"observed_events ({k_in}) must satisfy 0 <= events <= observed_weeks ({observed_weeks}).")
        k_in = min(float(observed_weeks), k_in)
        n_obs_raw = observed_weeks
        k_obs_raw = k_in
        if n_obs_raw == 0:
            n_eff = 0.0
            k_eff = 0.0
        elif gamma >= 1.0 - 1e-12:
            n_eff = float(n_obs_raw)
            k_eff = k_in
        else:
            n_eff = (1.0 - (gamma ** n_obs_raw)) / (1.0 - gamma)
            k_eff = n_eff * (k_in / float(n_obs_raw))
        source_kind = "aggregate_counts"

    alpha_post = alpha_0 + k_eff
    beta_post = beta_0 + max(0.0, n_eff - k_eff)
    denom = alpha_post + beta_post
    post_mean = alpha_post / denom
    post_sd = math.sqrt((alpha_post * beta_post) / (denom * denom * (denom + 1.0)))
    ci90_lo = beta_ppf(0.05, alpha_post, beta_post)
    ci90_hi = beta_ppf(0.95, alpha_post, beta_post)
    prior_weight_share = (alpha_0 + beta_0) / denom
    empirical_rate = (k_eff / n_eff) if n_eff > 0.0 else None

    return {
        "source_kind": source_kind,
        "observed_weeks": n_obs_raw,
        "observed_events": round(k_obs_raw, 4),
        "effective_weeks": round(n_eff, 4),
        "effective_events": round(k_eff, 4),
        "discount_factor": round(gamma, 4),
        "prior_mean": round(p_in, 6),
        "prior_strength_weeks": round(n0, 2),
        "alpha_0": round(alpha_0, 6),
        "beta_0": round(beta_0, 6),
        "alpha_post": round(alpha_post, 6),
        "beta_post": round(beta_post, 6),
        "posterior_mean": round(post_mean, 6),
        "posterior_sd": round(post_sd, 6),
        "ci90_low": round(ci90_lo, 6),
        "ci90_high": round(ci90_hi, 6),
        "posterior_shift": round(post_mean - p_in, 6),
        "prior_weight_share": round(prior_weight_share, 4),
        "empirical_rate": round(empirical_rate, 6) if empirical_rate is not None else None,
        "channel_active": n_obs_raw > 0,
    }


def _resolve_layer3_beta_posteriors(
    p_late_prior: float,
    p_emerg_prior: float,
    bayesian_updates: Dict[str, Any],
) -> Dict[str, Any]:
    if not isinstance(bayesian_updates, dict):
        raise ValueError("bayesian_updates must be a dictionary.")

    base_n0 = float(bayesian_updates.get("prior_strength_weeks", DEFAULT_PRIOR_STRENGTH_WEEKS))
    late_n0 = float(bayesian_updates.get("late_prior_strength_weeks", base_n0))
    emerg_n0 = float(bayesian_updates.get("emergency_prior_strength_weeks", base_n0))
    gamma = float(bayesian_updates.get("discount_factor", DEFAULT_FORGETTING_FACTOR))
    sample_post = bool(bayesian_updates.get("sample_posterior", True))
    upd_late = bool(bayesian_updates.get("update_late_payout", True))
    upd_emerg = bool(bayesian_updates.get("update_emergency", True))

    obs_wks_global = bayesian_updates.get("observed_weeks", 0)
    if isinstance(obs_wks_global, bool) or not isinstance(obs_wks_global, int) or obs_wks_global < 0:
        raise ValueError(f"observed_weeks must be a non-negative integer, got {obs_wks_global!r}")

    late_hist = bayesian_updates.get("late_payout_history")
    late_cnt = bayesian_updates.get("late_payout_weeks")
    late_has_obs = upd_late and ((late_hist is not None and len(late_hist) > 0) or (late_cnt is not None and obs_wks_global > 0))
    if upd_late and late_hist is not None:
        post_late = compute_beta_conjugate_posterior(
            prior_mean=p_late_prior,
            prior_strength_weeks=late_n0,
            event_history=late_hist,
            discount_factor=gamma,
        )
    elif late_has_obs:
        post_late = compute_beta_conjugate_posterior(
            prior_mean=p_late_prior,
            prior_strength_weeks=late_n0,
            observed_weeks=obs_wks_global,
            observed_events=float(late_cnt),
            discount_factor=gamma,
        )
    else:
        post_late = compute_beta_conjugate_posterior(
            prior_mean=p_late_prior,
            prior_strength_weeks=late_n0,
            observed_weeks=0,
            observed_events=0.0,
            discount_factor=gamma,
        )

    emerg_hist = bayesian_updates.get("emergency_history")
    emerg_cnt = bayesian_updates.get("emergency_weeks")
    emerg_has_obs = upd_emerg and ((emerg_hist is not None and len(emerg_hist) > 0) or (emerg_cnt is not None and obs_wks_global > 0))
    if upd_emerg and emerg_hist is not None:
        post_emerg = compute_beta_conjugate_posterior(
            prior_mean=p_emerg_prior,
            prior_strength_weeks=emerg_n0,
            event_history=emerg_hist,
            discount_factor=gamma,
        )
    elif emerg_has_obs:
        post_emerg = compute_beta_conjugate_posterior(
            prior_mean=p_emerg_prior,
            prior_strength_weeks=emerg_n0,
            observed_weeks=obs_wks_global,
            observed_events=float(emerg_cnt),
            discount_factor=gamma,
        )
    else:
        post_emerg = compute_beta_conjugate_posterior(
            prior_mean=p_emerg_prior,
            prior_strength_weeks=emerg_n0,
            observed_weeks=0,
            observed_events=0.0,
            discount_factor=gamma,
        )

    any_active = bool(post_late["channel_active"] or post_emerg["channel_active"])
    max_obs_wks = max(int(post_late["observed_weeks"]), int(post_emerg["observed_weeks"]))
    if not any_active:
        mode = "cold_start_exact"
    elif sample_post:
        mode = "posterior_predictive_beta"
    else:
        mode = "plug_in_posterior_mean_beta"

    return {
        "phase": "layer3_phase1_conjugate_beta",
        "mode": mode,
        "sample_posterior": sample_post,
        "observed_weeks": max_obs_wks,
        "prior_strength_weeks": round(base_n0, 2),
        "discount_factor": round(gamma, 4),
        "cold_start_identical_to_fixed_engine": not any_active,
        "channels": {
            "late_payout_prob_weekly": post_late,
            "emergency_weekly_prob": post_emerg,
        },
    }


def _gammainc_reg(a: float, x: float) -> float:
    """Regularized lower incomplete gamma P(a, x) matching JS to ~1e-13."""
    if a <= 0.0:
        raise ValueError("Gamma shape a must be > 0.")
    if x <= 0.0:
        return 0.0
    lga = math.lgamma(a)
    if x < a + 1.0:
        ap = a
        summ = 1.0 / a
        del_v = summ
        for _ in range(300):
            ap += 1.0
            del_v *= x / ap
            summ += del_v
            if abs(del_v) < abs(summ) * 1e-14:
                break
        val = summ * math.exp(-x + a * math.log(x) - lga)
        return max(0.0, min(1.0, val))
    b = x + 1.0 - a
    c = 1.0 / 1e-30
    d = 1.0 / b
    h = d
    for i in range(1, 301):
        an = -float(i) * (float(i) - a)
        b += 2.0
        d = an * d + b
        if abs(d) < 1e-30:
            d = 1e-30
        c = b + an / c
        if abs(c) < 1e-30:
            c = 1e-30
        d = 1.0 / d
        del_v = d * c
        h *= del_v
        if abs(del_v - 1.0) < 1e-14:
            break
    q_val = math.exp(-x + a * math.log(x) - lga) * h
    return max(0.0, min(1.0, 1.0 - q_val))


def gamma_ppf(q: float, shape: float, rate: float = 1.0) -> float:
    """Exact analytical Gamma(shape, rate) quantile via 64-step bisection on `_gammainc_reg`."""
    if isinstance(q, bool) or not isinstance(q, (int, float)) or not math.isfinite(float(q)):
        raise ValueError("q must be a finite number in [0, 1].")
    if shape <= 0.0 or rate <= 0.0:
        raise ValueError("Gamma shape and rate must be > 0.")
    if q <= 0.0:
        return 0.0
    if q >= 1.0:
        return float("inf")
    hi = max(1.0, shape)
    while _gammainc_reg(shape, hi) < q and hi < 1e12:
        hi *= 2.0
    lo = 0.0
    for _ in range(64):
        mid = 0.5 * (lo + hi)
        if _gammainc_reg(shape, mid) < q:
            lo = mid
        else:
            hi = mid
    return (0.5 * (lo + hi)) / rate


def _sample_discrete_cdf(cdf: Sequence[float], items: Sequence[Any], u: float) -> Any:
    """Deterministic binary search inverse-CDF sampler (identical in Python & JS)."""
    lo = 0
    hi = len(cdf) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if cdf[mid] < u:
            lo = mid + 1
        else:
            hi = mid
    return items[lo]


def compute_nig_cashflow_posterior(
    prior_mean: float,
    prior_sd: float,
    prior_strength_weeks: float = DEFAULT_PRIOR_STRENGTH_WEEKS,
    weekly_net_history: Optional[Sequence[Any]] = None,
    observed_weeks: int = 0,
    observed_mean: Optional[float] = None,
    observed_sd: Optional[float] = None,
    discount_factor: float = DEFAULT_FORGETTING_FACTOR,
    inflow_ref: float = 1.0,
) -> Dict[str, Any]:
    """
    Phase 2A: Exact Conjugate Normal-Inverse-Gamma (NIG) Posterior over weekly operating
    net cashflow mean `mu` and volatility `sigma`, with power-prior forgetting `gamma`.
    """
    if isinstance(prior_mean, bool) or not isinstance(prior_mean, (int, float)) or not math.isfinite(float(prior_mean)):
        raise ValueError("prior_mean must be finite.")
    if isinstance(prior_sd, bool) or not isinstance(prior_sd, (int, float)) or not math.isfinite(float(prior_sd)) or float(prior_sd) <= 0.0:
        raise ValueError(f"prior_sd must be finite and > 0, got {prior_sd!r}")
    if isinstance(prior_strength_weeks, bool) or not isinstance(prior_strength_weeks, (int, float)) or not math.isfinite(float(prior_strength_weeks)):
        raise ValueError("prior_strength_weeks must be finite.")
    n0 = float(prior_strength_weeks)
    if n0 < 2.0 or n0 > 500.0:
        raise ValueError(f"prior_strength_weeks must lie in [2, 500], got {n0}")
    if isinstance(discount_factor, bool) or not isinstance(discount_factor, (int, float)) or not math.isfinite(float(discount_factor)):
        raise ValueError("discount_factor must be finite.")
    gamma = float(discount_factor)
    if gamma <= 0.50 or gamma > 1.0:
        raise ValueError(f"discount_factor must lie in (0.5, 1.0], got {gamma}")

    mu0 = float(prior_mean)
    sig0 = max(1.0, float(prior_sd))
    kappa0 = max(4.0, n0)
    alpha0 = max(2.0, 0.5 * kappa0)
    beta0 = (alpha0 - 1.0) * (sig0 * sig0)

    n_obs_raw = 0
    n_eff = 0.0
    y_bar: Optional[float] = None
    s_w = 0.0
    source_kind = "prior_only"

    if weekly_net_history is not None:
        n_obs_raw = len(weekly_net_history)
        if n_obs_raw > 0:
            vals: List[float] = []
            weights: List[float] = []
            for idx, raw_v in enumerate(weekly_net_history):
                if isinstance(raw_v, bool) or not isinstance(raw_v, (int, float)) or not math.isfinite(float(raw_v)):
                    raise ValueError(f"weekly_net_history entries must be finite numbers, got {raw_v!r}")
                age = (n_obs_raw - 1) - idx
                w = (gamma ** age) if gamma < 1.0 else 1.0
                vals.append(float(raw_v))
                weights.append(w)
            n_eff = sum(weights)
            y_bar = sum(w * v for w, v in zip(weights, vals)) / n_eff
            s_w = sum(w * ((v - y_bar) ** 2) for w, v in zip(weights, vals))
            source_kind = "weekly_net_history"
    elif observed_mean is not None or observed_sd is not None:
        if isinstance(observed_weeks, bool) or not isinstance(observed_weeks, int) or observed_weeks < 0:
            raise ValueError(f"observed_weeks must be a non-negative integer, got {observed_weeks!r}")
        if observed_mean is None or isinstance(observed_mean, bool) or not isinstance(observed_mean, (int, float)) or not math.isfinite(float(observed_mean)):
            raise ValueError("observed_mean must be a finite number when using aggregate NIG input.")
        if observed_sd is None or isinstance(observed_sd, bool) or not isinstance(observed_sd, (int, float)) or not math.isfinite(float(observed_sd)) or float(observed_sd) < 0.0:
            raise ValueError("observed_sd must be a finite number >= 0 when using aggregate NIG input.")
        n_obs_raw = observed_weeks
        if n_obs_raw > 0:
            n_eff = float(n_obs_raw) if gamma >= 1.0 - 1e-12 else ((1.0 - (gamma ** n_obs_raw)) / (1.0 - gamma))
            y_bar = float(observed_mean)
            s_w = n_eff * (float(observed_sd) ** 2)
            source_kind = "aggregate_moments"

    if n_eff > 0.0 and y_bar is not None:
        kappa_n = kappa0 + n_eff
        mu_n = (kappa0 * mu0 + n_eff * y_bar) / kappa_n
        alpha_n = alpha0 + 0.5 * n_eff
        beta_n = beta0 + 0.5 * s_w + 0.5 * ((kappa0 * n_eff) / kappa_n) * ((y_bar - mu0) ** 2)
        active = True
    else:
        kappa_n = kappa0
        mu_n = mu0
        alpha_n = alpha0
        beta_n = beta0
        active = False

    sigma_rms = math.sqrt(beta_n / max(1e-9, alpha_n - 1.0))
    mu_scale = math.sqrt(beta_n / max(1e-12, alpha_n * kappa_n))
    t_05 = student_t_ppf(0.05, 2.0 * alpha_n)
    t_95 = student_t_ppf(0.95, 2.0 * alpha_n)
    mu_ci90_lo = mu_n + t_05 * mu_scale
    mu_ci90_hi = mu_n + t_95 * mu_scale

    tau_hi = gamma_ppf(0.95, alpha_n, beta_n)
    tau_lo = gamma_ppf(0.05, alpha_n, beta_n)
    sig_ci90_lo = 1.0 / math.sqrt(max(1e-12, tau_hi))
    sig_ci90_hi = 1.0 / math.sqrt(max(1e-12, tau_lo))
    prior_weight_share = kappa0 / kappa_n
    ref_in = max(1.0, float(inflow_ref))

    return {
        "source_kind": source_kind,
        "observed_weeks": n_obs_raw,
        "effective_weeks": round(n_eff, 4),
        "discount_factor": round(gamma, 4),
        "prior_mean_cad": round(mu0, 2),
        "prior_sd_cad": round(sig0, 2),
        "prior_strength_weeks": round(n0, 2),
        "kappa_n": round(kappa_n, 6),
        "alpha_n": round(alpha_n, 6),
        "beta_n": round(beta_n, 2),
        "posterior_mean_cad": round(mu_n, 2),
        "mu_ci90_low_cad": round(mu_ci90_lo, 2),
        "mu_ci90_high_cad": round(mu_ci90_hi, 2),
        "posterior_sigma_rms_cad": round(sigma_rms, 2),
        "sigma_ci90_low_cad": round(sig_ci90_lo, 2),
        "sigma_ci90_high_cad": round(sig_ci90_hi, 2),
        "implied_cv_posterior": round(sigma_rms / ref_in, 4),
        "empirical_mean_cad": round(y_bar, 2) if y_bar is not None else None,
        "empirical_sd_cad": round(math.sqrt(max(0.0, s_w / n_eff)), 2) if n_eff > 0.0 else None,
        "prior_weight_share": round(prior_weight_share, 4),
        "channel_active": active,
    }


def compute_weibull_grid_posterior(
    prior_k: float,
    prior_scale: float,
    prior_strength_weeks: float = DEFAULT_PRIOR_STRENGTH_WEEKS,
    repair_events: Optional[Sequence[Any]] = None,
    censored_repair_floors: Optional[Sequence[Any]] = None,
    discount_factor: float = DEFAULT_FORGETTING_FACTOR,
    return_grid_runtime: bool = False,
) -> Dict[str, Any]:
    """
    Phase 2B: Deterministic 17x19 (323-cell) 2D Grid Posterior over Weibull(k, scale)
    repair severity supporting exact observed repair amounts AND right-censored open floors.
    """
    if isinstance(prior_k, bool) or not isinstance(prior_k, (int, float)) or not math.isfinite(float(prior_k)):
        raise ValueError("prior_k must be finite.")
    if isinstance(prior_scale, bool) or not isinstance(prior_scale, (int, float)) or not math.isfinite(float(prior_scale)):
        raise ValueError("prior_scale must be finite.")
    k0 = _clamp(float(prior_k), 0.40, 2.40)
    s0 = _clamp(float(prior_scale), 25.0, 250000.0)
    if isinstance(prior_strength_weeks, bool) or not isinstance(prior_strength_weeks, (int, float)) or not math.isfinite(float(prior_strength_weeks)):
        raise ValueError("prior_strength_weeks must be finite.")
    n0 = float(prior_strength_weeks)
    if n0 < 2.0 or n0 > 500.0:
        raise ValueError(f"prior_strength_weeks must lie in [2, 500], got {n0}")
    if isinstance(discount_factor, bool) or not isinstance(discount_factor, (int, float)) or not math.isfinite(float(discount_factor)):
        raise ValueError("discount_factor must be finite.")
    gamma = float(discount_factor)
    if gamma <= 0.50 or gamma > 1.0:
        raise ValueError(f"discount_factor must lie in (0.5, 1.0], got {gamma}")

    exact_vals: List[float] = []
    exact_wts: List[float] = []
    if repair_events is not None:
        n_rep = len(repair_events)
        for idx, raw_x in enumerate(repair_events):
            if isinstance(raw_x, bool) or not isinstance(raw_x, (int, float)) or not math.isfinite(float(raw_x)) or float(raw_x) <= 0.0:
                raise ValueError(f"repair_events entries must be finite and > 0, got {raw_x!r}")
            age = (n_rep - 1) - idx
            exact_vals.append(float(raw_x))
            exact_wts.append((gamma ** age) if gamma < 1.0 else 1.0)

    cens_vals: List[float] = []
    cens_wts: List[float] = []
    if censored_repair_floors is not None:
        n_cen = len(censored_repair_floors)
        for idx, raw_c in enumerate(censored_repair_floors):
            if isinstance(raw_c, bool) or not isinstance(raw_c, (int, float)) or not math.isfinite(float(raw_c)) or float(raw_c) <= 0.0:
                raise ValueError(f"censored_repair_floors entries must be finite and > 0, got {raw_c!r}")
            age = (n_cen - 1) - idx
            cens_vals.append(float(raw_c))
            cens_wts.append((gamma ** age) if gamma < 1.0 else 1.0)

    active = (len(exact_vals) > 0) or (len(cens_vals) > 0)
    n_eff_obs = sum(exact_wts) + 0.5 * sum(cens_wts)

    # Adaptive log-spaced 17 x 19 grid (never clips true mode across currency scales)
    k_lo, k_hi = 0.40, 2.40
    k_grid = [
        math.exp(math.log(k_lo) + (math.log(k_hi) - math.log(k_lo)) * (i / float(WEIBULL_GRID_K_POINTS - 1)))
        for i in range(WEIBULL_GRID_K_POINTS)
    ]
    all_ref = exact_vals + cens_vals
    emp_ref = (sum(all_ref) / len(all_ref)) if all_ref else s0
    s_lo = max(25.0, min(0.25 * s0, 0.35 * emp_ref))
    s_hi = min(250000.0, max(4.0 * s0, 3.0 * emp_ref))
    if s_hi <= s_lo * 1.1:
        s_hi = min(250000.0, s_lo * 2.0)
    s_grid = [
        math.exp(math.log(s_lo) + (math.log(s_hi) - math.log(s_lo)) * (j / float(WEIBULL_GRID_SCALE_POINTS - 1)))
        for j in range(WEIBULL_GRID_SCALE_POINTS)
    ]

    # Preset-centered Gaussian prior in (log k, log scale) with precision scaled by N0 / 20
    prec_scale = math.sqrt(n0 / 20.0)
    sd_log_k = 0.55 / prec_scale
    sd_log_s = 0.70 / prec_scale
    log_k0 = math.log(k0)
    log_s0 = math.log(s0)

    log_x_exact = [math.log(x) for x in exact_vals]
    log_c_cens = [math.log(c) for c in cens_vals]

    log_posts: List[float] = []
    pairs: List[Tuple[float, float]] = []
    for k_val in k_grid:
        lk = math.log(k_val)
        lp_k = -0.5 * (((lk - log_k0) / sd_log_k) ** 2)
        for s_val in s_grid:
            ls = math.log(s_val)
            lp = lp_k - 0.5 * (((ls - log_s0) / sd_log_s) ** 2)
            ll = 0.0
            for idx_e, lx in enumerate(log_x_exact):
                w = exact_wts[idx_e]
                ratio_k = math.exp(min(60.0, k_val * (lx - ls)))
                ll += w * (lk - k_val * ls + (k_val - 1.0) * lx - ratio_k)
            for idx_c, lc in enumerate(log_c_cens):
                w = cens_wts[idx_c]
                ratio_k = math.exp(min(60.0, k_val * (lc - ls)))
                ll -= w * ratio_k
            log_posts.append(lp + ll)
            pairs.append((k_val, s_val))

    max_lp = max(log_posts)
    raw_p = [math.exp(lp - max_lp) for lp in log_posts]
    tot_p = sum(raw_p)
    probs = [p / tot_p for p in raw_p]

    cdf: List[float] = []
    acc = 0.0
    for p in probs:
        acc += p
        cdf.append(acc)
    cdf[-1] = 1.0

    # Marginal summaries over k and scale
    marg_k = [0.0] * WEIBULL_GRID_K_POINTS
    marg_s = [0.0] * WEIBULL_GRID_SCALE_POINTS
    k_mean = 0.0
    s_mean = 0.0
    exp_sev_mean = 0.0
    p_heavy = 0.0
    best_idx = 0
    best_p = -1.0
    for idx_cell, p in enumerate(probs):
        ik = idx_cell // WEIBULL_GRID_SCALE_POINTS
        js = idx_cell % WEIBULL_GRID_SCALE_POINTS
        k_val, s_val = pairs[idx_cell]
        marg_k[ik] += p
        marg_s[js] += p
        k_mean += p * k_val
        s_mean += p * s_val
        exp_sev_mean += p * s_val * math.exp(math.lgamma(1.0 + 1.0 / k_val))
        if k_val < 1.0:
            p_heavy += p
        if p > best_p:
            best_p = p
            best_idx = idx_cell

    def _marg_quantile(grid_vals: Sequence[float], marg_probs: Sequence[float], q: float) -> float:
        c_acc = 0.0
        for g, mp in zip(grid_vals, marg_probs):
            c_acc += mp
            if c_acc >= q:
                return float(g)
        return float(grid_vals[-1])

    k_ci90_lo = _marg_quantile(k_grid, marg_k, 0.05)
    k_ci90_hi = _marg_quantile(k_grid, marg_k, 0.95)
    s_ci90_lo = _marg_quantile(s_grid, marg_s, 0.05)
    s_ci90_hi = _marg_quantile(s_grid, marg_s, 0.95)
    n0_rep = max(2.0, 0.25 * n0)
    prior_weight_share = n0_rep / (n0_rep + n_eff_obs)
    k_map, s_map = pairs[best_idx]

    out: Dict[str, Any] = {
        "grid_shape": [WEIBULL_GRID_K_POINTS, WEIBULL_GRID_SCALE_POINTS],
        "n_exact_repairs": len(exact_vals),
        "n_censored_repairs": len(cens_vals),
        "effective_repair_obs": round(n_eff_obs, 4),
        "discount_factor": round(gamma, 4),
        "prior_k": round(k0, 4),
        "prior_scale_cad": round(s0, 2),
        "prior_strength_weeks": round(n0, 2),
        "k_map": round(k_map, 4),
        "scale_map_cad": round(s_map, 2),
        "k_posterior_mean": round(k_mean, 4),
        "k_ci90": [round(k_ci90_lo, 4), round(k_ci90_hi, 4)],
        "scale_posterior_mean_cad": round(s_mean, 2),
        "scale_ci90_cad": [round(s_ci90_lo, 2), round(s_ci90_hi, 2)],
        "expected_severity_posterior_mean_cad": round(exp_sev_mean, 2),
        "p_heavy_tail_k_lt_1": round(p_heavy, 4),
        "prior_weight_share": round(prior_weight_share, 4),
        "channel_active": active,
    }
    if return_grid_runtime:
        out["_runtime"] = {
            "cdf": cdf,
            "pairs": pairs,
            "k_mean": k_mean,
            "scale_mean": s_mean,
        }
    return out


def compute_cyberstride_bma_mixture(
    regime_probs: Dict[str, Any],
    inflow0: float,
    step_shift_cad: Optional[float] = None,
    return_runtime: bool = False,
) -> Dict[str, Any]:
    """
    Phase 2C: Harrison-Stevens Cyberstride Bayesian Model Averaging (BMA) Regime Mixture.
    Converts live 3-regime (steady/transient/step_change) or 5-regime Cyberstride posteriors
    into scenario mixture weights for Aladdin worlds.
    """
    if not isinstance(regime_probs, dict) or len(regime_probs) == 0:
        raise ValueError("cyberstride_regime_probs must be a non-empty dictionary.")
    valid_keys = {"steady", "transient", "step_change", "step", "linear_trend", "exponential", "trend_drift"}
    clean: Dict[str, float] = {}
    for k, raw_v in regime_probs.items():
        if k not in valid_keys:
            raise ValueError(f"Unknown Cyberstride regime key: {k!r}")
        if isinstance(raw_v, bool) or not isinstance(raw_v, (int, float)) or not math.isfinite(float(raw_v)) or float(raw_v) < 0.0:
            raise ValueError(f"Regime probability for {k!r} must be finite and >= 0, got {raw_v!r}")
        clean[k] = float(raw_v)
    tot = sum(clean.values())
    if tot <= 0.0:
        raise ValueError("cyberstride_regime_probs must have strictly positive total weight.")

    w_steady = clean.get("steady", 0.0) / tot
    w_transient = clean.get("transient", 0.0) / tot
    w_step = (clean.get("step_change", 0.0) + clean.get("step", 0.0)) / tot
    w_trend = (clean.get("linear_trend", 0.0) + clean.get("exponential", 0.0) + clean.get("trend_drift", 0.0)) / tot

    if step_shift_cad is None:
        eff_step_shift = -0.08 * inflow0
    else:
        if isinstance(step_shift_cad, bool) or not isinstance(step_shift_cad, (int, float)) or not math.isfinite(float(step_shift_cad)):
            raise ValueError(f"cyberstride_step_shift_cad must be finite, got {step_shift_cad!r}")
        eff_step_shift = _clamp(float(step_shift_cad), -0.50 * inflow0, 0.50 * inflow0)

    names = ("steady", "transient", "step_change", "trend_drift")
    weights = (w_steady, w_transient, w_step, w_trend)
    params = (
        (0.0, 1.00, 1.00),
        (0.0, 1.35, 1.15),
        (eff_step_shift, 1.15, 1.25),
        (0.5 * eff_step_shift, 1.10, 1.05),
    )
    cdf: List[float] = []
    acc = 0.0
    for w in weights:
        acc += w
        cdf.append(acc)
    cdf[-1] = 1.0

    plugin_shift = sum(w * p[0] for w, p in zip(weights, params))
    plugin_vol_mult = math.sqrt(sum(w * (p[1] * p[1]) for w, p in zip(weights, params)))
    plugin_shock_mult = sum(w * p[2] for w, p in zip(weights, params))
    dom = names[max(range(4), key=lambda i: weights[i])]
    stress_pressure = min(1.0, w_step + 0.5 * w_transient + 0.35 * w_trend)

    out: Dict[str, Any] = {
        "weights": {
            "steady": round(w_steady, 4),
            "transient": round(w_transient, 4),
            "step_change": round(w_step, 4),
            "trend_drift": round(w_trend, 4),
        },
        "dominant_regime": dom,
        "step_shift_cad": round(eff_step_shift, 2),
        "expected_margin_shift_cad": round(plugin_shift, 2),
        "expected_vol_multiplier": round(plugin_vol_mult, 4),
        "expected_shock_multiplier": round(plugin_shock_mult, 4),
        "regime_stress_pressure": round(stress_pressure, 4),
        "channel_active": True,
    }
    if return_runtime:
        out["_runtime"] = {
            "cdf": cdf,
            "params": list(params),
            "plugin_shift": plugin_shift,
            "plugin_vol_mult": plugin_vol_mult,
            "plugin_shock_mult": plugin_shock_mult,
        }
    return out


def _resolve_layer3_posteriors(
    inflow0: float,
    outflow0: float,
    inc_cv: float,
    p_late_prior: float,
    p_emerg_prior: float,
    weibull_k_prior: float,
    w_scale_prior: float,
    bayesian_updates: Dict[str, Any],
) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """
    Unified Phase 1 + Phase 2 Bayesian Layer 3 posterior resolver.
    Preserves exact Phase 1 schema whenever Phase 2 channels are absent/inactive.
    """
    p1 = _resolve_layer3_beta_posteriors(p_late_prior, p_emerg_prior, bayesian_updates)
    base_n0 = float(bayesian_updates.get("prior_strength_weeks", DEFAULT_PRIOR_STRENGTH_WEEKS))
    nig_n0 = float(bayesian_updates.get("nig_prior_strength_weeks", base_n0))
    weib_n0 = float(bayesian_updates.get("weibull_prior_strength_weeks", base_n0))
    gamma = float(bayesian_updates.get("discount_factor", DEFAULT_FORGETTING_FACTOR))
    sample_post = bool(bayesian_updates.get("sample_posterior", True))
    obs_wks_global = int(bayesian_updates.get("observed_weeks", 0))

    upd_nig = bool(bayesian_updates.get("update_cashflow_nig", True))
    upd_weib = bool(bayesian_updates.get("update_weibull_grid", True))
    upd_bma = bool(bayesian_updates.get("update_cyberstride_bma", True))

    net_hist = bayesian_updates.get("weekly_net_history")
    obs_net_mean = bayesian_updates.get("observed_net_mean_cad")
    obs_net_sd = bayesian_updates.get("observed_net_sd_cad")
    has_nig_input = (
        (net_hist is not None and len(net_hist) > 0)
        or (obs_net_mean is not None and obs_net_sd is not None and obs_wks_global > 0)
    )

    rep_ev = bayesian_updates.get("repair_events_cad")
    cens_fl = bayesian_updates.get("censored_repair_floors_cad")
    has_weib_input = (
        (rep_ev is not None and len(rep_ev) > 0)
        or (cens_fl is not None and len(cens_fl) > 0)
    )

    cs_probs = bayesian_updates.get("cyberstride_regime_probs")
    cs_shift = bayesian_updates.get("cyberstride_step_shift_cad")
    auto_bma = bool(bayesian_updates.get("auto_cyberstride_bma", False))
    if cs_probs is None and auto_bma and net_hist is not None and len(net_hist) >= 8:
        cs_auto = run_cyberstride_light(
            [float(x) for x in net_hist],
            burn_in=min(6, max(4, len(net_hist) // 4)),
        )
        cs_probs = cs_auto["recent_posteriors"]
        if cs_shift is None:
            cs_shift = min(0.0, float(cs_auto["recent_mean"]) - float(cs_auto["baseline_mean"]))
    has_bma_input = cs_probs is not None

    any_p2_present = has_nig_input or has_weib_input or has_bma_input
    if not any_p2_present:
        return p1, {}

    runtime: Dict[str, Any] = {}
    mu0 = inflow0 - outflow0
    sig0 = max(1.0, inflow0 * max(0.01, inc_cv))

    if upd_nig and has_nig_input:
        post_nig = compute_nig_cashflow_posterior(
            prior_mean=mu0,
            prior_sd=sig0,
            prior_strength_weeks=nig_n0,
            weekly_net_history=net_hist,
            observed_weeks=obs_wks_global,
            observed_mean=obs_net_mean,
            observed_sd=obs_net_sd,
            discount_factor=gamma,
            inflow_ref=inflow0,
        )
        if post_nig["channel_active"]:
            runtime["nig"] = {
                "mu_n": post_nig["posterior_mean_cad"],
                "kappa_n": post_nig["kappa_n"],
                "alpha_n": post_nig["alpha_n"],
                "beta_n": post_nig["beta_n"],
                "sigma_rms": post_nig["posterior_sigma_rms_cad"],
            }
    else:
        post_nig = compute_nig_cashflow_posterior(
            prior_mean=mu0,
            prior_sd=sig0,
            prior_strength_weeks=nig_n0,
            observed_weeks=0,
            discount_factor=gamma,
            inflow_ref=inflow0,
        )

    if upd_weib and has_weib_input:
        post_weib = compute_weibull_grid_posterior(
            prior_k=weibull_k_prior,
            prior_scale=w_scale_prior,
            prior_strength_weeks=weib_n0,
            repair_events=rep_ev,
            censored_repair_floors=cens_fl,
            discount_factor=gamma,
            return_grid_runtime=True,
        )
        weib_rt = post_weib.pop("_runtime", None)
        if post_weib["channel_active"] and weib_rt is not None:
            runtime["weibull_grid"] = weib_rt
    else:
        post_weib = compute_weibull_grid_posterior(
            prior_k=weibull_k_prior,
            prior_scale=w_scale_prior,
            prior_strength_weeks=weib_n0,
            discount_factor=gamma,
            return_grid_runtime=False,
        )

    if upd_bma and has_bma_input:
        post_bma = compute_cyberstride_bma_mixture(
            regime_probs=cs_probs,
            inflow0=inflow0,
            step_shift_cad=cs_shift,
            return_runtime=True,
        )
        bma_rt = post_bma.pop("_runtime", None)
        if bma_rt is not None:
            runtime["cyberstride_bma"] = bma_rt
    else:
        post_bma = {
            "weights": {"steady": 1.0, "transient": 0.0, "step_change": 0.0, "trend_drift": 0.0},
            "dominant_regime": "steady",
            "step_shift_cad": 0.0,
            "expected_margin_shift_cad": 0.0,
            "expected_vol_multiplier": 1.0,
            "expected_shock_multiplier": 1.0,
            "regime_stress_pressure": 0.0,
            "channel_active": False,
        }

    channels = dict(p1["channels"])
    channels["cashflow_nig"] = post_nig
    channels["weibull_repair_grid"] = post_weib
    channels["cyberstride_bma"] = post_bma

    any_active = any(bool(ch["channel_active"]) for ch in channels.values())
    max_obs_wks = max(int(p1["observed_weeks"]), int(post_nig["observed_weeks"]))
    if not any_active:
        mode = "cold_start_exact"
    elif sample_post:
        mode = "posterior_predictive_phase2"
    else:
        mode = "plug_in_posterior_mean_phase2"

    ledger = {
        "phase": "layer3_phase2_full_bayesian",
        "mode": mode,
        "sample_posterior": sample_post,
        "observed_weeks": max_obs_wks,
        "prior_strength_weeks": round(base_n0, 2),
        "discount_factor": round(gamma, 4),
        "cold_start_identical_to_fixed_engine": not any_active,
        "channels": channels,
    }
    return ledger, runtime


def evaluate_posterior_predictive_b_star(
    raw_state: Dict[str, Any],
    bayesian_updates: Dict[str, Any],
    n_sims: int = DEFAULT_N_SIMS,
    seed: int = 42,
    horizon_weeks: int = HORIZON_WEEKS,
) -> Dict[str, Any]:
    """
    Phase 1 & Phase 2 Posterior-Predictive Sovereign Buffer (`B*`) Solver with CRN-Coupled
    Learning Channel Attribution across Beta, NIG, 2D Weibull Grid, and Cyberstride BMA.
    """
    clean_state = {k: v for k, v in raw_state.items() if k != "bayesian_updates"}
    cold_rep = evaluate_operating_shock(
        clean_state, n_sims=n_sims, seed=seed, horizon_weeks=horizon_weeks, bayesian_updates=None
    )
    full_cfg = dict(bayesian_updates)
    full_cfg["sample_posterior"] = True
    full_rep = evaluate_operating_shock(
        clean_state, n_sims=n_sims, seed=seed, horizon_weeks=horizon_weeks, bayesian_updates=full_cfg
    )
    ledger = full_rep["bayesian_ledger"]
    is_phase2 = ledger["phase"] == "layer3_phase2_full_bayesian"

    b_cold = float(cold_rep["sovereign_buffer_b_star_cad"])
    b_post = float(full_rep["sovereign_buffer_b_star_cad"])

    if ledger["mode"] == "cold_start_exact":
        learning_attr: Dict[str, Any] = {
            "b_star_cold_start_cad": round(b_cold, 2),
            "b_star_plug_in_mean_cad": round(b_cold, 2),
            "b_star_posterior_predictive_cad": round(b_post, 2),
            "total_b_star_shift_cad": 0.0,
            "late_payout_channel_delta_cad": 0.0,
            "emergency_channel_delta_cad": 0.0,
            "interaction_residual_cad": 0.0,
            "parameter_uncertainty_surcharge_cad": 0.0,
            "dominant_learning_channel": "none_cold_start",
        }
        if is_phase2:
            learning_attr["nig_cashflow_channel_delta_cad"] = 0.0
            learning_attr["weibull_grid_channel_delta_cad"] = 0.0
            learning_attr["cyberstride_bma_channel_delta_cad"] = 0.0
    else:
        plug_cfg = dict(full_cfg)
        plug_cfg["sample_posterior"] = False
        plug_rep = evaluate_operating_shock(
            clean_state, n_sims=n_sims, seed=seed, horizon_weeks=horizon_weeks, bayesian_updates=plug_cfg
        )
        b_plug = float(plug_rep["sovereign_buffer_b_star_cad"])

        def _solo_delta(active_flag: str) -> float:
            solo = dict(full_cfg)
            solo["update_late_payout"] = (active_flag == "late")
            solo["update_emergency"] = (active_flag == "emerg")
            solo["update_cashflow_nig"] = (active_flag == "nig")
            solo["update_weibull_grid"] = (active_flag == "weibull")
            solo["update_cyberstride_bma"] = (active_flag == "bma")
            rep_s = evaluate_operating_shock(
                clean_state, n_sims=n_sims, seed=seed, horizon_weeks=horizon_weeks, bayesian_updates=solo
            )
            return round(float(rep_s["sovereign_buffer_b_star_cad"]) - b_cold, 2)

        tot_shift = round(b_post - b_cold, 2)
        d_late = _solo_delta("late")
        d_emerg = _solo_delta("emerg")
        unc_surcharge = round(b_post - b_plug, 2)

        if not is_phase2:
            inter = round(tot_shift - (d_late + d_emerg), 2)
            if abs(d_emerg) > abs(d_late):
                dom = "emergency_weekly_prob"
            elif abs(d_late) > abs(d_emerg):
                dom = "late_payout_prob_weekly"
            elif abs(d_late) > 0.0:
                dom = "tied_late_and_emergency"
            else:
                dom = "no_net_buffer_change"

            learning_attr = {
                "b_star_cold_start_cad": round(b_cold, 2),
                "b_star_plug_in_mean_cad": round(b_plug, 2),
                "b_star_posterior_predictive_cad": round(b_post, 2),
                "total_b_star_shift_cad": tot_shift,
                "late_payout_channel_delta_cad": d_late,
                "emergency_channel_delta_cad": d_emerg,
                "interaction_residual_cad": inter,
                "parameter_uncertainty_surcharge_cad": unc_surcharge,
                "dominant_learning_channel": dom,
            }
        else:
            d_nig = _solo_delta("nig")
            d_weib = _solo_delta("weibull")
            d_bma = _solo_delta("bma")
            inter = round(tot_shift - (d_late + d_emerg + d_nig + d_weib + d_bma), 2)
            ch_deltas = [
                ("late_payout_prob_weekly", d_late),
                ("emergency_weekly_prob", d_emerg),
                ("cashflow_nig", d_nig),
                ("weibull_repair_grid", d_weib),
                ("cyberstride_bma", d_bma),
            ]
            best_name, best_val = max(ch_deltas, key=lambda kv: abs(kv[1]))
            dom = best_name if abs(best_val) > 0.0 else "no_net_buffer_change"

            learning_attr = {
                "b_star_cold_start_cad": round(b_cold, 2),
                "b_star_plug_in_mean_cad": round(b_plug, 2),
                "b_star_posterior_predictive_cad": round(b_post, 2),
                "total_b_star_shift_cad": tot_shift,
                "late_payout_channel_delta_cad": d_late,
                "emergency_channel_delta_cad": d_emerg,
                "nig_cashflow_channel_delta_cad": d_nig,
                "weibull_grid_channel_delta_cad": d_weib,
                "cyberstride_bma_channel_delta_cad": d_bma,
                "interaction_residual_cad": inter,
                "parameter_uncertainty_surcharge_cad": unc_surcharge,
                "dominant_learning_channel": dom,
            }

    out = dict(full_rep)
    out["learning_attribution"] = learning_attr
    out["attestation"] = "probabilistic_structural"
    return out


def evaluate_bayesian_sensitivity_panel(
    raw_state: Dict[str, Any],
    bayesian_updates: Dict[str, Any],
    prior_strengths: Sequence[Tuple[str, float]] = (("weak", 6.0), ("preset", 20.0), ("strong", 52.0)),
    n_sims: int = DEFAULT_N_SIMS,
    seed: int = 42,
    horizon_weeks: int = HORIZON_WEEKS,
) -> Dict[str, Any]:
    """
    Honest Prior-Sensitivity Panel: evaluates posterior-predictive `B*` side-by-side
    under weak, preset, and strong prior strengths across all active Phase 1 & Phase 2 channels.
    """
    clean_state = {k: v for k, v in raw_state.items() if k != "bayesian_updates"}
    rows: List[Dict[str, Any]] = []
    b_vals: List[float] = []
    preset_b = 0.0
    preset_pw = 1.0

    obs_wks_resolved = 0
    for label, n0 in prior_strengths:
        cfg = dict(bayesian_updates)
        cfg["prior_strength_weeks"] = float(n0)
        cfg.pop("late_prior_strength_weeks", None)
        cfg.pop("emergency_prior_strength_weeks", None)
        cfg.pop("nig_prior_strength_weeks", None)
        cfg.pop("weibull_prior_strength_weeks", None)
        rep = evaluate_operating_shock(
            clean_state, n_sims=n_sims, seed=seed, horizon_weeks=horizon_weeks, bayesian_updates=cfg
        )
        led = rep["bayesian_ledger"]
        obs_wks_resolved = max(obs_wks_resolved, int(led["observed_weeks"]))
        ch_l = led["channels"]["late_payout_prob_weekly"]
        ch_e = led["channels"]["emergency_weekly_prob"]
        b_val = float(rep["sovereign_buffer_b_star_cad"])
        b_vals.append(b_val)

        pw_list = [float(ch_l["prior_weight_share"]), float(ch_e["prior_weight_share"])]
        row_obj: Dict[str, Any] = {
            "prior_label": label,
            "prior_strength_weeks": round(float(n0), 2),
            "sovereign_buffer_b_star_cad": round(b_val, 2),
            "p_shortfall_pct": rep["p_shortfall_pct"],
            "cvar_95_shortfall_cad": rep["cvar_95_shortfall_cad"],
            "late_payout_posterior_mean": ch_l["posterior_mean"],
            "late_payout_ci90": [ch_l["ci90_low"], ch_l["ci90_high"]],
            "emergency_posterior_mean": ch_e["posterior_mean"],
            "emergency_ci90": [ch_e["ci90_low"], ch_e["ci90_high"]],
        }
        if led["phase"] == "layer3_phase2_full_bayesian":
            ch_n = led["channels"]["cashflow_nig"]
            ch_w = led["channels"]["weibull_repair_grid"]
            if ch_n["channel_active"]:
                pw_list.append(float(ch_n["prior_weight_share"]))
            if ch_w["channel_active"]:
                pw_list.append(float(ch_w["prior_weight_share"]))
            row_obj["nig_posterior_mean_cad"] = ch_n["posterior_mean_cad"]
            row_obj["nig_sigma_rms_cad"] = ch_n["posterior_sigma_rms_cad"]
            row_obj["weibull_k_posterior_mean"] = ch_w["k_posterior_mean"]
            row_obj["weibull_scale_posterior_mean_cad"] = ch_w["scale_posterior_mean_cad"]
            row_obj["weibull_p_heavy_tail_k_lt_1"] = ch_w["p_heavy_tail_k_lt_1"]
        max_pw = max(pw_list)
        row_obj["max_prior_weight_share"] = round(max_pw, 4)
        if label == "preset":
            preset_b = b_val
            preset_pw = max_pw
        rows.append(row_obj)

    if preset_b <= 0.0 and b_vals:
        preset_b = b_vals[len(b_vals) // 2]
        preset_pw = rows[len(rows) // 2]["max_prior_weight_share"]
    spread = round(max(b_vals) - min(b_vals), 2) if b_vals else 0.0
    rel_spread = round(spread / max(1.0, preset_b), 4)
    if preset_pw >= 0.50 or rel_spread >= 0.10:
        flag = "PRIOR_DOMINATED_OR_SENSITIVE"
    else:
        flag = "DATA_ANCHORED"

    return {
        "kernel_version": KERNEL_VERSION,
        "observed_weeks": obs_wks_resolved,
        "discount_factor": round(float(bayesian_updates.get("discount_factor", DEFAULT_FORGETTING_FACTOR)), 4),
        "scenarios": rows,
        "b_star_spread_cad": spread,
        "relative_spread": rel_spread,
        "sensitivity_flag": flag,
        "attestation": "probabilistic_structural",
    }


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
        macros_gauss: Optional[List[float]] = coupled_world_state.get("world_macros_gauss")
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
            # Use unit-normal latent when available so risky sleeves form a true elliptical Student-t(df)
            # (eliminates compound t * t double-tail distortion vs. analytical Student-t CVaR_99)
            zm_norm = macros_gauss[idx] if (macros_gauss is not None and idx < len(macros_gauss)) else zm
            chi2_p = rng_p.gamma(0.5 * df, 2.0)
            t_mix = math.sqrt((df - 2.0) / max(1e-12, chi2_p))
            # Crisis contagion triggers when macro factor enters left tail (< -1.5) or Cyberstride flags step
            in_crisis = (zm < -1.5) or (regime_stress >= 0.60)
            L = chol_crisis if in_crisis else chol_base
            # Couple risky sleeves' first Gaussian factor directly to Tab 1 latent normal macro factor
            idio_0 = rng_p.std_normal()
            z_raw = [
                rho_ww * zm_norm + math.sqrt(max(0.0, 1.0 - rho_ww * rho_ww)) * idio_0,
                rng_p.std_normal(),
                rng_p.std_normal(),
                rng_p.std_normal(),
            ]
            # Correlate via Cholesky, apply single elliptical Student-t mixer, and enforce limited-liability floor (-100%)
            port_ret = 0.0
            for i in range(4):
                corr_z = sum(L[i][j] * z_raw[j] for j in range(i + 1))
                shock_i = (corr_z * t_mix) if i < 3 else corr_z
                sleeve_ret = max(-1.0, mus_6m[i] + vols_6m[i] * shock_i)
                port_ret += w[i] * sleeve_ret
            p_loss = min(cap, max(0.0, -port_ret * cap))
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
            "copula_model": "elliptical_student_t_limited_liability",
            "n_coupled_worlds": n_w,
            "wrong_way_corr": round(rho_ww, 3),
            "crisis_corr_target": round(c_rho, 3),
            "crisis_analytical_cvar99_pct": round(crisis_cvar99_pct * 100.0, 2),
            "mc_portfolio_cvar99_cad": round(mc_port_cvar99, 2),
            "max_single_world_portfolio_loss_cad": round(pl_s[-1], 2),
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


# ==============================================================================
# PART IV: ZERO-PII LEDGER CSV PARSER, 3-LAYER AUTO-CALIBRATOR & BACKTESTER
# ==============================================================================

_MONTH_MAP: Dict[str, int] = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

_FUEL_COGS_KEYS: Tuple[str, ...] = (
    "fuel", "diesel", "gas", "freight", "shipping", "courier", "ups", "fedex",
    "dhl", "wholesale", "roast", "green bean", "bean", "flour", "dairy", "milk",
    "grocery", "produce", "inventory", "cogs", "sysco", "gfs", "supplier", "materials",
)
_FIXED_DEBT_KEYS: Tuple[str, ...] = (
    "rent", "lease", "mortgage", "loan", "interest", "insurance", "hydro",
    "utility", "utilities", "payroll", "wages", "salary", "tax", "cra", "irs",
)
_REPAIR_CAPEX_KEYS: Tuple[str, ...] = (
    "repair", "boiler", "hvac", "furnace", "plumb", "electric", "refriger",
    "reefer", "compressor", "tow", "emergency", "parts", "maintenance",
    "equipment", "overhaul", "service call", "breakdown", "chargeback",
    "dispute", "refund",
)


def _days_from_civil(y: int, m: int, d: int) -> int:
    """Howard Hinnant exact civil-calendar -> days since 1970-01-01 (timezone-free, JS-exact)."""
    yr = y - (1 if m <= 2 else 0)
    era = (yr // 400) if yr >= 0 else ((yr - 399) // 400)
    yoe = yr - era * 400
    mp = (m + 9) if m <= 2 else (m - 3)
    doy = (153 * mp + 2) // 5 + d - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _civil_from_days(z: int) -> str:
    """Inverse Howard Hinnant epoch day -> `YYYY-MM-DD` (exact match with JS)."""
    z0 = z + 719468
    era = (z0 // 146097) if z0 >= 0 else ((z0 - 146096) // 146097)
    doe = z0 - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    y = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    d = doy - (153 * mp + 2) // 5 + 1
    m = mp + 3 if mp < 10 else mp - 9
    if m <= 2:
        y += 1
    return f"{y:04d}-{m:02d}-{d:02d}"


def parse_date_to_epoch_day(raw: str) -> Optional[int]:
    """Deterministic timezone-free parser for ISO, US/QBO, EU, and Mon-name dates."""
    s = str(raw or "").strip().strip('"').strip("'")
    if not s:
        return None
    # Trim ISO time suffixes (`YYYY-MM-DD HH:MM:SS` or `YYYY-MM-DDTHH:MM:SSZ`)
    if len(s) >= 10 and s[4] in ("-", "/") and s[7] in ("-", "/") and s[:4].isdigit():
        try:
            y, m, d = int(s[0:4]), int(s[5:7]), int(s[8:10])
            if 1970 <= y <= 2100 and 1 <= m <= 12 and 1 <= d <= 31:
                return _days_from_civil(y, m, d)
        except ValueError:
            pass
    # Slash/dash numeric dates (`MM/DD/YYYY` or `DD/MM/YYYY`)
    token = s.split(" ")[0].split("T")[0]
    sep = "/" if "/" in token else ("-" if "-" in token else "")
    if sep:
        parts = token.split(sep)
        if len(parts) == 3:
            if parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
                a, b, c = int(parts[0]), int(parts[1]), int(parts[2])
                if c < 100:
                    c += 2000
                if a > 31 and 1 <= b <= 12 and 1 <= c <= 31:
                    return _days_from_civil(a, b, c)
                if 1970 <= c <= 2100:
                    if a > 12 and 1 <= b <= 12:
                        return _days_from_civil(c, b, a)
                    if 1 <= a <= 12 and 1 <= b <= 31:
                        return _days_from_civil(c, a, b)
            elif parts[0].isdigit() and parts[2].isdigit() and parts[1][:3].lower() in _MONTH_MAP:
                d = int(parts[0])
                m = _MONTH_MAP[parts[1][:3].lower()]
                y = int(parts[2])
                if y < 100:
                    y += 2000
                if 1970 <= y <= 2100 and 1 <= d <= 31:
                    return _days_from_civil(y, m, d)
    # `Jan 15, 2025`
    cleaned = s.replace(",", " ")
    toks = [t for t in cleaned.split() if t]
    if len(toks) >= 3 and toks[0][:3].lower() in _MONTH_MAP and toks[1].isdigit() and toks[2].isdigit():
        m = _MONTH_MAP[toks[0][:3].lower()]
        d = int(toks[1])
        y = int(toks[2])
        if 1970 <= y <= 2100 and 1 <= d <= 31:
            return _days_from_civil(y, m, d)
    return None


def parse_money(raw: str) -> Optional[float]:
    """Parses `$1,234.56`, `(1,234.56)`, `CA$500`, `-42.10` cleanly; returns None if blank."""
    s = str(raw or "").strip()
    if not s or s in ("-", "--", "N/A", "n/a", "null", "None"):
        return None
    neg = False
    if s.startswith("(") and s.endswith(")"):
        neg = True
        s = s[1:-1].strip()
    for sym in ("CA$", "US$", "CAD", "USD", "$", "€", "£", ",", " "):
        s = s.replace(sym, "")
    if not s:
        return None
    try:
        v = float(s)
    except ValueError:
        return None
    if not math.isfinite(v):
        return None
    return -abs(v) if neg else v


def parse_csv_rows(csv_text: str) -> List[List[str]]:
    """Strict RFC-4180 CSV state-machine parser (BOM-safe, matches `aladdin_kernel.js`)."""
    txt = str(csv_text or "")
    if txt.startswith("\ufeff"):
        txt = txt[1:]
    rows: List[List[str]] = []
    row: List[str] = []
    cell: List[str] = []
    in_quotes = False
    i = 0
    n = len(txt)
    while i < n:
        ch = txt[i]
        if in_quotes:
            if ch == '"':
                if i + 1 < n and txt[i + 1] == '"':
                    cell.append('"')
                    i += 2
                    continue
                in_quotes = False
            else:
                cell.append(ch)
        else:
            if ch == '"':
                in_quotes = True
            elif ch == ",":
                row.append("".join(cell).strip())
                cell = []
            elif ch == "\n":
                row.append("".join(cell).strip())
                cell = []
                if any(c != "" for c in row):
                    rows.append(row)
                row = []
            elif ch == "\r":
                pass
            else:
                cell.append(ch)
        i += 1
    if cell or row:
        row.append("".join(cell).strip())
        if any(c != "" for c in row):
            rows.append(row)
    return rows


_RECURRING_NON_REPAIR_KEYS: Tuple[str, ...] = (
    "software", "saas", "subscription", "cloud", "hosting", "license", "licence",
    "membership", "retainer", "payroll", "insurance", "lease", "rent", "accounting",
)
_HARD_EMERGENCY_KEYS: Tuple[str, ...] = (
    "emergency", "hvac", "boiler", "furnace", "compressor", "hydraulic",
    "plumbing", "roof", "breakdown", "chargeback", "dispute", "water damage",
)


def _classify_outflow_bucket(desc_lower: str) -> str:
    """Zero-PII deterministic outflow bucket classifier (never stores raw text)."""
    is_recurring_non_repair = any(kw in desc_lower for kw in _RECURRING_NON_REPAIR_KEYS)
    is_hard_emergency = any(kw in desc_lower for kw in _HARD_EMERGENCY_KEYS)
    if is_hard_emergency or (not is_recurring_non_repair and any(kw in desc_lower for kw in _REPAIR_CAPEX_KEYS)):
        return "repair"
    for kw in _FUEL_COGS_KEYS:
        if kw in desc_lower:
            return "fuel_cogs"
    if is_recurring_non_repair or any(kw in desc_lower for kw in _FIXED_DEBT_KEYS):
        return "fixed"
    return "other"


def _find_col(headers: Sequence[str], candidates: Sequence[str]) -> Optional[int]:
    for cand in candidates:
        for idx, h in enumerate(headers):
            if h == cand:
                return idx
    for cand in candidates:
        for idx, h in enumerate(headers):
            if cand in h:
                return idx
    return None


def parse_ledger_csv(csv_text: str) -> Dict[str, Any]:
    """
    Zero-PII Multi-Format Ledger CSV Parser (QuickBooks Online, Stripe, Xero, Bank Feed, Generic).
    Strips all vendor/customer/memo text immediately and aggregates into contiguous weekly vectors.
    """
    rows = parse_csv_rows(csv_text)
    if len(rows) < 3:
        raise ValueError("CSV must contain a header row and at least 2 transaction rows.")

    # Locate the first header row containing a recognized date/amount column (skips QBO title banners!)
    hdr_idx = 0
    for idx in range(min(8, len(rows) - 1)):
        low = [c.lower().strip() for c in rows[idx]]
        if any(any(k in c for k in ("date", "created")) for c in low) and any(
            any(k in c for k in ("amount", "net", "debit", "credit", "withdrawal", "deposit", "inflow", "total", "cashflow"))
            for c in low
        ):
            hdr_idx = idx
            break

    headers = [c.lower().strip() for c in rows[hdr_idx]]
    data_rows = rows[hdr_idx + 1:]

    col_date = _find_col(headers, ("created (utc)", "created", "invoicedate", "invoice date", "date", "posted date", "transaction date"))
    col_avail = _find_col(headers, ("available on (utc)", "available_on", "available on", "fullypaidondate", "paid date", "settlement date", "due date"))
    col_type = _find_col(headers, ("transaction type", "type", "source", "category"))
    col_desc = _find_col(headers, ("memo/description", "description", "memo", "account", "split", "name", "details"))
    col_net = _find_col(headers, ("net", "net_cashflow", "net cashflow", "cashflow"))
    col_amt = _find_col(headers, ("amount", "total"))
    col_in = _find_col(headers, ("inflow", "deposit", "credit", "credits", "money in"))
    col_out = _find_col(headers, ("outflow", "withdrawal", "debit", "debits", "money out"))
    col_bal = _find_col(headers, ("balance", "running balance", "ending balance"))
    pii_cols = [
        idx for idx, h in enumerate(headers)
        if any(k in h for k in ("name", "customer", "vendor", "memo", "description", "account", "email", "card", "id"))
    ]

    if col_date is None:
        raise ValueError("Could not detect a Date / Created column in CSV header.")

    # Auto-detect accounting format
    has_stripe_sig = any("available" in h for h in headers) and any("created" in h for h in headers)
    has_xero_sig = any("fullypaidondate" in h or "invoicedate" in h for h in headers)
    has_qbo_sig = any("transaction type" in h or "memo/description" in h or "split" in h for h in headers)
    has_in_out = (col_in is not None) and (col_out is not None)
    if has_stripe_sig:
        fmt = "STRIPE_BALANCE"
    elif has_xero_sig:
        fmt = "XERO_INVOICES"
    elif has_qbo_sig:
        fmt = "QUICKBOOKS_ONLINE"
    elif has_in_out and any(k in headers[col_in] for k in ("deposit", "credit")):
        fmt = "BANK_FEED"
    elif has_in_out:
        fmt = "SIMPLE_CASHFLOW"
    elif col_bal is not None:
        fmt = "BANK_FEED"
    else:
        fmt = "SIMPLE_CASHFLOW"

    # First pass for Stripe: check whether gross charge/payment rows exist so payouts aren't double-counted
    stripe_has_charges = False
    if fmt == "STRIPE_BALANCE" and col_type is not None:
        for r in data_rows:
            if col_type < len(r) and r[col_type].lower() in ("charge", "payment", "payment_intent"):
                stripe_has_charges = True
                break

    parsed_tx: List[Tuple[int, float, float, str, Optional[float], Optional[float]]] = []
    # Tuple: (epoch_day, inflow, outflow, bucket, settlement_days, balance)
    skipped_transfers = 0
    duplicate_rows_skipped = 0
    pii_redacted = 0
    seen_row_sigs: set = set()

    for r in data_rows:
        if col_date >= len(r):
            continue
        day = parse_date_to_epoch_day(r[col_date])
        if day is None:
            continue
        row_sig = "|".join(c.strip().lower() for c in r)
        if row_sig in seen_row_sigs:
            duplicate_rows_skipped += 1
            continue
        seen_row_sigs.add(row_sig)
        pii_redacted += sum(1 for pi in pii_cols if pi < len(r) and r[pi] != "")

        tx_type = r[col_type].lower() if (col_type is not None and col_type < len(r)) else ""
        if fmt == "STRIPE_BALANCE" and stripe_has_charges and tx_type in ("payout", "transfer", "payout_cancel"):
            skipped_transfers += 1
            continue

        desc_parts = []
        if col_desc is not None and col_desc < len(r):
            desc_parts.append(r[col_desc].lower())
        if tx_type:
            desc_parts.append(tx_type)
        desc_low = " ".join(desc_parts)

        inflow = 0.0
        outflow = 0.0
        if has_in_out:
            vi = parse_money(r[col_in]) if col_in < len(r) else None
            vo = parse_money(r[col_out]) if col_out < len(r) else None
            inflow = abs(vi) if vi is not None and vi > 0.0 else 0.0
            outflow = abs(vo) if vo is not None and vo != 0.0 else 0.0
            if vi is not None and vi < 0.0:
                outflow += abs(vi)
        else:
            val_col = col_net if (fmt == "STRIPE_BALANCE" and col_net is not None) else (col_amt if col_amt is not None else col_net)
            if val_col is None or val_col >= len(r):
                continue
            v = parse_money(r[val_col])
            if v is None:
                continue
            if v >= 0.0:
                inflow = v
            else:
                outflow = -v

        settle_days: Optional[float] = None
        if col_avail is not None and col_avail < len(r) and inflow > 0.0:
            avail_day = parse_date_to_epoch_day(r[col_avail])
            if avail_day is not None and avail_day >= day:
                settle_days = float(max(1, avail_day - day))

        bal_val = parse_money(r[col_bal]) if (col_bal is not None and col_bal < len(r)) else None
        bucket = _classify_outflow_bucket(desc_low) if outflow > 0.0 else "revenue"
        parsed_tx.append((day, inflow, outflow, bucket, settle_days, bal_val))

    if len(parsed_tx) < 4:
        raise ValueError(f"Only {len(parsed_tx)} valid dated transactions parsed; need at least 4.")

    parsed_tx.sort(key=lambda x: x[0])
    # Date-span outlier quarantine: trim isolated stale/future typo rows separated by >365d from core cluster
    outlier_date_rows_quarantined = 0
    if parsed_tx[-1][0] - parsed_tx[0][0] > 365:
        mid_i = len(parsed_tx) // 2
        left_cut = 0
        for idx in range(mid_i - 1, -1, -1):
            if parsed_tx[idx + 1][0] - parsed_tx[idx][0] > 365:
                left_cut = idx + 1
                break
        right_cut = len(parsed_tx)
        for idx in range(mid_i + 1, len(parsed_tx)):
            if parsed_tx[idx][0] - parsed_tx[idx - 1][0] > 365:
                right_cut = idx
                break
        if left_cut > 0 or right_cut < len(parsed_tx):
            outlier_date_rows_quarantined = left_cut + (len(parsed_tx) - right_cut)
            parsed_tx = parsed_tx[left_cut:right_cut]

    if len(parsed_tx) < 4:
        raise ValueError(f"Only {len(parsed_tx)} valid transactions remain after date-outlier quarantine; need >= 4.")

    min_day = parsed_tx[0][0]
    max_day = parsed_tx[-1][0]
    num_weeks = ((max_day - min_day) // 7) + 1
    if num_weeks < 6:
        raise ValueError(f"Ledger spans only {num_weeks} weeks; need >= 6 calendar weeks for calibration.")
    if num_weeks > 520:
        raise ValueError(f"Ledger spans {num_weeks} weeks (>10 years); trim export to <= 520 weeks.")

    w_in = [0.0] * num_weeks
    w_out = [0.0] * num_weeks
    w_fuel = [0.0] * num_weeks
    w_fixed = [0.0] * num_weeks
    w_rep = [0.0] * num_weeks
    w_inv_cnt = [0] * num_weeks
    direct_settle_days: List[float] = []
    settle_week_idx: List[int] = []
    repair_events: List[float] = []
    repair_weeks: List[int] = []
    latest_bal: Optional[float] = None

    for day, inf, outf, bkt, sdays, bal in parsed_tx:
        w = (day - min_day) // 7
        w_in[w] += inf
        w_out[w] += outf
        if inf > 0.0:
            w_inv_cnt[w] += 1
        if bkt == "fuel_cogs":
            w_fuel[w] += outf
        elif bkt == "fixed":
            w_fixed[w] += outf
        elif bkt == "repair":
            w_rep[w] += outf
            repair_events.append(round(outf, 2))
            repair_weeks.append(w)
        if sdays is not None:
            direct_settle_days.append(sdays)
            settle_week_idx.append(w)
        if bal is not None:
            latest_bal = bal

    w_net = [round(w_in[i] - w_out[i], 2) for i in range(num_weeks)]
    w_dates = [_civil_from_days(min_day + i * 7) for i in range(num_weeks)]

    return {
        "detected_format": fmt,
        "zero_pii_verified": True,
        "pii_fields_redacted_count": pii_redacted,
        "rows_parsed": len(parsed_tx),
        "skipped_internal_transfers": skipped_transfers,
        "duplicate_rows_skipped": duplicate_rows_skipped,
        "outlier_date_rows_quarantined": outlier_date_rows_quarantined,
        "start_date": _civil_from_days(min_day),
        "end_date": _civil_from_days(max_day),
        "num_weeks": num_weeks,
        "weekly_dates": w_dates,
        "weekly_inflows": [round(x, 2) for x in w_in],
        "weekly_outflows": [round(x, 2) for x in w_out],
        "weekly_net": w_net,
        "weekly_fuel_cogs": [round(x, 2) for x in w_fuel],
        "weekly_fixed": [round(x, 2) for x in w_fixed],
        "weekly_repairs": [round(x, 2) for x in w_rep],
        "weekly_invoice_counts": w_inv_cnt,
        "direct_settlement_days": direct_settle_days,
        "settlement_week_indices": settle_week_idx,
        "repair_events_cad": repair_events,
        "repair_week_indices": repair_weeks,
        "latest_ending_balance_cad": round(latest_bal, 2) if latest_bal is not None else None,
    }


def run_cyberstride_light(series: Sequence[float], burn_in: int = 6) -> Dict[str, Any]:
    """
    Compact, Zero-Dependency Scale-Invariant Harrison-Stevens Class-II 5-Regime Filter + Viterbi.
    Bit-identical counterpart to `SweetbrierALM.runCyberstrideLight` in `aladdin_kernel.js`.
    """
    y = [float(v) for v in series]
    n = len(y)
    bi = min(max(4, burn_in), max(4, n - 3))
    if n <= bi + 1:
        raise ValueError(f"Need > {bi + 1} observations for regime filter, got {n}.")

    # Shift to strictly positive support if cashflow series contains negative values
    min_y = min(y)
    shift = (abs(min_y) + max(1.0, 0.1 * (max(y) - min_y))) if min_y <= 0.0 else 0.0
    yp = [v + shift for v in y]

    diffs = [yp[i + 1] - yp[i] for i in range(bi - 1)]
    mean_d = sum(diffs) / len(diffs)
    var0 = sum((d - mean_d) ** 2 for d in diffs) / max(1, len(diffs) - 1)
    if var0 <= 1e-12:
        var0 = max(1e-6, (0.05 * max(abs(yp[0]), 1.0)) ** 2)

    names = ("steady", "linear_trend", "exponential", "step_change", "transient")
    priors = (0.72, 0.09, 0.07, 0.08, 0.04)
    trans = (
        (0.84, 0.04, 0.04, 0.04, 0.04),
        (0.05, 0.83, 0.04, 0.04, 0.04),
        (0.05, 0.04, 0.83, 0.04, 0.04),
        (0.14, 0.04, 0.02, 0.76, 0.04),
        (0.72, 0.04, 0.04, 0.08, 0.12),
    )
    configs = (
        (False, False, 0.97, 0.94, 1.0, 0.0),
        (False, True,  0.96, 0.94, 1.0, 0.0),
        (True,  True,  0.96, 0.94, 1.0, 0.0),
        (False, False, 0.95, 0.94, 1.0, 25.0),
        (False, False, 0.97, 0.94, 25.0, 0.0),
    )
    y0 = max(abs(yp[bi - 1]), 1e-6)
    models: List[Dict[str, float]] = []
    for use_log, has_g, dl, dg, ovm, svm in configs:
        bv = (var0 / (y0 * y0)) if use_log else var0
        models.append({
            "use_log": 1.0 if use_log else 0.0,
            "has_g": 1.0 if has_g else 0.0,
            "dl": dl, "dg": dg, "svm": svm,
            "m0": math.log(y0) if use_log else yp[bi - 1],
            "m1": 0.0, "c00": bv * 10.0, "c01": 0.0, "c11": bv, "v_obs": bv * ovm,
        })

    prior_lp = [math.log(p) for p in priors]
    log_post = list(prior_lp)
    prev_post = list(priors)
    step_streak = 0
    post_hist: List[List[float]] = []
    vit_dp: List[Tuple[float, List[int]]] = [(prior_lp[i], []) for i in range(5)]
    fc_sds: List[float] = []
    lin_idx = (0, 1, 3, 4)

    for t in range(bi, n):
        if t > bi:
            snap = [(m["m0"], m["m1"], m["c00"], m["c01"], m["c11"]) for m in models]
            for ti in lin_idx:
                raw_w: List[Tuple[int, float]] = []
                tot_w = 0.0
                for si in lin_idx:
                    if si == 3 and ti in (0, 4) and step_streak < 2:
                        continue
                    w_val = trans[si][ti] * prev_post[si]
                    raw_w.append((si, w_val))
                    tot_w += w_val
                if tot_w <= 1e-12:
                    continue
                mix_m0 = sum((wv / tot_w) * snap[si][0] for si, wv in raw_w)
                mix_c00 = sum((wv / tot_w) * (snap[si][2] + (snap[si][0] - mix_m0) ** 2) for si, wv in raw_w)
                sm0, sm1, sc00, sc01, sc11 = snap[ti]
                eta = 0.85
                nm0 = (1.0 - eta) * sm0 + eta * mix_m0
                nc00 = (1.0 - eta) * (sc00 + (sm0 - nm0) ** 2) + eta * (mix_c00 + (mix_m0 - nm0) ** 2)
                models[ti]["m0"] = nm0
                models[ti]["c00"] = max(1e-12, min(max(models[ti]["v_obs"] * 30.0, sc00 * 4.0), nc00))
                if models[ti]["has_g"] > 0.5:
                    mix_m1 = sum((wv / tot_w) * snap[si][1] for si, wv in raw_w)
                    models[ti]["m1"] = (1.0 - eta) * sm1 + eta * mix_m1

        yt = yp[t]
        lls = [0.0] * 5
        sds = [0.0] * 5
        for k in range(5):
            m = models[k]
            if m["use_log"] > 0.5:
                sy = max(yt, 1e-6)
                z = math.log(sy)
                jac = -math.log(sy)
            else:
                z = yt
                jac = 0.0
            if m["has_g"] > 0.5:
                a0 = m["m0"] + m["m1"]
                a1 = m["m1"]
                g00 = m["c00"] + 2.0 * m["c01"] + m["c11"]
                g01 = m["c01"] + m["c11"]
                g11 = m["c11"]
                r00 = g00 / m["dl"]
                r01 = g01 / math.sqrt(m["dl"] * m["dg"])
                r11 = g11 / m["dg"]
            else:
                a0 = m["m0"]
                a1 = 0.0
                r00 = (m["c00"] / m["dl"]) + (m["svm"] * m["v_obs"])
                r01 = 0.0
                r11 = m["c11"]
            q = max(r00 + m["v_obs"], 1e-12)
            err = z - a0
            lls[k] = -0.5 * (math.log(2.0 * math.pi * q) + (err * err) / q) + jac
            k0 = r00 / q
            k1 = r01 / q
            m["m0"] = a0 + k0 * err
            m["m1"] = (a1 + k1 * err) if m["has_g"] > 0.5 else 0.0
            m["c00"] = max(1e-12, r00 - k0 * r00)
            m["c01"] = (r01 - k0 * r01) if m["has_g"] > 0.5 else 0.0
            m["c11"] = max(1e-12, r11 - k1 * r01) if m["has_g"] > 0.5 else r11
            if m["use_log"] > 0.5:
                fvar = max(0.0, (math.exp(min(q, 20.0)) - 1.0) * math.exp(min(2.0 * a0 + q, 160.0)))
                sds[k] = math.sqrt(fvar)
            else:
                sds[k] = math.sqrt(q)

        for k in range(5):
            dec = prior_lp[k] + 0.92 * (log_post[k] - prior_lp[k])
            log_post[k] = dec + lls[k]
        mx = max(log_post)
        norm_l = mx + math.log(sum(math.exp(lp - mx) for lp in log_post))
        post = [math.exp(lp - norm_l) for lp in log_post]
        prev_post = post
        step_streak = (step_streak + 1) if post[3] >= 0.40 else 0
        post_hist.append(post)
        fc_sds.append(sum(post[k] * sds[k] for k in range(5)))

        new_dp: List[Tuple[float, List[int]]] = []
        for to_i in range(5):
            best_sc = -math.inf
            best_path: List[int] = []
            for fr_j in range(5):
                sc = vit_dp[fr_j][0] + math.log(trans[fr_j][to_i]) + lls[to_i]
                if sc > best_sc:
                    best_sc = sc
                    best_path = vit_dp[fr_j][1] + [to_i]
            new_dp.append((best_sc, best_path))
        vit_dp = new_dp

    best_path = max(vit_dp, key=lambda x: x[0])[1]
    cps: List[Dict[str, Any]] = []
    for idx in range(1, len(best_path)):
        if best_path[idx] != best_path[idx - 1]:
            cps.append({
                "week_index": bi + idx,
                "from_regime": names[best_path[idx - 1]],
                "to_regime": names[best_path[idx]],
            })

    tail = min(6, len(post_hist))
    recent_p = {names[k]: sum(post_hist[-tail + j][k] for j in range(tail)) / tail for k in range(5)}
    dom_recent = max(names, key=lambda nm: recent_p[nm])
    step_pressure = min(1.0, recent_p["step_change"] + 0.5 * recent_p["transient"])
    recent_sd = sum(fc_sds[-tail:]) / max(1, tail)
    base_mean = sum(y[:bi]) / bi
    rec_mean = sum(y[-min(5, n):]) / min(5, n)

    return {
        "dominant_regime_recent": dom_recent,
        "recent_posteriors": {k: round(v, 4) for k, v in recent_p.items()},
        "step_pressure": round(step_pressure, 4),
        "changepoints": cps,
        "baseline_mean": round(base_mean, 2),
        "recent_mean": round(rec_mean, 2),
        "recent_predictive_sd": round(recent_sd, 2),
    }


def calibrate_alm_from_ledger(
    parsed_ledger: Dict[str, Any],
    upto_week: Optional[int] = None,
    default_reserve_cad: Optional[float] = None,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Strictly past-only 3-Layer Auto-Calibrator (`Cyberstride -> Bayesian M/G/c Queue -> ALM v2`).
    When `upto_week` is provided, uses ONLY weeks `0 .. upto_week - 1` (zero look-ahead bias!).
    """
    n_tot = int(parsed_ledger["num_weeks"])
    end_w = n_tot if upto_week is None else min(n_tot, max(6, int(upto_week)))

    w_in = [float(x) for x in parsed_ledger["weekly_inflows"][:end_w]]
    w_out = [float(x) for x in parsed_ledger["weekly_outflows"][:end_w]]
    w_net = [float(x) for x in parsed_ledger["weekly_net"][:end_w]]
    w_fuel = [float(x) for x in parsed_ledger["weekly_fuel_cogs"][:end_w]]
    w_rep = [float(x) for x in parsed_ledger["weekly_repairs"][:end_w]]
    w_inv_cnt = [int(x) for x in parsed_ledger["weekly_invoice_counts"][:end_w]]

    # Layer 1: Cyberstride Class-II regime detection on weekly net cashflow
    cs_res = run_cyberstride_light(w_net, burn_in=min(6, max(4, end_w // 4)))
    step_pressure = float(cs_res["step_pressure"])

    # Separate recurring operating essentials from sporadic Weibull repair/capex spikes (zero double-counting!)
    w_op_out = [max(0.0, w_out[i] - w_rep[i]) for i in range(end_w)]
    w_op_net = [w_in[i] - w_op_out[i] for i in range(end_w)]

    # Emphasize recent regime window if a structural break is active; else blend full + recent
    rec_k = min(10, max(4, end_w // 3))
    mean_in_all = sum(w_in) / end_w
    mean_out_all = sum(w_op_out) / end_w
    mean_in_rec = sum(w_in[-rec_k:]) / rec_k
    mean_out_rec = sum(w_op_out[-rec_k:]) / rec_k
    blend = 0.65 if step_pressure >= 0.35 else 0.30
    est_inflow = max(50.0, (1.0 - blend) * mean_in_all + blend * mean_in_rec)
    est_outflow = max(50.0, (1.0 - blend) * mean_out_all + blend * mean_out_rec)

    # Empirical recurring inflow & net volatility (ex-repairs) + excess kurtosis -> op_tail_df
    var_in = sum((x - mean_in_all) ** 2 for x in w_in) / max(1, end_w - 1)
    sd_in = math.sqrt(max(0.0, var_in))
    mean_net_all = sum(w_op_net) / end_w
    var_net = sum((x - mean_net_all) ** 2 for x in w_op_net) / max(1, end_w - 1)
    sd_net = math.sqrt(max(0.0, var_net))
    emp_cv = _clamp(max(sd_in, sd_net) / max(est_inflow, 1.0), 0.05, 0.60)
    # Finite-sample Bayesian drift uncertainty SE(mu_hat) = sd_net / sqrt(T_train)
    se_drift = sd_net / math.sqrt(float(end_w))

    if sd_net > 1e-6 and end_w >= 8:
        m4 = sum(((x - mean_net_all) / sd_net) ** 4 for x in w_op_net) / end_w
        ex_kurt = max(0.2, m4 - 3.0)
        # Excess kurtosis of Student-t(df) is 6/(df - 4) -> infer df safely in [3.2, 12.0]
        inferred_df = _clamp(4.0 + 6.0 / ex_kurt, 3.2, 12.0)
    else:
        inferred_df = 4.5

    # Fuel / Freight / COGS share & forward-looking residual drift (zero double-counting!)
    tot_out = sum(w_op_out)
    tot_fuel = sum(w_fuel)
    fg_share = _clamp((tot_fuel / tot_out) if (tot_out > 1e-6 and tot_fuel > 0.0) else 0.30, 0.08, 0.80)
    shock_pct = _clamp(0.08 + 0.08 * step_pressure, 0.06, 0.22)
    rate_jump = max(0.0, round(se_drift * (0.95 + 0.40 * step_pressure), 2))

    # Repair / Capex Weibull spikes (either keyword-tagged repair events OR outflow spikes > 1.8x median)
    rep_events = [
        float(v)
        for v, wk in zip(parsed_ledger.get("repair_events_cad", []), parsed_ledger.get("repair_week_indices", []))
        if wk < end_w and v > 0.0
    ]
    if len(rep_events) < 2:
        med_out = sorted(w_out)[end_w // 2]
        spike_excess = [max(0.0, x - 1.65 * med_out) for x in w_out if x > 1.65 * med_out]
        rep_events = [round(v, 2) for v in spike_excess if v > 50.0]

    if rep_events:
        p_emerg = _clamp(len(rep_events) / float(end_w), 0.025, 0.35)
        w_scale = _clamp(sum(rep_events) / len(rep_events), 50.0, 150000.0)
        # Fit Weibull k cleanly if >= 3 repair spikes exist
        if len(rep_events) >= 3:
            mean_r = sum(rep_events) / len(rep_events)
            norm_r = [x / mean_r for x in rep_events]
            best_u = math.log(0.78)
            best_lp = -math.inf
            for gi in range(25):
                u_try = math.log(0.45) + (math.log(2.2) - math.log(0.45)) * (gi / 24.0)
                lp_v, _ = _weibull_profile_logpost(u_try, norm_r)
                if lp_v > best_lp:
                    best_lp = lp_v
                    best_u = u_try
            weibull_k = _clamp(math.exp(best_u), 0.45, 2.2)
        else:
            weibull_k = 0.78
    else:
        p_emerg = 0.04
        w_scale = _clamp(est_outflow * 0.14, 75.0, 50000.0)
        weibull_k = 0.80

    # Layer 2: Bayesian M/G/c Queue calibration (direct settlement days OR transparent lumpiness proxy)
    direct_days = [
        float(d)
        for d, wk in zip(parsed_ledger.get("direct_settlement_days", []), parsed_ledger.get("settlement_week_indices", []))
        if wk < end_w and d > 0.0
    ]
    if len(direct_days) >= 4:
        ar_source = "direct_invoice_settlement_dates"
        arr_series = [max(1, c) for c in w_inv_cnt] if sum(w_inv_cnt) > 0 else [1] * end_w
        mean_arr_wk = sum(arr_series) / len(arr_series)
        mean_d_wk = (sum(direct_days) / len(direct_days)) / 7.0
        # Infer effective concurrent AR capacity slots c from peak open-invoice WIP (p90 load + 20% headroom)
        est_c = max(2, int(math.ceil(mean_arr_wk * mean_d_wk * 1.45)))
        q_res = evaluate_bayesian_queue_mgc(
            arrival_counts=arr_series,
            service_times=direct_days,
            num_servers=est_c,
            service_to_arrival_unit_scale=1.0 / 7.0,
            n_posterior_draws=1000,
            seed=seed,
        )
        ar_k = _clamp(q_res["weibull_k_median"], WEIBULL_K_MIN, 3.5)
        ar_rho = _clamp(q_res["rho_median"], 0.15, 0.92)
        ar_base_delay = _clamp(mean_d_wk, 0.5, 10.0)
        p_late = _clamp(sum(1 for d in direct_days if d > 21.0) / float(len(direct_days)) * 0.35 + 0.04, 0.03, 0.35)
    else:
        ar_source = "inferred_inflow_lumpiness_proxy"
        # Compute inter-deposit gaps & inflow drawdown weeks transparently as a conservative AR proxy
        low_in_weeks = sum(1 for x in w_in if x < 0.65 * mean_in_all)
        p_late = _clamp(low_in_weeks / float(end_w), 0.03, 0.30)
        ar_k = 0.85 if emp_cv > 0.16 else 1.05
        ar_rho = _clamp(0.35 + emp_cv * 1.2 + 0.15 * step_pressure, 0.25, 0.85)
        ar_base_delay = _clamp(1.2 + emp_cv * 4.0, 1.0, 5.0)
        q_res = {
            "inference_method": "inferred_inflow_lumpiness_proxy",
            "weibull_k_median": round(ar_k, 4),
            "rho_median": round(ar_rho, 4),
            "service_cs2_median": round(weibull_moments(ar_k, 1.0)[1], 4),
            "p_saturation": 0.0,
            "expected_wait_p50": round(ar_base_delay * 7.0, 2),
            "expected_wait_p95": round(ar_base_delay * 7.0 * 2.2, 2),
            "queue_regime_status": "ELEVATED_CONGESTION" if ar_rho >= 0.72 else "STABLE_FLOW",
        }

    # Seed liquid reserve from ledger Balance column (only if full-ledger or explicitly provided)
    if default_reserve_cad is not None:
        b_cur = max(0.0, float(default_reserve_cad))
    elif upto_week is None and parsed_ledger.get("latest_ending_balance_cad") is not None:
        b_cur = max(0.0, float(parsed_ledger["latest_ending_balance_cad"]))
    else:
        b_cur = round(est_outflow * 2.0, 2)

    cal_state = {
        "preset_id": f"ledger_{parsed_ledger['detected_format'].lower()}",
        "title": f"Auto-Calibrated {parsed_ledger['detected_format']} Ledger ({end_w} Weeks)",
        "entity_kind": "Calibrated Real Ledger",
        "weekly_inflow_cad": round(est_inflow, 2),
        "weekly_essentials_cad": round(est_outflow, 2),
        "fuel_grocery_share": round(fg_share, 4),
        "liquid_reserve_cad": round(b_cur, 2),
        "tbill_allocation_pct": 0.60,
        "fuel_freight_shock_pct": round(shock_pct, 4),
        "rate_rent_jump_weekly_cad": round(rate_jump, 2),
        "income_volatility_cv": round(emp_cv, 4),
        "late_payout_prob_weekly": round(p_late, 4),
        "ar_invoice_share": 0.40,
        "ar_base_delay_weeks": round(ar_base_delay, 3),
        "ar_weibull_k": round(ar_k, 4),
        "ar_queue_rho": round(ar_rho, 4),
        "credit_default_rate": 0.02,
        "emergency_weekly_prob": round(p_emerg, 4),
        "weibull_k": round(weibull_k, 4),
        "weibull_scale_cad": round(w_scale, 2),
        "op_tail_df": round(inferred_df, 2),
        "wrong_way_corr": 0.45,
        "sovereign_tbill_apy": DEFAULT_TBILL_APY,
        "credit_line_apr": DEFAULT_CREDIT_LINE_APR,
        "regime_stress_weight": round(step_pressure, 4),
    }

    # Exact past-only weekly event counts for Layer 3 Phase 1 Bayesian updating (zero double-counting!)
    rep_wk_set = {
        int(wk)
        for v, wk in zip(parsed_ledger.get("repair_events_cad", []), parsed_ledger.get("repair_week_indices", []))
        if wk < end_w and v > 0.0
    }
    if not rep_wk_set and rep_events:
        med_out_ref = sorted(w_out)[end_w // 2]
        rep_wk_set = {i for i, x in enumerate(w_out) if x > 1.65 * med_out_ref and (x - 1.65 * med_out_ref) > 50.0}
    emerg_wks_cnt = min(end_w, len(rep_wk_set))

    if len(direct_days) >= 4:
        late_wk_set = {
            int(wk)
            for d, wk in zip(parsed_ledger.get("direct_settlement_days", []), parsed_ledger.get("settlement_week_indices", []))
            if wk < end_w and d > 21.0
        }
        late_wks_cnt = min(end_w, len(late_wk_set))
    else:
        late_wks_cnt = min(end_w, sum(1 for x in w_in if x < 0.65 * mean_in_all))

    bayes_counts = {
        "observed_weeks": end_w,
        "late_payout_weeks": late_wks_cnt,
        "emergency_weeks": emerg_wks_cnt,
        "prior_strength_weeks": DEFAULT_PRIOR_STRENGTH_WEEKS,
        "discount_factor": 0.94 if step_pressure >= 0.35 else 1.0,
        "neutral_prior_late_payout_prob": 0.07,
        "neutral_prior_emergency_prob": 0.05,
    }
    step_shift_est = round(min(0.0, float(cs_res["recent_mean"]) - float(cs_res["baseline_mean"])), 2)
    bayes_p2 = {
        "observed_weeks": end_w,
        "late_payout_weeks": late_wks_cnt,
        "emergency_weeks": emerg_wks_cnt,
        "weekly_net_history": [round(x, 2) for x in w_op_net],
        "repair_events_cad": [round(x, 2) for x in rep_events],
        "cyberstride_regime_probs": dict(cs_res["recent_posteriors"]),
        "cyberstride_step_shift_cad": step_shift_est,
        "prior_strength_weeks": DEFAULT_PRIOR_STRENGTH_WEEKS,
        "discount_factor": 0.94 if step_pressure >= 0.35 else 1.0,
        "neutral_prior_late_payout_prob": 0.07,
        "neutral_prior_emergency_prob": 0.05,
        "neutral_prior_income_cv": 0.14,
        "neutral_prior_weibull_k": 0.78,
        "neutral_prior_weibull_scale_cad": round(_clamp(est_outflow * 0.14, 75.0, 50000.0), 2),
    }

    return {
        "weeks_used": end_w,
        "ar_calibration_source": ar_source,
        "layer1_cyberstride": cs_res,
        "layer2_bayesian_queue": q_res,
        "bayesian_observed_counts": bayes_counts,
        "bayesian_phase2_updates": bayes_p2,
        "calibrated_alm_state": cal_state,
    }


def _replay_realized_cash_path(
    start_buffer: float,
    realized_net_weeks: Sequence[float],
    tbill_apy: float = DEFAULT_TBILL_APY,
    tbill_pct: float = 0.60,
    credit_apr: float = DEFAULT_CREDIT_LINE_APR,
) -> Tuple[bool, float, float]:
    """Replays actual realized weekly net cashflows under asymmetric rates; returns (breached, deficit, min_needed)."""
    weekly_rf = (1.0 + tbill_apy) ** (1.0 / 52.0) - 1.0
    growth = 1.0 + tbill_pct * weekly_rf
    weekly_borrow = (1.0 + credit_apr) ** (1.0 / 52.0) - 1.0
    borrow_growth = 1.0 + weekly_borrow

    cash = float(start_buffer)
    min_cash = cash
    disc_cum = 0.0
    min_disc = 0.0
    for idx, d_t in enumerate(realized_net_weeks):
        disc_cum += (growth ** (-(idx + 1))) * d_t
        if disc_cum < min_disc:
            min_disc = disc_cum
        if cash >= 0.0:
            cash = cash * growth + d_t
        else:
            cash = cash * borrow_growth + d_t
        if cash < min_cash:
            min_cash = cash
    breached = min_cash < 0.0
    deficit = max(0.0, -min_cash)
    min_needed = max(0.0, -min_disc)
    return breached, deficit, min_needed


def _kupiec_pof_lr(n_windows: int, n_breaches: int, alpha: float = SAFETY_RUIN_CEILING) -> Dict[str, Any]:
    """Kupiec (1995) Proportion-of-Failures Likelihood Ratio check against 5% nominal target."""
    if n_windows <= 0:
        return {"lr_stat": 0.0, "passes_5pct_ceiling": True}
    p_hat = n_breaches / float(n_windows)
    # One-sided operational pass: observed breach rate <= alpha passes automatically!
    if p_hat <= alpha:
        return {"lr_stat": 0.0, "passes_5pct_ceiling": True}
    eps = 1e-12
    p_c = min(1.0 - eps, max(eps, p_hat))
    ll_null = n_breaches * math.log(alpha) + (n_windows - n_breaches) * math.log(1.0 - alpha)
    ll_alt = n_breaches * math.log(p_c) + (n_windows - n_breaches) * math.log(1.0 - p_c)
    lr = max(0.0, -2.0 * (ll_null - ll_alt))
    return {"lr_stat": round(lr, 3), "passes_5pct_ceiling": lr <= 3.841}


def run_walkforward_backtest(
    csv_or_ledger: Any,
    eval_horizon_weeks: Optional[int] = None,
    min_train_weeks: int = 16,
    step_weeks: int = 2,
    n_sims: int = 600,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Strictly Out-of-Sample Rolling Walk-Forward Backtester (Zero Look-Ahead Bias).
    Compares 3 reserve rules at every rolling origin `t_0` using strictly past weeks `0 .. t_0-1`:
      1. Naive 2-Week Outflow Rule
      2. Gaussian Normal Spreadsheet 95% Buffer
      3. Unified v2 Sovereign Buffer `B*` (Cyberstride + Bayesian M/G/c Queue + Coupled ALM)
    """
    ledger = parse_ledger_csv(csv_or_ledger) if isinstance(csv_or_ledger, str) else csv_or_ledger
    n_weeks = int(ledger["num_weeks"])
    w_out = ledger["weekly_outflows"]
    w_net = ledger["weekly_net"]
    w_dates = ledger["weekly_dates"]

    h_eval = (
        int(eval_horizon_weeks)
        if eval_horizon_weeks is not None
        else min(26, max(8, n_weeks // 3))
    )
    train_min = min(max(8, int(min_train_weeks)), max(8, n_weeks - h_eval - 1))
    step = max(1, int(step_weeks))
    if n_weeks < train_min + h_eval:
        raise ValueError(
            f"Ledger has {n_weeks} weeks; need >= {train_min + h_eval} weeks for train({train_min}) + test({h_eval})."
        )

    origins = list(range(train_min, n_weeks - h_eval + 1, step))
    timeline: List[Dict[str, Any]] = []

    stats = {
        "naive_2wk": {"breaches": 0, "deficits": [], "buffers": []},
        "gaussian_95": {"breaches": 0, "deficits": [], "buffers": []},
        "unified_v2": {"breaches": 0, "deficits": [], "buffers": []},
        "unified_v21_bayes": {"breaches": 0, "deficits": [], "buffers": []},
        "unified_v22_phase2": {"breaches": 0, "deficits": [], "buffers": []},
    }

    for t0 in origins:
        # Strict information barrier: past-only training slice `0 .. t0 - 1`
        train_out = w_out[:t0]
        train_net = w_net[:t0]
        mean_out = sum(train_out) / t0
        mean_net = sum(train_net) / t0
        var_net = sum((x - mean_net) ** 2 for x in train_net) / max(1, t0 - 1)
        sd_net = math.sqrt(max(0.0, var_net))

        # Rule 1: Naive 2-Week Outflow Rule
        b_naive = round(2.0 * mean_out, 2)

        # Rule 2: Gaussian Normal 95% Buffer (z_95 = 1.6448536)
        b_gauss = 0.0
        for h in range(1, h_eval + 1):
            req_h = -h * mean_net + 1.6448536269514722 * sd_net * math.sqrt(h)
            if req_h > b_gauss:
                b_gauss = req_h
        b_gauss = float(math.ceil((b_gauss + 1.0) / 10.0) * 10.0) if b_gauss > 0.0 else 0.0

        # Rule 3: Unified v2 Sovereign Kernel (strictly past-only calibration!)
        cal = calibrate_alm_from_ledger(ledger, upto_week=t0, seed=seed + t0)
        op_v2 = evaluate_operating_shock(
            cal["calibrated_alm_state"],
            n_sims=n_sims,
            seed=seed + t0,
            horizon_weeks=h_eval,
        )
        b_v2 = float(op_v2["sovereign_buffer_b_star_cad"])

        # Rule 4: Unified v2.1 Posterior-Predictive Beta B* (neutral prior + past-only counts, zero peeking!)
        bc = cal["bayesian_observed_counts"]
        bayes_state = dict(cal["calibrated_alm_state"])
        bayes_state["late_payout_prob_weekly"] = float(bc["neutral_prior_late_payout_prob"])
        bayes_state["emergency_weekly_prob"] = float(bc["neutral_prior_emergency_prob"])
        op_v21 = evaluate_operating_shock(
            bayes_state,
            n_sims=n_sims,
            seed=seed + t0,
            horizon_weeks=h_eval,
            bayesian_updates=bc,
        )
        b_v21 = float(op_v21["sovereign_buffer_b_star_cad"])

        # Rule 5: Unified v2.2 Phase 2 Full Bayesian B* (Beta + NIG + 2D Weibull Grid + Cyberstride BMA)
        bp2 = cal["bayesian_phase2_updates"]
        p2_state = dict(cal["calibrated_alm_state"])
        p2_state["late_payout_prob_weekly"] = float(bp2["neutral_prior_late_payout_prob"])
        p2_state["emergency_weekly_prob"] = float(bp2["neutral_prior_emergency_prob"])
        p2_state["income_volatility_cv"] = float(bp2["neutral_prior_income_cv"])
        p2_state["weibull_k"] = float(bp2["neutral_prior_weibull_k"])
        p2_state["weibull_scale_cad"] = float(bp2["neutral_prior_weibull_scale_cad"])
        p2_state["fuel_freight_shock_pct"] = 0.08
        p2_state["rate_rent_jump_weekly_cad"] = 0.0
        op_v22 = evaluate_operating_shock(
            p2_state,
            n_sims=n_sims,
            seed=seed + t0,
            horizon_weeks=h_eval,
            bayesian_updates=bp2,
        )
        b_v22 = float(op_v22["sovereign_buffer_b_star_cad"])

        # Out-of-sample realized future cashflow slice `t0 .. t0 + h_eval - 1`
        fut_net = w_net[t0: t0 + h_eval]
        br_n, def_n, min_need = _replay_realized_cash_path(b_naive, fut_net)
        br_g, def_g, _ = _replay_realized_cash_path(b_gauss, fut_net)
        br_v, def_v, _ = _replay_realized_cash_path(b_v2, fut_net)
        br_b, def_b, _ = _replay_realized_cash_path(b_v21, fut_net)
        br_p2, def_p2, _ = _replay_realized_cash_path(b_v22, fut_net)

        for key, buf, br, dfc in (
            ("naive_2wk", b_naive, br_n, def_n),
            ("gaussian_95", b_gauss, br_g, def_g),
            ("unified_v2", b_v2, br_v, def_v),
            ("unified_v21_bayes", b_v21, br_b, def_b),
            ("unified_v22_phase2", b_v22, br_p2, def_p2),
        ):
            if br:
                stats[key]["breaches"] += 1
            stats[key]["deficits"].append(dfc)
            stats[key]["buffers"].append(buf)

        timeline.append({
            "origin_week": t0,
            "origin_date": w_dates[t0],
            "detected_regime": cal["layer1_cyberstride"]["dominant_regime_recent"],
            "step_pressure": cal["layer1_cyberstride"]["step_pressure"],
            "naive_2wk_buffer_cad": round(b_naive, 2),
            "gaussian_95_buffer_cad": round(b_gauss, 2),
            "unified_v2_buffer_cad": round(b_v2, 2),
            "unified_v21_bayes_buffer_cad": round(b_v21, 2),
            "unified_v22_phase2_buffer_cad": round(b_v22, 2),
            "realized_needed_buffer_cad": round(min_need, 2),
            "naive_breached": br_n,
            "gaussian_breached": br_g,
            "unified_v2_breached": br_v,
            "unified_v21_bayes_breached": br_b,
            "unified_v22_phase2_breached": br_p2,
        })

    n_win = len(origins)
    summary: Dict[str, Any] = {}
    for key in ("naive_2wk", "gaussian_95", "unified_v2", "unified_v21_bayes", "unified_v22_phase2"):
        st = stats[key]
        br_cnt = st["breaches"]
        kup = _kupiec_pof_lr(n_win, br_cnt)
        summary[key] = {
            "windows_evaluated": n_win,
            "breach_count": br_cnt,
            "breach_rate_pct": round((br_cnt / float(n_win)) * 100.0, 2),
            "max_unfunded_deficit_cad": round(max(st["deficits"]), 2),
            "avg_unfunded_deficit_cad": round(sum(st["deficits"]) / n_win, 2),
            "avg_starting_buffer_cad": round(sum(st["buffers"]) / n_win, 2),
            "kupiec_pof_lr": kup["lr_stat"],
            "passes_5pct_calibration": kup["passes_5pct_ceiling"],
        }

    # Also return full-ledger calibration ready to push to Tab 1 & Tab 2
    full_cal = calibrate_alm_from_ledger(ledger, upto_week=None, seed=seed)
    return {
        "kernel_version": KERNEL_VERSION,
        "detected_format": ledger["detected_format"],
        "zero_pii_verified": True,
        "num_weeks_total": n_weeks,
        "eval_horizon_weeks": h_eval,
        "min_train_weeks": train_min,
        "windows_evaluated": n_win,
        "benchmarks": summary,
        "timeline": timeline,
        "full_ledger_calibration": full_cal,
        "attestation": "probabilistic_structural",
    }


def generate_sample_ledger_csv(sample_id: str = "qbo_winnipeg_roastery") -> str:
    """
    Generates realistic 56-64 week Zero-PII demo CSVs in authentic QuickBooks Online,
    Stripe Balance Transactions, or Canadian Bank Feed formats (identical in Python & JS!).
    """
    rng = Mulberry32(202603)
    start_day = _days_from_civil(2025, 1, 6)  # Monday 2025-01-06

    if sample_id == "stripe_b2b_merchant":
        lines = ["id,Type,Created (UTC),Available On (UTC),Amount,Fee,Net,Currency,Description"]
        tx_id = 1000
        for w in range(60):
            base_day = start_day + w * 7
            # Q3 demand contraction & rising settlement lag after week 30
            regime_mult = 0.78 if w >= 32 else 1.0
            n_charges = 5 + int(rng.random() * 4)
            wk_net = 0.0
            for j in range(n_charges):
                tx_id += 1
                c_day = base_day + (j % 6)
                u = min(0.999, max(1e-4, rng.random()))
                lag_days = max(2, min(42, int(math.floor((7.0 if w >= 32 else 3.5) * ((-math.log(1.0 - u)) ** (1.0 / 0.72)) + 0.5))))
                amt = round((1650.0 * regime_mult) * (0.75 + rng.random() * 0.55), 2)
                fee = round(amt * 0.029 + 0.30, 2)
                net = round(amt - fee, 2)
                wk_net += net
                lines.append(
                    f"txn_{tx_id},charge,{_civil_from_days(c_day)} 14:15:00,{_civil_from_days(c_day + lag_days)} 09:00:00,"
                    f"{amt:.2f},{fee:.2f},{net:.2f},cad,Wholesale B2B subscription invoice"
                )
            # Operating SaaS + shipping + cloud costs & occasional refund/dispute burst
            tx_id += 1
            op_cost = round(6800.0 + (1150.0 if w >= 30 else 0.0) + rng.random() * 450.0, 2)
            lines.append(
                f"txn_{tx_id},adjustment,{_civil_from_days(base_day + 3)} 16:00:00,{_civil_from_days(base_day + 3)} 16:00:00,"
                f"{-op_cost:.2f},0.00,{-op_cost:.2f},cad,Supplier wholesale freight and cloud payroll"
            )
            if w in (22, 37, 46):
                tx_id += 1
                ref_amt = round(2900.0 + rng.random() * 2400.0, 2)
                lines.append(
                    f"txn_{tx_id},refund,{_civil_from_days(base_day + 4)} 11:20:00,{_civil_from_days(base_day + 4)} 11:20:00,"
                    f"{-ref_amt:.2f},0.00,{-ref_amt:.2f},cad,Emergency chargeback dispute refund"
                )
            # Include real Stripe bank sweep `payout` row (must be skipped by parser to prevent double-counting!)
            tx_id += 1
            lines.append(
                f"po_{tx_id},payout,{_civil_from_days(base_day + 5)} 08:00:00,{_civil_from_days(base_day + 6)} 08:00:00,"
                f"{-round(wk_net, 2):.2f},0.00,{-round(wk_net, 2):.2f},cad,STRIPE PAYOUT TO BANK"
            )
        return "\n".join(lines) + "\n"

    if sample_id == "bank_trades_contractor":
        lines = ["Date,Description,Withdrawal,Deposit,Balance"]
        bal = 12500.0
        for w in range(56):
            d0 = start_day + w * 7
            # Lumpy contractor invoices (occasional skipped billing week!)
            if rng.random() > (0.24 if w >= 28 else 0.10):
                dep = round((3400.0 if w < 30 else 3050.0) * (0.75 + rng.random() * 0.55), 2)
                bal = round(bal + dep, 2)
                lines.append(f"{_civil_from_days(d0 + 1)},Client progress invoice deposit,,{dep:.2f},{bal:.2f}")
            fuel = round((980.0 if w < 26 else 1380.0) + rng.random() * 220.0, 2)
            bal = round(bal - fuel, 2)
            lines.append(f"{_civil_from_days(d0 + 2)},Diesel fuel and building materials supplier,{fuel:.2f},,{bal:.2f}")
            fixed = round(1420.0 + (160.0 if w >= 28 else 0.0), 2)
            bal = round(bal - fixed, 2)
            lines.append(f"{_civil_from_days(d0 + 4)},Shop lease insurance and utilities,{fixed:.2f},,{bal:.2f}")
            if w in (16, 33, 44):
                rep = round(2650.0 + rng.random() * 2100.0, 2)
                bal = round(bal - rep, 2)
                lines.append(f"{_civil_from_days(d0 + 5)},Emergency truck compressor hydraulic repair,{rep:.2f},,{bal:.2f}")
        return "\n".join(lines) + "\n"

    # Default: `qbo_winnipeg_roastery` (64-Week QuickBooks Online Roastery & Cafe with -35C blip + Wk 30 bean hike)
    lines = ["Date,Transaction Type,Num,Name,Memo/Description,Account,Amount,Paid Date"]
    inv_num = 2000
    for w in range(64):
        d0 = start_day + w * 7
        cold_snap = (w == 18)
        bean_hike = (w >= 28)
        # Retail POS + 3 wholesale Net-30/60 invoices per week
        pos_rev = round((5600.0 * (0.58 if cold_snap else 1.0)) * (0.88 + rng.random() * 0.24), 2)
        lines.append(
            f"{_civil_from_days(d0 + 1)},Sales Receipt,POS-{w+1},Walk-In Counter,Daily cafe espresso counter sales,Sales Revenue,{pos_rev:.2f},{_civil_from_days(d0 + 2)}"
        )
        for j in range(3):
            inv_num += 1
            u = min(0.999, max(1e-4, rng.random()))
            # Heavy-tailed Net-30/60 wholesale invoice settlement lag (widens after Wk 28)
            lag_scale = 24.0 if bean_hike else 14.0
            settle = max(5, min(68, int(math.floor(lag_scale * ((-math.log(1.0 - u)) ** (1.0 / 0.76)) + 0.5))))
            w_rev = round(1320.0 * (0.80 + rng.random() * 0.45), 2)
            lines.append(
                f"{_civil_from_days(d0 + j + 1)},Invoice,INV-{inv_num},Local Wholesale Account {j+1},"
                f"Roasted coffee bean wholesale delivery,Accounts Receivable,{w_rev:.2f},{_civil_from_days(d0 + j + 1 + settle)}"
            )
        # Green beans, dairy & freight COGS (permanent +26% jump at Week 28!)
        cogs = round((3450.0 * (1.26 if bean_hike else 1.0)) + rng.random() * 280.0, 2)
        lines.append(
            f"{_civil_from_days(d0 + 2)},Bill,B-{w+1},Prairie Green Bean Co,Green bean wholesale milk dairy freight,Cost of Goods Sold,{-cogs:.2f},"
        )
        # Lease, payroll & winter hydro utilities
        fixed = round(4850.0 + (260.0 if bean_hike else 0.0) + (220.0 if cold_snap else 0.0), 2)
        lines.append(
            f"{_civil_from_days(d0 + 4)},Expense,E-{w+1},Osborne Landlord,Shop lease payroll wages hydro utilities,Operating Expenses,{-fixed:.2f},"
        )
        # Heavy-tailed Weibull winter equipment repairs (boiler / roaster / furnace)
        if w in (14, 31, 47):
            rep = round(3800.0 + rng.random() * 3400.0, 2)
            lines.append(
                f"{_civil_from_days(d0 + 5)},Expense,REP-{w+1},Winnipeg Mechanical,Emergency espresso boiler furnace HVAC repair,Repairs & Maintenance,{-rep:.2f},"
            )
    return "\n".join(lines) + "\n"


def main() -> None:
    if "--bayesian-demo" in sys.argv:
        preset = dict(ALADDIN_PRESETS["osborne_coffee_shop"])
        cold = evaluate_operating_shock(preset, n_sims=DEFAULT_N_SIMS, seed=42, bayesian_updates={"observed_weeks": 0})
        obs_cfg = {
            "observed_weeks": 24,
            "late_payout_weeks": 5,
            "emergency_weeks": 3,
            "prior_strength_weeks": DEFAULT_PRIOR_STRENGTH_WEEKS,
            "discount_factor": 1.0,
        }
        pp = evaluate_posterior_predictive_b_star(preset, obs_cfg, n_sims=DEFAULT_N_SIMS, seed=42)
        sens = evaluate_bayesian_sensitivity_panel(preset, obs_cfg, n_sims=DEFAULT_N_SIMS, seed=42)
        payload = {
            "cold_start_0wk": {
                "sovereign_buffer_b_star_cad": cold["sovereign_buffer_b_star_cad"],
                "p_shortfall_pct": cold["p_shortfall_pct"],
                "mode": cold["bayesian_ledger"]["mode"],
            },
            "posterior_predictive_24wk": pp,
            "prior_sensitivity_panel": sens,
        }
        if "--json" in sys.argv:
            print(json.dumps(payload, indent=2))
            return
        la = pp["learning_attribution"]
        ch_l = pp["bayesian_ledger"]["channels"]["late_payout_prob_weekly"]
        ch_e = pp["bayesian_ledger"]["channels"]["emergency_weekly_prob"]
        print(f"=== ALADDIN LAYER 3 PHASE 1: POSTERIOR-PREDICTIVE B* DEMO (v{KERNEL_VERSION}) ===")
        print(f"    Cold Start (0 wk)     : B* = ${la['b_star_cold_start_cad']:,.2f} | Mode = {cold['bayesian_ledger']['mode']}")
        print(f"    Plug-In Mean (24 wk)  : B* = ${la['b_star_plug_in_mean_cad']:,.2f}")
        print(f"    Posterior-Pred (24 wk): B* = ${la['b_star_posterior_predictive_cad']:,.2f} (Shift = ${la['total_b_star_shift_cad']:+,.2f} | Uncertainty Surcharge = ${la['parameter_uncertainty_surcharge_cad']:+,.2f})")
        print(f"    Late Payout Beta      : prior={ch_l['prior_mean']:.3f} -> post={ch_l['posterior_mean']:.3f} 90% CI [{ch_l['ci90_low']:.3f}, {ch_l['ci90_high']:.3f}] | delta B* = ${la['late_payout_channel_delta_cad']:+,.2f}")
        print(f"    Emergency Beta        : prior={ch_e['prior_mean']:.3f} -> post={ch_e['posterior_mean']:.3f} 90% CI [{ch_e['ci90_low']:.3f}, {ch_e['ci90_high']:.3f}] | delta B* = ${la['emergency_channel_delta_cad']:+,.2f}")
        print(f"    Dominant Channel      : {la['dominant_learning_channel']}")
        print(f"    Prior Sensitivity     : spread=${sens['b_star_spread_cad']:,.2f} ({sens['sensitivity_flag']})")
        for row in sens["scenarios"]:
            print(f"      - {row['prior_label']:6s} (N0={row['prior_strength_weeks']:4.0f}w): B*=${row['sovereign_buffer_b_star_cad']:,.2f} | prior_wt={row['max_prior_weight_share']*100:.1f}%")
        return

    if "--backtest-demo" in sys.argv:
        sample = "qbo_winnipeg_roastery"
        for sid in ("qbo_winnipeg_roastery", "stripe_b2b_merchant", "bank_trades_contractor"):
            if f"--{sid}" in sys.argv:
                sample = sid
        csv_txt = generate_sample_ledger_csv(sample)
        bt = run_walkforward_backtest(csv_txt, eval_horizon_weeks=20, min_train_weeks=18, step_weeks=2, n_sims=600, seed=42)
        if "--json" in sys.argv:
            print(json.dumps(bt, indent=2))
            return
        print(f"=== ZERO-PII WALK-FORWARD BACKTEST ({sample} | {bt['detected_format']}) ===")
        print(f"    Weeks: {bt['num_weeks_total']} | Rolling Origins: {bt['windows_evaluated']} (H={bt['eval_horizon_weeks']}wk out-of-sample)")
        for name, row in bt["benchmarks"].items():
            print(
                f"    [{name:11s}] Breach Rate = {row['breach_rate_pct']:5.1f}% ({row['breach_count']}/{row['windows_evaluated']}) | "
                f"Max Deficit = ${row['max_unfunded_deficit_cad']:9,.2f} | Avg Buffer = ${row['avg_starting_buffer_cad']:9,.2f} | "
                f"Kupiec <=5%: {'PASS' if row['passes_5pct_calibration'] else 'FAIL'}"
            )
        return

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
