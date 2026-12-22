#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Standalone <1s Public Reproducibility & Provenance Verifier — paper2-polling
Paper 2: Decoupled Time Scales in Queue-Front Tomography: Strictly Causal
         Intercept-Adaptive Periodic Filtering and Multi-Queue Cyclic Polling Overdispersion
Sweetbrier Attestation: probabilistic_structural | Strictly Offline | Zero PII
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any


HERE = Path(__file__).resolve().parent
MANIFEST_PATH = HERE / "MANIFEST_SHA256.json"
METRICS_PATH = HERE / "data" / "paper2_metrics.json"


def sha256_canonical(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    verified_files = 0
    for rel, meta in manifest["files"].items():
        fp = HERE / rel
        if not fp.exists():
            raise FileNotFoundError(f"Missing manifest file: {rel}")
        raw = fp.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if len(raw) != meta["bytes"]:
            raise AssertionError(f"Byte-size mismatch on {rel}: {len(raw)} != {meta['bytes']}")
        if digest != meta["sha256"]:
            raise AssertionError(f"SHA-256 mismatch on {rel}: {digest} != {meta['sha256']}")
        verified_files += 1

    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    recorded_sha = metrics.get("sha256")
    payload_copy = {k: v for k, v in metrics.items() if k != "sha256"}
    recomputed_sha = sha256_canonical(payload_copy)
    if recomputed_sha != recorded_sha:
        raise AssertionError(f"Canonical payload SHA-256 mismatch: {recomputed_sha} != {recorded_sha}")

    part_a = metrics["part_a_adaptive_tomography"]
    part_b = metrics["part_b_polling_batching_des"]
    grand = part_a["grand_aggregate_blind_2026"]
    syn = part_a["synthetic_regime_shift_ablation"]["models"]
    provs = {p["province_code"]: p["aggregate_blind_2026"] for p in part_a["provinces"]}

    # Verify exact headline invariants from data/paper2_metrics.json
    assert grand["stated_sla"]["n"] == 152, "Expected 152 blind 2026 cohorts"
    assert provs["MB"]["stated_sla"]["n"] == 79
    assert provs["BC"]["stated_sla"]["n"] == 41
    assert provs["AB"]["stated_sla"]["n"] == 32
    assert grand["full_forgetting_180d"]["rmse_days"] > grand["intercept_adaptive"]["rmse_days"] + 10.0
    assert grand["intercept_adaptive"]["cov80_pct"] >= 90.0
    assert syn["intercept_adaptive_90d"]["mae_days"] < syn["frozen_0shot"]["mae_days"] * 0.5

    # Verify strict monotonicity of Part B exhaustive phi_hat for K=3 and K=4
    for k_q in (3, 4):
        pts = sorted(
            [r for r in part_b["sweep"] if r["K"] == k_q and r["policy"] == "exhaustive"],
            key=lambda r: r["tau_s_days"],
        )
        phis = [p["phi_hat_raw_mean_days"] for p in pts]
        for i in range(len(phis) - 1):
            assert phis[i] < phis[i + 1], f"Non-monotonic K={k_q} sweep: {phis}"

    print(
        f"VERIFIED [probabilistic_structural] | slug=paper2-polling | "
        f"manifest_files={verified_files} | canonical_sha256={recomputed_sha}"
    )
    print(
        f"  All-Canada (n=152): SLA={grand['stated_sla']['mae_days']:.2f}d | "
        f"Naive={grand['naive_r1']['mae_days']:.2f}d ({grand['naive_r1']['cov80_pct']:.1f}%) | "
        f"Frozen={grand['frozen_0shot']['mae_days']:.2f}d ({grand['frozen_0shot']['cov80_pct']:.1f}%) | "
        f"FF180={grand['full_forgetting_180d']['mae_days']:.2f}d (RMSE {grand['full_forgetting_180d']['rmse_days']:.2f}d) | "
        f"IA={grand['intercept_adaptive']['mae_days']:.2f}d (RMSE {grand['intercept_adaptive']['rmse_days']:.2f}d, {grand['intercept_adaptive']['cov80_pct']:.1f}%)"
    )
    print(
        f"  Synthetic +47.1% Shift (n=37): Frozen={syn['frozen_0shot']['mae_days']:.2f}d ({syn['frozen_0shot']['cov80_pct']:.1f}%) -> "
        f"IA90={syn['intercept_adaptive_90d']['mae_days']:.2f}d ({syn['intercept_adaptive_90d']['cov80_pct']:.1f}%)"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
