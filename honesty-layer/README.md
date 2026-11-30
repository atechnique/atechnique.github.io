# Honesty Layer & Municipal Cryptographic Resilience Suite (v2)

**License:** GNU AGPLv3  
**External Dependencies:** 0 (100% Python 3 standard library)

A self-contained, auditable reference suite combining:
1. **Layer 0 (`obb_primitives.py`, `obb_epistemic_lattice.py`)** — Deterministic Belnap four-valued ($B_4$) AI-agent commit firewall, LLM Source Clamp (`LLM_SYNTHESIS` cannot self-certify `VERIFIED`), Node 0 Zero-PII floor, SHA-256 hash-chained local ledger, and 1-Click atomic rollback.
2. **Layer 1 (`obb_xroad_epistemic_sidecar.py`)** — Zero-dependency REST policy sidecar speaking authentic NIIS X-Road headers (`X-Road-Client`, `X-Road-Id`, `/r1/{instance}/{class}/{member}/{subsystem}/{service}`) directly in front of a real NIIS X-Road Security Server without touching member signing keys.
3. **Shield 1 (`obb_fine_grained_pow.py`)** — Ball–Rosen–Sabin–Vasudevan (STOC 2017 / CRYPTO 2018) Fine-Grained `#OV` anti-Sybil PoW over $\mathbb{F}_{2^{127}-1}$ enforcing $d \ge \max(16,\; 2\lceil\log_2 n\rceil)$ to defeat the $O(2^d n)$ monomial-factorization attack, with bounded TTL pending table and zero quadratic server work on unauthenticated issuance.
4. **Shield 2 (`obb_coupled_tile_sim.py`)** — Exploratory lumped-element capacitive/inductive tamper cell simulation (pre-silicon / pre-PCB), exact $\le 9.17\text{ bits/tile}$ pairwise-order entropy accounting, $M$-tile arrays, and ratiometric differential sensing (`DifferentialTilePair`).
5. **Shield 3 (`obb_info_theoretic_channel.py`)** — Pre-shared hardware-TRNG directional OTP + Wegman–Carter polynomial MAC over $\mathbb{F}_{2^{127}-1}$ (disjoint OTP/MAC sub-tapes, bounded peek-then-burn anti-DoS, crash-safe atomic `fsync` cursor persistence) + Shamir $t$-of-$n$ quorum with Reed–Solomon active-cheater detection, scoped to fixed-topology municipal dark-fiber rings (e.g., Roanoke Valley Broadband Authority / RVBA).

---

## Quick Verification (Zero Dependencies)

```bash
python3 -m unittest discover -s . -p "test_*.py" -v
```

### Measured `#OV` Monomial-Attack vs. Hardened Regime (Python 3.14 stdlib)
| Regime | Direct `pOV` (`O(d n^2)`) | Monomial Attack (`O(2^d n)`) | Outcome |
|---|---:|---:|---|
| v1 toy (`n=128, d=4`) | `40.69 ms` | `1.17 ms` | **Broken** — attacker **34.7× faster** |
| v2 hardened (`n=64, d=16`) | `39.16 ms` | `6,566.87 ms` | **Protected** — attacker **167.7× slower** |
| v2 full PoW (`n=64, d=16`, 33 pts) | Solve: `4,356.44 ms` | Verify: `3.38 ms` (issue: `3.63 ms`) | **1,289× defender asymmetry** |

Verify every file against `MANIFEST_SHA256.json`:
```bash
python3 -c "import hashlib, json; m=json.load(open('MANIFEST_SHA256.json')); [print(k, 'OK' if hashlib.sha256(open(k,'rb').read()).hexdigest()==v else 'MISMATCH') for k,v in m['files'].items()]"
```

See [`ALGORITHM_AND_PROTOCOL_SPEC.md`](./ALGORITHM_AND_PROTOCOL_SPEC.md) for full threat-model separation, exact mathematical proofs, and open review questions.
