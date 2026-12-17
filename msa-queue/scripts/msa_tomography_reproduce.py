#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (A Technique / Sweetbrier)
"""
Reproduce the Manitoba Student Aid (2023-2026) Blind Out-of-Sample
Quasi-Poisson Queue-Front Tomography Benchmark from local public data.

Usage:
    python scripts/msa_tomography_reproduce.py

Dependencies: Python 3.9+ and numpy only. Zero network calls. Zero PII.
"""
import json
import math
import statistics
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "msa_2023_2026_clean.json"


def dparse(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def build_monotone_slices(rows, fkey):
    valid = [r for r in rows if r[fkey] is not None]
    slices = []
    if len(valid) < 2:
        return slices
    anchor = valid[0]
    for cur in valid[1:]:
        df = (cur[fkey] - anchor[fkey]).days
        dt = (cur["upd_d"] - anchor["upd_d"]).days
        if dt <= 0 or df < 0:
            continue
        if df == 0:
            continue  # exact stall-merging: calendar days accumulate into next jump
        slices.append({"t_a": anchor["upd_d"], "t_b": cur["upd_d"], "f_a": anchor[fkey], "f_b": cur[fkey], "dt": float(dt), "df": float(df)})
        anchor = cur
    return slices


def fourier_basis_doy(doy_arr, n_harmonics=3):
    cols = [np.ones_like(doy_arr, dtype=float)]
    for m in range(1, n_harmonics + 1):
        ang = 2.0 * math.pi * m * doy_arr / 365.25
        cols.append(np.cos(ang))
        cols.append(np.sin(ang))
    return np.column_stack(cols)


def slice_doy_grid(f_a, f_b):
    n = (f_b - f_a).days
    if n <= 0:
        return np.array([], dtype=float)
    return np.array([float((f_a + timedelta(days=i)).timetuple().tm_yday - 1) for i in range(n)], dtype=float)


def fit_quasi_poisson(train_slices, n_harmonics=3, prior_tau=1.25):
    p = 1 + 2 * n_harmonics
    B_list, dt_arr = [], []
    for sl in train_slices:
        doys = slice_doy_grid(sl["f_a"], sl["f_b"])
        if len(doys):
            B_list.append(fourier_basis_doy(doys, n_harmonics))
            dt_arr.append(sl["dt"])
    dt_arr = np.array(dt_arr, dtype=float)

    prior_var = np.zeros(p)
    prior_var[0] = 16.0
    for m in range(1, n_harmonics + 1):
        prior_var[2 * m - 1] = prior_var[2 * m] = (prior_tau / float(m)) ** 2
    P0 = np.diag(1.0 / prior_var)

    theta = np.zeros(p)
    phi = 8.0

    def eval_obj(th, phi_v):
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
    return {"theta": theta, "Sigma": Sigma, "phi": phi, "n_harmonics": n_harmonics, "time_cons": float(np.sum(I_vals) / np.sum(dt_arr))}


def predict_wait(model, f_start, t_submit, n_draws=2500, seed=42):
    doys = slice_doy_grid(f_start, t_submit)
    if len(doys) == 0:
        return 0.0, 0.0, 0.0, 0.0
    B = fourier_basis_doy(doys, model["n_harmonics"])
    rng = np.random.default_rng(seed)
    th = rng.multivariate_normal(model["theta"], model["Sigma"], size=n_draws)
    I = np.sum(np.exp(np.clip(th @ B.T, -5.0, 5.0)), axis=1)
    mu = I * np.exp(rng.normal(0.0, 0.15, size=n_draws))
    shapes = np.maximum(0.8, mu / model["phi"])
    W = rng.gamma(shape=shapes, scale=mu / shapes)
    return float(np.median(W)), float(np.quantile(W, 0.10)), float(np.quantile(W, 0.90)), float(np.mean(W > 42.0))


def realized_wait(rows, idx, fkey):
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


def main():
    raw = json.loads(DATA_PATH.read_text(encoding="utf-8"))["records"]
    rows = []
    for r in raw:
        rows.append({**r, "upd_d": dparse(r["updated"]), "req_d": dparse(r["req"]), "reas_d": dparse(r["reas"]), "pt_d": dparse(r["pt"])})
    train = [r for r in rows if r["upd_d"] < date(2026, 1, 1)]
    print(f"Loaded {len(rows)} MSA updates ({rows[0]['updated']} -> {rows[-1]['updated']}) | TRAIN 2023-2025: {len(train)} updates")

    all_e = []
    for qname, fkey, akey in [("Required Documents", "req_d", "req_age"), ("Reassessments", "reas_d", "reas_age"), ("Part-Time Paper", "pt_d", "pt_age")]:
        m = fit_quasi_poisson(build_monotone_slices(train, fkey))
        ev = []
        for idx, r0 in enumerate(rows):
            if r0["upd_d"] < date(2026, 1, 1) or r0[fkey] is None:
                continue
            real = realized_wait(rows, idx, fkey)
            if real is None:
                continue
            med, lo80, hi80, _ = predict_wait(m, r0[fkey], r0["upd_d"], seed=100 + idx)
            naive = float(r0[akey])
            t1_ok = (naive * math.exp(-1.2816 * 0.30) <= real <= naive * math.exp(+1.2816 * 0.30))
            ev.append((real, naive, med, lo80 <= real <= hi80, t1_ok))
            all_e.append((real, naive, med, lo80 <= real <= hi80, t1_ok))
        print(f"{qname:<20} (n={len(ev):>2}) | phi={m['phi']:5.2f}d | time_cons={m['time_cons']:.3f} | MAE MSA={statistics.mean(abs(42-x[0]) for x in ev):4.1f}d Naive={statistics.mean(abs(x[1]-x[0]) for x in ev):4.1f}d Tomo={statistics.mean(abs(x[2]-x[0]) for x in ev):4.1f}d | 80%Cov T1={100*sum(x[4] for x in ev)/len(ev):3.0f}% Tomo={100*sum(x[3] for x in ev)/len(ev):3.0f}%")
    print(f"AGGREGATE            (n={len(all_e):>2}) | MAE MSA={statistics.mean(abs(42-x[0]) for x in all_e):4.1f}d Naive={statistics.mean(abs(x[1]-x[0]) for x in all_e):4.1f}d Tomo={statistics.mean(abs(x[2]-x[0]) for x in all_e):4.1f}d | RMSE Naive={math.sqrt(statistics.mean((x[1]-x[0])**2 for x in all_e)):4.1f}d Tomo={math.sqrt(statistics.mean((x[2]-x[0])**2 for x in all_e)):4.1f}d | 80%Cov T1={100*sum(x[4] for x in all_e)/len(all_e):4.1f}% Tomo={100*sum(x[3] for x in all_e)/len(all_e):4.1f}%")


if __name__ == "__main__":
    main()
