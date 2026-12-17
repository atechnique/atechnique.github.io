#!/usr/bin/env python3
"""
Cryptographer-Grade Automated Regression & Security Verification Suite (`test_honesty_layer_v2.py`)

Verifies every v2 security fix and mathematical invariant across all 6 stdlib modules:
  1. Layer 0 (`obb_primitives` + `obb_epistemic_lattice`):
     - PII denylist tripwire blocks SSN, SIN, phone, email, and normalized forbidden keys
     - LLM Source Clamp traps LLM_SYNTHESIS attempting VERIFIED -> UNKNOWN
     - Belnap B4 Knowledge Join quarantines conflicting verified claims as TOP
     - 1-Click atomic rollback restores state while preserving hash-chained ledger integrity
  2. Shield 1 (`obb_fine_grained_pow`):
     - Proves `evaluate_pov_monomial_attack` matches `evaluate_pov` identically at d=4
     - Verifies production issuer REJECTS insecure d < min_secure_dimension(n)
     - Verifies full solve + Lagrange verification + forgery rejection + replay rejection at secure (n=64, d=16)
     - Verifies unauthenticated `issue_challenge()` floods NEVER trigger epoch rotation or unbounded memory
  3. Shield 3 (`obb_info_theoretic_channel`):
     - Verifies Encrypt-then-MAC round-trip + ciphertext bit-flip detection + replay rejection
     - Proves 1-packet pre-MAC pad-wipe DoS (`mac_pad_len=1_000_000_000`, out-of-window offsets,
       and single forged MAC) DOES NOT wipe or desync the receiver pad
     - Proves bounded 3-strike quarantine works on repeated bad MACs against a slot
     - Proves crash-safe `FileBackedPadStore` persistence prevents two-time pad across restarts
     - Proves `ShamirQuorum` catches a corrupted extra share via Reed-Solomon consistency check
  4. Shield 2 (`obb_coupled_tile_sim`):
     - Verifies unit-cell pairwise-order entropy bound (~9.17 bits) & 16-tile array (~146.7 bits)
     - Verifies `DifferentialTilePair` cancels common-mode V_DD and FR-4 humidity epsilon_r drift
       while STILL catching localized invasive microprobe Delta-C_probe loading
  5. Layer 1 (`obb_xroad_epistemic_sidecar`):
     - Verifies authentic NIIS `/r1/...` path and `X-Road-Client` validation
     - Blocks LLM self-certified VERIFIED egress and PII leaks before NIIS Security Server signing
     - Clears human-attested PII-denylist-checked payloads with explicit `X-Sweetbrier-*` provenance headers
"""

from __future__ import annotations

import os
import shutil
import tempfile
import unittest

from obb_coupled_tile_sim import (
    CMOS_28NM_SILICON,
    MAX_UNIT_CELL_ORDER_ENTROPY_BITS,
    PCB_FR4_COUPLED_STRIP,
    CoupledTile3x3,
    CoupledTileArray,
    DifferentialTilePair,
)
from obb_epistemic_lattice import (
    EpistemicBoundaryError,
    EpistemicTruth,
    SourceKind,
    SweetbrierEpistemicGate,
    knowledge_join,
)
from obb_fine_grained_pow import (
    FineGrainedOvIssuer,
    FineGrainedPowError,
    FineGrainedSolution,
    apply_pov_automorphism,
    evaluate_pov,
    evaluate_pov_monomial_attack,
    min_secure_dimension,
    solve_ov_challenge,
)
from obb_info_theoretic_channel import (
    MERSENNE_P,
    AlgorithmicaCivicNode,
    FileBackedPadStore,
    InfoTheoreticEnvelope,
    InfoTheoreticSecurityError,
    OneTimePadBook,
    PadReuseError,
    PadStateTamperError,
    QuorumCorruptionError,
    QuorumThresholdError,
    ShamirQuorum,
    WegmanCarterMac,
    WitnessShare,
)
from obb_primitives import (
    PhysicsConservationFraudError,
    SafetyFloorViolationError,
    canonical_sha256,
)
from obb_xroad_epistemic_sidecar import (
    XRoadEpistemicSidecar,
    XRoadRestRequest,
    XRoadSidecarPolicyError,
)


class TestLayer0EpistemicFirewall(unittest.TestCase):
    def test_pii_clamp_conflict_and_undo(self) -> None:
        gate = SweetbrierEpistemicGate("US-VA-ROA/NGO/test-node")

        # 1. Node 0 PII Denylist Tripwire
        with self.assertRaises(SafetyFloorViolationError):
            gate.ingest(
                claim_id="c-pii",
                subject="guests:intake",
                payload={"count": 1, "phone": "540-555-0199"},
                proposed_truth=EpistemicTruth.UNKNOWN,
                source_kind=SourceKind.LLM_SYNTHESIS,
                source_id="bot",
            )

        # 2. LLM Source Clamp
        llm_claim = gate.ingest(
            claim_id="c-llm",
            subject="meals:sunday",
            payload={"meals_confirmed": 240},
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.LLM_SYNTHESIS,
            source_id="triage_bot",
        )
        self.assertEqual(llm_claim.truth_value, EpistemicTruth.UNKNOWN)
        self.assertTrue(llm_claim.llm_clamped)

        # 3. Physics/accounting conservation failure -> FALSIFIED
        def check_balance(p):
            if p["opening"] - p["disbursed"] != p["closing"]:
                raise PhysicsConservationFraudError("Balance mismatch")

        bad_bal = gate.ingest(
            claim_id="c-bal",
            subject="treasury:nov",
            payload={"opening": 500, "disbursed": 180, "closing": 340},
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.DETERMINISTIC_MEASUREMENT,
            source_id="reconciler",
            physics_verifier=check_balance,
        )
        self.assertEqual(bad_bal.truth_value, EpistemicTruth.FALSIFIED)

        # 4. Belnap TOP quarantine on conflicting verified measurements + 1-Click Undo
        c1 = gate.ingest(
            claim_id="c-bay-1",
            subject="inventory:bay_4",
            payload={"pallets": 12},
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.DETERMINISTIC_MEASUREMENT,
            source_id="dock_scanner",
        )
        gate.merge_into_subject(c1)
        c2 = gate.ingest(
            claim_id="c-bay-2",
            subject="inventory:bay_4",
            payload={"pallets": 9},
            proposed_truth=EpistemicTruth.VERIFIED,
            source_kind=SourceKind.DETERMINISTIC_MEASUREMENT,
            source_id="erp_poller",
        )
        gate.merge_into_subject(c2)
        state = gate.undo_engine.current_state
        self.assertIn("inventory:bay_4", state["quarantined_conflicts"])
        self.assertNotIn("inventory:bay_4", state["verified_state"])
        self.assertEqual(
            knowledge_join(EpistemicTruth.VERIFIED, EpistemicTruth.FALSIFIED),
            EpistemicTruth.CONTRADICTORY,
        )

        gate.undo_last_commit()
        restored = gate.undo_engine.current_state
        self.assertIn("inventory:bay_4", restored["verified_state"])
        self.assertTrue(gate.ledger.verify_chain())

    def test_a1_contradictory_always_quarantined(self) -> None:
        gate = SweetbrierEpistemicGate("US-VA-ROA/NGO/test-a1")

        # (i) Incoming CONTRADICTORY with no prior claim -> quarantined, never in verified_state
        top_only = gate.ingest("c-top1", "subj:1", {"val": 1}, EpistemicTruth.CONTRADICTORY, SourceKind.HUMAN_ATTESTED, "auditor")
        gate.merge_into_subject(top_only)
        s1 = gate.undo_engine.current_state
        self.assertIn("subj:1", s1["quarantined_conflicts"])
        self.assertNotIn("subj:1", s1["verified_state"])
        self.assertNotIn("subj:1", s1["staged_unconfirmed"])

        # (ii) Incoming CONTRADICTORY over VERIFIED -> removes VERIFIED and quarantines
        v2 = gate.ingest("c-v2", "subj:2", {"val": 2}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "auditor")
        gate.merge_into_subject(v2)
        self.assertIn("subj:2", gate.undo_engine.current_state["verified_state"])
        top_over_v = gate.ingest("c-top2", "subj:2", {"val": 99}, EpistemicTruth.CONTRADICTORY, SourceKind.HUMAN_ATTESTED, "auditor")
        gate.merge_into_subject(top_over_v)
        s2 = gate.undo_engine.current_state
        self.assertIn("subj:2", s2["quarantined_conflicts"])
        self.assertNotIn("subj:2", s2["verified_state"])

        # (iii) Incoming VERIFIED over CONTRADICTORY -> stays quarantined & CONTRADICTORY
        v_over_top = gate.ingest("c-v3", "subj:2", {"val": 3}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "auditor")
        gate.merge_into_subject(v_over_top)
        s3 = gate.undo_engine.current_state
        self.assertIn("subj:2", s3["quarantined_conflicts"])
        self.assertNotIn("subj:2", s3["verified_state"])
        self.assertEqual(gate.claims_by_subject()["subj:2"].truth_value, EpistemicTruth.CONTRADICTORY)

    def test_b1_pii_denylist_bypass_payloads_and_allow_zero_counter(self) -> None:
        gate = SweetbrierEpistemicGate("US-VA-ROA/NGO/test-b1")
        clean = gate.ingest("c-clean", "metrics:0", {"beds_open": 4, "pii_bytes": 0}, EpistemicTruth.UNKNOWN, SourceKind.LLM_SYNTHESIS, "bot")
        self.assertEqual(clean.truth_value, EpistemicTruth.UNKNOWN)

        bypass_payloads = [
            {"emailAddress": "alice@example.org"},
            {"phoneNumber": "540-555-0199"},
            {"client_ssn_raw": "redacted-slot"},
            {"pii_bytes": 12},
            {"note": "SSN 123 45 6789 on file"},
            {"note": "Canadian SIN 123 456 789"},
            {"raw_blob": b"embedded SSN 123-45-6789 inside bytes"},
            {"contact": "a@b.c"},
        ]
        for idx, bad_payload in enumerate(bypass_payloads):
            with self.subTest(idx=idx, bad_payload=bad_payload):
                with self.assertRaises(SafetyFloorViolationError):
                    gate.ingest(f"c-bad-{idx}", "guests:bad", bad_payload, EpistemicTruth.UNKNOWN, SourceKind.LLM_SYNTHESIS, "bot")

    def test_d12_canonical_sha256_rejects_nan_and_infinity(self) -> None:
        with self.assertRaises(ValueError):
            canonical_sha256({"val": float("nan")})
        with self.assertRaises(ValueError):
            canonical_sha256({"val": float("inf")})

    def test_nc2_full_4x4_belnap_merge_truth_table_and_lane_guards(self) -> None:
        truths = (
            EpistemicTruth.UNKNOWN,
            EpistemicTruth.VERIFIED,
            EpistemicTruth.FALSIFIED,
            EpistemicTruth.CONTRADICTORY,
        )
        expected_lane = {
            EpistemicTruth.UNKNOWN: "staged_unconfirmed",
            EpistemicTruth.VERIFIED: "verified_state",
            EpistemicTruth.FALSIFIED: "falsified_state",
            EpistemicTruth.CONTRADICTORY: "quarantined_conflicts",
        }
        all_lanes = ("staged_unconfirmed", "verified_state", "falsified_state", "quarantined_conflicts")
        for t1 in truths:
            for t2 in truths:
                with self.subTest(t1=t1.value, t2=t2.value):
                    gate = SweetbrierEpistemicGate("N-C2-TABLE")
                    c1 = gate.ingest("c1", "subj:row", {"step": 1, "t": t1.value}, t1, SourceKind.HUMAN_ATTESTED, "op1")
                    c2 = gate.ingest("c2", "subj:row", {"step": 2, "t": t2.value}, t2, SourceKind.HUMAN_ATTESTED, "op2")
                    gate.merge_into_subject(c1)
                    snap = gate.merge_into_subject(c2)
                    joined = knowledge_join(t1, t2)
                    exp = "quarantined_conflicts" if (t1 is EpistemicTruth.VERIFIED and t2 is EpistemicTruth.VERIFIED) else expected_lane[joined]
                    present_in = [ln for ln in all_lanes if "subj:row" in snap.state[ln]]
                    self.assertEqual(present_in, [exp])

        # Identical-payload (VERIFIED, VERIFIED) stays in verified_state without conflict
        same_gate = SweetbrierEpistemicGate("N-C2-SAME")
        sv1 = same_gate.ingest("sv1", "subj:same", {"ok": 1}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "op1")
        sv2 = same_gate.ingest("sv2", "subj:same", {"ok": 1}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "op2")
        same_gate.merge_into_subject(sv1)
        same_snap = same_gate.merge_into_subject(sv2)
        self.assertEqual([ln for ln in all_lanes if "subj:same" in same_snap.state[ln]], ["verified_state"])

        # stage_unconfirmed rejects non-UNKNOWN; resolve_contradiction rejects UNKNOWN/CONTRADICTORY
        guard_gate = SweetbrierEpistemicGate("N-C2-GUARDS")
        c_ver = guard_gate.ingest("cv", "subj:g", {"ok": 1}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "op1")
        c_fal = guard_gate.ingest("cf", "subj:g", {"ok": 2}, EpistemicTruth.FALSIFIED, SourceKind.HUMAN_ATTESTED, "op2")
        with self.assertRaises(EpistemicBoundaryError):
            guard_gate.stage_unconfirmed("bad_stage", c_ver)
        guard_gate.commit_verified("c1", c_ver)
        guard_gate.merge_into_subject(c_fal)
        with self.assertRaises(ValueError):
            guard_gate.resolve_contradiction("subj:g", "auditor", {"ok": 0}, EpistemicTruth.UNKNOWN, "invalid")
        with self.assertRaises(ValueError):
            guard_gate.resolve_contradiction("subj:g", "auditor", {"ok": 0}, EpistemicTruth.CONTRADICTORY, "invalid")
        res_snap = guard_gate.resolve_contradiction("subj:g", "auditor", {"ok": 99}, EpistemicTruth.FALSIFIED, "confirmed false")
        self.assertIn("subj:g", res_snap.state["falsified_state"])
        self.assertNotIn("subj:g", res_snap.state["quarantined_conflicts"])
        self.assertNotIn("subj:g", res_snap.state["verified_state"])
        self.assertNotIn("subj:g", res_snap.state["staged_unconfirmed"])


class TestShield1FineGrainedPow(unittest.TestCase):
    def test_monomial_attack_matches_direct_and_issuer_blocks_small_d(self) -> None:
        # Prove the O(2^d * n) monomial cheat computes the EXACT same value as direct O(d*n^2) at d=4
        toy_issuer = FineGrainedOvIssuer(n=16, d=4, allow_toy_params=True)
        chal = toy_issuer.issue_challenge()
        direct = evaluate_pov(chal.u0, chal.v0)
        cheated = evaluate_pov_monomial_attack(chal.u0, chal.v0)
        self.assertEqual(direct, cheated)
        self.assertTrue(chal.toy_parameters)

        # Prove production issuer REFUSES insecure d=3 or d=4 by default
        with self.assertRaises(ValueError):
            FineGrainedOvIssuer(n=24, d=3)
        with self.assertRaises(ValueError):
            FineGrainedOvIssuer(n=36, d=4)

        # Automorphism invariance check
        u_t, v_t = apply_pov_automorphism(chal.u0, chal.v0)
        self.assertEqual(evaluate_pov(u_t, v_t), direct)

    def test_secure_d_solve_verify_forgery_replay_and_dos_resistance(self) -> None:
        # n=64 => min_secure_dimension(64) = 16 (2^16 = 65536 >> 64^2 = 4096)
        self.assertEqual(min_secure_dimension(64), 16)
        issuer = FineGrainedOvIssuer(n=16, d=16, epoch_max_verified=2, epoch_max_issued=None, max_pending=8)
        initial_epoch = issuer.epoch_id

        # Unauthenticated challenge flood MUST NOT rotate epoch or grow _pending past max_pending
        for _ in range(30):
            issuer.issue_challenge()
        self.assertEqual(issuer.epoch_id, initial_epoch)
        self.assertLessEqual(issuer.pending_count, 8)

        # Genuine solve & verify
        chal = issuer.issue_challenge()
        self.assertFalse(chal.toy_parameters)
        sol = solve_ov_challenge(chal)
        self.assertTrue(issuer.verify_solution(sol))

        # Replay rejected
        with self.assertRaises(FineGrainedPowError):
            issuer.verify_solution(sol)

        # Forgery (+1 on 1 point) rejected
        chal2 = issuer.issue_challenge()
        sol2 = solve_ov_challenge(chal2)
        tampered = FineGrainedSolution(
            challenge_id=sol2.challenge_id,
            evaluations=((sol2.evaluations[0] + 1) % ((1 << 127) - 1),) + sol2.evaluations[1:],
        )
        with self.assertRaises(FineGrainedPowError):
            issuer.verify_solution(tampered)

    def test_d5_d6_min_secure_dimension_and_single_use_epoch_default(self) -> None:
        self.assertEqual(min_secure_dimension(64), 16)
        self.assertEqual(min_secure_dimension(256), 16)
        self.assertEqual(min_secure_dimension(512), 18)
        self.assertEqual(min_secure_dimension(1024), 20)

        default_issuer = FineGrainedOvIssuer(n=8, d=16)
        self.assertEqual(default_issuer.epoch_max_verified, 1)
        e0 = default_issuer.epoch_id
        chal = default_issuer.issue_challenge()
        sol = solve_ov_challenge(chal)
        self.assertTrue(default_issuer.verify_solution(sol))
        self.assertEqual(default_issuer.epoch_id, e0 + 1)

    def test_nm1_nl1_default_single_issue_blocks_multi_challenge_and_sz_bound(self) -> None:
        strict_issuer = FineGrainedOvIssuer(n=16, d=16)
        self.assertEqual(strict_issuer.epoch_max_issued, 1)
        _ = strict_issuer.issue_challenge()
        for _ in range(7):
            with self.assertRaises(FineGrainedPowError):
                strict_issuer.issue_challenge()
        expected_sz = (2 * strict_issuer.d) / float(MERSENNE_P - (strict_issuer.num_eval_points + 1))
        self.assertEqual(strict_issuer.soundness_error_bound, expected_sz)


class TestShield3InfoTheoreticChannel(unittest.TestCase):
    def test_roundtrip_dos_defense_crash_persistence_and_shamir_cheater(self) -> None:
        self.assertEqual(OneTimePadBook.estimate_drive_longevity_years(1.0, 500, 512), 9357.9)

        with tempfile.TemporaryDirectory() as tmpdir:
            s_store = FileBackedPadStore(os.path.join(tmpdir, "sender.json"))
            r_store = FileBackedPadStore(os.path.join(tmpdir, "receiver.json"))
            raw_pad = os.urandom(16384)
            s_pad, r_pad = OneTimePadBook.create_paired_books(
                "RVBA-PAD-TEST-01", trng_bytes=raw_pad, sender_store=s_store, receiver_store=r_store
            )
            b_s, b_r = OneTimePadBook.create_paired_books("RVBA-PAD-TEST-02", size_bytes=16384)

            alice = AlgorithmicaCivicNode("US-VA-ROA/NGO/rescue-mission")
            bob = AlgorithmicaCivicNode("US-VA-ROA/NGO/council-community-services")
            alice.install_peer_pads(bob.node_id, s_pad, b_r)
            bob.install_peer_pads(alice.node_id, b_s, r_pad)

            # 1. Attack A: 1-packet huge mac_pad_len wipe DoS MUST be rejected with 0 pad burned
            rem_before = r_pad.remaining_bytes
            wipe_env = InfoTheoreticEnvelope(
                pad_id="RVBA-PAD-TEST-01",
                sender_id=alice.node_id,
                receiver_id=bob.node_id,
                service_code="shelter.sync",
                lane="FINALIZED",
                seq_no=1,
                truth_value="VERIFIED",
                otp_offset=0,
                otp_len=32,
                ciphertext_hex=("00" * 32),
                mac_pad_offset=r_pad.mac_start,
                mac_pad_len=1_000_000,  # Huge attacker length
                wc_tag_hex=("00" * 16),
                max_forgery_prob_bound=1e-36,
            )
            with self.assertRaises(InfoTheoreticSecurityError):
                bob.receive_envelope(wipe_env)
            self.assertEqual(r_pad.remaining_bytes, rem_before)

            # 2. Attack B: Single forged MAC on active slot MUST NOT desync legitimate packet
            claim = alice.epistemic_gate.ingest(
                claim_id="IT-001",
                subject="capacity:rescue",
                payload={"beds_open": 6},
                proposed_truth=EpistemicTruth.VERIFIED,
                source_kind=SourceKind.HUMAN_ATTESTED,
                source_id="supervisor",
            )
            forged = InfoTheoreticEnvelope(
                pad_id="RVBA-PAD-TEST-01",
                sender_id=alice.node_id,
                receiver_id=bob.node_id,
                service_code="shelter.sync",
                lane="FINALIZED",
                seq_no=1,
                truth_value="VERIFIED",
                otp_offset=0,
                otp_len=32,
                ciphertext_hex=("aa" * 32),
                mac_pad_offset=r_pad.mac_start,
                mac_pad_len=32,
                wc_tag_hex=("ff" * 16),
                max_forgery_prob_bound=1e-36,
            )
            with self.assertRaises(InfoTheoreticSecurityError):
                bob.receive_envelope(forged)
            self.assertEqual(r_pad.remaining_bytes, rem_before)  # Not wiped after 1 bad MAC!

            # Legitimate packet STILL succeeds cleanly after 1 attacker forgery attempt!
            env, snap = alice.send_claim(bob, "shelter.sync", claim, lane="FINALIZED")
            self.assertIsNotNone(snap)

            # Replay of valid envelope MUST raise PadReuseError
            with self.assertRaises(PadReuseError):
                bob.receive_envelope(env)

            # 3. Crash-recovery persistence: reload sender pad from disk & verify cursor did NOT reset to 0
            reloaded_sender = OneTimePadBook("RVBA-PAD-TEST-01", raw_pad, state_store=s_store)
            next_offset, _ = reloaded_sender.consume_next_otp(16)
            self.assertGreater(next_offset, 0)

        # 4. Shamir 3-of-5 + active-cheater Reed-Solomon detection
        anchors = ["A1", "A2", "A3", "A4", "A5"]
        secret = os.urandom(32)
        shares = ShamirQuorum.split_secret("ROA-Q1", secret, anchors, threshold_t=3)
        self.assertEqual(ShamirQuorum.reconstruct_secret([shares[0], shares[2], shares[4]]), secret)
        self.assertEqual(ShamirQuorum.reconstruct_secret(shares), secret)

        bad_share = WitnessShare(
            quorum_id=shares[3].quorum_id,
            anchor_name=shares[3].anchor_name,
            x_index=shares[3].x_index,
            threshold_t=shares[3].threshold_t,
            total_n=shares[3].total_n,
            secret_byte_len=shares[3].secret_byte_len,
            y_blocks=((shares[3].y_blocks[0] + 1) % ((1 << 127) - 1),) + shares[3].y_blocks[1:],
        )
        with self.assertRaises(QuorumCorruptionError):
            ShamirQuorum.reconstruct_secret([shares[0], shares[1], shares[2], bad_share])

        with self.assertRaises(ValueError):
            WegmanCarterMac.compute_tag(b"hello", r=0, s=123)

    def test_a3_fail_closed_authenticated_pad_store_and_rollback_detection(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            state_path = os.path.join(tmpdir, "pad.json")
            store = FileBackedPadStore(state_path)
            raw_pad = os.urandom(8192)
            book = OneTimePadBook("PAD-A3", raw_pad, state_store=store, initialize=True)
            # Double initialize must fail closed
            with self.assertRaises(PadStateTamperError):
                OneTimePadBook("PAD-A3", raw_pad, state_store=store, initialize=True)

            off1, _ = book.consume_next_otp(32)
            self.assertEqual(off1, 0)
            with open(state_path, "rb") as fh:
                old_state_bytes = fh.read()
            off2, _ = book.consume_next_otp(32)
            self.assertEqual(off2, 32)

            # (i) Delete state file -> fail closed (NEVER resets cursor to 0)
            os.remove(state_path)
            with self.assertRaises(PadStateTamperError):
                OneTimePadBook("PAD-A3", raw_pad, state_store=store)

            # (ii) Roll back old state snapshot against newer monotonic counter -> fail closed
            with open(state_path, "wb") as fh:
                fh.write(old_state_bytes)
            with self.assertRaises(PadStateTamperError):
                OneTimePadBook("PAD-A3", raw_pad, state_store=store)

            # (iii) Corrupt state file -> fail closed
            with open(state_path, "w", encoding="utf-8") as fh:
                fh.write("{bad json")
            with self.assertRaises(PadStateTamperError):
                OneTimePadBook("PAD-A3", raw_pad, state_store=store)

    def test_b4_wegman_carter_matches_closed_form_spec(self) -> None:
        r, s = 987654321, 123456789
        for msg in (b"", b"15bytes_exact!!", b"multi-block authenticated envelope payload check"):
            blocks = WegmanCarterMac.encode_message_blocks(msg)
            spec_int = (sum(b * pow(r, j, MERSENNE_P) for j, b in enumerate(blocks, 1)) + s) % MERSENNE_P
            self.assertEqual(int.from_bytes(WegmanCarterMac.compute_tag(msg, r, s), "big"), spec_int)

    def test_d1_d2_d3_b2_channel_ordering_lane_preburn_and_persistent_mac_budget(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            s_store = FileBackedPadStore(os.path.join(tmpdir, "s.json"))
            r_store = FileBackedPadStore(os.path.join(tmpdir, "r.json"))
            raw_pad = os.urandom(16384)
            s_pad, r_pad = OneTimePadBook.create_paired_books(
                "PAD-ORD", trng_bytes=raw_pad, sender_store=s_store, receiver_store=r_store
            )
            b_s, b_r = OneTimePadBook.create_paired_books("PAD-RET", size_bytes=16384)
            alice = AlgorithmicaCivicNode("NODE/A")
            bob = AlgorithmicaCivicNode("NODE/B")
            alice.install_peer_pads(bob.node_id, s_pad, b_r)
            bob.install_peer_pads(
                alice.node_id,
                b_s,
                r_pad,
                permitted_source_kinds=frozenset({SourceKind.DETERMINISTIC_MEASUREMENT}),
            )

            # D2: Mismatched lane/truth rejected pre-burn with unchanged cursors
            rem_init = r_pad.remaining_bytes
            for bad_lane, bad_truth in (
                ("FINALIZED", "UNKNOWN"),
                ("FINALIZED", "FALSIFIED"),
                ("STAGED_UNCONFIRMED", "VERIFIED"),
                ("UNKNOWN_LANE", "VERIFIED"),
            ):
                bad_env = InfoTheoreticEnvelope(
                    "PAD-ORD", alice.node_id, bob.node_id, "svc", bad_lane, 1, bad_truth,
                    0, 16, "00" * 16, r_pad.mac_start, 32, "00" * 16, 1e-36,
                )
                with self.assertRaises(InfoTheoreticSecurityError):
                    bob.receive_envelope(bad_env)
                self.assertEqual(r_pad.remaining_bytes, rem_init)

            # Construct msg1 (seq=1) held back while msg2 (seq=2) arrives first
            c1 = alice.epistemic_gate.ingest("c1", "bay:1", {"pallets": 10}, EpistemicTruth.VERIFIED, SourceKind.DETERMINISTIC_MEASUREMENT, "scanner")
            import json as _json
            from obb_info_theoretic_channel import WegmanCarterMac as _WC
            # Send c1 onto wire without delivering yet by calling offline helper via manual pad vs c2
            p1 = _json.dumps(c1.to_wire_dict(), sort_keys=True, separators=(",", ":")).encode("utf-8")
            seq1 = s_pad.allocate_send_seq_no()
            off1, k1 = s_pad.consume_next_otp(len(p1))
            ct1 = OneTimePadBook.xor_bytes(p1, k1)
            r1, s1_k, mo1, ml1 = s_pad.draw_uniform_field_pair()
            ab1 = bob._auth_bytes(s_pad.pad_id, alice.node_id, bob.node_id, "svc", "FINALIZED", seq1, "VERIFIED", off1, len(ct1), mo1, ml1, ct1)
            env1 = InfoTheoreticEnvelope(s_pad.pad_id, alice.node_id, bob.node_id, "svc", "FINALIZED", seq1, "VERIFIED", off1, len(ct1), ct1.hex(), mo1, ml1, _WC.compute_tag(ab1, r1, s1_k).hex(), 1e-36)

            c2 = alice.epistemic_gate.ingest("c2", "bay:1", {"pallets": 12}, EpistemicTruth.VERIFIED, SourceKind.DETERMINISTIC_MEASUREMENT, "scanner")
            env2, _ = alice.send_claim(bob, "svc", c2, lane="FINALIZED")
            self.assertEqual(bob.epistemic_gate.undo_engine.current_state["verified_state"]["bay:1"]["payload"]["pallets"], 12)

            # Delayed env1 (valid MAC, older seq_no=1 < recv_max_seq_no=2) MUST be rejected pre-burn
            rem_after_2 = r_pad.remaining_bytes
            with self.assertRaises(InfoTheoreticSecurityError):
                bob.receive_envelope(env1)
            self.assertEqual(r_pad.remaining_bytes, rem_after_2)
            self.assertEqual(bob.epistemic_gate.undo_engine.current_state["verified_state"]["bay:1"]["payload"]["pallets"], 12)

            # D1: commit_verified with conflicting VERIFIED claim quarantines as CONTRADICTORY
            c3 = bob.epistemic_gate.ingest("c3", "bay:1", {"pallets": 99}, EpistemicTruth.VERIFIED, SourceKind.DETERMINISTIC_MEASUREMENT, "erp")
            bob.epistemic_gate.commit_verified("MANUAL", c3)
            self.assertIn("bay:1", bob.epistemic_gate.undo_engine.current_state["quarantined_conflicts"])
            self.assertNotIn("bay:1", bob.epistemic_gate.undo_engine.current_state["verified_state"])

            # B2: peer source_kind policy blocks unauthorized HUMAN_ATTESTED from alice
            c_unauth = alice.epistemic_gate.ingest("c-unauth", "bay:2", {"pallets": 5}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "alice_spoof")
            with self.assertRaises(InfoTheoreticSecurityError):
                alice.send_claim(bob, "svc", c_unauth, lane="FINALIZED")

            # D3: MAC failure budget shared across mac_len={32,48} & offset shift AND persists across restart
            cur_mac = r_pad.mac_cursor
            for attempt_len, off_shift in ((32, 0), (48, 16)):
                bad_mac = InfoTheoreticEnvelope(
                    "PAD-ORD", alice.node_id, bob.node_id, "svc", "FINALIZED", 99, "VERIFIED",
                    r_pad.otp_cursor, 16, "aa" * 16, cur_mac + off_shift, attempt_len, "ff" * 16, 1e-36,
                )
                with self.assertRaises(InfoTheoreticSecurityError):
                    bob.receive_envelope(bad_mac)
            # Simulated restart of receiver pad + node
            reloaded_r = OneTimePadBook("PAD-ORD", raw_pad, state_store=r_store)
            bob2 = AlgorithmicaCivicNode("NODE/B")
            bob2.install_peer_pads(alice.node_id, b_s, reloaded_r)
            bad_mac3 = InfoTheoreticEnvelope(
                "PAD-ORD", alice.node_id, bob2.node_id, "svc", "FINALIZED", 99, "VERIFIED",
                reloaded_r.otp_cursor, 16, "aa" * 16, cur_mac, 64, "ff" * 16, 1e-36,
            )
            with self.assertRaises(InfoTheoreticSecurityError):
                bob2.receive_envelope(bad_mac3)
            self.assertTrue(reloaded_r.tamper_locked)

    def test_d7_shamir_validation_rejects_malformed_shares_cleanly(self) -> None:
        anchors = ["A1", "A2", "A3", "A4"]
        shares = ShamirQuorum.split_secret("Q-VAL", b"secret-root-1234", anchors, threshold_t=2)
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([WitnessShare("Q-VAL", "X0", 0, 2, 4, 16, shares[0].y_blocks), shares[1]])
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([WitnessShare("Q-VAL", "A1", 1, 2, 99, 16, shares[0].y_blocks), shares[1]])
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([shares[0], WitnessShare("Q-VAL", "A1", 2, 2, 4, 16, shares[1].y_blocks)])
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([shares[0], WitnessShare("Q-VAL", "A2", 2, 2, 4, 16, (MERSENNE_P + 5, 1))])

    def test_nh1_separate_counter_dir_detects_state_rollback(self) -> None:
        with tempfile.TemporaryDirectory() as state_dir, tempfile.TemporaryDirectory() as counter_dir:
            state_path = os.path.join(state_dir, "pad_state.json")
            counter_path = os.path.join(counter_dir, "pad_state.monotonic")
            store = FileBackedPadStore(state_path, counter_path=counter_path)
            raw_pad = os.urandom(16384)
            s_pad, _ = OneTimePadBook.create_paired_books("PAD-SEP", trng_bytes=raw_pad, sender_store=store)
            snap_dir = os.path.join(state_dir, "snap_copy")
            shutil.copytree(state_dir, snap_dir)
            s_pad.consume_next_otp(64)
            # Attacker restores entire primary state_dir (both state + any local files), while separate counter_dir holds counter v=2
            for fname in os.listdir(snap_dir):
                shutil.copy2(os.path.join(snap_dir, fname), os.path.join(state_dir, fname))
            with self.assertRaises(PadStateTamperError):
                OneTimePadBook("PAD-SEP", raw_pad, state_store=FileBackedPadStore(state_path, counter_path=counter_path))

    def test_nh2_pre_burn_policy_json_and_truth_validation_preserves_cursors(self) -> None:
        raw_ab = os.urandom(16384)
        s_ab, r_ab = OneTimePadBook.create_paired_books("PAD-NH2", trng_bytes=raw_ab)
        s_ba, r_ba = OneTimePadBook.create_paired_books("PAD-NH2-RET", size_bytes=16384)
        alice = AlgorithmicaCivicNode("NODE/A")
        bob = AlgorithmicaCivicNode("NODE/B")
        alice.install_peer_pads(bob.node_id, s_ab, r_ba)
        bob.install_peer_pads(alice.node_id, s_ba, r_ab, permitted_source_kinds=frozenset({SourceKind.DETERMINISTIC_MEASUREMENT}))
        # Craft authenticated wire envelopes for 3 failure modes: disallowed source_kind, spoofed truth mismatch, malformed JSON
        import json as _json
        for idx, (inner_bytes, claim_truth) in enumerate(
            [
                (
                    _json.dumps(
                        alice.epistemic_gate.ingest("c1", "s:1", {"ok": 1}, EpistemicTruth.VERIFIED, SourceKind.HUMAN_ATTESTED, "op").to_wire_dict(),
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8"),
                    "VERIFIED",
                ),
                (
                    _json.dumps(
                        alice.epistemic_gate.ingest("c2", "s:2", {"ok": 2}, EpistemicTruth.UNKNOWN, SourceKind.LLM_SYNTHESIS, "bot").to_wire_dict(),
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8"),
                    "VERIFIED",
                ),
                (b"{not-valid-json", "VERIFIED"),
            ],
            start=1,
        ):
            seq = s_ab.allocate_send_seq_no()
            off, otp_k = s_ab.consume_next_otp(len(inner_bytes))
            ct = OneTimePadBook.xor_bytes(inner_bytes, otp_k)
            r_val, s_val, m_off, m_len = s_ab.draw_uniform_field_pair()
            ab = alice._auth_bytes("PAD-NH2", alice.node_id, bob.node_id, "svc", "FINALIZED", seq, claim_truth, off, len(ct), m_off, m_len, ct)
            tag = WegmanCarterMac.compute_tag(ab, r_val, s_val).hex()
            env = InfoTheoreticEnvelope("PAD-NH2", alice.node_id, bob.node_id, "svc", "FINALIZED", seq, claim_truth, off, len(ct), ct.hex(), m_off, m_len, tag, 1e-36)
            otp_before, mac_before, seq_before = r_ab.otp_cursor, r_ab.mac_cursor, r_ab.recv_max_seq_no
            with self.assertRaises(InfoTheoreticSecurityError):
                bob.receive_envelope(env)
            self.assertEqual(r_ab.otp_cursor, otp_before)
            self.assertEqual(r_ab.mac_cursor, mac_before)
            self.assertEqual(r_ab.recv_max_seq_no, seq_before)

    def test_nh3_global_persistent_mac_failure_budget_blocks_slot_shifting(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            r_store = FileBackedPadStore(os.path.join(tmpdir, "r.json"))
            raw_ab = os.urandom(32768)
            _, r_pad = OneTimePadBook.create_paired_books("PAD-NH3", trng_bytes=raw_ab, receiver_store=r_store)
            b_s, _ = OneTimePadBook.create_paired_books("PAD-NH3-RET", size_bytes=16384)
            bob = AlgorithmicaCivicNode("NODE/B")
            bob.install_peer_pads("NODE/A", b_s, r_pad)
            # Three failed MAC guesses at disjoint 64B-shifted offsets MUST trip the global q_max=3 lock across restart
            for idx, shift in enumerate((0, 256), start=1):
                bad = InfoTheoreticEnvelope("PAD-NH3", "NODE/A", "NODE/B", "svc", "FINALIZED", idx, "VERIFIED", 0, 16, "aa" * 16, r_pad.mac_cursor + shift, 32, "ff" * 16, 1e-36)
                with self.assertRaises(InfoTheoreticSecurityError):
                    bob.receive_envelope(bad)
            reloaded = OneTimePadBook("PAD-NH3", raw_ab, state_store=r_store)
            bob2 = AlgorithmicaCivicNode("NODE/B")
            bob2.install_peer_pads("NODE/A", b_s, reloaded)
            bad3 = InfoTheoreticEnvelope("PAD-NH3", "NODE/A", "NODE/B", "svc", "FINALIZED", 3, "VERIFIED", 0, 16, "aa" * 16, reloaded.mac_cursor + 512, 32, "ff" * 16, 1e-36)
            with self.assertRaises(InfoTheoreticSecurityError):
                bob2.receive_envelope(bad3)
            self.assertTrue(reloaded.tamper_locked)
            with self.assertRaises(InfoTheoreticSecurityError):
                reloaded.peek_mac_pair(reloaded.mac_cursor + 1024, 32)

    def test_nm6_seq_gap_bound_prevents_cursor_lockout_dos(self) -> None:
        raw_ab = os.urandom(16384)
        _, r_pad = OneTimePadBook.create_paired_books("PAD-GAP", trng_bytes=raw_ab)
        b_s, _ = OneTimePadBook.create_paired_books("PAD-GAP-RET", size_bytes=16384)
        bob = AlgorithmicaCivicNode("NODE/B")
        bob.install_peer_pads("NODE/A", b_s, r_pad)
        env = InfoTheoreticEnvelope("PAD-GAP", "NODE/A", "NODE/B", "svc", "FINALIZED", 5000, "VERIFIED", 0, 16, "aa" * 16, r_pad.mac_cursor, 32, "ff" * 16, 1e-36)
        with self.assertRaises(InfoTheoreticSecurityError):
            bob.receive_envelope(env)
        self.assertEqual(r_pad.recv_max_seq_no, 0)

    def test_nl3_shamir_rejects_bool_as_int_and_x_index_gt_total_n(self) -> None:
        anchors = ["A1", "A2", "A3", "A4"]
        with self.assertRaises((QuorumThresholdError, ValueError)):
            ShamirQuorum.split_secret("Q-BOOL", b"secret-root-1234", anchors, threshold_t=True)  # type: ignore[arg-type]
        shares = ShamirQuorum.split_secret("Q-NL3", b"secret-root-1234", anchors, threshold_t=2)
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([WitnessShare("Q-NL3", "A1", True, 2, 4, 16, shares[0].y_blocks), shares[1]])  # type: ignore[arg-type]
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([WitnessShare("Q-NL3", "A5", 5, 2, 4, 16, shares[0].y_blocks), shares[1]])
        with self.assertRaises(QuorumThresholdError):
            ShamirQuorum.reconstruct_secret([WitnessShare("Q-NL3", "A1", 1, 2, 4, 16, (True, 1)), shares[1]])  # type: ignore[arg-type]


class TestShield2CoupledTileSim(unittest.TestCase):
    def test_order_entropy_and_differential_humidity_cancellation(self) -> None:
        self.assertAlmostEqual(MAX_UNIT_CELL_ORDER_ENTROPY_BITS, 9.169925, places=5)
        arr = CoupledTileArray("ROA-ARR-01", CMOS_28NM_SILICON, num_tiles=16)
        self.assertAlmostEqual(arr.max_raw_order_entropy_bits, 146.72, places=2)
        self.assertEqual(len(arr.raw_puf_bitstring()), 16 * 12)

        # Differential pair on FR-4 PCB: common-mode +5% humidity dielectric drift & +3% V_DD ripple
        gate = SweetbrierEpistemicGate("ROA-HW-TEST")
        exposed = CoupledTile3x3("EXP-1", PCB_FR4_COUPLED_STRIP, manufacturing_seed="board-A")
        ref = CoupledTile3x3("REF-1", PCB_FR4_COUPLED_STRIP, manufacturing_seed="board-A-ref")
        enr = DifferentialTilePair.enroll("PAIR-01", exposed, ref, ratio_tolerance=0.02)

        # Apply uniform common-mode +5% FR-4 moisture epsilon_r shift & +3% V_DD ripple to BOTH tiles
        exp_humid = exposed.with_tamper(dielectric_scale=1.05, substrate_dielectric_scale=1.05, v_dd_scale=1.03)
        ref_humid = ref.with_tamper(dielectric_scale=1.05, substrate_dielectric_scale=1.05, v_dd_scale=1.03)
        c_ok = DifferentialTilePair.attest(exp_humid, ref_humid, enr, gate, "hw-humid")
        self.assertEqual(c_ok.truth_value, EpistemicTruth.VERIFIED)

        # Apply localized +2 pF microprobe to EXPOSED tile ONLY -> MUST catch tamper (FALSIFIED)
        exp_probed = exp_humid.with_tamper(
            delta_c_probe_f=2.0e-12, dielectric_scale=1.05, substrate_dielectric_scale=1.05, v_dd_scale=1.03
        )
        c_bad = DifferentialTilePair.attest(exp_probed, ref_humid, enr, gate, "hw-probed")
        self.assertEqual(c_bad.truth_value, EpistemicTruth.FALSIFIED)


class TestLayer1XRoadSidecar(unittest.TestCase):
    def test_niis_headers_llm_clamp_and_pii_block(self) -> None:
        sidecar = XRoadEpistemicSidecar("US-VA-ROA/NGO/rescue-mission/intake")

        # Reject invalid NIIS REST path
        bad_path = XRoadRestRequest(
            method="POST",
            path="/invalid/api/v1",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds": 5},
        )
        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(
                bad_path, "beds", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED
            )

        # Block LLM self-certified VERIFIED write
        valid_req = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 6, "pii_bytes": 0},
        )
        res_llm = sidecar.filter_outbound_rest(
            valid_req, "beds", SourceKind.LLM_SYNTHESIS, "agent", EpistemicTruth.VERIFIED, require_verified=True
        )
        self.assertFalse(res_llm.allowed)
        self.assertEqual(res_llm.claim.truth_value, EpistemicTruth.UNKNOWN)

        # Block PII even from human
        pii_req = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 6, "ssn": "123-45-6789"},
        )
        res_pii = sidecar.filter_outbound_rest(
            pii_req, "beds", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED
        )
        self.assertFalse(res_pii.allowed)
        self.assertEqual(res_pii.lane, "BLOCKED")

        # Clear human-attested PII-denylist-checked write with X-Sweetbrier-* provenance headers
        res_ok = sidecar.filter_outbound_rest(
            valid_req, "beds", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED, require_verified=True
        )
        self.assertTrue(res_ok.allowed)
        self.assertEqual(res_ok.forwarded_request.headers["X-Sweetbrier-Truth"], "VERIFIED")
        self.assertEqual(res_ok.forwarded_request.headers["X-Road-Client"], "US-VA-ROA/NGO/rescue-mission/intake")

    def test_a2_sidecar_truth_flag_matrix_blocks_falsified_and_top(self) -> None:
        base_req = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 4},
        )
        for allow_staged in (True, False):
            sidecar = XRoadEpistemicSidecar("US-VA-ROA/NGO/rescue-mission/intake", allow_staged_egress=allow_staged)
            for req_v in (True, False):
                for truth in (EpistemicTruth.UNKNOWN, EpistemicTruth.VERIFIED, EpistemicTruth.FALSIFIED, EpistemicTruth.CONTRADICTORY):
                    dec = sidecar.filter_outbound_rest(
                        base_req, f"subj:{req_v}:{truth.value}", SourceKind.HUMAN_ATTESTED, "sup", truth, require_verified=req_v
                    )
                    if truth in (EpistemicTruth.FALSIFIED, EpistemicTruth.CONTRADICTORY):
                        self.assertFalse(dec.allowed)
                        self.assertEqual(dec.lane, "BLOCKED")
                    elif truth is EpistemicTruth.VERIFIED:
                        self.assertTrue(dec.allowed)
                        self.assertEqual(dec.lane, "FINALIZED")
                    else:  # UNKNOWN
                        expected_allowed = (not req_v) and allow_staged
                        self.assertEqual(dec.allowed, expected_allowed)

    def test_b2_d9_sidecar_caller_policy_query_strings_methods_and_service(self) -> None:
        sidecar = XRoadEpistemicSidecar(
            "US-VA-ROA/NGO/rescue-mission/intake",
            caller_source_policy={"llm_bot": SourceKind.LLM_SYNTHESIS, "sup": SourceKind.HUMAN_ATTESTED},
        )
        req_q = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity?dryRun=true",
            headers={
                "X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake",
                "X-Road-Service": "US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            },
            json_body={"beds_open": 4},
        )
        dec_ok = sidecar.filter_outbound_rest(req_q, "beds:q", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED)
        self.assertTrue(dec_ok.allowed)

        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(req_q, "beds:spoof", SourceKind.HUMAN_ATTESTED, "llm_bot", EpistemicTruth.VERIFIED)

        bad_svc = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake", "X-Road-Service": "US-VA-ROA/NGO/ccs/shelter/other"},
            json_body={"beds_open": 4},
        )
        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(bad_svc, "beds:badsvc", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED)

        bad_method = XRoadRestRequest(
            method="TRACE",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 4},
        )
        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(bad_method, "beds:trace", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED)

    def test_nc1_sidecar_blocks_conflicting_verified_quarantine_as_blocked(self) -> None:
        sidecar = XRoadEpistemicSidecar(
            "US-VA-ROA/NGO/rescue-mission/intake",
            caller_source_policy={
                "sup1": SourceKind.HUMAN_ATTESTED,
                "sup2": SourceKind.HUMAN_ATTESTED,
            },
        )
        req1 = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 12},
        )
        dec1 = sidecar.filter_outbound_rest(req1, "shelter:roanoke", SourceKind.HUMAN_ATTESTED, "sup1", EpistemicTruth.VERIFIED)
        self.assertTrue(dec1.allowed)
        self.assertEqual(dec1.lane, "FINALIZED")

        req2 = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 3},
        )
        dec2 = sidecar.filter_outbound_rest(req2, "shelter:roanoke", SourceKind.HUMAN_ATTESTED, "sup2", EpistemicTruth.VERIFIED)
        self.assertFalse(dec2.allowed)
        self.assertEqual(dec2.lane, "BLOCKED")
        self.assertIsNone(dec2.forwarded_request)
        self.assertIn("shelter:roanoke", sidecar.epistemic_gate.undo_engine.current_state["quarantined_conflicts"])

    def test_nl2_sidecar_rejects_path_traversal_and_duplicate_case_headers(self) -> None:
        sidecar = XRoadEpistemicSidecar(
            "US-VA-ROA/NGO/rescue-mission/intake",
            caller_source_policy={"sup": SourceKind.HUMAN_ATTESTED},
        )
        trav_req = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/../admin/wipe",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 1},
        )
        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(trav_req, "shelter:trav", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED)

        dup_hdr_req = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={
                "X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake",
                "x-road-client": "US-VA-ROA/NGO/evil/client",
            },
            json_body={"beds_open": 1},
        )
        with self.assertRaises(XRoadSidecarPolicyError):
            sidecar.filter_outbound_rest(dup_hdr_req, "shelter:duphdr", SourceKind.HUMAN_ATTESTED, "sup", EpistemicTruth.VERIFIED)

    def test_r3_nm1_staged_unknown_blocked_on_quarantined_and_falsified_subjects(self) -> None:
        sidecar = XRoadEpistemicSidecar(
            "US-VA-ROA/NGO/rescue-mission/intake",
            allow_staged_egress=True,
            caller_source_policy={
                "sup1": SourceKind.HUMAN_ATTESTED,
                "sup2": SourceKind.HUMAN_ATTESTED,
                "llm_bot": SourceKind.LLM_SYNTHESIS,
            },
        )
        # 1. Quarantine subject via conflicting VERIFIED claims
        req1 = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 10},
        )
        req2 = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 2},
        )
        sidecar.filter_outbound_rest(req1, "shelter:q", SourceKind.HUMAN_ATTESTED, "sup1", EpistemicTruth.VERIFIED)
        dec_q = sidecar.filter_outbound_rest(req2, "shelter:q", SourceKind.HUMAN_ATTESTED, "sup2", EpistemicTruth.VERIFIED)
        self.assertFalse(dec_q.allowed)
        self.assertIn("shelter:q", sidecar.epistemic_gate.undo_engine.current_state["quarantined_conflicts"])

        # Staged UNKNOWN onto quarantined subject MUST return allowed=False, lane="BLOCKED"
        req_unk = XRoadRestRequest(
            method="POST",
            path="/r1/US-VA-ROA/NGO/ccs/shelter/updateCapacity",
            headers={"X-Road-Client": "US-VA-ROA/NGO/rescue-mission/intake"},
            json_body={"beds_open": 7},
        )
        dec_staged_q = sidecar.filter_outbound_rest(
            req_unk,
            "shelter:q",
            SourceKind.LLM_SYNTHESIS,
            "llm_bot",
            EpistemicTruth.UNKNOWN,
            require_verified=False,
        )
        self.assertFalse(dec_staged_q.allowed)
        self.assertEqual(dec_staged_q.lane, "BLOCKED")
        self.assertIsNone(dec_staged_q.forwarded_request)
        self.assertIn("shelter:q", sidecar.epistemic_gate.undo_engine.current_state["quarantined_conflicts"])

        # 2. Falsify subject in gate directly, then attempt staged UNKNOWN egress onto it
        c_fal = sidecar.epistemic_gate.ingest(
            "fal-id-1", "shelter:fal", {"beds_open": 0}, EpistemicTruth.FALSIFIED, SourceKind.HUMAN_ATTESTED, "sup1"
        )
        sidecar.epistemic_gate.merge_into_subject(c_fal)
        self.assertIn("shelter:fal", sidecar.epistemic_gate.undo_engine.current_state["falsified_state"])
        dec_staged_f = sidecar.filter_outbound_rest(
            req_unk,
            "shelter:fal",
            SourceKind.LLM_SYNTHESIS,
            "llm_bot",
            EpistemicTruth.UNKNOWN,
            require_verified=False,
        )
        self.assertFalse(dec_staged_f.allowed)
        self.assertEqual(dec_staged_f.lane, "BLOCKED")
        self.assertIsNone(dec_staged_f.forwarded_request)
        self.assertIn("shelter:fal", sidecar.epistemic_gate.undo_engine.current_state["falsified_state"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
