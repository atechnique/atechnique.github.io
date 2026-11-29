#!/usr/bin/env python3
"""Standalone <1s Verification Script for PARHDM Dossier #009 (Superman vs. Goku Epistemology)."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
AUDIT_ROOT = HERE.parent
MANIFEST_PATH = AUDIT_ROOT / "MANIFEST_SHA256.json"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_manifest() -> int:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    files = manifest.get("files", {})
    checked = 0
    for rel, meta in files.items():
        expected = meta["sha256"] if isinstance(meta, dict) else meta
        target = AUDIT_ROOT / rel
        if not target.exists():
            raise FileNotFoundError(f"Missing artifact: {rel}")
        actual = sha256_file(target)
        if actual != expected:
            raise AssertionError(f"SHA-256 mismatch on {rel}: {actual} != {expected}")
        checked += 1
    return checked


def verify_numerical_parity() -> dict:
    # Find dreamllm research module dynamically across checkout or standalone audit extraction
    candidates = [
        AUDIT_ROOT.parents[2] / "research" / "superman-vs-goku",
        AUDIT_ROOT.parents[1] / "research" / "superman-vs-goku",
    ]
    research_dir = next((p for p in candidates if (p / "mayo_severity.py").exists()), None)
    summary = json.loads((AUDIT_ROOT / "data" / "audit_summary.json").read_text(encoding="utf-8"))
    if research_dir is None:
        return {
            "mode": "manifest_and_summary_only",
            "n_qc": summary["sample_counts"]["qc_passed"],
            "r2": summary["parhdm_7_weapons"]["ols_delta_logit"]["r2"],
        }
    if str(research_dir) not in sys.path:
        sys.path.insert(0, str(research_dir))
    import mayo_severity  # noqa: E402

    live = mayo_severity.run_full_mayo_and_parhdm_audit(AUDIT_ROOT / "data" / "verified_respondents_qc.csv")
    assert abs(live["parhdm_7_weapons"]["ols_delta_logit"]["r2"] - summary["parhdm_7_weapons"]["ols_delta_logit"]["r2"]) < 1e-9
    assert abs(live["mayo_severity_audits"]["escape_hatch_effect"]["sev_claim_warranted"] - summary["mayo_severity_audits"]["escape_hatch_effect"]["sev_claim_warranted"]) < 1e-6
    return {
        "mode": "full_mayo_parhdm_recompute",
        "n_qc": live["sample_counts"]["qc_passed"],
        "r2": live["parhdm_7_weapons"]["ols_delta_logit"]["r2"],
    }


if __name__ == "__main__":
    n_files = verify_manifest()
    res = verify_numerical_parity()
    print(f"REPRODUCE_OK | manifest_files={n_files} | mode={res['mode']} | N_qc={res['n_qc']} | R2={res['r2']:.4f}")
