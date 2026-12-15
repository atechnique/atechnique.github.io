#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Uganda Coffee Mill & Orphanage Sanctuary Engine (`uganda_coffee_mill_engine.py`)
Attestation: probabilistic_structural | 100% Zero-Dependency Offline Python 3

Implements three operational safeguards for Ugandan smallholder coffee mills
(Robusta Kiboko -> FAQ & Arabica Parchment -> Clean Green) funding an orphanage:

1. Belnap 4-State EUDR Lot & UCDA Moisture Gate (EU Reg. 2023/1115, Dec 30, 2026):
   - Validates Uganda geographic bounds (lat in [-1.55, 4.30], lon in [29.50, 35.10]),
     rejecting 'Null Island' (0, 0) or out-of-country pins.
   - Enforces EUDR Art. 9(1)(d) 4.0-hectare threshold (>4.0 ha requires polygon).
   - Enforces UCDA moisture ceilings (<=13.0% Robusta Kiboko; <=12.5% Arabica Parchment).
   - Segregates EUDR-clean TRUE sacks from UNKNOWN (0), CONTRADICTORY (⊤), and FALSE (F)
     so unverified sacks never contaminate an EU export container.

2. Dry-Matter Moisture Mass Balance & Page's Tabular Lower-Sided CUSUM Outturn Radar:
   - Exact water overpayment shrinkage: max(0, 1 - (1 - w_in) / (1 - w_std)).
   - Sequential CUSUM C_t^- = max(0, C_{t-1}^- + (mu_0 - 0.5*sigma) - y_t) catching
     wet-cherry adulteration or worn huller screens on the exact shift they start.

3. Orphanage Food & School-Term Sanctuary Reserve Solver B* (UGX & USD):
   - 1,000-world Mulberry32(42) 26-week Monte Carlo modeling weekly orphanage care,
     Uganda school-term fee lump sums, exporter payment lags, diesel shocks, and
     Weibull(k < 1) huller/generator repairs.
   - Solves in 1 closed-form pass for ring-fenced Orphanage Reserve B* (<=5% shortfall)
     and Maximum Safe Cherry-Buying Working Capital (max(0, Total_Cash - B*)).

Run:
    python3 uganda_coffee_mill_engine.py
    python3 uganda_coffee_mill_engine.py --json
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from typing import Any, Dict, List, Optional, Sequence

UGANDA_LAT_MIN, UGANDA_LAT_MAX = -1.55, 4.30
UGANDA_LON_MIN, UGANDA_LON_MAX = 29.50, 35.10

COFFEE_SPECS: Dict[str, Dict[str, float]] = {
    "robusta_kiboko": {
        "max_moisture_pct": 13.0,
        "std_moisture_pct": 12.0,
        "expected_outturn_pct": 53.0,
        "outturn_sigma_pct": 2.0,
    },
    "arabica_parchment": {
        "max_moisture_pct": 12.5,
        "std_moisture_pct": 11.5,
        "expected_outturn_pct": 79.0,
        "outturn_sigma_pct": 1.8,
    },
    "arabica_drugar": {
        "max_moisture_pct": 13.0,
        "std_moisture_pct": 12.5,
        "expected_outturn_pct": 52.0,
        "outturn_sigma_pct": 2.0,
    },
}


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


def classify_sack_eudr_belnap(
    sack: Dict[str, Any],
    coffee_mode: str = "robusta_kiboko",
    seen_receipt_ids: Optional[set] = None,
) -> Dict[str, Any]:
    """Classify an incoming smallholder coffee sack into Belnap {TRUE, FALSE, UNKNOWN, CONTRADICTORY}."""
    if coffee_mode not in COFFEE_SPECS:
        raise ValueError(f"Unknown coffee_mode {coffee_mode!r}")
    spec = COFFEE_SPECS[coffee_mode]

    rid = str(sack.get("receipt_id", "")).strip()
    farmer_code = str(sack.get("farmer_code", "")).strip()
    weight_kg = float(sack.get("weight_kg", 0.0))
    if weight_kg <= 0.0 or not math.isfinite(weight_kg):
        raise ValueError("weight_kg must be a positive finite number.")

    plot_ha = sack.get("plot_ha")
    lat = sack.get("lat")
    lon = sack.get("lon")
    moisture = sack.get("moisture_pct")
    has_polygon = bool(sack.get("has_polygon", False))
    deforestation_free_2020 = sack.get("deforestation_free_2020")

    # 1. Check CONTRADICTORY (⊤) conflicts first (duplicate tag, out-of-Uganda GPS, >4ha w/o polygon)
    if seen_receipt_ids is not None and rid and rid in seen_receipt_ids:
        return {
            "receipt_id": rid,
            "belnap": "CONTRADICTORY",
            "reason": f"Duplicate receipt ID '{rid}' already logged—quarantined against double-counting.",
            "export_eligible": False,
        }

    if (lat is not None and not math.isfinite(float(lat))) or (
        lon is not None and not math.isfinite(float(lon))
    ):
        return {
            "receipt_id": rid,
            "belnap": "CONTRADICTORY",
            "reason": "Corrupted/non-finite GPS coordinate—quarantined.",
            "export_eligible": False,
        }

    if lat is not None and lon is not None:
        lat_f, lon_f = float(lat), float(lon)
        if not (UGANDA_LAT_MIN <= lat_f <= UGANDA_LAT_MAX and UGANDA_LON_MIN <= lon_f <= UGANDA_LON_MAX):
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": f"GPS ({lat_f:.4f}, {lon_f:.4f}) lies outside Uganda bounds—quarantined.",
                "export_eligible": False,
            }

    if plot_ha is not None:
        ha_f = float(plot_ha)
        if not math.isfinite(ha_f) or ha_f < 0.0:
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": "Invalid or negative plot area (ha)—quarantined.",
                "export_eligible": False,
            }
        if ha_f > 4.0 and not has_polygon:
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": f"Plot is {ha_f:.1f} ha (>4.0 ha EUDR limit) but lacks polygon boundary.",
                "export_eligible": False,
            }

    if moisture is not None:
        m_f = float(moisture)
        if not math.isfinite(m_f) or m_f <= 0.0 or m_f >= 80.0:
            return {
                "receipt_id": rid,
                "belnap": "CONTRADICTORY",
                "reason": "Impossible or corrupted moisture meter reading—re-test sack.",
                "export_eligible": False,
            }

    # 2. Check FALSE (F) physical/legal rejection (moisture above UCDA limit or post-2020 deforestation)
    if deforestation_free_2020 is False:
        return {
            "receipt_id": rid,
            "belnap": "FALSE",
            "reason": "Flagged post-Dec 31, 2020 land conversion—ineligible for EU EUDR export.",
            "export_eligible": False,
        }

    if moisture is not None and float(moisture) > spec["max_moisture_pct"]:
        return {
            "receipt_id": rid,
            "belnap": "FALSE",
            "reason": (
                f"Moisture {float(moisture):.1f}% exceeds UCDA {spec['max_moisture_pct']:.1f}% max—"
                "route to raised drying tarpaulins before hulling."
            ),
            "export_eligible": False,
        }

    # 3. Check UNKNOWN (0) missing verification inputs (never guess!)
    missing: List[str] = []
    if not farmer_code:
        missing.append("farmer ID")
    if lat is None or lon is None:
        missing.append("plot GPS pin")
    if moisture is None:
        missing.append("moisture meter reading")
    if plot_ha is None or float(plot_ha) <= 0.0:
        missing.append("plot size (ha)")
    if deforestation_free_2020 is None:
        missing.append("pre-2020 land attestation")

    if missing:
        return {
            "receipt_id": rid,
            "belnap": "UNKNOWN",
            "reason": "Hold in quarantine—missing: " + ", ".join(missing) + ".",
            "export_eligible": False,
        }

    if seen_receipt_ids is not None and rid:
        seen_receipt_ids.add(rid)

    return {
        "receipt_id": rid,
        "belnap": "TRUE",
        "reason": (
            f"EUDR-clean & UCDA-dry ({float(moisture):.1f}% <= {spec['max_moisture_pct']:.1f}%, "
            f"{float(plot_ha):.2f} ha, GPS verified in Uganda)."
        ),
        "export_eligible": True,
    }


def audit_intake_lot(sacks: Sequence[Dict[str, Any]], coffee_mode: str = "robusta_kiboko") -> Dict[str, Any]:
    """Audit a list of incoming sacks and generate a SHA-256 sealed clean EUDR export sub-lot."""
    seen: set = set()
    evaluated: List[Dict[str, Any]] = []
    clean_kg = hold_kg = redry_kg = conflict_kg = 0.0
    clean_records: List[Dict[str, Any]] = []

    for s in sacks:
        verdict = classify_sack_eudr_belnap(s, coffee_mode=coffee_mode, seen_receipt_ids=seen)
        w = float(s["weight_kg"])
        row = dict(s)
        row.update(verdict)
        evaluated.append(row)

        b = verdict["belnap"]
        if b == "TRUE":
            clean_kg += w
            clean_records.append(
                {
                    "receipt_id": s.get("receipt_id"),
                    "farmer_code": s.get("farmer_code"),
                    "weight_kg": round(w, 2),
                    "moisture_pct": round(float(s["moisture_pct"]), 2),
                    "plot_ha": round(float(s["plot_ha"]), 3),
                    "lat": round(float(s["lat"]), 6),
                    "lon": round(float(s["lon"]), 6),
                    "has_polygon": bool(s.get("has_polygon", False)),
                }
            )
        elif b == "UNKNOWN":
            hold_kg += w
        elif b == "FALSE":
            redry_kg += w
        else:
            conflict_kg += w

    canonical_json = json.dumps(clean_records, sort_keys=True, separators=(",", ":"))
    batch_sha256 = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    return {
        "coffee_mode": coffee_mode,
        "clean_export_ready_kg": round(clean_kg, 2),
        "clean_jute_bags_60kg": round(clean_kg / 60.0, 2),
        "unknown_hold_kg": round(hold_kg, 2),
        "false_redry_kg": round(redry_kg, 2),
        "contradictory_quarantine_kg": round(conflict_kg, 2),
        "clean_batch_sha256": batch_sha256,
        "clean_sack_count": len(clean_records),
        "evaluated_sacks": evaluated,
    }


def audit_hulling_outturn_cusum(
    batches: Sequence[Dict[str, Any]],
    coffee_mode: str = "robusta_kiboko",
) -> Dict[str, Any]:
    """
    Run dry-matter moisture mass-balance and Page's lower-sided Tabular CUSUM
    across hulling shifts (input_kg, moisture_pct, clean_output_kg).
    """
    if coffee_mode not in COFFEE_SPECS:
        raise ValueError(f"Unknown coffee_mode {coffee_mode!r}")
    if len(batches) == 0:
        raise ValueError("batches must be non-empty.")

    spec = COFFEE_SPECS[coffee_mode]
    mu0 = spec["expected_outturn_pct"]
    sigma = spec["outturn_sigma_pct"]
    w_std = spec["std_moisture_pct"] / 100.0
    slack_k = 0.5 * sigma
    thresh_h = 4.0 * sigma

    cusum_neg = 0.0
    alarm_batch: Optional[str] = None
    rows: List[Dict[str, Any]] = []

    for b in batches:
        in_kg = float(b["input_kg"])
        out_kg = float(b["clean_output_kg"])
        moist_pct = float(b["moisture_pct"])
        if in_kg <= 0.0 or out_kg < 0.0 or out_kg > in_kg or not (0.0 < moist_pct < 60.0):
            raise ValueError(f"Invalid hulling batch values: {b!r}")

        outturn_pct = (out_kg / in_kg) * 100.0
        w_in = moist_pct / 100.0
        water_overpay_pct = max(0.0, (1.0 - (1.0 - w_in) / (1.0 - w_std)) * 100.0)
        water_overpay_kg = in_kg * (water_overpay_pct / 100.0)

        cusum_neg = max(0.0, cusum_neg + (mu0 - slack_k) - outturn_pct)
        is_alarm = cusum_neg > thresh_h
        if is_alarm and alarm_batch is None:
            alarm_batch = str(b.get("batch_id", f"run_{len(rows)+1}"))

        rows.append(
            {
                "batch_id": str(b.get("batch_id", f"run_{len(rows)+1}")),
                "outturn_pct": round(outturn_pct, 2),
                "water_overpay_pct": round(water_overpay_pct, 2),
                "water_overpay_kg": round(water_overpay_kg, 2),
                "cusum_neg": round(cusum_neg, 3),
                "alarm": is_alarm,
            }
        )

    return {
        "coffee_mode": coffee_mode,
        "target_outturn_pct": mu0,
        "cusum_threshold_h": round(thresh_h, 2),
        "yield_bleed_alarm_triggered": alarm_batch is not None,
        "first_alarm_batch": alarm_batch,
        "batches": rows,
    }


def solve_orphanage_sanctuary_buffer(
    total_cash_ugx: float = 28_000_000.0,
    weekly_orphanage_care_ugx: float = 1_450_000.0,
    term_school_fees_ugx: float = 4_800_000.0,
    term_due_week: int = 6,
    weekly_mill_net_margin_ugx: float = 1_850_000.0,
    exporter_delay_prob: float = 0.12,
    diesel_shock_pct: float = 0.20,
    huller_repair_scale_ugx: float = 1_600_000.0,
    ugx_per_usd: float = 3700.0,
    n_sims: int = 1000,
    seed: int = 42,
) -> Dict[str, Any]:
    """
    Solve in 1 closed-form Mulberry32 Monte Carlo pass for the ring-fenced Orphanage
    Sanctuary Reserve B* (<=5.0% 26-week shortfall probability) and Maximum Safe
    Cherry-Buying Float = max(0, total_cash_ugx - B*).
    """
    if total_cash_ugx < 0.0 or weekly_orphanage_care_ugx <= 0.0 or ugx_per_usd <= 0.0 or n_sims < 50:
        raise ValueError("Invalid positive scale parameters.")

    H = 26
    rng = Mulberry32(seed)
    req_buffers: List[float] = []
    min_bals: List[float] = []

    for _ in range(n_sims):
        delayed_payouts = [0.0] * (H + 4)
        cash = total_cash_ugx
        min_c = cash
        cum = 0.0
        min_cum = 0.0

        for wk in range(1, H + 1):
            # Non-negotiable orphanage food/medical/staff + scheduled school-term fee spike
            orphanage_need = weekly_orphanage_care_ugx + (term_school_fees_ugx if wk == term_due_week else 0.0)
            diesel_drag = weekly_mill_net_margin_ugx * 0.25 * diesel_shock_pct * (0.8 + 0.4 * rng.random())

            # Mill payout: exporter either pays on time or delays 3 weeks
            gross_margin = weekly_mill_net_margin_ugx * (0.75 + 0.50 * rng.random())
            if rng.random() < exporter_delay_prob:
                delayed_payouts[wk + 3] += 0.85 * gross_margin
                inflow = delayed_payouts[wk]
            else:
                inflow = gross_margin + delayed_payouts[wk]

            # Heavy-tailed Weibull(k=0.75) huller bearing / generator / drying-bed repair
            repair = 0.0
            if rng.random() < 0.06:
                u = min(0.9999, max(1e-6, rng.random()))
                repair = min(huller_repair_scale_ugx * 9.0, huller_repair_scale_ugx * ((-math.log(1.0 - u)) ** (1.0 / 0.75)))

            net_delta = inflow - orphanage_need - diesel_drag - repair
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
    # Round up to clean 50,000 UGX note increment (+1,000 UGX float safety margin)
    b_star_ugx = float(math.ceil((raw_b_star + 1000.0) / 50000.0) * 50000.0) if raw_b_star > 0.0 else 0.0
    safe_cherry_float_ugx = max(0.0, total_cash_ugx - b_star_ugx)
    buffer_gap_ugx = max(0.0, b_star_ugx - total_cash_ugx)
    p_shortfall = sum(1 for m in min_bals if m < 0.0) / float(n_sims)

    return {
        "total_cash_ugx": round(total_cash_ugx),
        "orphanage_sanctuary_b_star_ugx": round(b_star_ugx),
        "orphanage_sanctuary_b_star_usd": round(b_star_ugx / ugx_per_usd, 2),
        "max_safe_cherry_buying_float_ugx": round(safe_cherry_float_ugx),
        "max_safe_cherry_buying_float_usd": round(safe_cherry_float_ugx / ugx_per_usd, 2),
        "sanctuary_gap_ugx": round(buffer_gap_ugx),
        "p_orphanage_shortfall_6m": round(p_shortfall, 4),
        "is_orphanage_sheltered": p_shortfall <= 0.05,
    }


def build_demo_report() -> Dict[str, Any]:
    demo_sacks = [
        {"receipt_id": "UG-MAS-101", "farmer_code": "F-NAMUSISI-04", "weight_kg": 84.0, "moisture_pct": 12.1, "plot_ha": 1.4, "lat": -0.3338, "lon": 31.7341, "has_polygon": False, "deforestation_free_2020": True},
        {"receipt_id": "UG-MAS-102", "farmer_code": "F-KATO-11", "weight_kg": 68.0, "moisture_pct": 11.9, "plot_ha": 2.1, "lat": -0.3412, "lon": 31.7405, "has_polygon": False, "deforestation_free_2020": True},
        {"receipt_id": "UG-MAS-103", "farmer_code": "F-OKELLO-08", "weight_kg": 75.0, "moisture_pct": None, "plot_ha": 1.1, "lat": None, "lon": None, "has_polygon": False, "deforestation_free_2020": True},
        {"receipt_id": "UG-MAS-104", "farmer_code": "F-SSALI-19", "weight_kg": 92.0, "moisture_pct": 15.6, "plot_ha": 1.8, "lat": -0.3290, "lon": 31.7299, "has_polygon": False, "deforestation_free_2020": True},
        {"receipt_id": "UG-MAS-105", "farmer_code": "F-ESTATE-02", "weight_kg": 120.0, "moisture_pct": 12.2, "plot_ha": 5.6, "lat": -0.3350, "lon": 31.7310, "has_polygon": False, "deforestation_free_2020": True},
    ]
    hulling_runs = [
        {"batch_id": "Mon-Shift1", "input_kg": 500.0, "moisture_pct": 12.0, "clean_output_kg": 266.0},
        {"batch_id": "Tue-Shift1", "input_kg": 500.0, "moisture_pct": 12.2, "clean_output_kg": 263.0},
        {"batch_id": "Wed-WetRoute", "input_kg": 500.0, "moisture_pct": 15.8, "clean_output_kg": 231.0},
        {"batch_id": "Thu-WetRoute", "input_kg": 500.0, "moisture_pct": 16.1, "clean_output_kg": 227.0},
    ]
    return {
        "dossier": "012-uganda-coffee",
        "attestation": "probabilistic_structural",
        "eudr_intake_audit": audit_intake_lot(demo_sacks, "robusta_kiboko"),
        "hulling_cusum_audit": audit_hulling_outturn_cusum(hulling_runs, "robusta_kiboko"),
        "orphanage_sanctuary_audit": solve_orphanage_sanctuary_buffer(),
    }


def main() -> None:
    rep = build_demo_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return
    lot = rep["eudr_intake_audit"]
    cus = rep["hulling_cusum_audit"]
    orp = rep["orphanage_sanctuary_audit"]
    print("=== DOSSIER #012: UGANDA COFFEE MILL & ORPHANAGE SANCTUARY AUDIT ===")
    print(
        f"[1] EUDR Intake Gate: Clean Export = {lot['clean_export_ready_kg']} kg | "
        f"UNKNOWN Hold = {lot['unknown_hold_kg']} kg | Re-Dry = {lot['false_redry_kg']} kg | "
        f"CONTRADICTORY = {lot['contradictory_quarantine_kg']} kg\n"
        f"    Batch SHA-256: {lot['clean_batch_sha256']}"
    )
    print(
        f"[2] Hulling CUSUM Radar: Alarm = {cus['yield_bleed_alarm_triggered']} "
        f"(First triggered on {cus['first_alarm_batch']})"
    )
    print(
        f"[3] Orphanage Sanctuary Reserve B*: {orp['orphanage_sanctuary_b_star_ugx']:,} UGX "
        f"(${orp['orphanage_sanctuary_b_star_usd']:,.2f} USD) | "
        f"Max Safe Cherry-Buying Float: {orp['max_safe_cherry_buying_float_ugx']:,} UGX "
        f"(${orp['max_safe_cherry_buying_float_usd']:,.2f} USD)"
    )


if __name__ == "__main__":
    main()
