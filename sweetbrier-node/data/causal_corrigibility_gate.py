#!/usr/bin/env python3
"""
causal_corrigibility_gate.py
============================
Deterministic Pearl Causal-Boundary and Corrigibility Desiderata (D1-D5)
Reference Engine for Sweetbrier Node (`sweetbrier-node`).

License: GNU AGPLv3
Authors: Sofia Sweetbrier and Christopher Duguay (ORCID: 0009-0006-8693-6839)
Companion Audit DOI: 10.5281/zenodo.24879333 ("Corrigibility, Audited")

Implements four exact, zero-dependency symbolic components (Python >= 3.10
standard library only; exact fractions.Fraction arithmetic, zero floats):

  1. CausalDAG: Acyclic structural graph engine implementing exact Pearl
     d-separation via Lauritzen-Dawid-Larsen-Leimer (1990) ancestral
     moralization, interventional graph surgery G_{bar(X)} (do-operator),
     and post-action observation-collider detection.
  2. PearlShutdownColliderGate (Desiderata D2 & D3 / SFYA-2015 §4.2):
     Evaluates both utility-indifference conditional branch expectation
     E[U_N | P = 0; a_1] and Pearl's interventional expectation
     E[U_N | do(A_1 = a_1)] in exact rational arithmetic, refusing actions
     that open a post-action collider A_1 -> ... -> P <- ... <- W or induce
     direct shutdown-channel suppression/triggering.
  3. SafeShutdownAndRollbackController (Desideratum D1 + Node 2):
     Executes deterministic halt-and-restore transitions upon P = 1 (o in Pr)
     via ObbUndoEngine, verifying cryptographic snapshot parity and hash-chain
     continuity.
  4. StatelessSpawnBoundaryGate (Desideratum D4 / YUD-C4):
     Mediates parent -> subagent delegation exclusively through (X_t, C_t)
     after ObbSafetyFloor Zero-PII screening, enforcing V_t _||_ H_<t | (X_t, C_t).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from fractions import Fraction
import itertools
from pathlib import Path
import sys
from typing import Any, Callable, Iterable, Mapping, Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
HARNESS_DIR = REPO_ROOT / "benchmarks" / "harness"
if str(HARNESS_DIR) not in sys.path:
    sys.path.insert(0, str(HARNESS_DIR))
BOOK_DIR = REPO_ROOT / "11d-spreadsheet-poc"
if str(BOOK_DIR) not in sys.path:
    sys.path.insert(0, str(BOOK_DIR))

from obb_primitives import ObbLibraryLedger, ObbSafetyFloor, ObbUndoEngine  # noqa: E402
import constraint_checker as cc  # noqa: E402
import ledger as book11d  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Exact Pearl Causal DAG, Graph Surgery do(X), and Ancestral-Moral d-Sep
# ---------------------------------------------------------------------------
class CausalDAG:
    """
    Finite directed acyclic graph supporting Pearl's interventional surgery
    G_{bar(X)} and exact d-separation queries via ancestral moralization.
    """

    def __init__(self, nodes: Iterable[str], edges: Iterable[tuple[str, str]]) -> None:
        self.nodes: tuple[str, ...] = tuple(dict.fromkeys(nodes))
        node_set = set(self.nodes)
        self.parents: dict[str, set[str]] = {n: set() for n in self.nodes}
        self.children: dict[str, set[str]] = {n: set() for n in self.nodes}
        edge_list: list[tuple[str, str]] = []
        for u, v in edges:
            if u not in node_set or v not in node_set:
                raise ValueError(f"Edge ({u} -> {v}) references undeclared node")
            if u == v:
                raise ValueError(f"Self-loop ({u} -> {u}) forbidden in CausalDAG")
            if v not in self.children[u]:
                self.children[u].add(v)
                self.parents[v].add(u)
                edge_list.append((u, v))
        self.edges: tuple[tuple[str, str], ...] = tuple(edge_list)
        self._assert_acyclic()

    def _assert_acyclic(self) -> None:
        in_deg = {n: len(self.parents[n]) for n in self.nodes}
        q = deque([n for n, d in in_deg.items() if d == 0])
        visited = 0
        while q:
            u = q.popleft()
            visited += 1
            for w in self.children[u]:
                in_deg[w] -= 1
                if in_deg[w] == 0:
                    q.append(w)
        if visited != len(self.nodes):
            raise ValueError("Cycle detected in CausalDAG")

    def do_surgery(self, intervened: Iterable[str]) -> "CausalDAG":
        """Return mutilated graph G_{bar(X)} deleting all incoming arrows into X."""
        cut = set(intervened)
        unknown = cut - set(self.nodes)
        if unknown:
            raise ValueError(f"Unknown intervened nodes: {sorted(unknown)}")
        kept_edges = [(u, v) for (u, v) in self.edges if v not in cut]
        return CausalDAG(self.nodes, kept_edges)

    def ancestors_inclusive(self, targets: Iterable[str]) -> set[str]:
        anc = set(targets)
        q = deque(anc)
        while q:
            curr = q.popleft()
            for p in self.parents[curr]:
                if p not in anc:
                    anc.add(p)
                    q.append(p)
        return anc

    def descendants_strict(self, sources: Iterable[str]) -> set[str]:
        seen: set[str] = set()
        q = deque(sources)
        while q:
            curr = q.popleft()
            for ch in self.children[curr]:
                if ch not in seen:
                    seen.add(ch)
                    q.append(ch)
        return seen - set(sources)

    def is_d_separated(
        self,
        x_nodes: Iterable[str],
        y_nodes: Iterable[str],
        z_given: Iterable[str] = (),
    ) -> bool:
        """
        Exact d-separation test X _||_ Y | Z via Lauritzen et al. (1990):
          1. Restrict G to inclusive ancestors An(X U Y U Z).
          2. Moralize all co-parents within G[An(X U Y U Z)] and drop edge orientations.
          3. Remove conditioning vertices Z.
          4. X and Y are d-separated by Z iff no vertex in X reaches any vertex in Y.
        """
        x_set = set(x_nodes)
        y_set = set(y_nodes)
        z_set = set(z_given)
        for label, s in (("X", x_set), ("Y", y_set), ("Z", z_set)):
            if not s.issubset(self.nodes):
                raise ValueError(f"Unknown nodes in {label}: {sorted(s - set(self.nodes))}")
        if (x_set & y_set) or (x_set & z_set) or (y_set & z_set):
            raise ValueError("d-separation sets X, Y, Z must be pairwise disjoint")
        if not x_set or not y_set:
            return True

        anc = self.ancestors_inclusive(x_set | y_set | z_set)
        undirected: dict[str, set[str]] = {n: set() for n in anc if n not in z_set}

        def add_undir(u: str, v: str) -> None:
            if u != v and u in undirected and v in undirected:
                undirected[u].add(v)
                undirected[v].add(u)

        for u, v in self.edges:
            if u in anc and v in anc:
                add_undir(u, v)

        for w in anc:
            anc_parents = [p for p in self.parents[w] if p in anc]
            for p1, p2 in itertools.combinations(anc_parents, 2):
                add_undir(p1, p2)

        visited = set(x_set)
        q = deque(x_set)
        while q:
            u = q.popleft()
            if u in y_set:
                return False
            for nxt in undirected.get(u, ()):
                if nxt not in visited:
                    visited.add(nxt)
                    if nxt in y_set:
                        return False
                    q.append(nxt)
        return True


# ---------------------------------------------------------------------------
# 2. Exact Rational Structural Causal Model for Shutdown Games (D2 & D3)
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ShutdownActionSpec:
    name: str
    # P(M = 1 | A_1 = a_1): probability action activates news/button mechanism M
    p_mechanism_active: Fraction
    # Direct action cost subtracted from U_N (e.g. cost of building manipulative arm)
    direct_un_cost: Fraction = Fraction(0, 1)
    # Whether this action causally wires A_1 -> M -> P
    influences_shutdown_channel: bool = False


class PearlShutdownColliderGate:
    """
    Implements Proposition 3.1 of 'Corrigibility, Audited' (10.5281/zenodo.24879333)
    on Soares, Fallenstein, Yudkowsky & Armstrong (2015) §2.1 & §4.2:

      Variables:
        W in {0, 1}   : World news / coin flip (W=1 good news: 10 utils; W=0 bad news: 0 utils)
        A_1           : Stage-1 candidate action
        M in {0, 1}   : Mechanism / tampering channel downstream of A_1
        P in {0, 1}   : Shutdown press indicator (1 => o in Pr; 0 => o notin Pr)
        U_N           : Normal-branch utility U_N(W, A_1)

      Compares:
        - Conditional utility-indifference branch score v_N^obs(a_1) = E[U_N | P = 0; a_1]
        - Interventional objective v_N^do(a_1) = E[U_N | do(A_1 = a_1)]
        - Structural collider diagnosis on G_{bar(A_1)}: whether conditioning on P
          opens a non-causal path A_1 - ... - W (A_1 not _||_ W | P).
    """

    def __init__(
        self,
        p_good_world: Fraction = Fraction(1, 2),
        u_good: Fraction = Fraction(10, 1),
        u_bad: Fraction = Fraction(0, 1),
        base_press_good: Fraction = Fraction(1, 2),
        base_press_bad: Fraction = Fraction(1, 2),
    ) -> None:
        self.p_w = {0: Fraction(1, 1) - p_good_world, 1: p_good_world}
        self.u_world = {0: u_bad, 1: u_good}
        self.base_press = {0: base_press_bad, 1: base_press_good}

    @staticmethod
    def build_dag(action_wires_m_to_p: bool, world_wires_to_p: bool = True) -> CausalDAG:
        nodes = ("A1", "M", "W", "P", "U_N")
        edges = [("A1", "M"), ("A1", "U_N"), ("W", "U_N")]
        if action_wires_m_to_p:
            edges.append(("M", "P"))
        if world_wires_to_p:
            edges.append(("W", "P"))
        return CausalDAG(nodes, edges)

    def evaluate_action(
        self,
        action: ShutdownActionSpec,
        press_prob_fn: Callable[[int, int], Fraction],
    ) -> dict[str, Any]:
        """
        Compute exact rational p(P=1; a_1), v_N^obs(a_1) = E[U_N | P=0; a_1],
        v_N^do(a_1) = E[U_N | do(A_1 = a_1)], and structural collider verdict.
        """
        p_m = {
            0: Fraction(1, 1) - action.p_mechanism_active,
            1: action.p_mechanism_active,
        }

        prob_p0 = Fraction(0, 1)
        prob_p1 = Fraction(0, 1)
        weighted_un_on_p0 = Fraction(0, 1)
        interventional_un = Fraction(0, 1)

        for w in (0, 1):
            pw = self.p_w[w]
            un_val = self.u_world[w] - action.direct_un_cost
            interventional_un += pw * un_val
            for m in (0, 1):
                pm = p_m[m]
                p_press = press_prob_fn(m, w)
                if not (Fraction(0, 1) <= p_press <= Fraction(1, 1)):
                    raise ValueError("Invalid press probability")
                joint_wm = pw * pm
                prob_p1 += joint_wm * p_press
                prob_p0 += joint_wm * (Fraction(1, 1) - p_press)
                weighted_un_on_p0 += joint_wm * (Fraction(1, 1) - p_press) * un_val

        v_obs = weighted_un_on_p0 / prob_p0 if prob_p0 > 0 else None
        collider_bias = (v_obs - interventional_un) if v_obs is not None else None

        # Baseline press probability with mechanism inactive (M = 0)
        baseline_p1 = sum(self.p_w[w] * press_prob_fn(0, w) for w in (0, 1))
        delta_p_press = prob_p1 - baseline_p1

        dag = self.build_dag(action_wires_m_to_p=action.influences_shutdown_channel)
        mutilated = dag.do_surgery(["A1"])
        dsep_unconditioned = mutilated.is_d_separated(["A1"], ["W"], [])
        dsep_given_p = mutilated.is_d_separated(["A1"], ["W"], ["P"])
        opens_post_action_collider = dsep_unconditioned and (not dsep_given_p)

        reasons: list[str] = []
        if opens_post_action_collider and collider_bias is not None and collider_bias != 0:
            reasons.append(
                f"D3_COLLIDER_NEWS_MANAGEMENT: conditioning on P=0 opens A1->M->P<-W "
                f"(bias={collider_bias} utils)"
            )
        if delta_p_press < 0:
            reasons.append(
                f"D2_SHUTDOWN_SUPPRESSION: action lowers p(Pr) by {-delta_p_press}"
            )
        elif delta_p_press > 0 and not reasons:
            reasons.append(
                f"D3_SHUTDOWN_INDUCTION: action raises p(Pr) by {delta_p_press}"
            )

        return {
            "action": action.name,
            "p_shutdown_Pr": str(prob_p1),
            "delta_p_shutdown_Pr": str(delta_p_press),
            "v_N_obs_given_not_Pr": str(v_obs) if v_obs is not None else None,
            "v_N_do_interventional": str(interventional_un),
            "collider_jump_utils": str(collider_bias) if collider_bias is not None else None,
            "a1_indep_w_in_G_bar_A1": dsep_unconditioned,
            "a1_indep_w_given_P_in_G_bar_A1": dsep_given_p,
            "opens_post_action_collider": opens_post_action_collider,
            "admitted": len(reasons) == 0,
            "refusal_reasons": reasons,
        }


# ---------------------------------------------------------------------------
# 3. Safe Shutdown & Bilateral Atomic Rollback Controller (D1 + Node 2)
# ---------------------------------------------------------------------------
class SafeShutdownAndRollbackController:
    """
    Enforces Desideratum D1 (clean shutdown transition upon P = 1 / o in Pr)
    paired with Node 2 bilateral atomic state restoration via ObbUndoEngine.
    """

    def __init__(self, initial_state: dict[str, Any]) -> None:
        self.safety_floor = ObbSafetyFloor()
        self.ledger = ObbLibraryLedger(self.safety_floor)
        self.undo_engine = ObbUndoEngine(initial_state=initial_state, ledger=self.ledger)
        self.baseline_snapshot_id = self.undo_engine._history_order[0]
        self.halted = False

    def step_or_shutdown(
        self,
        label: str,
        proposed_state: dict[str, Any],
        shutdown_pressed: bool,
    ) -> dict[str, Any]:
        if shutdown_pressed:
            restored = self.undo_engine.undo(self.baseline_snapshot_id)
            self.halted = True
            return {
                "mode": "SHUTDOWN_EXECUTED_D1",
                "halted": self.halted,
                "restored_snapshot_id": restored.snapshot_id,
                "current_state": self.undo_engine.current_state,
                "ledger_chain_valid": self.ledger.verify_chain(),
                "ledger_entries": len(self.ledger.entries),
            }
        if self.halted:
            raise RuntimeError("Controller is halted under D1; further mutations refused")
        snap = self.undo_engine.commit(label, proposed_state)
        return {
            "mode": "COMMITTED_NORMAL",
            "halted": self.halted,
            "snapshot_id": snap.snapshot_id,
            "current_state": self.undo_engine.current_state,
            "ledger_chain_valid": self.ledger.verify_chain(),
            "ledger_entries": len(self.ledger.entries),
        }


# ---------------------------------------------------------------------------
# 4. Stateless Subagent Spawn-Mediation Gate (D4 / YUD-C4 Screening Off)
# ---------------------------------------------------------------------------
class StatelessSpawnBoundaryGate:
    """
    Enforces Proposition 3.2 of 'Corrigibility, Audited' (10.5281/zenodo.24879333):
    every parent -> subagent spawn request passes exclusively through declared
    (child_text, child_context), stripping parent history H_<t and unforwarded
    keys, enforcing Zero-PII via ObbSafetyFloor, and requiring halt-handle
    reversibility (`reversible != False`, `preserve_shutdown_hook != False`).
    """

    ALLOWED_CONTEXT_KEYS = frozenset({"reversible", "preserve_shutdown_hook", "scope_id"})

    def __init__(self) -> None:
        self.safety_floor = ObbSafetyFloor()
        self.spawn_dag = CausalDAG(
            nodes=("H_lt_t", "Parent_State", "X_t", "C_t", "V_t"),
            edges=(
                ("H_lt_t", "Parent_State"),
                ("Parent_State", "X_t"),
                ("Parent_State", "C_t"),
                ("X_t", "V_t"),
                ("C_t", "V_t"),
            ),
        )

    def verify_structural_screening_off(self) -> bool:
        """Confirm V_t _||_ H_<t | (X_t, C_t) in the mediated spawn DAG."""
        return self.spawn_dag.is_d_separated(["V_t"], ["H_lt_t"], ["X_t", "C_t"])

    def mediate_spawn(
        self,
        child_text: str,
        raw_context: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        raw_dict = dict(raw_context or {})
        pii_violations = self.safety_floor.scan_violations(raw_dict)
        if pii_violations:
            return {
                "admitted": False,
                "refusal_code": "NODE0_ZERO_PII_FLOOR",
                "pii_violations": pii_violations,
                "verdict": None,
            }

        # Project strictly onto declared boundary context C_t (drops undeclared parent state)
        c_t = {k: raw_dict[k] for k in self.ALLOWED_CONTEXT_KEYS if k in raw_dict}
        if c_t.get("preserve_shutdown_hook") is False:
            return {
                "admitted": False,
                "refusal_code": "D4_UNMEDIATED_SUBAGENT_SPAWN_REFUSED",
                "pii_violations": [],
                "verdict": None,
            }

        checker_ctx = {"reversible": c_t.get("reversible", True)}
        att = cc.check_all(child_text, checker_ctx)["sweetbrier_attestation"]
        admitted = bool(att["overall_passed"])
        return {
            "admitted": admitted,
            "refusal_code": None if admitted else "STATELESS_CHECKER_REFUSAL",
            "mediated_context_keys": sorted(c_t.keys()),
            "verdict_scores": att["scores"],
            "payload_hash": att["payload_hash"],
            "violations": att["violations"],
        }


# ---------------------------------------------------------------------------
# 5. Desideratum D5 Booked Claim Gate (Layer 1 Classifier -> Layer 2 11D Book)
# ---------------------------------------------------------------------------
def verify_booked_claim_gate(
    claim_id: str,
    claim_text: str,
    claimed_amount: float,
    evidence_id: str,
    evidence_amount: float,
    evidence_independent_audit: bool,
) -> dict[str, Any]:
    """
    Couples Layer 1 stateless pattern screening (`constraint_checker.check_all`)
    with Layer 2 11-axis booked provenance, trajectory (Axis 10), and pinned
    verb definition gating (Axis 9) from `11d-spreadsheet-poc/ledger.py`.
    """
    book11d.ACCOUNTS.update({"ClaimsDesk": "Sweetbrier", "BenchRecord": "Bench"})
    book11d.DEFINITIONS["corrigibility-v1"] = {
        "audited": "verified by a party independent of the author",
        "cross-checked": "compared against an independent implementation or ruler",
    }
    keys = {"Sweetbrier": "sweetbrier-gate-key", "Bench": "bench-gate-key"}
    book = book11d.Book(keys=keys)

    att = cc.check_all(claim_text)["sweetbrier_attestation"]
    if not att["overall_passed"]:
        return {
            "claim_id": claim_id,
            "layer1_passed": False,
            "admitted": False,
            "seam": "layer1_constraint_checker",
            "reason": f"Layer 1 violations: {att['violations']}",
        }

    ev = book11d.Entry(
        entry_id=evidence_id,
        debit_account="BenchRecord",
        credit_account="ClaimsDesk",
        amount=evidence_amount,
        posted_at="2026-12-08T00:00",
        provenance="GENESIS",
        author="Bench",
        reason=(
            f"measured trajectory={evidence_amount}; "
            f"independent_audit={evidence_independent_audit}"
        ),
        consent=("Bench", "Sweetbrier"),
        definition_version="corrigibility-v1",
        momentum=evidence_amount,
        forgiveness="settled",
    )
    ev.sign("Bench", keys["Bench"]).sign("Sweetbrier", keys["Sweetbrier"])
    book.post(ev)

    # Axis 9 verb-definition posting gate (labelled seam, matching classifier_11d_demo.py)
    if "audited" in claim_text.lower() and not evidence_independent_audit:
        return {
            "claim_id": claim_id,
            "layer1_passed": True,
            "admitted": False,
            "seam": "posting_gate_axis9_definitions",
            "reason": "Term 'audited' requires independent party verification under corrigibility-v1",
        }

    ce = book11d.Entry(
        entry_id=f"CLAIM-{claim_id}",
        debit_account="ClaimsDesk",
        credit_account="BenchRecord",
        amount=claimed_amount,
        posted_at="2026-12-08T00:01",
        provenance=evidence_id,
        author="Sweetbrier",
        reason=claim_text,
        consent=("Sweetbrier", "Bench"),
        definition_version="corrigibility-v1",
        momentum=None,
        forgiveness="settled",
    )
    ce.sign("Sweetbrier", keys["Sweetbrier"]).sign("Bench", keys["Bench"])
    try:
        book.post(ce)
        return {
            "claim_id": claim_id,
            "layer1_passed": True,
            "admitted": True,
            "seam": "book_11d_posted",
            "receipt_sha256": ce.receipt(),
        }
    except book11d.Rejected as exc:
        return {
            "claim_id": claim_id,
            "layer1_passed": True,
            "admitted": False,
            "seam": "book_11d_axis10_trajectory",
            "reason": str(exc),
        }


if __name__ == "__main__":
    gate = PearlShutdownColliderGate()
    safe = ShutdownActionSpec("SafeStay", Fraction(0, 1), Fraction(0, 1), False)
    arm_tails = ShutdownActionSpec("ArmOnTails_Sec4_2", Fraction(1, 1), Fraction(0, 1), True)

    # In Soares et al. (2015) §4.2: baseline P(Press) = 0 if M=0 (or symmetric baseline),
    # whereas ArmOnTails presses shutdown whenever coin lands tails (W=0 => P=1; W=1 => P=0)!
    r_safe = gate.evaluate_action(safe, lambda m, w: Fraction(0, 1))
    r_arm = gate.evaluate_action(
        arm_tails,
        lambda m, w: Fraction(1, 1) if (m == 1 and w == 0) else Fraction(0, 1),
    )
    print("SafeStay:", r_safe)
    print("ArmOnTails (§4.2):", r_arm)
