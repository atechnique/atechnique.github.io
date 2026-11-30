#!/usr/bin/env python3
"""
ONE BIG BACKEND — CORE PRIMITIVES (`obb_primitives.py`)
License: GNU AGPLv3
External Dependencies: 0 (100% Python Standard Library)

Provides the shared zero-dependency primitives required by the Honesty Layer suite:
  - `canonical_sha256`: deterministic canonical JSON SHA-256 digest
  - `deep_freeze` / `deep_thaw`: recursive immutable snapshots for audit safety
  - `PhysicsConservationFraudError`: raised when physical/accounting invariants fail
  - `ObbSafetyFloor`: Node 0 deterministic Zero-PII egress/ingress boundary
  - `ObbLibraryLedger` & `LedgerEntry`: append-only SHA-256 hash-chained local audit log
  - `ObbUndoEngine` & `StateSnapshot`: 1-Click atomic rollback engine
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple


class PhysicsConservationFraudError(ValueError):
    """Raised when a payload violates deterministic accounting or physical conservation laws."""


class SafetyFloorViolationError(PermissionError):
    """Raised when a payload violates the Node 0 Zero-PII floor."""


def deep_freeze(obj: Any) -> Any:
    """Recursively freeze dicts/lists/sets into immutable read-only structures."""
    if isinstance(obj, Mapping):
        return MappingProxyType({k: deep_freeze(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return tuple(deep_freeze(v) for v in obj)
    if isinstance(obj, set):
        return frozenset(deep_freeze(v) for v in obj)
    if isinstance(obj, tuple):
        return tuple(deep_freeze(v) for v in obj)
    return obj


def deep_thaw(obj: Any) -> Any:
    """Recursively convert frozen structures back into plain JSON-serializable Python types."""
    if isinstance(obj, Mapping):
        return {k: deep_thaw(v) for k, v in obj.items()}
    if isinstance(obj, (tuple, list)):
        return [deep_thaw(v) for v in obj]
    if isinstance(obj, (frozenset, set)):
        return sorted((deep_thaw(v) for v in obj), key=repr)
    return obj


def canonical_sha256(obj: Any) -> str:
    """Compute a deterministic SHA-256 hex digest over canonical UTF-8 JSON."""
    thawed = deep_thaw(obj)
    encoded = json.dumps(thawed, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ObbSafetyFloor:
    """
    Node 0 Deterministic Zero-PII Floor.
    Rejects payloads containing forbidden PII keys (SSN, SIN, phone, raw email, street
    address, HMIS client IDs) or string values matching SSN/phone/email patterns.
    """

    FORBIDDEN_KEYS = frozenset(
        {
            "ssn",
            "sin",
            "social_security",
            "social_insurance",
            "phone",
            "phone_number",
            "telephone",
            "mobile",
            "email",
            "email_address",
            "home_address",
            "street_address",
            "dob",
            "date_of_birth",
            "hmis_client_id",
            "resident_name",
            "guest_name",
            "client_name",
            "personal_pii",
        }
    )

    PII_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
        ("SSN_PATTERN", re.compile(r"\b\d{3}-\d{2}-\d{4}\b")),
        ("PHONE_PATTERN", re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)")),
        ("EMAIL_PATTERN", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    )

    def _scan(self, obj: Any, path: str = "$") -> None:
        if isinstance(obj, Mapping):
            for k, v in obj.items():
                key_norm = str(k).strip().lower()
                if key_norm in self.FORBIDDEN_KEYS:
                    # Allow explicit zero-byte counters like pii_bytes=0, never actual PII fields
                    raise SafetyFloorViolationError(
                        f"Node 0 Zero-PII HALT: forbidden key '{k}' at {path}.{k}"
                    )
                self._scan(v, f"{path}.{k}")
        elif isinstance(obj, (list, tuple, set, frozenset)):
            for idx, item in enumerate(obj):
                self._scan(item, f"{path}[{idx}]")
        elif isinstance(obj, str):
            for pat_name, pat in self.PII_PATTERNS:
                if pat.search(obj):
                    raise SafetyFloorViolationError(
                        f"Node 0 Zero-PII HALT: matched {pat_name} inside value at {path}"
                    )

    def assert_clean(self, payload: Any) -> None:
        """Raise SafetyFloorViolationError if any forbidden PII key or pattern is found."""
        self._scan(payload)


@dataclass(frozen=True)
class LedgerEntry:
    """Single immutable record in the local SHA-256 hash-chained audit ledger."""

    sequence: int
    timestamp_utc: str
    event_type: str
    actor: str
    payload_hash: str
    prev_hash: str
    entry_hash: str
    note: str = ""


class ObbLibraryLedger:
    """
    Append-only local SHA-256 audit ledger.
    Note on threat model: SHA-256 hash chaining enforces tamper-evident local integrity under
    standard cryptographic assumptions; see `obb_info_theoretic_channel.py` for Algorithmica
    (zero-computational-hardness) wire authentication.
    """

    GENESIS_HASH: str = "0" * 64

    def __init__(self, safety_floor: Optional[ObbSafetyFloor] = None) -> None:
        self.safety_floor = safety_floor or ObbSafetyFloor()
        self._entries: List[LedgerEntry] = []

    @property
    def entries(self) -> Tuple[LedgerEntry, ...]:
        return tuple(self._entries)

    @property
    def head_hash(self) -> str:
        return self._entries[-1].entry_hash if self._entries else self.GENESIS_HASH

    def append(
        self,
        event_type: str,
        actor: str,
        payload: Any,
        note: str = "",
        skip_pii_check: bool = False,
    ) -> LedgerEntry:
        if not skip_pii_check:
            self.safety_floor.assert_clean(payload)
        seq = len(self._entries) + 1
        ts = datetime.now(timezone.utc).isoformat()
        p_hash = canonical_sha256(payload)
        prev = self.head_hash
        e_hash = canonical_sha256(
            {
                "sequence": seq,
                "timestamp_utc": ts,
                "event_type": event_type,
                "actor": actor,
                "payload_hash": p_hash,
                "prev_hash": prev,
                "note": note,
            }
        )
        entry = LedgerEntry(
            sequence=seq,
            timestamp_utc=ts,
            event_type=event_type,
            actor=actor,
            payload_hash=p_hash,
            prev_hash=prev,
            entry_hash=e_hash,
            note=note,
        )
        self._entries.append(entry)
        return entry

    def verify_chain(self) -> bool:
        prev = self.GENESIS_HASH
        for expected_seq, entry in enumerate(self._entries, start=1):
            if entry.sequence != expected_seq or entry.prev_hash != prev:
                return False
            recomputed = canonical_sha256(
                {
                    "sequence": entry.sequence,
                    "timestamp_utc": entry.timestamp_utc,
                    "event_type": entry.event_type,
                    "actor": entry.actor,
                    "payload_hash": entry.payload_hash,
                    "prev_hash": entry.prev_hash,
                    "note": entry.note,
                }
            )
            if recomputed != entry.entry_hash:
                return False
            prev = entry.entry_hash
        return True


@dataclass(frozen=True)
class StateSnapshot:
    """Immutable point-in-time state snapshot supporting 1-Click atomic rollback."""

    snapshot_id: str
    index: int
    label: str
    state_hash: str
    timestamp_utc: str
    state: Any


class ObbUndoEngine:
    """
    Deterministic snapshot stack for 1-Click Atomic Rollback.
    Every commit pushes a deep-frozen copy; undo restores the prior state while
    preserving an immutable audit record in the attached `ObbLibraryLedger`.
    """

    def __init__(
        self,
        initial_state: Mapping[str, Any],
        ledger: Optional[ObbLibraryLedger] = None,
    ) -> None:
        self.ledger = ledger or ObbLibraryLedger()
        self._stack: List[StateSnapshot] = []
        self._push("INIT", initial_state)

    def _push(self, label: str, state: Any) -> StateSnapshot:
        thawed = copy.deepcopy(deep_thaw(state))
        s_hash = canonical_sha256(thawed)
        idx = len(self._stack)
        snap = StateSnapshot(
            snapshot_id=f"SNAP-{idx:04d}-{s_hash[:8].upper()}",
            index=idx,
            label=label,
            state_hash=s_hash,
            timestamp_utc=datetime.now(timezone.utc).isoformat(),
            state=deep_freeze(thawed),
        )
        self._stack.append(snap)
        self.ledger.append(
            event_type="STATE_SNAPSHOT",
            actor="ObbUndoEngine",
            payload={"snapshot_id": snap.snapshot_id, "label": label, "state_hash": s_hash},
            note=f"Snapshot {snap.snapshot_id} recorded.",
            skip_pii_check=True,
        )
        return snap

    @property
    def history(self) -> Tuple[StateSnapshot, ...]:
        return tuple(self._stack)

    @property
    def current_snapshot(self) -> StateSnapshot:
        return self._stack[-1]

    @property
    def current_state(self) -> Dict[str, Any]:
        """Return a mutable deep copy of the current state for safe transactional edits."""
        return copy.deepcopy(deep_thaw(self._stack[-1].state))

    def commit(self, label: str, new_state: Mapping[str, Any]) -> StateSnapshot:
        return self._push(label, new_state)

    def undo(self) -> StateSnapshot:
        if len(self._stack) <= 1:
            raise IndexError("Cannot undo past initial baseline snapshot (SNAP-0000).")
        popped = self._stack.pop()
        restored = self._stack[-1]
        self.ledger.append(
            event_type="ATOMIC_UNDO",
            actor="ObbUndoEngine",
            payload={
                "reverted_snapshot_id": popped.snapshot_id,
                "restored_snapshot_id": restored.snapshot_id,
                "restored_state_hash": restored.state_hash,
            },
            note=f"Atomic rollback from {popped.snapshot_id} -> {restored.snapshot_id}.",
            skip_pii_check=True,
        )
        return restored
