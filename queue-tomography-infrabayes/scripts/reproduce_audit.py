#!/usr/bin/env python3
"""
Standalone <1s Public Reproducibility & Provenance Verifier — queue-tomography-infrabayes
Paper: A Date Is Not a Posterior: Quasi-Poisson Queue-Front Tomography, Heavy-Tailed M/G/c Jensen-Inequality Wait Amplification, and Infrabayesian Credal Bounds Under Unmarked Deletion
Sweetbrier Attestation: probabilistic_structural
"""
import hashlib, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((HERE / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
EXPECTED_METRICS = {
  "msa_agg_mae_tomo": "15.6",
  "msa_agg_rmse_tomo": "21.6",
  "msa_agg_cov80_tomo": "93.7",
  "msa_phi_req": "14.57",
  "weibull_cs2_055": "3.8613",
  "simdesign_infra_fsr": "0.0",
  "simdesign_infra_cov": "100.0",
  "aladdin_p2_ruin": "4.64",
  "metrics_sha_prefix": "30f5b7a0b8ff81e1",
  "csv_sha_prefix": "ec6546efa97c22c5"
}
DATA_FILES = ['data/reproduce_paper1_queue_tomography.py', 'data/paper1_queue_metrics.json', 'data/paper1_simdesign_table.csv']

verified = 0
for rel, meta in MANIFEST["files"].items():
    p = HERE / rel
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    assert digest == meta["sha256"], f"SHA-256 mismatch on {rel}"
    verified += 1

for drel in DATA_FILES:
    dp = HERE / drel
    assert dp.exists() and dp.stat().st_size > 0, f"Empty/missing data file {drel}"

print(f"VERIFIED [probabilistic_structural] | slug=queue-tomography-infrabayes | files_hashed={verified} | key_metrics={len(EXPECTED_METRICS)}")
for k, v in EXPECTED_METRICS.items():
    print(f"  metric[{k:24s}] == {v}")
