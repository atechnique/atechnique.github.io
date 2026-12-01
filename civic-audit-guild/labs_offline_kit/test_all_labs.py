#!/usr/bin/env python3
"""
Automated Offline Verification Suite Across All 4 Modules
=========================================================
Run with:
    python -m unittest discover -s labs_offline_kit -p "test_*.py" -v
"""
from __future__ import annotations

import os
import sys
import unittest

# Ensure sibling and receipts imports work regardless of working directory
KIT_DIR = os.path.dirname(os.path.abspath(__file__))
RECEIPTS_DIR = os.path.join(os.path.dirname(KIT_DIR), "receipts")
for _d in (KIT_DIR, RECEIPTS_DIR):
    if _d not in sys.path:
        sys.path.insert(0, _d)

from lab01_flowchart_and_clamp import (
    SafeInventoryLedger,
    SourceKind,
    TruthState,
    belnap_knowledge_join,
    scrub_pii,
)
from lab02_synthetic_null_mc import (
    holm_bonferroni_adjust,
    mayo_post_data_severity,
    run_synthetic_null_audit,
    student_t_cdf,
)
from lab03_dag_and_bug_bounty import (
    audit_ledger_cycles,
    audit_super_normal_controls,
    cinelli_hazlett_rv,
    simulate_collider_bounty,
)
from lab04_friend_test_template import (
    EXAMPLE_SOLAR_MICRO_LAB,
    FriendTestMicroLab,
    evaluate_friend_test,
)
from lab05_dual_bounty_11d_ledger import (
    CircularBountyFlowError,
    DischargeState,
    DualBountyElevenLedger,
    PrematureSettlementError,
    ZeroSkimViolationError,
    render_public_receipt_html,
)
from receipt_000_edtech_dosage_audit import (
    compute_seat_license_multipliers,
    generate_all as generate_receipt_000,
    run_zero_effect_dosage_simulation,
)


class TestModule1EpistemicGuard(unittest.TestCase):
    def test_llm_cannot_self_certify_verified(self) -> None:
        ledger = SafeInventoryLedger()
        rec = ledger.submit_entry(
            "paracetamol_boxes",
            50,
            "Contact +220 777 1234 or user@utg.edu.gm",
            TruthState.VERIFIED,
            SourceKind.LLM_SYNTHESIS,
        )
        self.assertEqual(rec.truth_state, TruthState.UNKNOWN)
        self.assertEqual(rec.pii_redactions, 2)
        self.assertNotIn("777 1234", rec.note)
        self.assertNotIn("user@utg.edu.gm", rec.note)

    def test_belnap_conflict_and_atomic_undo(self) -> None:
        self.assertEqual(
            belnap_knowledge_join(TruthState.VERIFIED, TruthState.FALSIFIED),
            TruthState.CONTRADICTORY,
        )
        ledger = SafeInventoryLedger()
        h0 = ledger.state_sha256()
        ledger.submit_entry("rice_bags", 40, "Counted", TruthState.VERIFIED, SourceKind.HUMAN_STEWARD)
        self.assertNotEqual(ledger.state_sha256(), h0)
        self.assertTrue(ledger.undo_last_commit())
        self.assertEqual(ledger.state_sha256(), h0)

    def test_scrub_pii_national_id(self) -> None:
        cleaned, count = scrub_pii("Applicant NIN: 199801234567 submitted form.")
        self.assertEqual(count, 1)
        self.assertIn("[REDACTED_PII]", cleaned)


class TestModule2SyntheticNullAndSeverity(unittest.TestCase):
    def test_student_t_cdf_reference_values(self) -> None:
        # Known exact reference: P(T <= 2.024394 | df=38) == 0.975
        p_975 = student_t_cdf(2.02439416, df=38.0)
        self.assertAlmostEqual(p_975, 0.975, places=6)
        self.assertAlmostEqual(student_t_cdf(0.0, df=15.0), 0.5, places=9)

    def test_synthetic_null_exposes_naive_fdr_and_holm_fixes_it(self) -> None:
        rep = run_synthetic_null_audit(n_simulations=300, n_per_group=20, k_outcomes=25, seed=12345)
        # Under 25 independent tests at alpha=0.05, 1 - 0.95^25 = ~72.3% naive study FDR!
        self.assertGreater(rep.naive_false_discovery_rate, 0.60)
        # Holm-Bonferroni brings study-level FWER right down near 5%
        self.assertLessEqual(rep.holm_false_discovery_rate, 0.08)
        # Type M exaggeration cliff at n=20/cell forces significant |d| > 0.60
        self.assertGreater(rep.mean_exaggerated_abs_d_when_naive_sig, 0.60)

    def test_mayo_severity_monotonic_and_coinflip_at_estimate(self) -> None:
        # Claiming mu > observed_diff ALWAYS has exact 0.50 severity (coin flip!)
        sev_at_hat = mayo_post_data_severity(0.80, se_diff=0.35, df=38.0, claimed_min_diff=0.80)
        self.assertAlmostEqual(sev_at_hat, 0.50, places=6)
        sev_modest = mayo_post_data_severity(0.80, se_diff=0.35, df=38.0, claimed_min_diff=0.10)
        self.assertGreater(sev_modest, 0.95)

    def test_holm_bonferroni_monotonicity(self) -> None:
        adj = holm_bonferroni_adjust([0.004, 0.02, 0.20])
        self.assertAlmostEqual(adj[0], 0.012, places=6)
        self.assertAlmostEqual(adj[1], 0.040, places=6)
        self.assertAlmostEqual(adj[2], 0.200, places=6)


class TestModule3DataAndLedgerBugBounties(unittest.TestCase):
    def test_bounty1_collider_flips_correlation_negative(self) -> None:
        pop_r, cond_r = simulate_collider_bounty(n=2500, seed=42)
        self.assertAlmostEqual(pop_r, 0.0, delta=0.06)
        self.assertLess(cond_r, -0.35)

    def test_bounty2_super_normal_control_detector(self) -> None:
        res = audit_super_normal_controls(seed=99)
        self.assertTrue(res.asymmetric_flag)
        self.assertLess(res.biased_p_value, 0.05)
        self.assertLess(abs(res.symmetric_cohen_d), abs(res.biased_cohen_d))

    def test_bounty3_ledger_cycle_genus_catches_zero_net_wash_loop(self) -> None:
        tree_tx = [("Treasury", "School_A", 1000.0), ("Treasury", "School_B", 1000.0)]
        clean = audit_ledger_cycles(tree_tx)
        self.assertEqual(clean.cycle_genus_beta1, 0)
        self.assertFalse(clean.wash_loop_detected)

        wash_tx = [("A", "B", 500.0), ("B", "C", 500.0), ("C", "A", 500.0)]
        wash = audit_ledger_cycles(wash_tx)
        self.assertTrue(wash.all_nets_zero)
        self.assertEqual(wash.cycle_genus_beta1, 1)
        self.assertTrue(wash.wash_loop_detected)

    def test_cinelli_hazlett_rv_bounds(self) -> None:
        self.assertAlmostEqual(cinelli_hazlett_rv(0.0, df=50.0), 0.0, places=9)
        rv = cinelli_hazlett_rv(2.0, df=64.0)
        # Exact Cinelli-Hazlett identity: RV^2 / (1 - RV) == f_q^2 = (2 / 8)^2 = 0.0625
        self.assertAlmostEqual((rv * rv) / (1.0 - rv), 0.0625, places=9)
        self.assertAlmostEqual(rv, 0.22069555, places=6)


class TestModule4FriendTestRubric(unittest.TestCase):
    def test_reference_micro_lab_passes_all_gates(self) -> None:
        rep = evaluate_friend_test(EXAMPLE_SOLAR_MICRO_LAB)
        self.assertTrue(rep.passed_all_gates)

    def test_jargon_and_missing_flowchart_rejected(self) -> None:
        bad_lab = FriendTestMicroLab(
            title="Opaque Lecture",
            author_name="Gatekeeper",
            plain_language_story="By Gauss-Markov and asymptotic homoscedasticity this is trivial.",
            ascii_flowchart_or_dag="none",
            run_simulation_fn=lambda eff, seed: 0.01,  # Always says p=0.01 even under null!
        )
        rep = evaluate_friend_test(bad_lab)
        self.assertFalse(rep.passed_all_gates)
        self.assertFalse(rep.gate1_warm_plain_language)
        self.assertFalse(rep.gate2_flowchart_first)
        self.assertFalse(rep.gate3_synthetic_null_honest)


class TestModule5DualBounty11DLedger(unittest.TestCase):
    def test_zero_skim_violation_rejected(self) -> None:
        ledger = DualBountyElevenLedger()
        with self.assertRaises(ZeroSkimViolationError):
            ledger.book_bounty(
                bounty_id="JDG-BAD-SKIM",
                patron_entity="Donor Pool",
                senior_fellow_us="US Fellow",
                junior_pod_gm="GM Pod",
                delegation_mandate="Audit vendor claim",
                total_bounty_usd=500.00,
                usd_senior_split=225.00,
                usd_gambia_split=225.00,  # $50 skim attempted -> must raise!
            )

    def test_llm_cannot_self_settle_payout(self) -> None:
        ledger = DualBountyElevenLedger()
        valid_sha = "a" * 64
        with self.assertRaises(PrematureSettlementError):
            ledger.book_bounty(
                bounty_id="JDG-LLM-CLAMP",
                patron_entity="Donor Pool",
                senior_fellow_us="US Fellow",
                junior_pod_gm="GM Pod",
                delegation_mandate="Audit vendor claim",
                deliverable_sha256=valid_sha,
                claimed_epistemic_state=TruthState.VERIFIED,
                attestation_source=SourceKind.LLM_SYNTHESIS,  # Clamped to UNKNOWN -> blocks SETTLED!
                discharge_state=DischargeState.SETTLED,
            )

    def test_valid_settled_and_forgiven_axis11_entries_plus_html(self) -> None:
        ledger = DualBountyElevenLedger()
        valid_sha = "b" * 64
        rec1 = ledger.book_bounty(
            bounty_id="JDG-2026-001",
            patron_entity="Howard Alumni Chapter",
            senior_fellow_us="DMV Ex-HHS Biostatistician",
            junior_pod_gm="UTG ICT Pod #1",
            delegation_mandate="Audit school-board EdTech pitch (contact +220 365 0001 scrubbed)",
            deliverable_sha256=valid_sha,
            claimed_epistemic_state=TruthState.VERIFIED,
            attestation_source=SourceKind.DETERMINISTIC_SENSOR,
            discharge_state=DischargeState.SETTLED,
        )
        self.assertEqual(rec1.total_bounty_usd, 500.00)
        self.assertNotIn("365 0001", rec1.delegation_mandate)

        # Axis 11: Explicit on-record forgiveness (patron releases condition openly)
        rec2 = ledger.book_bounty(
            bounty_id="JDG-2026-002",
            patron_entity="Banjul-DC Parish Circle",
            senior_fellow_us="Atlanta Ex-CDC Epidemiologist",
            junior_pod_gm="Disruptive Lab Pod #2",
            delegation_mandate="Unconditional training micro-grant booked as FORGIVEN",
            discharge_state=DischargeState.FORGIVEN,
        )
        self.assertEqual(rec2.discharge_state, DischargeState.FORGIVEN)

        topo = ledger.audit_topology()
        self.assertEqual(topo.cycle_genus_beta1, 0)
        self.assertFalse(topo.wash_loop_detected)

        html_out = render_public_receipt_html(
            record=rec1,
            topo_audit=topo,
            ledger_hash=ledger.ledger_sha256(),
            audit_findings_bullets=["Synthetic null passed."],
        )
        self.assertIn("JDG-2026-001", html_out)
        self.assertIn("$0.00 Admin Skim Verified", html_out)

    def test_circular_kickback_loop_rejected_by_cycle_genus(self) -> None:
        ledger = DualBountyElevenLedger()
        ledger.book_bounty(
            bounty_id="JDG-LOOP-1",
            patron_entity="Entity_A",
            senior_fellow_us="Entity_B",
            junior_pod_gm="Pod_Clean",
            delegation_mandate="First leg",
            discharge_state=DischargeState.ESCROWED,
        )
        with self.assertRaises(CircularBountyFlowError):
            ledger.book_bounty(
                bounty_id="JDG-LOOP-2",
                patron_entity="Entity_B",
                senior_fellow_us="Entity_A",  # Closes cycle Entity_A <-> Entity_B -> beta_1 > 0!
                junior_pod_gm="Pod_Clean_2",
                delegation_mandate="Kickback leg",
                discharge_state=DischargeState.ESCROWED,
            )


class TestPublicAuditReceipt000(unittest.TestCase):
    def test_zero_effect_dosage_filter_manufactures_spurious_gain(self) -> None:
        m = run_zero_effect_dosage_simulation(n_assigned=2500, n_control=2500, true_ai_effect=0.0, seed=20261201)
        # Unbiased ITT recovers ~0.00 SD
        self.assertAlmostEqual(m.itt_cohen_d, 0.0, delta=0.07)
        # Post-treatment >=30 min/wk slice manufactures massive spurious gain > +0.50 SD!
        self.assertGreater(m.vendor_dosage_cohen_d, 0.50)
        self.assertLess(m.vendor_dosage_p_value, 1e-10)
        self.assertLess(m.itt_severity_for_d_gt_025, 0.01)

    def test_seat_license_multiplier_and_html_generation(self) -> None:
        total_usd, rows = compute_seat_license_multipliers(enrolled_students=130_000, headline_usd_per_seat=35.0)
        self.assertAlmostEqual(total_usd, 4_550_000.0, places=2)
        # At 4% repeat login rate, $35/seat becomes $875.00/active learner (25x)!
        repeat_row = [r for r in rows if abs(r.utilization_rate - 0.04) < 1e-9][0]
        self.assertAlmostEqual(repeat_row.effective_usd_per_active_student, 875.00, places=2)
        self.assertAlmostEqual(repeat_row.cost_multiplier, 25.0, places=2)

        _m, html_path = generate_receipt_000()
        self.assertTrue(os.path.exists(html_path))
        with open(html_path, "r", encoding="utf-8") as fh:
            txt = fh.read()
        self.assertIn("JDG-2026-000", txt)
        self.assertIn("NBER WP 35620", txt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
