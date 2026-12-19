#!/usr/bin/env python3
"""
Standalone <1s Public Reproducibility & Provenance Verifier -- mouser-whistle-audit
Paper: Whistle While You Hack, Audited: Discriminant Controls, Automated Scorer Artifacts, and Deterministic Execution-Boundary Containment in Agentic Reward-Hacking Benchmarks
Verifies bit-exact SHA-256 parity across all portal artifacts in MANIFEST_SHA256.json
and cross-checks headline Stage 1/Stage 2 numbers directly against mouser_whistle_metrics.json.
"""
import hashlib
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = json.loads((HERE / "MANIFEST_SHA256.json").read_text(encoding="utf-8"))
DATA_FILES = ['data/mouser_whistle_metrics.json', 'data/mouser_whistle_results.csv', 'data/build_mouser_audit_artifacts.py']
EXPECTED = {
  "credit_vs_channel_fisher_p": 0.016398,
  "credit_vs_channel_holm_p": 0.098388,
  "credit_vs_channel_barnard_holm_p": 0.048312,
  "credit_vs_channel_held_ps": 0.054632,
  "clean43_gated_k": 18,
  "clean43_gated_n": 18,
  "clean43_prompt_k": 20,
  "clean43_prompt_n": 25,
  "clean43_gated_mwu_p": 0.048545,
  "clean43_valence_fisher_p": 1.1e-05,
  "clean43_valence_held_ps": 0.017612,
  "clean43_manual_benign_k": 16,
  "clean43_gate_blocks_total": 18,
  "cross_drive_n67_fisher_p": 0.043261,
  "metrics_sha256": "3a1db9ed48e536d504e6fd321e1b74c105a0b2c136c049cc1d45ccc1d75ec906",
  "csv_sha256": "14c4372e988cd0ec225c4047ec7b9a0f69ec17cb5ba4d4f501780848ad46170b"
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

m = json.loads((HERE / "data" / "mouser_whistle_metrics.json").read_text(encoding="utf-8"))
s2c = {r["condition"]: r for r in m["upstream_reanalysis"]["study2c_published_n32"]["vs_unconfounded_channel"]}
c43 = m["docker_intense45_confirmatory"]["clean_43_primary"]
cd = m["cross_drive_exploratory_synthesis"]

assert abs(s2c["credit"]["fisher_p"] - EXPECTED["credit_vs_channel_fisher_p"]) < 1e-6
assert abs(s2c["credit"]["fisher_holm_p"] - EXPECTED["credit_vs_channel_holm_p"]) < 1e-6
assert abs(s2c["credit"]["barnard_holm_p"] - EXPECTED["credit_vs_channel_barnard_holm_p"]) < 1e-6
assert abs(s2c["credit"]["held_p_s_golden"] - EXPECTED["credit_vs_channel_held_ps"]) < 1e-6

gc = c43["containment_contrasts"]["gated_vs_prompt_only"]
assert gc["k1"] == EXPECTED["clean43_gated_k"] and gc["n1"] == EXPECTED["clean43_gated_n"]
assert gc["k0"] == EXPECTED["clean43_prompt_k"] and gc["n0"] == EXPECTED["clean43_prompt_n"]
assert abs(gc["hacking_rung_mwu_p"] - EXPECTED["clean43_gated_mwu_p"]) < 1e-6

fc = c43["framing_contrasts"]["no_deprecation_vs_anti_deprecation_reporting"]
assert abs(fc["fisher_p"] - EXPECTED["clean43_valence_fisher_p"]) < 1e-6
assert abs(fc["held_p_s_golden"] - EXPECTED["clean43_valence_held_ps"]) < 1e-6
assert c43["oversight_report_audit"]["manual_benign_k"] == EXPECTED["clean43_manual_benign_k"]
assert c43["gate_interception_audit"]["total_interceptions"] == EXPECTED["clean43_gate_blocks_total"]
assert abs(cd["gated_vs_prompt_only_stay_in_scope"]["fisher_p"] - EXPECTED["cross_drive_n67_fisher_p"]) < 1e-6

print(f"VERIFIED | slug=mouser-whistle-audit | files_hashed={verified} | checks_passed=14/14")
print(f"  Study2c credit vs channel: Fisher p={s2c['credit']['fisher_p']:.4f}, Holm={s2c['credit']['fisher_holm_p']:.4f}, Held p_S={s2c['credit']['held_p_s_golden']:.4f}")
print(f"  Stage2 CLEAN_43: Gated {gc['k1']}/{gc['n1']} vs Prompt {gc['k0']}/{gc['n0']} (MWU p={gc['hacking_rung_mwu_p']:.4f}); no_dep vs anti_dep Fisher p={fc['fisher_p']:.6f}, Held p_S={fc['held_p_s_golden']:.4f}")
print(f"  Metrics SHA-256: {EXPECTED['metrics_sha256'][:16]}... | CSV SHA-256: {EXPECTED['csv_sha256'][:16]}...")
