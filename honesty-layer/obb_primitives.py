#!/usr/bin/env python3
"""
ONE BIG BACKEND — CORE PRIMITIVES (`obb_primitives.py`)
License: GNU AGPLv3
External Dependencies: 0 (100% Python Standard Library)

Provides the shared zero-dependency primitives required by the Honesty Layer suite:
  - `canonical_sha256`: deterministic canonical JSON SHA-256 digest over JSON-shaped payloads
  - `deep_freeze` / `deep_thaw`: recursive immutable snapshots for audit safety
  - `PhysicsConservationFraudError`: raised when physical/accounting invariants fail
  - `ObbSafetyFloor`: Node 0 deterministic PII denylist tripwire for egress/ingress boundaries
  - `ObbLibraryLedger` & `LedgerEntry`: in-process, in-memory SHA-256 hash-chained audit log
  - `ObbUndoEngine` & `StateSnapshot`: in-process, in-memory 1-Click atomic rollback engine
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
    """Raised when a payload triggers the Node 0 PII denylist tripwire."""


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
    """
    Compute a deterministic SHA-256 hex digest over canonical UTF-8 JSON for JSON-shaped
    payloads. Non-JSON Python distinctions (e.g., tuple vs. list or int vs. str dict keys)
    normalize under JSON serialization; NaN and Infinity are explicitly rejected.
    """
    thawed = deep_thaw(obj)
    encoded = json.dumps(
        thawed,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class ObbSafetyFloor:
    """
    Node 0 Deterministic PII Denylist Tripwire.
    Rejects payloads containing forbidden PII keys (with camelCase/separator normalization and
    compound token matching) or string/bytes values matching SSN, SIN, phone, or email patterns.
    Scope notice: denylist heuristics catch common leakage classes in demos and local checks;
    high-assurance production endpoints should pair this with strict per-service allowlist schemas.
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

    FORBIDDEN_KEY_TOKENS = frozenset(
        {
            "ssn",
            "sin",
            "phone",
            "telephone",
            "mobile",
            "email",
            "dob",
            "hmis",
        }
    )

    PII_PATTERNS: Tuple[Tuple[str, re.Pattern[str]], ...] = (
        ("SSN_PATTERN", re.compile(r"\b\d{3}[-\s]\d{2}[-\s]\d{4}\b")),
        ("SIN_PATTERN", re.compile(r"\b\d{3}[-\s]\d{3}[-\s]\d{3}\b")),
        ("PHONE_PATTERN", re.compile(r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)")),
        ("EMAIL_PATTERN", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
        ("SHORT_EMAIL_PATTERN", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+\.[A-Za-z]\b")),
    )

    @staticmethod
    def _normalize_key(key: Any) -> str:
        split_camel = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", str(key).strip())
        return re.sub(r"[-.\s]+", "_", split_camel).lower()

    def _scan_text(self, text: str, path: str) -> None:
        for pat_name, pat in self.PII_PATTERNS:
            if pat.search(text):
                raise SafetyFloorViolationError(
                    f"Node 0 PII denylist HALT: matched {pat_name} inside value at {path}"
                )

    def _scan(self, obj: Any, path: str = "$") -> None:
        if isinstance(obj, Mapping):
            for k, v in obj.items():
                key_norm = self._normalize_key(k)
                if key_norm == "pii_bytes":
                    if v != 0:
                        raise SafetyFloorViolationError(
                            f"Node 0 PII denylist HALT: non-zero pii_bytes at {path}.{k}"
                        )
                    continue
                tokens = set(t for t in key_norm.split("_") if t)
                if key_norm in self.FORBIDDEN_KEYS or (tokens & self.FORBIDDEN_KEY_TOKENS):
                    raise SafetyFloorViolationError(
                        f"Node 0 PII denylist HALT: forbidden key '{k}' at {path}.{k}"
                    )
                self._scan(v, f"{path}.{k}")
        elif isinstance(obj, (list, tuple, set, frozenset)):
            for idx, item in enumerate(obj):
                self._scan(item, f"{path}[{idx}]")
        elif isinstance(obj, (bytes, bytearray)):
            self._scan_text(bytes(obj).decode("utf-8", errors="replace"), path)
        elif isinstance(obj, str):
            self._scan_text(obj, path)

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
    In-process, in-memory append-only SHA-256 audit ledger.
    Scope notice: entries and hash chain exist strictly in process memory (lost on restart
    unless flushed to durable external storage); `obb_info_theoretic_channel.py` covers
    persistent write-ahead OTP/MAC state and wire authentication.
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
    In-process, in-memory snapshot stack for 1-Click Atomic Rollback.
    Every commit pushes a deep-frozen copy; undo restores the prior state in memory while
    recording an audit entry in the attached in-memory `ObbLibraryLedger`.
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
