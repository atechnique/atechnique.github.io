# Farato–Brikama Multi-Service Print Hub — Short Design (`11D` Pool + Milestone #0 + Grant Controls Pack)

> **Status:** Approved short design (`2026-12-22`) | **Attestation:** `probabilistic_structural`  
> **Ownership:** `100%` Gambian founder-owned grants (`0.00%` platform fee or equity skim)  
> **Scope:** Local upgrade inside `atechnique_site/gambia/` — **100% offline-capable**, zero-SaaS, zero external dependencies, strict CSP (`default-src 'none'`).

## 1. Intent & Why

Grant reviewers for **Tony Elumelu Foundation (`TEFConnect`, $5,000 USD, opening Jan 1, 2027)**, **WIDU Africa via GYIN Gambia (25% founder + 25% diaspora + 50% grant)**, and **MoHERST SIE Fund** reject most print-shop applications because grants routinely fail from:
1. Commingled cash where household/rainy-season shortfalls eat equipment capital;
2. Unverified payouts, missing supplier invoices, or duplicate receipts;
3. NAWEC power outages and unbudgeted inverter/printer repair shocks;
4. Unfocused Day-1 capex trying to buy every machine at once.

This upgrade turns the offline **Farato–Brikama workbench** into a concrete financial-controls reference frame for a **multi-service print hub** covering everyday school/USET documents & photocopying, lamination/binding, T-shirt heat-press printing, and staged expansion into large-format banners & signage.

## 2. Architecture & Sweetbrier Master DAG Gates

```mermaid
flowchart TD
    N0["Node 0: Human Dignity\n100% Gambian Founder-Owned | 0% Skim | Zero PII"]
    N1["Node 1: Phenomenological Truth\nEditable Placeholder Tag | Invoice Required | No Self-Cert"]
    N2["Node 2: Subsidiarity & Reversibility\n100% Offline HTML+Python | 1-Click Iqalah Undo | Explicit FORGIVEN"]
    N0 --> N1 --> N2

    subgraph POOLS["3 Segregated Cash Envelopes (No Commingling)"]
        P1["Envelope 1: Compound Floor B*\n(Rice, CashPower, School Fees, Repair Shocks)"]
        P2["Envelope 2: Daily Shop Working Float\n(Paper, Toner, Blank Tees, Routine Ops)"]
        P3["Envelope 3: Ring-Fenced 11D Grant / WIDU Pool\n(Milestone-Locked Equipment & Expansion)"]
    end

    N2 --> POOLS

    P3 --> GATE{"11D Checker & Booked Delegation Gate\n0% Skim | Pinned Terms | Invoice Checked\nNo Duplicate ID | Cycle beta_1 = 0"}
    GATE -->|"Missing Invoice / Witness"| HOLD["ESCROWED / HOLD (UNKNOWN)"]
    GATE -->|"Riba / Over Cap / Dup / Cycle"| BLOCK["BLOCKED / QUARANTINED"]
    GATE -->|"Verified Receipt + Witness Release"| S1["Stage 1 SETTLED\n(Docs/Photocopy + Heat-Press + Solar)"]
    GATE -->|"Genuine Shock / Supplier Cancel"| FORG["FORGIVEN\n(Auditable Non-Erasing Reversal)"]

    S1 --> EXP{"Stage 2 Expansion Gate\nB* Sheltered <= 5% AND Stage 1 Settled"}
    P1 --> EXP
    EXP -->|"Unlocked"| S2["Stage 2 Tranche\n(Large-Format Banners & Signage)"]

    S1 --> PACK["Grant Controls Pack Exporter\nTEFConnect / WIDU / SIE Copy-Ready Text\n+ 26-Wk CSV + SHA-256 11D Audit Bundle"]
    P1 --> PACK
    S2 --> PACK
```

## 3. Core Design Components

1. **Three Segregated Cash Envelopes:**
   - **Envelope 1 (`B*` Compound Sanctuary Reserve):** Untouchable rice, CashPower, Week-6 school fees, and equipment-repair shock cushion (synced live from Tab 3).
   - **Envelope 2 (Daily Shop Working Float):** `max(0, total_cash - B*)` for paper, toner, blank shirts, and routine ops.
   - **Envelope 3 (Ring-Fenced `11D` Grant/WIDU Pool):** Strictly separated project-equipment pool enforced by deterministic invariants (`commingling_blocked = True`, `admin_skim_gmd == 0`).

2. **Staged 3-Line Multi-Service Print Hub (`DEFAULT_PRINT_HUB_MILESTONES`):**
   - **Stage 0 (`M0-QUOTES`):** Paid field-scouting micro-bounty along Brikama / Westfield / Kairaba Ave to gather stamped written pro-forma invoices before any grant submission.
   - **Stage 1 (Core Cashflow — TEF / NEDI):** Heavy-duty A4/A3 copier/printer + paper/toner (`S1-COPIER`), laminator & spiral binder (`S1-FINISH`), T-shirt heat-press & blanks (`S1-HEATPRESS`), solar + LiFePO4 battery + inverter (`S1-SOLAR`). **Banner demand on Day 1:** outsourced wholesale per m² to Kairaba Ave banner shops to build customer demand before buying wide-format hardware.
   - **Stage 2 (Expansion Tranche — WIDU / SIE / Reinvested Float):** Large-format banner & vinyl printer (`S2-BANNER`), **locked** until `B*` is sheltered (`<= 5.0%` 6-month shortfall risk) **AND** all active (non-`FORGIVEN`) Stage 1 milestones are `SETTLED`.

3. **`11D` Checker & 5-Seat Booked Delegation Invariants:**
   - Exact cent zero-skim check (`admin_skim_gmd == 0`).
   - Duplicate `milestone_id` quarantine (`CONTRADICTORY`).
   - 5 mandatory delegation seats (`decision`, `execution`, `release`, `accountability`, `custody`); rejects empty or `"AI"`/`"LLM"` accountability seats.
   - Zero-riba (`riba_apr_pct == 0`), cap (`amount_gmd <= cap_gmd`), and finite positive amount guards (`BLOCKED`).
   - Invoice + witness release + non-empty `proof_ref` required for `SETTLED` (otherwise clamped to `ESCROWED`).
   - Topological cycle-genus $\beta_1 = 0$ check (`funding_source -> supplier_code`) preventing circular kickbacks.
   - Non-erasing `FORGIVEN` discharge (`Axis 11`) requiring reason and non-`execution` authority (no self-forgiveness), blocking duplicate re-settlement.
   - Pinned `Axis 9` `definition_version_sha256` and deterministic `pool_sha256` digest.

4. **Copy-Ready Grant Financial Controls Pack (Tab 3 + Python):**
   - Plain-English, founder-voice answers tailored to `TEFConnect 2027`, `WIDU Africa (GYIN Gambia)`, `MoHERST SIE`, plus the `Milestone #0` WhatsApp quote-hunting script.
   - Explicit `SAMPLE PLACEHOLDER` notice until `has_real_quotes=True`.

## 4. Non-Goals, Anti-Goals & Constraints

- **Non-goals:** No backend server, login, money custody, portal auto-submission, or `git push`.
- **Anti-goals:** Never present placeholder GMD prices as verified supplier quotes; never imply outside ownership or skim of Gambian grants; never break offline Save-Page-As use or strict CSP (`default-src 'none'`, zero inline `onclick` handlers).
- **Approaches Considered:** **A (Picked)** — Upgrade the existing Farato–Brikama offline kit + grant-application controls pack; **B (Queued 2nd)** — broader `11D` VC/risk-capital addendum; **C (Queued 3rd)** — civic/municipal reference workbench alongside local Gambian partners.
