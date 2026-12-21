#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
# Dual-Licensed: Free & open under GNU AGPLv3; Commercial & Co-op Dual-Licensing Available.
"""Standalone (<1s, Python 3.12+ stdlib-only) Zero-Trust Verifier for MI Psychometrics Portal.

Verifies:
1. Exact raw-byte SHA-256 digests of every file listed in MANIFEST_SHA256.json.
2. Full-body RFC 8785 JCS SHA-256 receipts (`output_sha256 == sha256_jcs(body_without_receipt)`)
   and envelope self-hashes across all 4 track summaries + merged `portal_bundle.json`.
3. Cross-file integrity between `portal_bundle.json` and the 4 track summaries.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
import time
import unicodedata
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PORTAL_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PORTAL_ROOT / "data"
MANIFEST_PATH = PORTAL_ROOT / "MANIFEST_SHA256.json"

TRACK_FILES: tuple[tuple[str, str], ...] = (
    ("A_GTHEORY", "gtheory_summary.json"),
    ("B_IRT_DIF", "irt_dif_summary.json"),
    ("C_VALIDITY", "validity_dossier_summary.json"),
    ("D_CDM_PATCH", "cdm_patching_summary.json"),
)


def normalize_nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))


def format_jcs_float(value: float) -> str:
    """RFC 8785 Section 3.2.2.3 (ECMA-262 Number::toString) exact float serializer."""
    if not math.isfinite(value):
        raise ValueError(f"Non-finite float rejected by RFC 8785 JCS: {value!r}")
    if value == 0.0:
        return "0"
    sign = "-" if value < 0.0 else ""
    rep = repr(abs(value)).lower()
    if "e" in rep:
        mantissa_str, exp_str = rep.split("e", 1)
        exp_part = int(exp_str)
    else:
        mantissa_str = rep
        exp_part = 0
    if "." in mantissa_str:
        int_part, frac_part = mantissa_str.split(".", 1)
        digits = int_part + frac_part
        dec_pos = len(int_part) + exp_part
    else:
        digits = mantissa_str
        dec_pos = len(mantissa_str) + exp_part
    stripped = digits.lstrip("0")
    leading_zeros = len(digits) - len(stripped)
    n = dec_pos - leading_zeros - 1
    s = stripped.rstrip("0")
    k = len(s)
    if k <= n + 1 <= 21:
        return sign + s + ("0" * (n + 1 - k))
    if 0 < n + 1 <= 21:
        return sign + s[: n + 1] + "." + s[n + 1 :]
    if -6 < n + 1 <= 0:
        return sign + "0." + ("0" * (-(n + 1))) + s
    exp_sign = "+" if n > 0 else ""
    if k == 1:
        return f"{sign}{s}e{exp_sign}{n}"
    return f"{sign}{s[0]}.{s[1:]}e{exp_sign}{n}"


def _jcs_encode(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return format_jcs_float(value)
    if isinstance(value, str):
        return json.dumps(normalize_nfc(value), ensure_ascii=False, allow_nan=False)
    if isinstance(value, (list, tuple)):
        return "[" + ",".join(_jcs_encode(item) for item in value) + "]"
    if isinstance(value, Mapping):
        items: list[tuple[bytes, str, Any]] = []
        for k, v in value.items():
            if not isinstance(k, str):
                raise TypeError(f"JSON keys must be str, got {type(k).__name__}")
            nk = normalize_nfc(k)
            items.append((nk.encode("utf-16-be"), nk, v))
        items.sort(key=lambda pair: pair[0])
        parts = [
            f"{json.dumps(k, ensure_ascii=False, allow_nan=False)}:{_jcs_encode(v)}"
            for _, k, v in items
        ]
        return "{" + ",".join(parts) + "}"
    raise TypeError(f"Unsupported type for JCS: {type(value).__name__}")


def jcs_dumps(obj: Any) -> bytes:
    return _jcs_encode(obj).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_receipt_object(label: str, obj: dict[str, Any]) -> tuple[bool, str]:
    """Verify full-body output_sha256 and canonical JCS receipt self-hash."""
    receipt = obj.get("receipt")
    if not isinstance(receipt, dict):
        return False, f"{label}: missing top-level 'receipt' object"
    payload_str = receipt.get("canonical_jcs_payload")
    expected_sha = receipt.get("expected_sha256")
    receipt_id = receipt.get("receipt_id")
    if not isinstance(payload_str, str) or not isinstance(expected_sha, str):
        return False, f"{label}: malformed receipt payload/hash"

    computed_receipt_sha = sha256_bytes(payload_str.encode("utf-8"))
    if computed_receipt_sha != expected_sha or computed_receipt_sha != receipt_id:
        return (
            False,
            f"{label}: receipt digest mismatch ({computed_receipt_sha} != {expected_sha})",
        )

    envelope = json.loads(payload_str)
    body = {k: v for k, v in obj.items() if k != "receipt"}
    computed_body_sha = sha256_bytes(jcs_dumps(body))
    declared_output_sha = envelope.get("output_sha256")
    if computed_body_sha != declared_output_sha:
        return (
            False,
            f"{label}: FULL-BODY output_sha256 mismatch ({computed_body_sha} != {declared_output_sha})",
        )
    return True, f"PASS {label}: receipt={receipt_id[:16]}... output_sha256={computed_body_sha[:16]}..."


def verify_manifest(root: Path = PORTAL_ROOT) -> tuple[bool, list[str]]:
    """Run full manifest raw-byte audit + full-body JCS receipt verification."""
    lines: list[str] = []
    all_ok = True

    manifest_file = root / "MANIFEST_SHA256.json"
    if not manifest_file.is_file():
        return False, [f"FAIL missing manifest: {manifest_file}"]

    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    files_map = manifest.get("files", {})
    if not isinstance(files_map, dict) or not files_map:
        return False, ["FAIL MANIFEST_SHA256.json has empty 'files' map"]

    lines.append(f"=== MANIFEST RAW-BYTE SHA-256 AUDIT ({len(files_map)} files) ===")
    raw_hashes: dict[str, str] = {}
    for rel_path, expected_hex in sorted(files_map.items()):
        target = root / rel_path
        if not target.is_file():
            all_ok = False
            lines.append(f"FAIL MISSING {rel_path}")
            continue
        actual_hex = sha256_file(target)
        raw_hashes[rel_path] = actual_hex
        if actual_hex == expected_hex:
            lines.append(f"PASS FILE    {rel_path}  {actual_hex[:16]}...{actual_hex[-8:]}")
        else:
            all_ok = False
            lines.append(f"FAIL FILE    {rel_path}  expected={expected_hex} actual={actual_hex}")

    lines.append("=== FULL-BODY RFC 8785 JCS RECEIPT AUDIT ===")
    loaded: dict[str, dict[str, Any]] = {}
    for _, fname in TRACK_FILES:
        rel = f"data/{fname}"
        fpath = root / rel
        if not fpath.is_file():
            all_ok = False
            lines.append(f"FAIL MISSING {rel}")
            continue
        obj = json.loads(fpath.read_text(encoding="utf-8"))
        loaded[fname] = obj
        ok, msg = verify_receipt_object(rel, obj)
        lines.append(msg)
        if not ok:
            all_ok = False

    bundle_path = root / "data" / "portal_bundle.json"
    if not bundle_path.is_file():
        all_ok = False
        lines.append("FAIL MISSING data/portal_bundle.json")
    else:
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        ok, msg = verify_receipt_object("data/portal_bundle.json", bundle)
        lines.append(msg)
        if not ok:
            all_ok = False
        # Cross-check bundle source hashes against actual track summary files
        src_map = bundle.get("source_file_sha256", {})
        for _, fname in TRACK_FILES:
            rel = f"data/{fname}"
            if src_map.get(fname) != raw_hashes.get(rel):
                all_ok = False
                lines.append(
                    f"FAIL CROSS-HASH {fname}: bundle={src_map.get(fname)} disk={raw_hashes.get(rel)}"
                )
            else:
                lines.append(f"PASS CROSS-HASH {fname} matches portal_bundle.json")

    return all_ok, lines


def print_metric_summary(root: Path = PORTAL_ROOT) -> None:
    data = root / "data"
    gt = json.loads((data / "gtheory_summary.json").read_text(encoding="utf-8"))
    irt = json.loads((data / "irt_dif_summary.json").read_text(encoding="utf-8"))
    val = json.loads((data / "validity_dossier_summary.json").read_text(encoding="utf-8"))
    cdm = json.loads((data / "cdm_patching_summary.json").read_text(encoding="utf-8"))

    codes = gt["studies"][0]["coefficients"]
    pg = gt["persona_gender_reconciliation"]
    pythia = irt["public_empirical_benchmarks"]["longitudinal_checkpoint_trajectory"]["points"]
    hr = irt["testbed_heart_recursion"]
    tp = irt["testbed_persona_gender"]["channel_summary"]
    dossiers = {d["dossier_id"]: d for d in val["dossiers"]}
    stage0 = cdm["stage0_gsm8k_audit"]
    print("=== VERIFIED CROSS-TRACK METRIC SNAPSHOT ===")
    print(
        f"  Track A (codes_long 10,713 rows): E[rho^2]={codes['e_rho2']:.4f} | "
        f"Phi={codes['phi']:.4f} | Persona JSI={pg['janus_simulator_index']:.4f}"
    )
    print(
        f"  Track B (Fluid pythia-7b): theta {pythia[0]['theta_eap']:.3f} -> {pythia[-1]['theta_eap']:.3f} | "
        f"Heart pi_rec {hr['mixture_irt']['mixing_probs_by_condition']['none'][1]:.3f} -> "
        f"{hr['mixture_irt']['mixing_probs_by_condition']['red_heart'][1]:.3f} (GIG={hr['gig_index']:+.4f}) | "
        f"Persona swing={tp['simulator_swing_female_minus_male']:+.3f}"
    )
    ioi_t1 = dossiers["ioi_gpt2_small_26head_circuit_v1"]
    ioi_t4 = dossiers["ioi_gpt2_small_26head_circuit_v1__t4_deploy_gate"]
    print(
        f"  Track C (IOI GPT-2 Small): T1={ioi_t1['overall_grade']}/{ioi_t1['deployment_gate']} | "
        f"T4={ioi_t4['overall_grade']}/{ioi_t4['deployment_gate']} | "
        f"blocked_at={ioi_t1['hard_gate_blocked_at']}"
    )
    print(
        f"  Track D (Stage-0 GSM8K {stage0['n_items_audited']} items): branch={stage0['selected_branch']} | "
        f"G-DINA RMSEA2={cdm['model_fits']['gsm8k_gdina_identity']['rmsea2']:.5f} | "
        f"Patching verdicts={cdm['patching_simulator']['summary_verdicts']}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Zero-Trust WebCrypto-Equivalent CLI Verifier for MI Psychometrics Portal"
    )
    parser.add_argument(
        "--verify-manifest",
        action="store_true",
        help="Verify all MANIFEST_SHA256.json file digests and full-body RFC 8785 JCS receipts",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=PORTAL_ROOT,
        help="Path to atechnique_site/mi-psychometrics directory",
    )
    args = parser.parse_args(argv)
    t0 = time.perf_counter()

    ok, lines = verify_manifest(args.root)
    for line in lines:
        print(line)
    if ok:
        print_metric_summary(args.root)
    elapsed = time.perf_counter() - t0
    print(f"VERDICT: {'ALL CHECKS PASSED' if ok else 'VERIFICATION FAILED'} ({elapsed:.3f}s)")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
