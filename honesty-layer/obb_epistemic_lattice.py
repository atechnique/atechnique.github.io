#!/usr/bin/env python3
"""
SWEETBRIER 3-VALUED / BELNAP EPISTEMIC TRUTH LATTICE GATE (□ FUNCTOR)
License: GNU AGPLv3
External Dependencies: 0 (100% Python Standard Library + local obb_primitives)
Attestation: probabilistic_structural

Implements the Node 0 / Node 1 / Node 2 epistemic commit firewall for
One Big Backend (OBB) and X-Road federated exchanges:
  - Kleene Strong 3-Valued Logic (K3) embedded inside Belnap's 4-Valued
    Bilattice (B4 = P({T, F})):
      * VERIFIED      = {T}    (balanced ternary +1)
      * UNKNOWN       = ∅      (balanced ternary  0 — draft / unconfirmed / LLM)
      * FALSIFIED     = {F}    (balanced ternary -1 — disproven / conservation breach)
      * CONTRADICTORY = {T, F} (Belnap top ⊤ — verified conflict -> human review)
  - Scott-Sober Knowledge Ordering (≤_k) & Meet-Continuous Consensus:
      * knowledge_join (∨_k = set union): monotonic evidence accumulation that
        NEVER silently overwrites a verified truth with a contradicting claim.
      * knowledge_meet (∧_k = set intersection): strict consensus across nodes.
  - LeCun Inversion Firewall:
      * Any claim originating from LLM_SYNTHESIS is hard-clamped to UNKNOWN
        and cannot cross a finalized OBB commit or X-Road settlement boundary
        without explicit deterministic or human verification.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from types import MappingProxyType
from typing import Any, Callable, Dict, FrozenSet, List, Mapping, Optional

from obb_primitives import (
    ObbLibraryLedger,
    ObbSafetyFloor,
    ObbUndoEngine,
    PhysicsConservationFraudError,
    StateSnapshot,
    canonical_sha256,
    deep_freeze,
    deep_thaw,
)


class EpistemicBoundaryError(ValueError):
    """
    Raised when an UNKNOWN, FALSIFIED, or CONTRADICTORY claim attempts to cross
    a finalized One Big Backend commit or X-Road settlement boundary.
    """


class EpistemicContradictionError(EpistemicBoundaryError):
    """
    Raised when combining independent evidence yields CONTRADICTORY ({T, F}),
    requiring explicit human-in-the-loop Node 0/1 adjudication.
    """


class EpistemicTruth(Enum):
    """
    Four-valued Belnap bilattice extending Kleene K3 / balanced ternary {-1, 0, +1}.
    Each element corresponds canonically to a subset of {'T', 'F'}.
    """

    VERIFIED = "VERIFIED"
    UNKNOWN = "UNKNOWN"
    FALSIFIED = "FALSIFIED"
    CONTRADICTORY = "CONTRADICTORY"

    @property
    def evidence_set(self) -> FrozenSet[str]:
        if self is EpistemicTruth.VERIFIED:
            return frozenset({"T"})
        if self is EpistemicTruth.FALSIFIED:
            return frozenset({"F"})
        if self is EpistemicTruth.CONTRADICTORY:
            return frozenset({"T", "F"})
        return frozenset()

    @property
    def trit_code(self) -> Optional[int]:
        """Balanced ternary projection: +1 (VERIFIED), 0 (UNKNOWN), -1 (FALSIFIED), None (CONTRADICTORY)."""
        if self is EpistemicTruth.VERIFIED:
            return 1
        if self is EpistemicTruth.UNKNOWN:
            return 0
        if self is EpistemicTruth.FALSIFIED:
            return -1
        return None

    @classmethod
    def from_evidence_set(cls, evidence: FrozenSet[str]) -> "EpistemicTruth":
        has_t = "T" in evidence
        has_f = "F" in evidence
        if has_t and has_f:
            return cls.CONTRADICTORY
        if has_t:
            return cls.VERIFIED
        if has_f:
            return cls.FALSIFIED
        return cls.UNKNOWN


def k3_not(value: EpistemicTruth) -> EpistemicTruth:
    """Kleene/Belnap truth negation: swaps T <-> F while leaving UNKNOWN and CONTRADICTORY fixed."""
    if value is EpistemicTruth.VERIFIED:
        return EpistemicTruth.FALSIFIED
    if value is EpistemicTruth.FALSIFIED:
        return EpistemicTruth.VERIFIED
    return value


def k3_and(a: EpistemicTruth, b: EpistemicTruth) -> EpistemicTruth:
    """
    Truth-order conjunction (∧_t) on Belnap B4 (exact Kleene K3 on {VERIFIED, UNKNOWN, FALSIFIED}):
      - T ∈ (a ∧_t b) iff T ∈ a AND T ∈ b
      - F ∈ (a ∧_t b) iff F ∈ a OR  F ∈ b
    """
    sa, sb = a.evidence_set, b.evidence_set
    result = set()
    if "T" in sa and "T" in sb:
        result.add("T")
    if "F" in sa or "F" in sb:
        result.add("F")
    return EpistemicTruth.from_evidence_set(frozenset(result))


def k3_or(a: EpistemicTruth, b: EpistemicTruth) -> EpistemicTruth:
    """
    Truth-order disjunction (∨_t) on Belnap B4 (exact Kleene K3 on {VERIFIED, UNKNOWN, FALSIFIED}):
      - T ∈ (a ∨_t b) iff T ∈ a OR  T ∈ b
      - F ∈ (a ∨_t b) iff F ∈ a AND F ∈ b
    """
    sa, sb = a.evidence_set, b.evidence_set
    result = set()
    if "T" in sa or "T" in sb:
        result.add("T")
    if "F" in sa and "F" in sb:
        result.add("F")
    return EpistemicTruth.from_evidence_set(frozenset(result))


def knowledge_join(a: EpistemicTruth, b: EpistemicTruth) -> EpistemicTruth:
    """
    Scott-sober knowledge join (∨_k = set union over P({T, F})):
      - UNKNOWN ∨_k VERIFIED = VERIFIED
      - VERIFIED ∨_k FALSIFIED = CONTRADICTORY (conflict surfaced, never silently overwritten)
    """
    return EpistemicTruth.from_evidence_set(a.evidence_set | b.evidence_set)


def knowledge_meet(a: EpistemicTruth, b: EpistemicTruth) -> EpistemicTruth:
    """
    Scott-sober knowledge meet (∧_k = set intersection over P({T, F})):
      - Captures strict verified consensus across independent nodes.
    """
    return EpistemicTruth.from_evidence_set(a.evidence_set & b.evidence_set)


class SourceKind(Enum):
    """Explicit provenance classification enforcing the LeCun Inversion firewall."""

    HUMAN_ATTESTED = "HUMAN_ATTESTED"
    CRYPTOGRAPHIC_RECEIPT = "CRYPTOGRAPHIC_RECEIPT"
    HARDWARE_PUF = "HARDWARE_PUF"
    DETERMINISTIC_MEASUREMENT = "DETERMINISTIC_MEASUREMENT"
    UNCONFIRMED_CONTACT_SHEET = "UNCONFIRMED_CONTACT_SHEET"
    LLM_SYNTHESIS = "LLM_SYNTHESIS"


@dataclass(frozen=True)
class EpistemicClaim:
    """
    Immutable, content-addressed proposition lifted into the Sweetbrier modal type system.
    Only claims with truth_value == EpistemicTruth.VERIFIED represent □P.
    """

    claim_id: str
    subject: str
    payload: Mapping[str, Any]
    truth_value: EpistemicTruth
    source_kind: SourceKind
    source_id: str
    timestamp_utc: str
    payload_hash: str
    claim_hash: str
    clamped_by_lecun_firewall: bool = False
    parent_claim_hash: Optional[str] = None
    verifier_id: Optional[str] = None
    verification_note: str = ""
    attestation: str = "probabilistic_structural"

    @property
    def is_modal_box(self) -> bool:
        """True iff this proposition is validly lifted into verified modal state □P."""
        return self.truth_value is EpistemicTruth.VERIFIED

    def to_wire_dict(self) -> Dict[str, Any]:
        return {
            "claim_id": self.claim_id,
            "subject": self.subject,
            "payload": deep_thaw(self.payload),
            "truth_value": self.truth_value.value,
            "trit_code": self.truth_value.trit_code,
            "source_kind": self.source_kind.value,
            "source_id": self.source_id,
            "timestamp_utc": self.timestamp_utc,
            "payload_hash": self.payload_hash,
            "claim_hash": self.claim_hash,
            "clamped_by_lecun_firewall": self.clamped_by_lecun_firewall,
            "parent_claim_hash": self.parent_claim_hash,
            "verifier_id": self.verifier_id,
            "verification_note": self.verification_note,
            "attestation": self.attestation,
        }


class SweetbrierEpistemicGate:
    """
    Operationalizes the Sweetbrier Master DAG (Node 0 -> Node 1 -> Node 2) as a
    deterministic 3-valued / Belnap commit boundary over ObbUndoEngine.

    Invariants:
      1. Node 0 (Human Dignity / Safety Floor): Zero forbidden PII keys allowed.
      2. Node 1 (Phenomenological Truth / LeCun Inversion):
         - LLM_SYNTHESIS claims are ALWAYS hard-clamped to UNKNOWN.
         - UNCONFIRMED_CONTACT_SHEET claims cannot assert VERIFIED without promotion.
         - Contradictory evidence across sources produces CONTRADICTORY (never silent overwrite).
      3. Node 2 (Subsidiarity & Reversibility):
         - Finalized verified commits land in 'verified_state' via ObbUndoEngine (1-Click Undo).
         - Unconfirmed claims stay isolated in 'staged_unconfirmed' (never counted as verified).
    """

    def __init__(
        self,
        node_id: str,
        safety_floor: Optional[ObbSafetyFloor] = None,
        undo_engine: Optional[ObbUndoEngine] = None,
    ) -> None:
        self.node_id = node_id
        self.safety_floor = safety_floor or ObbSafetyFloor()
        self.ledger = ObbLibraryLedger(safety_floor=self.safety_floor)
        self.undo_engine = undo_engine or ObbUndoEngine(
            initial_state={
                "node_id": node_id,
                "verified_state": {},
                "staged_unconfirmed": {},
                "quarantined_conflicts": {},
            },
            ledger=self.ledger,
        )
        self._claims_by_subject: Dict[str, EpistemicClaim] = {}

    @property
    def claims_by_subject(self) -> Dict[str, EpistemicClaim]:
        return dict(self._claims_by_subject)

    def _build_claim(
        self,
        claim_id: str,
        subject: str,
        frozen_payload: Mapping[str, Any],
        truth_value: EpistemicTruth,
        source_kind: SourceKind,
        source_id: str,
        clamped_by_lecun_firewall: bool = False,
        parent_claim_hash: Optional[str] = None,
        verifier_id: Optional[str] = None,
        verification_note: str = "",
    ) -> EpistemicClaim:
        now_utc = datetime.now(timezone.utc).isoformat()
        p_hash = canonical_sha256(frozen_payload)
        c_hash = canonical_sha256(
            {
                "claim_id": claim_id,
                "subject": subject,
                "payload_hash": p_hash,
                "truth_value": truth_value.value,
                "source_kind": source_kind.value,
                "source_id": source_id,
                "timestamp_utc": now_utc,
                "clamped_by_lecun_firewall": clamped_by_lecun_firewall,
                "parent_claim_hash": parent_claim_hash,
                "verifier_id": verifier_id,
            }
        )
        return EpistemicClaim(
            claim_id=claim_id,
            subject=subject,
            payload=frozen_payload,
            truth_value=truth_value,
            source_kind=source_kind,
            source_id=source_id,
            timestamp_utc=now_utc,
            payload_hash=p_hash,
            claim_hash=c_hash,
            clamped_by_lecun_firewall=clamped_by_lecun_firewall,
            parent_claim_hash=parent_claim_hash,
            verifier_id=verifier_id,
            verification_note=verification_note,
        )

    def ingest(
        self,
        claim_id: str,
        subject: str,
        payload: Mapping[str, Any],
        proposed_truth: EpistemicTruth,
        source_kind: SourceKind,
        source_id: str,
        physics_verifier: Optional[Callable[[Mapping[str, Any]], bool]] = None,
        note: str = "",
    ) -> EpistemicClaim:
        """
        Ingest a proposition through Node 0 (Zero-PII) and Node 1 (LeCun Inversion +
        optional deterministic physics verifier).
        """
        # Node 0: Zero-PII safety floor
        self.safety_floor.assert_clean(payload)
        frozen_payload = deep_freeze(payload)

        effective_truth = proposed_truth
        clamped = False
        effective_note = note

        # Node 1: LeCun Inversion Firewall — LLM outputs can NEVER self-certify as VERIFIED
        if source_kind is SourceKind.LLM_SYNTHESIS:
            if proposed_truth is not EpistemicTruth.UNKNOWN:
                clamped = True
                effective_note = (
                    f"LeCun Inversion clamp: LLM_SYNTHESIS proposed {proposed_truth.value}, "
                    f"clamped to UNKNOWN pending deterministic or human verification. {note}"
                ).strip()
            effective_truth = EpistemicTruth.UNKNOWN
        elif source_kind is SourceKind.UNCONFIRMED_CONTACT_SHEET and proposed_truth is EpistemicTruth.VERIFIED:
            clamped = True
            effective_truth = EpistemicTruth.UNKNOWN
            effective_note = (
                f"Data-honesty clamp: UNCONFIRMED_CONTACT_SHEET cannot self-assert VERIFIED "
                f"(stays UNKNOWN / confirmed=0 until verified). {note}"
            ).strip()

        # Optional deterministic / physical-conservation falsification hook
        if physics_verifier is not None:
            try:
                passed = bool(physics_verifier(frozen_payload))
                if not passed:
                    effective_truth = EpistemicTruth.FALSIFIED
                    effective_note = f"Deterministic verifier returned False. {effective_note}".strip()
            except PhysicsConservationFraudError as exc:
                effective_truth = EpistemicTruth.FALSIFIED
                effective_note = f"Physics conservation violation: {exc}. {effective_note}".strip()

        claim = self._build_claim(
            claim_id=claim_id,
            subject=subject,
            frozen_payload=frozen_payload,
            truth_value=effective_truth,
            source_kind=source_kind,
            source_id=source_id,
            clamped_by_lecun_firewall=clamped,
            verification_note=effective_note,
        )
        self.ledger.append(
            f"EPISTEMIC_INGEST:{claim.truth_value.value}",
            {
                "claim_id": claim.claim_id,
                "subject": claim.subject,
                "source_kind": claim.source_kind.value,
                "truth_value": claim.truth_value.value,
                "clamped": claim.clamped_by_lecun_firewall,
                "claim_hash": claim.claim_hash,
            },
        )
        return claim

    def promote_with_verification(
        self,
        claim: EpistemicClaim,
        verifier_id: str,
        verification_note: str,
        verdict: EpistemicTruth = EpistemicTruth.VERIFIED,
        new_source_kind: SourceKind = SourceKind.HUMAN_ATTESTED,
    ) -> EpistemicClaim:
        """
        Explicitly lift an UNKNOWN proposition into VERIFIED (□P) or FALSIFIED
        after deterministic checking or named human attestation.
        """
        if not verifier_id or not verifier_id.strip():
            raise ValueError("Node 0 violation: verifier_id is required to promote a claim.")
        if not verification_note or not verification_note.strip():
            raise ValueError("Node 1 violation: explicit verification_note is required.")
        if new_source_kind is SourceKind.LLM_SYNTHESIS:
            raise EpistemicBoundaryError("LeCun Inversion violation: LLM_SYNTHESIS cannot verify claims.")
        if verdict not in (EpistemicTruth.VERIFIED, EpistemicTruth.FALSIFIED):
            raise ValueError("Promotion verdict must be VERIFIED or FALSIFIED.")

        promoted = self._build_claim(
            claim_id=f"{claim.claim_id}:VERIFIED" if verdict is EpistemicTruth.VERIFIED else f"{claim.claim_id}:FALSIFIED",
            subject=claim.subject,
            frozen_payload=claim.payload,
            truth_value=verdict,
            source_kind=new_source_kind,
            source_id=verifier_id.strip(),
            clamped_by_lecun_firewall=False,
            parent_claim_hash=claim.claim_hash,
            verifier_id=verifier_id.strip(),
            verification_note=verification_note.strip(),
        )
        self.ledger.append(
            f"EPISTEMIC_PROMOTE:{verdict.value}",
            {
                "claim_id": promoted.claim_id,
                "subject": promoted.subject,
                "parent_claim_hash": claim.claim_hash,
                "verifier_id": verifier_id.strip(),
                "claim_hash": promoted.claim_hash,
            },
        )
        return promoted

    def merge_into_subject(self, incoming: EpistemicClaim) -> EpistemicClaim:
        """
        Combine an incoming claim with existing local knowledge on the same subject
        using Belnap's Scott-sober knowledge join (∨_k).

        - If existing is VERIFIED and incoming is FALSIFIED (or vice versa), the result
          is CONTRADICTORY (never silent last-write-wins!) and quarantined for human review.
        - If existing is VERIFIED and incoming is VERIFIED with DIFFERENT payload hashes,
          that is also a factual conflict -> CONTRADICTORY quarantine.
        """
        existing = self._claims_by_subject.get(incoming.subject)
        if existing is None:
            self._claims_by_subject[incoming.subject] = incoming
            return incoming

        joined_truth = knowledge_join(existing.truth_value, incoming.truth_value)
        if (
            existing.truth_value is EpistemicTruth.VERIFIED
            and incoming.truth_value is EpistemicTruth.VERIFIED
            and existing.payload_hash != incoming.payload_hash
        ):
            joined_truth = EpistemicTruth.CONTRADICTORY

        if joined_truth is EpistemicTruth.CONTRADICTORY:
            conflict_payload = deep_freeze(
                {
                    "conflict_detected": True,
                    "existing_claim_id": existing.claim_id,
                    "existing_truth": existing.truth_value.value,
                    "existing_payload_hash": existing.payload_hash,
                    "incoming_claim_id": incoming.claim_id,
                    "incoming_truth": incoming.truth_value.value,
                    "incoming_payload_hash": incoming.payload_hash,
                }
            )
            quarantined = self._build_claim(
                claim_id=f"CONFLICT:{existing.claim_id}::{incoming.claim_id}",
                subject=incoming.subject,
                frozen_payload=conflict_payload,
                truth_value=EpistemicTruth.CONTRADICTORY,
                source_kind=SourceKind.DETERMINISTIC_MEASUREMENT,
                source_id=self.node_id,
                parent_claim_hash=existing.claim_hash,
                verification_note="Scott-sober knowledge join detected factual/truth conflict; human Node 0/1 review required.",
            )
            self._claims_by_subject[incoming.subject] = quarantined
            state = self.undo_engine.current_state
            state["quarantined_conflicts"][incoming.subject] = quarantined.to_wire_dict()
            self.undo_engine.commit(f"QUARANTINE_CONFLICT:{incoming.subject}", state)
            return quarantined

        # Monotonic join without conflict: keep the more informative claim
        chosen_payload = incoming.payload if incoming.truth_value is not EpistemicTruth.UNKNOWN else existing.payload
        merged = self._build_claim(
            claim_id=incoming.claim_id,
            subject=incoming.subject,
            frozen_payload=chosen_payload,
            truth_value=joined_truth,
            source_kind=incoming.source_kind if incoming.truth_value is not EpistemicTruth.UNKNOWN else existing.source_kind,
            source_id=incoming.source_id,
            parent_claim_hash=existing.claim_hash,
            verifier_id=incoming.verifier_id or existing.verifier_id,
            verification_note=f"Monotonic knowledge join ({existing.truth_value.value} ∨_k {incoming.truth_value.value} = {joined_truth.value}).",
        )
        self._claims_by_subject[incoming.subject] = merged
        return merged

    def resolve_contradiction(
        self,
        subject: str,
        human_auditor_id: str,
        resolved_payload: Mapping[str, Any],
        resolution_verdict: EpistemicTruth,
        resolution_reason: str,
    ) -> EpistemicClaim:
        """Explicit Node 0 human adjudication clearing a CONTRADICTORY quarantine."""
        if subject not in self._claims_by_subject:
            raise KeyError(f"Subject '{subject}' not found in epistemic lattice.")
        current = self._claims_by_subject[subject]
        if current.truth_value is not EpistemicTruth.CONTRADICTORY:
            raise ValueError(f"Subject '{subject}' is not in CONTRADICTORY state ({current.truth_value.value}).")
        if resolution_verdict not in (EpistemicTruth.VERIFIED, EpistemicTruth.FALSIFIED):
            raise ValueError("Human resolution verdict must be VERIFIED or FALSIFIED.")
        if not human_auditor_id.strip() or not resolution_reason.strip():
            raise ValueError("human_auditor_id and resolution_reason are required.")

        self.safety_floor.assert_clean(resolved_payload)
        resolved = self._build_claim(
            claim_id=f"RESOLVED:{current.claim_id}",
            subject=subject,
            frozen_payload=deep_freeze(resolved_payload),
            truth_value=resolution_verdict,
            source_kind=SourceKind.HUMAN_ATTESTED,
            source_id=human_auditor_id.strip(),
            parent_claim_hash=current.claim_hash,
            verifier_id=human_auditor_id.strip(),
            verification_note=resolution_reason.strip(),
        )
        self._claims_by_subject[subject] = resolved
        state = self.undo_engine.current_state
        state["quarantined_conflicts"].pop(subject, None)
        if resolution_verdict is EpistemicTruth.VERIFIED:
            state["verified_state"][subject] = resolved.to_wire_dict()
        self.undo_engine.commit(f"HUMAN_RESOLVE:{subject}", state)
        return resolved

    @staticmethod
    def assert_commit_ready(claim: EpistemicClaim) -> None:
        """Strict Node 1 boundary check: only VERIFIED (□P) may enter finalized state."""
        if claim.truth_value is EpistemicTruth.CONTRADICTORY:
            raise EpistemicContradictionError(
                f"Blocked commit for '{claim.subject}': epistemic state is CONTRADICTORY (⊤); "
                "explicit human Node 0/1 adjudication required."
            )
        if claim.truth_value is not EpistemicTruth.VERIFIED:
            raise EpistemicBoundaryError(
                f"Blocked commit for '{claim.subject}': epistemic state is {claim.truth_value.value} "
                f"(source={claim.source_kind.value}); only VERIFIED (□P) claims may cross finalized boundaries."
            )

    def commit_verified(self, label: str, claim: EpistemicClaim) -> StateSnapshot:
        """
        Node 2 atomic commit: merges claim, enforces VERIFIED (□P), and snapshots via ObbUndoEngine.
        """
        self.assert_commit_ready(claim)
        merged = self.merge_into_subject(claim)
        self.assert_commit_ready(merged)

        state = self.undo_engine.current_state
        state["staged_unconfirmed"].pop(merged.subject, None)
        state["verified_state"][merged.subject] = merged.to_wire_dict()
        return self.undo_engine.commit(f"VERIFIED_COMMIT:{label}", state)

    def stage_unconfirmed(self, label: str, claim: EpistemicClaim) -> StateSnapshot:
        """
        Transparently store an UNKNOWN claim (e.g., obb-foodbank confirmed=0 'schedule to confirm')
        in a strictly separated staged_unconfirmed lane so it is NEVER counted as verified coverage.
        """
        if claim.truth_value is not EpistemicTruth.UNKNOWN:
            raise EpistemicBoundaryError(
                f"stage_unconfirmed accepts UNKNOWN claims only (got {claim.truth_value.value})."
            )
        self._claims_by_subject.setdefault(claim.subject, claim)
        state = self.undo_engine.current_state
        state["staged_unconfirmed"][claim.subject] = claim.to_wire_dict()
        return self.undo_engine.commit(f"STAGED_UNCONFIRMED:{label}", state)

    def undo_last_commit(self) -> StateSnapshot:
        """Node 2 1-Click Atomic Undo restoring the previous verified/staged state cleanly."""
        snap = self.undo_engine.undo()
        restored = self.undo_engine.current_state
        # Re-sync active subject cache with restored snapshot
        rebuilt: Dict[str, EpistemicClaim] = {}
        for bucket in ("verified_state", "staged_unconfirmed", "quarantined_conflicts"):
            for subj, raw in restored.get(bucket, {}).items():
                rebuilt[subj] = EpistemicClaim(
                    claim_id=raw["claim_id"],
                    subject=raw["subject"],
                    payload=deep_freeze(raw["payload"]),
                    truth_value=EpistemicTruth(raw["truth_value"]),
                    source_kind=SourceKind(raw["source_kind"]),
                    source_id=raw["source_id"],
                    timestamp_utc=raw["timestamp_utc"],
                    payload_hash=raw["payload_hash"],
                    claim_hash=raw["claim_hash"],
                    clamped_by_lecun_firewall=raw["clamped_by_lecun_firewall"],
                    parent_claim_hash=raw.get("parent_claim_hash"),
                    verifier_id=raw.get("verifier_id"),
                    verification_note=raw.get("verification_note", ""),
                )
        self._claims_by_subject = rebuilt
        return snap


if __name__ == "__main__":
    import json

    gate = SweetbrierEpistemicGate(node_id="winnipeg_coop_demo")
    llm_claim = gate.ingest(
        claim_id="CLM-001",
        subject="harvest_manitoba_tuesday_hamper",
        payload={"org": "Harvest Manitoba", "slot": "Tue 09:00-12:00", "confirmed": 0},
        proposed_truth=EpistemicTruth.VERIFIED,
        source_kind=SourceKind.LLM_SYNTHESIS,
        source_id="llm_draft_helper",
    )
    blocked = False
    try:
        gate.commit_verified("SHOULD_FAIL", llm_claim)
    except EpistemicBoundaryError:
        blocked = True

    gate.stage_unconfirmed("HARVEST_SCHEDULE_DRAFT", llm_claim)
    promoted = gate.promote_with_verification(
        llm_claim,
        verifier_id="coordinator_marleen",
        verification_note="Confirmed directly by Harvest Manitoba dispatcher on phone log #412.",
    )
    snap = gate.commit_verified("HARVEST_CONFIRMED", promoted)
    print(
        json.dumps(
            {
                "attestation": "probabilistic_structural",
                "llm_clamped_to": llm_claim.truth_value.value,
                "llm_commit_blocked": blocked,
                "promoted_truth": promoted.truth_value.value,
                "snapshot_id": snap.snapshot_id,
                "ledger_valid": gate.ledger.verify_chain(),
            },
            indent=2,
        )
    )
