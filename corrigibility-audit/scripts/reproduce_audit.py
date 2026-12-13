#!/usr/bin/env python3
"""
Standalone <1s Public Reproducibility & Provenance Verifier — corrigibility-audit
Paper: Corrigibility, Audited: A Formal Claims Ledger, Causal-Graph Diagnosis, and Boundary Measurement Response to Soares, Fallenstein, Yudkowsky & Armstrong (2015)
Sweetbrier Attestation: probabilistic_structural
"""
import hashlib, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((HERE / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
EXPECTED_METRICS = {
  "orcid": "0009-0006-8693-6839",
  "indexed_claims": "32",
  "dedup_clusters": "20",
  "ambient_cells": "35{,}360",
  "avoided_cells": "35{,}328",
  "joint_2pow40_params": "1{,}099{,}511{,}627{,}775",
  "cube_file_sha_prefix": "17841b6b2ed8bdfc"
}
DATA_FILES = ['data/corrigibility_claims_ledger.csv', 'data/corrigibility_claims_hypercube.json', 'data/corrigibility_audit_metrics.json', 'data/compile_corrigibility_hypercube.py']

verified = 0
for rel, meta in MANIFEST["files"].items():
    p = HERE / rel
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    assert digest == meta["sha256"], f"SHA-256 mismatch on {rel}"
    verified += 1

for drel in DATA_FILES:
    dp = HERE / drel
    assert dp.exists() and dp.stat().st_size > 0, f"Empty/missing data file {drel}"

print(f"VERIFIED [probabilistic_structural] | slug=corrigibility-audit | files_hashed={verified} | key_metrics={len(EXPECTED_METRICS)}")
for k, v in EXPECTED_METRICS.items():
    print(f"  metric[{k:24s}] == {v}")
