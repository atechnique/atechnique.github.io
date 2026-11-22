/-
  Step12RP2ProjectiveTensorAndHelicity.lean
  ==============================================================================
  BSA-R x Eleven-Entry Bookkeeping — Step 12 Post-Tao Geometric Appendix
  Constructive Lean 4.35.0 Proof of:
    1. RP^2 Projective / Nematic Tensor `Q(xi) = xi ⊗ xi` Sign-Flip Invariance
       and Exact Frobenius-Cross Identity `||Q(xi) - Q(eta)||_F^2 = 2 |eta × xi|^2`,
    2. Direct Control of the 3D Biot-Savart Stretching Kernel by `||Q(xi) - Q(eta)||_F`,
    3. Exact Smooth RP^2 Curvature Energy `||d ⊗ xi + xi ⊗ d||_F^2 = 2 |xi|^2 |d|^2`
       (linking Step 7's polar curvature sink `P_dir` to smooth RP^2 tensor energy
       without artificial S^2 sign-flip jumps across anti-parallel reconnection sheets),
    4. Exact 3D Lamb Vector (`L = w × u`) & Local Helicity (`h = u · w`)
       Pythagorean Identity and `(1 - (p/Q)^2)` Helicity Nonlinearity Depletion.

  Architect & Author: Christopher "Topher" Duguay
  Attestation: probabilistic_structural (Modal Box Verified, Zero Classical.choice)
  ==============================================================================
-/

namespace SweetbrierBSARStep12

/-!
  ## Part 0: Constructive 3D Vectors, 3x3 Matrices & Rank-1 Tensor Primitives
-/

structure Vec3 where
  x : Int
  y : Int
  z : Int

structure Mat3 where
  m11 : Int
  m12 : Int
  m13 : Int
  m21 : Int
  m22 : Int
  m23 : Int
  m31 : Int
  m32 : Int
  m33 : Int

def dot3 (u v : Vec3) : Int :=
  u.x * v.x + u.y * v.y + u.z * v.z

def normSq3 (u : Vec3) : Int :=
  dot3 u u

def cross3 (u v : Vec3) : Vec3 :=
  ⟨u.y * v.z - u.z * v.y, u.z * v.x - u.x * v.z, u.x * v.y - u.y * v.x⟩

def det3 (u v w : Vec3) : Int :=
  dot3 u (cross3 v w)

def neg3 (u : Vec3) : Vec3 :=
  ⟨-u.x, -u.y, -u.z⟩

def smul3 (k : Int) (u : Vec3) : Vec3 :=
  ⟨k * u.x, k * u.y, k * u.z⟩

def cfKernel (y eta xi : Vec3) : Int :=
  dot3 y xi * det3 y eta xi

/-- Rank-1 outer product `u ⊗ v` (`(u ⊗ v)_{ij} = u_i * v_j`). -/
def outer3 (u v : Vec3) : Mat3 :=
  ⟨u.x * v.x, u.x * v.y, u.x * v.z,
   u.y * v.x, u.y * v.y, u.y * v.z,
   u.z * v.x, u.z * v.y, u.z * v.z⟩

/-- RP^2 projective / nematic direction tensor `Q(xi) := xi ⊗ xi`. -/
def rp2Tensor (xi : Vec3) : Mat3 :=
  outer3 xi xi

def matAdd3 (A B : Mat3) : Mat3 :=
  ⟨A.m11 + B.m11, A.m12 + B.m12, A.m13 + B.m13,
   A.m21 + B.m21, A.m22 + B.m22, A.m23 + B.m23,
   A.m31 + B.m31, A.m32 + B.m32, A.m33 + B.m33⟩

def matSub3 (A B : Mat3) : Mat3 :=
  ⟨A.m11 - B.m11, A.m12 - B.m12, A.m13 - B.m13,
   A.m21 - B.m21, A.m22 - B.m22, A.m23 - B.m23,
   A.m31 - B.m31, A.m32 - B.m32, A.m33 - B.m33⟩

def frobDot3 (A B : Mat3) : Int :=
  A.m11 * B.m11 + A.m12 * B.m12 + A.m13 * B.m13 +
  A.m21 * B.m21 + A.m22 * B.m22 + A.m23 * B.m23 +
  A.m31 * B.m31 + A.m32 * B.m32 + A.m33 * B.m33

def frobNormSq3 (A : Mat3) : Int :=
  frobDot3 A A

theorem int_sq_nonneg (x : Int) : 0 ≤ x * x := by
  by_cases h : 0 ≤ x
  · exact Int.mul_nonneg h h
  · have hneg : 0 ≤ -x := by omega
    have hmul : 0 ≤ (-x) * (-x) := Int.mul_nonneg hneg hneg
    have h_eq : (-x) * (-x) = x * x := by
      rw [Int.neg_mul, Int.mul_neg, Int.neg_neg]
    rw [h_eq] at hmul
    exact hmul

theorem normSq3_nonneg (u : Vec3) : 0 ≤ normSq3 u := by
  unfold normSq3 dot3
  have hx := int_sq_nonneg u.x
  have hy := int_sq_nonneg u.y
  have hz := int_sq_nonneg u.z
  omega

theorem mul_self_mul_self_comm (a b : Int) : (a * a) * (b * b) = (a * b) * (a * b) := by
  calc
    (a * a) * (b * b) = a * (a * (b * b)) := Int.mul_assoc a a (b * b)
    _ = a * ((a * b) * b) := by rw [← Int.mul_assoc a b b]
    _ = a * ((b * a) * b) := by rw [Int.mul_comm a b]
    _ = a * (b * (a * b)) := by rw [Int.mul_assoc b a b]
    _ = (a * b) * (a * b) := (Int.mul_assoc a b (a * b)).symm

theorem mul_term_mul_term (a b c d : Int) : (a * c) * (b * d) = (a * b) * (c * d) := by
  calc
    (a * c) * (b * d) = a * (c * (b * d)) := Int.mul_assoc a c (b * d)
    _ = a * ((c * b) * d) := by rw [← Int.mul_assoc c b d]
    _ = a * ((b * c) * d) := by rw [Int.mul_comm c b]
    _ = a * (b * (c * d)) := by rw [Int.mul_assoc b c d]
    _ = (a * b) * (c * d) := (Int.mul_assoc a b (c * d)).symm

theorem binomial_sub_sq (a b : Int) :
    (a - b) * (a - b) = a * a - 2 * (a * b) + b * b := by
  rw [Int.sub_mul, Int.mul_sub, Int.mul_sub, Int.mul_comm b a]
  omega

theorem trinomial_sq (a b c : Int) :
    (a + b + c) * (a + b + c) =
      a * a + b * b + c * c + 2 * (a * b) + 2 * (a * c) + 2 * (b * c) := by
  rw [Int.add_mul, Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_add,
      Int.mul_add, Int.mul_add, Int.mul_add,
      Int.mul_comm b a, Int.mul_comm c a, Int.mul_comm c b]
  omega

theorem dot3_comm (u v : Vec3) : dot3 u v = dot3 v u := by
  unfold dot3
  rw [Int.mul_comm u.x v.x, Int.mul_comm u.y v.y, Int.mul_comm u.z v.z]

theorem lagrange_3d (u v : Vec3) :
    dot3 u v * dot3 u v + normSq3 (cross3 u v) = normSq3 u * normSq3 v := by
  unfold normSq3 cross3 dot3
  dsimp only
  rw [binomial_sub_sq (u.y * v.z) (u.z * v.y),
      binomial_sub_sq (u.z * v.x) (u.x * v.z),
      binomial_sub_sq (u.x * v.y) (u.y * v.x),
      trinomial_sq (u.x * v.x) (u.y * v.y) (u.z * v.z)]
  have p11 : (u.x * v.x) * (u.x * v.x) = (u.x * u.x) * (v.x * v.x) := (mul_self_mul_self_comm u.x v.x).symm
  have p22 : (u.y * v.y) * (u.y * v.y) = (u.y * u.y) * (v.y * v.y) := (mul_self_mul_self_comm u.y v.y).symm
  have p33 : (u.z * v.z) * (u.z * v.z) = (u.z * u.z) * (v.z * v.z) := (mul_self_mul_self_comm u.z v.z).symm
  have p12 : (u.x * v.y) * (u.x * v.y) = (u.x * u.x) * (v.y * v.y) := (mul_self_mul_self_comm u.x v.y).symm
  have p21 : (u.y * v.x) * (u.y * v.x) = (u.y * u.y) * (v.x * v.x) := (mul_self_mul_self_comm u.y v.x).symm
  have p23 : (u.y * v.z) * (u.y * v.z) = (u.y * u.y) * (v.z * v.z) := (mul_self_mul_self_comm u.y v.z).symm
  have p32 : (u.z * v.y) * (u.z * v.y) = (u.z * u.z) * (v.y * v.y) := (mul_self_mul_self_comm u.z v.y).symm
  have p31 : (u.z * v.x) * (u.z * v.x) = (u.z * u.z) * (v.x * v.x) := (mul_self_mul_self_comm u.z v.x).symm
  have p13 : (u.x * v.z) * (u.x * v.z) = (u.x * u.x) * (v.z * v.z) := (mul_self_mul_self_comm u.x v.z).symm
  have m12 : (u.x * v.x) * (u.y * v.y) = (u.x * v.y) * (u.y * v.x) := by
    rw [mul_term_mul_term u.x u.y v.x v.y, mul_term_mul_term u.x u.y v.y v.x, Int.mul_comm v.x v.y]
  have m13 : (u.x * v.x) * (u.z * v.z) = (u.z * v.x) * (u.x * v.z) := by
    rw [mul_term_mul_term u.x u.z v.x v.z, mul_term_mul_term u.z u.x v.x v.z, Int.mul_comm u.x u.z]
  have m23 : (u.y * v.y) * (u.z * v.z) = (u.y * v.z) * (u.z * v.y) := by
    rw [mul_term_mul_term u.y u.z v.y v.z, mul_term_mul_term u.y u.z v.z v.y, Int.mul_comm v.y v.z]
  have hrhs : (u.x * u.x + u.y * u.y + u.z * u.z) * (v.x * v.x + v.y * v.y + v.z * v.z) =
      (u.x * u.x) * (v.x * v.x) + (u.x * u.x) * (v.y * v.y) + (u.x * u.x) * (v.z * v.z) +
      (u.y * u.y) * (v.x * v.x) + (u.y * u.y) * (v.y * v.y) + (u.y * u.y) * (v.z * v.z) +
      (u.z * u.z) * (v.x * v.x) + (u.z * u.z) * (v.y * v.y) + (u.z * u.z) * (v.z * v.z) := by
    rw [Int.add_mul, Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_add,
        Int.mul_add, Int.mul_add, Int.mul_add]
    omega
  rw [p11, p22, p33, p12, p21, p23, p32, p31, p13, m12, m13, m23, hrhs]
  omega

/-- Universal Rank-1 Frobenius Inner Product Factorization:
    `⟨u ⊗ v, a ⊗ b⟩_F = (u · a) * (v · b)`. -/
theorem frobDot3_outer3 (u v a b : Vec3) :
    frobDot3 (outer3 u v) (outer3 a b) = dot3 u a * dot3 v b := by
  unfold frobDot3 outer3 dot3
  dsimp only
  rw [mul_term_mul_term u.x a.x v.x b.x, mul_term_mul_term u.x a.x v.y b.y, mul_term_mul_term u.x a.x v.z b.z,
      mul_term_mul_term u.y a.y v.x b.x, mul_term_mul_term u.y a.y v.y b.y, mul_term_mul_term u.y a.y v.z b.z,
      mul_term_mul_term u.z a.z v.x b.x, mul_term_mul_term u.z a.z v.y b.y, mul_term_mul_term u.z a.z v.z b.z]
  rw [Int.add_mul, Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_add,
      Int.mul_add, Int.mul_add, Int.mul_add]
  omega

theorem frobNormSq3_sub (A B : Mat3) :
    frobNormSq3 (matSub3 A B) = frobNormSq3 A - 2 * frobDot3 A B + frobNormSq3 B := by
  unfold frobNormSq3 frobDot3 matSub3
  dsimp only
  rw [binomial_sub_sq A.m11 B.m11, binomial_sub_sq A.m12 B.m12, binomial_sub_sq A.m13 B.m13,
      binomial_sub_sq A.m21 B.m21, binomial_sub_sq A.m22 B.m22, binomial_sub_sq A.m23 B.m23,
      binomial_sub_sq A.m31 B.m31, binomial_sub_sq A.m32 B.m32, binomial_sub_sq A.m33 B.m33]
  omega

theorem frobNormSq3_add (A B : Mat3) :
    frobNormSq3 (matAdd3 A B) = frobNormSq3 A + 2 * frobDot3 A B + frobNormSq3 B := by
  unfold frobNormSq3 frobDot3 matAdd3
  dsimp only
  have ha (x y : Int) : (x + y) * (x + y) = x * x + 2 * (x * y) + y * y := by
    rw [Int.add_mul, Int.mul_add, Int.mul_add, Int.mul_comm y x]; omega
  rw [ha A.m11 B.m11, ha A.m12 B.m12, ha A.m13 B.m13,
      ha A.m21 B.m21, ha A.m22 B.m22, ha A.m23 B.m23,
      ha A.m31 B.m31, ha A.m32 B.m32, ha A.m33 B.m33]
  omega

/-!
  ## Part 1: Theorem X1 — RP^2 Nematic Tensor Sign-Flip Invariance & Exact Cross-Product Distance
-/

/-- Theorem X1a: Sign-flip invariance `Q(-xi) = Q(xi)` — anti-parallel reconnection
    sheets have ZERO discontinuity in the RP^2 projective state `Q`. -/
theorem step12_rp2_tensor_sign_invariance (xi : Vec3) :
    rp2Tensor (neg3 xi) = rp2Tensor xi := by
  unfold rp2Tensor outer3 neg3
  have hn (a b : Int) : (-a) * (-b) = a * b := by
    rw [Int.neg_mul, Int.mul_neg, Int.neg_neg]
  simp [hn]

/-- Theorem X1b: Exact RP^2 Frobenius Distance Identity.
    For ANY equal-norm vorticity directions (`|eta|^2 = |xi|^2`):
      `||Q(xi) - Q(eta)||_F^2 = 2 * |eta × xi|^2`. -/
theorem step12_rp2_frobenius_dist_eq_two_cross_sq
    (eta xi : Vec3) (h_eq : normSq3 eta = normSq3 xi) :
    frobNormSq3 (matSub3 (rp2Tensor xi) (rp2Tensor eta)) = 2 * normSq3 (cross3 eta xi) := by
  unfold rp2Tensor
  rw [frobNormSq3_sub]
  change frobDot3 (outer3 xi xi) (outer3 xi xi) - 2 * frobDot3 (outer3 xi xi) (outer3 eta eta) +
      frobDot3 (outer3 eta eta) (outer3 eta eta) = 2 * normSq3 (cross3 eta xi)
  rw [frobDot3_outer3, frobDot3_outer3, frobDot3_outer3]
  have hlag := lagrange_3d eta xi
  have hdot : dot3 xi eta = dot3 eta xi := dot3_comm xi eta
  change normSq3 xi * normSq3 xi - 2 * (dot3 xi eta * dot3 xi eta) + normSq3 eta * normSq3 eta =
      2 * normSq3 (cross3 eta xi)
  rw [h_eq, hdot]
  rw [h_eq] at hlag
  omega

/-- Theorem X1c: Direct Control of the True 3D Biot-Savart Kernel by `||Q(xi) - Q(eta)||_F`.
    Given Step 11's sharp factor-of-4 bound (`4 * (cfKernel)^2 ≤ |y|^4 * |xi|^2 * |eta × xi|^2`),
    multiplying by 2 and applying Theorem X1b yields:
      `8 * (cfKernel y eta xi)^2 ≤ |y|^4 * |xi|^2 * ||Q(xi) - Q(eta)||_F^2`. -/
theorem step12_biot_savart_rp2_tensor_bound
    (y eta xi : Vec3)
    (h_eq : normSq3 eta = normSq3 xi)
    (h_step11 : 4 * (cfKernel y eta xi * cfKernel y eta xi) ≤
      (normSq3 y * normSq3 y) * normSq3 xi * normSq3 (cross3 eta xi)) :
    8 * (cfKernel y eta xi * cfKernel y eta xi) ≤
      (normSq3 y * normSq3 y) * normSq3 xi *
        frobNormSq3 (matSub3 (rp2Tensor xi) (rp2Tensor eta)) := by
  have h2 := Int.mul_le_mul_of_nonneg_left h_step11 (by omega : (0 : Int) ≤ 2)
  have hl : 2 * (4 * (cfKernel y eta xi * cfKernel y eta xi)) =
      8 * (cfKernel y eta xi * cfKernel y eta xi) := by omega
  have hr : 2 * ((normSq3 y * normSq3 y) * normSq3 xi * normSq3 (cross3 eta xi)) =
      (normSq3 y * normSq3 y) * normSq3 xi * (2 * normSq3 (cross3 eta xi)) := by
    calc
      2 * ((normSq3 y * normSq3 y) * normSq3 xi * normSq3 (cross3 eta xi))
          = ((normSq3 y * normSq3 y) * normSq3 xi * normSq3 (cross3 eta xi)) * 2 := Int.mul_comm _ _
      _   = (normSq3 y * normSq3 y) * normSq3 xi * (normSq3 (cross3 eta xi) * 2) := by
            rw [Int.mul_assoc]
      _   = (normSq3 y * normSq3 y) * normSq3 xi * (2 * normSq3 (cross3 eta xi)) := by
            rw [Int.mul_comm (normSq3 (cross3 eta xi)) 2]
  rw [hl, hr, ← step12_rp2_frobenius_dist_eq_two_cross_sq eta xi h_eq] at h2
  exact h2

/-!
  ## Part 2: Theorem X2 — Exact Smooth RP^2 Curvature Energy (`dQ = d ⊗ xi + xi ⊗ d`)
-/

/-- Theorem X2a: General Frobenius Energy of `dQ = d ⊗ xi + xi ⊗ d`. -/
theorem step12_rp2_tensor_tangent_energy_general (xi d : Vec3) :
    frobNormSq3 (matAdd3 (outer3 d xi) (outer3 xi d)) =
      2 * (normSq3 xi * normSq3 d) + 2 * (dot3 xi d * dot3 xi d) := by
  rw [frobNormSq3_add]
  change frobDot3 (outer3 d xi) (outer3 d xi) + 2 * frobDot3 (outer3 d xi) (outer3 xi d) +
      frobDot3 (outer3 xi d) (outer3 xi d) =
      2 * (normSq3 xi * normSq3 d) + 2 * (dot3 xi d * dot3 xi d)
  rw [frobDot3_outer3, frobDot3_outer3, frobDot3_outer3]
  change normSq3 d * normSq3 xi + 2 * (dot3 d xi * dot3 xi d) + normSq3 xi * normSq3 d =
      2 * (normSq3 xi * normSq3 d) + 2 * (dot3 xi d * dot3 xi d)
  rw [Int.mul_comm (normSq3 d) (normSq3 xi), dot3_comm d xi]
  omega

/-- Theorem X2b: On the Unit Sphere (`xi · d = 0`), Smooth RP^2 Curvature Energy
    Equals Exactly Twice the Polar Curvature Sink (`||dQ||_F^2 = 2 * |xi|^2 * |d|^2`). -/
theorem step12_rp2_tensor_tangent_energy_orthogonal (xi d : Vec3) (h_orth : dot3 xi d = 0) :
    frobNormSq3 (matAdd3 (outer3 d xi) (outer3 xi d)) = 2 * (normSq3 xi * normSq3 d) := by
  rw [step12_rp2_tensor_tangent_energy_general, h_orth, Int.mul_zero]
  omega

/-!
  ## Part 3: Theorem X3 — Lamb Vector (`L = w × u`) & Local Helicity (`h = u · w`) Depletion
-/

/-- Theorem X3a: Pure Beltrami Flows (`w = k * u`) Have Identically Zero Lamb Nonlinearity. -/
theorem step12_beltrami_lamb_vanishes (u : Vec3) (k : Int) :
    cross3 (smul3 k u) u = ⟨0, 0, 0⟩ := by
  unfold cross3 smul3
  dsimp only
  have hx : k * u.y * u.z - k * u.z * u.y = 0 := by
    rw [Int.mul_assoc k u.y u.z, Int.mul_assoc k u.z u.y, Int.mul_comm u.z u.y]; omega
  have hy : k * u.z * u.x - k * u.x * u.z = 0 := by
    rw [Int.mul_assoc k u.z u.x, Int.mul_assoc k u.x u.z, Int.mul_comm u.x u.z]; omega
  have hz : k * u.x * u.y - k * u.y * u.x = 0 := by
    rw [Int.mul_assoc k u.x u.y, Int.mul_assoc k u.y u.x, Int.mul_comm u.y u.x]; omega
  simp [hx, hy, hz]

/-- Theorem X3b: Exact Local Helicity–Lamb Pythagorean Identity:
    `|w × u|^2 + (u · w)^2 = |u|^2 * |w|^2`. -/
theorem step12_helicity_lamb_pythagorean_identity (u w : Vec3) :
    normSq3 (cross3 w u) + dot3 u w * dot3 u w = normSq3 u * normSq3 w := by
  have hlag := lagrange_3d w u
  rw [dot3_comm w u, Int.mul_comm (normSq3 w) (normSq3 u)] at hlag
  omega

/-- Theorem X3c: Quantitative Helicity Nonlinearity Depletion.
    Whenever local helicity satisfies `p^2 * |u|^2 * |w|^2 ≤ Q^2 * (u · w)^2`,
    the 3D Lamb nonlinearity `|w × u|^2` is strictly depleted by `(Q^2 - p^2) / Q^2`. -/
theorem step12_helicity_depletes_lamb_nonlinearity
    (u w : Vec3) (p Q : Int)
    (h_hel : (p * p) * (normSq3 u * normSq3 w) ≤ (Q * Q) * (dot3 u w * dot3 u w)) :
    (Q * Q) * normSq3 (cross3 w u) ≤ (Q * Q - p * p) * (normSq3 u * normSq3 w) := by
  have hpyth := step12_helicity_lamb_pythagorean_identity u w
  have hmul : (Q * Q) * (normSq3 (cross3 w u) + dot3 u w * dot3 u w) =
      (Q * Q) * (normSq3 u * normSq3 w) :=
    congrArg ((Q * Q) * ·) hpyth
  rw [Int.mul_add] at hmul
  rw [Int.sub_mul]
  omega

end SweetbrierBSARStep12

#print axioms SweetbrierBSARStep12.step12_rp2_tensor_sign_invariance
#print axioms SweetbrierBSARStep12.step12_rp2_frobenius_dist_eq_two_cross_sq
#print axioms SweetbrierBSARStep12.step12_biot_savart_rp2_tensor_bound
#print axioms SweetbrierBSARStep12.step12_rp2_tensor_tangent_energy_general
#print axioms SweetbrierBSARStep12.step12_rp2_tensor_tangent_energy_orthogonal
#print axioms SweetbrierBSARStep12.step12_beltrami_lamb_vanishes
#print axioms SweetbrierBSARStep12.step12_helicity_lamb_pythagorean_identity
#print axioms SweetbrierBSARStep12.step12_helicity_depletes_lamb_nonlinearity
