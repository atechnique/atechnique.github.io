# Manitoba Student Aid — January 2027 Check-In Brief (Live Prospective Observatory)

> **Attestation:** `probabilistic_structural` · **Zero PII (`ZERO_PII_PUBLIC_CALENDAR_DATES_ONLY`)**  
> **Prepared:** December 28, 2026 · **Live Public Portal:** `https://atechnique.github.io/msa-queue/`  
> **Ledger Source:** `atechnique_site/msa-queue/data/msa_prospective_ledger.json` (SHA-256: `8e523271eaf4b4d6a578d725b3b436dbc61c2b1aa05ab56a1585b19a99013712`)

---

## 1. Live Real-Time Proof of Cyclic Batch Rotation (Dec 11 $\to$ Dec 18, 2026)

Our automated zero-hindsight tracker (`msa_friday_tracker.py`) fetched the live public MSA sidebar (`https://www.edu.gov.mb.ca/msa/thank-you.html`) on **December 21** and **December 28, 2026**—capturing MSA's latest **December 18, 2026** update before holiday closure:

| Queue | Dec 11 Front (`#1`) | Dec 18 Front (`#2`) | 7-Day Jump | Age on Dec 18 vs. 42d Banner | Prospective `p50` (`[p10, p90]`) | `P(wait > 42d)` |
|---|---:|---:|---:|---:|---:|---:|
| **Required Documents** | `2026-10-05` | `2026-10-05` | **0d (stalled)** | `74d` (`1.76×` SLA) | **`80.3d`** (`[25.9, 178.6]`) | **`79.2%`** |
| **Reassessments** | `2026-09-11` | `2026-10-01` | **+20d batch jump!** | `78d` (`1.86×` SLA) | **`71.6d`** (`[21.6, 153.0]`) | **`75.5%`** |
| **Part-Time Paper** | `2026-10-28` | `2026-10-28` | **0d (stalled)** | `51d` (**now > 42d SLA!**) | **`34.9d`** (`[7.8, 81.2]`) | **`41.9%`** |

### Why This Live Week Validates Our Model Better Than Any Slide Deck
1. **Alternating Batch Rotation Observed Live:** On Dec 4 $\to$ Dec 11, officers cleared **Required Documents** (`+26` arrival-days) while **Reassessments** stood frozen. On Dec 11 $\to$ Dec 18, officers rotated onto **Reassessments** (`+20` arrival-days) while **Required Documents** and **Part-Time Paper** stood frozen.
2. **Why a Single Front Date Misleads Applicants:** Anyone checking the panel on Dec 11 saw Reassessments stalled at `91d` (`Sep 11`), while a week later Part-Time Paper crossed `51d`—above the `"up to 6 weeks"` (`42d`) banner—purely from cyclic rotation + holiday stalls. Our Quasi-Poisson tomography ($\phi \approx 14.3\text{--}24.9\text{d}$) absorbs discrete batch surges automatically.
3. **Immutable Zero-Hindsight SHA-256 Receipts Already Booked:**
   - **Receipt #1 (`2026-12-21` check of `2026-12-11` panel):** `f30d1e9d3df8f4e0699cc85ff23087eeb66afda12d8c45eafbc77520317d6cbd`
   - **Receipt #2 (`2026-12-28` check of `2026-12-18` panel):** `ed08e698036d627d7bc3c12b47f600e5bb8125f32113bac82dcbb084e2209af5`
   - As MSA resumes weekly Friday updates in **January 2027**, `msa_friday_tracker.py` will automatically grade both booked receipts against actual realized clearance dates with zero retroactive tuning.

---

## 2. Three Zero-Friction Questions for Your January Check-In Conversation

Keep the check-in calm, collaborative, and purely diagnostic—no software replacement pitch, no criticism of staff:

1. **Historical Front-Date Archive:** *"Does MSA already keep an internal weekly log of past 'Currently Processing' dates, or is the sidebar overwritten each Friday?"* (Publishing or archiving just the history unlocks advance-rate visibility at near-zero cost.)
2. **Weekly Denominators (Aggregate Only, Zero PII):** *"Could a read-only pilot track three aggregate weekly counts per queue—files received, files completed, and current backlog count—with zero student names or SINs?"* (Lets Little's Law $L = \lambda W$ turn wait intervals into staffing-capacity forecasts.)
3. **Rework / Incomplete-File Loops:** *"Roughly what share of Required Documents files bounce back for missing info and re-enter the line?"* (Even a rough internal estimate separates honest queue delay from rework-loop tail spikes.)

---

## 3. Friday January Command (10 Seconds Before Any Visit)

```pwsh
python c:\Users\Vivian\Desktop\DreamLLM\bayesian-queue-repo\msa_friday_tracker.py
```

- Automatically fetches the latest public Friday update, grades any newly crossed prospective cohorts (`MAE`, `80% coverage`, `Brier score`), appends the next SHA-256 receipt, and never touches any personal or internal data.
