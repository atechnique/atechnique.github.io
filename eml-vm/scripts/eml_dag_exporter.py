"""Exporter bridging Python Polarity-Typed Symbolic DAGs to the Browser EML Cobordism VM.

Provides:
  - export_dag_to_vm_json(model, ...): Dead-code-eliminated, exact 1-to-1 lowering of any
    TypedSymbolicDAG ({EXP, LN, MUL} or {EML_POS, EML_SIGNED, MUL}) to the 3-opcode
    Polarity-Typed EML VM JSON schema consumed by eml_cobordism_vm_sandbox.html.
  - CLI entrypoint: trains compact Polarity-Typed EML + Late-Pruning models on 1D 2PL IRT,
    1D Weibull survival, 2D Bayes 1PL log-posterior energy, and a 2D Bimodal IRT energy
    surface, writing ready-to-load JSON artifacts + PyTorch reference grids for cross-runtime
    Node.js equivalence testing.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch

OP_EML_POS = 0
OP_EML_SIGNED = 1
OP_MUL = 2


def _js_num(x: float) -> int | float:
    """Normalize whole-number floats so Python json.dumps matches V8 JSON.stringify."""
    v = float(x)
    if math.isfinite(v) and v == int(v) and abs(v) < 1e15:
        return int(v)
    return v


def canonical_program_digest(program: Dict[str, Any]) -> str:
    """SHA-256 over canonical compact JSON of {inputs, ops, readout}."""
    core = {
        "inputs": program["inputs"],
        "ops": program["ops"],
        "readout": program["readout"],
    }
    blob = json.dumps(core, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(blob).hexdigest()


@torch.no_grad()
def export_dag_to_vm_json(
    model: Any,
    title: str,
    bounds: Sequence[float],
    negate_output: bool = False,
    eps: float = 1e-8,
    extra_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Compile a trained TypedSymbolicDAG into Browser EML VM JSON with DCE & exact LN lowering."""
    if not getattr(model, "typed", False):
        raise ValueError("Refusing to export untyped DAG: enable typed=True for polarity safety.")

    inputs = [
        {"name": name, "polarity": "POS" if is_pos else "SIGNED"}
        for name, is_pos in zip(model.in_names, model.in_is_pos)
    ]

    d_in = model.d_in
    slot_map: Dict[int, int] = {i: i for i in range(d_in)}
    flipped_ln_slots: set[int] = set()
    ops: List[Dict[str, Any]] = []

    def lower_lin(w_row: torch.Tensor, b_val: float, is_pos_port: bool) -> Dict[str, Any]:
        terms: List[Dict[str, Any]] = []
        if is_pos_port:
            b_acc = float(b_val) ** 2
            for py_j in range(w_row.numel()):
                if py_j not in slot_map:
                    continue
                w_eff = float(w_row[py_j].item()) ** 2
                if w_eff > eps:
                    if py_j in flipped_ln_slots:
                        raise RuntimeError(f"Polarity invariant violated: LN slot {py_j} fed into POS port")
                    terms.append({"idx": slot_map[py_j], "w": _js_num(w_eff)})
            return {"terms": terms, "b": _js_num(b_acc)}

        b_acc = float(b_val)
        for py_j in range(w_row.numel()):
            if py_j not in slot_map:
                continue
            w_val = float(w_row[py_j].item())
            if abs(w_val) <= eps:
                continue
            if py_j in flipped_ln_slots:
                # py_val = ln(v) = 1 - EML_SIGNED(0, v) => w * py_val = (-w) * vm_val + w
                b_acc += w_val
                terms.append({"idx": slot_map[py_j], "w": _js_num(-w_val)})
            else:
                terms.append({"idx": slot_map[py_j], "w": _js_num(w_val)})
        return {"terms": terms, "b": _js_num(b_acc)}

    live_slots = sorted(model.active_node_set(eps))
    for py_slot in live_slots:
        node_idx = py_slot - d_in
        l_idx, op, rl, rr, _ = model.node_meta[node_idx]
        W = model.W_layers[l_idx]
        b = model.b_layers[l_idx]
        vm_slot = d_in + len(ops)

        if op == "EXP":
            ops.append({"op": OP_EML_POS, "u": lower_lin(W[rl], float(b[rl].item()), False), "c": 0})
        elif op == "EML_POS":
            ops.append({
                "op": OP_EML_POS,
                "u": lower_lin(W[rl], float(b[rl].item()), False),
                "c": _js_num(float(b[rr].item())),
            })
        elif op == "EML_SIGNED":
            ops.append({
                "op": OP_EML_SIGNED,
                "u": lower_lin(W[rl], float(b[rl].item()), False),
                "v": lower_lin(W[rr], float(b[rr].item()), True),
            })
        elif op == "LN":
            # Exact lowering: EML_SIGNED(0, v) = 1 - ln(v), compensated algebraically downstream
            ops.append({
                "op": OP_EML_SIGNED,
                "u": {"terms": [], "b": 0},
                "v": lower_lin(W[rl], float(b[rl].item()), True),
            })
            flipped_ln_slots.add(py_slot)
        elif op == "MUL":
            ops.append({
                "op": OP_MUL,
                "p": lower_lin(W[rl], float(b[rl].item()), False),
                "q": lower_lin(W[rr], float(b[rr].item()), False),
            })
        else:
            raise ValueError(f"Unsupported op during export: {op}")

        slot_map[py_slot] = vm_slot

    readout = lower_lin(model.w_out, float(model.b_out[0].item()), False)
    if negate_output:
        readout = {
            "terms": [{"idx": t["idx"], "w": _js_num(-float(t["w"]))} for t in readout["terms"]],
            "b": _js_num(-float(readout["b"])),
        }

    meta: Dict[str, Any] = {
        "title": title,
        "bounds": [_js_num(bounds[0]), _js_num(bounds[1])],
        "negated_for_energy": bool(negate_output),
        "formula_py": model.format_symbolic(eps),
        "attestation": "probabilistic_structural",
    }
    if extra_meta:
        meta.update(extra_meta)

    program: Dict[str, Any] = {
        "inputs": inputs,
        "ops": ops,
        "readout": readout,
        "meta": meta,
    }
    program["meta"]["sha256"] = canonical_program_digest(program)
    return program


def _fit_and_export_samples(out_dir: Path) -> None:
    """Train compact Polarity-Typed models and export verified JSON artifacts + PyTorch reference probes."""
    scratch_dir = Path(
        r"C:\Users\Vivian\.gemini\antigravity\brain\5eb33573-99a1-4ae8-8e4f-0c97fcb30edb\scratch"
    )
    if str(scratch_dir) not in sys.path:
        sys.path.insert(0, str(scratch_dir))
    import polarity_vs_late_pruning as pvl  # type: ignore

    out_dir.mkdir(parents=True, exist_ok=True)

    def fit_best_model(
        in_names: Sequence[str],
        in_pos: Sequence[bool],
        specs: Sequence[Sequence[str]],
        x_tr: torch.Tensor,
        y_tr: torch.Tensor,
        seeds: Sequence[int] = (0, 1, 2),
    ):
        best_bic = float("inf")
        best_model = None
        for seed in seeds:
            torch.manual_seed(seed)
            model = pvl.TypedSymbolicDAG(in_names, in_pos, specs, typed=True)
            n_pts = x_tr.shape[0]
            opt = torch.optim.Adam(model.parameters(), lr=0.045)
            sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=350, eta_min=2e-3)
            for _ in range(350):
                opt.zero_grad()
                model.apply_masks_()
                y_hat, dom_pen = model.forward_guarded(x_tr)
                loss = torch.mean((y_hat - y_tr) ** 2) + 10.0 * dom_pen
                if not torch.isfinite(loss):
                    break
                loss.backward()
                model.mask_grads_()
                torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                opt.step()
                model.apply_masks_()
                sched.step()
            pvl.lbfgs_polish(model, x_tr, y_tr, max_iter=30)

            def score() -> Tuple[float, float]:
                pred, ok, _ = model.forward_raw(x_tr)
                k, _ = model.active_param_count()
                if not ok:
                    return float("inf"), float("inf")
                mse = float(torch.mean((pred - y_tr) ** 2).item())
                return n_pts * math.log(max(mse, 1e-9)) + k * math.log(n_pts), mse

            cur_bic, _ = score()
            loc_best_bic = cur_bic
            loc_state = {k: v.clone() for k, v in model.state_dict().items()}
            loc_masks = {k: v.clone() for k, v in model.masks.items()}
            for _ in range(model.total_param_count()):
                coords = model.live_free_param_coords()
                if len(coords) <= 2:
                    break
                coords.sort(key=lambda c: c[2])
                p_name, idx_t, _ = coords[0]
                model.masks[p_name][idx_t] = 0.0
                model.apply_masks_()
                pvl.lbfgs_polish(model, x_tr, y_tr, max_iter=15)
                b_val, mse_val = score()
                if b_val < loc_best_bic:
                    loc_best_bic = b_val
                    loc_state = {k: v.clone() for k, v in model.state_dict().items()}
                    loc_masks = {k: v.clone() for k, v in model.masks.items()}
                if not math.isfinite(mse_val) or mse_val > 0.25:
                    break
            model.load_state_dict(loc_state)
            model.masks = loc_masks
            model.apply_masks_()
            if loc_best_bic < best_bic:
                best_bic = loc_best_bic
                best_model = model
        assert best_model is not None
        return best_model

    rng = np.random.default_rng(2026)
    manifest: List[Dict[str, Any]] = []

    # 1. 1D Noisy 2PL IRT (Typed-EML)
    th = np.linspace(-2.5, 2.5, 80)
    p_clean = 1.0 / (1.0 + np.exp(-1.65 * (th + 0.80)))
    p_noisy = rng.binomial(200, p_clean) / 200.0
    m_irt = fit_best_model(
        ["th"], [False], [["EML_POS"], ["EML_SIGNED", "EML_POS"], ["EML_POS"]],
        torch.tensor(th[:, None], dtype=torch.float64),
        torch.tensor(p_noisy, dtype=torch.float64),
        seeds=(0, 1, 2),
    )
    prog_irt = export_dag_to_vm_json(
        m_irt, title="Discovered 2PL IRT Curve (Python Typed-EML)", bounds=[-5.0, 5.0]
    )
    probes_1d = np.array([[-4.2], [-1.3], [0.0], [1.1], [3.8]])
    y_ref_irt, ok_irt, _ = m_irt.forward_raw(torch.tensor(probes_1d, dtype=torch.float64))
    assert ok_irt
    p1 = out_dir / "irt_2pl_typed_eml.json"
    p1.write_text(json.dumps(prog_irt, indent=2), encoding="utf-8")
    manifest.append({
        "file": str(p1),
        "negated": False,
        "probes": probes_1d.tolist(),
        "py_outputs": y_ref_irt.tolist(),
        "sha256": prog_irt["meta"]["sha256"],
    })
    print(f"Exported {p1.name}: ops={len(prog_irt['ops'])}, sha256={prog_irt['meta']['sha256'][:14]}...")

    # 2. 1D Weibull Survival (Typed {EXP, LN} — exercises exact LN -> EML_SIGNED lowering!)
    t_pts = np.linspace(0.2, 4.0, 80)
    s_clean = np.exp(-((t_pts / 2.4) ** 1.85))
    s_noisy = np.clip(s_clean + rng.normal(0.0, 0.005, size=t_pts.shape), 1e-4, 0.9999)
    m_weib = fit_best_model(
        ["t"], [True], [["EXP", "LN"], ["EXP", "LN"], ["EXP", "LN"]],
        torch.tensor(t_pts[:, None], dtype=torch.float64),
        torch.tensor(s_noisy, dtype=torch.float64),
        seeds=(0, 1, 2),
    )
    prog_weib = export_dag_to_vm_json(
        m_weib, title="Discovered Weibull Survival S(t) (Lowered {EXP,LN}->EML)", bounds=[0.05, 7.5]
    )
    probes_pos = np.array([[0.1], [0.8], [2.4], [4.5], [7.0]])
    y_ref_weib, ok_weib, _ = m_weib.forward_raw(torch.tensor(probes_pos, dtype=torch.float64))
    assert ok_weib
    p2 = out_dir / "weibull_survival_lowered_eml.json"
    p2.write_text(json.dumps(prog_weib, indent=2), encoding="utf-8")
    manifest.append({
        "file": str(p2),
        "negated": False,
        "probes": probes_pos.tolist(),
        "py_outputs": y_ref_weib.tolist(),
        "sha256": prog_weib["meta"]["sha256"],
    })
    print(f"Exported {p2.name}: ops={len(prog_weib['ops'])}, sha256={prog_weib['meta']['sha256'][:14]}...")

    # 3. 2D Discovered Double-Well Psychometric Energy Surface (for live 2D Morse Cobordism!)
    gx = np.linspace(-2.6, 2.6, 13)
    gy = np.linspace(-2.6, 2.6, 13)
    grid = np.array([[x, y] for x in gx for y in gy])
    # Ground-truth asymmetric double-well energy F(z1, z2) = -0.6*ln(e^(-0.8*((z1+1.3)^2+(z2+0.6)^2)) + e^(-0.8*((z1-1.3)^2+(z2-0.7)^2))) + 0.12*(z1^2+z2^2)
    e1 = np.exp(-1.1 * ((grid[:, 0] + 1.35) ** 2 + (grid[:, 1] + 0.55) ** 2))
    e2 = np.exp(-1.0 * ((grid[:, 0] - 1.35) ** 2 + (grid[:, 1] - 0.65) ** 2) + 0.2)
    f_dw = -0.65 * np.log(e1 + e2 + 1e-4) + 0.12 * (grid[:, 0] ** 2 + grid[:, 1] ** 2)
    m_dw = fit_best_model(
        ["z1", "z2"], [False, False], [["EML_POS", "MUL"], ["EML_SIGNED", "MUL"]],
        torch.tensor(grid, dtype=torch.float64),
        torch.tensor(f_dw, dtype=torch.float64),
        seeds=(0, 1),
    )
    prog_dw = export_dag_to_vm_json(
        m_dw, title="Discovered 2D Double-Well Cobordism Energy (Python Typed-EML)", bounds=[-3.5, 3.5]
    )
    probes_2d = np.array([[-1.4, -0.5], [0.0, 0.0], [1.4, 0.6], [-2.2, 1.5], [2.1, -1.8]])
    y_ref_dw, ok_dw, _ = m_dw.forward_raw(torch.tensor(probes_2d, dtype=torch.float64))
    assert ok_dw
    p3 = out_dir / "double_well_2d_typed_eml.json"
    p3.write_text(json.dumps(prog_dw, indent=2), encoding="utf-8")
    manifest.append({
        "file": str(p3),
        "negated": False,
        "probes": probes_2d.tolist(),
        "py_outputs": y_ref_dw.tolist(),
        "sha256": prog_dw["meta"]["sha256"],
    })
    print(f"Exported {p3.name}: ops={len(prog_dw['ops'])}, sha256={prog_dw['meta']['sha256'][:14]}...")

    # 4. 2D Bayes 1PL Negative Log-Posterior Energy (negate_output=True -> minimum = MAP!)
    th3 = np.linspace(-3.0, 3.0, 35)
    grid3 = np.array([[x, y] for y in (0.0, 1.0) for x in th3])
    z3 = grid3[:, 0] - 0.5
    lp3 = grid3[:, 1] * z3 - np.log1p(np.exp(z3)) - 0.5 * (grid3[:, 0] ** 2)
    m_lp = fit_best_model(
        ["th", "y"], [False, False], [["EXP", "LN", "MUL"], ["EXP", "LN", "MUL"]],
        torch.tensor(grid3, dtype=torch.float64),
        torch.tensor(lp3, dtype=torch.float64),
        seeds=(0, 1),
    )
    prog_lp = export_dag_to_vm_json(
        m_lp,
        title="Discovered Bayes 1PL Neg-Log-Posterior Energy (-log p, Lowered->EML)",
        bounds=[-3.8, 3.8],
        negate_output=True,
    )
    probes_lp = np.array([[-2.5, 0.0], [0.0, 0.0], [1.2, 1.0], [-1.0, 1.0], [2.8, 0.0]])
    y_ref_lp, ok_lp, _ = m_lp.forward_raw(torch.tensor(probes_lp, dtype=torch.float64))
    assert ok_lp
    p4 = out_dir / "bayes_1pl_neg_logpost_eml.json"
    p4.write_text(json.dumps(prog_lp, indent=2), encoding="utf-8")
    manifest.append({
        "file": str(p4),
        "negated": True,
        "probes": probes_lp.tolist(),
        "py_outputs": (-y_ref_lp).tolist(),
        "sha256": prog_lp["meta"]["sha256"],
    })
    print(f"Exported {p4.name}: ops={len(prog_lp['ops'])}, sha256={prog_lp['meta']['sha256'][:14]}...")

    (out_dir / "cross_check_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote cross-check manifest to {out_dir / 'cross_check_manifest.json'}")


if __name__ == "__main__":
    _fit_and_export_samples(Path(r"c:\Users\Vivian\Desktop\DreamLLM\eml_exported_dags"))
