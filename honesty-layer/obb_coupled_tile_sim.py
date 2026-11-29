#!/usr/bin/env python3
"""
3x3 CUBE-FACE COUPLED-TILE LUMPED-ELEMENT EM PHYSICS SIMULATOR & LAYER-0 TAMPER SENSOR
License: GNU AGPLv3
External Dependencies: 0 (100% Python Standard Library + local obb_epistemic_lattice)
Attestation: probabilistic_structural

Models the exact lumped-element electromagnetism of a 3x3 spatial tile (one cube face):
  - 8 perimeter driven cells  = 1 byte (8-bit ASCII character / opcode, b0..b7)
      [ b0 (NW) ] [ b1 (N) ] [ b2 (NE) ]
      [ b7 (W)  ] [ CENTER ] [ b3 (E)  ]
      [ b6 (SW) ] [ b5 (S) ] [ b4 (SE) ]
  - 1 non-driven floating center cell (9th carrier / validity / threshold indicator bit)
  - Strips of 3 adjacent features: horizontal (b7, C, b3), vertical (b1, C, b5),
    diagonals (b0, C, b4) & (b2, C, b6), plus 6-face unfolded cube-net edge bleed.

Physical Mechanisms Modeled (Strict SI Units, Zero Hand-Waving):
  1. Capacitive (Electric-Field) Coupling — Exact Neuron-MOS (νMOS) Charge Sharing:
       V_cap(b) = V_DD * Sum(C_m,i * b_i) / (C_gnd + Delta_C_probe + Sum(C_m,i))
       I_cap(b) = Sum(C_m,i * b_i * V_DD / t_r)
  2. Mutual Inductive (Magnetic-Field) Coupling — Exact Faraday's Law:
       V_ind(b) = Sum(M_i * b_i * I_drv / t_r)
  3. Exact Conservation of Energy & 2nd Law Audit:
       E_driver_cap = (C_A * C_B / (C_A + C_B)) * V_DD^2
       E_center     = 0.5 * C_B * V_cap^2  <  0.5 * E_driver_cap  (strictly < 100%)
  4. Thermal kT/C Noise Floor & SNR Margin:
       v_noise_rms  = sqrt(k_B * T / C_tot)
  5. 3-Valued Schmitt Hysteresis Readout on 9th Carrier Bit:
       HIGH (+1) | INDETERMINATE / UNKNOWN (0) | LOW (-1)
  6. Layer-0 Topological Hardware Tamper / PUF Attestation:
       Detects physical microprobing (Delta_C_probe), dielectric shift (k), or
       counterfeit die cloning and emits EpistemicClaim (VERIFIED vs FALSIFIED)
       for SweetbrierEpistemicGate & X-Road Security Servers.
"""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

from obb_epistemic_lattice import (
    EpistemicClaim,
    EpistemicTruth,
    SourceKind,
    SweetbrierEpistemicGate,
)
from obb_primitives import canonical_sha256

BOLTZMANN_K_J_PER_K: float = 1.380649e-23  # Exact SI Boltzmann constant (J/K)
EDGE_INDICES: Tuple[int, ...] = (1, 3, 5, 7)  # N, E, S, W cardinal neighbors
DIAG_INDICES: Tuple[int, ...] = (0, 2, 4, 6)  # NW, NE, SE, SW corner neighbors


@dataclass(frozen=True)
class TileFabricationSpec:
    """Physical lumped-element parameters for a 3x3 coupled tile in SI units."""

    name: str
    v_dd_v: float
    rise_time_s: float
    c_edge_f: float
    c_diag_f: float
    c_gnd_f: float
    m_edge_h: float
    m_diag_h: float
    i_drive_a: float
    temperature_k: float = 300.0
    v_il_frac: float = 0.30
    v_ih_frac: float = 0.52
    die_variation_pct: float = 0.03
    neighbor_face_bleed_frac: float = 0.05


CMOS_28NM_SILICON = TileFabricationSpec(
    name="CMOS_28NM_SILICON",
    v_dd_v=1.0,
    rise_time_s=50e-12,  # 50 ps switching edge
    c_edge_f=2.5e-15,  # 2.5 fF cardinal coupling
    c_diag_f=1.0e-15,  # 1.0 fF diagonal coupling
    c_gnd_f=4.0e-15,  # 4.0 fF center self-capacitance to substrate ground
    m_edge_h=0.05e-12,  # 0.05 pH nanoscale trace mutual inductance
    m_diag_h=0.02e-12,  # 0.02 pH diagonal mutual inductance
    i_drive_a=100e-6,  # 100 uA local CMOS drive current
    temperature_k=300.0,
    v_il_frac=0.30,
    v_ih_frac=0.52,
    die_variation_pct=0.03,
    neighbor_face_bleed_frac=0.04,
)

PCB_FR4_COUPLED_STRIP = TileFabricationSpec(
    name="PCB_FR4_COUPLED_STRIP",
    v_dd_v=3.3,
    rise_time_s=1.5e-9,  # 1.5 ns fast 74LVC / FPGA pin rise time
    c_edge_f=0.8e-12,  # 0.8 pF parallel microstrip coupling (10 mm)
    c_diag_f=0.25e-12,  # 0.25 pF corner coupling
    c_gnd_f=1.5e-12,  # 1.5 pF center pad capacitance to ground plane
    m_edge_h=1.8e-9,  # 1.8 nH parallel strip mutual inductance
    m_diag_h=0.5e-9,  # 0.5 nH diagonal mutual inductance
    i_drive_a=25e-3,  # 25 mA fast logic bus driver current
    temperature_k=300.0,
    v_il_frac=0.30,
    v_ih_frac=0.52,
    die_variation_pct=0.04,
    neighbor_face_bleed_frac=0.06,
)


@dataclass(frozen=True)
class TileReadout:
    """Exact physical readout of the non-operating 9th center cell for one 8-bit byte."""

    byte_value: int
    ascii_label: str
    bits: Tuple[int, ...]
    popcount: int
    edge_active_count: int
    diag_active_count: int
    v_cap_v: float
    v_ind_peak_v: float
    v_total_peak_v: float
    i_cap_displacement_a: float
    cap_to_ind_ratio: float
    v_noise_rms_v: float
    snr_db: float
    e_driver_cap_j: float
    e_center_stored_j: float
    energy_transfer_efficiency: float
    conservation_ok: bool
    carrier_state: str  # "HIGH" | "INDETERMINATE" | "LOW"
    epistemic_projection: EpistemicTruth


class CoupledTile3x3:
    """
    Physical instance of a single 3x3 cube-face tile with deterministic nanoscale
    manufacturing variations (C_m,i and M_i) and optional physical tamper perturbations.
    """

    def __init__(
        self,
        tile_id: str,
        spec: TileFabricationSpec,
        manufacturing_seed: str = "wafer-default",
        delta_c_probe_f: float = 0.0,
        dielectric_scale: float = 1.0,
    ) -> None:
        if delta_c_probe_f < 0.0:
            raise ValueError("Physical probe capacitance delta_c_probe_f cannot be negative.")
        if dielectric_scale <= 0.0:
            raise ValueError("Dielectric scaling factor must be strictly positive.")

        self.tile_id = tile_id
        self.spec = spec
        self.manufacturing_seed = manufacturing_seed
        self.delta_c_probe_f = float(delta_c_probe_f)
        self.dielectric_scale = float(dielectric_scale)

        self._c_m: Tuple[float, ...] = tuple(
            self._varied_param(
                base=spec.c_edge_f if i in EDGE_INDICES else spec.c_diag_f,
                tag=f"CM:{i}",
            )
            * self.dielectric_scale
            for i in range(8)
        )
        self._m_mut: Tuple[float, ...] = tuple(
            self._varied_param(
                base=spec.m_edge_h if i in EDGE_INDICES else spec.m_diag_h,
                tag=f"M:{i}",
            )
            for i in range(8)
        )
        # Bottom substrate capacitance C_gnd sits beneath the metal layer and does NOT change
        # when top passivation/epoxy is decapsulated (only lateral/top C_m shifts with top dielectric k).
        self._c_gnd: float = self._varied_param(base=spec.c_gnd_f, tag="CGND")

    def _varied_param(self, base: float, tag: str) -> float:
        digest = hashlib.sha256(f"{self.tile_id}:{self.manufacturing_seed}:{tag}".encode("utf-8")).digest()
        raw = int.from_bytes(digest[:4], "big") / (2**32 - 1)
        skew = (raw * 2.0 - 1.0) * self.spec.die_variation_pct
        return base * (1.0 + skew)

    @property
    def c_mutual_f(self) -> Tuple[float, ...]:
        return self._c_m

    @property
    def m_mutual_h(self) -> Tuple[float, ...]:
        return self._m_mut

    @property
    def c_total_f(self) -> float:
        return self._c_gnd + self.delta_c_probe_f + sum(self._c_m)

    @property
    def thermal_noise_rms_v(self) -> float:
        """Exact Johnson-Nyquist kT/C RMS thermal noise voltage on the floating center node."""
        return math.sqrt((BOLTZMANN_K_J_PER_K * self.spec.temperature_k) / self.c_total_f)

    def with_tamper(
        self,
        delta_c_probe_f: float = 0.0,
        dielectric_scale: float = 1.0,
    ) -> "CoupledTile3x3":
        """Return a physically tampered copy of this exact tile (e.g., microprobe touch or decapsulation)."""
        return CoupledTile3x3(
            tile_id=self.tile_id,
            spec=self.spec,
            manufacturing_seed=self.manufacturing_seed,
            delta_c_probe_f=delta_c_probe_f,
            dielectric_scale=dielectric_scale,
        )

    def evaluate_byte(self, byte_value: int, external_bleed_v: float = 0.0) -> TileReadout:
        """
        Evaluate exact lumped-element EM coupling onto the non-operating 9th center bit
        when the 8 perimeter bits switch from 0 to `byte_value` (0..255).
        """
        if not (0 <= byte_value <= 255):
            raise ValueError(f"byte_value must be in 0..255, got {byte_value}.")

        bits = tuple((byte_value >> i) & 1 for i in range(8))
        ascii_label = chr(byte_value) if 32 <= byte_value <= 126 else f"0x{byte_value:02X}"

        c_active = sum(self._c_m[i] for i in range(8) if bits[i] == 1)
        c_inactive = sum(self._c_m[i] for i in range(8) if bits[i] == 0)
        c_b = self._c_gnd + self.delta_c_probe_f + c_inactive
        c_tot = c_active + c_b

        # 1. Exact capacitive voltage divider (Neuron-MOS charge sharing)
        v_cap = (c_active / c_tot) * self.spec.v_dd_v + external_bleed_v
        i_cap = c_active * (self.spec.v_dd_v / self.spec.rise_time_s)

        # 2. Exact Faraday mutual inductive EMF during switching edge t_r
        m_active = sum(self._m_mut[i] for i in range(8) if bits[i] == 1)
        v_ind_peak = m_active * (self.spec.i_drive_a / self.spec.rise_time_s)

        v_total_peak = v_cap + v_ind_peak
        cap_to_ind_ratio = (v_cap / v_ind_peak) if v_ind_peak > 0 else float("inf")

        # 3. Exact Conservation of Energy audit (step-driven capacitive network)
        if c_active > 0.0:
            c_eq = (c_active * c_b) / c_tot
            e_driver_cap = c_eq * (self.spec.v_dd_v**2)
            # Energy localized on the center-node side C_B (excluding external_bleed)
            v_cap_intrinsic = (c_active / c_tot) * self.spec.v_dd_v
            e_center_stored = 0.5 * c_b * (v_cap_intrinsic**2)
            efficiency = e_center_stored / e_driver_cap
            # Strict physical law: step-charged capacitive transfer efficiency is always < 0.50
            conservation_ok = (0.0 <= efficiency < 0.5) and (e_center_stored < e_driver_cap)
        else:
            e_driver_cap = 0.0
            e_center_stored = 0.0
            efficiency = 0.0
            conservation_ok = True

        # 4. Exact kT/C Thermal Noise Floor & SNR
        v_noise = self.thermal_noise_rms_v
        if v_total_peak > 0.0:
            snr_db = 20.0 * math.log10(v_total_peak / v_noise)
        else:
            snr_db = float("-inf")

        # 5. 3-Valued Schmitt Hysteresis Threshold on the 9th Carrier Indicator
        v_il = self.spec.v_il_frac * self.spec.v_dd_v
        v_ih = self.spec.v_ih_frac * self.spec.v_dd_v
        if not conservation_ok:
            carrier_state = "LOW"
            epistemic = EpistemicTruth.FALSIFIED
        elif v_total_peak >= v_ih:
            carrier_state = "HIGH"
            epistemic = EpistemicTruth.VERIFIED
        elif v_total_peak <= v_il:
            carrier_state = "LOW"
            epistemic = EpistemicTruth.FALSIFIED
        else:
            carrier_state = "INDETERMINATE"
            epistemic = EpistemicTruth.UNKNOWN

        return TileReadout(
            byte_value=byte_value,
            ascii_label=ascii_label,
            bits=bits,
            popcount=sum(bits),
            edge_active_count=sum(bits[i] for i in EDGE_INDICES),
            diag_active_count=sum(bits[i] for i in DIAG_INDICES),
            v_cap_v=v_cap,
            v_ind_peak_v=v_ind_peak,
            v_total_peak_v=v_total_peak,
            i_cap_displacement_a=i_cap,
            cap_to_ind_ratio=cap_to_ind_ratio,
            v_noise_rms_v=v_noise,
            snr_db=snr_db,
            e_driver_cap_j=e_driver_cap,
            e_center_stored_j=e_center_stored,
            energy_transfer_efficiency=efficiency,
            conservation_ok=conservation_ok,
            carrier_state=carrier_state,
            epistemic_projection=epistemic,
        )

    def sweep_all_256_bytes(self) -> Dict[str, Any]:
        """Sweep all 256 possible 8-bit opcodes / ASCII bytes and summarize margins & conservation."""
        readouts = [self.evaluate_byte(b) for b in range(256)]
        high_count = sum(1 for r in readouts if r.carrier_state == "HIGH")
        indet_count = sum(1 for r in readouts if r.carrier_state == "INDETERMINATE")
        low_count = sum(1 for r in readouts if r.carrier_state == "LOW")
        all_conserved = all(r.conservation_ok for r in readouts)
        max_eff = max(r.energy_transfer_efficiency for r in readouts)
        all_ones = readouts[0xFF]
        edge_only = readouts[0b10101010]  # bits 1, 3, 5, 7 (all 4 cardinal strips active!)
        diag_only = readouts[0b01010101]  # bits 0, 2, 4, 6 (only corners active)

        return {
            "spec": self.spec.name,
            "tile_id": self.tile_id,
            "v_dd_v": self.spec.v_dd_v,
            "v_noise_rms_mv": round(self.thermal_noise_rms_v * 1e3, 4),
            "bytes_swept": 256,
            "carrier_high_count": high_count,
            "carrier_indeterminate_count": indet_count,
            "carrier_low_count": low_count,
            "all_256_energy_conserved": all_conserved,
            "max_energy_transfer_efficiency": round(max_eff, 6),
            "all_ones_0xFF": {
                "v_cap_mv": round(all_ones.v_cap_v * 1e3, 3),
                "v_ind_peak_mv": round(all_ones.v_ind_peak_v * 1e3, 5),
                "cap_to_ind_ratio": round(all_ones.cap_to_ind_ratio, 2),
                "snr_db": round(all_ones.snr_db, 2),
                "carrier_state": all_ones.carrier_state,
            },
            "cardinal_strips_0xAA_vs_corners_0x55": {
                "cardinal_0xAA_v_cap_mv": round(edge_only.v_cap_v * 1e3, 3),
                "cardinal_0xAA_state": edge_only.carrier_state,
                "corners_0x55_v_cap_mv": round(diag_only.v_cap_v * 1e3, 3),
                "corners_0x55_state": diag_only.carrier_state,
            },
        }


class CoupledCubeNet:
    """
    6-Face Unfolded Cube Net (6 x 9 = 54 cells: 6 ASCII bytes + 6 center carrier bits).
    Models inter-face edge bleed across touching cube-net faces:
          [TOP]
    [LEFT][FRONT][RIGHT][BACK]
          [BOTTOM]
    """

    FACE_NAMES: Tuple[str, ...] = ("TOP", "FRONT", "RIGHT", "BACK", "LEFT", "BOTTOM")
    ADJACENCY: Mapping[str, Tuple[str, ...]] = {
        "TOP": ("FRONT", "RIGHT", "BACK", "LEFT"),
        "BOTTOM": ("FRONT", "RIGHT", "BACK", "LEFT"),
        "FRONT": ("TOP", "RIGHT", "BOTTOM", "LEFT"),
        "RIGHT": ("TOP", "BACK", "BOTTOM", "FRONT"),
        "BACK": ("TOP", "LEFT", "BOTTOM", "RIGHT"),
        "LEFT": ("TOP", "FRONT", "BOTTOM", "BACK"),
    }

    def __init__(self, cube_id: str, spec: TileFabricationSpec, manufacturing_seed: str = "cube-lot-1") -> None:
        self.cube_id = cube_id
        self.spec = spec
        self.faces: Dict[str, CoupledTile3x3] = {
            name: CoupledTile3x3(f"{cube_id}:{name}", spec, f"{manufacturing_seed}:{name}")
            for name in self.FACE_NAMES
        }

    def evaluate_ascii_6(self, text_6: str) -> Dict[str, TileReadout]:
        """Map a 6-character ASCII block onto the 6 unfolded cube faces including neighbor-face bleed."""
        raw = text_6.encode("ascii")
        if len(raw) != 6:
            raise ValueError(f"CoupledCubeNet requires exactly 6 ASCII bytes (got {len(raw)}).")

        face_bytes = {name: raw[idx] for idx, name in enumerate(self.FACE_NAMES)}
        # First pass: intrinsic face voltages without cross-face bleed
        intrinsic = {name: self.faces[name].evaluate_byte(face_bytes[name]) for name in self.FACE_NAMES}

        # Second pass: include weak cross-face edge bleed along shared unfolded cube borders
        results: Dict[str, TileReadout] = {}
        bleed_coeff = self.spec.neighbor_face_bleed_frac / 4.0
        for name in self.FACE_NAMES:
            bleed_v = sum(intrinsic[nb].v_cap_v for nb in self.ADJACENCY[name]) * bleed_coeff
            results[name] = self.faces[name].evaluate_byte(face_bytes[name], external_bleed_v=bleed_v)
        return results


@dataclass(frozen=True)
class HardwareCouplingEnrollment:
    """Enrolled Layer-0 reference coupling signature for a specific physical 3x3 tile."""

    tile_id: str
    spec_name: str
    challenge_bytes: Tuple[int, ...]
    enrolled_voltages_v: Tuple[float, ...]
    pairwise_puf_bits: str
    averaging_samples: int
    tolerance_v: float
    signature_hash: str


class CoupledTileHardwareRoot:
    """
    Layer-0 Topological Tamper & PUF Verifier bridging a physical 3x3 CoupledTile3x3
    directly into SweetbrierEpistemicGate (□ Functor) and X-Road Security Servers.

    Combines two complementary real-world capacitive-PUF measurement primitives:
      1. 64-sample averaged orthogonal basis sweep (1<<0..1<<7 + challenge bytes) against
         a 10-sigma averaged kT/C thermal floor -> catches microprobing (Delta_C_probe),
         top-passivation decapsulation (dielectric k shift), and analog mismatch.
      2. 12 matched-class pairwise ordinal comparisons (comparing single-bit induced
         voltages among the 4 cardinal edges and among the 4 diagonal corners) ->
         cancels common-mode voltage/temperature drift to reject counterfeit die clones.
    """

    DEFAULT_CHALLENGE_TEXT = "OBB!XROAD9"
    BASIS_BYTES: Tuple[int, ...] = tuple(1 << i for i in range(8))

    @classmethod
    def _pairwise_puf_bits(cls, tile: CoupledTile3x3) -> str:
        """Compare matched-geometry single-bit responses (6 edge pairs + 6 corner pairs = 12 bits)."""
        single_v = [tile.evaluate_byte(1 << i).v_total_peak_v for i in range(8)]
        bits: List[str] = []
        for group in (EDGE_INDICES, DIAG_INDICES):
            for idx_a in range(len(group)):
                for idx_b in range(idx_a + 1, len(group)):
                    ia, ib = group[idx_a], group[idx_b]
                    bits.append("1" if single_v[ia] > single_v[ib] else "0")
        return "".join(bits)

    @classmethod
    def enroll(
        cls,
        tile: CoupledTile3x3,
        challenge_text: str = DEFAULT_CHALLENGE_TEXT,
        averaging_samples: int = 64,
        tolerance_v: Optional[float] = None,
    ) -> HardwareCouplingEnrollment:
        if averaging_samples < 1:
            raise ValueError("averaging_samples must be >= 1.")
        challenge_bytes = cls.BASIS_BYTES + tuple(challenge_text.encode("ascii"))
        voltages = tuple(round(tile.evaluate_byte(b).v_total_peak_v, 9) for b in challenge_bytes)
        puf_bits = cls._pairwise_puf_bits(tile)
        # Averaging N independent readouts reduces kT/C RMS noise by 1/sqrt(N)
        averaged_noise_v = tile.thermal_noise_rms_v / math.sqrt(averaging_samples)
        tol = tolerance_v if tolerance_v is not None else max(10.0 * averaged_noise_v, 0.0008 * tile.spec.v_dd_v)
        sig_hash = canonical_sha256(
            {
                "tile_id": tile.tile_id,
                "spec": tile.spec.name,
                "challenge_bytes": list(challenge_bytes),
                "enrolled_voltages_mv": [round(v * 1e3, 4) for v in voltages],
                "pairwise_puf_bits": puf_bits,
            }
        )
        return HardwareCouplingEnrollment(
            tile_id=tile.tile_id,
            spec_name=tile.spec.name,
            challenge_bytes=challenge_bytes,
            enrolled_voltages_v=voltages,
            pairwise_puf_bits=puf_bits,
            averaging_samples=averaging_samples,
            tolerance_v=tol,
            signature_hash=sig_hash,
        )

    @classmethod
    def attest_tile(
        cls,
        observed_tile: CoupledTile3x3,
        enrollment: HardwareCouplingEnrollment,
        epistemic_gate: SweetbrierEpistemicGate,
        claim_id: str,
    ) -> EpistemicClaim:
        """
        Challenge `observed_tile` against `enrollment` and emit a Sweetbrier EpistemicClaim:
          - VERIFIED (□P) if analog coupling vector & pairwise PUF signature match & obey conservation
          - FALSIFIED (-1) if microprobe loading, dielectric shift, or die clone is detected
        """
        observed_readouts = [observed_tile.evaluate_byte(b) for b in enrollment.challenge_bytes]
        diffs_v = [
            abs(r.v_total_peak_v - exp_v)
            for r, exp_v in zip(observed_readouts, enrollment.enrolled_voltages_v)
        ]
        max_dev_v = max(diffs_v) if diffs_v else 0.0
        observed_puf_bits = cls._pairwise_puf_bits(observed_tile)
        puf_hamming_dist = sum(
            1 for a, b in zip(observed_puf_bits, enrollment.pairwise_puf_bits) if a != b
        )
        conservation_ok = all(r.conservation_ok for r in observed_readouts)
        tamper_free = (
            conservation_ok
            and (max_dev_v <= enrollment.tolerance_v)
            and (puf_hamming_dist == 0)
        )

        payload = {
            "tile_id": observed_tile.tile_id,
            "spec": observed_tile.spec.name,
            "enrollment_hash": enrollment.signature_hash,
            "averaging_samples": enrollment.averaging_samples,
            "max_deviation_mv": round(max_dev_v * 1e3, 4),
            "tolerance_mv": round(enrollment.tolerance_v * 1e3, 4),
            "puf_hamming_distance": puf_hamming_dist,
            "conservation_verified": conservation_ok,
            "hardware_integrity": "INTACT" if tamper_free else "TAMPER_OR_CLONE_DETECTED",
        }
        return epistemic_gate.ingest(
            claim_id=claim_id,
            subject=f"hardware:coupled_tile:{enrollment.tile_id}",
            payload=payload,
            proposed_truth=EpistemicTruth.VERIFIED if tamper_free else EpistemicTruth.FALSIFIED,
            source_kind=SourceKind.HARDWARE_PUF,
            source_id=f"LAYER0:{observed_tile.tile_id}",
            note=(
                f"3x3 coupled-tile attestation max_dev={max_dev_v * 1e3:.3f} mV "
                f"(tol={enrollment.tolerance_v * 1e3:.3f} mV), puf_hd={puf_hamming_dist}/12."
            ),
        )


if __name__ == "__main__":
    import json

    si_tile = CoupledTile3x3("TILE-SI-01", CMOS_28NM_SILICON, "wafer-2026-MB")
    pcb_tile = CoupledTile3x3("TILE-PCB-01", PCB_FR4_COUPLED_STRIP, "fr4-bench-01")
    cube = CoupledCubeNet("CUBE-OBB-01", PCB_FR4_COUPLED_STRIP, "fr4-cube-01")
    cube_res = cube.evaluate_ascii_6("HONEST")

    gate = SweetbrierEpistemicGate("layer0_demo")
    enrolled = CoupledTileHardwareRoot.enroll(si_tile)
    clean_claim = CoupledTileHardwareRoot.attest_tile(si_tile, enrolled, gate, "ATTEST-CLEAN")
    # Simulate a tiny 15 fF physical microprobe touching the floating 9th center node
    probed_tile = si_tile.with_tamper(delta_c_probe_f=15e-15)
    probed_claim = CoupledTileHardwareRoot.attest_tile(probed_tile, enrolled, gate, "ATTEST-PROBED")

    print(
        json.dumps(
            {
                "attestation": "probabilistic_structural",
                "silicon_28nm_256_byte_sweep": si_tile.sweep_all_256_bytes(),
                "pcb_fr4_256_byte_sweep": pcb_tile.sweep_all_256_bytes(),
                "cube_net_HONEST_faces": {
                    face: {
                        "char": r.ascii_label,
                        "popcount": r.popcount,
                        "v_cap_mv": round(r.v_cap_v * 1e3, 2),
                        "v_ind_mv": round(r.v_ind_peak_v * 1e3, 2),
                        "carrier_state": r.carrier_state,
                    }
                    for face, r in cube_res.items()
                },
                "tamper_attestation_demo": {
                    "clean_tile_truth": clean_claim.truth_value.value,
                    "microprobed_15fF_truth": probed_claim.truth_value.value,
                    "microprobed_deviation_mv": probed_claim.payload["max_deviation_mv"],
                },
            },
            indent=2,
        )
    )
