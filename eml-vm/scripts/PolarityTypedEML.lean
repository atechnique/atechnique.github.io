/-
  PolarityTypedEML.lean
  ==============================================================================
  BSA-R Algebraic Workbench — Constructive Lean 4.37.0 Soundness Proof for the
  Polarity-Typed EML (Exp-Minus-Log) 3-Opcode Expression VM (`EML_POS`,
  `EML_SIGNED`, `MUL`).

  Mirrors the static polarity type gate enforced identically across:
    - Python (`bayesian-queue-repo/eml_queue_vm.py`, `eml_dag_exporter.py`)
    - Base R (`bsa-r/r/eml_vm.R`)
    - Browser JS (`eml_cobordism_vm_sandbox.html`)

  Proves constructively (Zero Mathlib Dependencies, Zero Classical.choice, Zero sorry):
    1. `evalPosLin_pos`:
       Every non-degenerate non-negative linear combination of `POS`-typed
       registers evaluates to a strictly positive value (`D.Pos v`).
    2. `typed_inst_sound`:
       Every polarity-typed instruction (`emlPos`, `emlSigned`, `mul`) evaluates
       to `some val` (NEVER faulting with `none` at `safeLn`) and preserves the
       register-file polarity invariant `MatchesPolarity`.
    3. `typed_prog_no_log_domain_bugs`:
       By structural induction on `TypedProg ctx ctx'`, ANY polarity-checked EML
       DAG executes on valid inputs with ZERO `ln(<= 0)` runtime domain violations.
    4. `intModel`:
       Concrete constructive witness proving `OrderedEMLDomain` is non-vacuous.

  License: GNU AGPLv3 | Attestation: probabilistic_structural
  ==============================================================================
-/

namespace SweetbrierPolarityEML

/-- Static wire polarity matching Python/R/JS `verifyProgram()`. -/
inductive Polarity where
  | Signed : Polarity  -- Arbitrary real wire (R)
  | Pos    : Polarity  -- Strictly positive wire (R>0)
  deriving DecidableEq, Repr

/-- Register polarity context (head = most recently allocated register). -/
abbrev Ctx := List Polarity

/--
  Constructive interface for an ordered domain equipped with a strictly positive
  exponential (`exp_pos`) and a domain-checked partial logarithm (`safeLn`).
-/
structure OrderedEMLDomain (R : Type) where
  zero           : R
  add            : R → R → R
  sub            : R → R → R
  mul            : R → R → R
  exp            : R → R
  Pos            : R → Prop
  NonNeg         : R → Prop
  zero_nonNeg    : NonNeg zero
  pos_imp_nonNeg : ∀ {x}, Pos x → NonNeg x
  add_nonNeg     : ∀ {x y}, NonNeg x → NonNeg y → NonNeg (add x y)
  add_pos_left   : ∀ {x y}, Pos x → NonNeg y → Pos (add x y)
  add_pos_right  : ∀ {x y}, NonNeg x → Pos y → Pos (add x y)
  mul_nonNeg     : ∀ {x y}, NonNeg x → NonNeg y → NonNeg (mul x y)
  mul_pos        : ∀ {x y}, Pos x → Pos y → Pos (mul x y)
  sq_nonNeg      : ∀ x, NonNeg (mul x x)
  exp_pos        : ∀ x, Pos (exp x)
  safeLn         : R → Option R
  safeLn_pos     : ∀ {v}, Pos v → ∃ y, safeLn v = some y

/-- Register file indexed by the current polarity context `ctx`. -/
abbrev Env (R : Type) (ctx : Ctx) := Fin ctx.length → R

/-- Push a newly computed register `val` of polarity `p` onto the environment. -/
def extendEnv {R : Type} {ctx : Ctx} {p : Polarity}
    (env : Env R ctx) (val : R) : Env R (p :: ctx) :=
  fun i => Fin.cases val env i

/-- Runtime invariant: every register statically typed `Pos` holds a `D.Pos` value. -/
def MatchesPolarity {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    (env : Env R ctx) : Prop :=
  ∀ i : Fin ctx.length, ctx.get i = Polarity.Pos → D.Pos (env i)

theorem extendEnv_matches_pos {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    {env : Env R ctx} {val : R}
    (henv : MatchesPolarity D env) (hval : D.Pos val) :
    MatchesPolarity D (extendEnv (p := Polarity.Pos) env val) := by
  intro i hi
  cases i using Fin.cases with
  | zero => exact hval
  | succ j => exact henv j hi

theorem extendEnv_matches_signed {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    {env : Env R ctx} (val : R)
    (henv : MatchesPolarity D env) :
    MatchesPolarity D (extendEnv (p := Polarity.Signed) env val) := by
  intro i hi
  cases i using Fin.cases with
  | zero => cases hi
  | succ j => exact henv j hi

/-- Unrestricted affine combination (valid for `EML_POS.u`, `EML_SIGNED.u`, `MUL.p/q`, readout). -/
structure LinForm (R : Type) (ctx : Ctx) where
  terms : List (Fin ctx.length × R)
  bias  : R

def evalLinTerms {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    (env : Env R ctx) : List (Fin ctx.length × R) → R
  | [] => D.zero
  | (idx, w) :: rest => D.add (D.mul w (env idx)) (evalLinTerms D env rest)

def evalLin {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    (env : Env R ctx) (lf : LinForm R ctx) : R :=
  D.add lf.bias (evalLinTerms D env lf.terms)

/-- Single term inside a polarity-checked `ln()` port: POS register + non-negative weight. -/
structure PosTerm {R : Type} (D : OrderedEMLDomain R) (ctx : Ctx) where
  idx      : Fin ctx.length
  isPosReg : ctx.get idx = Polarity.Pos
  w        : R
  wNonNeg  : D.NonNeg w

/-- Constructive witness that at least one term in a `PosLinForm` carries strictly positive weight. -/
inductive HasStrictPosTerm {R : Type} (D : OrderedEMLDomain R) (ctx : Ctx) :
    List (PosTerm D ctx) → Prop where
  | head {t ts} : D.Pos t.w → HasStrictPosTerm D ctx (t :: ts)
  | tail {t ts} : HasStrictPosTerm D ctx ts → HasStrictPosTerm D ctx (t :: ts)

/--
  Polarity-checked positive linear form for `EML_SIGNED.v`:
  exact formalization of `verifyProgram()`'s `requirePos` invariant.
-/
structure PosLinForm {R : Type} (D : OrderedEMLDomain R) (ctx : Ctx) where
  terms         : List (PosTerm D ctx)
  bias          : R
  biasNonNeg    : D.NonNeg bias
  nonDegenerate : D.Pos bias ∨ HasStrictPosTerm D ctx terms

def evalPosTerms {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    (env : Env R ctx) : List (PosTerm D ctx) → R
  | [] => D.zero
  | t :: rest => D.add (D.mul t.w (env t.idx)) (evalPosTerms D env rest)

def evalPosLin {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    (env : Env R ctx) (plf : PosLinForm D ctx) : R :=
  D.add plf.bias (evalPosTerms D env plf.terms)

theorem evalPosTerms_nonNeg {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    {env : Env R ctx} (henv : MatchesPolarity D env) :
    ∀ ts : List (PosTerm D ctx), D.NonNeg (evalPosTerms D env ts)
  | [] => D.zero_nonNeg
  | t :: rest =>
      let hregPos : D.Pos (env t.idx) := henv t.idx t.isPosReg
      let htermNN : D.NonNeg (D.mul t.w (env t.idx)) :=
        D.mul_nonNeg t.wNonNeg (D.pos_imp_nonNeg hregPos)
      D.add_nonNeg htermNN (evalPosTerms_nonNeg D henv rest)

theorem evalPosTerms_pos {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    {env : Env R ctx} (henv : MatchesPolarity D env)
    {ts : List (PosTerm D ctx)} (h : HasStrictPosTerm D ctx ts) :
    D.Pos (evalPosTerms D env ts) := by
  induction h with
  | @head t rest hwPos =>
      have hregPos : D.Pos (env t.idx) := henv t.idx t.isPosReg
      have htermPos : D.Pos (D.mul t.w (env t.idx)) := D.mul_pos hwPos hregPos
      exact D.add_pos_left htermPos (evalPosTerms_nonNeg D henv rest)
  | @tail t rest _ ih =>
      have hregPos : D.Pos (env t.idx) := henv t.idx t.isPosReg
      have htermNN : D.NonNeg (D.mul t.w (env t.idx)) :=
        D.mul_nonNeg t.wNonNeg (D.pos_imp_nonNeg hregPos)
      exact D.add_pos_right htermNN ih

/-- Theorem 1: Every polarity-checked `ln()` port evaluates to a strictly positive value. -/
theorem evalPosLin_pos {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx}
    {env : Env R ctx} (henv : MatchesPolarity D env) (plf : PosLinForm D ctx) :
    D.Pos (evalPosLin D env plf) := by
  unfold evalPosLin
  cases plf.nonDegenerate with
  | inl hBiasPos =>
      exact D.add_pos_left hBiasPos (evalPosTerms_nonNeg D henv plf.terms)
  | inr hTermPos =>
      exact D.add_pos_right plf.biasNonNeg (evalPosTerms_pos D henv hTermPos)

/-- The 3 polarity-typed EML VM instructions indexed by output polarity. -/
inductive TypedInst {R : Type} (D : OrderedEMLDomain R) (ctx : Ctx) : Polarity → Type where
  | emlPos    (u : LinForm R ctx) (c : R)               : TypedInst D ctx Polarity.Pos
  | emlSigned (u : LinForm R ctx) (v : PosLinForm D ctx) : TypedInst D ctx Polarity.Signed
  | mul       (p q : LinForm R ctx)                      : TypedInst D ctx Polarity.Signed

def evalInst {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx} {p : Polarity}
    (env : Env R ctx) : TypedInst D ctx p → Option R
  | .emlPos u c =>
      some (D.add (D.exp (evalLin D env u)) (D.mul c c))
  | .emlSigned u v =>
      match D.safeLn (evalPosLin D env v) with
      | none    => none
      | some lv => some (D.sub (D.exp (evalLin D env u)) lv)
  | .mul p q =>
      some (D.mul (evalLin D env p) (evalLin D env q))

/-- Theorem 2: Any polarity-typed instruction succeeds without faulting and preserves `MatchesPolarity`. -/
theorem typed_inst_sound {R : Type} (D : OrderedEMLDomain R) {ctx : Ctx} {p : Polarity}
    {env : Env R ctx} (henv : MatchesPolarity D env) (inst : TypedInst D ctx p) :
    ∃ val : R, evalInst D env inst = some val ∧ MatchesPolarity D (extendEnv (p := p) env val) := by
  cases inst with
  | emlPos u c =>
      refine ⟨D.add (D.exp (evalLin D env u)) (D.mul c c), rfl, ?_⟩
      have hPos : D.Pos (D.add (D.exp (evalLin D env u)) (D.mul c c)) :=
        D.add_pos_left (D.exp_pos _) (D.sq_nonNeg c)
      exact extendEnv_matches_pos D henv hPos
  | emlSigned u v =>
      have hvPos : D.Pos (evalPosLin D env v) := evalPosLin_pos D henv v
      obtain ⟨lv, hln⟩ := D.safeLn_pos hvPos
      refine ⟨D.sub (D.exp (evalLin D env u)) lv, ?_, extendEnv_matches_signed D _ henv⟩
      simp [evalInst, hln]
  | mul p q =>
      exact ⟨D.mul (evalLin D env p) (evalLin D env q), rfl, extendEnv_matches_signed D _ henv⟩

/-- Acyclic Polarity-Typed EML DAG program transitioning context `ctx` to `ctx'`. -/
inductive TypedProg {R : Type} (D : OrderedEMLDomain R) : Ctx → Ctx → Type where
  | nil  {ctx} : TypedProg D ctx ctx
  | cons {ctx ctx' p} (inst : TypedInst D ctx p)
         (rest : TypedProg D (p :: ctx) ctx') : TypedProg D ctx ctx'

def evalProg {R : Type} (D : OrderedEMLDomain R) :
    {ctx ctx' : Ctx} → Env R ctx → TypedProg D ctx ctx' → Option (Env R ctx')
  | _, _, env, .nil => some env
  | _, _, env, .cons inst rest =>
      match evalInst D env inst with
      | none     => none
      | some val => evalProg D (extendEnv env val) rest

/--
  Theorem 3 (Main Soundness Theorem):
  Every well-typed Polarity-Typed EML DAG executes on any polarity-matching input
  environment to a valid final environment `some env'` with ZERO `ln(<= 0)` faults.
-/
theorem typed_prog_no_log_domain_bugs {R : Type} (D : OrderedEMLDomain R)
    {ctx ctx' : Ctx} {env : Env R ctx}
    (henv : MatchesPolarity D env) (prog : TypedProg D ctx ctx') :
    ∃ env' : Env R ctx', evalProg D env prog = some env' ∧ MatchesPolarity D env' := by
  induction prog with
  | nil =>
      exact ⟨env, rfl, henv⟩
  | @cons c1 c2 p inst rest ih =>
      obtain ⟨val, hstep, hmatch⟩ := typed_inst_sound D henv inst
      obtain ⟨env', hrest, hfinal⟩ := ih hmatch
      refine ⟨env', ?_, hfinal⟩
      simp [evalProg, hstep, hrest]

/-- Concrete consistency witness on `Int` proving `OrderedEMLDomain` is non-vacuous. -/
def intModel : OrderedEMLDomain Int where
  zero := 0
  add := (· + ·)
  sub := (· - ·)
  mul := (· * ·)
  exp := fun _ => 1
  Pos := fun x => x > 0
  NonNeg := fun x => x ≥ 0
  zero_nonNeg := Int.le_refl 0
  pos_imp_nonNeg := fun h => Int.le_of_lt h
  add_nonNeg := fun hx hy => Int.add_nonneg hx hy
  add_pos_left := fun hx hy => Int.add_pos_of_pos_of_nonneg hx hy
  add_pos_right := fun hx hy => Int.add_pos_of_nonneg_of_pos hx hy
  mul_nonNeg := fun hx hy => Int.mul_nonneg hx hy
  mul_pos := fun hx hy => Int.mul_pos hx hy
  sq_nonNeg := fun x => by
    cases Int.le_total 0 x with
    | inl h => exact Int.mul_nonneg h h
    | inr h =>
      have hneg : 0 ≤ -x := Int.neg_nonneg_of_nonpos h
      have hsq : (-x) * (-x) = x * x := Int.neg_mul_neg x x
      rw [← hsq]
      exact Int.mul_nonneg hneg hneg
  exp_pos := fun _ => Int.zero_lt_one
  safeLn := fun v => if v > 0 then some 0 else none
  safeLn_pos := fun {v} hv => ⟨0, by simp [hv]⟩

#print axioms evalPosLin_pos
#print axioms typed_inst_sound
#print axioms typed_prog_no_log_domain_bugs

end SweetbrierPolarityEML
