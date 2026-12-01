# Metascience, AI & Data Bug Bounties — Open Curriculum & Offline Lab Kit
### *A Train-the-Trainers Computer Science & Quantitative Auditing Pilot for The Gambia*

> **Epistemic & Governance Attestation (`probabilistic_structural`):**
> - **Node 0 (Human Dignity & Honest-Broker Co-Design):** Built to *meet learners where they are at*—translating statistics, causal inference, and computer science into plain, friendly human language at the interface, without ever lowering mathematical rigor underneath. All external partner outreach in `outreach/` is strictly gated on human review (`[WORD]`).
> - **Node 1 (Phenomenological Truth):** Every statistical claim, AI-assisted script, and data pipeline taught in this curriculum is paired with a deterministic check: a control-flow diagram, a synthetic null simulation ($d_{\text{true}} = 0$), and an automated unit test.
> - **Node 2 (Subsidiarity & Offline Reversibility):** `0` external `pip` packages, `0` CRAN downloads, `0` paid SaaS APIs required to run the core lab suite, and `0` student PII collected. Runs in `< 1 second` off a USB drive, campus LAN share, or WhatsApp `.zip` drop on any standard Python 3 (and optional Base R) installation.

---

## 1. Why This Exists

In the age of Large Language Models, memorizing programming syntax is no longer the bottleneck for students entering software engineering, public health, or empirical research. **Verification is the bottleneck:**
1. *How do you collaborate with an AI in your own everyday idiom without letting it flatter you or hallucinate facts?*
2. *How do you run an experiment—and prove with simulated null data ($d_{\text{true}} = 0$) that your analysis code cannot manufacture fake discoveries?*
3. *How do you audit messy real-world datasets, regression models, and accounting ledgers for hidden bugs (collider bias, asymmetric control screening, Type M/S small-sample illusions, and circular wash loops)?*
4. *How do you teach five more people to do the same thing without hiding behind gatekeeping jargon?*

This repository packages a **4-Module Train-the-Trainers Curriculum** originating from quantitative psychology, metascience, and neuro-symbolic software verification at the **University of Manitoba**, designed specifically for peer collaboration with institutions in **The Gambia** (University of The Gambia School of ICT at Faraba Banta, MRC Unit The Gambia at LSHTM in Fajara, The Disruptive Lab in Bakau, and ITAG).

---

## 2. Repository Layout

```text
Theoretical Comp Sci - Bug Bounties/
├── README.md                                    # Overview, Honest Broker charter & 30-second quickstart
├── MANIFESTO_JUFFUREH_DMV_GUILD.md              # 1-Page Public Manifesto: Juffureh-DMV Civic Audit Guild ($500 Dual-Bounties)
├── SYLLABUS_4_MODULES.md                        # Complete 4-Module Train-the-Trainers Instructor & TA Manual
├── MANIFEST_SHA256.json                         # Cryptographic integrity manifest (Node 2 reversibility)
├── labs_offline_kit.zip                         # Ready-to-attach (< 25 KB) offline USB / email bundle
├── outreach/
│   ├── DRAFT_DMV_HOWARD_CADSA_GATED.md          # [WORD]-gated US anchor drafts (Howard CADSA & Employ Prince George's CTR)
│   └── DRAFT_PARTNER_INTROS_GATED.md            # [WORD]-gated Gambian drafts (UTG ICT, MRCG Fajara, Disruptive Lab / ITAG)
├── receipts/                                    # Shipped Public Audit Receipts (100% Sourced + Runnable)
│   ├── JDG-2026-000_Public_Audit_Receipt.html   # Live Receipt #000: The "30-Min/Week" EdTech AI Procurement Trap
│   ├── JDG-2026-000_EdTech_Dosage_Audit.md      # Full Markdown brief (PGCPS OLA + NBER WP 35620 + 4 RFP Clauses)
│   ├── receipt_000_edtech_dosage_audit.py       # Deterministic Python stdlib proof & HTML certificate generator
│   └── receipt_000_edtech_dosage_audit.R        # Independent Base-R replication (zero CRAN packages)
└── labs_offline_kit/                            # Zero-dependency (< 100 KB) offline student, Fellow & TA lab suite
    ├── lab01_flowchart_and_clamp.py             # Module 1: 1D Flowchart -> Code, Belnap B4 Guard, Zero-PII & Undo
    ├── lab02_synthetic_null_mc.py               # Module 2: Pure-Python d_true=0 Monte Carlo, Type M/S & Mayo Severity
    ├── lab03_dag_and_bug_bounty.py              # Module 3: 3 Live Data & Ledger Bug Bounties + Cinelli-Hazlett RV_q
    ├── lab04_friend_test_template.py            # Module 4: Train-the-Trainers "Friend Test" Micro-Lab & Self-Grader
    ├── lab05_dual_bounty_11d_ledger.py          # Guild Engine: 11-Entry $500 Dual-Bounty Zero-Skim Ledger & HTML Receipt
    ├── sample_juffureh_dmv_bounty_receipt.html  # Single-file Public Audit Receipt (Bounty JDG-2026-001)
    ├── test_all_labs.py                         # Full automated offline verification suite (python -m unittest)
    └── r_companions/
        └── base_r_synthetic_null_and_dag.R      # Zero-package Base-R companion for Biostatistics / PSYC cohorts
```

---

## 3. 30-Second Offline Quickstart (Zero Internet Required)

Open any terminal in this folder and run:

```bash
# 1. Run the full automated verification suite across all 4 modules:
python -m unittest discover -s labs_offline_kit -p "test_*.py" -v

# 2. Run each interactive teaching demo standalone:
python labs_offline_kit/lab01_flowchart_and_clamp.py
python labs_offline_kit/lab02_synthetic_null_mc.py
python labs_offline_kit/lab03_dag_and_bug_bounty.py
python labs_offline_kit/lab04_friend_test_template.py
```

If **Base R** (`Rscript`) is installed (optional, for biostatistics & psychology cohorts):

```bash
Rscript labs_offline_kit/r_companions/base_r_synthetic_null_and_dag.R
```

---

## 4. The "Honest Broker" Pedagogical Rule

Every instructor and TA trained through this kit commits to two paired rules:
1. **Warm Interface (*Meet People Where They Are At*):** Never use technical notation or academic jargon to intimidate a learner. If a student understands a causal collider better through a market-stall analogy, a football team selection puzzle, or a clinic triage line, teach it there first—and show how the math writes down that exact intuition.
2. **Cold Substrate (*Zero Unverified Claims*):** Friendship is never flattery. Every AI-generated explanation, code snippet, or statistical conclusion is treated as `UNVERIFIED` until a deterministic script tests it against known edge cases and synthetic null data ($d_{\text{true}} = 0$).

---

## 5. Licensing & Open Exit Rights

- **Code (`labs_offline_kit/`):** `GNU AGPLv3` — local universities, schools, clinics, co-ops, and student clubs in The Gambia and across West Africa may run, adapt, translate, and redistribute every tool freely with zero licensing fees and permanent open-source exit rights.
- **Curriculum & Handouts (`*.md`):** `CC-BY-4.0` — remix and localize freely with attribution.
