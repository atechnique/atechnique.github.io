#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Coasean Ceiling vs. Cooperative Cloud — Reference Model for Imas, Koh & Legg (arXiv:2611.05417)
================================================================================================
Zero external dependencies (Python 3 stdlib only).
Attestation: probabilistic_structural

EPISTEMIC BOUNDARY (NODE 1):
  - VERBATIM arXiv:2611.05417 (pp. 4-5, 34):
      `PHI_DEFAULT = 7/4`, `harmonic_competence`, `coasean_ceiling_m_star`, `ikl_output_per_worker`.
  - STYLIZED REDUCED-FORM EXTENSION (NOT a proof of general equilibrium):
      `effective_coordination`, `coop_federation_output_per_worker`, `prop3_hhi_proxy`.
  - PAGE 54 INSTRUMENTATION HELPER:
      `compute_org_scale_mf` with human-only accountability seat check (11D Booked Delegation).

Run:
    python3 coasean_coop_model.py
    python3 coasean_coop_model.py --json
"""
from __future__ import annotations

import hashlib
import json
import math
import sys
from typing import Any, Dict, List

PHI_DEFAULT: float = 1.75  # 7/4 from arXiv:2611.05417, p. 5

_FORBIDDEN_ACCOUNTABILITY = {
    "",
    "ai",
    "llm",
    "bot",
    "agent",
    "model",
    "llm-agent",
    "ai-agent",
    "none",
    "n/a",
    "unnamed",
}


def _require_finite(val: float, name: str) -> float:
    f = float(val)
    if not math.isfinite(f):
        raise ValueError(f"{name} must be finite, got {val!r}")
    return f


def harmonic_competence(y1: float, y2: float) -> float:
    """Verbatim arXiv:2611.05417 p. 4: L = 2 / (1/y1 + 1/y2)."""
    a = _require_finite(y1, "y1")
    b = _require_finite(y2, "y2")
    if a <= 0.0 or b <= 0.0:
        raise ValueError("Task skills y1 and y2 must be strictly positive.")
    return 2.0 / ((1.0 / a) + (1.0 / b))


def coasean_ceiling_m_star(y_coord: float, phi: float = PHI_DEFAULT) -> float:
    """
    Verbatim arXiv:2611.05417 pp. 4-5 peak firm size:
        m*(y*) = phi / (1 - y*) - 1  for y* < 1,  and +inf for y* >= 1.
    """
    y = _require_finite(y_coord, "y_coord")
    p = _require_finite(phi, "phi")
    if p <= 0.0:
        raise ValueError("phi must be strictly positive.")
    if y >= 1.0:
        return math.inf
    m_star = (p / (1.0 - y)) - 1.0
    return max(0.0, m_star)


def ikl_output_per_worker(
    m: float,
    competence_L: float,
    y_coord: float,
    phi: float = PHI_DEFAULT,
) -> float:
    """
    Verbatim arXiv:2611.05417 p. 5 illustrative equation:
        F/m = L * exp(phi * m / (1 + m)) * (1 + m)^(y* - 1).
    """
    size = _require_finite(m, "m")
    comp = _require_finite(competence_L, "competence_L")
    y = _require_finite(y_coord, "y_coord")
    p = _require_finite(phi, "phi")
    if size <= 0.0:
        raise ValueError("m must be strictly positive.")
    if comp <= 0.0:
        raise ValueError("competence_L must be strictly positive.")
    if p <= 0.0:
        raise ValueError("phi must be strictly positive.")
    return comp * math.exp(p * size / (1.0 + size)) * ((1.0 + size) ** (y - 1.0))


def effective_coordination(
    y_raw: float,
    scaffolding_s: float,
    org_decay: float,
) -> float:
    """
    Stylized extension: org-chart handoff decay vs. deterministic scaffolding.
        y_eff = y_raw - (1 - s) * org_decay
    """
    yr = _require_finite(y_raw, "y_raw")
    s = _require_finite(scaffolding_s, "scaffolding_s")
    d = _require_finite(org_decay, "org_decay")
    if s < 0.0 or s > 1.0:
        raise ValueError("scaffolding_s must be in [0, 1].")
    if d < 0.0:
        raise ValueError("org_decay must be non-negative.")
    return yr - (1.0 - s) * d


def coop_federation_output_per_worker(
    m_local: float,
    competence_L: float,
    y_human: float,
    num_shops_K: int,
    y_proto: float,
    coop_coupling: float,
    phi: float = PHI_DEFAULT,
) -> float:
    """
    Stylized extension: K independent human-owned firms share non-rival cooperative
    cloud coordination protocol y_proto with coupling kappa in [0, 1].
        y_coop = y_human + kappa * ((K - 1) / K) * (y_proto - y_human)
    Reduces identically to ikl_output_per_worker when kappa == 0 or K == 1.
    """
    if not isinstance(num_shops_K, int) or isinstance(num_shops_K, bool) or num_shops_K < 1:
        raise ValueError("num_shops_K must be an integer >= 1.")
    kappa = _require_finite(coop_coupling, "coop_coupling")
    if kappa < 0.0 or kappa > 1.0:
        raise ValueError("coop_coupling must be in [0, 1].")
    yh = _require_finite(y_human, "y_human")
    yp = _require_finite(y_proto, "y_proto")
    if num_shops_K == 1 or kappa == 0.0:
        y_coop = yh
    else:
        y_coop = yh + kappa * ((num_shops_K - 1.0) / float(num_shops_K)) * (yp - yh)
    return ikl_output_per_worker(m=m_local, competence_L=competence_L, y_coord=y_coop, phi=phi)


def prop3_hhi_proxy(gamma_m: float, market_N: int = 1000) -> float:
    """
    Illustrative finite-N visualization of Proposition 3 (arXiv:2611.05417, p. 34):
      - Replication regime (gamma_m < 1): relaxed HHI scales like min(1, m*(gamma_m) / N).
      - Supercritical concentration (gamma_m > 1): sharp phase transition toward HHI -> 1.
    NOT a substitute for the full general-equilibrium proof in Appendix C.
    """
    g = _require_finite(gamma_m, "gamma_m")
    if not isinstance(market_N, int) or market_N < 1:
        raise ValueError("market_N must be an integer >= 1.")
    if g < 0.995:
        m_est = max(1.0, coasean_ceiling_m_star(g, phi=PHI_DEFAULT))
        return min(1.0, m_est / float(market_N))
    # Smooth sharp step around gamma_m = 1.0 illustrating the N -> inf threshold
    z = (g - 1.0) * 180.0
    if z >= 30.0:
        return 1.0
    if z <= -30.0:
        return min(1.0, max(1.0, coasean_ceiling_m_star(0.994, phi=PHI_DEFAULT)) / float(market_N))
    base = min(1.0, max(1.0, coasean_ceiling_m_star(0.994, phi=PHI_DEFAULT)) / float(market_N))
    sig = 1.0 / (1.0 + math.exp(-z))
    return base + (1.0 - base) * sig


def compare_three_regimes(
    competence_L: float = 5.0,
    y_human: float = 0.75,
    y_ai_raw: float = 1.02,
    org_decay: float = 0.40,
    scaffolding_s: float = 1.0,
    num_shops_K: int = 20,
    y_proto: float = 0.97,
    coop_coupling: float = 0.85,
    phi: float = PHI_DEFAULT,
    market_N: int = 1000,
) -> Dict[str, Any]:
    """Compare isolated human, unscaffolded hyperfirm, scaffolded hyperfirm, and cooperative cloud."""
    y_unscaff = effective_coordination(y_ai_raw, scaffolding_s=0.0, org_decay=org_decay)
    y_scaff = effective_coordination(y_ai_raw, scaffolding_s=scaffolding_s, org_decay=org_decay)
    if num_shops_K == 1 or coop_coupling == 0.0:
        y_coop = y_human
    else:
        y_coop = y_human + coop_coupling * ((num_shops_K - 1.0) / float(num_shops_K)) * (y_proto - y_human)

    sizes = [1, 2, 3, 4, 6, 9, 12, 16.5, 25, 40, 65, 100, 150, 200]
    size_curve: List[Dict[str, float]] = []
    for m in sizes:
        size_curve.append(
            {
                "m": float(m),
                "isolated_human": round(ikl_output_per_worker(m, competence_L, y_human, phi), 4),
                "unscaffolded_ai": round(ikl_output_per_worker(m, competence_L, y_unscaff, phi), 4),
                "scaffolded_ai": round(ikl_output_per_worker(m, competence_L, y_scaff, phi), 4),
                "cooperative_cloud": round(
                    coop_federation_output_per_worker(m, competence_L, y_human, num_shops_K, y_proto, coop_coupling, phi),
                    4,
                ),
            }
        )

    gammas = [0.65, 0.72, 0.78, 0.84, 0.90, 0.94, 0.97, 0.99, 0.998, 1.002, 1.01, 1.02, 1.04, 1.06, 1.08]
    coop_hhi = 1.0 / float(num_shops_K)
    hhi_curve: List[Dict[str, float]] = [
        {
            "gamma_m": g,
            "proprietary_hhi": round(prop3_hhi_proxy(g, market_N=market_N), 5),
            "cooperative_hhi": round(coop_hhi, 5),
        }
        for g in gammas
    ]

    def _peak_info(y_val: float) -> Dict[str, Any]:
        ms = coasean_ceiling_m_star(y_val, phi)
        if math.isinf(ms):
            return {"m_star": None, "unbounded": True, "peak_output_per_worker": round(ikl_output_per_worker(200.0, competence_L, y_val, phi), 4)}
        m_eval = max(1.0, ms)
        return {"m_star": round(ms, 2), "unbounded": False, "peak_output_per_worker": round(ikl_output_per_worker(m_eval, competence_L, y_val, phi), 4)}

    human_peak = _peak_info(y_human)
    unscaff_peak = _peak_info(y_unscaff)
    scaff_peak = _peak_info(y_scaff)
    coop_peak = _peak_info(y_coop)

    return {
        "source_paper": "arXiv:2611.05417",
        "epistemic_note": "isolated_human uses verbatim IKL p. 5 equation; unscaffolded/scaffolded/cooperative_cloud are stylized reduced-form extensions.",
        "parameters": {
            "competence_L": competence_L,
            "y_human": y_human,
            "y_ai_raw": y_ai_raw,
            "org_decay": org_decay,
            "scaffolding_s": scaffolding_s,
            "num_shops_K": num_shops_K,
            "y_proto": y_proto,
            "coop_coupling": coop_coupling,
            "phi": phi,
            "market_N": market_N,
        },
        "regimes": {
            "isolated_human": {
                "y_eff": round(y_human, 4),
                "ownership_hhi": round(prop3_hhi_proxy(y_human, market_N=market_N), 5),
                **human_peak,
            },
            "unscaffolded_ai": {
                "y_eff": round(y_unscaff, 4),
                "ownership_hhi": round(prop3_hhi_proxy(y_unscaff, market_N=market_N), 5),
                **unscaff_peak,
            },
            "scaffolded_ai": {
                "y_eff": round(y_scaff, 4),
                "ownership_hhi": round(prop3_hhi_proxy(y_scaff, market_N=market_N), 5),
                **scaff_peak,
            },
            "cooperative_cloud": {
                "y_eff": round(y_coop, 4),
                "ownership_hhi": round(coop_hhi, 5),
                **coop_peak,
            },
        },
        "size_curve": size_curve,
        "hhi_curve": hhi_curve,
    }


def compute_org_scale_mf(
    human_headcount: int,
    ai_agent_copies: int,
    human_wage: float,
    ai_compute_rate: float,
    accountability_seat: str,
) -> Dict[str, Any]:
    """
    Page 54 organizational scale instrumentation: m_f = nu_f^H + nu_f^M
    paired with the 11D Booked Delegation human-accountability guard.
    """
    nh = int(human_headcount)
    nm = int(ai_agent_copies)
    w = _require_finite(human_wage, "human_wage")
    r = _require_finite(ai_compute_rate, "ai_compute_rate")
    if nh < 0 or nm < 0 or (nh + nm) == 0:
        raise ValueError("human_headcount and ai_agent_copies must be non-negative with positive sum.")
    if w < 0.0 or r < 0.0:
        raise ValueError("human_wage and ai_compute_rate must be non-negative.")

    mf = nh + nm
    human_spend = nh * w
    ai_spend = nm * r
    total_spend = human_spend + ai_spend
    acct = str(accountability_seat or "").strip().lower()
    acct_ok = not (acct in _FORBIDDEN_ACCOUNTABILITY or acct.startswith("llm-") or acct.startswith("ai-"))

    return {
        "human_headcount": nh,
        "ai_agent_copies": nm,
        "m_f": mf,
        "machine_share": round(nm / float(mf), 4),
        "span_ratio": round(nm / float(max(1, nh)), 4),
        "human_spend": round(human_spend, 2),
        "ai_spend": round(ai_spend, 2),
        "ai_spend_share": round((ai_spend / total_spend) if total_spend > 0.0 else 0.0, 4),
        "accountability_seat": str(accountability_seat or "").strip(),
        "accountability_ok": acct_ok,
    }


def build_demo_report() -> Dict[str, Any]:
    comp = compare_three_regimes()
    scale = compute_org_scale_mf(
        human_headcount=4,
        ai_agent_copies=16,
        human_wage=20.0,
        ai_compute_rate=2.0,
        accountability_seat="FOUNDER-LEAD",
    )
    payload: Dict[str, Any] = {
        "dossier": "coasean-coop-2611-05417",
        "source_paper": "arXiv:2611.05417",
        "attestation": "probabilistic_structural",
        "comparison": comp,
        "org_scale_demo": scale,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    payload["report_sha256"] = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    return payload


def main() -> None:
    rep = build_demo_report()
    if "--json" in sys.argv:
        print(json.dumps(rep, indent=2))
        return
    regs = rep["comparison"]["regimes"]
    print("=== COASEAN CEILING vs. COOPERATIVE CLOUD (arXiv:2611.05417) ===")
    for name in ("isolated_human", "unscaffolded_ai", "scaffolded_ai", "cooperative_cloud"):
        r = regs[name]
        ms = "inf" if r["unbounded"] else f"{r['m_star']:.2f}"
        print(
            f"  {name:18s} | y_eff={r['y_eff']:.3f} | m*={ms:>6s} | "
            f"peak_F/m={r['peak_output_per_worker']:.2f} | HHI={r['ownership_hhi']:.4f}"
        )
    sc = rep["org_scale_demo"]
    print(
        f"  Page 54 m_f demo   | m_f={sc['m_f']} (H={sc['human_headcount']}, AI={sc['ai_agent_copies']}) | "
        f"machine_share={sc['machine_share']*100:.1f}% | accountability_ok={sc['accountability_ok']}"
    )
    print(f"  Report SHA-256     : {rep['report_sha256']}")


if __name__ == "__main__":
    main()
