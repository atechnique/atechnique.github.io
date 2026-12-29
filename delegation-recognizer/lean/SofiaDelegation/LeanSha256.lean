/-
  SofiaDelegation.LeanSha256
  =============================================================================
  Pure `Init` FIPS-180-4 SHA-256 Implementation over `ByteArray` / `String.toUTF8`.

  Uses pure constructive 32-bit `Nat` arithmetic and unrolled 2-bit/8-bit bitwise
  primitives (`xor32`, `and32`), a zero-copy virtual padding accessor (`padByteAt`),
  an O(1) pattern-matched round constant table (`sha256KAt`), and a 16-word sliding
  message-schedule window (`Sha256Window`).

  Properties:
    - Zero `import Lean`, zero Mathlib, zero `partial`, zero `unsafe`, zero `sorry`.
    - LITERALLY ZERO AXIOMS (`0 sorryAx`, `0 propext`, `0 Classical.choice`, `0 Quot.sound`).
    - Kernel-reducible `rfl` FIPS-180-4 test-vector proofs for `""` and `"abc"`.

  Attestation: probabilistic_structural
  Pure Lean 4.37.1 (T0 FAX_EXACT).
-/

namespace SofiaDelegation.LeanSha256

/-- Exact 32-bit modulus `2^32`. -/
def mod32 (x : Nat) : Nat := x % 0x100000000

/-- Exact 2-bit bitwise XOR (`0..3` × `0..3` → `0..3`), zero axioms. -/
def xor2 : Nat → Nat → Nat
  | 0, b => b
  | 1, 0 => 1 | 1, 1 => 0 | 1, 2 => 3 | 1, _ => 2
  | 2, 0 => 2 | 2, 1 => 3 | 2, 2 => 0 | 2, _ => 1
  | _, 0 => 3 | _, 1 => 2 | _, 2 => 1 | _, _ => 0

/-- Exact 2-bit bitwise AND (`0..3` × `0..3` → `0..3`), zero axioms. -/
def and2 : Nat → Nat → Nat
  | 0, _ => 0
  | 1, 1 => 1 | 1, 3 => 1 | 1, _ => 0
  | 2, 2 => 2 | 2, 3 => 2 | 2, _ => 0
  | _, b => b

/-- Exact 4-bit bitwise XOR (`0..15`). -/
def xor4 (a b : Nat) : Nat :=
  xor2 (a % 4) (b % 4) + ((xor2 (a / 4) (b / 4)) <<< 2)

/-- Exact 4-bit bitwise AND (`0..15`). -/
def and4 (a b : Nat) : Nat :=
  and2 (a % 4) (b % 4) + ((and2 (a / 4) (b / 4)) <<< 2)

/-- Exact 8-bit bitwise XOR (`0..255`). -/
def xor8 (a b : Nat) : Nat :=
  xor4 (a % 16) (b % 16) + ((xor4 (a / 16) (b / 16)) <<< 4)

/-- Exact 8-bit bitwise AND (`0..255`). -/
def and8 (a b : Nat) : Nat :=
  and4 (a % 16) (b % 16) + ((and4 (a / 16) (b / 16)) <<< 4)

/-- Exact 32-bit bitwise XOR over `Nat` (zero axioms, zero `WellFounded.fix`). -/
def xor32 (a b : Nat) : Nat :=
  xor8 (a % 256) (b % 256) +
  ((xor8 ((a >>> 8) % 256) ((b >>> 8) % 256)) <<< 8) +
  ((xor8 ((a >>> 16) % 256) ((b >>> 16) % 256)) <<< 16) +
  ((xor8 ((a >>> 24) % 256) ((b >>> 24) % 256)) <<< 24)

/-- Exact 32-bit bitwise AND over `Nat` (zero axioms, zero `WellFounded.fix`). -/
def and32 (a b : Nat) : Nat :=
  and8 (a % 256) (b % 256) +
  ((and8 ((a >>> 8) % 256) ((b >>> 8) % 256)) <<< 8) +
  ((and8 ((a >>> 16) % 256) ((b >>> 16) % 256)) <<< 16) +
  ((and8 ((a >>> 24) % 256) ((b >>> 24) % 256)) <<< 24)

/-- Exact 32-bit bitwise NOT over `Nat` (`x < 2^32`). -/
def not32 (x : Nat) : Nat :=
  0xffffffff - mod32 x

/-- FIPS-180-4 §4.2.2 SHA-256 round constants `K[0..63]` (O(1) switch & kernel lookup). -/
def sha256KAt : Nat → Nat
  | 0  => 0x428a2f98 | 1  => 0x71374491 | 2  => 0xb5c0fbcf | 3  => 0xe9b5dba5
  | 4  => 0x3956c25b | 5  => 0x59f111f1 | 6  => 0x923f82a4 | 7  => 0xab1c5ed5
  | 8  => 0xd807aa98 | 9  => 0x12835b01 | 10 => 0x243185be | 11 => 0x550c7dc3
  | 12 => 0x72be5d74 | 13 => 0x80deb1fe | 14 => 0x9bdc06a7 | 15 => 0xc19bf174
  | 16 => 0xe49b69c1 | 17 => 0xefbe4786 | 18 => 0x0fc19dc6 | 19 => 0x240ca1cc
  | 20 => 0x2de92c6f | 21 => 0x4a7484aa | 22 => 0x5cb0a9dc | 23 => 0x76f988da
  | 24 => 0x983e5152 | 25 => 0xa831c66d | 26 => 0xb00327c8 | 27 => 0xbf597fc7
  | 28 => 0xc6e00bf3 | 29 => 0xd5a79147 | 30 => 0x06ca6351 | 31 => 0x14292967
  | 32 => 0x27b70a85 | 33 => 0x2e1b2138 | 34 => 0x4d2c6dfc | 35 => 0x53380d13
  | 36 => 0x650a7354 | 37 => 0x766a0abb | 38 => 0x81c2c92e | 39 => 0x92722c85
  | 40 => 0xa2bfe8a1 | 41 => 0xa81a664b | 42 => 0xc24b8b70 | 43 => 0xc76c51a3
  | 44 => 0xd192e819 | 45 => 0xd6990624 | 46 => 0xf40e3585 | 47 => 0x106aa070
  | 48 => 0x19a4c116 | 49 => 0x1e376c08 | 50 => 0x2748774c | 51 => 0x34b0bcb5
  | 52 => 0x391c0cb3 | 53 => 0x4ed8aa4a | 54 => 0x5b9cca4f | 55 => 0x682e6ff3
  | 56 => 0x748f82ee | 57 => 0x78a5636f | 58 => 0x84c87814 | 59 => 0x8cc70208
  | 60 => 0x90befffa | 61 => 0xa4506ceb | 62 => 0xbef9a3f7 | 63 => 0xc67178f2
  | _  => 0

/-- Eight 32-bit working/hash state words `(H0..H7)` stored as bounded `Nat < 2^32`. -/
structure Sha256State where
  h0 : Nat
  h1 : Nat
  h2 : Nat
  h3 : Nat
  h4 : Nat
  h5 : Nat
  h6 : Nat
  h7 : Nat
  deriving DecidableEq, Repr

/-- 16-word sliding message-schedule window `(W[t], W[t+1], ..., W[t+15])`. -/
structure Sha256Window where
  w0  : Nat
  w1  : Nat
  w2  : Nat
  w3  : Nat
  w4  : Nat
  w5  : Nat
  w6  : Nat
  w7  : Nat
  w8  : Nat
  w9  : Nat
  w10 : Nat
  w11 : Nat
  w12 : Nat
  w13 : Nat
  w14 : Nat
  w15 : Nat
  deriving DecidableEq, Repr

/-- FIPS-180-4 §5.3.3 SHA-256 initial hash values `H^(0)`. -/
def sha256Init : Sha256State :=
  { h0 := 0x6a09e667
    h1 := 0xbb67ae85
    h2 := 0x3c6ef372
    h3 := 0xa54ff53a
    h4 := 0x510e527f
    h5 := 0x9b05688c
    h6 := 0x1f83d9ab
    h7 := 0x5be0cd19 }

/-- 32-bit right rotation `ROTR^n(x)` for `1 ≤ n ≤ 31` and `x < 2^32` (disjoint bit halves). -/
def rotr32 (x n : Nat) : Nat :=
  (x >>> n) + mod32 (x <<< (32 - n))

/-- FIPS-180-4 `Ch(x, y, z) = (x ∧ y) ⊕ (¬x ∧ z)` (disjoint bit halves → exact `+`). -/
def sha256Ch (x y z : Nat) : Nat :=
  and32 x y + and32 (not32 x) z

/-- FIPS-180-4 `Maj(x, y, z) = (x ∧ y) + ((x ⊕ y) ∧ z)` (disjoint bit halves → exact `+`). -/
def sha256Maj (x y z : Nat) : Nat :=
  and32 x y + and32 (xor32 x y) z

/-- FIPS-180-4 `Σ_0(x)`. -/
def sha256Sigma0 (x : Nat) : Nat :=
  xor32 (xor32 (rotr32 x 2) (rotr32 x 13)) (rotr32 x 22)

/-- FIPS-180-4 `Σ_1(x)`. -/
def sha256Sigma1 (x : Nat) : Nat :=
  xor32 (xor32 (rotr32 x 6) (rotr32 x 11)) (rotr32 x 25)

/-- FIPS-180-4 `σ_0(x)`. -/
def sha256SmallSigma0 (x : Nat) : Nat :=
  xor32 (xor32 (rotr32 x 7) (rotr32 x 18)) (x >>> 3)

/-- FIPS-180-4 `σ_1(x)`. -/
def sha256SmallSigma1 (x : Nat) : Nat :=
  xor32 (xor32 (rotr32 x 17) (rotr32 x 19)) (x >>> 10)

/-- Zero-copy virtual byte accessor for FIPS-180-4 padded message `bs || 0x80 || 0x00* || be64(bitLen)`. -/
def padByteAt (data : Array UInt8) (origLen totalLen idx : Nat) : Nat :=
  if idx < origLen then
    (data.getD idx 0).toNat
  else if idx == origLen then
    0x80
  else if idx < totalLen - 8 then
    0x00
  else
    let shift : Nat := (totalLen - 1 - idx) * 8
    ((origLen * 8) >>> shift) % 256

/-- Read one big-endian 32-bit word from the virtual padded message at byte offset `off`. -/
def readPaddedBE32 (data : Array UInt8) (origLen totalLen off : Nat) : Nat :=
  let b0 := padByteAt data origLen totalLen off
  let b1 := padByteAt data origLen totalLen (off + 1)
  let b2 := padByteAt data origLen totalLen (off + 2)
  let b3 := padByteAt data origLen totalLen (off + 3)
  (b0 <<< 24) + (b1 <<< 16) + (b2 <<< 8) + b3

/-- Load initial 16 words `(W[0]..W[15])` of a 64-byte block into a `Sha256Window`. -/
def loadBlockWindow (data : Array UInt8) (origLen totalLen blockOff : Nat) : Sha256Window :=
  { w0  := readPaddedBE32 data origLen totalLen (blockOff + 0)
    w1  := readPaddedBE32 data origLen totalLen (blockOff + 4)
    w2  := readPaddedBE32 data origLen totalLen (blockOff + 8)
    w3  := readPaddedBE32 data origLen totalLen (blockOff + 12)
    w4  := readPaddedBE32 data origLen totalLen (blockOff + 16)
    w5  := readPaddedBE32 data origLen totalLen (blockOff + 20)
    w6  := readPaddedBE32 data origLen totalLen (blockOff + 24)
    w7  := readPaddedBE32 data origLen totalLen (blockOff + 28)
    w8  := readPaddedBE32 data origLen totalLen (blockOff + 32)
    w9  := readPaddedBE32 data origLen totalLen (blockOff + 36)
    w10 := readPaddedBE32 data origLen totalLen (blockOff + 40)
    w11 := readPaddedBE32 data origLen totalLen (blockOff + 44)
    w12 := readPaddedBE32 data origLen totalLen (blockOff + 48)
    w13 := readPaddedBE32 data origLen totalLen (blockOff + 52)
    w14 := readPaddedBE32 data origLen totalLen (blockOff + 56)
    w15 := readPaddedBE32 data origLen totalLen (blockOff + 60) }

/-- Advance sliding window by 1 step, producing `W[t+16] = (W[t] + σ_0(W[t+1]) + W[t+9] + σ_1(W[t+14])) mod 2^32`. -/
def stepWindow (win : Sha256Window) : Sha256Window :=
  match win with
  | ⟨w0, w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11, w12, w13, w14, w15⟩ =>
    let wNext := mod32 (w0 + sha256SmallSigma0 w1 + w9 + sha256SmallSigma1 w14)
    ⟨w1, w2, w3, w4, w5, w6, w7, w8, w9, w10, w11, w12, w13, w14, w15, wNext⟩

/-- Execute one SHA-256 compression round on state `st` using word `wt` and round constant `kt`. -/
def compressStep (st : Sha256State) (kt wt : Nat) : Sha256State :=
  match st with
  | ⟨a, b, c, d, e, f, g, h⟩ =>
    let t1 := mod32 (h + sha256Sigma1 e + sha256Ch e f g + kt + wt)
    let t2 := mod32 (sha256Sigma0 a + sha256Maj a b c)
    ⟨mod32 (t1 + t2), a, b, c, mod32 (d + t1), e, f, g⟩

/-- Execute `rem` compression rounds starting at index `idx` via structural recursion on `rem`. -/
def compressRounds : Nat → Nat → Sha256Window → Sha256State → Sha256State
  | 0, _, _, st => st
  | rem + 1, idx, win, st =>
    let nxtSt := compressStep st (sha256KAt idx) win.w0
    let nxtWin := if idx < 48 then stepWindow win else
      { win with
        w0 := win.w1, w1 := win.w2, w2 := win.w3, w3 := win.w4,
        w4 := win.w5, w5 := win.w6, w6 := win.w7, w7 := win.w8,
        w8 := win.w9, w9 := win.w10, w10 := win.w11, w11 := win.w12,
        w12 := win.w13, w13 := win.w14, w14 := win.w15, w15 := 0 }
    compressRounds rem (idx + 1) nxtWin nxtSt

/-- Compress one 512-bit (64-byte) block at `blockOff` into running state `st`. -/
def compressBlock (data : Array UInt8) (origLen totalLen blockOff : Nat)
    (st : Sha256State) : Sha256State :=
  let win := loadBlockWindow data origLen totalLen blockOff
  let r := compressRounds 64 0 win st
  { h0 := mod32 (st.h0 + r.h0)
    h1 := mod32 (st.h1 + r.h1)
    h2 := mod32 (st.h2 + r.h2)
    h3 := mod32 (st.h3 + r.h3)
    h4 := mod32 (st.h4 + r.h4)
    h5 := mod32 (st.h5 + r.h5)
    h6 := mod32 (st.h6 + r.h6)
    h7 := mod32 (st.h7 + r.h7) }

/-- Fold all padded 64-byte blocks into the final SHA-256 state. -/
def processBlocks (data : Array UInt8) (origLen totalLen : Nat) :
    Nat → Nat → Sha256State → Sha256State
  | 0, _, st => st
  | rem + 1, blockIdx, st =>
    processBlocks data origLen totalLen rem (blockIdx + 1)
      (compressBlock data origLen totalLen (blockIdx * 64) st)

/-- Compute the raw 8-word FIPS-180-4 SHA-256 digest of `bs`. -/
def sha256Digest (bs : ByteArray) : Sha256State :=
  let origLen := bs.data.size
  let numBlocks := (origLen + 72) / 64
  let totalLen := numBlocks * 64
  processBlocks bs.data origLen totalLen numBlocks 0 sha256Init

/-- Lowercase ASCII hex character for low nibble `n % 16`. -/
def hexDigitChar (n : Nat) : Char :=
  match n % 16 with
  | 0  => '0' | 1  => '1' | 2  => '2' | 3  => '3'
  | 4  => '4' | 5  => '5' | 6  => '6' | 7  => '7'
  | 8  => '8' | 9  => '9' | 10 => 'a' | 11 => 'b'
  | 12 => 'c' | 13 => 'd' | 14 => 'e' | _  => 'f'

/-- Convert one 32-bit word into 8 big-endian lowercase hex characters. -/
def u32ToHexChars (w : Nat) : List Char :=
  [ hexDigitChar (w >>> 28), hexDigitChar (w >>> 24),
    hexDigitChar (w >>> 20), hexDigitChar (w >>> 16),
    hexDigitChar (w >>> 12), hexDigitChar (w >>> 8),
    hexDigitChar (w >>> 4),  hexDigitChar w ]

/-- Compute lowercase 64-character hexadecimal SHA-256 digest of raw bytes `bs`. -/
def sha256Hex (bs : ByteArray) : String :=
  let st := sha256Digest bs
  String.ofList (
    u32ToHexChars st.h0 ++ u32ToHexChars st.h1 ++
    u32ToHexChars st.h2 ++ u32ToHexChars st.h3 ++
    u32ToHexChars st.h4 ++ u32ToHexChars st.h5 ++
    u32ToHexChars st.h6 ++ u32ToHexChars st.h7)

/-- Compute lowercase 64-character hexadecimal SHA-256 digest of UTF-8 string `s`. -/
def sha256String (s : String) : String :=
  sha256Hex s.toUTF8

/-! ## FIPS-180-4 Kernel `rfl` Test Vectors (ZERO Axioms) -/

set_option maxRecDepth 4096 in
/-- NIST FIPS-180-4 test vector 1: SHA-256("") = `e3b0c442...855`. -/
theorem sha256_empty_vector :
    sha256String "" = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" :=
  rfl

set_option maxRecDepth 4096 in
/-- NIST FIPS-180-4 test vector 2: SHA-256("abc") = `ba7816bf...5ad`. -/
theorem sha256_abc_vector :
    sha256String "abc" = "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad" :=
  rfl

end SofiaDelegation.LeanSha256
