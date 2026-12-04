#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Risk Assessment != Safety Assurance (ivo_assurance_audit.py)
Zero-dependency psychometric & statistical assurance verifier for auditing
Independent Verification Organization (IVO) safe-harbor claims and protecting
frontline evaluators (e.g., METR) from the 2008 Rating-Agency Scapegoat Trap.

Implements:
1. Exact 1-sided Clopper-Pearson zero-failure upper hazard bound:
       p_upper(N, alpha) = 1 - alpha**(1 / N)
   and closed-form fleet incident upper bound across M deployed runs:
       P_upper(>=1 fleet incident | 0/N evals) = 1 - alpha**(M / N)
2. Required IID clean rollouts N* to bound fleet incident risk <= epsilon:
       N* = ceil(M * ln(alpha) / ln(1 - epsilon))
3. 2-Parameter Logistic (2PL) Item Response Theory (IRT) Differential Item
   Functioning (DIF) model quantifying underestimation under eval-awareness,
   sandbagging, or scaffold shift Delta_DIF.

Run:
    python3 ivo_assurance_audit.py
    python3 ivo_assurance_audit.py --json
"""
import json
import math
import sys


def clopper_pearson_zero_event(n_eval: int, m_fleet: int, confidence: float = 0.95) -> dict:
    """Exact 1-sided Clopper-Pearson upper hazard bound when k = 0 failures occur in N rollouts."""
    if n_eval <= 0 or m_fleet <= 0:
        raise ValueError("n_eval and m_fleet must be positive integers.")
    alpha = 1.0 - confidence
    p_upper = 1.0 - (alpha ** (1.0 / n_eval))
    # Exact algebraic identity: 1 - (1 - (1 - alpha**(1/N)))**M = 1 - alpha**(M/N)
    fleet_upper = 1.0 - (alpha ** (float(m_fleet) / float(n_eval)))
    return {
        "n_eval_rollouts": n_eval,
        "observed_failures_k": 0,
        "confidence_level": confidence,
        "alpha": round(alpha, 6),
        "p_upper_per_run": p_upper,
        "p_upper_pct": round(p_upper * 100.0, 4),
        "m_fleet_deployments": m_fleet,
        "fleet_incident_upper_prob": fleet_upper,
        "fleet_incident_upper_pct": round(fleet_upper * 100.0, 4),
    }


def required_clean_rollouts(m_fleet: int, target_fleet_ceiling: float = 0.01, confidence: float = 0.95) -> int:
    """Minimum k=0 IID evaluation rollouts N* required so P_upper(>=1 incident in M runs) <= target."""
    alpha = 1.0 - confidence
    n_exact = float(m_fleet) * math.log(alpha) / math.log(1.0 - target_fleet_ceiling)
    return int(math.ceil(n_exact))


def logistic(z: float) -> float:
    if z >= 0:
        ez = math.exp(-z)
        return 1.0 / (1.0 + ez)
    ez = math.exp(z)
    return ez / (1.0 + ez)


def irt_dif_audit(theta_minus_b_eval: float, discrimination_a: float, delta_dif_logits: float) -> dict:
    """
    2PL IRT measurement-invariance check between Lab Eval Scaffold and Wild Deployment.
    delta_dif_logits > 0 represents eval-awareness/sandbagging or unrepresented wild tool affordances
    lowering the effective threshold in deployment (b_wild = b_eval - delta_dif_logits).
    """
    p_eval = logistic(discrimination_a * theta_minus_b_eval)
    p_wild = logistic(discrimination_a * (theta_minus_b_eval + delta_dif_logits))
    multiplier = p_wild / max(p_eval, 1e-15)
    return {
        "theta_minus_b_eval": theta_minus_b_eval,
        "discrimination_a": discrimination_a,
        "delta_dif_logits": delta_dif_logits,
        "p_eval_pct": round(p_eval * 100.0, 4),
        "p_wild_pct": round(p_wild * 100.0, 4),
        "risk_underestimation_multiple": round(multiplier, 3),
    }


def build_report() -> dict:
    return {
        "dossier": "010-ivo-audit",
        "attestation": "probabilistic_structural",
        "baseline_zero_failure_audit": clopper_pearson_zero_event(n_eval=50, m_fleet=10000, confidence=0.95),
        "large_eval_zero_failure_audit": clopper_pearson_zero_event(n_eval=500, m_fleet=100000, confidence=0.95),
        "required_iid_rollouts_for_1pct_fleet_risk_at_100k": required_clean_rollouts(
            m_fleet=100000, target_fleet_ceiling=0.01, confidence=0.95
        ),
        "psychometric_dif_baseline": irt_dif_audit(
            theta_minus_b_eval=-2.5, discrimination_a=1.5, delta_dif_logits=2.5
        ),
    }


def main() -> None:
    rep = build_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return

    b50 = rep["baseline_zero_failure_audit"]
    b500 = rep["large_eval_zero_failure_audit"]
    n_req = rep["required_iid_rollouts_for_1pct_fleet_risk_at_100k"]
    dif = rep["psychometric_dif_baseline"]

    print("=== DOSSIER #010: IVO & METR ASSURANCE vs. RISK ASSESSMENT AUDIT ===")
    print(
        f"[1] 0/{b50['n_eval_rollouts']} Clean Eval Rollouts (95% CI): "
        f"p_upper = {b50['p_upper_pct']:.2f}%/run -> "
        f"Fleet (>=1 incident in {b50['m_fleet_deployments']:,} runs) <= {b50['fleet_incident_upper_pct']:.2f}%"
    )
    print(
        f"[2] 0/{b500['n_eval_rollouts']} Clean Eval Rollouts (95% CI): "
        f"p_upper = {b500['p_upper_pct']:.2f}%/run -> "
        f"Fleet (>=1 incident in {b500['m_fleet_deployments']:,} runs) <= {b500['fleet_incident_upper_pct']:.2f}%"
    )
    print(
        f"[3] Clean IID Rollouts Required for <=1% Fleet Incident Ceiling across 100,000 Runs (95% CI): "
        f"N* = {n_req:,} rollouts"
    )
    print(
        f"[4] 2PL IRT Construct/DIF Shift (a={dif['discrimination_a']}, Delta_DIF=+{dif['delta_dif_logits']} logits): "
        f"Eval Risk = {dif['p_eval_pct']:.2f}% vs. Wild Risk = {dif['p_wild_pct']:.2f}% "
        f"({dif['risk_underestimation_multiple']}x underestimation)"
    )


if __name__ == "__main__":
    main()
