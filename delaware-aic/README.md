# Delaware AIC Opposition — Public Form-Letter & Parish Portal (`atechnique.github.io/delaware-aic/`)

**Status:** Published live (`https://atechnique.github.io/delaware-aic/` & `https://atechnique.github.io/palm-auditor/`)  
**Attestation:** `probabilistic_structural` · **License:** GNU AGPL-3.0-or-later

## Portal Architecture & Sweetbrier Gates (Flowchart Mandate)

```mermaid
flowchart TD
    SRC["Private Campaign Kit (delaware_aic_campaign/print_ready_pdfs)"] --> G0{"Node 0 Privacy & Consent Gate"}
    G0 -->|"Exclude private Stephen mail kit & unsent Episcopal letters"| PUB["Public Assets Only (5 PDFs + 62-Legislator JSON)"]
    PUB --> G1{"Node 1 Truth & Integrity Gate"}
    G1 -->|"Copy bit-exact verified PDFs + generate MANIFEST_SHA256.json"| PORTAL["Static Portal: atechnique_site/delaware-aic/index.html"]

    PORTAL --> MOD1["1. One-Click Printable PDFs (DE Form, NA Form, Parish Flyer, Brief, Quick-Ref)"]
    PORTAL --> MOD2["2. DEFAC Double-Barrel Fiscal Boomerang Explorer (Client-Side JS)"]
    PORTAL --> MOD3["3. Local-Only Personalized Letter Builder (62 DE Legislators + @media print)"]
    PORTAL --> MOD4["4. Parish Bulletin & VoterVoice Copy-Paste Kit (Magnifica Humanitas)"]
    PORTAL --> MOD5["5. Live WebCrypto SHA-256 Provenance Auditor (Zero CDNs / Zero Tracking)"]
    PORTAL --> MOD6["6. Bylined Law & Economics Note: lawfare.html (Nov. 30 City Journal Response)"]

    MOD3 --> G2{"Node 2 Subsidiarity & Zero-Server Privacy"}
    G2 -->|"Personal text never leaves browser; prints clean 1-page white paper letter"| MAIL["Citizen Signs & Mails from Own Local ZIP to Dover, DE"]
```

## Public / Private Boundary
- **Included publicly:** Technical Brief (2 pp.), Statutory & DEFAC Quick-Reference Card (1 p.), Delaware Resident Printable Form Letter (1 p.), North American Citizen Printable Form Letter (1 p.), Parish Action Alert Flyer (1 p.), 154th Delaware General Assembly public legislator directory JSON (41 House + 21 Senate), and `MANIFEST_SHA256.json`.
- **Kept strictly private (NOT copied here):** Stephen Weigel's mail-merge kit, Avery label sheets, handoff note, and the unsent individual cover letters to USCCB, Bishop Koenig, Archbishop Chatlain, and CCCB.

## Re-Syncing Assets After Any Rebuild
If `delaware_aic_campaign/scripts/build_campaign_kit.py` is re-run (for example, once a bill number is assigned in January 2027), re-run `scripts/sync_public_portal.py` to copy the refreshed public PDFs, update `data/delaware_154th_legislators.json`, and recompute `MANIFEST_SHA256.json`.
