# The Juffureh–DMV Civic Audit Guild
### *A Two-Sided Transatlantic Fellowship Turning Public-Sector Layoffs and AI Hype Into Paid, Verifiable Data Audits*

*Prepared by Christopher Vivian Duguay, University of Manitoba · 30 November 2026*  
*Code License: GNU AGPLv3 · Text License: CC-BY-4.0 · Epistemic Status: `probabilistic_structural`*

---

## 1. Two Crises That Solve Each Other

Between 2025 and 2026, sweeping U.S. federal reductions in force across USAID, HHS, CDC, NIH, the Census Bureau, the Department of Education, and agency Offices of Inspector General displaced tens of thousands of career civil servants. Because federal merit employment has anchored the Black American middle class for generations—above all in Washington, D.C., Prince George’s and Montgomery Counties in Maryland, and Atlanta—those cuts hit Black statisticians, public-health epidemiologists, program evaluators, and grant auditors with historic force.

At the exact same moment, three thousand miles across the Atlantic in **The Gambia**—the English-speaking West African republic forever linked to Black America through **Juffureh and Kunta Kinteh Island**—a rising generation of computer science and biostatistics students at the University of The Gambia (Faraba Banta), The Disruptive Lab (Bakau), and MRC Unit The Gambia (Fajara) is training to enter an AI-reshaped global economy.

Meanwhile, cash-strapped school boards, municipalities, credit unions, clinics, and foundations on *both* sides of the Atlantic are being pitched expensive, unverified "AI solutions" and sloppy data analyses—just as the public servants who knew how to audit them were pushed out of government.

Asking middle-class families reeling from federal layoffs to donate one-way overseas charity misreads the room. **Pairing displaced U.S. public-interest analysts with rising Gambian computer scientists inside paid, zero-overhead audit pods builds a new institution.**

---

## 2. The Unit of Work: The \$500 Dual-Stipend Public Bug Bounty

Instead of a traditional NGO or coding bootcamp, the Guild operates through **3-person transatlantic audit pods**:
- **1 U.S. Senior Audit Fellow** (a displaced former federal statistician, epidemiologist, USAID evaluator, or grant auditor in the DMV/Atlanta cohort, upskilling on verifiable AI + Python/R automation to launch an independent consulting practice), paired with
- **2 Gambian Junior Audit Fellows** (computer science and quantitative trainees in Faraba Banta, Bakau, or Fajara earning USD engineering income and direct mentorship from veteran U.S. domain experts).

Every **\$500 Public Data Bug Bounty** sponsored by an HBCU alumni chapter, Divine Nine chapter, church, foundation, Substack patron, or civic group is governed by a **strict Zero-Skim Split**:
- **\$250.00 USD** $\to$ Paid directly to the **U.S. Senior Audit Fellow** (co-teaching & domain lead).
- **\$250.00 USD** (`~18,000` Gambian Dalasi—months of student living/connectivity expenses in Brikama) $\to$ Paid directly to the **2 Gambian Junior Audit Fellows** (`\$125.00` each).
- **\$0.00 USD (`0%`) Administrative Skim** $\to$ All software runs on free open-source Python 3 / Base R (`< 100 KB` offline kit) and static GitHub Pages.

```mermaid
flowchart LR
    SPONSOR["Sponsor ($500 Bounty):\nChurch, HBCU / Divine Nine Chapter,\nCivic Donor or B2B Client"] -->|"$500 Escrowed\n(0% Admin Skim)"| BOOK["Open 11-Entry Ledger\n(beta_1 = 0 Cycle-Genus Verified)"]
    BOOK -->|"$250.00"| US["1 Displaced DMV/Atlanta Senior Fellow\n(Ex-USAID / CDC / Census / Ed / OIG)"]
    BOOK -->|"$250.00 (~D18,000)"| GM["2 Gambian CS/Biostats Builders\n(UTG ICT / Disruptive Lab / MRCG)"]
    US & GM -->|"5-Day Deterministic Audit"| CERT["Public Audit Certificate (.html)\n+ Runnable Python/R Test Suite"]
    CERT -->|"Public Proof Builds Reputation"| B2B["Stage 2 Market ($2,500-$5,000):\nSchool Boards, Credit Unions,\nCivil-Rights Firms & Foundations"]
```

---

## 3. Why Every Bounty Ships a "Public Receipt" (Three Flagship Tracks)

Charities ask donors to trust glossy annual reports. The Guild publishes **runnable forensic receipts**. To unlock payout, each 3-person pod completes a 5-day investigation and publishes a 1-page **HTML Audit Certificate** backed by a zero-dependency Python/R unit-test script (`python -m unittest`) in one of three public-interest tracks:

1. **Track A — The School-Board & Municipal "AI Snake-Oil" Shield:** Auditing vendor whitepapers pitched to public school districts and city councils (in Maryland, Georgia, Manitoba, or Greater Banjul) using synthetic-null Monte Carlo tests ($d_{\text{true}} = 0$) and Deborah Mayo post-data severity curves to expose small-sample Type M exaggerations before taxpayers sign multi-year SaaS contracts.
2. **Track B — Algorithmic Credit, Tenant-Screening & Clinical Bias Audits:** Testing lending, housing, and clinical risk models for causal collider bias ($X \to C \leftarrow Y$), asymmetric "super-normal control" screening, and Cinelli–Hazlett omitted-variable fragility ($RV_q$).
3. **Track C — Nonprofit & Grant Flow Topology (`Form 990` & Civic Ledgers):** Running graph Betti-number cycle-genus checks ($\beta_1 = |E| - |V| + c$) on public filings to distinguish organizations that deliver real community goods from circular affiliate endowments.

**From \$500 Micro-Bounties to \$2,500–\$5,000 B2B Sovereignty:**  
After shipping 2–3 public receipts, each pod has a live, verifiable portfolio to take on paid **\$2,500–\$5,000** independent audit contracts for school boards, community development credit unions, civil-rights law firms, and regional NGOs—at 1/20th the cost of Big Four consultancies, with 100% of fees retained by the pod.

---

## 4. The Instrument: Eleven-Entry Dual-Bounty Bookkeeping (`11D` Spec)

Traditional double-entry bookkeeping records *debit* and *credit* (`2` entries) and is blind to *delegation*, *epistemic verification*, and *circular pass-throughs*. Every Guild bounty is booked publicly across **eleven deterministic fields** (`labs_offline_kit/lab05_dual_bounty_11d_ledger.py`):

| Entry # | Field Name | Invariant Enforced in Code |
| :---: | :--- | :--- |
| **1** | `bounty_id` | Unique, immutable identifier (e.g., `JDG-2026-001`) |
| **2** | `patron_entity` | Named sponsor or anonymized community pool |
| **3** | `senior_fellow_us` | Displaced civil-service domain lead (DMV / Atlanta / US cohort) |
| **4** | `junior_pod_gm` | Paired Gambian CS / biostatistics builders (UTG / Disruptive Lab / MRCG) |
| **5** | `delegation_mandate` | Explicit public scope & dataset under audit (zero private PII allowed) |
| **6** | `usd_senior_split` | Direct payout to U.S. Senior Fellow (default `\$250.00`) |
| **7** | `usd_gambia_split` | Direct payout to Gambian Junior Pod (default `\$250.00` / `~D18,000`) |
| **8** | `zero_skim_proof` | Hard assertion: `usd_senior_split + usd_gambia_split == total_bounty_usd` (`admin_skim == \$0.00`) |
| **9** | `deliverable_sha256` | Cryptographic `SHA-256` hash of the public audit report + passing `unittest` file |
| **10** | `epistemic_state` | Belnap `B4` state (`UNKNOWN`, `VERIFIED`, `FALSIFIED`, `CONTRADICTORY`); LLMs clamped from self-certifying `VERIFIED` |
| **11** | `discharge_state` | `pledged \| escrowed \| settled \| forgiven` — plus graph check `cycle_genus_beta1 == 0` (zero self-dealing loops) |

---

## 5. A Plain Note on the Proposer (*Honest Broker Disclosure*)

Before anyone spends time or social capital on this proposal, I want to state clearly who I am and what I am—and am not—doing here.

I am a Canadian PhD candidate in Quantitative Psychology and Statistics at the University of Manitoba. I am neither Black American nor Gambian, and I have zero interest in running an NGO, holding donor funds, or speaking on behalf of either community. What I have built—and am placing on the table free of charge under `GNU AGPLv3` and `CC-BY-4.0`—is the **metascientific verification engine**, the **4-module *"meet people where they are at"* offline training kit** (`17 KB`, zero dependencies), and the **11-entry zero-skim ledger code** so any church, HBCU center, displaced federal-worker collective, and Gambian university department can verify every equation and every dollar for themselves.

The inaugural target is modest and concrete: **3 Pods, \$1,500 total (`\$0` overhead), 3 Senior Fellows in the DMV, 6 Junior Fellows in The Gambia, and 3 airtight Public Audit Receipts.** Everything after that will stand or fall on the quality of the receipts.
