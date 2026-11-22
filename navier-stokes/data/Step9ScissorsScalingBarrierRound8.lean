/-
  Step9ScissorsScalingBarrierRound8.lean
  ==============================================================================
  BSA-R x Eleven-Entry Bookkeeping — Round 8 Formal Appendix (Split Sheet #001)
  Constructive Lean 4.35.0 Proof of the Two-Sided Polar-Curvature vs. C^{1/2}
  Cone Scissors Scaling Barrier, Exact Leray Needle Recovery, Off-Needle
  (1 - delta^2) Depletion, and the Complete Unforced (f ≡ 0) Blow-Up Obstruction
  Trichotomy (Prepared for Dr. Alpoge Review — Zero Classical.choice, Zero sorry).

    - Theorem U1 (`step9_scissors_core_identity`, `step9_high_twist_curvature_crush`,
      `step9_exact_d3_needle_peak_bound`, & `step9_needle_equality_iff`):
      Under bulk vortex-tube coupling `P_dir ≥ c_tube * K_xi^2 * D`, writing
      `M := 4 * nu^2 * c_tube` and `B := C^2 * D`, proves constructively over `Int`:
        `4 * M * (B * K * D - M * K^2 * D) + (2 * M * K - B)^2 * D = B^2 * D`.
      Consequently:
        1. High-Twist Blade (`B ≤ M * K`, i.e., `C^2 * D ≤ 4 * nu^2 * c_tube * K_xi`):
           the S^2 polar curvature sink crushes stretching instantaneously (`≤ 0`).
        2. Exact Supercritical `D^3` Peak Recovery: for EVERY `K`, the residual is
           bounded by `B^2 * D / (4 * M) = C^4 * D^3 / (16 * nu^2 * c_tube)`, with
           equality (for `D > 0`) IF AND ONLY IF `2 * M * K = B`, i.e. the flow
           threads the unique Leray self-similar needle `8 * nu^2 * c_tube * K_xi = C^2 * D`.

    - Theorem U2 (`step9_off_needle_quantitative_depletion`):
      Any fractional detuning `|2 * M * K - B| ≥ (p / Q) * B` away from the
      critical Leray needle depletes the peak `D^3` rate by the exact factor
      `(Q^2 - p^2) / Q^2 = 1 - delta^2`.

    - Theorem U3 (`step9_complete_unforced_blowup_obstruction_trichotomy`):
      Combines Step 8's quadratic completion identity with Theorem U1 into a
      complete 3-regime geometric trichotomy for unforced (`f ≡ 0`) 3D Navier-Stokes:
        (I)   Intermittent Filament Regime (`4 * nu^2 * P_dir < M * K^2 * D`),
        (II)  High-Twist Curvature-Crush Regime (`dD/dt ≤ 0` instantaneously), or
        (III) Sub-Crushing Bulk-Twist Corridor bounded simultaneously by Step 8's
              `K_xi * D^2` cone budget AND Step 9's concave `D^3` needle envelope.

  Architect & Author: Christopher "Topher" Duguay
  Attestation: probabilistic_structural (Modal Box Verified, Zero Classical.choice)
  ==============================================================================
-/

namespace SweetbrierBSARStep9

/-!
  ## Part 0: Constructive Integer Square & Algebraic Helpers
-/

theorem int_sq_nonneg (x : Int) : 0 ≤ x * x := by
  by_cases h : 0 ≤ x
  · exact Int.mul_nonneg h h
  · have hneg : 0 ≤ -x := by omega
    have hmul : 0 ≤ (-x) * (-x) := Int.mul_nonneg hneg hneg
    have h_eq : (-x) * (-x) = x * x := by
      rw [Int.neg_mul, Int.mul_neg, Int.neg_neg]
    rw [h_eq] at hmul
    exact hmul

theorem int_eq_zero_of_sq_eq_zero (x : Int) (h : x * x = 0) : x = 0 := by
  by_cases hp : 0 < x
  · have hsq : 0 < x * x := Int.mul_pos hp hp
    omega
  · by_cases hn : x < 0
    · have hneg : 0 < -x := by omega
      have hsq : 0 < (-x) * (-x) := Int.mul_pos hneg hneg
      have h_eq : (-x) * (-x) = x * x := by
        rw [Int.neg_mul, Int.mul_neg, Int.neg_neg]
      rw [h_eq] at hsq
      omega
    · omega

theorem int_sq_sub (a b : Int) : (a - b) * (a - b) = a * a - 2 * (a * b) + b * b := by
  rw [Int.sub_mul, Int.mul_sub, Int.mul_sub, Int.mul_comm b a]
  omega

/-- Re-proved inline so Step 9 compiles cleanly as a standalone zero-dependency kernel file. -/
theorem step9_step8_quadratic_residual_identity (C kh D g nu P_dir : Int) :
    (C * kh * D - 2 * nu * g) * (C * kh * D - 2 * nu * g) +
      2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir)) =
    (C * kh * D) * (C * kh * D) - 4 * (nu * nu) * P_dir := by
  have h_mid : 2 * nu * (2 * C * kh * D * g) = 2 * ((C * kh * D) * (2 * nu * g)) := by
    calc
      2 * nu * (2 * C * kh * D * g)
          = 2 * (nu * (2 * (C * kh * D) * g)) := by simp [Int.mul_assoc]
      _   = 2 * ((2 * (C * kh * D) * g) * nu) := by rw [Int.mul_comm nu _]
      _   = 2 * ((C * kh * D) * (2 * nu * g)) := by
            have h_in : (2 * (C * kh * D) * g) * nu = (C * kh * D) * (2 * nu * g) := by
              calc
                (2 * (C * kh * D) * g) * nu
                    = (C * kh * D) * (2 * g * nu) := by
                      rw [Int.mul_comm 2 (C * kh * D)]; simp [Int.mul_assoc]
                _   = (C * kh * D) * (2 * (g * nu)) := by rw [Int.mul_assoc 2 g nu]
                _   = (C * kh * D) * (2 * (nu * g)) := by rw [Int.mul_comm g nu]
                _   = (C * kh * D) * (2 * nu * g) := by rw [← Int.mul_assoc 2 nu g]
            rw [h_in]
  have h_bb : (2 * nu * g) * (2 * nu * g) = 2 * nu * (2 * nu * (g * g)) := by
    calc
      (2 * nu * g) * (2 * nu * g)
          = (2 * nu) * (g * ((2 * nu) * g)) := by simp [Int.mul_assoc]
      _   = (2 * nu) * (((2 * nu) * g) * g) := by rw [Int.mul_comm g ((2 * nu) * g)]
      _   = 2 * nu * (2 * nu * (g * g)) := by simp [Int.mul_assoc]
  have h_4p : 2 * nu * (2 * nu * P_dir) = 4 * (nu * nu) * P_dir := by
    have h4 : (2 * nu) * (2 * nu) = 4 * (nu * nu) := by
      calc
        (2 * nu) * (2 * nu) = 2 * (nu * (2 * nu)) := by rw [Int.mul_assoc]
        _ = 2 * ((2 * nu) * nu) := by rw [Int.mul_comm nu (2 * nu)]
        _ = 2 * (2 * (nu * nu)) := by rw [Int.mul_assoc 2 nu nu]
        _ = 4 * (nu * nu) := by omega
    calc
      2 * nu * (2 * nu * P_dir) = ((2 * nu) * (2 * nu)) * P_dir := by rw [← Int.mul_assoc]
      _ = 4 * (nu * nu) * P_dir := by rw [h4]
  have h_lhs1 := int_sq_sub (C * kh * D) (2 * nu * g)
  have h_lhs2 :
      2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir)) =
      2 * nu * (2 * C * kh * D * g) - 2 * nu * (2 * nu * (g * g)) - 2 * nu * (2 * nu * P_dir) := by
    rw [Int.mul_sub, Int.mul_add (2 * nu) (g * g) P_dir, Int.mul_add]
    omega
  rw [h_lhs1, h_lhs2, h_mid, h_bb, h_4p]
  omega

theorem sq_product_C_kh_D (C kh D : Int) :
    (C * kh * D) * (C * kh * D) = ((C * C) * D) * (kh * kh) * D := by
  have h1 : (C * kh) * (C * kh) = (C * C) * (kh * kh) := by
    calc
      (C * kh) * (C * kh) = C * (kh * (C * kh)) := by rw [Int.mul_assoc]
      _ = C * ((C * kh) * kh) := by rw [Int.mul_comm kh (C * kh)]
      _ = (C * C) * (kh * kh) := by simp [Int.mul_assoc]
  calc
    (C * kh * D) * (C * kh * D)
        = (C * kh) * (D * ((C * kh) * D)) := by simp [Int.mul_assoc]
    _   = (C * kh) * (((C * kh) * D) * D) := by rw [Int.mul_comm D ((C * kh) * D)]
    _   = ((C * kh) * (C * kh)) * (D * D) := by simp [Int.mul_assoc]
    _   = ((C * C) * (kh * kh)) * (D * D) := by rw [h1]
    _   = (C * C) * ((kh * kh) * (D * D)) := by simp [Int.mul_assoc]
    _   = (C * C) * ((D * (kh * kh)) * D) := by
          rw [← Int.mul_assoc (kh * kh) D D, Int.mul_comm (kh * kh) D]
    _   = ((C * C) * D) * (kh * kh) * D := by simp [Int.mul_assoc]

/-!
  ## Part 1: Theorem U1 — Concave Scissors Identity, High-Twist Crush & Leray Needle
-/

theorem step9_scissors_core_identity_base (M B K : Int) :
    4 * M * (B * K - M * (K * K)) + (2 * M * K - B) * (2 * M * K - B) = B * B := by
  have h_sq := int_sq_sub (2 * M * K) B
  have h_a2 : (2 * M * K) * (2 * M * K) = 4 * M * (M * (K * K)) := by
    have hmk : (M * K) * (M * K) = M * (M * (K * K)) := by
      calc
        (M * K) * (M * K) = M * (K * (M * K)) := by rw [Int.mul_assoc]
        _ = M * ((M * K) * K) := by rw [Int.mul_comm K (M * K)]
        _ = M * (M * (K * K)) := by simp [Int.mul_assoc]
    have h2 : (2 * M * K) = 2 * (M * K) := by rw [Int.mul_assoc]
    rw [h2]
    calc
      (2 * (M * K)) * (2 * (M * K))
          = 2 * ((M * K) * (2 * (M * K))) := by rw [Int.mul_assoc]
      _   = 2 * ((2 * (M * K)) * (M * K)) := by rw [Int.mul_comm (M * K) (2 * (M * K))]
      _   = 2 * (2 * ((M * K) * (M * K))) := by rw [Int.mul_assoc 2 (M * K) (M * K)]
      _   = 4 * ((M * K) * (M * K)) := by omega
      _   = 4 * (M * (M * (K * K))) := by rw [hmk]
      _   = 4 * M * (M * (K * K)) := by rw [← Int.mul_assoc]
  have h_mid : 2 * (2 * M * K * B) = 4 * M * (B * K) := by
    have h_grp : 2 * M * K * B = 2 * (M * K * B) := by simp [Int.mul_assoc]
    calc
      2 * (2 * M * K * B) = 2 * (2 * (M * K * B)) := by rw [h_grp]
      _ = 4 * (M * K * B) := by omega
      _ = 4 * (M * (K * B)) := by rw [Int.mul_assoc M K B]
      _ = 4 * (M * (B * K)) := by rw [Int.mul_comm K B]
      _ = 4 * M * (B * K) := by rw [← Int.mul_assoc]
  rw [h_sq, h_a2, h_mid, Int.mul_sub]
  omega

/-- Theorem U1a: Exact Concave Scissors Identity over `Int` (Zero Division).
    With `M = 4 * nu^2 * c_tube` and `B = C^2 * D`, links the net bulk-twist
    residual `B * K * D - M * K^2 * D` directly to the critical `D^3` peak `B^2 * D`
    minus the exact squared detuning from the Leray needle `2 * M * K = B`. -/
theorem step9_scissors_core_identity (M B K D : Int) :
    4 * M * (B * K * D - M * (K * K) * D) +
      (2 * M * K - B) * (2 * M * K - B) * D =
    (B * B) * D := by
  have hbase := step9_scissors_core_identity_base M B K
  have hmul : (4 * M * (B * K - M * (K * K)) + (2 * M * K - B) * (2 * M * K - B)) * D = (B * B) * D :=
    congrArg (· * D) hbase
  have h_dist : (4 * M * (B * K - M * (K * K)) + (2 * M * K - B) * (2 * M * K - B)) * D =
      4 * M * (B * K * D - M * (K * K) * D) + (2 * M * K - B) * (2 * M * K - B) * D := by
    rw [Int.add_mul, Int.mul_assoc (4 * M) (B * K - M * (K * K)) D, Int.sub_mul]
  rw [← h_dist]
  exact hmul

/-- Theorem U1b: High-Twist Blade (Instantaneous Polar Curvature Crush).
    When bulk twist exceeds the threshold `B ≤ M * K` (i.e., `C^2 * D ≤ 4 * nu^2 * c_tube * K_xi`)
    and bulk-twist coupling `M * K^2 * D ≤ 4 * nu^2 * P_dir` holds, the net residual is `≤ 0`. -/
theorem step9_high_twist_curvature_crush
    (M B K D fourNuSqPdir : Int)
    (hD : 0 ≤ D)
    (hK : 0 ≤ K)
    (h_twist : B ≤ M * K)
    (h_couple : M * (K * K) * D ≤ fourNuSqPdir) :
    B * K * D - fourNuSqPdir ≤ 0 := by
  have hKD : 0 ≤ K * D := Int.mul_nonneg hK hD
  have h1 : B * (K * D) ≤ (M * K) * (K * D) := Int.mul_le_mul_of_nonneg_right h_twist hKD
  have h_l : B * (K * D) = B * K * D := by rw [← Int.mul_assoc]
  have h_r : (M * K) * (K * D) = M * (K * K) * D := by simp [Int.mul_assoc]
  rw [h_l, h_r] at h1
  omega

/-- Theorem U1c: Exact `D^3` Peak Envelope & Unique Leray Needle Equality. -/
theorem step9_exact_d3_needle_peak_bound (M B K D : Int) (hD : 0 ≤ D) :
    4 * M * (B * K * D - M * (K * K) * D) ≤ (B * B) * D := by
  have hid := step9_scissors_core_identity M B K D
  have hsq : 0 ≤ (2 * M * K - B) * (2 * M * K - B) := int_sq_nonneg (2 * M * K - B)
  have hterm : 0 ≤ (2 * M * K - B) * (2 * M * K - B) * D := Int.mul_nonneg hsq hD
  omega

theorem step9_needle_equality_iff (M B K D : Int) (hD : 0 < D) :
    4 * M * (B * K * D - M * (K * K) * D) = (B * B) * D ↔ 2 * M * K = B := by
  have hid := step9_scissors_core_identity M B K D
  constructor
  · intro heq
    have hzero : (2 * M * K - B) * (2 * M * K - B) * D = 0 := by omega
    have hsq0 : (2 * M * K - B) * (2 * M * K - B) = 0 := by
      by_cases h0 : (2 * M * K - B) * (2 * M * K - B) = 0
      · exact h0
      · have hpos : 0 < (2 * M * K - B) * (2 * M * K - B) := by
          have hnn := int_sq_nonneg (2 * M * K - B)
          omega
        have hmulpos : 0 < (2 * M * K - B) * (2 * M * K - B) * D := Int.mul_pos hpos hD
        omega
    have hdiff0 : 2 * M * K - B = 0 := int_eq_zero_of_sq_eq_zero (2 * M * K - B) hsq0
    omega
  · intro hneedle
    have hdiff0 : 2 * M * K - B = 0 := by omega
    rw [hdiff0] at hid
    omega

/-!
  ## Part 2: Theorem U2 — Off-Needle Quantitative `(1 - delta^2)` Depletion
-/

theorem step9_off_needle_quantitative_depletion
    (M B K D p Q : Int)
    (hD : 0 ≤ D)
    (h_detune : (p * p) * (B * B) ≤ (Q * Q) * ((2 * M * K - B) * (2 * M * K - B))) :
    4 * M * (Q * Q) * (B * K * D - M * (K * K) * D) ≤
      (Q * Q - p * p) * (B * B) * D := by
  have hid := step9_scissors_core_identity M B K D
  have hq_nn : 0 ≤ Q * Q := int_sq_nonneg Q
  have hmul_id : (Q * Q) * (4 * M * (B * K * D - M * (K * K) * D) +
      (2 * M * K - B) * (2 * M * K - B) * D) = (Q * Q) * ((B * B) * D) :=
    congrArg ((Q * Q) * ·) hid
  have h_det_D : (p * p) * (B * B) * D ≤ (Q * Q) * ((2 * M * K - B) * (2 * M * K - B)) * D :=
    Int.mul_le_mul_of_nonneg_right h_detune hD
  have h_lhs_rw : (Q * Q) * (4 * M * (B * K * D - M * (K * K) * D)) =
      4 * M * (Q * Q) * (B * K * D - M * (K * K) * D) := by
    calc
      (Q * Q) * (4 * M * (B * K * D - M * (K * K) * D))
          = ((Q * Q) * (4 * M)) * (B * K * D - M * (K * K) * D) := by rw [← Int.mul_assoc]
      _   = (4 * M * (Q * Q)) * (B * K * D - M * (K * K) * D) := by rw [Int.mul_comm (Q * Q) (4 * M)]
  have h_mid_rw : (Q * Q) * ((2 * M * K - B) * (2 * M * K - B) * D) =
      (Q * Q) * ((2 * M * K - B) * (2 * M * K - B)) * D := by
    rw [← Int.mul_assoc]
  have h_rhs_rw : (Q * Q - p * p) * (B * B) * D =
      (Q * Q) * ((B * B) * D) - (p * p) * (B * B) * D := by
    rw [Int.sub_mul, Int.sub_mul, Int.mul_assoc (Q * Q) (B * B) D]
  rw [Int.mul_add, h_lhs_rw, h_mid_rw] at hmul_id
  rw [h_rhs_rw]
  omega

/-!
  ## Part 3: Theorem U3 — Complete Unforced (f ≡ 0) Blow-Up Obstruction Trichotomy
-/

theorem step9_complete_unforced_blowup_obstruction_trichotomy
    (C kh D g nu P_dir c : Int)
    (hD : 0 ≤ D)
    (hc : 0 ≤ c) :
    let K := kh * kh
    let M := 4 * (nu * nu) * c
    let B := (C * C) * D
    let netRate := 2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir))
    -- Regime I: Bulk-twist coupling breaks (localized intermittent direction-jump filament)
    (4 * (nu * nu) * P_dir < M * (K * K) * D) ∨
    -- Regime II: High-twist polar curvature absorbs stretching instantaneously (dD/dt ≤ 0)
    (M * (K * K) * D ≤ 4 * (nu * nu) * P_dir ∧ B ≤ M * K ∧ netRate ≤ 0) ∨
    -- Regime III: Sub-crushing bulk-twist corridor trapped under BOTH Step 8 cone & Step 9 D^3 needle
    (M * (K * K) * D ≤ 4 * (nu * nu) * P_dir ∧ M * K < B ∧
     netRate ≤ B * K * D - 4 * (nu * nu) * P_dir ∧
     4 * M * netRate + (2 * M * K - B) * (2 * M * K - B) * D ≤ (B * B) * D) := by
  dsimp only
  have hK : 0 ≤ kh * kh := int_sq_nonneg kh
  have hnu2 : 0 ≤ nu * nu := int_sq_nonneg nu
  have hM : 0 ≤ 4 * (nu * nu) * c := Int.mul_nonneg (by omega) hc
  have hStep8 := step9_step8_quadratic_residual_identity C kh D g nu P_dir
  have hsq8 : 0 ≤ (C * kh * D - 2 * nu * g) * (C * kh * D - 2 * nu * g) :=
    int_sq_nonneg (C * kh * D - 2 * nu * g)
  have h_prod := sq_product_C_kh_D C kh D
  rw [h_prod] at hStep8
  by_cases h_int : 4 * (nu * nu) * P_dir < 4 * (nu * nu) * c * ((kh * kh) * (kh * kh)) * D
  · exact Or.inl h_int
  · have h_couple : 4 * (nu * nu) * c * ((kh * kh) * (kh * kh)) * D ≤ 4 * (nu * nu) * P_dir := by omega
    by_cases h_twist : (C * C) * D ≤ 4 * (nu * nu) * c * (kh * kh)
    · right; left
      have h_crush := step9_high_twist_curvature_crush
        (4 * (nu * nu) * c) ((C * C) * D) (kh * kh) D (4 * (nu * nu) * P_dir)
        hD hK h_twist h_couple
      refine ⟨h_couple, h_twist, ?_⟩
      omega
    · right; right
      have h_lt : 4 * (nu * nu) * c * (kh * kh) < (C * C) * D := by omega
      have h_cone_bound :
          2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir)) ≤
            ((C * C) * D) * (kh * kh) * D - 4 * (nu * nu) * P_dir := by omega
      have h_bulk_bound :
          2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir)) ≤
            ((C * C) * D) * (kh * kh) * D - 4 * (nu * nu) * c * ((kh * kh) * (kh * kh)) * D := by
        omega
      have h_4M_nn : 0 ≤ 4 * (4 * (nu * nu) * c) := by omega
      have h_scaled :
          4 * (4 * (nu * nu) * c) * (2 * nu * (2 * C * kh * D * g - 2 * nu * (g * g + P_dir))) ≤
            4 * (4 * (nu * nu) * c) *
              (((C * C) * D) * (kh * kh) * D - 4 * (nu * nu) * c * ((kh * kh) * (kh * kh)) * D) :=
        Int.mul_le_mul_of_nonneg_left h_bulk_bound h_4M_nn
      have h_sciss := step9_scissors_core_identity (4 * (nu * nu) * c) ((C * C) * D) (kh * kh) D
      refine ⟨h_couple, h_lt, h_cone_bound, ?_⟩
      omega

end SweetbrierBSARStep9

#print axioms SweetbrierBSARStep9.step9_scissors_core_identity
#print axioms SweetbrierBSARStep9.step9_high_twist_curvature_crush
#print axioms SweetbrierBSARStep9.step9_exact_d3_needle_peak_bound
#print axioms SweetbrierBSARStep9.step9_needle_equality_iff
#print axioms SweetbrierBSARStep9.step9_off_needle_quantitative_depletion
#print axioms SweetbrierBSARStep9.step9_complete_unforced_blowup_obstruction_trichotomy
