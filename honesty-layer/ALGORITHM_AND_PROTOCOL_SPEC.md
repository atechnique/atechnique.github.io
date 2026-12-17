# Algorithm & Protocol Specification — Municipal Cryptographic Resilience & Epistemic Commit Firewall (v2)

**Status:** Pre-outreach engineering specification & Round-1 remediation release  
**Date:** December 14, 2026  
**Authors / Collaborators:** Christopher Duguay (`A Technique` / Sweetbrier — Belnap Epistemic Firewall, Fine-Grained `#OV` Anti-Sybil PoW, IT-Channel & X-Road Sidecar policy library; Python modules licensed `GNU AGPLv3` in `LICENSE`, specification/HTML docs `CC-BY-4.0`); exploratory 3×3 `νMOS` capacitive tamper cell design (pre-PCB simulation; external hardware review sought)  
**Target Review Audiences:** Stephen A. Weis (`saweis.net` / Anthropic Secure Frameworks), Cryptography Incident Review Group (`cirg.org`), Roanoke Valley Broadband Authority (`RVBA`) dark-fiber stakeholders, and NIIS / X-Road interoperability architects.

---

## 0. Threat-Model Separation (The "No-Conflation" Table)

A core rule of this architecture is **never conflating cryptographic threat models**. Standard production integrity (SHA-256 / X-Road PKI), conditional in-`P` fine-grained anti-Sybil friction (`#OV`), unconditional information-theoretic dark-fiber transport (`OTP + Wegman–Carter + Shamir`), and exploratory physical-layer tamper sensing occupy distinct layers with distinct assumptions:

| Layer | Mechanism | Exact Assumption | Survives Practical `P = NP` (*Algorithmica*)? | Operational Role |
|---|---|---|---|---|
| **Layer 0: Epistemic & Scope Firewall** (`obb_epistemic_lattice`) | Belnap $B_4$ lattice, LLM source clamp (under trusted-labelling assumption), PII denylist tripwire, in-process 1-Click atomic rollback | Deterministic policy logic (non-cryptographic; `source_kind` assigned by trusted host harness outside agent control; in-process SHA-256 ledger) | **Yes** (policy invariants are structural, not cryptographic) | Stops AI agents from self-certifying guesses, clobbering locked fields, or pushing denylisted PII onto the wire |
| **Layer 1: Production Federated Interop** (NIIS X-Road Sidecar) | Zero-dependency policy library for a REST sidecar ahead of NIIS X-Road Security Server (`X.509` / `PKCS#11` HSM / `ASiC-E` / `RFC-3161` TSA + NIIS NIST-PQC migration path) | Classical / Post-Quantum computational hardness (RSA/ECDSA or ML-KEM/ML-DSA + SHA-256) | **No** (PKI, PQC, and SHA-256 preimage/collision break under practical `P = NP`) | Production cross-organization interoperability today; Layer 0 policy library gates requests before Security Server signing |
| **Layer 2: Fine-Grained `#OV` Anti-Sybil Speed Bump** (Shield 1) | Ball–Rosen–Sabin–Vasudevan (STOC 2017 / CRYPTO 2018) `#OV` polynomial evaluation over $\mathbb{F}_{2^{127}-1}$ with $d \ge \max(16,\; 2\lceil\log_2 n\rceil)$ and default $K=1$ | **Conditional** in-`P` fine-grained `#OV` time lower bound ($\Omega(n^{2-o(1)})$). *Note: `P = NP` refutes SETH; `#OV` survives only if OVC / `#OV` stays hard in `P`* | **Conditional** (polynomial anti-Sybil gap only; survives OWF/hash collapse if `#OV` stays quadratic) | Zero-CAPTCHA, PII-denylist public-form rate limiting (replaces Google reCAPTCHA) |
| **Layer 3: Information-Theoretic Dark-Fiber Channel** (Shield 3) | In-person pre-shared hardware-TRNG SSDs + Vernam OTP + Wegman–Carter polynomial MAC over $\mathbb{F}_{2^{127}-1}$ + Shamir $t$-of-$n$ / IT-VSS | **Unconditional** wire confidentiality & bilateral integrity given physical drive custody & cursor integrity (`FileBackedPadStore` uses HMAC-SHA256 + `.monotonic` counter for local cursor authentication) | **Yes (Unconditional wire layer)** | Extreme-resilience backbone for fixed-topology regional municipal dark-fiber rings (e.g., 5–20 RVBA anchor institutions) |
| **Layer 4: Physical-Layer Tamper Cell** (Shield 2 — Exploratory) | Lumped-element `3×3` `νMOS` floating-gate charge-sharing cell + multi-tile pairwise-order PUF array | Physical probe/decapsulation capacitance perturbation | **Yes** (physical layer, independent of complexity class) | Exploratory pre-silicon / pre-PCB hardware research simulation (external hardware review sought); open engineering questions below |

---

## 1. Algorithm Note 1 — Shield 1: Fine-Grained `#OV` Anti-Sybil PoW (`obb_fine_grained_pow`)

### 1.1 Literature Lineage & Exact Mathematical Definition
Anchored to:
* Ball, Rosen, Sabin, and Vasudevan, **"Average-Case Fine-Grained Hardness"** (*STOC 2017*), and
* Ball, Rosen, Sabin, and Vasudevan, **"Proofs of Work from Worst-Case Assumptions"** (*CRYPTO 2018*).

Let $p = 2^{127} - 1$ (127-bit Mersenne prime, $\mathbb{F}_p$). Given two matrices $U, V \in \mathbb{F}_p^{n \times d}$, define the counting Orthogonal Vectors polynomial:
$$p_{\text{OV}}(U, V) \;=\; \sum_{i=1}^{n} \sum_{j=1}^{n} \prod_{\ell=1}^{d} \bigl(1 - U_{i,\ell} V_{j,\ell}\bigr) \pmod{p}$$

### 1.2 Critical v1 Vulnerability Fixed: The $O(2^d n)$ Monomial-Factorization Cheat
In v1, the Python default used $d = 4$ (and the browser demo hardcoded $d = 3$). **At constant $d$, `#OV` is NOT quadratic.** Expanding the inner product over all subsets $S \subseteq \{1, \dots, d\}$ gives the exact algebraic identity:
$$p_{\text{OV}}(U, V) \;=\; \sum_{S \subseteq [d]} (-1)^{|S|} \left( \sum_{i=1}^{n} \prod_{\ell \in S} U_{i,\ell} \right) \left( \sum_{j=1}^{n} \prod_{\ell \in S} V_{j,\ell} \right) \pmod{p}$$
Using Gray-code incremental subset products, an attacker evaluates $p_{\text{OV}}(U, V)$ in **$O(2^d \cdot n)$ linear time** instead of $\Theta(d n^2)$:
* At $d = 3$, $2^3 = 8$ terms $\implies$ trivial $8n$ linear-time bypass.
* At $d = 4, n = 10{,}000$, $16n$ beats $d n^2$ by **~2,500×**.

**Mandatory v2 Parameter Rule:**
1. Enforce **$d \ge 2 \lceil \log_2 n \rceil$** (and strictly $2^d \ge n^2$) in production issuers so that monomial expansion $O(2^d n)$ is asymptotically and concretely slower than direct $O(d n^2)$ evaluation.
2. Enforcing **$d \ge \max(16,\; 2\lceil\log_2 n\rceil)$** in `min_secure_dimension(n)` gives exact concrete floors: $n = 64 \implies d = 16$ ($2^{16} = 65{,}536 \gg 64^2$), $n = 256 \implies d = 16$, $n = 512 \implies d = 18$ ($2^{18} = 512^2$), and $n = 1024 \implies d = 20$ ($2^{20} = 1024^2$), while leaving higher choices (e.g., $+2\text{--}4$ dimensions above floor) available to widen margin against **Abboud–Williams–Yu (SODA 2015)** polynomial-method algorithms ($n^{2 - 1/O(\log c)}$) while keeping verification $O(d^2)$ microseconds ($2d+1$ points).
3. **Browser UI rule:** Any interactive demo slider running small $(n, d)$ for 10 ms responsiveness must display an explicit warning badge that production anti-Sybil enforcement requires $d \ge 2\lceil\log_2 n\rceil$, and should include a live side-by-side demonstration of the $O(2^d n)$ cheat at $d = 3$ vs. its failure at $d = 18$!

### 1.3 Verification Protocol & Schwartz–Zippel Soundness
For an epoch base instance $(U^*, V^*)$ with precomputed $y^* = p_{\text{OV}}(U^*, V^*)$:
1. Apply a $p_{\text{OV}}$-preserving automorphism $(\tilde{U}, \tilde{V}) = \mathcal{A}(U^*, V^*)$: independent row permutations $\pi_U, \pi_V \in S_n$, shared column permutation $\pi_c \in S_d$, and reciprocal diagonal scaling $\alpha_\ell \in \mathbb{F}_p^*$ on $\tilde{U}$ and $\alpha_\ell^{-1}$ on $\tilde{V}$. Since $\tilde{U}_{i,\ell}\tilde{V}_{j,\ell} = U^*_{\pi_U(i),\pi_c(\ell)} V^*_{\pi_V(j),\pi_c(\ell)}$, we have $p_{\text{OV}}(\tilde{U}, \tilde{V}) \equiv y^* \pmod p$.
2. Sample uniform blinding directions $R_U, R_V \xleftarrow{\$} \mathbb{F}_p^{n \times d}$ and secret evaluation point $r^* \xleftarrow{\$} \mathbb{F}_p \setminus \{0, 1, \dots, 2d+1\}$ (so $r^* \in \{2d+2, \dots, p-1\}$, cardinality $p - (2d + 2)$).
3. Publish $U_0 = \tilde{U} - r^* R_U$, $V_0 = \tilde{V} - r^* R_V$, along with $(R_U, R_V)$.
4. Client evaluates $y_k = p_{\text{OV}}(U_0 + k R_U,\, V_0 + k R_V)$ for $k = 1, \dots, 2d+1$ ($\Theta(d^2 n^2)$ work).
5. Server checks $\text{Lagrange}(\{(k, y_k)\}_{k=1}^{2d+1},\, r^*) \stackrel{?}{=} y^*$ in $O(d^2)$ field ops (or $O(d)$ with precomputed barycentric weights for fixed $k \in \{1,\dots,2d+1\}$).
6. **Soundness & Hiding Argument:** Because `epoch_max_issued = 1` and `epoch_max_verified = 1` (the shipped defaults, issuing and verifying strictly $K = 1$ challenge per epoch), each blinding matrix pair $(R_U, R_V)$ is uniform over $\mathbb{F}_p^{n \times d} \times \mathbb{F}_p^{n \times d}$ and independent of $r^*$. Consequently $(U_0, V_0) = (\tilde{U} - r^* R_U,\, \tilde{V} - r^* R_V)$ acts as a one-time pad over $\mathbb{F}_p^{2nd}$ conditioned on $(R_U, R_V)$, revealing zero Shannon information about $r^*$ across $\{2d+2, \dots, p-1\}$. Since $\deg_t p_{\text{OV}}(U_0 + t R_U, V_0 + t R_V) \le 2d$, any forged curve $\tilde{g} \neq g$ of degree $\le 2d$ matches $g(r^*)$ at the secret $r^*$ with probability:
$$\Pr[\text{forge}] \;\le\; \frac{2d}{p - (2d + 2)}$$
At $d = 20$: $\le 40 / (2^{127} - 43) \approx 2.35 \times 10^{-37}$.

### 1.4 Operational Hardening & Honest Tradeoffs (v2 Fixes)
* **Fix Unauthenticated Epoch-Rotation DoS & Multi-Challenge Reuse (`K = 1` Default):** In v1, calling `issue_challenge()` 64 times without solving forced `_rotate_epoch()` (triggering server-side $O(d n^2)$ work on demand) and grew `_pending` / `_burned_ids` without bound.
  * *v2 Fix:* Decouple epoch rotation from unauthenticated `issue_challenge()` calls (never run $O(d n^2)$ work on issuance), cap `_pending` with strict TTL eviction (120 s) + bounded LRU size, and enforce `epoch_max_issued = 1` (`epoch_max_verified = 1`) by default so at most $K = 1$ challenge is ever issued per epoch (strict zero multi-challenge reuse unless a caller explicitly overrides `epoch_max_issued`).
* **Challenge Bandwidth Honesty:** Sending explicit $(U_0, R_U, V_0, R_V)$ costs $4 n d \times 16\text{ B}$ ($\approx 655\text{ KB}$ at $n=512, d=20$). State cleanly: *Algorithmica mode* pays this bandwidth to avoid all OWF assumptions; *standard mode* compresses $(R_U, R_V)$ to a 32-byte XOF seed (cutting payload in half immediately, or full seed-derived challenges per CRYPTO 2018).
* **Exact Complexity Honesty under `P = NP`:** Explicitly state that **`P = NP` refutes SETH**. Shield 1 survives `P = NP` **only conditionally** on the weaker in-`P` fine-grained `#OV` conjecture ($\Omega(n^{2-o(1)})$ even if NP $\subseteq$ P), and yields **polynomial** anti-Sybil asymmetry (speed bump), not cryptographic secrecy.
* **Open Question for CIRG (Ryan Williams / Justin Thaler / Dan Boneh):** Because v2 defaults to `epoch_max_issued = 1` (strictly $K = 1$ per epoch, zero multi-challenge reuse by default), callers opting into `epoch_max_issued > 1` still face an open algebraic question: across $K \ge 2$ challenges in the same epoch, does pencil equivalence under the monomial automorphism group expose any sub-$O(n^2)$ invariant (e.g., via rank/cross-ratios) that leaks $r_1^*, r_2^*$ without solving `#OV` — or should production never opt into multi-challenge reuse without CRYPTO 2018 planted/batch verification?

---

## 2. Algorithm Note 2 — Shield 3: Information-Theoretic Dark-Fiber Channel (`obb_info_theoretic_channel`)

### 2.1 Why Municipal Dark Fiber Makes Pre-Shared OTP Practical
Pre-shared One-Time Pads fail on the open dynamic internet because of $O(N^2)$ ad-hoc key distribution. They **succeed** on **fixed-topology regional municipal dark-fiber rings**, such as the **Roanoke Valley Broadband Authority (RVBA)** (100–120+ miles of open-access municipal dark fiber connecting City of Roanoke, Roanoke County, City of Salem, Botetourt County, and anchor civic institutions):
* For $N = 10$ fixed civic anchor hubs, there are $N(N-1) = 90$ directional point-to-point channels.
* A single **$1\text{ TB}$ decimal ($10^{12}\text{ B}$) directional pad** reserves its final `32 B` for cursor state authentication (`M_usable = 10^{12} - 32` B) and partitions the usable tape as `87.5%` OTP (`M_otp ≈ 875 GB`) and `12.5%` MAC (`≈ 125 GB`): at the **OTP-only `512 B/msg` convention** (where `32 B` MAC keys are charged separately to the `12.5%` MAC sub-tape), the binding OTP sub-tape lasts (`500 msgs/day × 512 B`, while the MAC sub-tape exceeds `21,389 yr`):
$$\min\!\left(\frac{0.875 \times 10^{12}}{500 \times 512 \times 365.25},\; \frac{0.125 \times 10^{12}}{500 \times 32 \times 365.25}\right) \;=\; \mathbf{9{,}357.9\text{ years}}$$
  *(Accounting scope: excludes envelope JSON/hex framing overhead because framing travels unencrypted/outside the OTP key stream except inside the authenticated payload; per-direction pairing halves effective longevity per physical SSD pair; MAC rejection sampling draws `32 B` with probability $1 - 2^{-126}$ and can draw up to `64 B` in rare cases.)*
* **Unconditional wire layer:** Given physical custody of pre-shared drives and cursor/state integrity (whose local persistent storage uses HMAC-SHA256 + `.monotonic` counter; see §2.3), wire confidentiality and bilateral integrity rest on zero computational hardness assumptions — surviving quantum computers and practical `P = NP` unconditionally.

### 2.2 Exact Encrypt-then-MAC Construction over $\mathbb{F}_{2^{127}-1}$
1. **Directional Pads:** Every ordered pair $(A \to B)$ and $(B \to A)$ owns an independent pad ID (`pad_id`) so peers never race on offsets.
2. **Strictly Disjoint OTP, MAC-Key & State-Auth Regions (`M_usable = M_total - 32`):** Partition each directional pad into three disjoint regions — `[0, M_otp)` for Vernam XOR encryption, `[M_otp, M_total - 32)` for Wegman–Carter keys, and `[M_total - 32, M_total)` exclusively for the `32 B` `FileBackedPadStore` HMAC-SHA256 state-authentication key — eliminating any overlap between ciphertext, MAC keys, and state auth.
3. **Encrypt-then-MAC:**
   * Sender allocates monotonic `seq_no` and draws `otp_key` of length $|P|$ from OTP tape at sequential offset `otp_offset`, computing $C = P \oplus K_{\text{otp}}$ (note: sender burns before peer receipt, so dropped/rejected packets require out-of-band operator resync or sequence-skip recovery within `max_seq_gap = 1024`).
   * Sender draws strictly uniform $(r, s) \in \mathbb{F}_p^* \times \mathbb{F}_p$ ($r \neq 0$, $p = 2^{127}-1$) via rejection sampling from the MAC-key tape (consuming 32 B with probability $1 - 2^{-126}$; strictly capped at `mac_pad_len <= 64` B).
   * Construct canonical authenticated byte string:
     $$A \;=\; \text{UTF8}\bigl(\text{canonical\_json}(\text{header})\bigr) \,\|\, \texttt{0x00} \,\|\, C$$
     where `header` binds `pad_id, sender_id, receiver_id, service_code, lane, seq_no, truth_value, otp_offset, otp_len, mac_pad_offset, mac_pad_len`.
   * **Injective block encoding:** Split $A$ into 15-byte big-endian chunks $c_1, \dots, c_m$; set $b_j = (2^{120} \mid \text{int}(c_j)) \in [2^{120}, 2^{121}) \subset \mathbb{F}_p$; append trailing length block $b_{m+1} = |A| \bmod p < 2^{120}$. (Sentinel bit $2^{120}$ guarantees injectivity even for trailing `\x00` bytes and empty strings.)
   * **Tag computation (Horner matching `WegmanCarterMac.compute_tag`):**
     $$T \;=\; \left(\sum_{j=1}^{k} b_j r^j + s\right) \bmod p, \qquad k = m + 1 = \left\lceil \frac{|A|}{15} \right\rceil + 1$$
     computed identically via reverse-order Horner evaluation `acc = 0; for j = k down to 1: acc = ((acc + b_j) * r) mod p; T = (acc + s) mod p`.
   * **Unconditional Single-Attempt Forgery Bound:** Even against an unbounded adversary who sees one valid authenticated message $(A, T)$:
     $$\Pr[\text{forge}] \;\le\; \frac{k}{p - 1}$$
     (For a 600 B authenticated envelope: $k = 41$, $\Pr[\text{forge}] \le 2.41 \times 10^{-37}$.)

### 2.3 Critical v1 Vulnerabilities Fixed in v2
1. **Fix 1-Packet Pre-MAC Pad-Burn DoS (`receive_envelope`):**
   * *v1 Bug:* `receive_envelope()` called `pad.consume_at(env.mac_pad_offset, env.mac_pad_len)` **before** verifying the MAC, with **no upper bound on `mac_pad_len`** and **no window check on offsets**. One unauthenticated forged packet with `mac_pad_len = 1_000_000_000` permanently wiped the receiver's entire pad!
   * *v2 Fix:*
     1. Enforce hard protocol bounds **before** burning pad bytes: `32 <= env.mac_pad_len <= 64` (multiple of 16), `0 < env.otp_len <= MAX_MSG_BYTES` (e.g., 64 KiB), valid `(lane, truth_value)` header pairing, `recv_max_seq_no < env.seq_no <= recv_max_seq_no + max_seq_gap` (`max_seq_gap = 1024`), and sliding receive window `[recv_cursor, recv_cursor + WINDOW_BYTES]`.
     2. **Peek-then-Validate-then-Burn / Global Per-Pad Retry Budget:** Peek `(r, s)` and `otp_key` without zeroizing first; verify `WegmanCarterMac.verify_tag(...)` AND run **all** receiver-side checks (decryption, JSON parsing, `truth_value`, `source_kind` policy, PII denylist) **before** calling `commit_receive_burn(...)`.
        * On **PASS:** Atomically burn both `mac_slice` and `otp_slice` (never reusable again) and advance cursors/`recv_max_seq_no`.
        * On **MAC FAIL:** Increment a **persistent global per-pad failure counter** (`total_mac_failures`); on the $q_{\max} = 3$-rd MAC failure across the entire pad (any offset, length, or restart), permanently lock the pad (`tamper_locked = True`, firing an immediate physical-link tamper alert!). Because at most $3$ forged MAC attempts can ever execute against a pad before permanent lock, forgery probability across the pad lifetime degrades by at most $3\times$ ($\le 3k / (p-1) \approx 7 \times 10^{-37}$), literally matching the bound while blocking 1-packet pad-wipe and slot-shifting DoS.
2. **Fail-Closed Crash-Safe Persistence (`FileBackedPadStore`):**
   * *v1 Bug:* `_cursor` and `_consumed_intervals` lived only in RAM — and a missing JSON state file silently reset cursors to `0` $\implies$ catastrophic two-time pad (leaks $P_1 \oplus P_2$ and recovers Wegman–Carter $r$ algebraically).
   * *v2 Implementation & Scope:* Reserves `[M_total - 32, M_total)` as an HMAC-SHA256 state-authentication key (computational MAC on local cursor files), persists cursors, consumed intervals, sequence numbers, and global failure lock state to an authenticated JSON file + monotonic counter file (`counter_path`) via atomic `fsync()` + `os.replace()` + containing-directory `fsync()`, and zeroizes consumed slices in RAM. Configured stores fail **closed** (`PadStateTamperError`) on single-file deletion, corruption, or single-file rollback unless commissioned once by an operator via `initialize=True` (`delete-both + initialize=True` is strictly an operator-only commissioning ceremony). *Threat-model boundary:* when `counter_path` resides in the same directory as `state_path`, whole-directory / VM-snapshot backup restore is out of model for local-filesystem storage alone; production rollback resistance against whole-disk snapshots requires placing `counter_path` on a separate trust domain (separate physical device, TPM/HSM monotonic counter, or peer-witnessed version). *(Raw block-device sector overwriting remains a production OS/hardware deployment step outside stdlib JSON persistence.)*
3. **Active-Cheater Detection for `ShamirQuorum`:**
   * *v1 Bug:* `reconstruct_secret()` blindly used `shares[:threshold_t]` and discarded extra shares; a single corrupted share silently yielded garbage bytes.
   * *v2 Fix:* Rejects booleans (`isinstance(..., bool)`) for threshold/index/y values, validates `threshold_t`, `total_n`, distinct `anchor_name`, `1 <= x_index <= total_n`, and `0 <= y < p`; when `len(shares) > threshold_t`, interpolates from the first $t$ shares **and verifies every extra share** evaluates identically on the reconstructed degree-$(t-1)$ polynomial — raising `QuorumCorruptionError` on any inconsistency (Reed–Solomon error detection). Note: cheaters inside an exact-$t$ basis remain undetectable by Reed–Solomon alone; active Byzantine resilience at exact quorum $t$ requires **Information-Theoretic Verifiable Secret Sharing (Rabin–Ben-Or 1989)**.
4. **Honest Non-Repudiation Boundary (Symmetric MAC vs. IT-Signatures):**
   * Explicitly state: Wegman–Carter MAC guarantees **bilateral authenticity** between two endpoints, **not third-party non-repudiation** (since the receiver also holds $(r, s)$ and could forge a message from the sender to an external auditor).
   * If a civic deployment requires third-party legal non-repudiation in *Algorithmica*, the upgrade path is **Unconditionally Secure Signatures (USS)** (Chaum–Roijakkers 1990; Hanaoka–Shikata–Zheng–Imai 2000) using correlated polynomial evaluation keys across a quorum of witness anchors.

---

## 3. Algorithm Note 3 — Shield 2: Physical-Layer Capacitive Tamper Cell (`obb_coupled_tile_sim` — Exploratory)

### 3.1 Honest Model Boundary
`obb_coupled_tile_sim.py` is a **Lumped-Element Capacitive/Inductive Model (Pre-Silicon / Pre-PCB Simulation)** — **not** a 3D electromagnetic field solver or tapeout-verified silicon PUF.
* **Mechanism (Exploratory Lumped-Element Concept; External Review Sought):** 8 outer perimeter conductors capacitively couple (`νMOS` floating-gate voltage divider) to a central sensing node; an invasive microprobe ($\Delta C_{\text{probe}}$) or passivation decapsulation ($\Delta \varepsilon_r$) shifts the capacitive divider ratio:
$$V_{\text{cap}} \;=\; \frac{C_{\text{active}}}{C_{\text{active}} + C_{\text{inactive}} + C_{\text{gnd}} + \Delta C_{\text{probe}}} V_{DD}$$
* **Energy-Conservation Sanity Check:** Step-driven RC charge transfer strictly satisfies $E_{\text{center}} / E_{\text{driver}} < 0.50$.

### 3.2 Two Essential Physics & Entropy Corrections (v2)
1. **Combinatorial Upper Bound of Pairwise Comparisons = $\le 9.17\text{ bits/tile}$ (Not 12 Bits):**
   * Comparing 4 cardinal edges pairwise produces $\binom{4}{2} = 6$ bits, **but** transitivity restricts valid outputs to $4! = 24$ total orderings ($\log_2 24 \approx 4.585\text{ bits}$). The same holds for the 4 corners ($\approx 4.585\text{ bits}$).
   * Therefore one `3×3` tile yields a **combinatorial upper bound of $\log_2(24^2) \approx 9.17\text{ bits}$** (576 valid rankings — NOT 4,096; actual physical min-entropy depends on variation distribution, ties, and edge/corner correlation).
   * *v2 Design Rule:* Treat `3×3` explicitly as a **unit cell**; tiling **$M \ge 16$ unit cells** gives $\le 146.72\text{ bits}$ raw ordering ceiling coupled with fuzzy-extractor helper data / BCH syndrome coding. (Reported `snr_db` measures peak envelope $V_{\text{cap}} + V_{\text{ind,peak}}$ against the theoretical $k_B T / C$ thermal RMS floor only; in `obb_coupled_tile_sim.py`, mapping `LOW -> FALSIFIED` is a simulation threshold convention for gate testing, not logical falsity in general.)
2. **Realistic Noise & Environmental Drift Budget (Beyond `kT/C` Thermal Floor):**
   * v1 derived a `10σ = 0.800 mV` tamper tolerance solely from $v_{\text{rms}} = \sqrt{k_B T / C_{\text{tot}}}$ averaged over 64 samples.
   * In physical hardware, four effects dominate `kT/C` by **10–50×**:
     1. **28nm CMOS comparator offset mismatch** ($\sim 5\text{--}20\text{ mV}$ pre-trim),
     2. **Floating-node reset switch charge injection, clock feedthrough, and subthreshold/gate leakage** (the divider formula requires discharging the center node between cycles),
     3. **$V_{DD}$ supply ripple and $1/f$ flicker noise**, and
     4. **FR-4 PCB temperature & humidity $\varepsilon_r$ drift** ($2\text{--}5\%+$ ambient shift, far above `0.8 mV`).
   * *v2 Architectural Recommendation:* Move from an **absolute mV enrollment threshold** to **ratiometric differential sensing** (comparing an exposed surface-layer tamper tile against an adjacent buried/shielded reference tile on the same substrate), which cancels common-mode $V_{DD}$, temperature, and ambient humidity drift to first order!

### 3.3 Open Hardware Questions for Eran Tromer (CIRG) & Lab Validation
1. On a low-cost FR-4 PCB test coupon (4-layer board with buried reference tile vs. top-layer guard tile), what minimum invasive probe $\Delta C_{\text{probe}}$ remains reliably separable above seasonal humidity/temperature $\varepsilon_r$ drift under ratiometric differential readout?
2. For an invasive attacker using a low-capacitance active FET probe ($< 50\text{ fF}$) or focused-ion-beam (FIB) backside thinning on silicon, does a floating-node reset-and-sample capacitive mesh offer meaningful detection advantage over standard active serpentine tamper meshes?
3. What minimal fuzzy-extractor / helper-data scheme best handles bit-flips near equal-capacitance edge pairs without leaking PUF entropy?

---

## 4. Algorithm Note 4 — Layer 0 (Belnap Epistemic Firewall) & Real NIIS X-Road Sidecar

### 4.1 Belnap Four-Valued Lattice ($B_4$) & Source Clamping
Following Belnap (1977) and Fitting (1991), every claim carries an epistemic truth state in $\mathcal{P}(\{T, F\})$:
* `UNKNOWN` ($\emptyset / 0$): staged, unconfirmed, or LLM-synthesized draft.
* `VERIFIED` ($\{T\} / +1$): human-attested or deterministic measurement committed to verified state.
* `FALSIFIED` ($\{F\} / -1$): failed conservation/accounting invariant or Node 0 PII violation.
* `CONTRADICTORY` ($\{T, F\} / \top$): conflicting verified observations on the same subject.

**Invariants:**
1. **Belnap Knowledge Join ($\vee_k = \cup$):** Merging any two claims computes evidence-set union in $\mathcal{P}(\{T, F\})$ across all four single-membership lanes (`verified_state`, `staged_unconfirmed`, `falsified_state`, `quarantined_conflicts`). `FALSIFIED` claims are persisted in `falsified_state` so subsequent joins cannot drop negative evidence (`VERIFIED ∨_k FALSIFIED = CONTRADICTORY` symmetrically in both directions), and conflicting `VERIFIED` hashes or `⊤` claims isolate solely in `quarantined_conflicts`. `stage_unconfirmed` rejects non-`UNKNOWN` claims (routing conflicts on populated subjects through `merge_into_subject`), and `resolve_contradiction` accepts only `VERIFIED` or `FALSIFIED`.
2. **LLM Source Clamp (Trusted-Labelling Assumption):** Threat-model boundary assumes `source_kind` is assigned by a trusted host harness outside the agent's control (or bound to authenticated caller identity via `caller_source_policy` / `permitted_source_kinds`). Under that assumption, any claim with `source_kind == LLM_SYNTHESIS` attempting `proposed_truth == VERIFIED` is clamped to `UNKNOWN` (`staged_unconfirmed`).
3. **Node 0 PII Denylist Tripwire:** Deterministic rejection of common PII keys (normalized across camelCase/compounds) and string/bytes SSN/SIN/phone/email patterns before any in-process state commit or wire egress. JS (`index.html`) and Python (`ObbSafetyFloor`) ship identical denylists; bare `name`/`address` keys, unformatted numeric strings, and encoded/obfuscated PII (e.g., base64) are outside tripwire scope — production endpoints must layer strict per-service allowlists above this tripwire.

### 4.2 Retiring the v1 Symmetric-HMAC X-Road Mock → Real NIIS X-Road Sidecar Policy Library
* **Critical v1 Bug:** In `obb_xroad_bridge.py` v1, `HsmSigningToken` used **symmetric `HMAC-SHA256`** and copied every member's secret `_key_bytes` directly into `XRoadCentralDirectory._verifiers`. That **breaks X-Road's defining security guarantee (non-repudiation)**: the Central Directory or any verifier could forge legally binding messages on behalf of any member.
* **v2 Architecture (Two Clean Layers for NIIS):**
  1. **Production Integration — `X-Road Epistemic Sidecar` Policy Library (`obb_xroad_epistemic_sidecar.py`):** Do **not** rewrite NIIS's MIT-licensed Security Server (`PKCS#11` HSM, `X.509`/`mTLS`, `ASiC-E` signed containers, `RFC-3161` TSA). Instead, embed Layer 0 as a **zero-dependency policy library for an X-Road REST sidecar proxy** placed upstream of an authentic NIIS Security Server:
     * Inspects/preserves genuine NIIS headers (`X-Road-Client`, `X-Road-Service`, `X-Road-Id`), HTTP methods, and optional `caller_source_policy` bindings.
     * Enforces PII denylist + Belnap $B_4$ + LLM Source Clamp on AI-generated payloads *before* the proxy forwards them for Security Server signing (`FALSIFIED` and `CONTRADICTORY` claims — as well as staged `UNKNOWN` egress targeting any subject held in `quarantined_conflicts` or `falsified_state` — are unconditionally `BLOCKED`).
     * Tags forwarded requests explicitly (`X-Sweetbrier-Truth: UNKNOWN` or `VERIFIED`, plus `X-Sweetbrier-Lane` and `X-Sweetbrier-Claim-Hash`) and logs in-process 1-Click atomic rollback snapshots.
  2. **Exploratory Research Track — Algorithmica Dark-Fiber Profile:** Present Shield 3 (OTP + Wegman–Carter over municipal dark fiber like RVBA) as an **optional extreme-resilience transport tier** orthogonal to NIIS’s standard PQC migration (`ML-KEM` / `ML-DSA`), explicitly acknowledging the symmetric-MAC vs. IT-signature non-repudiation tradeoff.
