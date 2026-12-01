# 4-Module Train-the-Trainers Syllabus
## *Metascience, AI Collaboration, Experimental Design & Data Bug Bounties*

**Author:** Christopher Vivian Duguay (Department of Psychology — Quantitative Psychology & Statistics, University of Manitoba)  
**Target Cohorts in The Gambia:**
- **CS & Software Track:** B.Sc. / M.Sc. Computer Science & Software Engineering students and TAs (University of The Gambia School of ICT, Faraba Banta; The Disruptive Lab / ITAG developer cohorts)
- **Biostatistics & Research Track:** Early-career data scientists, biostatisticians, and clinical research trainees (MRC Unit The Gambia at LSHTM, Fajara; UTG Mathematics & Statistics)

**Format Options:**
- **Format A (Single-Session Guest Pilot):** 90-minute live interactive workshop (Modules 1–3 condensed into a live "Data & AI Bug Bounty")
- **Format B (Full Train-the-Trainers Certificate):** Four 2-hour weekly sessions (1 module/week), culminating in the Module 4 *Friend Test* peer-teaching practicum

---

## Pedagogical Foundation: Why *"Meeting People Where They Are At"* Works

In many academic and programming cultures, learners are forced through years of opaque notation before anyone explains *what a tool is actually doing*. When AI assistants arrived and began explaining statistics, control flow, and debugging in plain, friendly, personalized language, two criticisms appeared:
1. **Gatekeeper anxiety:** *"If students don't suffer through syntax errors and dense notation first, they aren't really learning."*
2. **Sycophancy fear:** *"If an AI speaks warmly and adapts to a user's style, it will validate false beliefs."*

As metascientists, we solve this cleanly by **separating the human communication channel from the mathematical verification channel**:

```mermaid
flowchart LR
    H["Learner's Question\nin Plain Everyday Language"] --> T["Friendly Pedagogical Translation\n(Analogy + Clear Intuition)"]
    T --> F["Explicit Structural Map\n(1D Flowchart or Causal DAG)"]
    F --> C["Executable Script\n(Python 3 stdlib or Base R)"]
    C --> G{"Deterministic Gate\nSynthetic Null (d=0) +\nUnit Tests Pass?"}
    G -- "No (Bug / Hallucination Caught!)" --> F
    G -- "Yes (probabilistic_structural)" --> P["Verified Skill:\nReady to Teach Two Peers"]
```

- **At the human layer**, we meet every learner warmly right where they are—using everyday West African or campus examples, plain English, and zero condescension.
- **At the machine layer**, we trust *nothing* until a deterministic script tries to break it.

---

## Module 1: AI as an Honest Collaborator — Flowcharts First & Epistemic Guards
**Runnable Script:** `labs_offline_kit/lab01_flowchart_and_clamp.py`  
**Duration:** 2 hours (40 min concept + whiteboard, 50 min hands-on coding, 30 min debrief)

### Learning Objectives
1. Decompose any messy real-world procedure into a **1D sequence of explicit decision points** (a control-flow flowchart) *before* asking an LLM to write code.
2. Understand **Belnap Four-Valued Logic (`B4`)** for data & AI pipelines:
   - `VERIFIED`: Backed by a deterministic measurement, human steward sign-off, or passing test receipt.
   - `UNKNOWN`: Raw AI draft or unverified external claim (**clamped automatically** so it cannot overwrite production records).
   - `FALSIFIED`: Refuted by a deterministic check or counterfactual test.
   - `CONTRADICTORY`: Conflicting evidence from two sources (`VERIFIED` + `FALSIFIED` $\to$ triggers human audit instead of silent overwrite!).
3. Implement a **Zero-PII Floor** and **1-Click Atomic Rollback** so beginners can experiment boldly without fear of breaking shared databases or leaking private citizen/patient records.

### Classroom Activity ("Clamp the Hallucination")
- **Setup:** A regional clinic or student cooperative uses an AI script to summarize daily inventory and triage notes. The AI confidently outputs `"confirmed": true` on an unverified stock count and accidentally includes a patient's phone number.
- **Student Task:** Run `lab01_flowchart_and_clamp.py`, inspect how the Belnap `B4` gate downgrades `LLM_SYNTHESIS` claims from `VERIFIED` to `UNKNOWN`, strips PII patterns before storage, and restores exact prior state in 1 line via snapshot rollback. Then add one custom business rule to the flowchart and write a `unittest` assertion for it.

---

## Module 2: How to Run Experiments That Don't Lie — Synthetic Nulls ($d_{\text{true}} = 0$) & Severe Testing
**Runnable Scripts:** `labs_offline_kit/lab02_synthetic_null_mc.py` & `labs_offline_kit/r_companions/base_r_synthetic_null_and_dag.R`  
**Duration:** 2 hours (45 min simulation intuition, 50 min Monte Carlo lab, 25 min interpretation clinic)

### Learning Objectives
1. Master the **Golden Rule of Quantitative Metascience**: *Never run an analysis pipeline on real data until you have tested it on simulated fake data where you know the true effect is zero ($d_{\text{true}} = 0$).*
2. Experience **Gelman & Carlin (2014) Type M (Magnitude) and Type S (Sign) errors** firsthand: see why splitting $N = 80$ participants into four $n = 20$ subgroups and filtering by $p < 0.05$ forces every "statistically significant" hit to exaggerate reality by $2.5\times$–$5\times$.
3. Replace fragile binary $p < 0.05$ thinking with **Deborah Mayo’s Post-Data Severity Curve** $\operatorname{SEV}(T, x, \mu > \mu_1)$: asking *"How severely did this test probe the specific flaw that would make my claim false?"*
4. Stress-test estimators against **heavy-tailed real-world distributions** (skewed incomes, clinic wait times, rainfall/crop yields) where normal-theory assumptions break.

### Classroom Activity ("Break Your Own Pipeline")
- **Setup:** An AI assistant suggests testing 25 outcomes across $n = 20$ per group and reporting whichever outcome hits $p < 0.05$.
- **Student Task:** Run `lab02_synthetic_null_mc.py` across $1,000$ simulated worlds where $d_{\text{true}} = 0.00$. Watch the unguarded pipeline claim "significant discoveries" over $70\%$ of the time with massive effect sizes ($|d| > 0.65$). Apply Holm–Bonferroni / pre-specified primary outcomes + Mayo Severity curves to bring the false discovery rate back under control.

---

## Module 3: Data & Science Bug Bounties — Causal DAGs, Colliders & Ledger Loops
**Runnable Scripts:** `labs_offline_kit/lab03_dag_and_bug_bounty.py` & `labs_offline_kit/r_companions/base_r_synthetic_null_and_dag.R`  
**Duration:** 2 hours (35 min DAG whiteboard rules, 65 min live team Bug Bounty, 20 min debrief)

### Learning Objectives
1. Draw **Directed Acyclic Graphs (DAGs)** to distinguish three 3-variable structures that look identical to correlation matrices:
   - **Confounder ($X \leftarrow Z \to Y$):** *Must* adjust for $Z$ to block the back-door path.
   - **Mediator ($X \to M \to Y$):** Adjusting for $M$ blocks the very causal effect you want to measure (*post-treatment bias*).
   - **Collider ($X \to C \leftarrow Y$):** Adjusting or selecting on $C$ **manufactures a fake association** out of thin air (*Berkson's / collider bias*)!
2. Spot **Asymmetric Control Screening ("Super-Normal Controls")**: why screening out everyday health/economic hardship from your control group while keeping it in your focal group aliases background hardship onto your group label.
3. Compute **Cinelli & Hazlett (2020) Robustness Values ($RV_q$)** to state plainly how strong an unmeasured confounder would have to be to wipe out an observed regression result.
4. Apply **Graph Cycle Genus ($\beta_1 = |E| - |V| + c$)** from topological accounting to detect circular wash loops in financial or grant ledgers where point-in-time net balances appear completely clean (`net == 0`).

### Classroom Activity ("The 3-Bug Forensic Bounty")
- **Student Task:** Teams inspect three poisoned cases inside `lab03_dag_and_bug_bounty.py`:
  - **Bounty #1 (The Hospital / Admissions Collider):** Talent and Connections are independent in the general population, yet negatively correlated inside the admitted cohort. Prove why conditioning on the collider flipped the sign!
  - **Bounty #2 (The Super-Normal Control Trap):** Two groups have identical true outcomes ($d_{\text{true}} = 0$), but asymmetric screening drops anyone with mild stress from Controls only. Write the audit assertion that catches the screening asymmetry.
  - **Bounty #3 (The Zero-Balance Circular Ledger):** Three accounts (`A -> B -> C -> A`) cycle \$50,000 so every account's net change is `\$0`, hiding circular self-dealing. Use $\beta_1 = |E| - |V| + c$ to flag `genus == 1`.

---

## Module 4: Train-the-Trainers — *"The Friend Test"* & Offline Replication
**Runnable Script:** `labs_offline_kit/lab04_friend_test_template.py`  
**Duration:** 2 hours (30 min micro-lab prep, 60 min live peer-teaching pairs, 30 min retro & certification)

### Learning Objectives
1. Author a self-contained, `< 100 KB` offline micro-lab solving a problem relevant to Gambian students, researchers, clinics, or small businesses.
2. Pass **The Friend Test** (the graduation rubric for peer instructors):

| Criterion | Pass Standard (`probabilistic_structural`) | Automatic Retry Trigger |
| :--- | :--- | :--- |
| **1. Meet Them Where They Are At** | Opens with a concrete everyday scenario and plain-language intuition before introducing any symbol or code. | Opens with unexplained Greek letters, acronyms, or condescension (*"Obviously, by Gauss-Markov..."*). |
| **2. Structural Diagram First** | Includes a clear ASCII or Mermaid flowchart / DAG showing decision points or causal arrows. | Jumps straight into raw code or LLM prompting with no structural map. |
| **3. Synthetic Null Proof** | Includes a runnable function generating fake data with a known ground truth (including $d_{\text{true}} = 0$) that proves the audit works. | Relies on "trust me" or a single cherry-picked real dataset with unknown ground truth. |
| **4. Offline 1-Command Check** | Runs cleanly via `python` or `Rscript` with zero internet access and passes automated assertions. | Crashes without Wi-Fi, requires paid API keys, or lacks automated tests. |

### Graduation Outcome
Every trainee who passes Module 4 leaves with:
1. Their own tested, open-source micro-lab added to the local cohort library, and
2. Everything needed to run a 90-minute **Data & AI Bug Bounty** workshop for 10–20 new learners at their school, lab, or community hub.
