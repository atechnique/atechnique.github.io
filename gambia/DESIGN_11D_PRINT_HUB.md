# Farato–Brikama Multi-Service Print Hub — Short Design (`11D` Virtual Pledge Book `v2` + Milestone #0 + Grant Controls Pack)

> **Status:** Upgraded `v2` Non-Custodial Specification (`2026-12-31`, clearing Cycle `#47` Council audit) | **Attestation:** `probabilistic_structural`  
> **Ownership:** `100%` Gambian founder-owned grants (`0.00%` platform fee or equity skim; `0` funds touched by software)  
> **Scope:** Local upgrade inside `atechnique_site/gambia/` — **100% offline-capable**, zero-SaaS, zero external dependencies, strict CSP (`default-src 'none'`).  
> *Note: Engineering guardrails only — not legal advice or formal legal counsel.*

## 1. Intent & Why

Grant reviewers for **Tony Elumelu Foundation (`TEFConnect`, $5,000 USD, opening Jan 1, 2027)**, **WIDU Africa via GYIN Gambia (25% founder + 25% diaspora + 50% grant)**, and **MoHERST SIE Fund** reject most print-shop applications because grants routinely fail from:
1. Commingled cash where household/rainy-season shortfalls eat equipment capital;
2. Unverified payouts, missing supplier invoices, WhatsApp summary drift, or duplicate receipts;
3. NAWEC power outages and unbudgeted inverter/printer repair shocks;
4. Unfocused Day-1 capex trying to buy every machine at once.

This `v2` upgrade turns the offline **Farato–Brikama workbench** into a **100% non-custodial Two-Rail cooperative-cloud virtual pledge & receipt book** for a multi-service print hub (everyday school/USET documents & photocopying, lamination/binding, T-shirt heat-press printing, and staged expansion into large-format banners & signage).

## 2. Two-Rail Non-Custodial Firewall & Sweetbrier Master DAG Gates

```mermaid
flowchart TD
    N0["Node 0: Human Dignity\n100% Gambian Founder-Owned | 0% Skim | Zero PII | Zero Custody"]
    N1["Node 1: Phenomenological Truth\nInteger Bututs | Invoice SHA-256 Match | Kettu unsure=no | EXEC != RELEASE"]
    N2["Node 2: Subsidiarity & Reversibility\n100% Offline HTML+Python | Pure-JS SHA-256 | 1-Click Undo | Q4 FORGIVEN"]
    N0 --> N1 --> N2

    subgraph RAIL_B["Rail B: Virtual Pledge & Receipt Book (Zero Money Touched)"]
        P1["Envelope 1: Compound Floor B*\n(Rice, CashPower, School Fees, Repair Shocks)"]
        P2["Envelope 2: Daily Shop Working Float\n(Paper, Toner, Blank Tees, Routine Ops)"]
        P3["Envelope 3: Ring-Fenced 11D Virtual Pledge Book\n(Milestone-Locked Equipment & Expansion)"]
    end

    subgraph RAIL_A["Rail A: Regulated Direct-Pay Money Rail (Software = Zero Touch)"]
        S["Diaspora Sender / Grantmaker\n(Keeps Own Funds)"] -->|"Direct Push ONLY AFTER Release Gate\nWave / AfriMoney / QMoney / Bank / WIDU"| SUP["Gambian Supplier or\nPrint-Shop Owner"]
    end

    N2 --> RAIL_B

    P3 --> GATE{"11D v2 + DELEGATION_IR_V1 / Kettu Gate\n0 Butut Skim | non_effects Clean | beta_1 = 0\nphase=release | approver != execution | hash match\npresent_clear=true | summary_only=false | TTL valid"}
    GATE -->|"Missing Proof / Hash / Unsure / Expired /\nphase=exec / Stage 2 Locked"| HOLD["PLEDGE_HELD_BY_SENDER\n(Money Stays With Sender)"]
    GATE -->|"Riba / Over Cap / Dup / Cycle /\nnon_effects / Summary / Hash Drift / SDA Amend"| BLOCK["BLOCKED / QUARANTINED"]
    GATE -->|"Verified Release Gate"| S1["Stage 1 SETTLED Book Entry\n(Opaque external_rail_ref_sha256)"]
    GATE -->|"Genuine Shock / Supplier Cancel"| FORG["FORGIVEN\n(Q4 discharge_record: grants_delegate_authority=false)"]

    S1 -.->|"Human decides to pay directly"| S
    SUP -.->|"Hashed external TX ref only"| S1

    S1 --> EXP{"Stage 2 Expansion Gate\nB* Sheltered <= 5% AND Stage 1 Settled"}
    P1 --> EXP
    EXP -->|"Unlocked"| S2["Stage 2 Tranche\n(Large-Format Banners & Signage)"]
```

## 3. Core `v2` Non-Custodial & `DELEGATION_IR_V1` / Kettu Components

1. **Two-Rail Zero-Touch Money Firewall (`VIRTUAL_PLEDGE_AND_RECEIPT_BOOK_ONLY`):**
   - **Rail A (Regulated Money Rail):** Diaspora sender or grantmaker keeps funds in their own custody (`PLEDGE_HELD_BY_SENDER`) and pays Gambian suppliers or founders directly via Wave, AfriMoney, QMoney, bank, or WIDU official channels. The software author never holds, pools, or forwards funds, and never touches payment PINs or credentials.
   - **Rail B (Offline Verification & Receipt Book):** Tracks pledges, locally hashed stamped pro-forma invoices (`artifact_sha256`), witness verification, clear human release confirmation, and opaque hashed external TX references (`external_rail_ref_sha256` — raw phone/account numbers are rejected!).
   - **Pinned `non_effects`:** `["hold_funds", "forward_funds", "hold_payment_creds", "unilateral_fund_freeze", "self_release", "off_book_amend"]`. Any milestone claiming a forbidden effect is immediately `BLOCKED` (`NON_EFFECT_BREACH:<effect>`).

2. **Exact Integer Minor Units (`bututs`, `1 GMD = 100 bututs`):**
   - All accounting totals and canonical SHA-256 digests (`ir_sha256`, `pool_sha256`) hash **exact integers (`*_bututs`)**, strings, and booleans—zero floating-point drift between Python and Browser JavaScript.

3. **5-Seat Booked Delegation (`record_custody`, Rule 12 Anti-Outsider & Anti-AI Guard):**
   - Seats required: `decision`, `execution`, `release`, `accountability`, `record_custody` (replacing ambiguous `custody`).
   - Rejects empty, AI/LLM/bot, or external software-author identities on `decision`, `release`, and `accountability`.

4. **7-Field `DELEGATION_IR_V1` / Kettu Gate & Cisneros SDA Invariant:**
   - `phase` (`"exec"` | `"release"`): enforces `EXEC != RELEASE`; an `"exec"` proposal can never settle (`EXEC_CANNOT_SETTLE`).
   - `artifact_sha256` & `approved_sha256`: exact 64-hex match required on settlement (`ARTIFACT_HASH_MISMATCH` blocks 1-byte drift).
   - `present_clear` (`bool`, default `False`): Kettu `unsure = no` holds payout in `PLEDGE_HELD_BY_SENDER` (`KETTU_UNSURE_NO`).
   - `summary_only` (`bool`, default `False`): Kettu `summary != permission` blocks settlement (`KETTU_SUMMARY_NOT_PERMISSION`).
   - `valid_until_unix` (`int`, `silence_renews = False`): expired leases hold payout (`KETTU_LEASE_EXPIRED`).
   - `approver_seat`: must equal `decision` or `release` and must never equal `execution` (`SELF_RELEASE_BLOCKED`).
   - `conversational_amend_attempt` (`bool`): Cisneros SDA invariant blocks off-book chat amendments (`SDA_CONVERSATIONAL_AMEND_BLOCKED`).

5. **Q4 Non-Erasing Human Principal Discharge (`FORGIVEN`):**
   - Only a non-`execution` human authority (`decision` or `release`) with an explicit reason may record `FORGIVEN`.
   - Emits a SHA-256-sealed `discharge_record` with `book_entry_kind = "OUT_OF_LANGUAGE_PRINCIPAL_DISCHARGE"` and `grants_delegate_authority = False`.

6. **Staged 3-Line Print Hub & Copy-Ready Grant Controls Pack:**
   - **Stage 0 (`M0-QUOTES`), Stage 1 (Docs/Photocopy, Lamination/Binding, Heat-Press, Solar + LiFePO4; wholesale Kairaba Ave banner brokering), Stage 2 (Wide-format Banner Printer, locked until `B* <= 5%` AND active Stage 1 `SETTLED`).**
   - Offline Android Airplane Mode safe: pure-JS FIPS 180-4 SHA-256 ensures receipts and local photo hashing work even on `file://` without HTTPS or mobile data.

## 4. Non-Goals, Anti-Goals & Constraints

- **Non-goals:** No backend server, no login, no money custody, no payment forwarding, no portal auto-submission, and no legal advice claims.
- **Anti-goals:** Never present placeholder GMD prices as verified supplier quotes; never store raw phone/bank PII in exported receipts; never break offline Save-Page-As use or strict CSP (`default-src 'none'`, zero inline `onclick` handlers).
