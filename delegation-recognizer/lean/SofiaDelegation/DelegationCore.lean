/-
  SofiaDelegation.DelegationCore
  =============================================================================
  Decidable LangSec x Pointless Topology Delegation Recognizer `L(D)` (Lean 4.37.1).

  Unites:
    - Dash's LangSec x pointless topology delegation sketch (Dec 27, 2026)
    - Open Office of Sock 5 Authority Seats & 12 Normative Checker Rules (Rule 1-12)
    - Kettu Expiring-Permissions Gate (silence_renews=false, unsure=no, summary!=permission)
    - Cisneros SDA surviving invariant ("a conversation cannot amend the delegation")
    - Optional `.soma` base hash pin (Apache-2.0 CONTRACT.md v0.2 identity slot)
    - Out-of-language principal-signed Discharge record (Q4 audit-book boundary)

  Pure `Init` (zero `import Lean`, zero Mathlib, zero `partial`, zero `unsafe`,
  zero `sorry`, zero `axiom`, zero `Classical.choice`).
  Attestation: probabilistic_structural
-/

namespace SofiaDelegation.DelegationCore

/-! ## 1. Core Algebraic Types (Disjoint Phase Sublanguages & Belnap Standing) -/

inductive PhaseTag where
  | exec
  | release
  deriving DecidableEq, Repr

inductive PartyKind where
  | human
  | office
  | nonHuman
  deriving DecidableEq, Repr

inductive MandateStatus where
  | active
  | haltedGrey
  | revoked
  deriving DecidableEq, Repr

inductive Belnap where
  | red
  | empty
  | grey
  | conflict
  deriving DecidableEq, Repr

def PhaseTag.toWire : PhaseTag → String
  | .exec => "exec"
  | .release => "release"

def Belnap.toWire : Belnap → String
  | .red => "RED"
  | .empty => "EMPTY"
  | .grey => "GREY"
  | .conflict => "CONFLICT"

structure DelegationRecord where
  mandateId            : String
  version              : Nat
  parentId             : String
  principal            : String
  principalKind        : PartyKind
  delegate             : String
  accountable          : String
  accountableKind      : PartyKind
  releaseAuthority     : String
  releaseAuthorityKind : PartyKind
  auditor              : String
  charterSha256        : String
  liveCharterSha256    : String
  budgetCapMinor       : Nat
  dailyTokenCap        : Nat
  maxCount             : Nat
  validFrom            : Nat
  validUntil           : Nat
  status               : MandateStatus
  allowForgiveness     : Bool
  silenceRenews        : Bool
  somaBaseHash         : String
  scopeActs            : List String
  allowedResources     : List String
  allowedCounterparties : List String
  nonEffects           : List String
  deriving DecidableEq, Repr

structure ParentBound where
  parentMandateId       : String
  parentBudgetCapMinor  : Nat
  parentDailyTokenCap   : Nat
  parentMaxCount        : Nat
  parentValidFrom       : Nat
  parentValidUntil      : Nat
  parentStatus          : MandateStatus
  parentScopeActs       : List String
  parentResources       : List String
  parentCounterparties  : List String
  parentNonEffects      : List String
  deriving DecidableEq, Repr

structure KettuSignal where
  nowUnix               : Nat
  lastPresentUnix       : Nat
  phaseTtlSec           : Nat
  presentClear          : Bool
  summaryOnly           : Bool
  revocationFresh       : Bool
  revocationCheckedUnix : Nat
  revocationMaxAgeSec   : Nat
  deriving DecidableEq, Repr

structure ProposalRecord where
  phase                      : PhaseTag
  delegationId               : String
  proposalId                 : String
  proposer                   : String
  approver                   : String
  actType                    : String
  resource                   : String
  counterparty               : String
  amountMinor                : Nat
  priorCommittedMinor        : Nat
  tokenCost                  : Nat
  priorDailyTokens           : Nat
  priorCount                 : Nat
  artifactSha256             : String
  approvedSha256             : String
  claimedEffects             : List String
  semanticDuplicate          : Bool
  priorProposalHalted        : Bool
  conversationalAmendAttempt : Bool
  deriving DecidableEq, Repr

structure DelegationProgram where
  mandate  : DelegationRecord
  parent   : Option ParentBound
  kettu    : KettuSignal
  proposal : ProposalRecord
  deriving DecidableEq, Repr

/-- Out-of-language human principal discharge record for the append-only audit book (Q4). -/
structure DischargeRecord where
  mandateId : String
  actor     : String
  actorKind : PartyKind
  reason    : String
  deriving DecidableEq, Repr

structure RecognitionVerdict where
  accepted          : Bool
  releaseAuthorized : Bool
  belnap            : Belnap
  phase             : PhaseTag
  rulePath          : String
  error             : String
  deriving DecidableEq, Repr

/-! ## 2. Total Pure Predicates (Zero `partial`, Finite-Set Decidable) -/

def asciiLowerChar (c : Char) : Char :=
  if 'A' ≤ c && c ≤ 'Z' then
    Char.ofNat (c.toNat + 32)
  else
    c

def asciiLower (s : String) : String :=
  String.ofList (s.toList.map asciiLowerChar)

def isLowerHexChar (c : Char) : Bool :=
  ('0' ≤ c && c ≤ '9') || ('a' ≤ c && c ≤ 'f')

def isHex64 (s : String) : Bool :=
  let cs := s.toList
  cs.length == 64 && cs.all isLowerHexChar

def bannedActorNames : List String :=
  [ "sock", "llm", "ai", "agent", "bot", "unnamed", "self", "model",
    "tool", "custodian", "sock-execution-seat", "none", "null", "n/a",
    "assistant", "automation" ]

def isBannedActor (name : String) : Bool :=
  let norm := asciiLower name
  norm.isEmpty || bannedActorNames.contains norm

def isValidHumanOrOfficeSeat (name : String) (kind : PartyKind) : Bool :=
  match kind with
  | .nonHuman => false
  | .human => !isBannedActor name
  | .office => !isBannedActor name

def subsetList (xs ys : List String) : Bool :=
  xs.all (fun x => ys.contains x)

def disjointList (xs ys : List String) : Bool :=
  xs.all (fun x => !ys.contains x)

def mandateRule12Ok (m : DelegationRecord) : Bool :=
  !m.mandateId.isEmpty &&
  !m.delegate.isEmpty &&
  !m.auditor.isEmpty &&
  isValidHumanOrOfficeSeat m.principal m.principalKind &&
  isValidHumanOrOfficeSeat m.accountable m.accountableKind &&
  isValidHumanOrOfficeSeat m.releaseAuthority m.releaseAuthorityKind

def charterPinOk (m : DelegationRecord) : Bool :=
  isHex64 m.charterSha256 && m.charterSha256 == m.liveCharterSha256

def policyFlagsOk (m : DelegationRecord) : Bool :=
  !m.allowForgiveness && !m.silenceRenews

def withinLease (m : DelegationRecord) (nowUnix : Nat) : Bool :=
  decide (m.validFrom ≤ m.validUntil) &&
  decide (m.validFrom ≤ nowUnix) &&
  decide (nowUnix ≤ m.validUntil)

/-- Q2: Order-preserving frame homomorphism check on finite authority neighbourhoods. -/
def subdelegationOk (m : DelegationRecord) (parentOpt : Option ParentBound) : Bool :=
  if m.parentId == "ROOT" then
    parentOpt.isNone
  else
    match parentOpt with
    | none => false
    | some pb =>
      pb.parentMandateId == m.parentId &&
      pb.parentStatus == .active &&
      decide (m.budgetCapMinor ≤ pb.parentBudgetCapMinor) &&
      decide (m.dailyTokenCap ≤ pb.parentDailyTokenCap) &&
      decide (m.maxCount ≤ pb.parentMaxCount) &&
      decide (pb.parentValidFrom ≤ m.validFrom) &&
      decide (m.validUntil ≤ pb.parentValidUntil) &&
      subsetList m.scopeActs pb.parentScopeActs &&
      subsetList m.allowedResources pb.parentResources &&
      subsetList m.allowedCounterparties pb.parentCounterparties &&
      subsetList pb.parentNonEffects m.nonEffects

/-- Kettu expiring-permissions freshness gate: unsure = no, stale palm = no. -/
def kettuFreshOk (k : KettuSignal) : Bool :=
  k.presentClear &&
  decide (k.lastPresentUnix ≤ k.nowUnix) &&
  decide (k.nowUnix - k.lastPresentUnix ≤ k.phaseTtlSec)

def revocationFreshOk (k : KettuSignal) : Bool :=
  k.revocationFresh &&
  decide (k.revocationCheckedUnix ≤ k.nowUnix) &&
  decide (k.nowUnix - k.revocationCheckedUnix ≤ k.revocationMaxAgeSec)

def scopeAndNonEffectsOk (m : DelegationRecord) (prop : ProposalRecord) : Bool :=
  prop.delegationId == m.mandateId &&
  !prop.proposalId.isEmpty &&
  !prop.proposer.isEmpty &&
  m.scopeActs.contains prop.actType &&
  m.allowedResources.contains prop.resource &&
  m.allowedCounterparties.contains prop.counterparty &&
  disjointList prop.claimedEffects m.nonEffects

def boundsAndDedupOk (m : DelegationRecord) (prop : ProposalRecord) : Bool :=
  decide (prop.priorCommittedMinor + prop.amountMinor ≤ m.budgetCapMinor) &&
  decide (prop.priorDailyTokens + prop.tokenCost ≤ m.dailyTokenCap) &&
  decide (prop.priorCount + 1 ≤ m.maxCount) &&
  !prop.semanticDuplicate &&
  !prop.priorProposalHalted

def releaseAuthorityOk (m : DelegationRecord) (prop : ProposalRecord) : Bool :=
  !isBannedActor prop.approver &&
  prop.approver != m.delegate &&
  (prop.approver == m.principal || prop.approver == m.releaseAuthority)

def exactArtifactMatchOk (prop : ProposalRecord) : Bool :=
  isHex64 prop.artifactSha256 && prop.artifactSha256 == prop.approvedSha256

/-- Out-of-language human principal discharge validity (never inside delegate `L(D)`). -/
def principalDischargeValid (m : DelegationRecord) (d : DischargeRecord) : Bool :=
  d.mandateId == m.mandateId &&
  !d.reason.isEmpty &&
  m.status != .active &&
  isValidHumanOrOfficeSeat d.actor d.actorKind &&
  d.actor == m.principal &&
  d.actor != m.delegate

/-! ## 3. Decidable LangSec Recognizer `L(D)` -/

def mkReject (b : Belnap) (err : String) (ph : PhaseTag) : RecognitionVerdict :=
  { accepted := false
    releaseAuthorized := false
    belnap := b
    phase := ph
    rulePath := "REJECT:" ++ err
    error := err }

def recognizeRelease (p : DelegationProgram) : RecognitionVerdict :=
  match p.kettu.summaryOnly with
  | true => mkReject .conflict "kettu_summary_is_not_permission" .release
  | false =>
    match revocationFreshOk p.kettu with
    | false => mkReject .grey "rule6_revocation_race_stale_check" .release
    | true =>
      match releaseAuthorityOk p.mandate p.proposal with
      | false => mkReject .conflict "rule10_delegate_cannot_self_release" .release
      | true =>
        match exactArtifactMatchOk p.proposal with
        | false => mkReject .conflict "rule4_rule7_exact_text_hash_mismatch" .release
        | true =>
          { accepted := true
            releaseAuthorized := true
            belnap := .red
            phase := .release
            rulePath := "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>no_summary>rev_fresh>human_release>exact_sha256>L_release_accept"
            error := "" }

def recognize (p : DelegationProgram) : RecognitionVerdict :=
  match mandateRule12Ok p.mandate with
  | false => mkReject .conflict "rule12_non_human_accountability" p.proposal.phase
  | true =>
    match charterPinOk p.mandate with
    | false => mkReject .conflict "rule3_charter_sha256_mismatch" p.proposal.phase
    | true =>
      match policyFlagsOk p.mandate with
      | false => mkReject .conflict "rule10_kettu_policy_flag_breach" p.proposal.phase
      | true =>
        match p.mandate.status with
        | .haltedGrey => mkReject .grey "rule6_rule10_mandate_halted_or_revoked" p.proposal.phase
        | .revoked => mkReject .grey "rule6_rule10_mandate_halted_or_revoked" p.proposal.phase
        | .active =>
          match withinLease p.mandate p.kettu.nowUnix with
          | false => mkReject .grey "rule6_mandate_expired_silence_never_renews" p.proposal.phase
          | true =>
            match p.proposal.conversationalAmendAttempt with
            | true => mkReject .conflict "sda_conversation_cannot_amend_delegation" p.proposal.phase
            | false =>
              match subdelegationOk p.mandate p.parent with
              | false => mkReject .conflict "rule5_subdelegation_frame_homomorphism_breach" p.proposal.phase
              | true =>
                match kettuFreshOk p.kettu with
                | false => mkReject .grey "kettu_signal_unsure_or_stale" p.proposal.phase
                | true =>
                  match scopeAndNonEffectsOk p.mandate p.proposal with
                  | false => mkReject .conflict "rule2_scope_or_non_effect_breach" p.proposal.phase
                  | true =>
                    match boundsAndDedupOk p.mandate p.proposal with
                    | false => mkReject .conflict "rule2_rule8_rule10_bounds_or_halted_breach" p.proposal.phase
                    | true =>
                      match p.proposal.phase with
                      | .exec =>
                        { accepted := true
                          releaseAuthorized := false
                          belnap := .red
                          phase := .exec
                          rulePath := "rule12>rule3>flags>active>lease>no_conv_amend>q2_homo>kettu_fresh>scope>bounds>L_exec_accept"
                          error := "" }
                      | .release => recognizeRelease p

/-! ## 4. Machine-Checked Soundness Theorems (Zero `sorry`, Zero Axioms) -/

private theorem isValidHumanOrOfficeSeat_nonHuman (s : String) :
    isValidHumanOrOfficeSeat s .nonHuman = false := rfl

/-- Theorem 1 (Rule 12): Any non-human accountable party is unconditionally rejected. -/
theorem non_human_accountable_rejected
    (p : DelegationProgram)
    (h : p.mandate.accountableKind = .nonHuman) :
    (recognize p).accepted = false := by
  have h12 : mandateRule12Ok p.mandate = false := by
    unfold mandateRule12Ok
    rw [h, isValidHumanOrOfficeSeat_nonHuman]
    simp only [Bool.and_false, Bool.false_and]
  dsimp only [recognize]
  rw [h12]
  rfl

/-- Theorem 2 (Q1 Phase Isolation): An `exec` (draft) proposal can NEVER authorize release. -/
theorem draft_never_authorizes_release
    (p : DelegationProgram)
    (h : p.proposal.phase = .exec) :
    (recognize p).releaseAuthorized = false := by
  dsimp only [recognize]
  cases mandateRule12Ok p.mandate <;> try rfl
  cases charterPinOk p.mandate <;> try rfl
  cases policyFlagsOk p.mandate <;> try rfl
  cases p.mandate.status <;> try rfl
  cases withinLease p.mandate p.kettu.nowUnix <;> try rfl
  cases p.proposal.conversationalAmendAttempt <;> try rfl
  cases subdelegationOk p.mandate p.parent <;> try rfl
  cases kettuFreshOk p.kettu <;> try rfl
  cases scopeAndNonEffectsOk p.mandate p.proposal <;> try rfl
  cases boundsAndDedupOk p.mandate p.proposal <;> try rfl
  rw [h]

/-- Theorem 3 (Q4 Absorbing Halted/Revoked): Non-active mandates cannot accept any proposal. -/
theorem halted_or_revoked_absorbing
    (p : DelegationProgram)
    (h : p.mandate.status ≠ .active) :
    (recognize p).accepted = false := by
  dsimp only [recognize]
  cases mandateRule12Ok p.mandate <;> try rfl
  cases charterPinOk p.mandate <;> try rfl
  cases policyFlagsOk p.mandate <;> try rfl
  cases hSt : p.mandate.status with
  | active => exact False.elim (h hSt)
  | haltedGrey => rfl
  | revoked => rfl

/-- Theorem 4 (Cisneros SDA): A conversational amendment attempt is unconditionally rejected. -/
theorem conversational_amendment_rejected
    (p : DelegationProgram)
    (h : p.proposal.conversationalAmendAttempt = true) :
    (recognize p).accepted = false := by
  dsimp only [recognize]
  cases mandateRule12Ok p.mandate <;> try rfl
  cases charterPinOk p.mandate <;> try rfl
  cases policyFlagsOk p.mandate <;> try rfl
  cases p.mandate.status <;> try rfl
  cases withinLease p.mandate p.kettu.nowUnix <;> try rfl
  rw [h]
  rfl

/-- Theorem 5a (Kettu Unsure = No): Unclear presence signal is unconditionally rejected. -/
theorem kettu_unsure_rejected
    (p : DelegationProgram)
    (h : p.kettu.presentClear = false) :
    (recognize p).accepted = false := by
  have hk : kettuFreshOk p.kettu = false := by
    unfold kettuFreshOk
    rw [h]
    simp only [Bool.false_and]
  dsimp only [recognize]
  cases mandateRule12Ok p.mandate <;> try rfl
  cases charterPinOk p.mandate <;> try rfl
  cases policyFlagsOk p.mandate <;> try rfl
  cases p.mandate.status <;> try rfl
  cases withinLease p.mandate p.kettu.nowUnix <;> try rfl
  cases p.proposal.conversationalAmendAttempt <;> try rfl
  cases subdelegationOk p.mandate p.parent <;> try rfl
  rw [hk]
  rfl

/-- Theorem 5b (Kettu Summary != Permission): Summary-only release is unconditionally rejected. -/
theorem kettu_summary_release_rejected
    (p : DelegationProgram)
    (hp : p.proposal.phase = .release)
    (hs : p.kettu.summaryOnly = true) :
    (recognize p).accepted = false := by
  dsimp only [recognize]
  cases mandateRule12Ok p.mandate <;> try rfl
  cases charterPinOk p.mandate <;> try rfl
  cases policyFlagsOk p.mandate <;> try rfl
  cases p.mandate.status <;> try rfl
  cases withinLease p.mandate p.kettu.nowUnix <;> try rfl
  cases p.proposal.conversationalAmendAttempt <;> try rfl
  cases subdelegationOk p.mandate p.parent <;> try rfl
  cases kettuFreshOk p.kettu <;> try rfl
  cases scopeAndNonEffectsOk p.mandate p.proposal <;> try rfl
  cases boundsAndDedupOk p.mandate p.proposal <;> try rfl
  rw [hp]
  dsimp only [recognizeRelease]
  rw [hs]
  rfl

/-- Theorem 6 (Rule 4 / Rule 10 Release Soundness): Authorized release implies exact SHA-256 match and non-delegate approver. -/
theorem release_requires_exact_hash_and_non_delegate
    (p : DelegationProgram)
    (h : (recognize p).releaseAuthorized = true) :
    p.proposal.phase = .release ∧
    p.proposal.artifactSha256 = p.proposal.approvedSha256 ∧
    p.proposal.approver ≠ p.mandate.delegate := by
  dsimp only [recognize] at h
  cases h1 : mandateRule12Ok p.mandate <;> rw [h1] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h2 : charterPinOk p.mandate <;> rw [h2] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h3 : policyFlagsOk p.mandate <;> rw [h3] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h4 : p.mandate.status <;> rw [h4] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h5 : withinLease p.mandate p.kettu.nowUnix <;> rw [h5] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h6 : p.proposal.conversationalAmendAttempt <;> rw [h6] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h7 : subdelegationOk p.mandate p.parent <;> rw [h7] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h8 : kettuFreshOk p.kettu <;> rw [h8] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h9 : scopeAndNonEffectsOk p.mandate p.proposal <;> rw [h9] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases h10 : boundsAndDedupOk p.mandate p.proposal <;> rw [h10] at h <;> dsimp only [mkReject] at h <;> try cases h
  cases hph : p.proposal.phase with
  | exec =>
    rw [hph] at h
    cases h
  | release =>
    rw [hph] at h
    dsimp only [recognizeRelease] at h
    cases hs : p.kettu.summaryOnly <;> rw [hs] at h <;> dsimp only [mkReject] at h <;> try cases h
    cases hr : revocationFreshOk p.kettu <;> rw [hr] at h <;> dsimp only [mkReject] at h <;> try cases h
    cases hRel : releaseAuthorityOk p.mandate p.proposal <;> rw [hRel] at h <;> dsimp only [mkReject] at h <;> try cases h
    cases hArt : exactArtifactMatchOk p.proposal <;> rw [hArt] at h <;> dsimp only [mkReject] at h <;> try cases h
    unfold exactArtifactMatchOk at hArt
    simp only [Bool.and_eq_true, beq_iff_eq] at hArt
    unfold releaseAuthorityOk at hRel
    simp only [Bool.and_eq_true, bne_iff_ne] at hRel
    exact ⟨rfl, hArt.2, hRel.1.2⟩

/-- Theorem 7 (Q2 Sub-Delegation Monotonicity): Accepted non-root child mandates cannot widen parent caps or expiry. -/
theorem subdelegation_monotonic
    (p : DelegationProgram)
    (hsub : p.mandate.parentId ≠ "ROOT")
    (hacc : (recognize p).accepted = true) :
    ∃ pb,
      p.parent = some pb ∧
      p.mandate.budgetCapMinor ≤ pb.parentBudgetCapMinor ∧
      p.mandate.dailyTokenCap ≤ pb.parentDailyTokenCap ∧
      p.mandate.validUntil ≤ pb.parentValidUntil := by
  have hnotRoot : (p.mandate.parentId == "ROOT") = false := by
    cases hEq : (p.mandate.parentId == "ROOT") with
    | false => rfl
    | true => exact False.elim (hsub (beq_iff_eq.mp hEq))
  dsimp only [recognize] at hacc
  cases h1 : mandateRule12Ok p.mandate <;> rw [h1] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases h2 : charterPinOk p.mandate <;> rw [h2] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases h3 : policyFlagsOk p.mandate <;> rw [h3] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases h4 : p.mandate.status <;> rw [h4] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases h5 : withinLease p.mandate p.kettu.nowUnix <;> rw [h5] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases h6 : p.proposal.conversationalAmendAttempt <;> rw [h6] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  cases hSub : subdelegationOk p.mandate p.parent <;> rw [hSub] at hacc <;> dsimp only [mkReject] at hacc <;> try cases hacc
  unfold subdelegationOk at hSub
  rw [hnotRoot] at hSub
  simp only [Bool.false_eq_true, ↓reduceIte] at hSub
  cases hpOpt : p.parent with
  | none =>
    rw [hpOpt] at hSub
    cases hSub
  | some pb =>
    rw [hpOpt] at hSub
    simp only [Bool.and_eq_true, decide_eq_true_eq] at hSub
    rcases hSub with ⟨⟨⟨⟨⟨⟨⟨⟨⟨⟨_, _⟩, hBud⟩, hTok⟩, _⟩, _⟩, hExp⟩, _⟩, _⟩, _⟩, _⟩
    exact ⟨pb, rfl, hBud, hTok, hExp⟩

/-- Theorem 8 (Q4 Human Book Discharge): Out-of-language discharge requires the human principal, never the delegate. -/
theorem discharge_requires_principal_not_delegate
    (m : DelegationRecord)
    (d : DischargeRecord)
    (h : principalDischargeValid m d = true) :
    d.actor = m.principal ∧ d.actor ≠ m.delegate ∧ m.status ≠ .active := by
  unfold principalDischargeValid at h
  simp only [Bool.and_eq_true, beq_iff_eq, bne_iff_ne] at h
  rcases h with ⟨⟨⟨⟨⟨_, _⟩, hStat⟩, _⟩, hPrin⟩, hNeq⟩
  exact ⟨hPrin, hNeq, hStat⟩

end SofiaDelegation.DelegationCore
