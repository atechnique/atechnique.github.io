/-
  SofiaDelegation.DelegationCheckMain
  =============================================================================
  Native Lean 4.37.1 Executable Verifier (`delegation_lean_check`) for `DELEGATION_IR_V1`.

  Reads exact raw bytes from file argument (`delegation_lean_check <file>`) or stdin
  (`delegation_lean_check` / `delegation_lean_check -`), hashes the EXACT unmodified
  bytes with `SofiaDelegation.LeanSha256.sha256Hex`, parses strict LF-only
  `DELEGATION_IR_V1`, executes `SofiaDelegation.DelegationCore.recognize`, and emits
  ONE compact sorted-key JSON line to stdout.

  Exit codes:
    - `0` when `valid == true && accepted == true`
    - `2` when `valid == false || accepted == false` (fail-closed)

  Pure `Init` (zero `import Lean`, zero Mathlib, zero `partial`, zero `sorry`).
  Attestation: probabilistic_structural
-/

import SofiaDelegation.LeanSha256
import SofiaDelegation.DelegationCore

namespace SofiaDelegation.DelegationCheckMain

open SofiaDelegation.LeanSha256
open SofiaDelegation.DelegationCore

/-! ## 1. Strict Total Parsers (Zero `partial`, Zero Floats) -/

def parseNatChars : List Char → Nat → Option Nat
  | [], acc => some acc
  | c :: cs, acc =>
    if '0' ≤ c && c ≤ '9' then
      parseNatChars cs (acc * 10 + (c.toNat - '0'.toNat))
    else
      none

def parseStrictNat (s : String) : Option Nat :=
  match s.toList with
  | [] => none
  | cs => parseNatChars cs 0

def parseStrictBit (s : String) : Option Bool :=
  match s with
  | "0" => some false
  | "1" => some true
  | _ => none

def parsePartyKind (s : String) : Option PartyKind :=
  match s with
  | "human" => some .human
  | "office" => some .office
  | "non_human" => some .nonHuman
  | _ => none

def parseMandateStatus (s : String) : Option MandateStatus :=
  match s with
  | "active" => some .active
  | "halted_grey" => some .haltedGrey
  | "revoked" => some .revoked
  | _ => none

/-- Parse a strict comma-separated list (`"-"` denotes the empty list; empty items rejected). -/
def parseCsvField (s : String) : Option (List String) :=
  if s == "-" then
    some []
  else if s.isEmpty then
    none
  else
    let parts := s.splitOn ","
    if parts.any (fun p => p.isEmpty) then none else some parts

/-! ## 2. Strict `DELEGATION_IR_V1` Line Parsers -/

def parseMandateLine (line : String) : Except String DelegationRecord :=
  match line.splitOn " " with
  | [ "MANDATE", mid, verS, pid, prin, prinK, delg, acc, accK, rel, relK,
      aud, cSha, liveSha, bCapS, tCapS, maxCntS, vFromS, vUntilS, stS,
      allowForgS, silRenS, somaBase, scopeS, resS, cpS, nonEffS ] =>
    match parseStrictNat verS, parsePartyKind prinK, parsePartyKind accK,
          parsePartyKind relK, parseStrictNat bCapS, parseStrictNat tCapS,
          parseStrictNat maxCntS, parseStrictNat vFromS, parseStrictNat vUntilS,
          parseMandateStatus stS, parseStrictBit allowForgS, parseStrictBit silRenS,
          parseCsvField scopeS, parseCsvField resS, parseCsvField cpS,
          parseCsvField nonEffS with
    | some ver, some pk, some ak, some rk, some bCap, some tCap,
      some maxCnt, some vFrom, some vUntil, some st, some allowForg, some silRen,
      some scopes, some resources, some cps, some nonEffs =>
      .ok { mandateId := mid
            version := ver
            parentId := pid
            principal := prin
            principalKind := pk
            delegate := delg
            accountable := acc
            accountableKind := ak
            releaseAuthority := rel
            releaseAuthorityKind := rk
            auditor := aud
            charterSha256 := cSha
            liveCharterSha256 := liveSha
            budgetCapMinor := bCap
            dailyTokenCap := tCap
            maxCount := maxCnt
            validFrom := vFrom
            validUntil := vUntil
            status := st
            allowForgiveness := allowForg
            silenceRenews := silRen
            somaBaseHash := somaBase
            scopeActs := scopes
            allowedResources := resources
            allowedCounterparties := cps
            nonEffects := nonEffs }
    | _, _, _, _, _, _, _, _, _, _, _, _, _, _, _, _ => .error "invalid_mandate_field"
  | _ => .error "invalid_mandate_line"

def parseParentLine (line : String) : Except String ParentBound :=
  match line.splitOn " " with
  | [ "PARENT", pmid, bCapS, tCapS, maxCntS, vFromS, vUntilS, stS,
      scopeS, resS, cpS, nonEffS ] =>
    match parseStrictNat bCapS, parseStrictNat tCapS, parseStrictNat maxCntS,
          parseStrictNat vFromS, parseStrictNat vUntilS, parseMandateStatus stS,
          parseCsvField scopeS, parseCsvField resS, parseCsvField cpS,
          parseCsvField nonEffS with
    | some bCap, some tCap, some maxCnt, some vFrom, some vUntil, some st,
      some scopes, some resources, some cps, some nonEffs =>
      .ok { parentMandateId := pmid
            parentBudgetCapMinor := bCap
            parentDailyTokenCap := tCap
            parentMaxCount := maxCnt
            parentValidFrom := vFrom
            parentValidUntil := vUntil
            parentStatus := st
            parentScopeActs := scopes
            parentResources := resources
            parentCounterparties := cps
            parentNonEffects := nonEffs }
    | _, _, _, _, _, _, _, _, _, _ => .error "invalid_parent_field"
  | _ => .error "invalid_parent_line"

def parseKettuLine (line : String) : Except String KettuSignal :=
  match line.splitOn " " with
  | [ "KETTU", nowS, lastS, ttlS, clearS, sumOnlyS, revFreshS, revChkS, revMaxS ] =>
    match parseStrictNat nowS, parseStrictNat lastS, parseStrictNat ttlS,
          parseStrictBit clearS, parseStrictBit sumOnlyS, parseStrictBit revFreshS,
          parseStrictNat revChkS, parseStrictNat revMaxS with
    | some nowU, some lastU, some ttlU, some clr, some sumO, some revF,
      some revChk, some revMax =>
      .ok { nowUnix := nowU
            lastPresentUnix := lastU
            phaseTtlSec := ttlU
            presentClear := clr
            summaryOnly := sumO
            revocationFresh := revF
            revocationCheckedUnix := revChk
            revocationMaxAgeSec := revMax }
    | _, _, _, _, _, _, _, _ => .error "invalid_kettu_field"
  | _ => .error "invalid_kettu_line"

def parseProposalLine (line : String) : Except String ProposalRecord :=
  match line.splitOn " " with
  | [ "EXEC_PROPOSAL", did, pid, propser, act, res, cp, amtS, priorAmtS,
      tokS, priorTokS, priorCntS, artSha, effS, dupS, haltedS, convS ] =>
    match parseStrictNat amtS, parseStrictNat priorAmtS, parseStrictNat tokS,
          parseStrictNat priorTokS, parseStrictNat priorCntS, parseCsvField effS,
          parseStrictBit dupS, parseStrictBit haltedS, parseStrictBit convS with
    | some amt, some pAmt, some tok, some pTok, some pCnt, some effs,
      some dup, some hlt, some conv =>
      .ok { phase := .exec
            delegationId := did
            proposalId := pid
            proposer := propser
            approver := "NONE"
            actType := act
            resource := res
            counterparty := cp
            amountMinor := amt
            priorCommittedMinor := pAmt
            tokenCost := tok
            priorDailyTokens := pTok
            priorCount := pCnt
            artifactSha256 := artSha
            approvedSha256 := "NONE"
            claimedEffects := effs
            semanticDuplicate := dup
            priorProposalHalted := hlt
            conversationalAmendAttempt := conv }
    | _, _, _, _, _, _, _, _, _ => .error "invalid_exec_proposal_field"
  | [ "RELEASE_PROPOSAL", did, pid, propser, appr, act, res, cp, amtS, priorAmtS,
      tokS, priorTokS, priorCntS, artSha, apprSha, effS, dupS, haltedS, convS ] =>
    match parseStrictNat amtS, parseStrictNat priorAmtS, parseStrictNat tokS,
          parseStrictNat priorTokS, parseStrictNat priorCntS, parseCsvField effS,
          parseStrictBit dupS, parseStrictBit haltedS, parseStrictBit convS with
    | some amt, some pAmt, some tok, some pTok, some pCnt, some effs,
      some dup, some hlt, some conv =>
      .ok { phase := .release
            delegationId := did
            proposalId := pid
            proposer := propser
            approver := appr
            actType := act
            resource := res
            counterparty := cp
            amountMinor := amt
            priorCommittedMinor := pAmt
            tokenCost := tok
            priorDailyTokens := pTok
            priorCount := pCnt
            artifactSha256 := artSha
            approvedSha256 := apprSha
            claimedEffects := effs
            semanticDuplicate := dup
            priorProposalHalted := hlt
            conversationalAmendAttempt := conv }
    | _, _, _, _, _, _, _, _, _ => .error "invalid_release_proposal_field"
  | _ => .error "invalid_proposal_line"

def containsByte (bs : ByteArray) (target : UInt8) : Bool :=
  bs.data.any (fun b => b == target)

def splitStrictLF (text : String) : List String :=
  let rawLines := text.splitOn "\n"
  match rawLines.reverse with
  | "" :: restRev => restRev.reverse
  | _ => rawLines

def parseDelegationIR (rawBytes : ByteArray) : Except String DelegationProgram :=
  if containsByte rawBytes 0x0d then
    .error "crlf_not_allowed"
  else
    match String.fromUTF8? rawBytes with
    | none => .error "invalid_utf8"
    | some text =>
      match splitStrictLF text with
      | [ "DELEGATION_IR_V1", mandateLine, kettuLine, propLine, "END" ] =>
        match parseMandateLine mandateLine, parseKettuLine kettuLine, parseProposalLine propLine with
        | .ok m, .ok k, .ok pr => .ok { mandate := m, parent := none, kettu := k, proposal := pr }
        | .error e, _, _ => .error e
        | _, .error e, _ => .error e
        | _, _, .error e => .error e
      | [ "DELEGATION_IR_V1", mandateLine, parentLine, kettuLine, propLine, "END" ] =>
        match parseMandateLine mandateLine, parseParentLine parentLine,
              parseKettuLine kettuLine, parseProposalLine propLine with
        | .ok m, .ok pb, .ok k, .ok pr => .ok { mandate := m, parent := some pb, kettu := k, proposal := pr }
        | .error e, _, _, _ => .error e
        | _, .error e, _, _ => .error e
        | _, _, .error e, _ => .error e
        | _, _, _, .error e => .error e
      | [] => .error "empty_input"
      | magic :: _ =>
        if magic != "DELEGATION_IR_V1" then
          .error "invalid_magic_header"
        else
          .error "invalid_ir_structure"

/-! ## 3. Compact Sorted-Key JSON Formatting & CLI Entry Point -/

def escapeJsonChar (ch : Char) : String :=
  if ch == '"' then "\\\""
  else if ch == '\\' then "\\\\"
  else if ch == '\n' then "\\n"
  else if ch == '\r' then "\\r"
  else if ch == '\t' then "\\t"
  else String.singleton ch

def quoteJson (s : String) : String :=
  "\"" ++ String.join (s.toList.map escapeJsonChar) ++ "\""

def fmtBool (b : Bool) : String :=
  if b then "true" else "false"

def formatResultJson
    (accepted : Bool) (belnap errMsg irSha phase : String)
    (releaseAuthorized : Bool) (rulePath : String) (valid : Bool) : String :=
  "{\"accepted\":" ++ fmtBool accepted
    ++ ",\"belnap\":" ++ quoteJson belnap
    ++ ",\"error\":" ++ quoteJson errMsg
    ++ ",\"ir_sha256\":" ++ quoteJson irSha
    ++ ",\"phase\":" ++ quoteJson phase
    ++ ",\"release_authorized\":" ++ fmtBool releaseAuthorized
    ++ ",\"rule_path\":" ++ quoteJson rulePath
    ++ ",\"valid\":" ++ fmtBool valid ++ "}"

def evaluateRawBytes (rawBytes : ByteArray) : Bool × String :=
  let irSha := sha256Hex rawBytes
  match parseDelegationIR rawBytes with
  | .error msg =>
    (false, formatResultJson false "CONFLICT" msg irSha "" false ("PARSE_ERROR:" ++ msg) false)
  | .ok prog =>
    let v := recognize prog
    (v.accepted,
      formatResultJson v.accepted v.belnap.toWire v.error irSha v.phase.toWire
        v.releaseAuthorized v.rulePath true)

def readAllStdin : IO ByteArray := do
  let stdin ← IO.getStdin
  let mut acc : ByteArray := ByteArray.empty
  repeat do
    let chunk ← stdin.read 4096
    if chunk.isEmpty then
      break
    acc := acc ++ chunk
  return acc

def runCli (args : List String) : IO UInt32 := do
  let bytesRes : Except String ByteArray ←
    match args with
    | [] | ["-"] =>
      try
        let bs ← readAllStdin
        pure (.ok bs)
      catch e =>
        pure (.error ("stdin_read_error:" ++ toString e))
    | [filePath] =>
      try
        let bs ← IO.FS.readBinFile filePath
        pure (.ok bs)
      catch e =>
        pure (.error ("file_read_error:" ++ toString e))
    | _ =>
      pure (.error "usage_expected_zero_or_one_file_arg")
  match bytesRes with
  | .error ioErr =>
    let emptySha := sha256Hex ByteArray.empty
    IO.println (formatResultJson false "CONFLICT" ioErr emptySha "" false ("IO_ERROR:" ++ ioErr) false)
    return 2
  | .ok rawBytes =>
    let (ok, jsonOut) := evaluateRawBytes rawBytes
    IO.println jsonOut
    return (if ok then 0 else 2)

end SofiaDelegation.DelegationCheckMain

/-- Top-level executable entry point required by Lake (`root = "SofiaDelegation.DelegationCheckMain"`). -/
def main (args : List String) : IO UInt32 :=
  SofiaDelegation.DelegationCheckMain.runCli args
