# Honesty Layer & Municipal Cryptographic Resilience Suite (v2)

**License:** GNU AGPLv3 (all Python reference modules, shipped in `LICENSE`; companion documentation/specs `CC-BY-4.0`)  
**External Dependencies:** 0 (100% Python 3 standard library)

A self-contained, auditable reference suite combining:
1. **Layer 0 (`obb_primitives.py`, `obb_epistemic_lattice.py`)** — In-process Belnap four-valued ($B_4$) AI-agent commit firewall (full 4×4 evidence-set join with single-lane membership across `verified_state`, `staged_unconfirmed`, `falsified_state`, and `quarantined_conflicts`), LLM Source Clamp under trusted-labelling (`source_kind` assigned by a trusted host harness outside the agent's control so `LLM_SYNTHESIS` cannot self-certify `VERIFIED`), PII denylist tripwire (JS in `index.html` and Python `ObbSafetyFloor` ship identical denylists; bare `name`/`address` keys, unformatted numeric strings, and encoded/obfuscated PII such as base64 are outside tripwire scope — layer strict per-service allowlists in production), in-process SHA-256 hash-chained audit ledger, and in-process 1-Click atomic rollback.
2. **Layer 1 (`obb_xroad_epistemic_sidecar.py`)** — Zero-dependency policy library for an X-Road REST sidecar speaking authentic NIIS X-Road headers (`X-Road-Client`, `X-Road-Service`, `X-Road-Id`, `/r1/{instance}/{class}/{member}/{subsystem}/{service}`) ahead of a real NIIS X-Road Security Server without touching member signing keys (optional `caller_source_policy` binding; rejects duplicate case headers, `..` paths, post-quarantine conflicts, and staged `UNKNOWN` egress onto subjects in `quarantined_conflicts` or `falsified_state`; returns `SidecarDecision`, not an HTTP server).
3. **Shield 1 (`obb_fine_grained_pow.py`)** — Ball–Rosen–Sabin–Vasudevan (STOC 2017 / CRYPTO 2018) Fine-Grained `#OV` anti-Sybil PoW over $\mathbb{F}_{2^{127}-1}$ enforcing $d \ge \max(16,\; 2\lceil\log_2 n\rceil)$ (e.g., $n=512 \to d=18$, $n=1024 \to d=20$) to defeat the $O(2^d n)$ monomial-factorization attack, with strict $K = 1$ single-challenge epoch issuance by default (`epoch_max_issued = 1`, `epoch_max_verified = 1`), bounded TTL pending table, and zero quadratic server work on unauthenticated issuance.
4. **Shield 2 (`obb_coupled_tile_sim.py`)** — Exploratory lumped-element capacitive/inductive tamper cell simulation (pre-silicon / pre-PCB; external hardware review sought), $\le 9.17\text{ bits/tile}$ pairwise-order combinatorial entropy upper bound, $M$-tile arrays ($\le 146.72\text{ bits}$ raw ceiling at $M=16$), and ratiometric differential sensing (`DifferentialTilePair`).
5. **Shield 3 (`obb_info_theoretic_channel.py`)** — Pre-shared hardware-TRNG directional pad reserving the final `32 B` for cursor HMAC-SHA256 authentication and partitioning the remaining usable tape into `87.5%` OTP (`~875 GB` on 1 TB) + `12.5%` Wegman–Carter MAC (`~125 GB` on 1 TB; `~9,357.9` single-direction years under the OTP-only `512 B/msg` convention where `32 B` MAC keys are charged separately to the MAC tape, excluding framing/bidirectional pairing), unconditional wire security given cursor/state integrity, persistent global per-pad `q_max = 3` failure lock (`<= 3k/(p-1)` forgery degradation across the entire pad), pre-burn OTP peek + full receiver validation, fail-closed HMAC-authenticated JSON + `.monotonic` counter (single-file defense in same-dir mode; whole-directory rollback protection requires separate-trust-domain `counter_path`; `initialize=True` operator-only), monotonic bounded-gap `seq_no`, + Shamir $t$-of-$n$ quorum with Reed–Solomon check when $> t$ shares are presented, scoped to fixed-topology municipal dark-fiber rings (e.g., Roanoke Valley Broadband Authority / RVBA).

---

## Quick Verification (Zero Dependencies)

```bash
python3 -m unittest discover -s . -p "test_*.py" -v
```

### Single-Machine Microbenchmark (`#OV` Monomial Attack vs. Hardened Regime; Unverified-From-Packet Absolute Timings)
| Regime | Direct `pOV` (`O(d n^2)`) | Monomial Attack (`O(2^d n)`) | Outcome |
|---|---:|---:|---|
| v1 toy (`n=128, d=4`) | `40.69 ms` | `1.17 ms` | **Broken** — attacker **34.8× faster** |
| v2 hardened (`n=64, d=16`) | `39.16 ms` | `6,566.87 ms` | **Protected** — attacker **167.7× slower** |
| v2 full PoW (`n=64, d=16`, 33 pts) | Solve: `4,356.44 ms` | Verify: `3.38 ms` (issue: `3.63 ms`) | **1,289× defender asymmetry** |

*Note on absolute timings & solve overhead:* Absolute millisecond measurements above are single-machine Python 3.14 observations outside this verification packet (`UNVERIFIED` cross-host); full client `solve_ov_challenge()` time (`4,356.44 ms`) exceeds `33 × 39.16 ms ≈ 1,292 ms` because it also constructs all `33` blinded `(U_0 + k R_U, V_0 + k R_V)` curve matrices in Python nested loops alongside direct `evaluate_pov` calls. Note also that the `v2` regression suite (`test_honesty_layer_v2.py`, `26` test methods) tests every Round-1, Round-2, and Round-3 remediation deterministically across clean extractions (`LICENSE` shipped alongside all modules).

Verify every file against `MANIFEST_SHA256.json`:
```bash
python3 -c "import hashlib, json; m=json.load(open('MANIFEST_SHA256.json')); [print(k, 'OK' if hashlib.sha256(open(k,'rb').read()).hexdigest()==v else 'MISMATCH') for k,v in m['files'].items()]"
```

See [`ALGORITHM_AND_PROTOCOL_SPEC.md`](./ALGORITHM_AND_PROTOCOL_SPEC.md) for full threat-model separation, exact mathematical proofs, and open review questions.
