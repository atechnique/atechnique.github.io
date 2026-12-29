#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
"""
Standalone <1s Public Reproducibility & Provenance Verifier — paper3-credal-sprpt (v2.0)
Paper 3 v2: Credal-SPRPT v1.1, KV-Cache Bifurcation Stability, Exact Rational CAP
Enclosures, and 4-Module Constructive Lean 4.37.1 Proofs.
Sweetbrier Attestation: probabilistic_structural | Strictly Offline | Zero PII
Planar CFG verified via sofia check --belnap (k4=0, omega=0, sinks=0, unbooked=0).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
from typing import Any, Dict, Tuple


HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"
MANIFEST_PATH = HERE / "MANIFEST_SHA256.json"
METRICS_PATH = DATA_DIR / "paper3_metrics.json"

CERT_SPECS: Tuple[Tuple[str, str, str], ...] = (
    ("soap_credal_certificates.json", "sha256", "part_e_soap_certificates"),
    ("kv_bifurcation_certificates.json", "canonical_sha256", "part_f_kv_bifurcation_certificates"),
    ("cap_queueing_enclosures.json", "sha256", "part_g_cap_enclosures"),
)


def sha256_canonical(obj: Any) -> str:
    raw = json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_single_file(rel: str, meta: Dict[str, Any]) -> None:
    fp = HERE / rel
    if not fp.exists():
        raise FileNotFoundError(f"Missing manifest file: {rel}")
    raw = fp.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if len(raw) != meta["bytes"]:
        raise AssertionError(f"Byte-size mismatch on {rel}: {len(raw)} != {meta['bytes']}")
    if digest != meta["sha256"]:
        raise AssertionError(f"SHA-256 mismatch on {rel}: {digest} != {meta['sha256']}")


def verify_manifest_files(manifest: Dict[str, Any]) -> int:
    count = 0
    for rel, meta in manifest["files"].items():
        verify_single_file(rel, meta)
        count += 1
    return count


def verify_canonical_payload(doc: Dict[str, Any], hash_key: str, label: str) -> str:
    recorded_sha = str(doc.get(hash_key, ""))
    payload_copy = {k: v for k, v in doc.items() if k != hash_key}
    recomputed_sha = sha256_canonical(payload_copy)
    if not recorded_sha or recomputed_sha != recorded_sha:
        raise AssertionError(f"Canonical SHA-256 mismatch on {label}: {recomputed_sha} != {recorded_sha}")
    return recomputed_sha


def _index_by_key(items: list[Dict[str, Any]], key: str) -> Dict[str, Dict[str, Any]]:
    return {str(item[key]): item for item in items}


def verify_sprpt_invariants(metrics: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    regimes = _index_by_key(metrics["part_a_credal_sprpt"]["regimes"], "regime_id")
    if len(regimes) != 10:
        raise AssertionError(f"Expected 10 Credal-SPRPT regimes, got {len(regimes)}")
    r04 = regimes["R04_systematic_underpred"]["policies"]
    r05 = regimes["R05_inverted_predictor"]["policies"]
    r06 = regimes["R06_adversarial_whales"]["policies"]
    r08 = regimes["R08_unmarked_deletion"]["policies"]
    if r04["CREDAL_SPRPT"]["mean_wait_norm"] >= r04["LAS"]["mean_wait_norm"] * 0.75:
        raise AssertionError("R04 scale re-centering failed to beat LAS by >= 25%")
    if r05["CREDAL_SPRPT"]["conflict_share"] < 0.75:
        raise AssertionError("R05 inverted predictor did not quarantine in CONFLICT")
    if r06["CREDAL_SPRPT"]["p99_wait_norm"] >= r06["NAIVE_SPRPT"]["p99_wait_norm"]:
        raise AssertionError("R06 Credal-SPRPT did not suppress p99 wait below Naive SPRPT")
    if r08["CREDAL_SPRPT"]["empty_share"] < 0.75:
        raise AssertionError("R08 unmarked deletion did not hold Knightian EMPTY")
    return regimes


def _verify_single_kv_preset(pid: str, kv_by_id: Dict[str, Dict[str, Any]]) -> None:
    sb = kv_by_id[pid]["sovereign_buffer_solution"]
    if sb["belnap_verdict_at_b_star"] != "RED":
        raise AssertionError(f"KV preset {pid} not certified RED at B*")
    if float(sb["jensen_safety_gap_gb"]) <= 0.0:
        raise AssertionError(f"KV preset {pid} expected positive Jensen gap")


def verify_kv_invariants(metrics: Dict[str, Any]) -> None:
    kv_by_id = _index_by_key(metrics["part_c_kv_buffer_presets"], "preset_id")
    if len(kv_by_id) != 3:
        raise AssertionError(f"Expected 3 KV-Buffer GPU presets, got {len(kv_by_id)}")
    for pid in ("h100_80gb_cot_surge", "a100_4x80gb_enterprise_rag", "edge_32gb_local_node"):
        _verify_single_kv_preset(pid, kv_by_id)


def verify_lean_invariants(metrics: Dict[str, Any]) -> None:
    lean = metrics["part_d_lean4_inventory"]
    if not lean.get("present") or int(lean.get("module_count", 0)) != 4:
        raise AssertionError("Expected 4 Lean 4.37.1 constructive modules")
    if int(lean.get("theorem_count", 0)) != 45 or int(lean.get("total_theorems", 0)) != 85:
        raise AssertionError("Expected 45 public / 85 total Lean 4.37.1 theorems")
    if int(lean.get("sorry_count", 1)) != 0 or int(lean.get("axiom_count", 1)) != 0:
        raise AssertionError("Lean 4 inventory must have 0 sorry and 0 custom axioms")
    if int(lean.get("classical_count", 1)) != 0:
        raise AssertionError("Lean 4 inventory must have 0 Classical.choice")


def _verify_single_cert_file(
    filename: str, hash_key: str, part_key: str, metrics: Dict[str, Any]
) -> None:
    fp = DATA_DIR / filename
    if not fp.exists():
        raise FileNotFoundError(f"Missing certificate data file: {filename}")
    doc = json.loads(fp.read_text(encoding="utf-8"))
    cert_sha = verify_canonical_payload(doc, hash_key, filename)
    embedded_sha = str(metrics[part_key]["canonical_sha256"])
    if cert_sha != embedded_sha:
        raise AssertionError(f"Certificate SHA mismatch vs metrics on {filename}")


def verify_cap_invariants(metrics: Dict[str, Any]) -> None:
    cap = metrics["part_g_cap_enclosures"]
    s3a = cap["cap_suite_3a_mixed_polling"]
    s3b = cap["cap_suite_3b_mg2_heavy_tail"]
    if int(s3a["queues_enclosed"]) != 12 or int(s3a["queues_dual_verified"]) != 12:
        raise AssertionError("CAP Suite 3A must enclose and dual-verify 12/12 polling queues")
    if int(s3b["cells_des_enclosed"]) != 12 or int(s3b["cells_mm2_strictly_below_W_lo"]) != 12:
        raise AssertionError("CAP Suite 3B must enclose 12/12 DES and prove 12/12 M/M/2 < W_lo")
    if int(s3b["cells_qbd_enclosed"]) != 6:
        raise AssertionError("CAP Suite 3B must enclose 6/6 exact QBD cells")


def verify_theorem_certificates(metrics: Dict[str, Any]) -> None:
    for filename, hash_key, part_key in CERT_SPECS:
        _verify_single_cert_file(filename, hash_key, part_key, metrics)
    soap = metrics["part_e_soap_certificates"]
    if int(soap["consistency_grid_count"]) != 18 or int(soap["whale_grid_count"]) != 9:
        raise AssertionError("SOAP certificate grid counts mismatch")
    kv_bif = metrics["part_f_kv_bifurcation_certificates"]
    if len(kv_bif["gpu_preset_certifications"]) != 3:
        raise AssertionError("Expected 3 GPU preset bifurcation certificates")
    verify_cap_invariants(metrics)


def main() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    verified_files = verify_manifest_files(manifest)
    metrics = json.loads(METRICS_PATH.read_text(encoding="utf-8"))
    recomputed_sha = verify_canonical_payload(metrics, "sha256", "paper3_metrics.json")
    regimes = verify_sprpt_invariants(metrics)
    verify_kv_invariants(metrics)
    verify_lean_invariants(metrics)
    verify_theorem_certificates(metrics)

    r04_cr = regimes["R04_systematic_underpred"]["policies"]["CREDAL_SPRPT"]
    r04_las = regimes["R04_systematic_underpred"]["policies"]["LAS"]
    lean = metrics["part_d_lean4_inventory"]
    cap_sum = metrics["part_g_cap_enclosures"]["summary"]

    print(
        f"VERIFIED [probabilistic_structural] | slug=paper3-credal-sprpt (v2.0) | "
        f"manifest_files={verified_files} | canonical_sha256={recomputed_sha}"
    )
    print(
        f"  R04 (0.40x bias): Credal={r04_cr['mean_wait_norm']:.4f} vs LAS={r04_las['mean_wait_norm']:.4f} | "
        f"Lean4: {lean['module_count']} modules ({lean['theorem_count']} pub / {lean['total_theorems']} total, 0 sorry, 0 Classical) | "
        f"CAP: polling={cap_sum['polling_queues_enclosed']}, mg2_des={cap_sum['mg2_cells_des_enclosed']}, mm2_below={cap_sum['mg2_mm2_underestimation_certified']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
