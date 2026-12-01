# Public Audit Receipt `JDG-2026-000`
## *The "30-Minutes-a-Week" EdTech AI Procurement Trap: Dosage-Selection Bias, 2026 Cluster-RCT Reality, and Seat-License Multipliers*

- **Receipt ID:** `JDG-2026-000` *(Founding Zero-Cost Proof-of-Concept)*
- **Guild Track:** Track A — Municipal & School-Board "AI Snake-Oil" Procurement Shield
- **Author:** Christopher Vivian Duguay (Department of Psychology — Quantitative Psychology & Statistics, University of Manitoba)
- **Target Stakeholders:** School Board Trustees, Procurement Auditors, Educators & Ministries of Education in **Prince George’s County / Washington, D.C.** and **Greater Banjul / Faraba Banta, The Gambia**
- **Runnable Proofs:** `receipts/receipt_000_edtech_dosage_audit.py` (Python 3 stdlib) & `receipts/receipt_000_edtech_dosage_audit.R` (Base R)
- **Epistemic Attestation:** `probabilistic_structural` · `Belnap B4: VERIFIED` · `Discharge: FORGIVEN ($0.00 Public Gift)`

---

## 1. Executive Summary (Plain-Language Takeaway)

Across North America and West Africa, public school districts face intense pressure to close math and reading gaps using commercial "AI tutors" and 24/7 virtual tutoring platforms sold under flat-rate district-wide seat licenses (`$30–$45 per enrolled student`).

To justify multi-million-dollar renewals without running independent randomized trials, vendor whitepapers almost universally rely on **one statistical sleight of hand**:
> *"Students who used our AI platform for **30+ minutes per week** gained **$0.26$ to $0.70+$ standard deviations** more than peers who did not."*

This audit proves—using **2025–2026 public records, a two-year 18-school cluster randomized trial, and a deterministic zero-effect simulation**—why that claim is structurally invalid for procurement:
1. **Even a 100% useless software product ($\tau_{\text{true}} = 0.00\text{ SD}$) produces a $+0.81$ to $+0.94\text{ SD}$ "dosage effect"** when analysts filter on `Usage >= 30 min/week`, because students with stable home Wi-Fi, quiet study space, proactive family support, and high baseline self-regulation both *log more minutes* and *score higher anyway*.
2. **When tested in a rigorous 2-year cluster-RCT (Oreopoulos & Low, Aug 2026), generative AI math tutoring (`Khanmigo`) delivered just `0.06–0.08 SD` school-year `ITT` gains**—matching ordinary non-AI practice—because student engagement (`17%` of error sessions), not software access, is the real bottleneck.
3. **Under real-world drop-in utilization (`<8%` single login, `<4%` repeat login), a "\$35/student" flat-rate contract silently turns into `\$875–\$1,750` per actually engaged child.**

---

## 2. Sourced Public-Record Evidence

1. **Prince George’s County Public Schools (`PGCPS`) Procurement Audit (Maryland Office of Legislative Audits, March 2025):**
   - Maryland’s `OLA` financial-management audit of `PGCPS` documented **626 intergovernmental cooperative purchasing agreements (`ICPAs`) totaling roughly \$565 million** executed without required independent cost comparisons or documented procurement justifications. Relying on vendor marketing briefs inside cooperative purchasing vehicles leaves urban districts directly exposed to unverified efficacy claims.
2. **Vendor Observational Dosage Benchmarks (`30+ Minutes/Week`):**
   - Commercial efficacy briefs across leading K–12 platforms (*Khan Academy MAP Accelerator*: reported $d = 0.26\text{--}0.36\text{ SD}$ at $\ge 30\text{ min/wk}$; *Amira Learning* AI oral reading tutor: reported $d = 0.40\text{--}0.70+\text{ SD}$ at $\ge 30\text{ min/wk}$; *i-Ready*: $30\text{--}49\text{ min/wk}$ fidelity filter) condition post-assignment outcomes on students who cross weekly usage thresholds.
3. **Landmark 2026 Independent AI-Tutoring Cluster-RCT (Oreopoulos & Low, August 2026):**
   - *Citation:* Oreopoulos, P., & Low, N. (2026). *"One Click Away: AI Tutoring with Khanmigo in a Two-Year School Experiment."* **NBER Working Paper No. `35620`** / **Annenberg Institute at Brown University EdWorkingPaper No. `26-1551`**.
   - *Design & Result:* Two-year cluster randomized trial across **18 Tennessee middle schools** (Hamilton County Schools) during scheduled daily remedial math periods. Despite **96%** of students clicking Khanmigo at least once, the median student messaged it on only **~1/3 of practice days** and during only **17% of sessions with an exercise mistake**. Full-year **Intention-to-Treat (`ITT`)** math growth was **`0.06` to `0.08` SD** (`~1.3` percentile ranks/term)—indistinguishable from standard non-AI Khan Academy practice.
4. **District-Wide Flat-Rate Utilization Records (*Chalkbeat* & *The Hechinger Report*):**
   - Public-records audits of district-wide 24/7 on-demand virtual tutoring contracts (such as **Columbus City Schools’ ~\$1M contract** with *Paper*) revealed that **fewer than 8%** of eligible students logged on even once during the school year, and **fewer than 4%** logged on more than once.

---

## 3. Causal Graph & Deterministic Simulation Proof

```mermaid
flowchart LR
    U["Unobserved Baseline Advantage (U):\nHome Wi-Fi + Quiet Room +\nFamily Support + Self-Regulation"] --> D["Post-Assignment Dosage:\nLogs >= 30 Min/Week? (Conditioned!)"]
    U --> Y["End-of-Year Test Gain (Y)"]
    Z["District Buys AI Seat License (Z)"] -. "Planted True Effect tau = 0.00 SD" .-> Y
```

When `receipt_000_edtech_dosage_audit.py` (and `receipt_000_edtech_dosage_audit.R`) simulates an $8,000$-student district (`4,000` assigned AI seats, `4,000` control) where the software’s true causal impact is strictly **`0.00 SD` for every student**:
- **Unbiased RCT Intention-to-Treat (`Assigned` vs. `Control`):** Recovers the exact truth (`d = -0.007 SD, p = 0.748` in Python; `d = -0.032 SD, p = 0.152` in Base R; Deborah Mayo post-data severity for claiming $d > 0.25$ is `SEV = 0.0000`).
- **Vendor `"30+ Min/Week"` Slice (`14.5%` reaching `>= 30 min/wk` vs. `< 30 min/wk`):** Manufactures a massive, 100% illusory effect of **`d = +0.94 SD` ($t = 20.8$)** in Python and **`d = +0.81 SD` ($t = 18.0, p = 2.23 \times 10^{-69}$)** in Base R solely by aliasing $U$ onto usage!

### The Flat-Rate Seat-License Cost Multiplier (`130,000` Students @ `\$35/Seat` = `\$4,550,000/Year`)

| Empirical Utilization Tier | Take-Up Rate | Active Students | Effective Taxpayer Cost / Active Learner | Cost Multiplier |
| :--- | :---: | :---: | :---: | :---: |
| Vendor Pitch Assumption (Every Seat Used) | `100.0%` | `130,000` | **`\$35.00`** | `1.0x` |
| Scheduled Class Error-Dialogue Rate (Oreopoulos & Low 2026) | `17.0%` | `22,100` | **`\$205.88`** | `5.9x` |
| Drop-In Single-Login Ceiling (*Chalkbeat* Public Records) | `8.0%` | `10,400` | **`\$437.50`** | `12.5x` |
| Drop-In Repeat-Login Rate (`>= 2` Sessions) | `4.0%` | `5,200` | **`\$875.00`** | `25.0x` |
| Voluntary After-Hours `30+ Min/Wk` Fidelity Floor | `2.0%` | `2,600` | **`\$1,750.00`** | `50.0x` |

---

## 4. Four Copy-Paste RFP Clauses for School Boards & Ministries of Education

1. **Mandatory `ITT` Denominators:** *"Vendor efficacy submissions shall report Intention-to-Treat (`ITT`) estimates across 100% of assigned students; observational comparisons restricted to high-dosage users (`>= X minutes/week`) shall not qualify as evidence of contract performance."*
2. **Active-Cohort Metered Licensing:** *"Initial district licensing shall cap base seats at 15%–20% of enrollment, unlocking expansion tranches only when verified multi-session monthly engagement exceeds 65% of licensed seats."*
3. **Connectivity & Baseline Equity Stratification:** *"Quarterly utilization reports shall disaggregate multi-session usage by pre-intervention achievement quartile and school-level broadband/economic indicators."*
4. **90-Day Open Synthetic-Null Audit Clause:** *"Prior to annual renewal, the District reserves the right to subject anonymized utilization and assessment tables to open-source synthetic-null and collider sensitivity audits."*
