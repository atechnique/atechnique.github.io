#!/usr/bin/env python3
r"""
Econometric Conflict Wargame v2 (2027-2041, N = 10,000 Monte Carlo Trajectories)
Includes Disaggregated Regional Corridor Sub-Models:
  1) All 40 Sub-Saharan African Economies (Continental Aggregate)
  2) Spotlight: The Gambia (High Diaspora Remittance ~24.5% GDP + Youth Service/BPO Squeeze; Low Minerals)
  3) Critical Compute-Mineral Corridor (10 States: DRC, Zambia, Guinea, Mali, Burkina Faso, Niger,
     Zimbabwe, Mozambique, Madagascar, Sierra Leone — Double Dal Bo & Dal Bo Blade!)
  4) High-Remittance & BPO Coast (8 States: The Gambia, Senegal, Nigeria, Ghana, Kenya, Rwanda,
     Cote d'Ivoire, Benin — Steepest Tradable Wage & Remittance Compression)
  5) Diversified / Agrarian Interior & Southern SSA (22 Remaining States)

Attestation: probabilistic_structural (Sweetbrier Nodes 0 / 1 / 2)
"""
import csv
import json
import os
import numpy as np

OUT_DIR = os.path.dirname(os.path.abspath(__file__))

YEARS = list(range(2027, 2042))
T_STEPS = len(YEARS)
N_SIM = 10000

CORRIDOR_SPECS = {
    "all_ssa_40": {
        "label": "All 40 SSA Countries (Continental Panel)",
        "n_countries": 40,
        "p0_conflict": 0.22,
        "base_battalion_musd": 4.80,
        "wage_remit_mult": 1.00,
        "mineral_rapacity_mult": 1.00,
        "aui_protrade_lift": 0.28,
        "treasury_rent_mult": 1.00,
    },
    "the_gambia_spotlight": {
        "label": "Spotlight: The Gambia (Remittances ~24.5% GDP, Brikama/Farato Youth Economy)",
        "n_countries": 1,
        "p0_conflict": 0.06,
        "base_battalion_musd": 4.35,
        "wage_remit_mult": 1.38,       # Top-3 African remittance dependency (~24.5% GDP) + English BPO exposure
        "mineral_rapacity_mult": 0.12, # Minimal point-source compute minerals
        "aui_protrade_lift": 0.38,     # High upside from hooking local co-ops/schools/clinics to booked AuI
        "treasury_rent_mult": 0.75,
    },
    "mineral_corridor_10": {
        "label": "Compute-Mineral Corridor (10 States: DRC, Zambia, Guinea, Sahel, Mozambique...)",
        "n_countries": 10,
        "p0_conflict": 0.34,
        "base_battalion_musd": 4.45,
        "wage_remit_mult": 1.05,
        "mineral_rapacity_mult": 2.15, # Cobalt, copper, coltan, lithium, bauxite boom for M2M datacenters/grids
        "aui_protrade_lift": 0.25,
        "treasury_rent_mult": 1.35,    # Enclave mineral concession cashflow accelerates § 81-303(c) crossover
    },
    "remittance_bpo_coast_8": {
        "label": "High-Remittance & BPO Coast (8 States: The Gambia, Senegal, Nigeria, Ghana, Kenya...)",
        "n_countries": 8,
        "p0_conflict": 0.18,
        "base_battalion_musd": 4.75,
        "wage_remit_mult": 1.28,
        "mineral_rapacity_mult": 0.38,
        "aui_protrade_lift": 0.35,
        "treasury_rent_mult": 0.90,
    },
    "diversified_interior_22": {
        "label": "Diversified / Agrarian Interior & Southern SSA (22 Remaining States)",
        "n_countries": 22,
        "p0_conflict": 0.18,
        "base_battalion_musd": 4.95,
        "wage_remit_mult": 0.85,
        "mineral_rapacity_mult": 0.68,
        "aui_protrade_lift": 0.26,
        "treasury_rent_mult": 0.90,
    },
}


def logistic(x):
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    return np.log(p / (1.0 - p))


def simulate_corridor(spec: dict, draws: dict) -> dict:
    n_c = spec["n_countries"]
    p0 = spec["p0_conflict"]
    base_logit = logit(p0)
    base_war = spec["base_battalion_musd"]
    labor_share = 0.58
    w_mult = spec["wage_remit_mult"]
    m_mult = spec["mineral_rapacity_mult"]
    aui_lift = spec["aui_protrade_lift"]
    tr_mult = spec["treasury_rent_mult"]

    s_max = draws["s_max"]
    k_diff = draws["k_diff"]
    t_mid = draws["t_mid"]
    elast_wage = draws["elast_wage"]
    tech_def = draws["tech_def"]
    beta_opp = draws["beta_opp"]
    beta_rap = draws["beta_rap"]
    beta_trd = draws["beta_trd"]
    aic_seed = draws["aic_seed"]
    aic_grow = draws["aic_grow"]

    worlds = ("status_quo", "delaware_ch81_aic", "sweetbrier_protrade_aui")
    out = {
        w: {
            "m2m_gdp": np.zeros((N_SIM, T_STEPS)),
            "human_wage": np.zeros((N_SIM, T_STEPS)),
            "war_cost": np.zeros((N_SIM, T_STEPS)),
            "conflict_prob": np.zeros((N_SIM, T_STEPS)),
            "expected_conflicts": np.zeros((N_SIM, T_STEPS)),
            "coercive_mult": np.zeros((N_SIM, T_STEPS)),
        }
        for w in worlds
    }

    for t_idx in range(T_STEPS):
        t = float(t_idx)

        # World 0: Status Quo
        w_sq = (1.012 ** t) * np.ones(N_SIM)
        c_sq = base_war * (labor_share * (w_sq ** 0.85) + (1.0 - labor_share) * (0.99 ** t))
        p_sq = logistic(base_logit - 0.35 * (w_sq - 1.0))
        out["status_quo"]["m2m_gdp"][:, t_idx] = 100.0 * (1.06 ** t)
        out["status_quo"]["human_wage"][:, t_idx] = 100.0 * w_sq
        out["status_quo"]["war_cost"][:, t_idx] = c_sq
        out["status_quo"]["conflict_prob"][:, t_idx] = p_sq
        out["status_quo"]["expected_conflicts"][:, t_idx] = n_c * p_sq

        # World 1: Delaware Ch. 81 AIC Proliferation
        s_t = np.clip(
            s_max / (1.0 + np.exp(-k_diff * (t - t_mid))) - (s_max / (1.0 + np.exp(k_diff * t_mid))),
            0.0, 0.85
        )
        m2m_aic = 100.0 * ((1.06 ** t) + 6.8 * (s_t ** 1.35) * np.exp(0.11 * t))
        w_aic = np.clip((1.012 ** t) * (1.0 - w_mult * elast_wage * s_t), 0.38, 2.0)
        c_aic = base_war * (
            labor_share * (w_aic ** 0.90) + (1.0 - labor_share) * np.exp(-tech_def * t)
        )
        wage_drop = np.maximum(0.0, 1.0 - (w_aic / w_sq))
        mineral_surge = 0.85 * m_mult * s_t
        trade_erosion = s_t

        p_aic = logistic(
            base_logit
            + beta_opp * wage_drop
            + beta_rap * mineral_surge
            + beta_trd * trade_erosion
        )
        treasury_t = (aic_seed * tr_mult) * np.exp(aic_grow * t * (0.45 + 0.85 * s_t))
        mult_t = treasury_t / c_aic

        out["delaware_ch81_aic"]["m2m_gdp"][:, t_idx] = m2m_aic
        out["delaware_ch81_aic"]["human_wage"][:, t_idx] = 100.0 * w_aic
        out["delaware_ch81_aic"]["war_cost"][:, t_idx] = c_aic
        out["delaware_ch81_aic"]["conflict_prob"][:, t_idx] = p_aic
        out["delaware_ch81_aic"]["expected_conflicts"][:, t_idx] = n_c * p_aic
        out["delaware_ch81_aic"]["coercive_mult"][:, t_idx] = mult_t

        # World 2: Sweetbrier Counterfactual (Block Ch. 81 + Booked Pro-Trade AuI)
        aui_ad = 0.55 / (1.0 + np.exp(-0.50 * (t - 4.0)))
        w_aui = (1.012 ** t) * (1.0 + aui_lift * aui_ad)
        c_aui = base_war * (labor_share * (w_aui ** 0.90) + (1.0 - labor_share) * (0.995 ** t))
        p_aui = logistic(base_logit - 0.95 * (w_aui - 1.0) - 0.25 * aui_ad)

        out["sweetbrier_protrade_aui"]["m2m_gdp"][:, t_idx] = 100.0 * (1.085 ** t)
        out["sweetbrier_protrade_aui"]["human_wage"][:, t_idx] = 100.0 * w_aui
        out["sweetbrier_protrade_aui"]["war_cost"][:, t_idx] = c_aui
        out["sweetbrier_protrade_aui"]["conflict_prob"][:, t_idx] = p_aui
        out["sweetbrier_protrade_aui"]["expected_conflicts"][:, t_idx] = n_c * p_aui

    # Summarize corridor metrics
    mult_mat = out["delaware_ch81_aic"]["coercive_mult"]
    cross_yrs = [YEARS[int(np.where(mult_mat[i] >= 20.0)[0][0])] for i in range(N_SIM) if np.any(mult_mat[i] >= 20.0)]

    cum_sq = out["status_quo"]["expected_conflicts"].sum(axis=1)
    cum_aic = out["delaware_ch81_aic"]["expected_conflicts"].sum(axis=1)
    cum_aui = out["sweetbrier_protrade_aui"]["expected_conflicts"].sum(axis=1)
    excess_cy = cum_aic - cum_sq
    saved_cy = cum_aic - cum_aui

    sq_war_2041 = float(np.median(out["status_quo"]["war_cost"][:, -1]))
    aic_war_2041 = float(np.median(out["delaware_ch81_aic"]["war_cost"][:, -1]))
    sq_wage_2041 = float(np.median(out["status_quo"]["human_wage"][:, -1]))
    aic_wage_2041 = float(np.median(out["delaware_ch81_aic"]["human_wage"][:, -1]))
    aui_wage_2041 = float(np.median(out["sweetbrier_protrade_aui"]["human_wage"][:, -1]))

    summary = {
        "label": spec["label"],
        "n_countries": n_c,
        "p0_conflict_2027": p0,
        "conflict_prob_2041_sq_median": round(float(np.median(out["status_quo"]["conflict_prob"][:, -1])), 4),
        "conflict_prob_2041_ch81_median": round(float(np.median(out["delaware_ch81_aic"]["conflict_prob"][:, -1])), 4),
        "conflict_prob_2041_aui_median": round(float(np.median(out["sweetbrier_protrade_aui"]["conflict_prob"][:, -1])), 4),
        "wage_index_2041_sq": round(sq_wage_2041, 1),
        "wage_index_2041_ch81": round(aic_wage_2041, 1),
        "wage_index_2041_aui": round(aui_wage_2041, 1),
        "wage_pct_change_ch81_vs_sq": round(100.0 * (aic_wage_2041 / sq_wage_2041 - 1.0), 1),
        "battalion_cost_2027_musd": base_war,
        "battalion_cost_2041_sq_musd": round(sq_war_2041, 2),
        "battalion_cost_2041_ch81_musd": round(aic_war_2041, 2),
        "battalion_cost_pct_drop_vs_sq": round(100.0 * (1.0 - aic_war_2041 / sq_war_2041), 1),
        "excess_15yr_conflict_country_years_median": round(float(np.median(excess_cy)), 2),
        "excess_15yr_conflict_country_years_90ci": [
            round(float(np.percentile(excess_cy, 5)), 2),
            round(float(np.percentile(excess_cy, 95)), 2),
        ],
        "prevented_15yr_conflict_country_years_aui_vs_ch81": round(float(np.median(saved_cy)), 2),
        "coercive_crossover_year_median": int(np.median(cross_yrs)) if cross_yrs else None,
        "coercive_crossover_share_by_2041": round(len(cross_yrs) / N_SIM, 4),
        "coercive_multiple_2041_median": round(float(np.median(mult_mat[:, -1])), 1),
    }
    return {"raw": out, "summary": summary}


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    rng = np.random.default_rng(20261130)

    draws = {
        "s_max": rng.uniform(0.38, 0.68, size=N_SIM),
        "k_diff": rng.uniform(0.42, 0.68, size=N_SIM),
        "t_mid": rng.uniform(4.5, 7.5, size=N_SIM),
        "elast_wage": rng.uniform(0.32, 0.58, size=N_SIM),
        "tech_def": rng.uniform(0.015, 0.035, size=N_SIM),
        "beta_opp": np.clip(rng.normal(loc=1.85, scale=0.45, size=N_SIM), 0.65, 3.10),
        "beta_rap": rng.uniform(0.22, 0.52, size=N_SIM),
        "beta_trd": rng.uniform(0.18, 0.48, size=N_SIM),
        "aic_seed": rng.uniform(1.5, 4.0, size=N_SIM),
        "aic_grow": rng.uniform(0.28, 0.46, size=N_SIM),
    }

    corridor_results = {}
    csv_rows = []
    for key, spec in CORRIDOR_SPECS.items():
        res_k = simulate_corridor(spec, draws)
        corridor_results[key] = res_k["summary"]
        for t_idx, yr in enumerate(YEARS):
            for w in ("status_quo", "delaware_ch81_aic", "sweetbrier_protrade_aui"):
                rw = res_k["raw"][w]
                csv_rows.append({
                    "corridor": key,
                    "year": yr,
                    "world": w,
                    "m2m_gdp_median": round(float(np.median(rw["m2m_gdp"][:, t_idx])), 2),
                    "human_wage_median": round(float(np.median(rw["human_wage"][:, t_idx])), 2),
                    "battalion_cost_musd_median": round(float(np.median(rw["war_cost"][:, t_idx])), 3),
                    "conflict_prob_median": round(float(np.median(rw["conflict_prob"][:, t_idx])), 4),
                    "expected_conflicts_median": round(float(np.median(rw["expected_conflicts"][:, t_idx])), 3),
                    "coercive_multiple_median": round(float(np.median(rw["coercive_mult"][:, t_idx])), 2),
                })

    csv_path = os.path.join(OUT_DIR, "wargame_trajectories_2027_2041.csv")
    with open(csv_path, "w", newline="", encoding="utf-8") as cf:
        writer = csv.DictWriter(cf, fieldnames=list(csv_rows[0].keys()))
        writer.writeheader()
        writer.writerows(csv_rows)

    out_json = {
        "attestation": "probabilistic_structural",
        "monte_carlo_runs": N_SIM,
        "horizon": "2027-2041 (15 years)",
        "corridors": corridor_results,
    }
    json_path = os.path.join(OUT_DIR, "wargame_summary.json")
    with open(json_path, "w", encoding="utf-8") as jf:
        json.dump(out_json, jf, indent=2)

    print("CORRIDOR_WARGAME_OK")
    print(json.dumps(out_json, indent=2))


if __name__ == "__main__":
    main()
