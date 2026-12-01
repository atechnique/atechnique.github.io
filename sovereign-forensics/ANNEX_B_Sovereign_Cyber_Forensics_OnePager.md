# Annex B — Sovereign Cyber-Forensics (`SCF-1`): Protecting Canadian and African Infrastructure Without Foreign Cloud Custody

*Companion One-Page Annex to "Francotropism: An Economic Alliance for the French-Speaking World" & Standalone Institutional Pilot Brief*  
*Prepared by Christopher Duguay (Sweetbrier Augmented Intelligence Lab, Winnipeg), December 2026*  
*Zero-Egress Static Verifier:* `https://atechnique.github.io/sovereign-forensics/` · `https://sweetbrier.si/static/sovereign_forensics.html` · `https://sweetbrier.lol/static/sovereign_forensics.html`  
*Structural Attestation:* `probabilistic_structural` (GNU AGPLv3 / Open Specification + Apache 2.0 Local Model Weights)

---

## The shared vulnerability

Canadian hospitals, municipalities, universities, and export corridors and rapidly scaling African banks, telecommunications operators, ports, and sovereign data centres are now absorbing the same three cyberattacks at industrial scale: **AI-polished Business Email Compromise (BEC)** that erases the broken-grammar tells legacy filters relied upon; **splintered ransomware syndicates** that rebrand across jurisdictions after every takedown; and **high-velocity cash-out mule rings** spanning wire, Interac, mobile-money, and stablecoin rails. Yet the dominant commercial response—streaming raw mailboxes, patient or citizen records, and wire logs into six-figure foreign cloud SaaS black boxes—is simultaneously too expensive for mid-market operators and incompatible with domestic data-sovereignty law: Canada's `PIPEDA`, Quebec's `Law 25` and `LCCJTI` (`RLRQ, c. C-1.1`), and Manitoba's `PHIA` on one side of the Atlantic, and the 17-state `OHADA` commercial space, South Africa's `POPIA`, Nigeria's `NDPA`, Kenya's `DPA`, and Senegal's `CDP` on the other. Data residency alone is not sovereignty if threat intelligence still requires shipping raw evidence abroad.

## The architecture: deterministic math first, sovereign local AI second

`SCF-1` operationalises both **Stage One** (*a common verifiable book*, `NF-11`) and **Stage Three** (*shared sovereign digital infrastructure*) of the *Francotropism* framework through a three-layer, zero-egress stack:

1. **Zero-Backend Browser Verifier (`0` Bytes Egress, `$0` Hosting):** Served as a single auditable static HTML/JavaScript bundle (`atechnique.github.io/sovereign-forensics/`, mirrored on `sweetbrier.si` and `sweetbrier.lol`) locked by browser `Content-Security-Policy` so no external network request can fire. An analyst in Winnipeg, Quebec City, Dakar, Nairobi, or Cape Town can load the page, disconnect from the network, paste a suspect wire instruction or ransom note, and compute a `WebCrypto` `SHA-256` forensic receipt locally inside the browser tab.
2. **Three Explainable, Court-Admissible Forensic Engines (`Zero Black-Box ML`):** Courts under Canada's *Mohan* standard, Quebec's `LCCJTI` technological-integrity rules, and `OHADA` civil procedure cannot cross-examine an opaque neural score. Every `SCF-1` `coordination_score` (`0–100`) is computed by deterministic mathematics with an explicit `feature_weights` breakdown:
   - **Bilingual (`EN/FR`) BEC & Mandate Guard:** Pairs punctuation/cadence Burrows's Delta and Laplace-smoothed syntactic Markov drift with detached **`Ed25519` counterparty mandate verification** (`NF-11` compatible), halting spoofed IBAN/RIB diversions before funds move.
   - **Ransomware Splinter & `StegoProbe` Attribution:** Clusters rebranded extortion notes across jurisdictions via character $4$-gram TF-IDF cosine graphs while decoding hidden Unicode zero-width (`ZWSP`/`ZWNJ`) C2 tags and mixed-script Cyrillic/Greek homoglyph domain spoofs.
   - **Bounded 2-Hop Mule-Ring Graph Scorer:** Filters zero-value dust spam and computes FIFO holding half-life (`< 180s` pass-through conduits) and 2-hop triangle clustering across wire, mobile-money, and stablecoin settlements.
3. **Air-Gapped Open-Weight Analyst Synthesis (`Inkling 2 Mini`, Apache 2.0):** Rather than renting foreign frontier APIs, the on-premise FastAPI/SQLite-WAL appliance pairs immutable `SHA-256` `BoxReceipt` records with open-weight looped-transformer models—specifically Thinking Machines' **`Inkling 2 Mini`** (`26.4B` total / `3.4B` active parameters, ~20 GB memory footprint with controllable reasoning effort)—bound strictly to loopback (`127.0.0.1`). The language model never invents scores; it translates verified mathematical receipts into bilingual (`FR/EN`, `OQLF` / `SYSCOHADA` compliant) incident briefs and regulator dossiers on a single workstation GPU or regional sovereign GPU pod.

## Résumé exécutif (traduction de travail assistée)

Les hôpitaux, municipalités et corridors commerciaux canadiens tout comme les banques, opérateurs télécoms, ports et centres de données souverains africains font face aux mêmes attaques (compromission de courriels d'affaires assistée par IA, rançongiciels dissidents et réseaux de mules financières), sans pouvoir exporter leurs journaux sensibles vers des nuages étrangers (`Loi 25` et `LCCJTI` au Québec, `PIPEDA`/`PHIA` au Canada; espace `OHADA` à 17 États, `POPIA`, `NDPA`, `CDP` en Afrique). L'architecture **`SCF-1`** combine : **(1)** un vérificateur statique sans serveur (`0` octet transmis hors du navigateur), **(2)** trois moteurs mathématiques explicables avec signatures `Ed25519` (`NF-11`) et reçus chaînés `SHA-256`, et **(3)** l'exécution locale en circuit fermé (`127.0.0.1`) du modèle ouvert **`Inkling 2 Mini`** (`Apache 2.0`, `3,4 G` de paramètres actifs) produisant des rapports bilingues (`FR/EN`) à foi probante.

## Pilot deployment ask

We invite **(a)** Canadian public-sector, healthcare, and municipal CISOs, **(b)** the **MRIF / Global Affairs Canada / OIF** Pre-2028 Working Group, and **(c)** African national CERTs, financial corridors, and sovereign compute operators to run a **30-day zero-egress validation pilot**: first via the static browser verifier (`0` installation, `0` data shared), and second via the self-hosted `SCF-1` container (`127.0.0.1` only) on existing local hardware.
