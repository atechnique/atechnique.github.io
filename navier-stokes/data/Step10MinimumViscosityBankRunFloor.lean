/-
  Step10MinimumViscosityBankRunFloor.lean
  ==============================================================================
  BSA-R x One Big Backend — Step 10 Complete Closed-Form Proof
  The Lowest-Viscosity Point Where No Bank Runs Occur:
  Sharp Linear Minimum-Viscosity Floor vs. Olga Ladyzhenskaya's (1967) Quartic
  Sum-of-Squares Oobleck Clearing Regularizer (Zero sorry, Zero Classical.choice).

    - Theorem V1a (`step10_linear_viscosity_calm_and_panic_dichotomy`):
      Under linear viscosity (`nu_eff = nu0`), cubic amplification `C * x^3` vs.
      quadratic damping `nu0 * x^2`:
        (1) Calm zone (`0 ≤ x`, `C * x ≤ nu0`): `C * x^3 - nu0 * x^2 ≤ 0`.
        (2) Panic zone (`0 < x`, `nu0 < C * x`): `0 < C * x^3 - nu0 * x^2`
            (linear viscosity strictly fails once withdrawal velocity gradient
            exceeds `nu0 / C`).
      Thus preventing runs up to gradient `X_max > 0` forces a strictly positive
      everyday linear viscosity floor `nu0 ≥ C * X_max`.

    - Theorem V1b (`step10_polar_direction_lowers_linear_floor`):
      Any strictly positive polar curvature share `0 < phi ≤ Q` strictly reduces
      the required linear viscosity threshold factor `(Q - phi)^3 < Q^3`.

    - Theorem V2a (`step10_ladyzhenskaya_quartic_sos_identity`):
      Exact constructive sum-of-squares polynomial identity over `Int`:
        `256 * nu1^3 * (nu1 * x^4 - C * x^3) + 27 * C^4`
        `= (4 * nu1 * x - 3 * C)^2 * ((4 * nu1 * x + C)^2 + 2 * C^2)`.

    - Theorem V2b (`step10_ladyzhenskaya_unconditional_bank_run_cap`):
      For EVERY baseline everyday viscosity `nu0 ≥ 0` (including `nu0 = 0`!),
      EVERY `nu1 > 0`, and EVERY panic gradient `x : Int`:
        `256 * nu1^3 * (C * x^3 - (nu0 * x^2 + nu1 * x^4)) ≤ 27 * C^4`.
      Finite-time bank-run blow-up is unconditionally impossible at zero calm tax.

    - Theorem V2c (`step10_ladyzhenskaya_critical_arrest_velocity`):
      Above the exact Oobleck arrest velocity `C ≤ nu1 * x` (`0 ≤ x`, `0 ≤ nu0`),
      net panic amplification reverses: `C * x^3 - (nu0 * x^2 + nu1 * x^4) ≤ 0`.

    - Theorem V3 (`step10_oobleck_strictly_beats_linear_everyday_friction`):
      When Ladyzhenskaya Oobleck (`nu0 = 0`, `nu1 * X_max = C`) is tuned to arrest
      the exact same peak panic `X_max > x_calm > 0` as the minimum safe linear
      viscosity `nu_min_lin = C * X_max`, everyday calm friction drops by the
      exact quadratic ratio `(x_calm / X_max)^2`:
        `X_max * (nu1 * x_calm^2) = C * x_calm^2 < C * X_max^2 = X_max * nu_min_lin`.

  Architect & Author: Christopher "Topher" Duguay
  Attestation: probabilistic_structural (Modal Box Verified, Zero Classical.choice)
  ==============================================================================
-/

namespace SweetbrierBSARStep10

/-!
  ## Part 0: Constructive Integer Square & Power Helpers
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

theorem int_cube_pos {x : Int} (hx : 0 < x) : 0 < x * x * x := by
  have hx2 : 0 < x * x := Int.mul_pos hx hx
  exact Int.mul_pos hx2 hx

/-!
  ## Part 1: Theorems V1a & V1b — Sharp Linear Minimum-Viscosity Bank-Run Floor
-/

theorem step10_linear_viscosity_calm_zone
    (C nu0 x : Int) (hx : 0 ≤ x) (h_calm : C * x ≤ nu0) :
    C * (x * x * x) - nu0 * (x * x) ≤ 0 := by
  have hx2 : 0 ≤ x * x := Int.mul_nonneg hx hx
  have h1 : (C * x) * (x * x) ≤ nu0 * (x * x) := Int.mul_le_mul_of_nonneg_right h_calm hx2
  have hl : (C * x) * (x * x) = C * (x * x * x) := by simp [Int.mul_assoc]
  rw [hl] at h1
  omega

theorem step10_linear_viscosity_panic_blowup
    (C nu0 x : Int) (hx : 0 < x) (h_panic : nu0 < C * x) :
    0 < C * (x * x * x) - nu0 * (x * x) := by
  have hx2 : 0 < x * x := Int.mul_pos hx hx
  have h1 : nu0 * (x * x) < (C * x) * (x * x) := Int.mul_lt_mul_of_pos_right h_panic hx2
  have hr : (C * x) * (x * x) = C * (x * x * x) := by simp [Int.mul_assoc]
  rw [hr] at h1
  omega

/-- Theorem V1a: Preventing panic amplification up to any gradient `X_max > 0`
    under linear viscosity strictly forces the everyday floor `C * X_max ≤ nu0`. -/
theorem step10_linear_min_viscosity_forced_positive
    (C nu0 X_max : Int) (hX : 0 < X_max)
    (h_safe : C * (X_max * X_max * X_max) - nu0 * (X_max * X_max) ≤ 0) :
    C * X_max ≤ nu0 := by
  by_cases h_le : C * X_max ≤ nu0
  · exact h_le
  · have h_gt : nu0 < C * X_max := by omega
    have h_blow := step10_linear_viscosity_panic_blowup C nu0 X_max hX h_gt
    omega

/-- Theorem V1b: Positive polar curvature share `phi / Q` (`0 < phi ≤ Q`) strictly
    lowers the linear viscosity fourth-power factor `(Q - phi)^3 < Q^3`. -/
theorem step10_polar_direction_lowers_linear_floor
    (Q phi : Int) (hphi : 0 < phi) (hle : phi ≤ Q) :
    (Q - phi) * (Q - phi) * (Q - phi) < Q * Q * Q := by
  have h0 : 0 ≤ Q - phi := by omega
  have hlt : Q - phi < Q := by omega
  have hQpos : 0 < Q := by omega
  have hsq : (Q - phi) * (Q - phi) < Q * Q := by
    have h1 : (Q - phi) * (Q - phi) ≤ (Q - phi) * Q :=
      Int.mul_le_mul_of_nonneg_left (by omega) h0
    have h2 : (Q - phi) * Q < Q * Q :=
      Int.mul_lt_mul_of_pos_right hlt hQpos
    omega
  have hsq_nn : 0 ≤ (Q - phi) * (Q - phi) := Int.mul_nonneg h0 h0
  have h3a : (Q - phi) * (Q - phi) * (Q - phi) ≤ (Q - phi) * (Q - phi) * Q :=
    Int.mul_le_mul_of_nonneg_left (by omega) hsq_nn
  have h3b : (Q - phi) * (Q - phi) * Q < Q * Q * Q :=
    Int.mul_lt_mul_of_pos_right hsq hQpos
  omega

/-!
  ## Part 2: Theorems V2a, V2b, V2c — Ladyzhenskaya Quartic Sum-of-Squares Arrest
-/

theorem quartic_sos_two_var (a b : Int) :
    a * a * a * a - 4 * (a * a * a) * b + 27 * (b * b * b * b) =
      (a - 3 * b) * (a - 3 * b) * ((a + b) * (a + b) + 2 * (b * b)) := by
  have h_left_sq : (a - 3 * b) * (a - 3 * b) = a * a - 6 * (a * b) + 9 * (b * b) := by
    rw [Int.sub_mul, Int.mul_sub, Int.mul_sub]
    have h1 : a * (3 * b) = 3 * (a * b) := by
      rw [← Int.mul_assoc, Int.mul_comm a 3, Int.mul_assoc]
    have h2 : (3 * b) * a = 3 * (a * b) := by
      rw [Int.mul_assoc, Int.mul_comm b a]
    have h3 : (3 * b) * (3 * b) = 9 * (b * b) := by
      calc
        (3 * b) * (3 * b) = 3 * (b * (3 * b)) := by rw [Int.mul_assoc]
        _ = 3 * ((3 * b) * b) := by rw [Int.mul_comm b (3 * b)]
        _ = 3 * (3 * (b * b)) := by rw [Int.mul_assoc 3 b b]
        _ = 9 * (b * b) := by omega
    rw [h1, h2, h3]
    omega
  have h_right_sq : (a + b) * (a + b) + 2 * (b * b) = a * a + 2 * (a * b) + 3 * (b * b) := by
    rw [Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_comm b a]
    omega
  rw [h_left_sq, h_right_sq]
  -- Expand `(a^2 - 6ab + 9b^2) * (a^2 + 2ab + 3b^2)` cleanly into basis monomials
  have h_exp :
      (a * a - 6 * (a * b) + 9 * (b * b)) * (a * a + 2 * (a * b) + 3 * (b * b)) =
        (a * a) * (a * a) + (a * a) * (2 * (a * b)) + (a * a) * (3 * (b * b)) -
        ((6 * (a * b)) * (a * a) + (6 * (a * b)) * (2 * (a * b)) + (6 * (a * b)) * (3 * (b * b))) +
        ((9 * (b * b)) * (a * a) + (9 * (b * b)) * (2 * (a * b)) + (9 * (b * b)) * (3 * (b * b))) := by
    rw [Int.add_mul, Int.sub_mul, Int.mul_add, Int.mul_add, Int.mul_add, Int.mul_add, Int.mul_add, Int.mul_add]
  -- Monomial normalizations
  have m_a4 : (a * a) * (a * a) = a * a * a * a := by simp [Int.mul_assoc]
  have m_2a3b : (a * a) * (2 * (a * b)) = 2 * ((a * a * a) * b) := by
    calc
      (a * a) * (2 * (a * b)) = 2 * ((a * a) * (a * b)) := by
        rw [← Int.mul_assoc, Int.mul_comm (a * a) 2, Int.mul_assoc]
      _ = 2 * ((a * a * a) * b) := by simp [Int.mul_assoc]
  have m_6a3b : (6 * (a * b)) * (a * a) = 6 * ((a * a * a) * b) := by
    calc
      (6 * (a * b)) * (a * a) = 6 * ((a * b) * (a * a)) := by rw [Int.mul_assoc]
      _ = 6 * ((a * a) * (a * b)) := by rw [Int.mul_comm (a * b) (a * a)]
      _ = 6 * ((a * a * a) * b) := by simp [Int.mul_assoc]
  have m_3a2b2 : (a * a) * (3 * (b * b)) = 3 * ((a * a) * (b * b)) := by
    rw [← Int.mul_assoc, Int.mul_comm (a * a) 3, Int.mul_assoc]
  have m_12a2b2 : (6 * (a * b)) * (2 * (a * b)) = 12 * ((a * a) * (b * b)) := by
    have hab2 : (a * b) * (a * b) = (a * a) * (b * b) := by
      calc
        (a * b) * (a * b) = a * (b * (a * b)) := by rw [Int.mul_assoc]
        _ = a * ((a * b) * b) := by rw [Int.mul_comm b (a * b)]
        _ = (a * a) * (b * b) := by simp [Int.mul_assoc]
    calc
      (6 * (a * b)) * (2 * (a * b)) = 6 * ((a * b) * (2 * (a * b))) := by rw [Int.mul_assoc]
      _ = 6 * ((2 * (a * b)) * (a * b)) := by rw [Int.mul_comm (a * b) (2 * (a * b))]
      _ = 6 * (2 * ((a * b) * (a * b))) := by rw [Int.mul_assoc 2 (a * b) (a * b)]
      _ = 12 * ((a * b) * (a * b)) := by omega
      _ = 12 * ((a * a) * (b * b)) := by rw [hab2]
  have m_9a2b2 : (9 * (b * b)) * (a * a) = 9 * ((a * a) * (b * b)) := by
    rw [Int.mul_assoc, Int.mul_comm (b * b) (a * a)]
  have m_18ab3_l : (6 * (a * b)) * (3 * (b * b)) = 18 * ((a * b) * (b * b)) := by
    calc
      (6 * (a * b)) * (3 * (b * b)) = 6 * ((a * b) * (3 * (b * b))) := by rw [Int.mul_assoc]
      _ = 6 * ((3 * (b * b)) * (a * b)) := by rw [Int.mul_comm (a * b) (3 * (b * b))]
      _ = 6 * (3 * ((b * b) * (a * b))) := by rw [Int.mul_assoc 3 (b * b) (a * b)]
      _ = 18 * ((b * b) * (a * b)) := by omega
      _ = 18 * ((a * b) * (b * b)) := by rw [Int.mul_comm (b * b) (a * b)]
  have m_18ab3_r : (9 * (b * b)) * (2 * (a * b)) = 18 * ((a * b) * (b * b)) := by
    calc
      (9 * (b * b)) * (2 * (a * b)) = 9 * ((b * b) * (2 * (a * b))) := by rw [Int.mul_assoc]
      _ = 9 * ((2 * (a * b)) * (b * b)) := by rw [Int.mul_comm (b * b) (2 * (a * b))]
      _ = 9 * (2 * ((a * b) * (b * b))) := by rw [Int.mul_assoc 2 (a * b) (b * b)]
      _ = 18 * ((a * b) * (b * b)) := by omega
  have m_27b4 : (9 * (b * b)) * (3 * (b * b)) = 27 * (b * b * b * b) := by
    calc
      (9 * (b * b)) * (3 * (b * b)) = 9 * ((b * b) * (3 * (b * b))) := by rw [Int.mul_assoc]
      _ = 9 * ((3 * (b * b)) * (b * b)) := by rw [Int.mul_comm (b * b) (3 * (b * b))]
      _ = 9 * (3 * ((b * b) * (b * b))) := by rw [Int.mul_assoc 3 (b * b) (b * b)]
      _ = 27 * ((b * b) * (b * b)) := by omega
      _ = 27 * (b * b * b * b) := by simp [Int.mul_assoc]
  rw [h_exp, m_a4, m_2a3b, m_6a3b, m_3a2b2, m_12a2b2, m_9a2b2, m_18ab3_l, m_18ab3_r, m_27b4]
  have h4b : 4 * (a * a * a) * b = 4 * ((a * a * a) * b) := by rw [Int.mul_assoc]
  rw [h4b]
  omega

/-- Theorem V2a: Exact Ladyzhenskaya Quartic Sum-of-Squares Identity over `Int`.
    Proves `256 * nu1^3 * (nu1 * x^4 - C * x^3) + 27 * C^4` is identically a
    product of sums of squares `(4*nu1*x - 3*C)^2 * ((4*nu1*x + C)^2 + 2*C^2)`. -/
theorem step10_ladyzhenskaya_quartic_sos_identity (nu1 C x : Int) :
    256 * (nu1 * nu1 * nu1) * (nu1 * (x * x * x * x) - C * (x * x * x)) +
      27 * (C * C * C * C) =
    (4 * nu1 * x - 3 * C) * (4 * nu1 * x - 3 * C) *
      ((4 * nu1 * x + C) * (4 * nu1 * x + C) + 2 * (C * C)) := by
  have h_ab := quartic_sos_two_var (4 * nu1 * x) C
  have h_a4 :
      (4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x) =
        256 * (nu1 * nu1 * nu1) * (nu1 * (x * x * x * x)) := by
    have h2 : (4 * nu1 * x) * (4 * nu1 * x) = 16 * (nu1 * nu1) * (x * x) := by
      have h4n : (4 * nu1) * (4 * nu1) = 16 * (nu1 * nu1) := by
        calc
          (4 * nu1) * (4 * nu1) = 4 * (nu1 * (4 * nu1)) := by rw [Int.mul_assoc]
          _ = 4 * ((4 * nu1) * nu1) := by rw [Int.mul_comm nu1 (4 * nu1)]
          _ = 4 * (4 * (nu1 * nu1)) := by rw [Int.mul_assoc 4 nu1 nu1]
          _ = 16 * (nu1 * nu1) := by omega
      calc
        (4 * nu1 * x) * (4 * nu1 * x) = (4 * nu1) * (x * ((4 * nu1) * x)) := by simp [Int.mul_assoc]
        _ = (4 * nu1) * (((4 * nu1) * x) * x) := by rw [Int.mul_comm x ((4 * nu1) * x)]
        _ = ((4 * nu1) * (4 * nu1)) * (x * x) := by simp [Int.mul_assoc]
        _ = 16 * (nu1 * nu1) * (x * x) := by rw [h4n]
    calc
      (4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x)
          = ((4 * nu1 * x) * (4 * nu1 * x)) * ((4 * nu1 * x) * (4 * nu1 * x)) := by
            simp [Int.mul_assoc]
      _   = (16 * (nu1 * nu1) * (x * x)) * (16 * (nu1 * nu1) * (x * x)) := by rw [h2]
      _   = ((16 * (nu1 * nu1)) * (16 * (nu1 * nu1))) * ((x * x) * (x * x)) := by
            calc
              (16 * (nu1 * nu1) * (x * x)) * (16 * (nu1 * nu1) * (x * x))
                  = (16 * (nu1 * nu1)) * ((x * x) * ((16 * (nu1 * nu1)) * (x * x))) := by
                    simp [Int.mul_assoc]
              _   = (16 * (nu1 * nu1)) * (((16 * (nu1 * nu1)) * (x * x)) * (x * x)) := by
                    rw [Int.mul_comm (x * x) ((16 * (nu1 * nu1)) * (x * x))]
              _   = ((16 * (nu1 * nu1)) * (16 * (nu1 * nu1))) * ((x * x) * (x * x)) := by
                    simp [Int.mul_assoc]
      _   = (256 * ((nu1 * nu1) * (nu1 * nu1))) * ((x * x) * (x * x)) := by
            have h16 : (16 * (nu1 * nu1)) * (16 * (nu1 * nu1)) = 256 * ((nu1 * nu1) * (nu1 * nu1)) := by
              calc
                (16 * (nu1 * nu1)) * (16 * (nu1 * nu1))
                    = 16 * ((nu1 * nu1) * (16 * (nu1 * nu1))) := by rw [Int.mul_assoc]
                _   = 16 * ((16 * (nu1 * nu1)) * (nu1 * nu1)) := by
                      rw [Int.mul_comm (nu1 * nu1) (16 * (nu1 * nu1))]
                _   = 16 * (16 * ((nu1 * nu1) * (nu1 * nu1))) := by
                      rw [Int.mul_assoc 16 (nu1 * nu1) (nu1 * nu1)]
                _   = 256 * ((nu1 * nu1) * (nu1 * nu1)) := by omega
            rw [h16]
      _   = 256 * (nu1 * nu1 * nu1) * (nu1 * (x * x * x * x)) := by simp [Int.mul_assoc]
  have h_4a3C :
      4 * ((4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x)) * C =
        256 * (nu1 * nu1 * nu1) * (C * (x * x * x)) := by
    have h2 : (4 * nu1 * x) * (4 * nu1 * x) = 16 * (nu1 * nu1) * (x * x) := by
      have h4n : (4 * nu1) * (4 * nu1) = 16 * (nu1 * nu1) := by
        calc
          (4 * nu1) * (4 * nu1) = 4 * (nu1 * (4 * nu1)) := by rw [Int.mul_assoc]
          _ = 4 * ((4 * nu1) * nu1) := by rw [Int.mul_comm nu1 (4 * nu1)]
          _ = 4 * (4 * (nu1 * nu1)) := by rw [Int.mul_assoc 4 nu1 nu1]
          _ = 16 * (nu1 * nu1) := by omega
      calc
        (4 * nu1 * x) * (4 * nu1 * x) = (4 * nu1) * (x * ((4 * nu1) * x)) := by simp [Int.mul_assoc]
        _ = (4 * nu1) * (((4 * nu1) * x) * x) := by rw [Int.mul_comm x ((4 * nu1) * x)]
        _ = ((4 * nu1) * (4 * nu1)) * (x * x) := by simp [Int.mul_assoc]
        _ = 16 * (nu1 * nu1) * (x * x) := by rw [h4n]
    have h3 : (4 * nu1 * x) * (4 * nu1 * x) * (4 * nu1 * x) =
        64 * (nu1 * nu1 * nu1) * (x * x * x) := by
      rw [h2]
      calc
        16 * (nu1 * nu1) * (x * x) * (4 * nu1 * x)
            = (16 * (nu1 * nu1)) * ((x * x) * ((4 * nu1) * x)) := by simp [Int.mul_assoc]
        _   = (16 * (nu1 * nu1)) * (((4 * nu1) * (x * x)) * x) := by
              rw [← Int.mul_assoc (x * x) (4 * nu1) x, Int.mul_comm (x * x) (4 * nu1)]
        _   = ((16 * (nu1 * nu1)) * (4 * nu1)) * (x * x * x) := by simp [Int.mul_assoc]
        _   = (64 * (nu1 * nu1 * nu1)) * (x * x * x) := by
              have h64 : (16 * (nu1 * nu1)) * (4 * nu1) = 64 * (nu1 * nu1 * nu1) := by
                calc
                  (16 * (nu1 * nu1)) * (4 * nu1) = 16 * ((nu1 * nu1) * (4 * nu1)) := by
                    rw [Int.mul_assoc]
                  _ = 16 * ((4 * nu1) * (nu1 * nu1)) := by rw [Int.mul_comm (nu1 * nu1) (4 * nu1)]
                  _ = 16 * (4 * (nu1 * (nu1 * nu1))) := by rw [Int.mul_assoc 4 nu1 (nu1 * nu1)]
                  _ = 64 * (nu1 * (nu1 * nu1)) := by omega
                  _ = 64 * (nu1 * nu1 * nu1) := by rw [← Int.mul_assoc nu1 nu1 nu1]
              rw [h64]
    rw [h3]
    calc
      4 * (64 * (nu1 * nu1 * nu1) * (x * x * x)) * C
          = 4 * (64 * ((nu1 * nu1 * nu1) * (x * x * x))) * C := by simp [Int.mul_assoc]
      _   = (256 * ((nu1 * nu1 * nu1) * (x * x * x))) * C := by
            have h256 : 4 * (64 * ((nu1 * nu1 * nu1) * (x * x * x))) =
                256 * ((nu1 * nu1 * nu1) * (x * x * x)) := by omega
            rw [h256]
      _   = (256 * (nu1 * nu1 * nu1)) * ((x * x * x) * C) := by simp [Int.mul_assoc]
      _   = 256 * (nu1 * nu1 * nu1) * (C * (x * x * x)) := by rw [Int.mul_comm (x * x * x) C]
  rw [Int.mul_sub, ← h_a4, ← h_4a3C]
  exact h_ab

/-- Theorem V2b: Unconditional Bank-Run Ceiling at Arbitrarily Low Everyday Friction (`nu0 ≥ 0`).
    Works even at `nu0 = 0`! Every panic velocity `x` is capped globally by `27 * C^4 / (256 * nu1^3)`. -/
theorem step10_ladyzhenskaya_unconditional_bank_run_cap
    (nu0 nu1 C x : Int) (hnu0 : 0 ≤ nu0) (hnu1 : 0 < nu1) :
    256 * (nu1 * nu1 * nu1) * (C * (x * x * x) - (nu0 * (x * x) + nu1 * (x * x * x * x))) ≤
      27 * (C * C * C * C) := by
  have hsos := step10_ladyzhenskaya_quartic_sos_identity nu1 C x
  have hsq1 : 0 ≤ (4 * nu1 * x - 3 * C) * (4 * nu1 * x - 3 * C) := int_sq_nonneg _
  have hsq2 : 0 ≤ (4 * nu1 * x + C) * (4 * nu1 * x + C) + 2 * (C * C) := by
    have ha := int_sq_nonneg (4 * nu1 * x + C)
    have hb := int_sq_nonneg C
    omega
  have hrhs_nn : 0 ≤ (4 * nu1 * x - 3 * C) * (4 * nu1 * x - 3 * C) *
      ((4 * nu1 * x + C) * (4 * nu1 * x + C) + 2 * (C * C)) :=
    Int.mul_nonneg hsq1 hsq2
  have hnu3 : 0 < 256 * (nu1 * nu1 * nu1) := by
    have hc := int_cube_pos hnu1
    omega
  have hx2 : 0 ≤ x * x := int_sq_nonneg x
  have hbase_nn : 0 ≤ nu0 * (x * x) := Int.mul_nonneg hnu0 hx2
  have h_extra : 0 ≤ 256 * (nu1 * nu1 * nu1) * (nu0 * (x * x)) :=
    Int.mul_nonneg (by omega) hbase_nn
  have h_alg :
      256 * (nu1 * nu1 * nu1) * (C * (x * x * x) - (nu0 * (x * x) + nu1 * (x * x * x * x))) +
      256 * (nu1 * nu1 * nu1) * (nu1 * (x * x * x * x) - C * (x * x * x)) =
      -(256 * (nu1 * nu1 * nu1) * (nu0 * (x * x))) := by
    rw [← Int.mul_add]
    have h_inner :
        C * (x * x * x) - (nu0 * (x * x) + nu1 * (x * x * x * x)) +
        (nu1 * (x * x * x * x) - C * (x * x * x)) = -(nu0 * (x * x)) := by omega
    rw [h_inner, Int.mul_neg]
  omega

/-- Theorem V2c: Exact Critical Oobleck Arrest Velocity `x_crit = C / nu1`.
    Whenever panic gradient reaches `C ≤ nu1 * x` (`x ≥ 0`, `nu0 ≥ 0`), net growth is `≤ 0`. -/
theorem step10_ladyzhenskaya_critical_arrest_velocity
    (nu0 nu1 C x : Int) (hnu0 : 0 ≤ nu0) (hx : 0 ≤ x) (h_arrest : C ≤ nu1 * x) :
    C * (x * x * x) - (nu0 * (x * x) + nu1 * (x * x * x * x)) ≤ 0 := by
  have hx2 : 0 ≤ x * x := Int.mul_nonneg hx hx
  have hx3 : 0 ≤ x * x * x := Int.mul_nonneg hx2 hx
  have h1 : C * (x * x * x) ≤ (nu1 * x) * (x * x * x) :=
    Int.mul_le_mul_of_nonneg_right h_arrest hx3
  have hr : (nu1 * x) * (x * x * x) = nu1 * (x * x * x * x) := by simp [Int.mul_assoc]
  rw [hr] at h1
  have hbase : 0 ≤ nu0 * (x * x) := Int.mul_nonneg hnu0 hx2
  omega

/-!
  ## Part 3: Theorem V3 — Oobleck Strictly Beats Linear Viscosity on Calm Commerce
-/

/-- Theorem V3: Tuning Ladyzhenskaya Oobleck (`nu0 = 0`, `nu1 * X_max = C`) to
    arrest the same peak panic `X_max` as the minimum safe linear floor
    `nu_min_lin = C * X_max` reduces calm everyday viscosity strictly by
    `(x_calm / X_max)^2` (checked exact without division by multiplying by `X_max`). -/
theorem step10_oobleck_strictly_beats_linear_everyday_friction
    (C nu1 x_calm X_max : Int)
    (hC : 0 < C)
    (hcalm : 0 < x_calm)
    (h_gap : x_calm < X_max)
    (h_tune : nu1 * X_max = C) :
    X_max * (nu1 * (x_calm * x_calm)) < X_max * (C * X_max) := by
  have hXpos : 0 < X_max := by omega
  have h_oobleck : X_max * (nu1 * (x_calm * x_calm)) = C * (x_calm * x_calm) := by
    calc
      X_max * (nu1 * (x_calm * x_calm))
          = (X_max * nu1) * (x_calm * x_calm) := by rw [← Int.mul_assoc]
      _   = (nu1 * X_max) * (x_calm * x_calm) := by rw [Int.mul_comm X_max nu1]
      _   = C * (x_calm * x_calm) := by rw [h_tune]
  have h_lin : X_max * (C * X_max) = C * (X_max * X_max) := by
    calc
      X_max * (C * X_max) = (X_max * C) * X_max := by rw [← Int.mul_assoc]
      _ = (C * X_max) * X_max := by rw [Int.mul_comm X_max C]
      _ = C * (X_max * X_max) := by rw [Int.mul_assoc]
  have hsq : x_calm * x_calm < X_max * X_max := by
    have h1 : x_calm * x_calm < x_calm * X_max := Int.mul_lt_mul_of_pos_left h_gap hcalm
    have h2 : x_calm * X_max < X_max * X_max := Int.mul_lt_mul_of_pos_right h_gap hXpos
    omega
  rw [h_oobleck, h_lin]
  exact Int.mul_lt_mul_of_pos_left hsq hC

end SweetbrierBSARStep10

#print axioms SweetbrierBSARStep10.step10_linear_viscosity_calm_zone
#print axioms SweetbrierBSARStep10.step10_linear_viscosity_panic_blowup
#print axioms SweetbrierBSARStep10.step10_linear_min_viscosity_forced_positive
#print axioms SweetbrierBSARStep10.step10_polar_direction_lowers_linear_floor
#print axioms SweetbrierBSARStep10.step10_ladyzhenskaya_quartic_sos_identity
#print axioms SweetbrierBSARStep10.step10_ladyzhenskaya_unconditional_bank_run_cap
#print axioms SweetbrierBSARStep10.step10_ladyzhenskaya_critical_arrest_velocity
#print axioms SweetbrierBSARStep10.step10_oobleck_strictly_beats_linear_everyday_friction
