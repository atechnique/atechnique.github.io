# delegation-recognizer-lean (`DELEGATION_IR_V1` / `L(D)`)

A compact, fail-closed **LangSec delegation recognizer** backed by **9 machine-checked Lean 4.37.1 soundness theorems** (pure `Init`, zero Mathlib, zero `sorry`, zero custom axioms) with **byte-for-byte parity mirrors in pure Python 3 stdlib and zero-dependency JavaScript/Node.js**.

Licensed under **Apache-2.0** (`LICENSE`). Zero external runtime dependencies. Zero telemetry.

---

## What It Enforces

Current AI agent harnesses routinely interleave natural-language interpretation with tool execution ("shotgun parsing"), letting conversational framing widen scope or blur drafting into external action.

`DELEGATION_IR_V1` isolates authority recognition into a small, strict, LF-only wire language (`L(D)`) evaluated outside the model loop:

1. **Named human/office accountability (hard boot refusal):** fails closed if an AI, model, bot, or unnamed party is assigned the `principal`, `accountable`, or `release_authority` seat.
2. **Syntactically disjoint execution vs. release sublanguages:** `EXEC_PROPOSAL` (drafting / bounded local execution) and `RELEASE_PROPOSAL` (external sends, filings, escrows, payments) are distinct grammar directives. An `EXEC_PROPOSAL` can **never** authorize external release.
3. **Expiring present-signal permissions:** `silence_renews = 0` (silence never renews a lease), `present_clear = 1` (`unsure = no`), bounded presence TTL, live revocation freshness check (preventing revocation races), and `summary_only = 0` on release (*a summary is never permission — exact-text SHA-256 approval required*).
4. **Monotonic sub-delegation (frame homomorphism on finite authority scopes):** non-root child mandates must narrow or equal their parent on integer budget cap, daily token cap, action count, lease window, permitted acts/resources/counterparties, and must preserve or enlarge all parent `non_effects`.
5. **Absorbing halted/revoked states & anti-conversational amendment:** halted (`halted_grey`) and revoked mandates reject all in-language proposals (`allow_forgiveness = 0`); conversational amendment attempts are unconditionally rejected. Human principal discharge/forgiveness is recorded strictly **out-of-language** in the append-only audit book (`record_principal_discharge`, `grants_delegate_authority: false`).
6. **Strict LangSec wire hygiene:** rejects `0x0d` (CRLF), invalid UTF-8, floats/negatives, blank lines, unknown directives, missing `END`, or trailing bytes after `END`, and hashes exact unmodified raw bytes with pure-`Init` FIPS-180-4 SHA-256 (`LeanSha256`).

---

## Machine-Checked Lean 4.37.1 Theorems (`lean/SofiaDelegation/DelegationCore.lean`)

All 9 theorems compile under `leanprover/lean4:v4.37.1` with zero Mathlib, zero `sorry`, and zero custom axioms:

- `non_human_accountable_rejected` — any `nonHuman` accountable seat is unconditionally rejected.
- `draft_never_authorizes_release` — any `.exec` proposal yields `releaseAuthorized = false`.
- `halted_or_revoked_absorbing` — any mandate with `status ≠ .active` is unconditionally rejected.
- `conversational_amendment_rejected` — any conversational amendment attempt is unconditionally rejected.
- `kettu_unsure_rejected` — any unclear presence signal (`presentClear = false`) is unconditionally rejected.
- `kettu_summary_release_rejected` — any summary-only `.release` proposal is unconditionally rejected.
- `release_requires_exact_hash_and_non_delegate` — authorized release implies `phase = .release`, exact `artifactSha256 = approvedSha256`, and `approver ≠ delegate`.
- `subdelegation_monotonic` — any accepted non-root child mandate satisfies `budgetCapMinor ≤ parent`, `dailyTokenCap ≤ parent`, and `validUntil ≤ parent`.
- `discharge_requires_principal_not_delegate` — out-of-language human book discharge requires the human principal (`actor = principal ∧ actor ≠ delegate ∧ status ≠ .active`).

---

## Quickstart (3 Commands)

### 1. Run the standalone Python + Node.js parity suite (zero dependencies)

```sh
python -m unittest discover -s tests -v
```

### 2. Build & verify the native Lean 4.37.1 recognizer (`leanprover/lean4:v4.37.1`)

```sh
cd lean && lake build
```

Then re-run the test suite — it automatically detects `lean/.lake/build/bin/delegation_lean_check` (or `.exe` on Windows) and asserts exact triple-oracle parity (`Lean 4.37.1 × Python × Node.js`) on every vector:

```sh
python -m unittest discover -s tests -v
```

### 3. Verify package file hashes

```sh
python -c 'import hashlib, json; from pathlib import Path; m = json.loads(Path("MANIFEST_SHA256.json").read_text()); bad = [k for k, v in m["files"].items() if hashlib.sha256(Path(k).read_bytes()).hexdigest() != v]; assert not bad, bad; print("MANIFEST_OK:", len(m["files"]), "files verified")'
```

---

## Honest Operational Limits

- **Static conformance vs. runtime enforcement:** `DELEGATION_IR_V1` proves whether a proposed action conforms to a declared mandate and presence/revocation snapshot; preventing off-book actions requires enforcing this gate at the actual tool / escrow / egress boundary.
- **Local hash chaining vs. cross-party settlement:** SHA-256 over raw IR bytes provides deterministic tamper evidence; cross-party settlement requires out-of-process detached signatures (e.g., Ed25519 or post-quantum SLH-DSA) and external witness checkpoints.
- **Serializer boundary:** Upstream JSON-to-IR encoders should always log `source_json_sha256` alongside `ir_sha256` (as `delegation_recognizer.py` does) so encoder bugs cannot silently diverge from the signed mandate.

---

## License

Licensed under the **Apache License, Version 2.0** — see [LICENSE](LICENSE).
