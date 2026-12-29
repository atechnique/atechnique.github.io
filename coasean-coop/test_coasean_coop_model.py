#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""Tests for the Imas-Koh-Legg (arXiv:2611.05417) Cooperative Cloud model."""
from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import coasean_coop_model as mod  # noqa: E402


def test_ikl_table1_and_fig1b_reproduction():
    assert mod.PHI_DEFAULT == pytest.approx(1.75)
    # Solo coder (9, 1) and balanced coder-writer team (5, 5)
    assert mod.harmonic_competence(9.0, 1.0) == pytest.approx(1.8)
    assert mod.harmonic_competence(1.0, 9.0) == pytest.approx(1.8)
    assert mod.harmonic_competence(5.0, 5.0) == pytest.approx(5.0)
    assert mod.harmonic_competence(1.0, 1.0) == pytest.approx(1.0)

    # Coasean ceiling m* = phi / (1 - y*) - 1
    assert mod.coasean_ceiling_m_star(0.75, phi=1.75) == pytest.approx(6.0)
    assert mod.coasean_ceiling_m_star(0.90, phi=1.75) == pytest.approx(16.5)
    assert math.isinf(mod.coasean_ceiling_m_star(1.0, phi=1.75))
    assert math.isinf(mod.coasean_ceiling_m_star(1.05, phi=1.75))

    # Peak verification at m* = 6 for y_coord = 0.75, L = 5.0
    p_low = mod.ikl_output_per_worker(3.0, 5.0, 0.75, phi=1.75)
    p_peak = mod.ikl_output_per_worker(6.0, 5.0, 0.75, phi=1.75)
    p_high = mod.ikl_output_per_worker(12.0, 5.0, 0.75, phi=1.75)
    assert p_peak > p_low
    assert p_peak > p_high


def test_effective_coordination_org_decay_and_scaffolding():
    # Unscaffolded supercritical AI decays into Page 53 empirical sublinear band [0.48, 0.68]
    y_unscaff = mod.effective_coordination(y_raw=1.02, scaffolding_s=0.0, org_decay=0.40)
    assert y_unscaff == pytest.approx(0.62)
    assert 0.48 <= y_unscaff <= 0.68

    # Full deterministic scaffolding recovers raw capability
    y_scaff = mod.effective_coordination(y_raw=1.02, scaffolding_s=1.0, org_decay=0.40)
    assert y_scaff == pytest.approx(1.02)

    # Partial scaffolding interpolates linearly
    y_mid = mod.effective_coordination(y_raw=1.02, scaffolding_s=0.5, org_decay=0.40)
    assert y_mid == pytest.approx(0.82)


def test_coop_federation_exact_baseline_reduction_and_lift():
    base = mod.ikl_output_per_worker(m=6.0, competence_L=5.0, y_coord=0.75, phi=1.75)

    # Exact reduction when coupling == 0
    assert (
        mod.coop_federation_output_per_worker(
            m_local=6.0,
            competence_L=5.0,
            y_human=0.75,
            num_shops_K=20,
            y_proto=0.97,
            coop_coupling=0.0,
            phi=1.75,
        )
        == pytest.approx(base)
    )

    # Exact reduction when K == 1
    assert (
        mod.coop_federation_output_per_worker(
            m_local=6.0,
            competence_L=5.0,
            y_human=0.75,
            num_shops_K=1,
            y_proto=0.97,
            coop_coupling=0.85,
            phi=1.75,
        )
        == pytest.approx(base)
    )

    # Strict lift with K = 20 independent federated shops
    lifted = mod.coop_federation_output_per_worker(
        m_local=6.0,
        competence_L=5.0,
        y_human=0.75,
        num_shops_K=20,
        y_proto=0.97,
        coop_coupling=0.85,
        phi=1.75,
    )
    assert lifted > base

    comp = mod.compare_three_regimes(
        competence_L=5.0,
        y_human=0.75,
        y_ai_raw=1.02,
        org_decay=0.40,
        scaffolding_s=1.0,
        num_shops_K=20,
        y_proto=0.97,
        coop_coupling=0.85,
    )
    assert comp["regimes"]["cooperative_cloud"]["ownership_hhi"] == pytest.approx(1.0 / 20.0)
    assert comp["regimes"]["cooperative_cloud"]["ownership_hhi"] < 0.1
    assert comp["regimes"]["cooperative_cloud"]["peak_output_per_worker"] > comp["regimes"]["isolated_human"]["peak_output_per_worker"]
    assert len(comp["size_curve"]) > 10
    assert len(comp["hhi_curve"]) > 10


def test_prop3_hhi_proxy_transition():
    hhi_sub = mod.prop3_hhi_proxy(gamma_m=0.75, market_N=1000)
    hhi_near = mod.prop3_hhi_proxy(gamma_m=0.95, market_N=1000)
    hhi_super = mod.prop3_hhi_proxy(gamma_m=1.04, market_N=1000)
    assert 0.0 < hhi_sub < 0.05
    assert hhi_near < 0.25
    assert hhi_super > 0.90


def test_compute_org_scale_mf_and_accountability_guard():
    ok = mod.compute_org_scale_mf(
        human_headcount=4,
        ai_agent_copies=16,
        human_wage=20.0,
        ai_compute_rate=2.0,
        accountability_seat="FOUNDER-LEAD",
    )
    assert ok["m_f"] == 20
    assert ok["machine_share"] == pytest.approx(0.8)
    assert ok["ai_spend_share"] == pytest.approx(32.0 / 112.0, abs=1e-4)
    assert ok["span_ratio"] == pytest.approx(4.0)
    assert ok["accountability_ok"] is True

    for bad_seat in ("", "  ", "AI", "llm", "LLM-Agent", "ai-agent", "bot"):
        bad = mod.compute_org_scale_mf(
            human_headcount=2,
            ai_agent_copies=10,
            human_wage=15.0,
            ai_compute_rate=1.0,
            accountability_seat=bad_seat,
        )
        assert bad["accountability_ok"] is False


@pytest.mark.parametrize(
    "fn,kwargs",
    [
        (mod.harmonic_competence, {"y1": 0.0, "y2": 5.0}),
        (mod.harmonic_competence, {"y1": math.nan, "y2": 5.0}),
        (mod.ikl_output_per_worker, {"m": 0.0, "competence_L": 5.0, "y_coord": 0.75}),
        (mod.ikl_output_per_worker, {"m": 6.0, "competence_L": -1.0, "y_coord": 0.75}),
        (mod.effective_coordination, {"y_raw": 1.0, "scaffolding_s": 1.2, "org_decay": 0.3}),
        (mod.effective_coordination, {"y_raw": 1.0, "scaffolding_s": -0.1, "org_decay": 0.3}),
        (mod.effective_coordination, {"y_raw": math.inf, "scaffolding_s": 0.5, "org_decay": 0.3}),
        (mod.coop_federation_output_per_worker, {"m_local": 6.0, "competence_L": 5.0, "y_human": 0.75, "num_shops_K": 0, "y_proto": 0.97, "coop_coupling": 0.5}),
    ],
)
def test_input_validation_errors(fn, kwargs):
    with pytest.raises(ValueError):
        fn(**kwargs)


def test_build_demo_report_deterministic():
    r1 = mod.build_demo_report()
    r2 = mod.build_demo_report()
    assert len(r1["report_sha256"]) == 64
    assert r1["report_sha256"] == r2["report_sha256"]
    assert r1["source_paper"] == "arXiv:2611.05417"
    assert r1["attestation"] == "probabilistic_structural"
