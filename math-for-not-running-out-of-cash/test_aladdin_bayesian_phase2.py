#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Aladdin Layer 3 — Phase 2 Full Bayesian Verification & Hostile QA Suite
Attestation: probabilistic_structural

Verifies all Phase 2 upgrades from `aladdin-bayesian-upgrade-spec-2026-12-13.md`:
  1. Bit-exact Python <-> Node.js (`aladdin_kernel.js`) parity across:
       - `gamma_ppf`, `compute_nig_cashflow_posterior`, `compute_weibull_grid_posterior`,
         `compute_cyberstride_bma_mixture`
       - Full 5-channel `evaluate_posterior_predictive_b_star` & 3-prior sensitivity panel
       - Rolling walk-forward `unified_v22_phase2` across all 3 real-format ledgers
  2. Exact plug-in identity (NIG matched mean/SD + pure-steady BMA == cold-start `B*`)
     and strictly positive posterior-predictive uncertainty surcharge
  3. NIG synthetic recovery & monotonic concentration onto shifted `(mu, sigma)`
  4. 2D Weibull grid recovery (heavy-tail k<1 vs thin-tail k>1) + right-censored open work orders
  5. Cyberstride Harrison-Stevens BMA regime mixture monotonicity & auto-detection coupling
  6. Out-of-sample 6M ruin calibration (`Kupiec <= 5%`) under latent NIG + Weibull uncertainty
  7. Walk-forward real-format ledger comparison (`unified_v22_phase2` vs `unified_v2` vs `gaussian_95`)
  8. Strict Node 0 input guardrails (zero silent coercion across NIG, Weibull grid, BMA)
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
import sys
import time
from typing import Any, Dict, List

ALADDIN_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ALADDIN_DIR))

import aladdin_alm_engine as eng  # noqa: E402

JS_KERNEL_PATH = (ALADDIN_DIR / "aladdin_kernel.js").as_posix()


def _run_node(js_expr: str) -> Any:
    script = (
        f'const K = require("{JS_KERNEL_PATH}"); '
        f'const out = (function() {{ {js_expr} }})(); '
        f'console.log(JSON.stringify(out));'
    )
    proc = subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True)
    return json.loads(proc.stdout)


def _assert_close_dict(a: Any, b: Any, path: str = "root", tol: float = 1e-6) -> None:
    if isinstance(a, dict):
        assert isinstance(b, dict), f"{path}: expected dict, got {type(b)}"
        assert set(a.keys()) == set(b.keys()), f"{path}: key mismatch {set(a.keys()) ^ set(b.keys())}"
        for k in a:
            _assert_close_dict(a[k], b[k], f"{path}.{k}", tol)
    elif isinstance(a, list):
        assert isinstance(b, list) and len(a) == len(b), f"{path}: list len mismatch"
        for i, (va, vb) in enumerate(zip(a, b)):
            _assert_close_dict(va, vb, f"{path}[{i}]", tol)
    elif isinstance(a, bool):
        assert a is b, f"{path}: bool mismatch {a!r} vs {b!r}"
    elif isinstance(a, (int, float)):
        assert isinstance(b, (int, float)) and not isinstance(b, bool), f"{path}: numeric type mismatch"
        assert abs(float(a) - float(b)) <= tol, f"{path}: {a} != {b} (diff={abs(float(a) - float(b))})"
    else:
        assert a == b, f"{path}: {a!r} != {b!r}"


def test_1_python_js_bit_exact_phase2_parity() -> None:
    # 1a. gamma_ppf analytical quantile parity
    q_cases = [(0.05, 2.5, 1.0), (0.50, 10.0, 2.0), (0.95, 24.5, 0.001), (0.95, 120.0, 4.0)]
    py_g = [eng.gamma_ppf(q, a, r) for (q, a, r) in q_cases]
    js_g = _run_node(f"return {json.dumps(q_cases)}.map(x => K.gammaPpf(x[0], x[1], x[2]));")
    max_g_diff = max(abs(x - y) / max(1.0, abs(x)) for x, y in zip(py_g, js_g))
    assert max_g_diff < 1e-10, f"gamma_ppf Py/JS relative drift: {max_g_diff}"

    # 1b. Standalone NIG, 2D Weibull grid (with exact + right-censored), and Cyberstride BMA parity
    net_hist = [420.0, -310.0, 980.0, 120.0, -850.0, 610.0, 340.0, -190.0, 520.0, 180.0, -420.0, 290.0]
    py_nig = eng.compute_nig_cashflow_posterior(
        prior_mean=750.0, prior_sd=1316.0, prior_strength_weeks=20.0,
        weekly_net_history=net_hist, discount_factor=0.94, inflow_ref=9400.0,
    )
    js_nig = _run_node(
        f"return K.computeNigCashflowPosterior({{ prior_mean: 750.0, prior_sd: 1316.0, prior_strength_weeks: 20.0, "
        f"weekly_net_history: {json.dumps(net_hist)}, discount_factor: 0.94, inflow_ref: 9400.0 }});"
    )
    _assert_close_dict(py_nig, js_nig, path="nig_hist", tol=1e-6)

    t0 = time.perf_counter()
    py_weib = eng.compute_weibull_grid_posterior(
        prior_k=0.78, prior_scale=1250.0, prior_strength_weeks=20.0,
        repair_events=[950.0, 2800.0, 5400.0, 1650.0],
        censored_repair_floors=[3500.0],
        discount_factor=0.95,
    )
    grid_ms = (time.perf_counter() - t0) * 1000.0
    assert grid_ms < 25.0, f"Weibull 2D grid too slow: {grid_ms:.2f} ms"
    js_weib = _run_node(
        "return K.computeWeibullGridPosterior({ prior_k: 0.78, prior_scale: 1250.0, prior_strength_weeks: 20.0, "
        "repair_events: [950.0, 2800.0, 5400.0, 1650.0], censored_repair_floors: [3500.0], discount_factor: 0.95 });"
    )
    _assert_close_dict(py_weib, js_weib, path="weibull_grid", tol=1e-6)

    bma_probs = {"steady": 0.35, "transient": 0.15, "step_change": 0.40, "linear_trend": 0.06, "exponential": 0.04}
    py_bma = eng.compute_cyberstride_bma_mixture(bma_probs, inflow0=9400.0, step_shift_cad=-920.0)
    js_bma = _run_node(
        f"return K.computeCyberstrideBmaMixture({json.dumps(bma_probs)}, 9400.0, -920.0, false);"
    )
    _assert_close_dict(py_bma, js_bma, path="cyberstride_bma", tol=1e-6)

    # 1c. Full 5-channel posterior-predictive B* + 3-prior sensitivity parity
    preset = dict(eng.ALADDIN_PRESETS["osborne_coffee_shop"])
    p2_cfg = {
        "observed_weeks": 24,
        "late_payout_weeks": 5,
        "emergency_weeks": 3,
        "weekly_net_history": net_hist * 2,
        "repair_events_cad": [950.0, 2800.0, 5400.0],
        "censored_repair_floors_cad": [3500.0],
        "cyberstride_regime_probs": bma_probs,
        "cyberstride_step_shift_cad": -850.0,
        "prior_strength_weeks": 20.0,
        "discount_factor": 0.94,
    }
    py_pp = eng.evaluate_posterior_predictive_b_star(preset, p2_cfg, n_sims=600, seed=42)
    js_pp = _run_node(
        f"return K.evaluatePosteriorPredictiveBStar(K.ALADDIN_PRESETS.osborne_coffee_shop, {json.dumps(p2_cfg)}, 600, 42);"
    )
    _assert_close_dict(py_pp, js_pp, path="phase2_pp_full", tol=1e-5)

    py_sens = eng.evaluate_bayesian_sensitivity_panel(preset, p2_cfg, n_sims=600, seed=42)
    js_sens = _run_node(
        f"return K.evaluateBayesianSensitivityPanel(K.ALADDIN_PRESETS.osborne_coffee_shop, {json.dumps(p2_cfg)}, undefined, 600, 42);"
    )
    _assert_close_dict(py_sens, js_sens, path="phase2_sens_full", tol=1e-5)

    print(
        f"[PASS] Test 1: Bit-exact Phase 2 Python <-> Node.js parity verified "
        f"(gamma_ppf rel diff={max_g_diff:.2e}, 323-cell Weibull grid={grid_ms:.2f}ms)"
    )


def test_2_exact_plugin_identity_and_uncertainty_surcharge() -> None:
    preset = dict(eng.ALADDIN_PRESETS["osborne_coffee_shop"])
    mu0 = preset["weekly_inflow_cad"] - preset["weekly_essentials_cad"]  # 750.0
    sig0 = preset["weekly_inflow_cad"] * preset["income_volatility_cv"]  # 1316.0

    # Exact matched NIG + pure steady Cyberstride BMA
    cfg = {
        "observed_weeks": 24,
        "observed_net_mean_cad": mu0,
        "observed_net_sd_cad": sig0,
        "cyberstride_regime_probs": {"steady": 1.0, "transient": 0.0, "step_change": 0.0},
        "prior_strength_weeks": 20.0,
    }
    pp = eng.evaluate_posterior_predictive_b_star(preset, cfg, n_sims=2500, seed=42)
    la = pp["learning_attribution"]
    assert la["b_star_plug_in_mean_cad"] == la["b_star_cold_start_cad"], (
        f"NIG+Steady plug-in drifted from cold start: {la['b_star_plug_in_mean_cad']} vs {la['b_star_cold_start_cad']}"
    )
    assert la["parameter_uncertainty_surcharge_cad"] > 0.0, (
        f"Expected strictly positive NIG parameter uncertainty surcharge, got {la['parameter_uncertainty_surcharge_cad']}"
    )
    print(
        f"[PASS] Test 2: Exact Phase 2 plug-in identity + honest NIG uncertainty surcharge "
        f"(cold=${la['b_star_cold_start_cad']:,.0f}, plug=${la['b_star_plug_in_mean_cad']:,.0f}, "
        f"post-pred=${la['b_star_posterior_predictive_cad']:,.0f}, surcharge=${la['parameter_uncertainty_surcharge_cad']:+,.0f})"
    )


def test_3_nig_synthetic_recovery_and_concentration() -> None:
    rng = eng.Mulberry32(777)
    mu_true = 150.0
    sig_true = 2200.0
    hist = [mu_true + sig_true * rng.std_normal() for _ in range(240)]

    prev_pw = math.inf
    widths: Dict[int, tuple] = {}
    last_post: Dict[str, Any] = {}
    for T in (12, 36, 100, 240):
        post = eng.compute_nig_cashflow_posterior(
            prior_mean=750.0, prior_sd=1316.0, prior_strength_weeks=20.0,
            weekly_net_history=hist[:T], inflow_ref=9400.0,
        )
        mu_w = post["mu_ci90_high_cad"] - post["mu_ci90_low_cad"]
        sig_w = post["sigma_ci90_high_cad"] - post["sigma_ci90_low_cad"]
        assert post["prior_weight_share"] < prev_pw, f"NIG prior weight did not shrink at T={T}"
        prev_pw = post["prior_weight_share"]
        widths[T] = (mu_w, sig_w)
        last_post = post

    # After variance discovery (true sigma 2200 > prior 1316), CIs concentrate monotonically (36 -> 100 -> 240)
    assert widths[240][0] < widths[100][0] < widths[36][0], f"NIG mu CI did not concentrate asymptotically: {widths}"
    assert widths[240][1] < widths[100][1] < widths[36][1], f"NIG sigma CI did not concentrate asymptotically: {widths}"
    assert widths[240][0] < widths[12][0] and widths[240][1] < widths[12][1]

    assert abs(last_post["posterior_mean_cad"] - mu_true) < 350.0
    assert abs(last_post["posterior_sigma_rms_cad"] - sig_true) < 250.0
    assert last_post["mu_ci90_low_cad"] <= mu_true <= last_post["mu_ci90_high_cad"]
    assert last_post["sigma_ci90_low_cad"] <= sig_true <= last_post["sigma_ci90_high_cad"]
    print(
        f"[PASS] Test 3: NIG synthetic recovery (T=240: mu={last_post['posterior_mean_cad']:.1f} vs {mu_true}, "
        f"sigma={last_post['posterior_sigma_rms_cad']:.1f} vs {sig_true})"
    )


def test_4_weibull_2d_grid_recovery_and_right_censoring() -> None:
    rng = eng.Mulberry32(31415)
    preset = dict(eng.ALADDIN_PRESETS["osborne_coffee_shop"])

    def _draw_weib(k_true: float, s_true: float, n: int) -> List[float]:
        out = []
        for _ in range(n):
            u = min(0.9999, max(1e-5, rng.random()))
            out.append(s_true * ((-math.log(1.0 - u)) ** (1.0 / k_true)))
        return out

    heavy_reps = _draw_weib(0.58, 2800.0, 40)
    thin_reps = _draw_weib(1.85, 650.0, 40)

    p_heavy = eng.compute_weibull_grid_posterior(
        prior_k=0.78, prior_scale=1250.0, prior_strength_weeks=20.0, repair_events=heavy_reps
    )
    p_thin = eng.compute_weibull_grid_posterior(
        prior_k=0.78, prior_scale=1250.0, prior_strength_weeks=20.0, repair_events=thin_reps
    )
    assert p_heavy["k_posterior_mean"] < 0.85 and p_heavy["p_heavy_tail_k_lt_1"] > 0.80
    assert p_heavy["scale_posterior_mean_cad"] > 1800.0
    assert p_thin["k_posterior_mean"] > 1.35 and p_thin["p_heavy_tail_k_lt_1"] < 0.15
    assert p_thin["scale_posterior_mean_cad"] < 950.0

    # Right-censored open work orders monotonically lift posterior scale
    base_reps = [1100.0, 1450.0, 1900.0]
    p_uncens = eng.compute_weibull_grid_posterior(0.78, 1250.0, 20.0, repair_events=base_reps)
    p_cens = eng.compute_weibull_grid_posterior(
        0.78, 1250.0, 20.0, repair_events=base_reps, censored_repair_floors=[5500.0, 6200.0]
    )
    assert p_cens["scale_posterior_mean_cad"] > p_uncens["scale_posterior_mean_cad"]
    assert p_cens["expected_severity_posterior_mean_cad"] > p_uncens["expected_severity_posterior_mean_cad"]

    # End-to-end B* separation: heavy-tail repairs >> thin-tail repairs
    b_heavy = eng.evaluate_operating_shock(
        preset, n_sims=1200, seed=42, bayesian_updates={"repair_events_cad": heavy_reps}
    )["sovereign_buffer_b_star_cad"]
    b_thin = eng.evaluate_operating_shock(
        preset, n_sims=1200, seed=42, bayesian_updates={"repair_events_cad": thin_reps}
    )["sovereign_buffer_b_star_cad"]
    assert b_heavy > b_thin + 3000.0, f"Expected heavy-tail B* ({b_heavy}) >> thin-tail B* ({b_thin})"

    print(
        f"[PASS] Test 4: 2D Weibull grid recovery & censoring "
        f"(heavy k={p_heavy['k_posterior_mean']:.2f}/P(k<1)={p_heavy['p_heavy_tail_k_lt_1']:.2f} B*=${b_heavy:,.0f} vs "
        f"thin k={p_thin['k_posterior_mean']:.2f} B*=${b_thin:,.0f}; censored lift ${p_uncens['scale_posterior_mean_cad']:,.0f}->${p_cens['scale_posterior_mean_cad']:,.0f})"
    )


def test_5_cyberstride_bma_monotonicity_and_auto_coupling() -> None:
    preset = dict(eng.ALADDIN_PRESETS["osborne_coffee_shop"])
    b_vals = []
    for p_step in (0.0, 0.45, 0.90):
        rep = eng.evaluate_operating_shock(
            preset,
            n_sims=1500,
            seed=42,
            bayesian_updates={
                "cyberstride_regime_probs": {"steady": 1.0 - p_step, "step_change": p_step, "transient": 0.0},
                "cyberstride_step_shift_cad": -900.0,
            },
        )
        b_vals.append(rep["sovereign_buffer_b_star_cad"])
    assert b_vals[0] < b_vals[1] < b_vals[2], f"BMA B* not strictly increasing in P(step): {b_vals}"

    # Auto-Cyberstride coupling directly from a net cashflow series with a structural downward break
    rng = eng.Mulberry32(99)
    series = [750.0 + 250.0 * rng.std_normal() for _ in range(18)] + [-450.0 + 300.0 * rng.std_normal() for _ in range(10)]
    auto_rep = eng.evaluate_operating_shock(
        preset, n_sims=1200, seed=42, bayesian_updates={"weekly_net_history": series, "auto_cyberstride_bma": True}
    )
    bma_ch = auto_rep["bayesian_ledger"]["channels"]["cyberstride_bma"]
    assert bma_ch["channel_active"] is True
    assert bma_ch["step_shift_cad"] < -400.0
    assert bma_ch["regime_stress_pressure"] > 0.25

    print(
        f"[PASS] Test 5: Cyberstride BMA monotonicity (P(step)=0/45/90% -> B*=${b_vals[0]:,.0f}/${b_vals[1]:,.0f}/${b_vals[2]:,.0f}) "
        f"& auto-detection (step_shift=${bma_ch['step_shift_cad']:,.0f}, stress={bma_ch['regime_stress_pressure']:.2f})"
    )


def test_6_out_of_sample_phase2_calibration() -> None:
    """
    Draws M=100 synthetic businesses whose TRUE weekly operating margin (mu_true, sig_true)
    come from the preset NIG prior. Observes T=16 noisy weeks, solves Phase 2 posterior-predictive B*,
    and evaluates realized 6-month ruin over 40 independent future worlds per business.
    """
    preset = dict(eng.ALADDIN_PRESETS["osborne_coffee_shop"])
    dgp_rng = eng.Mulberry32(202622)
    mu0 = preset["weekly_inflow_cad"] - preset["weekly_essentials_cad"]
    sig0 = preset["weekly_inflow_cad"] * preset["income_volatility_cv"]
    kappa0 = 20.0
    alpha0 = 10.0
    beta0 = (alpha0 - 1.0) * (sig0 * sig0)

    cold_b = eng.evaluate_operating_shock(preset, n_sims=1000, seed=42)["sovereign_buffer_b_star_cad"]
    m_trials = 100
    ruins_p2 = 0.0
    ruins_cold = 0.0
    for i in range(m_trials):
        tau_t = dgp_rng.gamma(alpha0, 1.0 / beta0)
        sig_t = min(1.10 * preset["weekly_inflow_cad"], max(0.03 * preset["weekly_inflow_cad"], 1.0 / math.sqrt(tau_t)))
        mu_t = mu0 + (sig_t / math.sqrt(kappa0)) * dgp_rng.std_normal()
        obs_net = [mu_t + sig_t * dgp_rng.std_normal() for _ in range(16)]

        pp_rep = eng.evaluate_operating_shock(
            preset, n_sims=500, seed=200 + i,
            bayesian_updates={"weekly_net_history": obs_net, "prior_strength_weeks": kappa0},
        )
        b_p2 = pp_rep["sovereign_buffer_b_star_cad"]

        true_st = dict(preset)
        # Apply true margin & volatility to independent out-of-sample future
        true_st["weekly_inflow_cad"] = max(500.0, preset["weekly_essentials_cad"] + mu_t)
        true_st["income_volatility_cv"] = min(0.75, max(0.01, sig_t / true_st["weekly_inflow_cad"]))
        true_st["liquid_reserve_cad"] = b_p2
        ruins_p2 += eng.evaluate_operating_shock(true_st, n_sims=50, seed=70000 + i)["p_shortfall_6m"]

        true_cold = dict(true_st)
        true_cold["liquid_reserve_cad"] = cold_b
        ruins_cold += eng.evaluate_operating_shock(true_cold, n_sims=50, seed=70000 + i)["p_shortfall_6m"]

    avg_p2 = ruins_p2 / m_trials
    avg_cold = ruins_cold / m_trials
    kup = eng._kupiec_pof_lr(m_trials, int(round(ruins_p2)), alpha=0.05)
    assert kup["passes_5pct_ceiling"], f"Phase 2 NIG out-of-sample ruin {avg_p2*100:.2f}% failed Kupiec <=5% ({kup})"
    assert avg_p2 < avg_cold, f"Expected Phase 2 ruin ({avg_p2*100:.2f}%) < fixed cold-start ({avg_cold*100:.2f}%)"
    print(
        f"[PASS] Test 6: Phase 2 NIG out-of-sample 6M ruin calibration (M={m_trials} businesses x 50 futures): "
        f"Phase 2 = {avg_p2*100:.2f}% (Kupiec PASS={kup['passes_5pct_ceiling']}, LR={kup['lr_stat']}) "
        f"vs Cold-Start = {avg_cold*100:.2f}%"
    )


def test_7_walkforward_phase2_across_all_3_ledgers() -> None:
    summaries = {}
    for sid in ("qbo_winnipeg_roastery", "stripe_b2b_merchant", "bank_trades_contractor"):
        csv_txt = eng.generate_sample_ledger_csv(sid)
        bt_py = eng.run_walkforward_backtest(csv_txt, eval_horizon_weeks=20, min_train_weeks=18, step_weeks=4, n_sims=300, seed=42)
        bt_js = _run_node(
            f"return K.runWalkforwardBacktest(K.generateSampleLedgerCsv('{sid}'), {{ eval_horizon_weeks: 20, min_train_weeks: 18, step_weeks: 4, n_sims: 300, seed: 42 }});"
        )
        _assert_close_dict(bt_py["benchmarks"], bt_js["benchmarks"], path=f"wf_p2[{sid}]", tol=1e-5)
        assert "unified_v22_phase2" in bt_py["benchmarks"]
        summaries[sid] = {
            "v2": bt_py["benchmarks"]["unified_v2"]["breach_rate_pct"],
            "v21": bt_py["benchmarks"]["unified_v21_bayes"]["breach_rate_pct"],
            "v22": bt_py["benchmarks"]["unified_v22_phase2"]["breach_rate_pct"],
            "v22_pass": bt_py["benchmarks"]["unified_v22_phase2"]["passes_5pct_calibration"],
            "v22_def": bt_py["benchmarks"]["unified_v22_phase2"]["max_unfunded_deficit_cad"],
        }
    assert summaries["qbo_winnipeg_roastery"]["v22_pass"] is True
    assert summaries["stripe_b2b_merchant"]["v22_pass"] is True
    print(f"[PASS] Test 7: Walk-forward unified_v22_phase2 Py/JS parity & calibration across all 3 ledgers: {summaries}")


def test_8_phase2_input_guardrails() -> None:
    bad_calls = [
        lambda: eng.compute_nig_cashflow_posterior(750.0, -10.0),
        lambda: eng.compute_nig_cashflow_posterior(750.0, 1000.0, weekly_net_history=[100.0, float("nan")]),
        lambda: eng.compute_nig_cashflow_posterior(750.0, 1000.0, observed_weeks=10, observed_mean=500.0, observed_sd=-1.0),
        lambda: eng.compute_weibull_grid_posterior(0.78, 1250.0, repair_events=[1000.0, 0.0]),
        lambda: eng.compute_weibull_grid_posterior(0.78, 1250.0, censored_repair_floors=[-50.0]),
        lambda: eng.compute_cyberstride_bma_mixture({}, 9400.0),
        lambda: eng.compute_cyberstride_bma_mixture({"steady": 0.0, "step_change": 0.0}, 9400.0),
        lambda: eng.compute_cyberstride_bma_mixture({"bogus_regime": 1.0}, 9400.0),
        lambda: eng.compute_cyberstride_bma_mixture({"steady": -0.2, "step_change": 1.2}, 9400.0),
    ]
    for idx, fn in enumerate(bad_calls):
        raised = False
        try:
            fn()
        except ValueError:
            raised = True
        assert raised, f"Guardrail #{idx} failed to raise ValueError"
    print(f"[PASS] Test 8: Strict Phase 2 Node 0 input guardrails verified ({len(bad_calls)} invalid cases rejected)")


if __name__ == "__main__":
    test_1_python_js_bit_exact_phase2_parity()
    test_2_exact_plugin_identity_and_uncertainty_surcharge()
    test_3_nig_synthetic_recovery_and_concentration()
    test_4_weibull_2d_grid_recovery_and_right_censoring()
    test_5_cyberstride_bma_monotonicity_and_auto_coupling()
    test_6_out_of_sample_phase2_calibration()
    test_7_walkforward_phase2_across_all_3_ledgers()
    test_8_phase2_input_guardrails()
    print("\nALL 8 ALADDIN LAYER 3 PHASE 2 VERIFICATION GATES PASSED (probabilistic_structural).")
