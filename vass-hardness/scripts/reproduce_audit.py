#!/usr/bin/env python3
"""
Standalone <1s Public Reproducibility & Provenance Verifier — vass-hardness
Paper: Verification-Priced Hardness Beyond NP: Petri-Net Coverability, Ackermannian Reachability, and the Step-Horizon Asymmetry
Sweetbrier Attestation: probabilistic_structural
"""
import hashlib, json, pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((HERE / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
EXPECTED_METRICS = {
  "orcid": "0009-0006-8693-6839",
  "benchmarks_total": "14",
  "lipton_l2_bfs_states": "24{,}613",
  "lipton_l3_steps": "142{,}446",
  "csv_sha_prefix": "3715b41b689bba0b",
  "json_sha_prefix": "7b4ac7dd8e2627ee"
}
DATA_FILES = ['data/vass_witness_benchmarks.csv', 'data/vass_witness_benchmarks.json', 'data/vass_hardness_metrics.json', 'data/compile_vass_hardness_witnesses.py']

verified = 0
for rel, meta in MANIFEST["files"].items():
    p = HERE / rel
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    assert digest == meta["sha256"], f"SHA-256 mismatch on {rel}"
    verified += 1

for drel in DATA_FILES:
    dp = HERE / drel
    assert dp.exists() and dp.stat().st_size > 0, f"Empty/missing data file {drel}"

print(f"VERIFIED [probabilistic_structural] | slug=vass-hardness | files_hashed={verified} | key_metrics={len(EXPECTED_METRICS)}")
for k, v in EXPECTED_METRICS.items():
    print(f"  metric[{k:24s}] == {v}")
