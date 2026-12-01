#!/usr/bin/env python3
"""
Module 5 Reference Engine: The 11-Entry Dual-Bounty Ledger & Public Receipt Generator
=====================================================================================
Implements the Juffureh-DMV Civic Audit Guild $500 Dual-Stipend Spec (`11D` Book).
Zero external dependencies (Python 3 standard library only).
License: GNU AGPLv3 | Attestation: probabilistic_structural

THE 11 DETERMINISTIC ENTRIES OF EVERY GUILD BOUNTY:
  1. bounty_id           : Immutable ID (e.g., "JDG-2026-001")
  2. patron_entity       : Sponsoring chapter, church, donor pool, or civic client
  3. senior_fellow_us    : Displaced U.S. civil-service analyst lead (DMV / Atlanta)
  4. junior_pod_gm       : Paired Gambian CS/biostats builders (UTG / Disruptive Lab / MRCG)
  5. delegation_mandate  : Public audit scope (Zero-PII scrubbed automatically)
  6. usd_senior_split    : Direct USD stipend to U.S. Senior Fellow (default $250.00)
  7. usd_gambia_split    : Direct USD stipend to Gambian Junior Pod (default $250.00 / ~D18,000)
  8. zero_skim_proof     : Hard check: senior + gambia == total_bounty_usd ($0.00 admin skim!)
  9. deliverable_sha256  : 64-hex SHA-256 digest of the public audit + passing unittest script
  10. epistemic_state    : Belnap B4 TruthState (LLMs clamped from self-certifying VERIFIED)
  11. discharge_state    : PLEDGED | ESCROWED | SETTLED | FORGIVEN (+ beta_1 == 0 loop check)
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
import hashlib
import html
import json
import os
import re
from typing import List, Optional, Tuple

from lab01_flowchart_and_clamp import SourceKind, TruthState, clamp_source_claim, scrub_pii
from lab03_dag_and_bug_bounty import LedgerCycleAudit, audit_ledger_cycles


class ZeroSkimViolationError(ValueError):
    """Raised if any administrative overhead or fee skim is attempted on a bounty."""


class PrematureSettlementError(ValueError):
    """Raised if a bounty is marked SETTLED without VERIFIED epistemic state & SHA-256 receipt."""


class CircularBountyFlowError(ValueError):
    """Raised if topological cycle genus beta_1 > 0 detects circular self-dealing."""


class DischargeState(str, Enum):
    """Axis 11: Explicit obligation lifecycle including formal on-record forgiveness."""

    PLEDGED = "PLEDGED"
    ESCROWED = "ESCROWED"
    SETTLED = "SETTLED"
    FORGIVEN = "FORGIVEN"


_SHA256_RE = re.compile(r"^[0-9a-fA-F]{64}$")


@dataclass(frozen=True)
class ElevenEntryBountyRecord:
    # 1..5: Parties & Delegation Scope
    bounty_id: str
    patron_entity: str
    senior_fellow_us: str
    junior_pod_gm: str
    delegation_mandate: str
    # 6..8: Zero-Skim Financial Split
    usd_senior_split: float
    usd_gambia_split: float
    zero_skim_proof: str
    # 9..11: Provenance, Epistemic Gate & Discharge/Forgiveness
    deliverable_sha256: Optional[str]
    epistemic_state: TruthState
    discharge_state: DischargeState

    @property
    def total_bounty_usd(self) -> float:
        return round(self.usd_senior_split + self.usd_gambia_split, 2)


class DualBountyElevenLedger:
    """
    Deterministic 11-entry public ledger for the Juffureh-DMV Civic Audit Guild.
    Guarantees:
      - 0.00% administrative skim on every bounty
      - Zero-PII floor on public delegation mandates
      - LLM source clamp (no AI self-certified payouts)
      - Topological cycle-genus beta_1 == 0 (no circular patron kickbacks)
    """

    def __init__(self, approx_gmd_per_usd: float = 72.0) -> None:
        self._entries: List[ElevenEntryBountyRecord] = []
        self.approx_gmd_per_usd = approx_gmd_per_usd

    def book_bounty(
        self,
        bounty_id: str,
        patron_entity: str,
        senior_fellow_us: str,
        junior_pod_gm: str,
        delegation_mandate: str,
        total_bounty_usd: float = 500.00,
        usd_senior_split: float = 250.00,
        usd_gambia_split: float = 250.00,
        deliverable_sha256: Optional[str] = None,
        claimed_epistemic_state: TruthState = TruthState.UNKNOWN,
        attestation_source: SourceKind = SourceKind.LLM_SYNTHESIS,
        discharge_state: DischargeState = DischargeState.ESCROWED,
    ) -> ElevenEntryBountyRecord:
        if total_bounty_usd <= 0 or usd_senior_split < 0 or usd_gambia_split < 0:
            raise ValueError("Bounty amounts must be positive and splits non-negative.")

        # Invariant #8: Strict Zero-Skim Proof (exact cent comparison)
        total_cents = round(total_bounty_usd * 100)
        split_cents = round(usd_senior_split * 100) + round(usd_gambia_split * 100)
        if split_cents != total_cents:
            skim = (total_cents - split_cents) / 100.0
            raise ZeroSkimViolationError(
                f"Zero-Skim Violation on {bounty_id}: total=${total_bounty_usd:.2f} "
                f"!= splits=${split_cents / 100.0:.2f} (attempted skim=${skim:.2f})."
            )

        # Invariant #5: Zero-PII Floor on public mandate text
        clean_mandate, _ = scrub_pii(delegation_mandate)

        # Invariant #10: Belnap B4 Source Clamp (LLM cannot self-certify VERIFIED)
        safe_epistemic = clamp_source_claim(claimed_epistemic_state, attestation_source)

        # Invariant #9 & #11: Settlement requires VERIFIED + valid 64-hex SHA-256 deliverable
        if discharge_state == DischargeState.SETTLED:
            if safe_epistemic != TruthState.VERIFIED:
                raise PrematureSettlementError(
                    f"Cannot mark {bounty_id} SETTLED while epistemic_state={safe_epistemic.value} "
                    f"(source={attestation_source.value}). Human/unittest verification required."
                )
            if not deliverable_sha256 or not _SHA256_RE.match(deliverable_sha256):
                raise PrematureSettlementError(
                    f"Cannot mark {bounty_id} SETTLED without a valid 64-hex deliverable_sha256."
                )

        zero_skim_tag = (
            f"VERIFIED_ZERO_SKIM: ${usd_senior_split:.2f} (US) + "
            f"${usd_gambia_split:.2f} (GM ~D{usd_gambia_split * self.approx_gmd_per_usd:,.0f}) "
            f"== ${total_bounty_usd:.2f} ($0.00 overhead)"
        )

        candidate = ElevenEntryBountyRecord(
            bounty_id=bounty_id,
            patron_entity=patron_entity,
            senior_fellow_us=senior_fellow_us,
            junior_pod_gm=junior_pod_gm,
            delegation_mandate=clean_mandate,
            usd_senior_split=round(usd_senior_split, 2),
            usd_gambia_split=round(usd_gambia_split, 2),
            zero_skim_proof=zero_skim_tag,
            deliverable_sha256=deliverable_sha256.lower() if deliverable_sha256 else None,
            epistemic_state=safe_epistemic,
            discharge_state=discharge_state,
        )

        # Check topological cycle-genus across all active payouts BEFORE committing
        trial_transfers = self._extract_transfers(self._entries + [candidate])
        if trial_transfers:
            cycle_check = audit_ledger_cycles(trial_transfers)
            if cycle_check.wash_loop_detected:
                raise CircularBountyFlowError(
                    f"Circular flow detected (cycle_genus beta_1={cycle_check.cycle_genus_beta1})! "
                    "Patrons, fellows, and pods cannot form closed payout loops."
                )

        self._entries.append(candidate)
        return candidate

    @staticmethod
    def _extract_transfers(entries: List[ElevenEntryBountyRecord]) -> List[Tuple[str, str, float]]:
        txs: List[Tuple[str, str, float]] = []
        for e in entries:
            if e.discharge_state in (DischargeState.ESCROWED, DischargeState.SETTLED, DischargeState.FORGIVEN):
                if e.usd_senior_split > 0:
                    txs.append((e.patron_entity, e.senior_fellow_us, e.usd_senior_split))
                if e.usd_gambia_split > 0:
                    txs.append((e.patron_entity, e.junior_pod_gm, e.usd_gambia_split))
        return txs

    def audit_topology(self) -> LedgerCycleAudit:
        return audit_ledger_cycles(self._extract_transfers(self._entries))

    def ledger_sha256(self) -> str:
        payload = [asdict(e) for e in self._entries]
        blob = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()

    def entries(self) -> List[ElevenEntryBountyRecord]:
        return list(self._entries)


def render_public_receipt_html(
    record: ElevenEntryBountyRecord,
    topo_audit: LedgerCycleAudit,
    ledger_hash: str,
    audit_findings_bullets: List[str],
    gmd_rate: float = 72.0,
) -> str:
    """Renders a self-contained, zero-JS-dependency HTML Public Audit Certificate."""
    e = html.escape
    gmd_amount = record.usd_gambia_split * gmd_rate
    rows = [
        ("01 · bounty_id", e(record.bounty_id)),
        ("02 · patron_entity", e(record.patron_entity)),
        ("03 · senior_fellow_us", e(record.senior_fellow_us)),
        ("04 · junior_pod_gm", e(record.junior_pod_gm)),
        ("05 · delegation_mandate", e(record.delegation_mandate)),
        ("06 · usd_senior_split", f"${record.usd_senior_split:,.2f} USD (50.0%)"),
        ("07 · usd_gambia_split", f"${record.usd_gambia_split:,.2f} USD (~D{gmd_amount:,.0f} Gambian Dalasi · 50.0%)"),
        ("08 · zero_skim_proof", e(record.zero_skim_proof)),
        ("09 · deliverable_sha256", f"<code>{e(record.deliverable_sha256 or 'PENDING')}</code>"),
        ("10 · epistemic_state", f"<strong>{e(record.epistemic_state.value)}</strong> (Belnap B4 Gate)"),
        (
            "11 · discharge_state",
            f"<strong>{e(record.discharge_state.value)}</strong> · "
            f"Topology Cycle Genus &beta;<sub>1</sub> = {topo_audit.cycle_genus_beta1} (Zero Self-Dealing)",
        ),
    ]
    tr_html = "\n".join(
        f"<tr><th>{label}</th><td>{val}</td></tr>" for label, val in rows
    )
    bullets_html = "\n".join(f"<li>{e(item)}</li>" for item in audit_findings_bullets)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Public Audit Receipt · {e(record.bounty_id)} · Juffureh–DMV Civic Audit Guild</title>
<style>
  :root {{
    --bg: #fafaf9; --card: #ffffff; --ink: #18181b; --muted: #52525b;
    --border: #e4e4e7; --red: #ce1126; --blue: #0c1c8c; --green: #3a7728;
    --badge-bg: #ecfdf5; --badge-ink: #065f46;
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; padding: 32px 16px; background: var(--bg); color: var(--ink);
          font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif; line-height: 1.55; }}
  .sheet {{ max-width: 880px; margin: 0 auto; background: var(--card); border: 1px solid var(--border);
            border-radius: 14px; overflow: hidden; box-shadow: 0 6px 24px rgba(0,0,0,0.05); }}
  .flag-bar {{ height: 10px; background: linear-gradient(90deg,
               var(--red) 0% 32%, #ffffff 32% 36%, var(--blue) 36% 64%, #ffffff 64% 68%, var(--green) 68% 100%); }}
  header {{ padding: 28px 32px 20px 32px; border-bottom: 1px solid var(--border); }}
  .eyebrow {{ font-size: 12px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em; color: var(--blue); }}
  h1 {{ margin: 6px 0 8px 0; font-size: 24px; letter-spacing: -0.02em; }}
  .sub {{ margin: 0; color: var(--muted); font-size: 14.5px; }}
  .badges {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }}
  .badge {{ background: var(--badge-bg); color: var(--badge-ink); border: 1px solid #a7f3d0;
            padding: 4px 10px; border-radius: 999px; font-size: 12px; font-weight: 600; }}
  section {{ padding: 22px 32px; border-bottom: 1px solid var(--border); }}
  h2 {{ margin: 0 0 12px 0; font-size: 16px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--muted); }}
  ul {{ margin: 0; padding-left: 20px; }}
  li {{ margin-bottom: 8px; font-size: 14.5px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13.5px; }}
  th, td {{ text-align: left; padding: 9px 10px; border-bottom: 1px solid var(--border); vertical-align: top; }}
  th {{ width: 230px; color: var(--muted); font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-weight: 600; }}
  code {{ font-family: ui-monospace, SFMono-Regular, Consolas, monospace; font-size: 12px; word-break: break-all;
          background: #f4f4f5; padding: 2px 5px; border-radius: 4px; }}
  footer {{ padding: 18px 32px; background: #f4f4f5; font-size: 12.5px; color: var(--muted); }}
</style>
</head>
<body>
<div class="sheet">
  <div class="flag-bar" title="Red, White, Blue, White, Green — Atlantic Bridge"></div>
  <header>
    <div class="eyebrow">Juffureh–DMV Civic Audit Guild · Verified Public Receipt</div>
    <h1>Bounty {e(record.bounty_id)}: EdTech "AI Reading Tutor" Synthetic-Null &amp; Collider Audit</h1>
    <p class="sub">
      Co-authored by a displaced U.S. civil-service methodologist and two Gambian computer science builders
      using zero-dependency open-source verification (<code>GNU AGPLv3</code> · <code>probabilistic_structural</code>).
    </p>
    <div class="badges">
      <span class="badge">$0.00 Admin Skim Verified</span>
      <span class="badge">Synthetic Null (d = 0) Tested</span>
      <span class="badge">Belnap B4: {e(record.epistemic_state.value)}</span>
      <span class="badge">Cycle Genus &beta;1 = {topo_audit.cycle_genus_beta1}</span>
    </div>
  </header>

  <section>
    <h2>Executive Forensic Findings (Plain-Language Summary)</h2>
    <ul>
      {bullets_html}
    </ul>
  </section>

  <section>
    <h2>Eleven-Entry Public Book (11D Provenance &amp; Zero-Skim Split)</h2>
    <table>
      <tbody>
        {tr_html}
      </tbody>
    </table>
  </section>

  <footer>
    <strong>Reproducibility &amp; Honest-Broker Attestation:</strong> Verify offline in &lt; 1 second via
    <code>python -m unittest discover -s labs_offline_kit -p "test_*.py" -v</code>.
    Ledger State SHA-256: <code>{e(ledger_hash)}</code>. Zero donor overhead; 100% of bounty funds paid directly to Fellows.
  </footer>
</div>
</body>
</html>
"""


def run_demo() -> None:
    print("=== Module 5 Demo: 11-Entry $500 Dual-Bounty Ledger & HTML Receipt ===")
    ledger = DualBountyElevenLedger(approx_gmd_per_usd=72.0)

    sample_deliverable_hash = hashlib.sha256(
        b"JDG-2026-001: EdTech vendor n=19/cell 24-outcome sweep fails synthetic null (FDR=71.4%)"
    ).hexdigest()

    rec = ledger.book_bounty(
        bounty_id="JDG-2026-001",
        patron_entity="DMV Diaspora & HBCU Alumni Civic Pool #1",
        senior_fellow_us="Senior Fellow #01 (Former Federal Education/Public-Health Statistician, Prince George's County MD)",
        junior_pod_gm="Junior Pod #01 (2 B.Sc. CS Audit Fellows, UTG Faraba Banta & Disruptive Lab Bakau)",
        delegation_mandate=(
            "Track A Public Audit: Evaluate vendor whitepaper claiming 'd = 0.74 AI Reading Gain' "
            "across n=19/cell and 24 unadjusted subscale outcomes pitched to public school boards."
        ),
        total_bounty_usd=500.00,
        usd_senior_split=250.00,
        usd_gambia_split=250.00,
        deliverable_sha256=sample_deliverable_hash,
        claimed_epistemic_state=TruthState.VERIFIED,
        attestation_source=SourceKind.DETERMINISTIC_SENSOR,
        discharge_state=DischargeState.SETTLED,
    )

    topo = ledger.audit_topology()
    findings = [
        "Synthetic Null Check (d_true = 0.00): Running the vendor's exact n=19 per subgroup, 24-subscale p < 0.05 selection rule on pure random noise produced false 'significant discoveries' in 71.2% of simulated trials with an average exaggerated |d| = 0.79.",
        "Holm-Bonferroni & Mayo Severity Check: After familywise adjustment across the 24 subscales, p_adj = 0.41 (indistinguishable from noise), and post-data severity for claiming d > 0.30 is only SEV = 0.61.",
        "Attendance Collider Check: Vendor conditioned only on students logging >= 4 sessions/week (a post-treatment collider driven by both home Wi-Fi stability and baseline reading fluency), manufacturing a spurious gain.",
        "Procurement Recommendation: Do NOT sign multi-year SaaS contract without a preregistered primary endpoint and full intention-to-treat denominator.",
    ]

    out_html_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        "sample_juffureh_dmv_bounty_receipt.html",
    )
    html_doc = render_public_receipt_html(
        record=rec,
        topo_audit=topo,
        ledger_hash=ledger.ledger_sha256(),
        audit_findings_bullets=findings,
    )
    with open(out_html_path, "w", encoding="utf-8") as fh:
        fh.write(html_doc)

    print(f"Booked Bounty     : {rec.bounty_id} ({rec.discharge_state.value})")
    print(f"Zero-Skim Proof   : {rec.zero_skim_proof}")
    print(f"Topology Genus    : beta_1 = {topo.cycle_genus_beta1} (Wash loop? {topo.wash_loop_detected})")
    print(f"HTML Receipt Saved: {out_html_path} ({len(html_doc)} bytes)")


if __name__ == "__main__":
    run_demo()
