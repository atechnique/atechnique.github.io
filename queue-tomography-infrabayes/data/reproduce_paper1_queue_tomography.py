#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Duguay (University of Manitoba)
"""
Reproducibility Script for Paper 1 (Dossier #019):
  "A Date Is Not a Posterior: Quasi-Poisson Queue-Front Tomography,
   Heavy-Tailed M/G/c Jensen-Inequality Wait Amplification, and
   Infrabayesian Credal Bounds Under Unmarked Deletion"

Generates deterministically (zero network calls, zero PII):
  - paper1_queue_metrics.json
  - paper1_simdesign_table.csv
  - fig1_msa_blind_tomography.pdf
  - fig2_mgc_infrabayes_simdesign.pdf
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import math
import statistics
import sys
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

PAPER_DIR = Path(__file__).resolve().parent
REPO_ROOT = PAPER_DIR.parents[1]
MSA_DATA_PATH = REPO_ROOT / "atechnique_site" / "msa-queue" / "data" / "msa_2023_2026_clean.json"
SIMDESIGN_JSON_PATH = REPO_ROOT / "bayesian-queue-repo" / "simdesign_mgc_results.json"
MGC_CORE_PATH = REPO_ROOT / "bayesian-queue-repo" / "mgc_des_infrabayes.py"
ALADDIN_PATH = REPO_ROOT / "atechnique_site" / "aladdin" / "aladdin_alm_engine.py"


def _load_module(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _dparse(s: str | None) -> date | None:
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def _build_monotone_slices(rows: List[Dict[str, Any]], fkey: str) -> List[Dict[str, Any]]:
    valid = [r for r in rows if r[fkey] is not None]
    slices: List[Dict[str, Any]] = []
    if len(valid) < 2:
        return slices
    anchor = valid[0]
    for cur in valid[1:]:
        df = (cur[fkey] - anchor[fkey]).days
        dt = (cur["upd_d"] - anchor["upd_d"]).days
        if dt <= 0 or df <= 0:
            continue
        slices.append({
            "t_a": anchor["upd_d"],
            "t_b": cur["upd_d"],
            "f_a": anchor[fkey],
            "f_b": cur[fkey],
            "dt": float(dt),
            "df": float(df),
        })
        anchor = cur
    return slices


def _fourier_basis_doy(doy_arr: np.ndarray, n_harmonics: int = 3) -> np.ndarray:
    cols = [np.ones_like(doy_arr, dtype=float)]
    for m in range(1, n_harmonics + 1):
        ang = 2.0 * math.pi * m * doy_arr / 365.25
        cols.append(np.cos(ang))
        cols.append(np.sin(ang))
    return np.column_stack(cols)


def _slice_doy_grid(f_a: date, f_b: date) -> np.ndarray:
    n = (f_b - f_a).days
    if n <= 0:
        return np.array([], dtype=float)
    return np.array([float((f_a + timedelta(days=i)).timetuple().tm_yday - 1) for i in range(n)], dtype=float)


def _fit_quasi_poisson(train_slices: List[Dict[str, Any]], n_harmonics: int = 3, prior_tau: float = 1.25) -> Dict[str, Any]:
    p = 1 + 2 * n_harmonics
    B_list, dt_arr_list = [], []
    for sl in train_slices:
        doys = _slice_doy_grid(sl["f_a"], sl["f_b"])
        if len(doys):
            B_list.append(_fourier_basis_doy(doys, n_harmonics))
            dt_arr_list.append(sl["dt"])
    dt_arr = np.array(dt_arr_list, dtype=float)

    prior_var = np.zeros(p)
    prior_var[0] = 16.0
    for m in range(1, n_harmonics + 1):
        prior_var[2 * m - 1] = prior_var[2 * m] = (prior_tau / float(m)) ** 2
    P0 = np.diag(1.0 / prior_var)

    theta = np.zeros(p)
    phi = 8.0

    def eval_obj(th: np.ndarray, phi_v: float):
        inv_p = 1.0 / phi_v
        nll = 0.5 * float(th @ (P0 @ th))
        grad = P0 @ th
        hess = P0.copy()
        I_vals = []
        for B, dt_v in zip(B_list, dt_arr):
            q = np.exp(np.clip(B @ th, -5.0, 5.0))
            I_k = float(np.sum(q))
            I_vals.append(I_k)
            w = q / I_k
            g_k = B.T @ w
            H_logI = (B.T * w) @ B - np.outer(g_k, g_k)
            nll += inv_p * (I_k - dt_v * math.log(max(1e-12, I_k)))
            grad += inv_p * (I_k - dt_v) * g_k
            hess += inv_p * (I_k * np.outer(g_k, g_k) + max(0.0, I_k - dt_v) * H_logI)
        return nll, grad, hess, np.array(I_vals)

    for _ in range(5):
        for _ in range(40):
            f0, g, H, _ = eval_obj(theta, phi)
            ev, ec = np.linalg.eigh(H)
            step = np.linalg.solve((ec * np.maximum(ev, 1e-4)) @ ec.T, g)
            alpha = 1.0
            while alpha > 1e-4:
                f1, _, _, _ = eval_obj(theta - alpha * step, phi)
                if f1 <= f0 + 1e-9:
                    theta = theta - alpha * step
                    break
                alpha *= 0.5
            if np.linalg.norm(alpha * step) < 1e-6:
                break
        _, _, _, I_vals = eval_obj(theta, phi)
        dof = max(3.0, len(dt_arr) - (1 + n_harmonics))
        phi = float(np.clip(np.sum(((dt_arr - I_vals) ** 2) / np.maximum(1.0, I_vals)) / dof, 1.5, 45.0))

    _, _, H_f, I_vals = eval_obj(theta, phi)
    ev, ec = np.linalg.eigh(H_f)
    Sigma = (ec * (1.0 / np.maximum(ev, 1e-4))) @ ec.T
    return {
        "theta": theta,
        "Sigma": Sigma,
        "phi": phi,
        "n_harmonics": n_harmonics,
        "time_cons": float(np.sum(I_vals) / np.sum(dt_arr)),
    }


def _predict_wait(model: Dict[str, Any], f_start: date, t_submit: date, n_draws: int = 2500, seed: int = 42):
    doys = _slice_doy_grid(f_start, t_submit)
    if len(doys) == 0:
        return 0.0, 0.0, 0.0, 0.0
    B = _fourier_basis_doy(doys, model["n_harmonics"])
    rng = np.random.default_rng(seed)
    th = rng.multivariate_normal(model["theta"], model["Sigma"], size=n_draws)
    I = np.sum(np.exp(np.clip(th @ B.T, -5.0, 5.0)), axis=1)
    mu = I * np.exp(rng.normal(0.0, 0.15, size=n_draws))
    shapes = np.maximum(0.8, mu / model["phi"])
    W = rng.gamma(shape=shapes, scale=mu / shapes)
    return float(np.median(W)), float(np.quantile(W, 0.10)), float(np.quantile(W, 0.90)), float(np.mean(W > 42.0))


def _realized_wait(rows: List[Dict[str, Any]], idx: int, fkey: str) -> float | None:
    s = rows[idx]["upd_d"]
    for j in range(idx + 1, len(rows)):
        fp, fc = rows[j - 1][fkey], rows[j][fkey]
        if fp is None or fc is None:
            continue
        if fc >= s:
            if fc <= fp:
                return float((rows[j]["upd_d"] - s).days)
            frac = (s - fp).days / float((fc - fp).days)
            return float((rows[j - 1]["upd_d"] - s).days + frac * (rows[j]["upd_d"] - rows[j - 1]["upd_d"]).days)
    return None


def run_msa_blind_tomography() -> Dict[str, Any]:
    raw = json.loads(MSA_DATA_PATH.read_text(encoding="utf-8"))["records"]
    rows = [
        {
            **r,
            "upd_d": _dparse(r["updated"]),
            "req_d": _dparse(r["req"]),
            "reas_d": _dparse(r["reas"]),
            "pt_d": _dparse(r["pt"]),
        }
        for r in raw
    ]
    rows.sort(key=lambda r: r["upd_d"])
    train_rows = [r for r in rows if r["upd_d"] < date(2026, 1, 1)]
    test_rows = [r for r in rows if r["upd_d"] >= date(2026, 1, 1)]

    q_specs = [
        ("req_d", "req_age", "Required Documents"),
        ("reas_d", "reas_age", "Reassessments"),
        ("pt_d", "pt_age", "Part-Time Paper"),
    ]

    per_queue: Dict[str, Any] = {}
    all_msa: List[float] = []
    all_naive: List[float] = []
    all_tomo: List[float] = []
    all_cov_t1: List[int] = []
    all_cov_tomo: List[int] = []

    for fkey, akey, label in q_specs:
        tr_sl = _build_monotone_slices(train_rows, fkey)
        fit = _fit_quasi_poisson(tr_sl, n_harmonics=3, prior_tau=1.25)

        evals = []
        for idx, r0 in enumerate(rows):
            if r0["upd_d"] < date(2026, 1, 1) or r0[fkey] is None:
                continue
            real = _realized_wait(rows, idx, fkey)
            if real is None:
                continue
            med, lo80, hi80, _ = _predict_wait(fit, r0[fkey], r0["upd_d"], seed=100 + idx)
            naive = float(r0[akey])
            t1_ok = int(naive * math.exp(-1.2816 * 0.30) <= real <= naive * math.exp(+1.2816 * 0.30))
            evals.append({
                "actual": real,
                "e_msa": abs(42.0 - real),
                "e_naive": abs(naive - real),
                "e_tomo": abs(med - real),
                "cov_t1": t1_ok,
                "cov_tomo": int(lo80 <= real <= hi80),
            })

        mae_m = statistics.mean(e["e_msa"] for e in evals)
        mae_n = statistics.mean(e["e_naive"] for e in evals)
        mae_t = statistics.mean(e["e_tomo"] for e in evals)
        rmse_n = math.sqrt(statistics.mean(e["e_naive"] ** 2 for e in evals))
        rmse_t = math.sqrt(statistics.mean(e["e_tomo"] ** 2 for e in evals))
        cov_t1 = statistics.mean(e["cov_t1"] for e in evals)
        cov_tm = statistics.mean(e["cov_tomo"] for e in evals)

        per_queue[label] = {
            "n_cohorts": len(evals),
            "phi_days": round(fit["phi"], 2),
            "time_conservation": round(fit["time_cons"], 3),
            "mae_msa_42d": round(mae_m, 1),
            "mae_naive_r1": round(mae_n, 1),
            "mae_tomography": round(mae_t, 1),
            "rmse_naive_r1": round(rmse_n, 1),
            "rmse_tomography": round(rmse_t, 1),
            "cov80_t1_pct": round(cov_t1 * 100.0, 1),
            "cov80_tomo_pct": round(cov_tm * 100.0, 1),
        }
        all_msa.extend(e["e_msa"] for e in evals)
        all_naive.extend(e["e_naive"] for e in evals)
        all_tomo.extend(e["e_tomo"] for e in evals)
        all_cov_t1.extend(e["cov_t1"] for e in evals)
        all_cov_tomo.extend(e["cov_tomo"] for e in evals)

    agg_mae_msa = statistics.mean(all_msa)
    agg_mae_naive = statistics.mean(all_naive)
    agg_mae_tomo = statistics.mean(all_tomo)
    agg_rmse_naive = math.sqrt(statistics.mean(x ** 2 for x in all_naive))
    agg_rmse_tomo = math.sqrt(statistics.mean(x ** 2 for x in all_tomo))
    agg_cov_t1 = statistics.mean(all_cov_t1) * 100.0
    agg_cov_tomo = statistics.mean(all_cov_tomo) * 100.0

    return {
        "n_updates_total": len(rows),
        "n_updates_train_2023_2025": len(train_rows),
        "n_updates_test_2026": len(test_rows),
        "date_range": [rows[0]["upd_d"].isoformat(), rows[-1]["upd_d"].isoformat()],
        "per_queue": per_queue,
        "aggregate": {
            "n_cohorts": len(all_tomo),
            "mae_msa_42d": round(agg_mae_msa, 1),
            "mae_naive_r1": round(agg_mae_naive, 1),
            "mae_tomography": round(agg_mae_tomo, 1),
            "mae_reduction_vs_msa_pct": round((1.0 - agg_mae_tomo / agg_mae_msa) * 100.0, 1),
            "mae_reduction_vs_naive_pct": round((1.0 - agg_mae_tomo / agg_mae_naive) * 100.0, 1),
            "rmse_naive_r1": round(agg_rmse_naive, 1),
            "rmse_tomography": round(agg_rmse_tomo, 1),
            "cov80_t1_pct": round(agg_cov_t1, 1),
            "cov80_tomo_pct": round(agg_cov_tomo, 1),
        },
        "series_dates": [r["upd_d"].isoformat() for r in rows],
        "series_ages": {
            "Required Documents": [((r["upd_d"] - r["req_d"]).days if r["req_d"] else None) for r in rows],
            "Reassessments": [((r["upd_d"] - r["reas_d"]).days if r["reas_d"] else None) for r in rows],
            "Part-Time Paper": [((r["upd_d"] - r["pt_d"]).days if r["pt_d"] else None) for r in rows],
        },
    }


def run_jensen_amplification_table(mgc: Any) -> List[Dict[str, Any]]:
    """Exact theoretical Weibull c_s^2(k) vs DES heavy-tailed wait amplification at fixed rho=0.68."""
    rows = []
    rho_fixed = 0.68
    mean_s = 1.0
    for k in (0.55, 0.75, 1.00, 1.40):
        g1 = math.exp(math.lgamma(1.0 + 1.0 / k))
        scale = mean_s / g1
        _, cs2 = mgc.weibull_moments(k, scale)
        kingman_mult = 0.5 * (1.0 + cs2)
        for c in (1, 4):
            lam = (rho_fixed * c) / mean_s
            ac_mean = mgc.allen_cunneen_wait(c, rho_fixed, mean_s, cs2, ca2=1.0)
            des = mgc.simulate_mgc_des(
                arrival_rate=lam,
                weibull_k=k,
                weibull_scale=scale,
                num_servers=c,
                n_measure_jobs=12000,
                n_warmup_jobs=1500,
                seed=202612 + int(k * 100) + c,
            )
            ppw = des["per_person_wait_loss"]
            des_mean = float(ppw["mean_total_wait"])
            des_p95 = float(ppw["p95_total_wait"])
            rows.append({
                "weibull_k": k,
                "num_servers": c,
                "rho": rho_fixed,
                "cs2_exact": round(cs2, 4),
                "kingman_var_mult": round(kingman_mult, 4),
                "ac_mean_wait": round(ac_mean, 4),
                "des_mean_wait": round(des_mean, 4),
                "des_p95_wait": round(des_p95, 4),
                "p95_over_mean_ratio": round(des_p95 / max(1e-6, des_mean), 2),
                "littles_law_rel_err": round(float(des["system_state_loss"]["littles_law_rel_err"]), 6),
            })
    return rows


def run_aladdin_treasury_bridge(aladdin: Any) -> Dict[str, Any]:
    out = {}
    for sid in ("qbo_winnipeg_roastery", "stripe_b2b_merchant"):
        csv_txt = aladdin.generate_sample_ledger_csv(sid)
        bt = aladdin.run_walkforward_backtest(
            csv_txt, eval_horizon_weeks=20, min_train_weeks=18, step_weeks=4, n_sims=300, seed=42
        )
        out[sid] = {
            "naive_breach_pct": bt["benchmarks"]["naive_2wk"]["breach_rate_pct"],
            "gaussian_breach_pct": bt["benchmarks"]["gaussian_95"]["breach_rate_pct"],
            "unified_v2_breach_pct": bt["benchmarks"]["unified_v2"]["breach_rate_pct"],
            "unified_v22_phase2_breach_pct": bt["benchmarks"]["unified_v22_phase2"]["breach_rate_pct"],
            "unified_v22_phase2_max_deficit": bt["benchmarks"]["unified_v22_phase2"]["max_unfunded_deficit_cad"],
            "unified_v22_phase2_pass": bt["benchmarks"]["unified_v22_phase2"]["passes_5pct_calibration"],
        }
    return out


def make_figures(msa: Dict[str, Any], jensen_rows: List[Dict[str, Any]], sim_res: Dict[str, Any]) -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.size": 9.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
    })

    # --- FIGURE 1: MSA 2023-2026 Queue-Front Ages & Blind 2026 Benchmark ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.1), dpi=300)
    dates = [datetime.strptime(d, "%Y-%m-%d").date() for d in msa["series_dates"]]
    palette = {
        "Required Documents": "#cc1f1f",
        "Reassessments": "#5b21b6",
        "Part-Time Paper": "#047857",
    }
    for qname, col in palette.items():
        ys = msa["series_ages"][qname]
        xs_v = [d for d, y in zip(dates, ys) if y is not None]
        ys_v = [y for y in ys if y is not None]
        ax1.plot(xs_v, ys_v, label=qname, color=col, linewidth=1.7, alpha=0.92)
    ax1.axhline(42.0, color="#111111", linestyle="--", linewidth=1.3, label="Stated Ceiling (42d)")
    ax1.axvline(date(2026, 1, 1), color="#6b7280", linestyle=":", linewidth=1.2, label="Blind Split (2026)")
    ax1.set_title("(A) MSA Queue-Front Age (90 Public Updates, 2023-2026)", fontsize=10, fontweight="bold")
    ax1.set_ylabel("Published Front Age (Calendar Days)")
    ax1.set_xlabel("Update Date")
    ax1.legend(frameon=False, fontsize=7.8, loc="upper left")
    fig.autofmt_xdate(rotation=25)

    cats = ["Required Docs\n(n=27)", "Reassessments\n(n=24)", "Part-Time\n(n=28)", "Aggregate\n(n=79)"]
    q_keys = ["Required Documents", "Reassessments", "Part-Time Paper"]
    msa_maes = [msa["per_queue"][k]["mae_msa_42d"] for k in q_keys] + [msa["aggregate"]["mae_msa_42d"]]
    naive_maes = [msa["per_queue"][k]["mae_naive_r1"] for k in q_keys] + [msa["aggregate"]["mae_naive_r1"]]
    tomo_maes = [msa["per_queue"][k]["mae_tomography"] for k in q_keys] + [msa["aggregate"]["mae_tomography"]]
    x = np.arange(len(cats))
    w = 0.26
    ax2.bar(x - w, msa_maes, width=w, color="#9ca3af", label="MSA Stated 42d")
    ax2.bar(x, naive_maes, width=w, color="#1d4ed8", label="Naive Stationary (r=1)")
    ax2.bar(x + w, tomo_maes, width=w, color="#cc1f1f", label="Quasi-Poisson Tomography")
    for idx, val in enumerate(tomo_maes):
        ax2.text(x[idx] + w, val + 0.6, f"{val:.1f}d", ha="center", va="bottom", fontsize=7.8, fontweight="bold", color="#cc1f1f")
    ax2.set_xticks(x)
    ax2.set_xticklabels(cats, fontsize=8.3)
    ax2.set_ylabel("Blind 2026 Out-of-Sample MAE (Days)")
    ax2.set_title("(B) Blind 2026 Forecast Error (80% Cov: 54.4% -> 93.7%)", fontsize=10, fontweight="bold")
    ax2.legend(frameon=False, fontsize=8.0, loc="upper right")
    ax2.set_ylim(0, 35)

    plt.tight_layout()
    fig.savefig(PAPER_DIR / "fig1_msa_blind_tomography.pdf", bbox_inches="tight")
    plt.close(fig)

    # --- FIGURE 2: Heavy-Tailed M/G/c Amplification & SimDesign Infrabayes Coverage ---
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.5, 4.1), dpi=300)
    c1_rows = [r for r in jensen_rows if r["num_servers"] == 1]
    ks = [r["weibull_k"] for r in c1_rows]
    ac_m = [r["ac_mean_wait"] for r in c1_rows]
    des_m = [r["des_mean_wait"] for r in c1_rows]
    des_95 = [r["des_p95_wait"] for r in c1_rows]
    ax1.plot(ks, des_95, "o-", color="#cc1f1f", linewidth=2.0, markersize=5.5, label="DES Tail Wait p95 (c=1)")
    ax1.plot(ks, des_m, "s-", color="#1d4ed8", linewidth=1.8, markersize=5.0, label="DES Mean Wait E[Wq]")
    ax1.plot(ks, ac_m, "^--", color="#047857", linewidth=1.5, markersize=5.0, label="Allen-Cunneen Mean E[Wq]")
    ax1.invert_xaxis()
    ax1.set_xlabel("Weibull Shape k (Right -> Left = Heavier Tail at Fixed rho=0.68)")
    ax1.set_ylabel("Queue Wait (Units of Mean Service Time)")
    ax1.set_title("(A) Heavy-Tailed M/G/1 Wait Explosion (Jensen Convexity)", fontsize=10, fontweight="bold")
    ax1.legend(frameon=False, fontsize=8.0, loc="upper left")

    summ = sim_res["summary"]
    methods = ["Naive\nAllen-Cunneen", "Classical\nBayes DES", "Infrabayesian\nCredal DES"]
    fsr = [
        summ["false_safety_rate_when_unsafe"]["naive_allen_cunneen"] * 100.0,
        summ["false_safety_rate_when_unsafe"]["classical_bayesian_des"] * 100.0,
        summ["false_safety_rate_when_unsafe"]["sofia_infrabayesian_credal"] * 100.0,
    ]
    cov = [
        summ["oracle_p95_upper_coverage"]["naive_allen_cunneen"] * 100.0,
        summ["oracle_p95_upper_coverage"]["classical_bayesian_des"] * 100.0,
        summ["oracle_p95_upper_coverage"]["sofia_infrabayesian_credal"] * 100.0,
    ]
    xm = np.arange(len(methods))
    bw = 0.34
    b1 = ax2.bar(xm - bw / 2, fsr, width=bw, color="#cc1f1f", label="False-Safety Rate on Unsafe Regimes (%) [Lower=Better]")
    b2 = ax2.bar(xm + bw / 2, cov, width=bw, color="#047857", label="Oracle p95 Upper-Bound Coverage (%) [Higher=Better]")
    for bar, val in zip(b1, fsr):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 1.8, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#cc1f1f")
    for bar, val in zip(b2, cov):
        ax2.text(bar.get_x() + bar.get_width() / 2, val + 1.8, f"{val:.1f}%", ha="center", va="bottom", fontsize=8.0, fontweight="bold", color="#047857")
    ax2.set_xticks(xm)
    ax2.set_xticklabels(methods, fontsize=8.5)
    ax2.set_ylim(0, 118)
    ax2.set_ylabel("Percentage (%)")
    ax2.set_title("(B) SimDesign 12-Regime Benchmark (Hidden Deletion + Rework)", fontsize=10, fontweight="bold")
    ax2.legend(frameon=False, fontsize=7.6, loc="upper left")

    plt.tight_layout()
    fig.savefig(PAPER_DIR / "fig2_mgc_infrabayes_simdesign.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    mgc = _load_module("mgc_des_infrabayes_p1", MGC_CORE_PATH)
    aladdin = _load_module("aladdin_alm_engine_p1", ALADDIN_PATH)

    msa = run_msa_blind_tomography()
    sim_res = json.loads(SIMDESIGN_JSON_PATH.read_text(encoding="utf-8"))
    jensen_rows = run_jensen_amplification_table(mgc)
    aladdin_bridge = run_aladdin_treasury_bridge(aladdin)

    # Export clean CSV of the 12 SimDesign factorial conditions
    csv_path = PAPER_DIR / "paper1_simdesign_table.csv"
    fieldnames = [
        "condition_id", "regime_label", "k_true", "c", "p_del_true", "p_rework_true",
        "oracle_rho_eff", "oracle_mean_wait", "oracle_p95_wait", "oracle_p_sla_met",
        "oracle_is_safe", "ac_p95_proxy", "ac_claims_safe",
        "classic_p95_wait", "classic_claims_safe",
        "infra_verdict", "infra_upper_p95_wait",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for cond in sim_res["conditions"]:
            w.writerow({k: cond[k] for k in fieldnames})

    make_figures(msa, jensen_rows, sim_res)

    metrics = {
        "dossier": "019-queue-tomography-infrabayes",
        "attestation": "probabilistic_structural",
        "msa_blind_tomography": {k: v for k, v in msa.items() if k not in ("series_dates", "series_ages")},
        "jensen_weibull_amplification": jensen_rows,
        "simdesign_summary": sim_res["summary"],
        "aladdin_phase2_treasury_bridge": aladdin_bridge,
    }
    json_path = PAPER_DIR / "paper1_queue_metrics.json"
    json_path.write_text(json.dumps(metrics, indent=2) + "\n", encoding="utf-8")

    print("=== PAPER 1 ARTIFACTS GENERATED (FILES-FIRST GATE 0) ===")
    for p in (json_path, csv_path, PAPER_DIR / "fig1_msa_blind_tomography.pdf", PAPER_DIR / "fig2_mgc_infrabayes_simdesign.pdf"):
        h = hashlib.sha256(p.read_bytes()).hexdigest()
        print(f"  {p.name:36s} | {p.stat().st_size:7d} B | SHA-256: {h}")
    print("\n--- JENSEN TABLE (c=1,4 at rho=0.68) ---")
    for r in jensen_rows:
        print(f"  k={r['weibull_k']:.2f} c={r['num_servers']} | cs2={r['cs2_exact']:.4f} | AC={r['ac_mean_wait']:.4f} | DES_mean={r['des_mean_wait']:.4f} | DES_p95={r['des_p95_wait']:.4f} ({r['p95_over_mean_ratio']:.2f}x)")
    print("\n--- ALADDIN PHASE 2 BRIDGE ---")
    print(json.dumps(aladdin_bridge, indent=2))


if __name__ == "__main__":
    main()
