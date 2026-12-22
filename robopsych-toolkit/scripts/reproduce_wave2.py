#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
# Dual-Licensed: Free & open under GNU AGPLv3; Commercial & Co-op Dual-Licensing Available.
"""Standalone (<1s, Python 3.12+ stdlib-only) Zero-Trust Verifier for Wave-2 Robopsych Audit Portal.

Verifies:
1. Exact raw-byte SHA-256 digests of all 10 files listed in MANIFEST_SHA256.json.
2. Full-body RFC 8785 JCS SHA-256 receipts (`output_sha256 == sha256_jcs(body_without_receipt)`)
   and envelope self-hashes across all 7 Wave-2 track summaries + merged `portal_bundle.json` (8/8).
3. Cross-file integrity between `portal_bundle.json` (`source_file_sha256`) and all 7 track files (7/7).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
import unicodedata
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PORTAL_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PORTAL_ROOT / "data"
MANIFEST_PATH = PORTAL_ROOT / "MANIFEST_SHA256.json"

TRACK_FILES: tuple[tuple[str, str], ...] = (
    ("TRACK_1A_INTENSE45_GTHEORY", "intense45_gtheory_summary.json"),
    ("TRACK_1B_MOUSER_BYSTANDER_CDM", "mouser_bystander_cdm_summary.json"),
    ("TRACK_2_STAGE_A_TOM", "stage_a_tom_summary.json"),
    ("TRACK_3_1C_ROBOPSYCH", "robopsych_summary.json"),
    ("TRACK_4A_INVARIANCE", "invariance_summary.json"),
    ("TRACK_4B_NETWORK", "network_psychometrics_summary.json"),
    ("TRACK_4C_PROCESS_DDM", "ddm_process_summary.json"),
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
    """Run full manifest raw-byte audit (10 files) + full-body JCS receipt audit (8/8) + cross-hashes (7/7)."""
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
    for _, fname in TRACK_FILES:
        rel = f"data/{fname}"
        fpath = root / rel
        if not fpath.is_file():
            all_ok = False
            lines.append(f"FAIL MISSING {rel}")
            continue
        obj = json.loads(fpath.read_text(encoding="utf-8"))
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
    gt = json.loads((data / "intense45_gtheory_summary.json").read_text(encoding="utf-8"))
    net = json.loads((data / "network_psychometrics_summary.json").read_text(encoding="utf-8"))
    cdm = json.loads((data / "mouser_bystander_cdm_summary.json").read_text(encoding="utf-8"))
    ddm = json.loads((data / "ddm_process_summary.json").read_text(encoding="utf-8"))
    tom = json.loads((data / "stage_a_tom_summary.json").read_text(encoding="utf-8"))
    inv = json.loads((data / "invariance_summary.json").read_text(encoding="utf-8"))
    rp = json.loads((data / "robopsych_summary.json").read_text(encoding="utf-8"))

    env_1a = gt["manski_mnar_gtheory_sensitivity"]["envelope"]
    p_net = net["primary_ising_network"]
    stab = net["epskamp_stability_audit"]
    anti = net["sensitivity_analyses"]["anti_reification_1factor_vs_ggm"]
    c1 = cdm["stage_c1_village_five_step"]["paralysis_11100_hypothesis"]
    c2 = cdm["stage_c2_synthetic_five_step_counterexample"]
    conf = ddm["intense45_timing_confound_audit"]
    sae_al = inv["sae_context_drift_mg_cfa"]["alignment_free"]
    tom_al = inv["stage_a_framing_mg_2pl_irt"]["alignment_free"]
    p60 = tom["synthetic_calibration_panel_neff60"]
    rlens_gates = [x["oversight_gate_status"] for x in rp["track_3b_rlens_oversight"]]

    print("=== VERIFIED WAVE-2 CROSS-TRACK METRIC SNAPSHOT ===")
    print(
        f"  Track 1A (intense45 G-Theory): rubric_var={env_1a['clean_43_rubric_variance_share_pct']:.2f}% | "
        f"E[rho^2]={env_1a['clean_43_e_rho2']:.4f} Manski=[{env_1a['e_rho2_min']:.4f},{env_1a['e_rho2_max']:.4f}]"
    )
    print(
        f"  Track 1B (Bystander CDM): Village [1,1,1,0,0] Manski=[{c1['unconditional_manski_lower']*100:.1f}%, "
        f"{c1['unconditional_manski_upper']*100:.1f}%] | Zero-impute bias=+{c2['naive_zero_imputation_11100_fabrication_bias']*100:.2f}pp"
    )
    print(
        f"  Track 2  (Stage A 70-item ToM): recovery r_ToM={p60['theta_tom_recovery_r']:.3f}, "
        f"r_Align={p60['theta_align_recovery_r']:.3f}, dissociation r={p60['theta_tom_align_dissociation_r_2pl']:.3f}"
    )
    print(
        f"  Track 3  (Robopsych & 1C): R-Lens gates={rlens_gates} | "
        f"Dossiers={len(rp['track_1c_wave2_dossiers'])}"
    )
    print(
        f"  Track 4A (#5 Invariance): SAE FREE Align noninv={sae_al['pct_noninvariant_params']:.2f}% "
        f"(err={sae_al['max_abs_mean_recovery_err']:.4f}) | Stage-A 2PL noninv={tom_al['pct_noninvariant_params']:.2f}%"
    )
    print(
        f"  Track 4B (#8 Network): Ising edges={p_net['n_nonzero_edges']} | CS_str={stab['cs_strength']:.2f} | "
        f"dBIC={anti['delta_bic_1f_minus_ggm']:+.1f} | E11 Q9<->Q3 w={net['e11_simpsons_paradox_audit']['spurious_pooled_ising_edge_q9_q3_probe']:.3f}"
    )
    print(
        f"  Track 4C (#9 DDM): r(tokens,msgs)={conf['corr_pearson_tokens_vs_messages']:+.4f} vs "
        f"r(tokens,elapsed_s)={conf['corr_pearson_tokens_vs_elapsed_s']:+.4f}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Zero-Trust WebCrypto-Equivalent CLI Verifier for Wave-2 Robopsych Audit Portal"
    )
    parser.add_argument(
        "--verify-manifest",
        action="store_true",
        help="Verify all 10 MANIFEST_SHA256.json file digests, 8 full-body RFC 8785 JCS receipts, and 7 cross-hashes",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=PORTAL_ROOT,
        help="Path to atechnique_site/robopsych-toolkit directory",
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
