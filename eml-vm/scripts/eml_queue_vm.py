"""Polarity-Typed EML Bytecode VM for Bayesian Queue Capacity Bounds.

Replaces unsafe exec() in heuristic_discovery_loop.py with a statically verified,
3-opcode continuous-math VM (EML_POS, EML_SIGNED, MUL) that is schema- and
SHA-256-compatible with DreamLLM/eml_cobordism_vm_sandbox.html.
"""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Callable, Dict, List, Sequence, Tuple

import jax.numpy as jnp

OP_EML_POS = 0     # exp(u) + c^2       -> polarity: POS (R>0)
OP_EML_SIGNED = 1  # exp(u) - ln(v_pos) -> polarity: SIGNED (R)
OP_MUL = 2         # p * q              -> polarity: SIGNED (R)


class PolarityTypeError(ValueError):
    """Raised when candidate EML bytecode fails static polarity or DAG verification."""


def _js_num(x: float) -> int | float:
    v = float(x)
    if math.isfinite(v) and v == int(v) and abs(v) < 1e15:
        return int(v)
    return v


def canonical_digest(prog: Dict[str, Any]) -> str:
    """V8-compatible SHA-256 digest over {inputs, ops, readout}."""
    core = {
        "inputs": prog["inputs"],
        "ops": prog["ops"],
        "readout": prog["readout"],
    }
    raw = json.dumps(core, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def verify_eml_program(prog: Dict[str, Any]) -> Dict[str, Any]:
    """Static Polarity Type Gate (exact Python mirror of browser verifyProgram())."""
    errors: List[str] = []
    if not isinstance(prog, dict):
        return {"ok": False, "errors": ["Program must be a JSON object"], "polarities": [], "byte_length": 0}
    for req in ("inputs", "ops", "readout"):
        if req not in prog:
            return {"ok": False, "errors": [f"Missing required field '{req}'"], "polarities": [], "byte_length": 0}

    inputs = prog["inputs"]
    ops = prog["ops"]
    readout = prog["readout"]
    if not isinstance(inputs, list) or not isinstance(ops, list) or not isinstance(readout, dict):
        return {"ok": False, "errors": ["Malformed inputs/ops/readout types"], "polarities": [], "byte_length": 0}

    polarities: List[str] = []
    for i, inp in enumerate(inputs):
        pol = inp.get("polarity") if isinstance(inp, dict) else None
        if pol not in ("POS", "SIGNED"):
            errors.append(f"input[{i}]: invalid polarity {pol!r}")
            pol = "SIGNED"
        polarities.append(pol)

    edge_count = 0

    def check_lin(lin: Any, label: str, cur_slot: int, require_pos: bool) -> None:
        nonlocal edge_count
        if not isinstance(lin, dict) or not isinstance(lin.get("terms"), list):
            errors.append(f"{label}: missing linear form")
            return
        b = lin.get("b", 0.0)
        if not isinstance(b, (int, float)) or not math.isfinite(float(b)):
            errors.append(f"{label}: non-finite bias {b!r}")
            return
        edge_count += len(lin["terms"])
        any_pos_weight = False
        for t in lin["terms"]:
            idx = t.get("idx")
            w = t.get("w")
            if not isinstance(idx, int) or idx < 0 or idx >= cur_slot:
                errors.append(f"{label}: illegal register idx {idx!r} >= {cur_slot}")
                continue
            if not isinstance(w, (int, float)) or not math.isfinite(float(w)):
                errors.append(f"{label}: non-finite weight {w!r}")
                continue
            wf = float(w)
            if require_pos:
                if polarities[idx] != "POS":
                    errors.append(
                        f"POLARITY TYPE ERROR at {label}: reg r{idx} is {polarities[idx]}, expected POS (R>0) for ln()"
                    )
                if wf < 0.0:
                    errors.append(f"POLARITY TYPE ERROR at {label}: negative weight {wf} into ln() port")
                if wf > 0.0:
                    any_pos_weight = True
        if require_pos:
            bf = float(b)
            if bf < 0.0:
                errors.append(f"POLARITY TYPE ERROR at {label}: negative bias {bf} into ln() port")
            if not (bf > 0.0 or any_pos_weight):
                errors.append(f"POLARITY TYPE ERROR at {label}: degenerate ln(0) port")

    for k, inst in enumerate(ops):
        cur_slot = len(inputs) + k
        op = inst.get("op") if isinstance(inst, dict) else None
        if op == OP_EML_POS:
            check_lin(inst.get("u"), f"op[{k}](EML_POS.u)", cur_slot, False)
            c = inst.get("c", 0.0)
            if not isinstance(c, (int, float)) or not math.isfinite(float(c)):
                errors.append(f"op[{k}](EML_POS): non-finite c={c!r}")
            polarities.append("POS")
        elif op == OP_EML_SIGNED:
            check_lin(inst.get("u"), f"op[{k}](EML_SIGNED.u)", cur_slot, False)
            check_lin(inst.get("v"), f"op[{k}](EML_SIGNED.v)", cur_slot, True)
            polarities.append("SIGNED")
        elif op == OP_MUL:
            check_lin(inst.get("p"), f"op[{k}](MUL.p)", cur_slot, False)
            check_lin(inst.get("q"), f"op[{k}](MUL.q)", cur_slot, False)
            polarities.append("SIGNED")
        else:
            errors.append(f"op[{k}]: unknown opcode {op!r}")
            polarities.append("SIGNED")

    total_regs = len(inputs) + len(ops)
    check_lin(readout, "readout", total_regs, False)
    byte_length = len(ops) * 10 + edge_count * 9 + 8
    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "polarities": polarities,
        "byte_length": byte_length,
        "total_regs": total_regs,
    }


def eval_eml_program(prog: Dict[str, Any], input_values: Sequence[float]) -> float:
    """Evaluate a verified Polarity-Typed EML program in strict unclamped float64."""
    inputs = prog["inputs"]
    if len(input_values) != len(inputs):
        raise ValueError(f"Expected {len(inputs)} inputs, got {len(input_values)}")
    regs: List[float] = [0.0] * (len(inputs) + len(prog["ops"]))
    for i, (inp, val) in enumerate(zip(inputs, input_values)):
        vf = float(val)
        if inp["polarity"] == "POS" and not (vf > 0.0):
            raise ValueError(f"Input '{inp['name']}' declared POS (R>0), got {vf}")
        regs[i] = vf

    def eval_lin(lin: Dict[str, Any]) -> float:
        acc = float(lin["b"])
        for t in lin["terms"]:
            acc += float(t["w"]) * regs[t["idx"]]
        return acc

    for k, inst in enumerate(prog["ops"]):
        dst = len(inputs) + k
        op = inst["op"]
        if op == OP_EML_POS:
            u = eval_lin(inst["u"])
            c = float(inst["c"])
            regs[dst] = math.exp(u) + c * c
        elif op == OP_EML_SIGNED:
            u = eval_lin(inst["u"])
            v = eval_lin(inst["v"])
            if not (v > 0.0):
                raise RuntimeError(f"Unexpected domain violation v={v} at op[{k}]")
            regs[dst] = math.exp(u) - math.log(v)
        elif op == OP_MUL:
            regs[dst] = eval_lin(inst["p"]) * eval_lin(inst["q"])
        else:
            raise ValueError(f"Unknown opcode {op}")

    return eval_lin(prog["readout"])


def extract_rho_summary(rho_samples: Any) -> Tuple[float, float]:
    """Compute strictly positive posterior summary statistics (p95_rho, std_rho) from NUTS draws."""
    p95 = float(jnp.percentile(rho_samples, 95.0))
    std = float(jnp.std(rho_samples))
    return max(p95, 1e-12), max(std, 1e-12)


def compile_queue_bound_closure(
    prog: Dict[str, Any],
    threshold: float = 1.0,
) -> Callable[[Any], bool]:
    """Statically verify EML bytecode and return a safe zero-exec stability bound closure."""
    v = verify_eml_program(prog)
    if not v["ok"]:
        raise PolarityTypeError("; ".join(v["errors"]))
    if len(prog["inputs"]) != 2:
        raise PolarityTypeError(f"Queue bound expects 2 inputs (p95_rho, std_rho), got {len(prog['inputs'])}")

    def safe_bound(rho_samples: Any) -> bool:
        p95, std = extract_rho_summary(rho_samples)
        margin = eval_eml_program(prog, (p95, std))
        print(
            f"[EML-VM] p95_rho={p95:.4f}, std_rho={std:.4f} -> "
            f"effective_load={margin:.4f} (stable if < {threshold:.2f})"
        )
        return bool(margin < threshold)

    return safe_bound


def stamp_program(prog: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize whole-number floats for V8 JSON parity and attach SHA-256 receipt."""
    def norm_lin(lin: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "terms": [{"idx": int(t["idx"]), "w": _js_num(t["w"])} for t in lin["terms"]],
            "b": _js_num(lin["b"]),
        }

    norm_ops = []
    for inst in prog["ops"]:
        op = int(inst["op"])
        if op == OP_EML_POS:
            norm_ops.append({"op": op, "u": norm_lin(inst["u"]), "c": _js_num(inst["c"])})
        elif op == OP_EML_SIGNED:
            norm_ops.append({"op": op, "u": norm_lin(inst["u"]), "v": norm_lin(inst["v"])})
        elif op == OP_MUL:
            norm_ops.append({"op": op, "p": norm_lin(inst["p"]), "q": norm_lin(inst["q"])})
        else:
            norm_ops.append(inst)

    out = {
        "inputs": prog["inputs"],
        "ops": norm_ops,
        "readout": norm_lin(prog["readout"]),
        "meta": {**prog.get("meta", {}), "attestation": "probabilistic_structural"},
    }
    out["meta"]["sha256"] = canonical_digest(out)
    return out
