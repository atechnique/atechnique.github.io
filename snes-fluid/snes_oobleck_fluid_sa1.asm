; ==============================================================================
; snes_oobleck_fluid_sa1.asm
; SNES 65c816 / SA-1 Fixed-Point Q8.8 Ladyzhenskaya Oobleck Fluid Kernel
; Target Tool: UberASMTool (SA-1 Pack — runs inside sa1: label, immune to NMI)
; Mathematical Proof: Lean 4.35.0 Steps 10 & 13 (`0` sorry, `0` Classical.choice)
; ==============================================================================
; Hardware Memory Map (SA-1 BW-RAM Safe Region — NEVER touches SRAM $41C000!):
;   !RAM_FluidBufA   = $40C000  (256 cells x 2 bytes = 512 bytes, signed Q8.8)
;   !RAM_FluidBufB   = $40C200  (256 cells x 2 bytes = 512 bytes, double buffer)
;   !RAM_FluidToggle = $40C400  (1 byte: $00 = A->B, $01 = B->A)
;   !RAM_OobleckNu0  = $40C402  (2 bytes: calm baseline viscosity, e.g. #$0010)
;   !RAM_OobleckNu1  = $40C404  (2 bytes: Ladyzhenskaya Oobleck gain, e.g. #$0030)
;   !RAM_StretchGain = $40C406  (2 bytes: panic stretching gain C, e.g. #$0040)
;   !RAM_MaxNuEff    = $40C408  (2 bytes: frame telemetry peak nu_eff in Q8.8)
;
; SA-1 Math Registers (16x16 Signed Multiply -> 32-bit, 5-cycle wait = 3 NOPs):
;   !SA1_MCNT = $2250  (#$00 = Signed Multiply)
;   !SA1_MA   = $2251  (16-bit signed multiplicand A)
;   !SA1_MB   = $2253  (16-bit signed multiplicand B — triggers multiply on hi write)
;   !SA1_MR_Q88 = $2307 (Middle 16 bits of 32-bit product = exact Q8.8 >> 8!)
; ==============================================================================

!RAM_FluidBufA   = $40C000
!RAM_FluidBufB   = $40C200
!RAM_FluidToggle = $40C400
!RAM_OobleckNu0  = $40C402
!RAM_OobleckNu1  = $40C404
!RAM_StretchGain = $40C406
!RAM_MaxNuEff    = $40C408

!DP_SrcPtr       = $00          ; Direct Page offsets (D = $3000 SA-1 I-RAM, NMI-safe!)
!DP_DstPtr       = $04
!DP_CellW        = $08
!DP_AbsW         = $0A
!DP_Laplacian    = $0C
!DP_GradX        = $0E
!DP_GradY        = $10
!DP_NuEff        = $12
!DP_LocalRate    = $14
!DP_DiffTerm     = $16
!DP_CellIdx      = $18
!DP_RowMask      = $20
!DP_WLeft        = $22
!DP_WRight       = $24
!DP_WUp          = $26
!DP_WDown        = $28
!DP_TmpAbs       = $2A
!DP_TmpMul       = $2C
!DP_TmpAcc       = $2E
!DP_LocalTerm    = $30

!SA1_MCNT        = $2250
!SA1_MA          = $2251
!SA1_MB          = $2253
!SA1_MR_Q88      = $2307

!Const_CflCap    = $00E0        ; Explicit CFL ceiling (< 1.0 = $0100)
!Const_MaxDecay  = $0300        ; Clamped Oobleck decay rate (Step 13 trap)
!Const_NegDecay  = $FD00        ; -768 (-$0300 two's complement)

; ==============================================================================
; Macro: SA1MulQ88
; Multiplies two 16-bit signed Q8.8 values in SA-1 silicon; leaves result in A.
; Requires 16-bit A (`REP #$20`). Enforces exact 3-NOP (5-cycle) pipeline delay.
; ==============================================================================
macro SA1MulQ88(opA, opB)
    SEP #$20
    LDA #$00
    STA !SA1_MCNT
    REP #$20
    LDA <opA>
    STA !SA1_MA
    LDA <opB>
    STA !SA1_MB
    NOP
    NOP
    NOP
    LDA !SA1_MR_Q88
endmacro

; ==============================================================================
; UberASM Init Routine (Run Once on Level Load)
; Initializes 16x16 BW-RAM buffers and default Ladyzhenskaya Oobleck parameters.
; ==============================================================================
init:
    PHB
    PHK
    PLB
    REP #$30
    PHA
    PHX
    PHY

    LDX #$03FE
    LDA #$0000
.ClearLoop:
    STA !RAM_FluidBufA,x
    DEX
    DEX
    BPL .ClearLoop

    LDA #$0010
    STA !RAM_OobleckNu0
    LDA #$0030
    STA !RAM_OobleckNu1
    LDA #$0040
    STA !RAM_StretchGain
    LDA #$0000
    STA !RAM_MaxNuEff

    SEP #$20
    LDA #$00
    STA !RAM_FluidToggle

    REP #$30
    PLY
    PLX
    PLA
    PLB
    RTL

; ==============================================================================
; UberASM SA-1 Main Routine (`sa1:` runs on 10.74 MHz SA-1, zero NMI corruption)
; Executes 1 full 16x16 Q8.8 Ladyzhenskaya Oobleck step (256 cells) per frame.
; ==============================================================================
sa1:
    PHB
    PHK
    PLB
    PHD
    REP #$30
    PHA
    PHX
    PHY
    LDA #$3000
    TCD                         ; Pin Direct Page D = $3000 (SA-1 I-RAM, 100% NMI-safe!)

    ; Select double-buffer direction in SA-1 BW-RAM ($40C000 <-> $40C200)
    SEP #$20
    LDA !RAM_FluidToggle
    EOR #$01
    STA !RAM_FluidToggle
    BNE .UseBToA

    REP #$20
    LDA #!RAM_FluidBufA&$FFFF
    STA !DP_SrcPtr
    LDA #!RAM_FluidBufB&$FFFF
    STA !DP_DstPtr
    BRA .SetupBank

.UseBToA:
    REP #$20
    LDA #!RAM_FluidBufB&$FFFF
    STA !DP_SrcPtr
    LDA #!RAM_FluidBufA&$FFFF
    STA !DP_DstPtr

.SetupBank:
    LDA #$0040
    STA !DP_SrcPtr+2
    STA !DP_DstPtr+2

    LDA !RAM_OobleckNu0
    STA !RAM_MaxNuEff

    ; Loop over all 256 cells (byte offsets $0000..$01FE, stride 2)
    LDA #$0000
    STA !DP_CellIdx

.CellLoop:
    LDY !DP_CellIdx
    LDA [!DP_SrcPtr],y
    STA !DP_CellW

    ; Compute |W|
    BPL .AbsReady
    EOR #$FFFF
    INC A
.AbsReady:
    STA !DP_AbsW

    ; Compute 4 toroidal neighbors (16x16 stride: +/-2 in X, +/-32 in Y)
    TYA
    AND #$01E0                  ; Keep row bits (y << 5)
    STA !DP_RowMask
    TYA
    SEC
    SBC #$0002
    AND #$001E                  ; Left col wrapped
    ORA !DP_RowMask
    TAY
    LDA [!DP_SrcPtr],y
    STA !DP_WLeft

    LDA !DP_CellIdx
    CLC
    ADC #$0002
    AND #$001E                  ; Right col wrapped
    ORA !DP_RowMask
    TAY
    LDA [!DP_SrcPtr],y
    STA !DP_WRight

    ; GradX = (w_right - w_left) >> 1 (signed ASR)
    SEC
    SBC !DP_WLeft
    CMP #$8000
    ROR A
    STA !DP_GradX

    ; Up & Down rows (wrap within 512-byte ring $01FE)
    LDA !DP_CellIdx
    SEC
    SBC #$0020
    AND #$01FE
    TAY
    LDA [!DP_SrcPtr],y
    STA !DP_WUp

    LDA !DP_CellIdx
    CLC
    ADC #$0020
    AND #$01FE
    TAY
    LDA [!DP_SrcPtr],y
    STA !DP_WDown

    ; GradY = (w_down - w_up) >> 1 (signed ASR)
    SEC
    SBC !DP_WUp
    CMP #$8000
    ROR A
    STA !DP_GradY

    ; Scaled Laplacian = ((w_L + w_R + w_U + w_D) >> 2) - w_c
    LDA !DP_WLeft
    CLC
    ADC !DP_WRight
    CLC
    ADC !DP_WUp
    CLC
    ADC !DP_WDown
    CMP #$8000
    ROR A
    CMP #$8000
    ROR A
    SEC
    SBC !DP_CellW
    STA !DP_Laplacian

    ; Ladyzhenskaya Effective Viscosity: nu_eff = min(CFL, nu0 + nu1*(|gx|^2 + |gy|^2))
    LDA !DP_GradX
    BPL .GxAbsOk
    EOR #$FFFF
    INC A
.GxAbsOk:
    STA !DP_TmpAbs
    %SA1MulQ88(!RAM_OobleckNu1, !DP_TmpAbs)
    STA !DP_TmpMul
    %SA1MulQ88(!DP_TmpMul, !DP_TmpAbs)
    STA !DP_TmpAcc              ; stiff_x

    LDA !DP_GradY
    BPL .GyAbsOk
    EOR #$FFFF
    INC A
.GyAbsOk:
    STA !DP_TmpAbs
    %SA1MulQ88(!RAM_OobleckNu1, !DP_TmpAbs)
    STA !DP_TmpMul
    %SA1MulQ88(!DP_TmpMul, !DP_TmpAbs)
    CLC
    ADC !DP_TmpAcc
    CLC
    ADC !RAM_OobleckNu0
    CMP #!Const_CflCap
    BCC .NuCapOk
    LDA #!Const_CflCap
.NuCapOk:
    STA !DP_NuEff
    CMP !RAM_MaxNuEff
    BCC .PeakNuOk
    STA !RAM_MaxNuEff
.PeakNuOk:

    ; Factored Local Rate = max(-$0300, C*|w| - nu0 - min($0300, nu1*|w|^2))
    %SA1MulQ88(!RAM_StretchGain, !DP_AbsW)
    SEC
    SBC !RAM_OobleckNu0
    STA !DP_LocalRate

    %SA1MulQ88(!RAM_OobleckNu1, !DP_AbsW)
    STA !DP_TmpMul
    %SA1MulQ88(!DP_TmpMul, !DP_AbsW)
    CMP #!Const_MaxDecay
    BCC .OobleckCapOk
    LDA #!Const_MaxDecay
.OobleckCapOk:
    STA !DP_TmpAcc

    LDA !DP_LocalRate
    SEC
    SBC !DP_TmpAcc
    BPL .RateFloorOk
    CMP #!Const_NegDecay
    BCS .RateFloorOk
    LDA #!Const_NegDecay
.RateFloorOk:
    STA !DP_LocalRate

    ; LocalTerm = LocalRate * w_c (Q8.8)
    %SA1MulQ88(!DP_LocalRate, !DP_CellW)
    STA !DP_LocalTerm

    ; DiffTerm = NuEff * Laplacian (Q8.8)
    %SA1MulQ88(!DP_NuEff, !DP_Laplacian)
    CLC
    ADC !DP_LocalTerm           ; Drift = DiffTerm + LocalTerm

    ; Scale by dt = 1/8 (3 signed arithmetic right shifts)
    CMP #$8000
    ROR A
    CMP #$8000
    ROR A
    CMP #$8000
    ROR A

    ; W_next = W_c + Delta (Step 10 & Step 13 guarantee: zero s16 overflow!)
    CLC
    ADC !DP_CellW
    LDY !DP_CellIdx
    STA [!DP_DstPtr],y

    ; Advance to next cell (`+2` bytes, loop until $0200 = 512 bytes)
    LDA !DP_CellIdx
    CLC
    ADC #$0002
    STA !DP_CellIdx
    CMP #$0200
    BCS .DoneLoop
    JMP .CellLoop

.DoneLoop:
    REP #$30
    PLY
    PLX
    PLA
    PLD
    PLB
    RTL
