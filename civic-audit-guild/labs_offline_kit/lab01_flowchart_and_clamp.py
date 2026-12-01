#!/usr/bin/env python3
"""
Module 1 Lab: AI as an Honest Friend — Flowcharts First & Deterministic Guards
===============================================================================
Zero external dependencies (Python 3 standard library only).
License: GNU AGPLv3 | Attestation: probabilistic_structural

PLAIN-LANGUAGE STORY (Meeting Learners Where They Are At):
Imagine you help run a community health post in Brikama or a student co-op store
at Faraba Banta. An AI assistant helps your team turn messy voice/text notes into
clean inventory records. That saves hours!

Two things can go wrong if you trust the AI blindly:
  1. The AI sounds super confident ("confirmed=True!") about a number nobody
     actually counted yet.
  2. Someone pastes a note containing a neighbor's phone number (+220 ...) or
     email address, and it gets saved into a shared file by mistake.

Before we write code—or let an AI write code—we draw the 1D decision flowchart:

    [Raw Note + Source Tag]
              |
              v
    (Gate 1: Strip PII?) ---> Scrub +220 phones, emails & ID tags
              |
              v
    (Gate 2: Who said it?) -> If source == "LLM_SYNTHESIS", clampVERIFIED -> UNKNOWN!
              |
              v
    (Gate 3: Belnap B4 Join) -> VERIFIED + FALSIFIED = CONTRADICTORY (Flag human!)
              |
              v
    [Snapshot + Commit to Ledger] <---> [1-Click Atomic Undo if a mistake happens]
"""
from __future__ import annotations

import copy
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import re
from typing import Dict, List, Tuple


class TruthState(str, Enum):
    """Belnap Four-Valued Epistemic Lattice (B4) along the knowledge order."""

    UNKNOWN = "UNKNOWN"              # Neither verified nor falsified yet (AI drafts live here)
    VERIFIED = "VERIFIED"            # Measured by deterministic check or human steward
    FALSIFIED = "FALSIFIED"          # Refuted by measurement or counterfactual check
    CONTRADICTORY = "CONTRADICTORY"  # Both VERIFIED and FALSIFIED reported -> freeze & audit!


class SourceKind(str, Enum):
    """Provenance tag indicating where a claim originated."""

    HUMAN_STEWARD = "HUMAN_STEWARD"
    DETERMINISTIC_SENSOR = "DETERMINISTIC_SENSOR"
    LLM_SYNTHESIS = "LLM_SYNTHESIS"


def belnap_knowledge_join(a: TruthState, b: TruthState) -> TruthState:
    """
    Combine two epistemic reports without silently overwriting conflicts (B4 join):
      - UNKNOWN + X            -> X
      - X + X                  -> X
      - VERIFIED + FALSIFIED   -> CONTRADICTORY
      - CONTRADICTORY + X      -> CONTRADICTORY
    """
    if a == TruthState.UNKNOWN:
        return b
    if b == TruthState.UNKNOWN:
        return a
    if a == b:
        return a
    return TruthState.CONTRADICTORY


def clamp_source_claim(claimed_state: TruthState, source: SourceKind) -> TruthState:
    """
    The LeCun / Honesty Clamp:
    An LLM is a helpful translator and calculator, never an eyewitness.
    If an LLM tries to mark its own unverified output as VERIFIED, clamp it to UNKNOWN.
    """
    if source == SourceKind.LLM_SYNTHESIS and claimed_state == TruthState.VERIFIED:
        return TruthState.UNKNOWN
    return claimed_state


# Patterns for common PII: emails, Gambian (+220) or international phones, and ID numbers
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(r"(?:\+?220[\s-]?\d{3}[\s-]?\d{4}|\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b)")
_NATID_RE = re.compile(r"\b(?:ID|NIN)[:\s#-]*\d{6,14}\b", re.IGNORECASE)


def scrub_pii(text: str) -> Tuple[str, int]:
    """
    Zero-PII Floor: replaces emails, phone numbers (+220 XXX XXXX), and national IDs
    with '[REDACTED_PII]' and returns (clean_text, redaction_count).
    """
    count = 0
    for pattern in (_EMAIL_RE, _PHONE_RE, _NATID_RE):
        text, n = pattern.subn("[REDACTED_PII]", text)
        count += n
    return text, count


@dataclass
class LedgerRecord:
    item_key: str
    quantity: int
    note: str
    truth_state: TruthState
    source: SourceKind
    pii_redactions: int


class SafeInventoryLedger:
    """
    A tiny, reversible operational store with:
      1. Zero-PII Floor
      2. LLM Source Clamp
      3. Belnap B4 conflict detection
      4. 1-Click Atomic Undo + SHA-256 integrity hash
    """

    def __init__(self) -> None:
        self._records: Dict[str, LedgerRecord] = {}
        self._history: List[Dict[str, LedgerRecord]] = []

    def state_sha256(self) -> str:
        serializable = {
            k: {
                "quantity": v.quantity,
                "note": v.note,
                "truth_state": v.truth_state.value,
                "source": v.source.value,
                "pii_redactions": v.pii_redactions,
            }
            for k, v in sorted(self._records.items())
        }
        blob = json.dumps(serializable, sort_keys=True).encode("utf-8")
        return hashlib.sha256(blob).hexdigest()

    def submit_entry(
        self,
        item_key: str,
        quantity: int,
        note: str,
        claimed_state: TruthState,
        source: SourceKind,
    ) -> LedgerRecord:
        # Save atomic snapshot BEFORE mutating state (Node 2 Reversibility)
        self._history.append(copy.deepcopy(self._records))

        clean_note, redactions = scrub_pii(note)
        safe_state = clamp_source_claim(claimed_state, source)

        if item_key in self._records:
            prev = self._records[item_key]
            merged_state = belnap_knowledge_join(prev.truth_state, safe_state)
        else:
            merged_state = safe_state

        rec = LedgerRecord(
            item_key=item_key,
            quantity=quantity,
            note=clean_note,
            truth_state=merged_state,
            source=source,
            pii_redactions=redactions,
        )
        self._records[item_key] = rec
        return rec

    def undo_last_commit(self) -> bool:
        """1-Click Atomic Undo: restores exact state prior to the last submission."""
        if not self._history:
            return False
        self._records = self._history.pop()
        return True

    def get(self, item_key: str) -> LedgerRecord:
        return self._records[item_key]


def run_demo() -> None:
    print("=== Module 1 Demo: Flowcharts First, Belnap B4 Clamp & 1-Click Undo ===")
    ledger = SafeInventoryLedger()
    initial_hash = ledger.state_sha256()

    # 1. AI assistant drafts an entry claiming it is VERIFIED and leaking a +220 phone number
    r1 = ledger.submit_entry(
        item_key="oral_rehydration_packs",
        quantity=120,
        note="AI summary from nurse call +220 365 0001 and nurse@clinic.gm",
        claimed_state=TruthState.VERIFIED,
        source=SourceKind.LLM_SYNTHESIS,
    )
    print(f"[Step 1 - AI Draft] Claimed VERIFIED -> Stored as: {r1.truth_state.value}")
    print(f"          Scrubbed Note ({r1.pii_redactions} PII removed): '{r1.note}'")

    # 2. Human storekeeper physically counts boxes and attests VERIFIED
    r2 = ledger.submit_entry(
        item_key="oral_rehydration_packs",
        quantity=118,
        note="Counted shelf boxes by hand at 09:00",
        claimed_state=TruthState.VERIFIED,
        source=SourceKind.HUMAN_STEWARD,
    )
    print(f"[Step 2 - Human Count] UNKNOWN join VERIFIED -> {r2.truth_state.value}")

    # 3. Conflicting audit sensor flags FALSIFIED -> triggers CONTRADICTORY instead of silent overwrite!
    r3 = ledger.submit_entry(
        item_key="oral_rehydration_packs",
        quantity=90,
        note="Damaged carton seal detected",
        claimed_state=TruthState.FALSIFIED,
        source=SourceKind.DETERMINISTIC_SENSOR,
    )
    print(f"[Step 3 - Conflict Caught] VERIFIED join FALSIFIED -> {r3.truth_state.value} (Human review triggered!)")

    # 4. Undo all 3 steps and verify exact cryptographic state restoration
    ledger.undo_last_commit()
    ledger.undo_last_commit()
    ledger.undo_last_commit()
    print(f"[Step 4 - 1-Click Undo x3] SHA-256 matches clean initial state? {ledger.state_sha256() == initial_hash}")


if __name__ == "__main__":
    run_demo()
