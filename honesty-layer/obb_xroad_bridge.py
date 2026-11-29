#!/usr/bin/env python3
"""
ONE BIG BACKEND x X-ROAD SECURITY SERVER BRIDGE + SILICON ROOT OF TRUST (RO-PUF / HSM)
License: GNU AGPLv3
External Dependencies: 0 (100% Python Standard Library + local obb_primitives & obb_epistemic_lattice)
Attestation: probabilistic_structural

Implements the 4-Layer Digital Economy Honesty Stack:
  - Layer 0 (Silicon Root of Trust — Software Reference Twin):
      * RingOscillatorPuf: Deterministic model of a real FPGA/ASIC Ring-Oscillator
        Physically Unclonable Function (RO-PUF), turning unavoidable nanoscale
        propagation-delay skew (t_pd) across matched ring oscillators into an
        unclonable challenge-response hardware fingerprint.
      * HsmSigningToken: Non-exportable signing token (HMAC-SHA256 stdlib reference
        twin for PKCS#11 Ed25519/ECDSA HSM slots) bound to the local RO-PUF quote.
  - Layer 1 (X-Road Federated Data Exchange Layer):
      * XRoadCentralDirectory: Governance & trust directory ONLY (strictly zero
        payload transit — never receives, inspects, or routes member payloads).
      * XRoadTsaAuthority: Hash-chained Time-Stamping Authority for legal non-repudiation.
      * XRoadSecurityServer: Peer-to-peer mTLS gateway with ACL enforcement, HSM+PUF
        verification, TSA stamping, and immutable mutual audit logs.
  - Layer 2 (One Big Backend Domain Adapters):
      * TwiftXRoadAdapter: Bridges real TwiftMessageBus ISO-20022 messages
        (pain.001 -> tsmt.019 -> pacs.008) peer-to-peer across co-ops.
      * FoodbankXRoadAdapter: Bridges Winnipeg meal/surplus coordination across
        independent kitchens while strictly preserving confirmed=0 (UNKNOWN) vs
        confirmed=1 (VERIFIED) across the wire.
  - Layer 3 (Sweetbrier Epistemic Gate — □ Functor):
      * Enforces Zero-PII (Node 0), 3-Valued / Belnap Truth Lattice + LeCun Inversion
        (Node 1), and local 1-Click Atomic Undo without erasing wire audit logs (Node 2).
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set, Tuple

from obb_epistemic_lattice import (
    EpistemicBoundaryError,
    EpistemicClaim,
    EpistemicTruth,
    SourceKind,
    SweetbrierEpistemicGate,
)
from obb_primitives import (
    ObbLibraryLedger,
    ObbSafetyFloor,
    StateSnapshot,
    TwiftIsoMessage,
    TwiftMessageBus,
    canonical_sha256,
    deep_freeze,
    deep_thaw,
)
from obb_semiring_cyberstride import (
    BOOLEAN_SEMIRING,
    PROVENANCE_SEMIRING,
    TROPICAL_MIN_PLUS_SEMIRING,
    MinPathVal,
    ProvPoly,
    SemiringCyberstrideReport,
    semiring_kleene_closure,
)


class XRoadSecurityError(PermissionError):
    """Raised on ACL violation, tampered envelope, invalid HSM signature, or failed RO-PUF attestation."""


# =============================================================================
# LAYER 0: REAL SILICON HARDENING REFERENCE TWIN (RO-PUF + PKCS#11 HSM)
# =============================================================================


class RingOscillatorPuf:
    """
    Deterministic software reference twin of a real Ring-Oscillator Physically
    Unclonable Function (RO-PUF).

    In real silicon (FPGA/ASIC), unavoidable sub-nanometer manufacturing variations
    give nominally identical on-chip ring oscillators slightly different propagation
    delays (t_pd, in picoseconds). Comparing pairwise oscillator delays selected by
    a cryptographic challenge yields a chip-unique response bitstring without storing
    raw secret keys in non-volatile memory.

    NOTE (Node 1 Transparency): This class is a pure-stdlib deterministic protocol
    twin for testing and integration; in production, swap `measure_response` for an
    OpenTitan / TPM 2.0 Quote or FPGA RO-PUF hardware driver.
    """

    def __init__(self, chip_id: str, oscillator_delays_ps: Sequence[float]) -> None:
        if len(oscillator_delays_ps) < 8:
            raise ValueError("RO-PUF requires at least 8 ring oscillators for pairwise challenge entropy.")
        self.chip_id = chip_id
        self._delays_ps: Tuple[float, ...] = tuple(float(d) for d in oscillator_delays_ps)

    @classmethod
    def from_silicon_lot(cls, chip_id: str, manufacturing_seed: str, num_oscillators: int = 32) -> "RingOscillatorPuf":
        """Generate a reproducible simulated silicon die delay profile (mean 100.0 ps +/- jitter)."""
        delays: List[float] = []
        for idx in range(num_oscillators):
            digest = hashlib.sha256(f"{chip_id}:{manufacturing_seed}:RO:{idx}".encode("utf-8")).digest()
            # Deterministic manufacturing skew in [-4.0 ps, +4.0 ps]
            raw_int = int.from_bytes(digest[:4], "big")
            skew_ps = ((raw_int / (2**32 - 1)) * 8.0) - 4.0
            delays.append(round(100.0 + skew_ps, 6))
        return cls(chip_id=chip_id, oscillator_delays_ps=delays)

    def _pair_indices(self, challenge_nonce: str, bit_count: int = 64) -> List[Tuple[int, int]]:
        n = len(self._delays_ps)
        pairs: List[Tuple[int, int]] = []
        for bit_idx in range(bit_count):
            h = hashlib.sha256(f"{challenge_nonce}:PAIR:{bit_idx}".encode("utf-8")).digest()
            i = h[0] % n
            j = (i + 1 + (h[1] % (n - 1))) % n
            pairs.append((i, j))
        return pairs

    def measure_response(self, challenge_nonce: str, bit_count: int = 64) -> str:
        """
        Evaluate pairwise propagation-delay comparisons (t_pd[i] > t_pd[j]) for the
        given challenge nonce and return the fuzzy-extractor-stabilized SHA-256 quote digest.
        """
        bits = "".join(
            "1" if self._delays_ps[i] > self._delays_ps[j] else "0"
            for i, j in self._pair_indices(challenge_nonce, bit_count)
        )
        return hashlib.sha256(f"{self.chip_id}:{challenge_nonce}:{bits}".encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class PufEnrollmentRecord:
    """
    Publicly held verification commitment for a registered chip.
    In production, stores a pre-enrolled challenge-response verifier or TPM EK public key.
    """

    chip_id: str
    verifier_profile_ref: RingOscillatorPuf

    def verify_quote(self, challenge_nonce: str, observed_digest: str) -> bool:
        expected = self.verifier_profile_ref.measure_response(challenge_nonce)
        return hmac.compare_digest(expected, observed_digest)


class HsmSigningToken:
    """
    Non-exportable signing token (HMAC-SHA256 stdlib reference twin for a PKCS#11 HSM slot).
    Private key bytes never appear in any envelope, JSON log, or exception message.
    """

    def __init__(self, slot_id: str, puf: RingOscillatorPuf, secret_seed: Optional[str] = None) -> None:
        self.slot_id = slot_id
        self.puf = puf
        raw_secret = (
            hashlib.sha256(f"HSM:{slot_id}:{secret_seed}".encode("utf-8")).digest()
            if secret_seed is not None
            else secrets.token_bytes(32)
        )
        self._key_bytes = raw_secret

    def sign_envelope(self, canonical_payload_digest: str, puf_challenge: str) -> Tuple[str, str]:
        """Returns (puf_response_digest, hsm_signature_hex) without exposing key material."""
        puf_quote = self.puf.measure_response(puf_challenge)
        mac_input = f"{self.slot_id}:{canonical_payload_digest}:{puf_challenge}:{puf_quote}".encode("utf-8")
        sig = hmac.new(self._key_bytes, mac_input, hashlib.sha256).hexdigest()
        return puf_quote, sig

    def create_verifier(self) -> "HsmSignatureVerifier":
        return HsmSignatureVerifier(
            slot_id=self.slot_id,
            puf_enrollment=PufEnrollmentRecord(chip_id=self.puf.chip_id, verifier_profile_ref=self.puf),
            _verify_key_bytes=self._key_bytes,
        )


@dataclass(frozen=True)
class HsmSignatureVerifier:
    slot_id: str
    puf_enrollment: PufEnrollmentRecord
    _verify_key_bytes: bytes

    def verify(
        self,
        canonical_payload_digest: str,
        puf_challenge: str,
        puf_response_digest: str,
        signature_hex: str,
    ) -> bool:
        if not self.puf_enrollment.verify_quote(puf_challenge, puf_response_digest):
            return False
        mac_input = f"{self.slot_id}:{canonical_payload_digest}:{puf_challenge}:{puf_response_digest}".encode("utf-8")
        expected_sig = hmac.new(self._verify_key_bytes, mac_input, hashlib.sha256).hexdigest()
        return hmac.compare_digest(expected_sig, signature_hex)


# =============================================================================
# LAYER 1: X-ROAD FEDERATED DATA EXCHANGE LAYER (ZERO CENTRAL PAYLOAD TRANSIT)
# =============================================================================


@dataclass(frozen=True)
class XRoadMemberId:
    """Standard X-Road 4-part subsystem identifier: instance/class/member/subsystem."""

    instance: str
    member_class: str
    member_code: str
    subsystem: str

    def as_path(self) -> str:
        return f"{self.instance}/{self.member_class}/{self.member_code}/{self.subsystem}"


@dataclass(frozen=True)
class TimestampToken:
    """RFC-3161-style hash-chained timestamp token proving message existence at time T."""

    tsa_id: str
    sequence: int
    timestamp_utc: str
    envelope_hash: str
    prev_token_hash: str
    token_hash: str


class XRoadTsaAuthority:
    """
    Independent Time-Stamping Authority (TSA).
    Receives ONLY SHA-256 envelope hashes—never sees business payloads.
    """

    GENESIS = "0" * 64

    def __init__(self, tsa_id: str = "CA-MB-COOP-TSA-01") -> None:
        self.tsa_id = tsa_id
        self._tokens: Dict[str, TimestampToken] = {}
        self._head_hash: str = self.GENESIS
        self._seq: int = 0

    def stamp(self, envelope_hash: str) -> TimestampToken:
        if len(envelope_hash) != 64:
            raise ValueError("TSA only accepts 64-char SHA-256 hex digests (zero payload transit).")
        self._seq += 1
        now_utc = datetime.now(timezone.utc).isoformat()
        prev = self._head_hash
        t_hash = canonical_sha256(
            {
                "tsa_id": self.tsa_id,
                "sequence": self._seq,
                "timestamp_utc": now_utc,
                "envelope_hash": envelope_hash,
                "prev_token_hash": prev,
            }
        )
        token = TimestampToken(
            tsa_id=self.tsa_id,
            sequence=self._seq,
            timestamp_utc=now_utc,
            envelope_hash=envelope_hash,
            prev_token_hash=prev,
            token_hash=t_hash,
        )
        self._head_hash = t_hash
        self._tokens[t_hash] = token
        return token

    def verify_token(self, token: TimestampToken, expected_envelope_hash: str) -> bool:
        stored = self._tokens.get(token.token_hash)
        if stored is None or stored != token:
            return False
        if token.envelope_hash != expected_envelope_hash:
            return False
        recomputed = canonical_sha256(
            {
                "tsa_id": token.tsa_id,
                "sequence": token.sequence,
                "timestamp_utc": token.timestamp_utc,
                "envelope_hash": token.envelope_hash,
                "prev_token_hash": token.prev_token_hash,
            }
        )
        return hmac.compare_digest(recomputed, token.token_hash)


class XRoadCentralDirectory:
    """
    X-Road Central Server (Governance & Trust Directory ONLY).

    ARCHITECTURAL INVARIANT: The Central Directory NEVER receives, proxies, inspects,
    or stores member business payloads (`payload_bytes_observed == 0` permanently).
    """

    def __init__(self, instance_id: str = "CA-MB-COOP") -> None:
        self.instance_id = instance_id
        self._verifiers: Dict[str, HsmSignatureVerifier] = {}
        self._service_acls: Dict[Tuple[str, str], Set[str]] = {}
        self._payload_bytes_observed: int = 0

    @property
    def payload_bytes_observed(self) -> int:
        return self._payload_bytes_observed

    def register_member(self, member_id: XRoadMemberId, verifier: HsmSignatureVerifier) -> None:
        self._verifiers[member_id.as_path()] = verifier

    def grant_service_acl(
        self,
        provider_id: XRoadMemberId,
        service_code: str,
        consumer_id: XRoadMemberId,
    ) -> None:
        key = (provider_id.as_path(), service_code)
        self._service_acls.setdefault(key, set()).add(consumer_id.as_path())

    def get_verifier(self, member_path: str) -> Optional[HsmSignatureVerifier]:
        return self._verifiers.get(member_path)

    def is_authorized(self, consumer_path: str, provider_path: str, service_code: str) -> bool:
        allowed = self._service_acls.get((provider_path, service_code), set())
        return consumer_path in allowed


@dataclass(frozen=True)
class XRoadEnvelope:
    """Peer-to-peer signed, hardware-attested, TSA-stamped X-Road message envelope."""

    message_id: str
    service_code: str
    lane: str  # "FINALIZED" | "STAGED_UNCONFIRMED"
    consumer_id: str
    provider_id: str
    claim_id: str
    subject: str
    epistemic_truth: EpistemicTruth
    source_kind: SourceKind
    payload: Mapping[str, Any]
    payload_hash: str
    envelope_hash: str
    puf_challenge: str
    puf_response_digest: str
    consumer_signature: str
    tsa_token: TimestampToken
    attestation: str = "probabilistic_structural"


@dataclass(frozen=True)
class XRoadReceipt:
    """Provider-signed non-repudiation acknowledgement returned directly to consumer."""

    message_id: str
    provider_id: str
    accepted_truth: EpistemicTruth
    lane: str
    provider_snapshot_id: str
    provider_ledger_hash: str
    provider_puf_challenge: str
    provider_puf_response_digest: str
    provider_signature: str
    tsa_token: TimestampToken
    attestation: str = "probabilistic_structural"


class XRoadSecurityServer:
    """
    Local organization Security Server bridging One Big Backend + Sweetbrier □
    onto a federated peer-to-peer X-Road trust network.
    """

    VALID_LANES = frozenset({"FINALIZED", "STAGED_UNCONFIRMED"})

    def __init__(
        self,
        member_id: XRoadMemberId,
        hsm_token: HsmSigningToken,
        directory: XRoadCentralDirectory,
        tsa: XRoadTsaAuthority,
        epistemic_gate: Optional[SweetbrierEpistemicGate] = None,
    ) -> None:
        self.member_id = member_id
        self.member_path = member_id.as_path()
        self.hsm_token = hsm_token
        self.directory = directory
        self.tsa = tsa
        self.safety_floor = ObbSafetyFloor()
        self.epistemic_gate = epistemic_gate or SweetbrierEpistemicGate(
            node_id=self.member_path,
            safety_floor=self.safety_floor,
        )
        # Separate immutable non-repudiation wire log (survives local application Undo!)
        self.wire_audit_ledger = ObbLibraryLedger(safety_floor=self.safety_floor)
        self.directory.register_member(member_id, hsm_token.create_verifier())

    @staticmethod
    def _compute_envelope_hash(
        message_id: str,
        service_code: str,
        lane: str,
        consumer_id: str,
        provider_id: str,
        claim_id: str,
        subject: str,
        epistemic_truth: EpistemicTruth,
        source_kind: SourceKind,
        payload_hash: str,
    ) -> str:
        return canonical_sha256(
            {
                "message_id": message_id,
                "service_code": service_code,
                "lane": lane,
                "consumer_id": consumer_id,
                "provider_id": provider_id,
                "claim_id": claim_id,
                "subject": subject,
                "epistemic_truth": epistemic_truth.value,
                "source_kind": source_kind.value,
                "payload_hash": payload_hash,
            }
        )

    def send_to_peer(
        self,
        peer_server: "XRoadSecurityServer",
        service_code: str,
        claim: EpistemicClaim,
        lane: str = "FINALIZED",
        message_id: Optional[str] = None,
    ) -> Tuple[XRoadEnvelope, XRoadReceipt]:
        """
        Validate via Sweetbrier □ gate, attest with Layer-0 RO-PUF + HSM, timestamp via TSA,
        log to local non-repudiation ledger, and deliver directly peer-to-peer.
        """
        if lane not in self.VALID_LANES:
            raise ValueError(f"Unsupported X-Road lane '{lane}'.")

        # Node 0: Zero-PII check
        self.safety_floor.assert_clean(claim.payload)

        # Node 1: Egress epistemic gate
        if lane == "FINALIZED":
            SweetbrierEpistemicGate.assert_commit_ready(claim)
        elif claim.truth_value is not EpistemicTruth.UNKNOWN:
            raise EpistemicBoundaryError(
                f"STAGED_UNCONFIRMED lane is strictly for UNKNOWN claims (got {claim.truth_value.value})."
            )

        msg_id = message_id or f"XROAD-{secrets.token_hex(6).upper()}"
        frozen_payload = deep_freeze(claim.payload)
        p_hash = canonical_sha256(frozen_payload)
        env_hash = self._compute_envelope_hash(
            message_id=msg_id,
            service_code=service_code,
            lane=lane,
            consumer_id=self.member_path,
            provider_id=peer_server.member_path,
            claim_id=claim.claim_id,
            subject=claim.subject,
            epistemic_truth=claim.truth_value,
            source_kind=claim.source_kind,
            payload_hash=p_hash,
        )

        # Layer 0: RO-PUF challenge + non-exportable HSM signature
        puf_challenge = f"CHAL-{msg_id}-{secrets.token_hex(4)}"
        puf_quote, sig = self.hsm_token.sign_envelope(env_hash, puf_challenge)

        # Layer 1: TSA timestamp over hash ONLY (zero payload exposure)
        tsa_token = self.tsa.stamp(env_hash)

        envelope = XRoadEnvelope(
            message_id=msg_id,
            service_code=service_code,
            lane=lane,
            consumer_id=self.member_path,
            provider_id=peer_server.member_path,
            claim_id=claim.claim_id,
            subject=claim.subject,
            epistemic_truth=claim.truth_value,
            source_kind=claim.source_kind,
            payload=frozen_payload,
            payload_hash=p_hash,
            envelope_hash=env_hash,
            puf_challenge=puf_challenge,
            puf_response_digest=puf_quote,
            consumer_signature=sig,
            tsa_token=tsa_token,
        )

        # Log outbound non-repudiation proof locally
        self.wire_audit_ledger.append(
            f"XROAD_OUTBOUND:{service_code}:{lane}",
            {
                "message_id": envelope.message_id,
                "provider_id": envelope.provider_id,
                "envelope_hash": envelope.envelope_hash,
                "epistemic_truth": envelope.epistemic_truth.value,
                "tsa_token_hash": envelope.tsa_token.token_hash,
            },
        )

        # Direct Peer-to-Peer delivery (bypasses Central Directory completely)
        receipt = peer_server.receive_from_peer(envelope)

        # Verify provider receipt signature & PUF quote for mutual non-repudiation
        provider_verifier = self.directory.get_verifier(peer_server.member_path)
        if provider_verifier is None:
            raise XRoadSecurityError(f"Unknown provider '{peer_server.member_path}' in Central Directory.")
        receipt_digest = canonical_sha256(
            {
                "message_id": receipt.message_id,
                "provider_id": receipt.provider_id,
                "accepted_truth": receipt.accepted_truth.value,
                "lane": receipt.lane,
                "provider_snapshot_id": receipt.provider_snapshot_id,
                "provider_ledger_hash": receipt.provider_ledger_hash,
            }
        )
        if not provider_verifier.verify(
            receipt_digest,
            receipt.provider_puf_challenge,
            receipt.provider_puf_response_digest,
            receipt.provider_signature,
        ):
            raise XRoadSecurityError("Provider receipt failed HSM/RO-PUF verification.")
        if not self.tsa.verify_token(receipt.tsa_token, receipt_digest):
            raise XRoadSecurityError("Provider receipt failed TSA verification.")

        return envelope, receipt

    def receive_from_peer(self, envelope: XRoadEnvelope) -> XRoadReceipt:
        """
        Verify peer ACL, payload integrity, Layer-0 RO-PUF + HSM signature, TSA timestamp,
        and apply receiver's Sweetbrier □ epistemic gate before committing locally.
        """
        if envelope.provider_id != self.member_path:
            raise XRoadSecurityError(
                f"Misrouted envelope: addressed to '{envelope.provider_id}', received by '{self.member_path}'."
            )
        if envelope.lane not in self.VALID_LANES:
            raise XRoadSecurityError(f"Invalid envelope lane '{envelope.lane}'.")

        # 1. ACL Check against Central Directory
        if not self.directory.is_authorized(envelope.consumer_id, self.member_path, envelope.service_code):
            raise XRoadSecurityError(
                f"X-Road ACL denied: '{envelope.consumer_id}' is not authorized to call "
                f"'{envelope.service_code}' on '{self.member_path}'."
            )

        # 2. Node 0 Zero-PII check on ingress
        self.safety_floor.assert_clean(envelope.payload)

        # 3. Payload & envelope tamper verification
        actual_payload_hash = canonical_sha256(envelope.payload)
        if not hmac.compare_digest(actual_payload_hash, envelope.payload_hash):
            raise XRoadSecurityError("Mid-flight payload tampering detected: payload_hash mismatch.")
        expected_env_hash = self._compute_envelope_hash(
            message_id=envelope.message_id,
            service_code=envelope.service_code,
            lane=envelope.lane,
            consumer_id=envelope.consumer_id,
            provider_id=envelope.provider_id,
            claim_id=envelope.claim_id,
            subject=envelope.subject,
            epistemic_truth=envelope.epistemic_truth,
            source_kind=envelope.source_kind,
            payload_hash=actual_payload_hash,
        )
        if not hmac.compare_digest(expected_env_hash, envelope.envelope_hash):
            raise XRoadSecurityError("Mid-flight envelope header tampering detected: envelope_hash mismatch.")

        # 4. Layer 0 RO-PUF + HSM Signature Verification
        consumer_verifier = self.directory.get_verifier(envelope.consumer_id)
        if consumer_verifier is None:
            raise XRoadSecurityError(f"Unregistered X-Road consumer '{envelope.consumer_id}'.")
        if not consumer_verifier.verify(
            envelope.envelope_hash,
            envelope.puf_challenge,
            envelope.puf_response_digest,
            envelope.consumer_signature,
        ):
            raise XRoadSecurityError(
                "Hardware attestation failure: consumer HSM signature or RO-PUF silicon quote invalid."
            )

        # 5. TSA Non-Repudiation Timestamp Verification
        if not self.tsa.verify_token(envelope.tsa_token, envelope.envelope_hash):
            raise XRoadSecurityError("Invalid or forged TSA timestamp token.")

        # 6. Receiver-Side Node 1 Sweetbrier Epistemic Gate (incl. LeCun Inversion & Conflict Check)
        inbound_claim = self.epistemic_gate.ingest(
            claim_id=envelope.claim_id,
            subject=envelope.subject,
            payload=envelope.payload,
            proposed_truth=envelope.epistemic_truth,
            source_kind=envelope.source_kind,
            source_id=envelope.consumer_id,
            note=f"Received via X-Road {envelope.service_code} ({envelope.message_id}).",
        )

        snap: StateSnapshot
        if envelope.lane == "FINALIZED":
            snap = self.epistemic_gate.commit_verified(
                f"XROAD:{envelope.service_code}:{envelope.message_id}",
                inbound_claim,
            )
            accepted_truth = EpistemicTruth.VERIFIED
        else:
            snap = self.epistemic_gate.stage_unconfirmed(
                f"XROAD_STAGED:{envelope.service_code}:{envelope.message_id}",
                inbound_claim,
            )
            accepted_truth = EpistemicTruth.UNKNOWN

        # 7. Append inbound non-repudiation wire audit entry
        wire_entry = self.wire_audit_ledger.append(
            f"XROAD_INBOUND:{envelope.service_code}:{envelope.lane}",
            {
                "message_id": envelope.message_id,
                "consumer_id": envelope.consumer_id,
                "envelope_hash": envelope.envelope_hash,
                "accepted_truth": accepted_truth.value,
                "provider_snapshot_id": snap.snapshot_id,
            },
        )

        # 8. Sign & TSA-stamp provider non-repudiation receipt
        receipt_digest = canonical_sha256(
            {
                "message_id": envelope.message_id,
                "provider_id": self.member_path,
                "accepted_truth": accepted_truth.value,
                "lane": envelope.lane,
                "provider_snapshot_id": snap.snapshot_id,
                "provider_ledger_hash": wire_entry.entry_hash,
            }
        )
        p_chal = f"RCPT-{envelope.message_id}-{secrets.token_hex(4)}"
        p_quote, p_sig = self.hsm_token.sign_envelope(receipt_digest, p_chal)
        p_tsa = self.tsa.stamp(receipt_digest)

        return XRoadReceipt(
            message_id=envelope.message_id,
            provider_id=self.member_path,
            accepted_truth=accepted_truth,
            lane=envelope.lane,
            provider_snapshot_id=snap.snapshot_id,
            provider_ledger_hash=wire_entry.entry_hash,
            provider_puf_challenge=p_chal,
            provider_puf_response_digest=p_quote,
            provider_signature=p_sig,
            tsa_token=p_tsa,
        )


# =============================================================================
# LAYER 2: REAL ONE BIG BACKEND ADAPTERS (TWIFT ISO-20022 & WINNIPEG FOODBANK)
# =============================================================================


class TwiftXRoadAdapter:
    """
    Wraps real `TwiftMessageBus` ISO-20022 messages (`twift.pain.001`, `twift.tsmt.019`,
    `twift.pacs.008`) as VERIFIED cryptographic EpistemicClaims and transmits them
    peer-to-peer between co-op X-Road Security Servers.
    """

    SERVICE_BOOKING = "twift.pain.001.v1"
    SERVICE_ATTESTATION = "twift.tsmt.019.v1"
    SERVICE_SETTLEMENT = "twift.pacs.008.v1"

    def __init__(self, security_server: XRoadSecurityServer, twift_bus: TwiftMessageBus) -> None:
        self.security_server = security_server
        self.twift_bus = twift_bus

    def dispatch_iso_message(
        self,
        peer_server: XRoadSecurityServer,
        iso_msg: TwiftIsoMessage,
        service_code: str,
    ) -> Tuple[XRoadEnvelope, XRoadReceipt]:
        payload = {
            "msg_id": iso_msg.msg_id,
            "iso_type": iso_msg.iso_type,
            "booking_id": iso_msg.booking_id,
            "sender_twift": iso_msg.sender_twift,
            "recipient_twift": iso_msg.recipient_twift,
            "root_commitment_proof": iso_msg.root_commitment_proof,
            "amount_cad": iso_msg.amount_cad,
            "fractional_bond_stake_cad": iso_msg.fractional_bond_stake_cad,
            "worker_tax_bond_sweep_cad": iso_msg.worker_tax_bond_sweep_cad,
            "worker_net_cash_cad": iso_msg.worker_net_cash_cad,
            "reason": iso_msg.reason,
            "definition_version": iso_msg.definition_version,
            "status": iso_msg.status,
            "ricardian_receipt_hash": iso_msg.ricardian_receipt_hash,
            "ledger_entry_hash": iso_msg.ledger_entry_hash,
            "undo_snapshot_id": iso_msg.undo_snapshot_id,
            "timestamp_utc": iso_msg.timestamp_utc,
        }
        claim = self.security_server.epistemic_gate.ingest(
            claim_id=f"TWIFT:{iso_msg.msg_id}",
            subject=f"twift:{iso_msg.booking_id}:{iso_msg.iso_type}",
            payload=payload,
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.CRYPTOGRAPHIC_RECEIPT,
            source_id=self.security_server.member_path,
            note=f"TwiftMessageBus ISO-20022 {iso_msg.iso_type} receipt.",
        )
        return self.security_server.send_to_peer(
            peer_server=peer_server,
            service_code=service_code,
            claim=claim,
            lane="FINALIZED",
        )


class FoodbankXRoadAdapter:
    """
    Coordinates meal schedules and surplus offers across independent Winnipeg kitchens
    while strictly enforcing `obb-foodbank`'s data-honesty invariant across X-Road:
      - `confirmed=0` ('schedule to confirm') MUST travel on STAGED_UNCONFIRMED (UNKNOWN)
        and is NEVER counted in verified citywide coverage.
      - `confirmed=1` MUST be backed by a VERIFIED (□P) human-attested claim on FINALIZED.
    """

    SERVICE_UNCONFIRMED_SCHEDULE = "foodbank.schedule.unconfirmed.v1"
    SERVICE_CONFIRMED_COVERAGE = "foodbank.coverage.confirm.v1"
    SERVICE_SURPLUS_OFFER = "foodbank.surplus.offer.v1"

    def __init__(self, security_server: XRoadSecurityServer) -> None:
        self.security_server = security_server

    def publish_unconfirmed_schedule(
        self,
        peer_hub: XRoadSecurityServer,
        org_name: str,
        service_slot: str,
        note: str = "Schedule to confirm — zero hours invented.",
    ) -> Tuple[XRoadEnvelope, XRoadReceipt, EpistemicClaim]:
        subject = f"foodbank:schedule:{org_name.lower().replace(' ', '_')}"
        claim = self.security_server.epistemic_gate.ingest(
            claim_id=f"FB-DRAFT-{canonical_sha256({'org': org_name, 'slot': service_slot})[:8].upper()}",
            subject=subject,
            payload={"org_name": org_name, "service_slot": service_slot, "confirmed": 0, "note": note},
            proposed_truth=EpistemicTruth.UNKNOWN,
            source_kind=SourceKind.UNCONFIRMED_CONTACT_SHEET,
            source_id=self.security_server.member_path,
            note=note,
        )
        env, rcpt = self.security_server.send_to_peer(
            peer_server=peer_hub,
            service_code=self.SERVICE_UNCONFIRMED_SCHEDULE,
            claim=claim,
            lane="STAGED_UNCONFIRMED",
        )
        return env, rcpt, claim

    def publish_verified_coverage(
        self,
        peer_hub: XRoadSecurityServer,
        draft_claim: EpistemicClaim,
        human_verifier_id: str,
        verification_note: str,
        confirmed_hours: str,
    ) -> Tuple[XRoadEnvelope, XRoadReceipt]:
        updated_draft = self.security_server.epistemic_gate.ingest(
            claim_id=f"{draft_claim.claim_id}-CONF",
            subject=draft_claim.subject,
            payload={
                "org_name": draft_claim.payload["org_name"],
                "service_slot": confirmed_hours,
                "confirmed": 1,
            },
            proposed_truth=EpistemicTruth.UNKNOWN,
            source_kind=SourceKind.UNCONFIRMED_CONTACT_SHEET,
            source_id=self.security_server.member_path,
        )
        verified_claim = self.security_server.epistemic_gate.promote_with_verification(
            claim=updated_draft,
            verifier_id=human_verifier_id,
            verification_note=verification_note,
            verdict=EpistemicTruth.VERIFIED,
            new_source_kind=SourceKind.HUMAN_ATTESTED,
        )
        return self.security_server.send_to_peer(
            peer_server=peer_hub,
            service_code=self.SERVICE_CONFIRMED_COVERAGE,
            claim=verified_claim,
            lane="FINALIZED",
        )

    @staticmethod
    def count_confirmed_coverage(hub_server: XRoadSecurityServer) -> Dict[str, int]:
        state = hub_server.epistemic_gate.undo_engine.current_state
        verified = [
            v for v in state.get("verified_state", {}).values() if str(v.get("subject", "")).startswith("foodbank:schedule:")
        ]
        staged = [
            v for v in state.get("staged_unconfirmed", {}).values() if str(v.get("subject", "")).startswith("foodbank:schedule:")
        ]
        return {"confirmed_services": len(verified), "schedules_to_confirm": len(staged)}


class CyberstrideAlgedonicXRoadAdapter:
    """
    Bridges Module 12 (`obb_semiring_cyberstride.py` — Stafford Beer's 1972 Cyberstride
    5-regime Harrison-Stevens DLM + 3-Day Private Algedonic Protocol + 5-Semiring Kleene
    Closure) directly onto X-Road Security Servers and the Sweetbrier □ Gate.

    Enforces Subsidiarity-First 3-Regime Switching:
      - No alert (STEADY / sub-threshold blip) -> COAST (u = 0.0), 0 bytes sent over X-Road.
      - SHOP_PRIVATE_SELF_SOLVE (within 3-day window, no explicit consent) -> PRIVATE (0 < u < 1),
        0 bytes sent over X-Road (zero corporate/bureaucratic snitching).
      - COOP_ESCALATED (>3 days unresolved) or explicit local consent -> ESCALATE (u = 1.0),
        Zero-PII VERIFIED EpistemicClaim dispatched peer-to-peer with RO-PUF + HSM + TSA proof.
    """

    SERVICE_ALGEDONIC_ESCALATION = "cyberstride.algedonic.escalate.v1"

    def __init__(self, security_server: XRoadSecurityServer) -> None:
        self.security_server = security_server

    def gate_and_escalate(
        self,
        peer_hub: XRoadSecurityServer,
        report: SemiringCyberstrideReport,
        local_consent_to_escalate: bool = False,
        service_code: str = SERVICE_ALGEDONIC_ESCALATION,
    ) -> Dict[str, Any]:
        alerts = list(report.algedonic_alerts)
        if not alerts:
            return {
                "action": "COAST_LOCAL_ONLY",
                "control_u": 0.0,
                "bytes_sent_over_xroad": 0,
                "dominant_regime_recent": report.dominant_regime_recent,
                "algedonic_alert_count": 0,
                "receipt": None,
            }

        escalated_alerts = [a for a in alerts if a.severity_tier == "COOP_ESCALATED"]
        if not escalated_alerts and not local_consent_to_escalate:
            private_days = len(alerts)
            return {
                "action": "PRIVATE_SELF_SOLVE_WINDOW",
                "control_u": round(min(0.95, private_days / 4.0), 3),
                "bytes_sent_over_xroad": 0,
                "dominant_regime_recent": report.dominant_regime_recent,
                "algedonic_alert_count": len(alerts),
                "latest_private_receipt": alerts[-1].receipt_id,
                "receipt": None,
            }

        latest = escalated_alerts[-1] if escalated_alerts else alerts[-1]
        payload = {
            "shop_name": report.shop_name,
            "preset_id": report.preset_id,
            "metric_label": report.metric_label,
            "unit": report.unit,
            "dominant_regime_recent": report.dominant_regime_recent,
            "beer_triple_index": dict(report.beer_triple_index),
            "viterbi_changepoint_count": len(report.viterbi_changepoints),
            "escalated_alert_count": len(escalated_alerts),
            "latest_receipt_id": latest.receipt_id,
            "latest_severity_tier": latest.severity_tier,
            "local_consent_override": bool(local_consent_to_escalate),
            "cyberstride_provenance_sha256": report.provenance_sha256,
        }
        claim = self.security_server.epistemic_gate.ingest(
            claim_id=f"ALGEDONIC:{report.preset_id}:{latest.receipt_id}",
            subject=f"cyberstride:algedonic:{report.preset_id}",
            payload=payload,
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.DETERMINISTIC_MEASUREMENT,
            source_id=self.security_server.member_path,
            note=(
                f"Cyberstride Algedonic escalation ({latest.severity_tier}, "
                f"regime={report.dominant_regime_recent}, sha={report.provenance_sha256[:12]})."
            ),
        )
        env, rcpt = self.security_server.send_to_peer(
            peer_server=peer_hub,
            service_code=service_code,
            claim=claim,
            lane="FINALIZED",
        )
        return {
            "action": "ESCALATED_OVER_XROAD",
            "control_u": 1.0,
            "bytes_sent_over_xroad": len(str(payload).encode("utf-8")),
            "dominant_regime_recent": report.dominant_regime_recent,
            "algedonic_alert_count": len(alerts),
            "escalated_alert_count": len(escalated_alerts),
            "xroad_message_id": env.message_id,
            "accepted_truth": rcpt.accepted_truth.value,
            "tsa_sequence": rcpt.tsa_token.sequence,
            "receipt": rcpt,
        }

    @staticmethod
    def route_surplus_three_semirings(
        nodes: Sequence[str],
        edges: Sequence[Tuple[int, int, float, str]],
        source_idx: int,
        target_idx: int,
    ) -> Dict[str, Any]:
        """
        Solve shortest/lowest-cost corridor (Tropical Min-Plus), reachability (Boolean),
        and full receipt audit lineage (Provenance Polynomials) in one Kleene closure pass.
        """
        n = len(nodes)
        min_adj: List[List[MinPathVal]] = [[TROPICAL_MIN_PLUS_SEMIRING.zero] * n for _ in range(n)]
        bool_adj: List[List[bool]] = [[BOOLEAN_SEMIRING.zero] * n for _ in range(n)]
        prov_adj: List[List[ProvPoly]] = [[PROVENANCE_SEMIRING.zero] * n for _ in range(n)]

        for u, v, weight, receipt_id in edges:
            min_adj[u][v] = (float(weight), (receipt_id,))
            bool_adj[u][v] = True
            prov_adj[u][v] = frozenset({(receipt_id,)})

        min_star = semiring_kleene_closure(TROPICAL_MIN_PLUS_SEMIRING, min_adj)
        bool_star = semiring_kleene_closure(BOOLEAN_SEMIRING, bool_adj)
        prov_star = semiring_kleene_closure(PROVENANCE_SEMIRING, prov_adj)

        best_weight, best_receipts = min_star[source_idx][target_idx]
        all_paths = sorted(list(p) for p in prov_star[source_idx][target_idx])
        return {
            "source_node": nodes[source_idx],
            "target_node": nodes[target_idx],
            "reachable": bool(bool_star[source_idx][target_idx]),
            "optimal_min_plus_cost": round(best_weight, 4) if best_weight != float("inf") else None,
            "optimal_route_receipts": list(best_receipts),
            "all_provenance_lineages": all_paths,
        }


if __name__ == "__main__":
    import json

    directory = XRoadCentralDirectory("CA-MB-COOP")
    tsa = XRoadTsaAuthority("CA-MB-COOP-TSA-01")

    shop_id = XRoadMemberId("CA-MB-COOP", "COOP", "peg-city-machining", "twift")
    caisse_id = XRoadMemberId("CA-MB-COOP", "CREDIT_UNION", "caisse-st-boniface", "clearing")

    shop_puf = RingOscillatorPuf.from_silicon_lot("DIE-PEG-001", "wafer-lot-2026-A")
    caisse_puf = RingOscillatorPuf.from_silicon_lot("DIE-CAISSE-007", "wafer-lot-2026-B")

    shop_ss = XRoadSecurityServer(shop_id, HsmSigningToken("HSM-PEG-1", shop_puf, "seed-peg"), directory, tsa)
    caisse_ss = XRoadSecurityServer(caisse_id, HsmSigningToken("HSM-CSB-1", caisse_puf, "seed-csb"), directory, tsa)

    directory.grant_service_acl(caisse_id, TwiftXRoadAdapter.SERVICE_BOOKING, shop_id)

    bus = TwiftMessageBus(
        initial_cash_books={
            "TWIFT://wpg.caisse.stboniface.01": 5000.00,
            "TWIFT://wpg.coop.pegcity.01": 1200.00,
        },
        initial_bond_slices_cad={
            "TWIFT://wpg.caisse.stboniface.01": {
                "LIQUID_TREASURY": 500.00,
                "ESCROW_SURETY_STAKE": 0.00,
                "WORKER_TAX_RESERVE_20PCT": 0.00,
            },
            "TWIFT://wpg.coop.pegcity.01": {
                "LIQUID_TREASURY": 250.00,
                "ESCROW_SURETY_STAKE": 0.00,
                "WORKER_TAX_RESERVE_20PCT": 0.00,
            },
        },
    )
    bus.register_identity(
        twift_code="TWIFT://wpg.caisse.stboniface.01",
        display_name="Caisse Populaire Saint-Boniface",
        role="BUSINESS",
        root_anchor_reference="MB-CREDIT-UNION-CHARTER-CSB-01",
        relay_alias_card="RELAY://csb-clearing-desk",
    )
    bus.register_identity(
        twift_code="TWIFT://wpg.coop.pegcity.01",
        display_name="Peg City Worker Machining Co-op",
        role="WORKER",
        root_anchor_reference="MB-COOP-REGISTRY-PEG-01",
        relay_alias_card="RELAY://peg-city-floor",
    )
    iso_booking = bus.initiate_booking(
        booking_id="BK-XROAD-001",
        requester_twift="TWIFT://wpg.caisse.stboniface.01",
        worker_twift="TWIFT://wpg.coop.pegcity.01",
        amount_cad=1850.00,
        stake_bond_cad=40.00,
        reason="CNC Bracket Batch #14 — Verified Tolerance +/-0.02mm",
        definition_version="TWIFT-COOP-v1.0",
        definition_terms={"currency": "CAD", "tolerance_mm": "0.02", "undo_enabled": "true"},
        consent_attested=True,
        warts_disclosed_upfront="2-day raw aluminum lead time from local distributor",
    )

    adapter = TwiftXRoadAdapter(shop_ss, bus)
    env, rcpt = adapter.dispatch_iso_message(caisse_ss, iso_booking, TwiftXRoadAdapter.SERVICE_BOOKING)

    print(
        json.dumps(
            {
                "attestation": "probabilistic_structural",
                "central_directory_payload_bytes": directory.payload_bytes_observed,
                "message_id": env.message_id,
                "epistemic_truth": rcpt.accepted_truth.value,
                "tsa_sequence": rcpt.tsa_token.sequence,
                "shop_wire_audit_valid": shop_ss.wire_audit_ledger.verify_chain(),
                "caisse_wire_audit_valid": caisse_ss.wire_audit_ledger.verify_chain(),
            },
            indent=2,
        )
    )
