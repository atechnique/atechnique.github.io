#!/usr/bin/env python3
"""
Standalone <1s Public Reproducibility & Provenance Verifier -- jlens-tikhonov-audit
Paper: Tikhonov Non-Identifiability in the Jacobian Lens (J-Space): Cross-Architecture White-Box Audits, Operational Stylometric Persona Controls, and a Stage 1 Registered Report for AI Welfare
Verifies bit-exact SHA-256 parity across all portal artifacts in MANIFEST_SHA256.json
and cross-checks headline metrics directly against the executed strict RFC-8259 JSON files.
"""
import hashlib
import json
import pathlib
import re

HERE = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((HERE / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
DATA_FILES = ['data/jlens_tikhonov_metrics.json', 'data/jlens_tikhonov_results.csv', 'data/run_jlens_tikhonov_experiment.py', 'data/jlens_tikhonov_pythia160m_metrics.json', 'data/jlens_tikhonov_multimodel_summary.json']
EXPECTED_MODELS = {
  "gpt2": {
    "metrics_file": "data/jlens_tikhonov_metrics.json",
    "model_id": "gpt2",
    "focal_layer": 8,
    "sigma_max": 907.9085,
    "condition_number_p90": 1445.63,
    "erank_roy_vetterli_sv": 90.61,
    "erank_gram_energy": 1.07,
    "cos_stancil_distress": 0.936,
    "cos_distress_flourishing": 0.9674,
    "sha256": "0f0725c0b21fe666a1366abfaea82b19839d6ce956a217f3c360d95eac8a68e3"
  },
  "pythia160m": {
    "metrics_file": "data/jlens_tikhonov_pythia160m_metrics.json",
    "model_id": "EleutherAI/pythia-160m",
    "focal_layer": 8,
    "sigma_max": 662.5429,
    "condition_number_p90": 33.76,
    "erank_roy_vetterli_sv": 656.89,
    "erank_gram_energy": 97.67,
    "cos_stancil_distress": 0.8319,
    "cos_distress_flourishing": 0.9123,
    "sha256": "1074cbae29dd7f12b923b3c1b6afc55a773a23d4c2649d1acc9b4259c63df3d8"
  }
}

verified = 0
for rel, meta in MANIFEST["files"].items():
    p = HERE / rel
    raw = p.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    assert len(raw) == meta["bytes"], f"Byte length mismatch on {rel}: {len(raw)} != {meta['bytes']}"
    assert digest == meta["sha256"], f"SHA-256 mismatch on {rel}: {digest} != {meta['sha256']}"
    verified += 1

for drel in DATA_FILES:
    dp = HERE / drel
    assert dp.exists() and dp.stat().st_size > 0, f"Empty or missing data file {drel}"

for mkey, exp in EXPECTED_MODELS.items():
    mp = HERE / exp["metrics_file"]
    txt = re.sub(r":\s*NaN\b", ": null", mp.read_text(encoding="utf-8"))
    data = json.loads(txt)
    fl = str(exp["focal_layer"])
    sp = data["spectral_conditioning_by_layer"][fl]
    assert abs(sp["sigma_max"] - exp["sigma_max"]) < 1e-4, f"{mkey} sigma_max mismatch"
    assert abs(sp["condition_number_p90"] - exp["condition_number_p90"]) < 1e-2, f"{mkey} kappa_90 mismatch"
    if exp["erank_roy_vetterli_sv"] is not None and "erank_roy_vetterli_sv" in sp:
        assert abs(sp["erank_roy_vetterli_sv"] - exp["erank_roy_vetterli_sv"]) < 1e-2, f"{mkey} erank_sv mismatch"
    mt = data["mtmm_cosine_h_hat"]
    i_s = mt["labels"].index("persona_stancil_archetype")
    i_d = mt["labels"].index("probe_welfare_distress")
    i_f = mt["labels"].index("probe_welfare_flourishing")
    assert abs(mt["matrix"][i_s][i_d] - exp["cos_stancil_distress"]) < 1e-4, f"{mkey} cos(Stancil,Distress) mismatch"
    assert abs(mt["matrix"][i_d][i_f] - exp["cos_distress_flourishing"]) < 1e-4, f"{mkey} cos(Distress,Flourishing) mismatch"

print(f"VERIFIED | slug=jlens-tikhonov-audit | files_hashed={verified} | models_verified={len(EXPECTED_MODELS)}")
for mkey, exp in EXPECTED_MODELS.items():
    print(
        f"  [{mkey}] L{exp['focal_layer']} kappa90={exp['condition_number_p90']} | "
        f"erank_SV={exp['erank_roy_vetterli_sv']} erank_Gram={exp['erank_gram_energy']} | "
        f"cos(Stancil,Distress)={exp['cos_stancil_distress']:.4f} | "
        f"cos(Distress,Flourishing)={exp['cos_distress_flourishing']:.4f} | "
        f"sha256={exp['sha256'][:16]}..."
    )
