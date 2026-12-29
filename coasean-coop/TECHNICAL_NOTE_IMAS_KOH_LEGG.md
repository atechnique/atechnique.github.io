# Breaking the Coasean Ceiling Without Concentrating Ownership: Deterministic Delegation Protocols and Cooperative Cloud Coordination in Imas, Koh, and Legg (arXiv:2611.05417)

**Author:** Christopher Vivian Duguay (*uh-oh! TECHNIQUE / Sweetbrier Lab, Winnipeg, MB*) — `hello@sweetbrier.si`  
**Date:** December 28, 2026  
**Target Literature:** Alex Imas, Andrew Koh, and Shane Legg, *"Organizing Intelligence,"* arXiv:2611.05417 (October 31, 2026; `econ.TH`)  
**Attestation:** `probabilistic_structural` | **Status:** Technical response note (open source, GNU AGPL-3.0-or-later)

> **Scope & Epistemic Boundary (Node 1):**  
> This note distinguishes strictly between **(A) verbatim equations and findings from Imas, Koh, and Legg (arXiv:2611.05417)** and **(B) our stylized reduced-form extension** (`effective_coordination`, `coop_federation_output_per_worker`, and finite-$N$ `prop3_hhi_proxy` in `coasean_coop_model.py`). Our extension is not a proof of general equilibrium under cooperative cloud protocols; it formalizes a testable institutional channel and accompanies running open-source prototypes.

---

## 1. Architecture & Governance Flow (Sweetbrier Master DAG)

```mermaid
flowchart TD
    N0["Node 0: Human Dignity\nHuman Accountability Seat | 0% Platform Skim | Local Ownership"]
    N1["Node 1: Phenomenological Truth\nVerbatim IKL vs. Stylized Extension | Empirical Caveats Shown"]
    N2["Node 2: Subsidiarity & Reversibility\n100% Offline Code | 1-Click Undo | Auditable FORGIVEN Reversals"]
    N0 --> N1 --> N2

    BASE["IKL Baseline (arXiv:2611.05417, pp. 4-5)\nF/m = L * exp(phi * m/(1+m)) * (1+m)^(y* - 1)\nFinite Coasean Ceiling: m* = phi/(1 - y*) - 1"]
    N2 --> BASE

    BASE --> WALL{"Org-Chart Wall at Large m\n(pp. 5, 53: Handoff Decay, 17.2x Errors,\ngamma_M in [0.48, 0.68])"}
    WALL -->|"No Scaffolding (s = 0)"| DECAY["Sublinear Org Decay\ny_eff = y_raw - org_decay\nAI Firms Stall Below Prop. 3 Threshold"]
    WALL -->|"Deterministic Scaffolding (s -> 1)\n11D Booked Delegation + Axis 9 + CGA-001"| FORK{"Who Owns the\nCoordination Protocol?"}

    FORK -->|"Proprietary Inside One Firm"| MONO["Proposition 3 Concentration (p. 34)\nSingle Firm Scales at Cost O(Q^(1/gamma_M))\nRelaxed HHI -> 1"]
    FORK -->|"Non-Rival Cooperative Cloud\n(OBB + 11D + Zero-Skim Federation)"| COOP["Federated Counter-Equilibrium\nK Independent Human-Owned Shops\nChain-Scale Coord. with Ownership HHI = 1/K"]

    MONO --> OBS["Page 54 Scale Instrumentation\nm_f = nu_f^H + nu_f^M\n(Logged Human & Agent Seats)"]
    COOP --> OBS
```

---

## 2. Two-Sided Thesis Grounded in arXiv:2611.05417

In *Organizing Intelligence*, Imas, Koh, and Legg (2026) separate productive **competence** $L$ (which shifts output levels) from **coordination** $\bar{y}_*$ (which governs how productivity scales with firm size $m$). In the illustrative economy (pp. 4–5), a firm of size $m$ with average skills $(\bar{y}_1, \bar{y}_2)$ and mean coordination $\bar{y}_*$ achieves:

$$L = \frac{2}{1/\bar{y}_1 + 1/\bar{y}_2}, \qquad \frac{F}{m} = L \cdot e^{\phi m/(1+m)} \cdot (1+m)^{\bar{y}_* - 1}, \qquad \phi = \frac{7}{4}.$$

Whenever $\bar{y}_* < 1$, output per worker peaks at a finite **Coasean ceiling**:

$$m^*(\bar{y}_*) = \frac{\phi}{1 - \bar{y}_*} - 1.$$

At $\bar{y}_* = 0.75$ (coders/writers), $m^* = 6$; at $\bar{y}_* = 0.90$, $m^* = 16.5$. In **Proposition 3** (p. 34, *Supercooperation concentrates large markets*), once machine scaling crosses $\gamma_M > 1$, a single firm produces total output $Q$ at cost $O(Q^{1/\gamma_M})$, driving relaxed market concentration (HHI) to $1$ as market size $N \to \infty$.

Two observations inside the paper itself point directly toward **deterministic coordination protocols** and **cooperative cloud infrastructure**:

### Point 1: Even Hyperfirms Cannot Hold Informal Org Charts at $m = 10^4$
On page 5, the authors identify the two sources of coordination failure: *information degrading across handoffs* and *diverging incentives as group size grows*. On page 53 (Section 7.2), they report that deployed multi-agent systems currently exhibit sublinear scaling ($\gamma_M \in [0.48, 0.68] < 1$), amplify errors up to `17.2×`, fail on `41–87%` of workflows, and degrade in long-horizon retail environments (*Vending-Bench*, *Project Vend*) unless paired with **substantial scaffolding**. Furthermore, on page 35, the authors note that regulation, competition among AI providers, capacity constraints, and rigid supply contracts limit any literal firm singularity in practice.

At $m = 10^4$ mixed human and agentic instances, an informal human org chart—ad hoc chat approvals, drifting definitions of core accounting terms, and unrecorded delegation authority—collapses well before $\gamma_M \to 1$. Large mixed firms therefore need external, machine-checkable coordination protocols simply to operate without internal failure.

### Point 2: Protocol Ownership Decides the Proposition 3 Equilibrium
Because coordination $(\bar{y}_*, \gamma_M)$ resides in an **external institutional protocol layer** rather than exclusively inside neural weights, market structure hinges on **who owns the protocol**:

- **Proprietary Protocol (Closed Inside One Firm):** Only a mega-firm climbs the coordination curve, pushing equilibrium ownership toward Proposition 3's $\text{HHI} \to 1$.
- **Cooperative Cloud Protocol (Non-Rival Inter-Firm Infrastructure):** $K$ independent, human-owned firms share deterministic accounting, delegation, and reserve-sizing rails at `0.00%` platform skim without merging equity. They realize effective coordination lifts *between* independent firms while preserving decentralized ownership ($\text{HHI} = 1/K \ll 1$).

---

## 3. Stylized Reduced-Form Extension (`coasean_coop_model.py`)

To make both mechanisms explorable alongside the exact baseline equations, our companion zero-dependency Python model and offline browser explorer introduce two transparent reduced-form equations:

1. **Org-Chart Decay vs. Deterministic Scaffolding:**
   $$\bar{y}^{\text{eff}}(\bar{y}_{\text{raw}}, s, \delta_{\text{org}}) = \bar{y}_{\text{raw}} - (1 - s)\,\delta_{\text{org}}, \qquad s \in [0, 1],\; \delta_{\text{org}} \ge 0.$$
   With raw supercritical capability $\bar{y}_{\text{raw}} = 1.02$ and handoff decay $\delta_{\text{org}} = 0.40$, an unscaffolded organization ($s = 0$) drops to $\bar{y}^{\text{eff}} = 0.62$—inside the empirical sublinear band $[0.48, 0.68]$ cited on page 53. Deterministic scaffolding ($s \to 1$) recovers full coordination scaling.

2. **Federated Cooperative Cloud Lift:**
   For $K$ independent firms of local size $m_{\text{local}}$ sharing a cooperative protocol with coordination parameter $\bar{y}_{\text{proto}}$ and coupling strength $\kappa \in [0, 1]$ (with effective virtual coordination pool $M_{\text{eff}} = m_{\text{local}} + \kappa (K - 1) m_{\text{local}}$):
   $$\bar{y}_{\text{coop}} = \bar{y}_{H,*} + \kappa\,\frac{K - 1}{K}\,(\bar{y}_{\text{proto}} - \bar{y}_{H,*}),$$
   reducing identically to the Imas–Koh–Legg baseline whenever $\kappa = 0$ or $K = 1$. In the symmetric $K$-firm federation, each enterprise remains independently owned, yielding ownership $\text{HHI} = 1/K$.

---

## 4. Open-Source Proof Points & Measuring $m_f = \nu_f^H + \nu_f^M$ (Page 54)

In the Conclusion (p. 54), Imas, Koh, and Legg call for firm-level datasets measuring total organizational scale $m_f = \nu_f^H(Y) + \nu_f^M(Y)$ (human rolls plus rented agentic compute) and human-versus-AI expenditure ratios. Three open-source artifacts already instrument this layer:

1. **Eleven-Entry Bookkeeping (`11E` / `11D`) & Booked Delegation (`eleven-entry-bookkeeping`):** Deterministic, append-only SQLite/Ed25519 ledger enforcing 5 explicit authority seats (`decision`, `execution`, `release`, `accountability`, `custody`—rejecting non-human accountability seats), pinned `Axis 9` term definitions (blocking silent handoff drift), monotonic subdelegation caps, and non-erasing `Axis 11` `FORGIVEN` discharge. Directly logs every human and agent seat to measure $m_f = \nu_f^H + \nu_f^M$ natively.
2. **One Big Backend (`atechnique.github.io/obb/`):** Member-owned GNU AGPLv3 operational infrastructure designed for independent shops, co-ops, and food hubs (*"The chains have backends. Now the little guys do too"*), tested against an 18-organization Winnipeg community food-network fixture.
3. **Farato–Brikama Multi-Service Print Hub (`atechnique.github.io/gambia/`):** Offline-capable small-shop field testbed pairing `11D` milestone-gated escrow (`0.00%` skim, cycle-genus $\beta_1 = 0$, Stage 2 expansion lock) with a Monte Carlo household sanctuary buffer $B^*$, serving as a human-owned institutional counterpart to *Project Vend* and *Vending-Bench* (p. 53).

---

## 5. Open Questions for Theoretical & Empirical Collaboration

1. **General Equilibrium Extension:** Under what conditions does non-rival inter-firm coordination $\bar{y}_{\text{proto}}$ strictly dominate Proposition 3 concentration when firms can endogenously choose between proprietary integration and cooperative federation?
2. **Behavioral & Field Experiments:** Does explicit 5-seat `Booked Delegation` with pinned definitions and auditable `FORGIVEN` reversals measurably increase trust, delegation willingness, and capital commitment in small-enterprise / diaspora-funding settings (such as the Farato–Brikama print hub)?
3. **Empirical Instrumentation:** Can `11D` mandate logs provide standardized micro-level panels separating the *technology effect* from the *reorganization effect* across mixed human–agent workflows?

---

*Companion code and offline interactive explorer:* `atechnique_site/coasean-coop/index.html`, `coasean_coop_model.py`, `test_coasean_coop_model.py`.
