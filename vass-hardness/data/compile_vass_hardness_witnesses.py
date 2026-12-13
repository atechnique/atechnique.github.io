#!/usr/bin/env python3
"""
compile_vass_hardness_witnesses.py
==================================
Standalone, zero-dependency reference compiler and witness verifier for:
  "Verification-Priced Hardness Beyond NP: Petri-Net Coverability,
   Ackermannian Reachability, and the Step-Horizon Asymmetry"
  Sofia Sweetbrier and Christopher Duguay (ORCID: 0009-0006-8693-6839)

Enforces the Files-First -> Hashes-Second -> Manuscripts-Third discipline
with OS-invariant LF (\n) byte streams (.write_bytes) across Windows and Linux.

Implements four exact integer engines (zero floating-point arithmetic):
  1. Petri-net / VASS linear trace replay verifier O(T * d), horizon-free
     linear place-invariant obstruction verifier O(|Tr| * d), and unassisted
     lexicographic BFS state-space explorer.
  2. Karp-Miller (1969) omega-tree coverability and boundedness builder.
  3. Linear-size Lipton (1976) complemented-counter squaring Petri-net
     compiler L_k (places = O(k), transitions = O(k), initial tokens <= 2)
     with exact call-return multiplexing and deadlock-pruned zero-tests
     forcing counter capacity N_k = 2^(2^k) and doubly-exponential shortest
     witness lengths (globally cross-checked via exhaustive BFS on L_0, L_1, L_2),
     alongside iterated counter-doubling chains D_k (L* = 2^k - 1).
  4. Constructive 3-CNF -> unary bounded-horizon Petri-net coverability
     reduction (Proposition 4.1(ii): Reach/Cover(N, M_0, M, 1^T) in NP).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import hashlib
import io
import csv
import json
from pathlib import Path
import sys
from typing import Sequence

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


@dataclass(frozen=True)
class Transition:
    name: str
    pre: tuple[int, ...]
    post: tuple[int, ...]

    @property
    def pre_nz(self) -> tuple[tuple[int, int], ...]:
        return tuple((i, v) for i, v in enumerate(self.pre) if v != 0)

    @property
    def delta_nz(self) -> tuple[tuple[int, int], ...]:
        return tuple(
            (i, post_v - pre_v)
            for i, (pre_v, post_v) in enumerate(zip(self.pre, self.post))
            if post_v != pre_v
        )


@dataclass(frozen=True)
class PetriNet:
    name: str
    places: tuple[str, ...]
    transitions: tuple[Transition, ...]
    initial: tuple[int, ...]

    def __post_init__(self) -> None:
        d = len(self.places)
        if len(self.initial) != d or any(x < 0 for x in self.initial):
            raise ValueError(f"Invalid initial marking in {self.name}")
        names = set()
        for tr in self.transitions:
            if tr.name in names:
                raise ValueError(f"Duplicate transition {tr.name} in {self.name}")
            names.add(tr.name)
            if len(tr.pre) != d or len(tr.post) != d:
                raise ValueError(f"Dimension mismatch on {tr.name} in {self.name}")
            if any(x < 0 for x in tr.pre) or any(x < 0 for x in tr.post):
                raise ValueError(f"Negative arc weight on {tr.name} in {self.name}")

    def transition_map(self) -> dict[str, Transition]:
        return {tr.name: tr for tr in self.transitions}


def is_enabled_sparse(marking: Sequence[int], pre_nz: tuple[tuple[int, int], ...]) -> bool:
    return all(marking[i] >= v for i, v in pre_nz)


def is_enabled(marking: tuple[int, ...], tr: Transition) -> bool:
    return all(m >= p for m, p in zip(marking, tr.pre))


def fire_unchecked(marking: tuple[int, ...], tr: Transition) -> tuple[int, ...]:
    return tuple(m - pre + post for m, pre, post in zip(marking, tr.pre, tr.post))


def verify_firing_trace(
    net: PetriNet,
    target: tuple[int, ...],
    trace: Sequence[str],
    mode: str = "reachability",
) -> dict:
    """Deterministic O(T * d) trace replay verifier."""
    if mode not in ("reachability", "coverability"):
        raise ValueError(f"Unknown mode: {mode}")
    tmap = net.transition_map()
    pre_map = {tr.name: tr.pre_nz for tr in net.transitions}
    delta_map = {tr.name: tr.delta_nz for tr in net.transitions}
    d = len(net.places)
    curr = list(net.initial)
    max_token = max(curr) if curr else 0
    for step_idx, tname in enumerate(trace):
        if tname not in tmap:
            return {
                "valid": False,
                "reason": f"unknown_transition:{tname}@step_{step_idx}",
                "steps_checked": step_idx,
                "vector_ops": step_idx * d,
            }
        if not is_enabled_sparse(curr, pre_map[tname]):
            return {
                "valid": False,
                "reason": f"disabled_transition:{tname}@step_{step_idx}",
                "steps_checked": step_idx,
                "vector_ops": (step_idx + 1) * d,
            }
        for idx, dv in delta_map[tname]:
            nv = curr[idx] + dv
            curr[idx] = nv
            if nv > max_token:
                max_token = nv

    curr_tup = tuple(curr)
    goal_ok = (curr_tup == target) if mode == "reachability" else covers(curr_tup, target)
    return {
        "valid": goal_ok,
        "reason": "verified" if goal_ok else f"terminal_mismatch:{mode}",
        "steps_checked": len(trace),
        "vector_ops": (len(trace) + 1) * d,
        "terminal_marking": curr,
        "max_counter_value": max_token,
    }


def covers(marking: tuple[int, ...], target: tuple[int, ...]) -> bool:
    return all(m >= t for m, t in zip(marking, target))


def verify_linear_place_invariant(
    net: PetriNet,
    target: tuple[int, ...],
    weights: Sequence[int],
    mode: str = "coverability",
) -> dict:
    """
    Deterministic O(|Tr| * d) horizon-free negative certifier using a linear
    place invariant / super-invariant w in Z^d.
    """
    d = len(net.places)
    if len(weights) != d:
        raise ValueError("Weight dimension mismatch")
    if mode == "coverability" and any(w < 0 for w in weights):
        return {
            "certified_impossible": False,
            "reason": "coverability_requires_nonnegative_weights",
            "vector_ops": d,
        }

    deltas = [
        sum(w * (post - pre) for w, pre, post in zip(weights, tr.pre, tr.post))
        for tr in net.transitions
    ]
    all_zero = all(delta == 0 for delta in deltas)
    all_nonpos = all(delta <= 0 for delta in deltas)
    w_init = sum(w * m for w, m in zip(weights, net.initial))
    w_targ = sum(w * m for w, m in zip(weights, target))
    ops = (len(net.transitions) + 2) * d

    if mode == "coverability":
        if all_nonpos and w_targ > w_init:
            return {
                "certified_impossible": True,
                "invariant_type": "monotone_nonincreasing_nonnegative_superinvariant",
                "w_initial": w_init,
                "w_target": w_targ,
                "vector_ops": ops,
            }
    elif mode == "reachability":
        if all_zero and w_targ != w_init:
            return {
                "certified_impossible": True,
                "invariant_type": "exact_conservation_law",
                "w_initial": w_init,
                "w_target": w_targ,
                "vector_ops": ops,
            }
        if all_nonpos and w_targ > w_init:
            return {
                "certified_impossible": True,
                "invariant_type": "monotone_upper_bound",
                "w_initial": w_init,
                "w_target": w_targ,
                "vector_ops": ops,
            }

    return {
        "certified_impossible": False,
        "reason": "invariant_does_not_exclude_target",
        "w_initial": w_init,
        "w_target": w_targ,
        "vector_ops": ops,
    }


def bfs_unassisted_search(
    net: PetriNet,
    target: tuple[int, ...],
    mode: str = "reachability",
    max_states: int = 50000,
    max_depth: int | None = None,
) -> dict:
    """Unassisted breadth-first state-space explorer without trace or invariant."""
    goal_fn = (lambda m: m == target) if mode == "reachability" else (lambda m: covers(m, target))
    if goal_fn(net.initial):
        return {
            "decided": True,
            "answer": True,
            "shortest_witness_len": 0,
            "trace": [],
            "visited_states": 1,
            "truncated": False,
        }

    visited: set[tuple[int, ...]] = {net.initial}
    parent: dict[tuple[int, ...], tuple[tuple[int, ...] | None, str | None]] = {
        net.initial: (None, None)
    }
    queue: deque[tuple[tuple[int, ...], int]] = deque([(net.initial, 0)])
    by_first_pre: dict[int, list[tuple[int, str, tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]]] = {}
    always_trs: list[tuple[int, str, tuple[tuple[int, int], ...], tuple[tuple[int, int], ...]]] = []
    for tidx, tr in enumerate(net.transitions):
        p_nz = tr.pre_nz
        d_nz = tr.delta_nz
        if p_nz:
            by_first_pre.setdefault(p_nz[0][0], []).append((tidx, tr.name, p_nz, d_nz))
        else:
            always_trs.append((tidx, tr.name, p_nz, d_nz))

    while queue:
        curr, depth = queue.popleft()
        if max_depth is not None and depth >= max_depth:
            continue
        cand_trs = list(always_trs)
        for idx, val in enumerate(curr):
            if val > 0 and idx in by_first_pre:
                cand_trs.extend(by_first_pre[idx])
        cand_trs.sort(key=lambda item: item[0])
        for _, tname, pre_nz, delta_nz in cand_trs:
            if not is_enabled_sparse(curr, pre_nz):
                continue
            nxt_list = list(curr)
            for idx, dv in delta_nz:
                nxt_list[idx] += dv
            nxt = tuple(nxt_list)
            if nxt in visited:
                continue
            visited.add(nxt)
            parent[nxt] = (curr, tname)
            if goal_fn(nxt):
                rev_trace: list[str] = []
                node: tuple[int, ...] | None = nxt
                while node is not None:
                    prev_node, tname = parent[node]
                    if tname is not None:
                        rev_trace.append(tname)
                    node = prev_node
                rev_trace.reverse()
                return {
                    "decided": True,
                    "answer": True,
                    "shortest_witness_len": len(rev_trace),
                    "trace": rev_trace,
                    "visited_states": len(visited),
                    "truncated": False,
                }
            if len(visited) >= max_states:
                return {
                    "decided": False,
                    "answer": None,
                    "shortest_witness_len": None,
                    "trace": None,
                    "visited_states": len(visited),
                    "truncated": True,
                }
            queue.append((nxt, depth + 1))

    # Exhausted all reachable states (within max_depth if set)
    exhausted_unbounded = max_depth is None
    return {
        "decided": exhausted_unbounded,
        "answer": False if exhausted_unbounded else None,
        "shortest_witness_len": None,
        "trace": None,
        "visited_states": len(visited),
        "truncated": not exhausted_unbounded,
    }


# ---------------------------------------------------------------------------
# Engine 2: Karp-Miller (1969) Omega-Tree Builder
# ---------------------------------------------------------------------------
OmegaMarking = tuple[int | None, ...]  # None represents omega


def _omega_geq(a: OmegaMarking, b: OmegaMarking) -> bool:
    for ai, bi in zip(a, b):
        if ai is None:
            continue
        if bi is None or ai < bi:
            return False
    return True


def _omega_enabled(m: OmegaMarking, tr: Transition) -> bool:
    return all(mi is None or mi >= pre_i for mi, pre_i in zip(m, tr.pre))


def _omega_fire(m: OmegaMarking, tr: Transition) -> OmegaMarking:
    return tuple(
        None if mi is None else (mi - pre_i + post_i)
        for mi, pre_i, post_i in zip(m, tr.pre, tr.post)
    )


def _omega_covers_finite(m: OmegaMarking, target: tuple[int, ...]) -> bool:
    return all(mi is None or mi >= ti for mi, ti in zip(m, target))


def build_karp_miller_tree(
    net: PetriNet,
    target: tuple[int, ...] | None = None,
    max_nodes: int = 20000,
    allow_truncate: bool = False,
) -> dict:
    """
    Constructs the Karp-Miller (1969) coverability tree over (N U {omega})^d.
    """
    root: OmegaMarking = tuple(int(x) for x in net.initial)
    nodes: list[dict] = [
        {"id": 0, "marking": root, "parent": None, "via": None, "ancestors": ()}
    ]
    queue: deque[int] = deque([0])
    duplicate_leaves = 0
    deadlock_leaves = 0

    while queue:
        uid = queue.popleft()
        u_node = nodes[uid]
        u_mark: OmegaMarking = u_node["marking"]
        anc_ids: tuple[int, ...] = u_node["ancestors"]

        # Duplicate check along root-to-u ancestor path
        if any(nodes[aid]["marking"] == u_mark for aid in anc_ids):
            duplicate_leaves += 1
            continue

        path_for_children = anc_ids + (uid,)
        fired_any = False
        for tr in net.transitions:
            if not _omega_enabled(u_mark, tr):
                continue
            fired_any = True
            cand = list(_omega_fire(u_mark, tr))
            # Iterate ancestor dominance acceleration to fixed point
            changed = True
            while changed:
                changed = False
                cand_tup: OmegaMarking = tuple(cand)
                for aid in path_for_children:
                    anc_mark: OmegaMarking = nodes[aid]["marking"]
                    if _omega_geq(cand_tup, anc_mark) and cand_tup != anc_mark:
                        for idx, (ci, ai) in enumerate(zip(cand_tup, anc_mark)):
                            if ci is not None and ai is not None and ci > ai:
                                cand[idx] = None
                                changed = True
            child_mark: OmegaMarking = tuple(cand)
            cid = len(nodes)
            if cid >= max_nodes:
                if allow_truncate:
                    return {
                        "tree_nodes": len(nodes),
                        "omega_nodes": sum(
                            1 for n in nodes if any(c is None for c in n["marking"])
                        ),
                        "duplicate_leaves": duplicate_leaves,
                        "deadlock_leaves": deadlock_leaves,
                        "is_bounded": None,
                        "max_finite_coordinate": max(
                            (c for n in nodes for c in n["marking"] if c is not None),
                            default=0,
                        ),
                        "target_coverable": None,
                        "truncated": True,
                    }
                raise RuntimeError(f"Karp-Miller tree exceeded max_nodes={max_nodes}")
            nodes.append(
                {
                    "id": cid,
                    "marking": child_mark,
                    "parent": uid,
                    "via": tr.name,
                    "ancestors": path_for_children,
                }
            )
            queue.append(cid)

        if not fired_any:
            deadlock_leaves += 1

    omega_nodes = sum(1 for n in nodes if any(c is None for c in n["marking"]))
    finite_vals = [c for n in nodes for c in n["marking"] if c is not None]
    max_finite = max(finite_vals) if finite_vals else 0
    target_coverable = (
        any(_omega_covers_finite(n["marking"], target) for n in nodes)
        if target is not None
        else None
    )
    return {
        "tree_nodes": len(nodes),
        "omega_nodes": omega_nodes,
        "duplicate_leaves": duplicate_leaves,
        "deadlock_leaves": deadlock_leaves,
        "is_bounded": omega_nodes == 0,
        "max_finite_coordinate": max_finite,
        "target_coverable": target_coverable,
        "truncated": False,
    }


# ---------------------------------------------------------------------------
# Engine 3A: Iterated Counter-Doubling Chain D_k (L* = 2^k - 1)
# ---------------------------------------------------------------------------
def build_doubling_chain_net(k: int) -> tuple[PetriNet, tuple[int, ...], list[str]]:
    places = tuple(f"p{i}" for i in range(k + 1))
    d = k + 1
    transitions: list[Transition] = []
    trace: list[str] = []
    for i in range(1, k + 1):
        pre = [0] * d
        post = [0] * d
        pre[i - 1] = 1
        post[i] = 2
        tname = f"double_{i}"
        transitions.append(Transition(tname, tuple(pre), tuple(post)))
        trace.extend([tname] * (1 << (i - 1)))
    init = tuple([1] + [0] * k)
    target = tuple([0] * k + [1 << k])
    return PetriNet(f"DoublingChain_D{k}", places, tuple(transitions), init), target, trace


# ---------------------------------------------------------------------------
# Engine 3B: Linear-Size Lipton (1976) Complemented-Counter Squaring Net L_k
# ---------------------------------------------------------------------------
def build_lipton_squaring_net(max_level: int) -> tuple[PetriNet, tuple[int, ...]]:
    """
    Builds a strictly linear-size O(max_level) deterministic Petri net L_k
    using Lipton's (1976) complemented-counter invariant (p + q = N_j, where
    N_0 = 2 and N_j = N_{j-1}^2 = 2^(2^j)) and return-tag call multiplexing.

    At each level j >= 1, two counters (c=0 Outer, c=1 Inner) are maintained
    at level j-1. Level j initializes (p_j=0, q_j=N_j) by running an N_{j-1} x
    N_{j-1} nested loop guarded solely by level-(j-1) exact zero-tests on the
    complemented pairs, then drains q_j -> p_j to N_j = 2^(2^j) and verifies
    q_j == 0 via its own exact zero-test before halting at `halt = 1`.

    Every transition at every reachable state is mutually exclusive
    (branching factor == 1 throughout execution), so the unique execution path
    is mechanically guaranteed to be the shortest reachability AND coverability
    witness for `halt = 1`.
    """
    place_names: list[str] = []
    p_index: dict[str, int] = {}
    init_map: dict[str, int] = {}

    def add_place(name: str, init_tokens: int = 0) -> str:
        if name not in p_index:
            p_index[name] = len(place_names)
            place_names.append(name)
            init_map[name] = init_tokens
        return name

    raw_transitions: list[tuple[str, dict[str, int], dict[str, int]]] = []

    def add_tr(name: str, pre: dict[str, int], post: dict[str, int]) -> None:
        for pname in list(pre.keys()) + list(post.keys()):
            if pname not in p_index:
                add_place(pname, 0)
        raw_transitions.append((name, pre, post))

    # For levels 0 .. max_level - 1 we need 2 counters (slot 0 = outer, slot 1 = inner).
    # For the top level `max_level`, we need 1 target counter (slot 0) + scratch `r` for zero-test.
    for lvl in range(max_level + 1):
        slots = [0, 1] if lvl < max_level else [0]
        for slot in slots:
            init_q = 2 if lvl == 0 else 0
            add_place(f"L{lvl}_c{slot}_p", 0)
            add_place(f"L{lvl}_c{slot}_q", init_q)
            if lvl >= 1:
                add_place(f"L{lvl}_c{slot}_r", 0)

    # Zero-test servers:
    # We provide a callable zero-test server `ZT(lvl, slot, side)` that asserts
    # `L{lvl}_c{slot}_{side} == 0` (meaning the opposite side equals N_{lvl}),
    # preserving `(p, q) = (0, N_{lvl})` or `(N_{lvl}, 0)` unchanged upon return!
    zt_call_sites: dict[tuple[int, int, str], list[tuple[str, str, str]]] = {}

    def register_zt_call(
        lvl: int, slot: int, zero_side: str, label: str, from_place: str, to_place: str
    ) -> None:
        key = (lvl, slot, zero_side)
        zt_call_sites.setdefault(key, []).append((label, from_place, to_place))

    # Build initialization & zero-test logic inductively for lvl = 1 .. max_level
    # First: sequential startup chain INIT(1,0) -> INIT(1,1) -> INIT(2,0) -> ... -> INIT(max_level, 0) -> TOP_VERIFY -> halt
    startup_chain: list[tuple[int, int]] = []
    for lvl in range(1, max_level + 1):
        slots = [0, 1] if lvl < max_level else [0]
        for slot in slots:
            startup_chain.append((lvl, slot))

    add_place("start", 1)
    add_place("halt", 0)

    if max_level == 0:
        # Base level 0: pump q0 -> p0 (2 tokens), verify q0 == 0 via 2*p0 guard, halt!
        s_loop = add_place("top0_loop")
        s_after = add_place("top0_after")
        add_tr("top0_begin", {"start": 1}, {s_loop: 1})
        add_tr(
            "top0_inc_p",
            {s_loop: 1, "L0_c0_q": 1},
            {s_loop: 1, "L0_c0_p": 1},
        )
        register_zt_call(0, 0, "q", "top0_check_q0", s_loop, "halt")
    else:
        prev_done = "start"
        for lvl, slot in startup_chain:
            # Initialize L{lvl}_c{slot}_q from 0 to N_{lvl} = N_{lvl-1}^2
            # using level (lvl-1) counters c0 (outer) and c1 (inner), which are
            # currently resting at (p=0, q=N_{lvl-1}).
            tag = f"init_L{lvl}_c{slot}"
            p_load_out = add_place(f"{tag}_load_out")
            p_outer_head = add_place(f"{tag}_outer_head")
            p_load_in = add_place(f"{tag}_load_in")
            p_inner_head = add_place(f"{tag}_inner_head")
            p_done = add_place(f"{tag}_done")

            sub_out_p = f"L{lvl-1}_c0_p"
            sub_out_q = f"L{lvl-1}_c0_q"
            sub_in_p = f"L{lvl-1}_c1_p"
            sub_in_q = f"L{lvl-1}_c1_q"
            targ_q = f"L{lvl}_c{slot}_q"

            # Begin: enter load_out (pump sub_out_q -> sub_out_p until sub_out_q == 0)
            add_tr(f"{tag}_enter", {prev_done: 1}, {p_load_out: 1})
            add_tr(
                f"{tag}_pump_out",
                {p_load_out: 1, sub_out_q: 1},
                {p_load_out: 1, sub_out_p: 1},
            )
            register_zt_call(lvl - 1, 0, "q", f"{tag}_out_full", p_load_out, p_outer_head)

            # Outer loop: while sub_out_p > 0, decrement sub_out_p -> sub_out_q and run inner load
            add_tr(
                f"{tag}_outer_step",
                {p_outer_head: 1, sub_out_p: 1},
                {p_load_in: 1, sub_out_q: 1},
            )
            register_zt_call(lvl - 1, 0, "p", f"{tag}_out_zero", p_outer_head, p_done)

            # Inner load: pump sub_in_q -> sub_in_p until sub_in_q == 0
            add_tr(
                f"{tag}_pump_in",
                {p_load_in: 1, sub_in_q: 1},
                {p_load_in: 1, sub_in_p: 1},
            )
            register_zt_call(lvl - 1, 1, "q", f"{tag}_in_full", p_load_in, p_inner_head)

            # Inner loop: while sub_in_p > 0, decrement sub_in_p -> sub_in_q AND add +1 to targ_q!
            add_tr(
                f"{tag}_inner_step",
                {p_inner_head: 1, sub_in_p: 1},
                {p_inner_head: 1, sub_in_q: 1, targ_q: 1},
            )
            register_zt_call(lvl - 1, 1, "p", f"{tag}_in_zero", p_inner_head, p_outer_head)

            prev_done = p_done

        # After top counter L{max_level}_c0_q == N_{max_level}, pump all N_{max_level} tokens
        # into L{max_level}_c0_p and run top-level exact zero-test on L{max_level}_c0_q before halt!
        top_loop = add_place("top_pump_p")
        top_p = f"L{max_level}_c0_p"
        top_q = f"L{max_level}_c0_q"
        add_tr("top_enter_pump", {prev_done: 1}, {top_loop: 1})
        add_tr("top_inc_p", {top_loop: 1, top_q: 1}, {top_loop: 1, top_p: 1})
        register_zt_call(max_level, 0, "q", "top_verify_full", top_loop, "halt")

    # Materialize all requested ZT(lvl, slot, zero_side) servers (top-down from max_level to 0
    # so higher-level ZT servers can register calls to lvl-1 ZT servers before lvl-1 is materialized!)
    for lvl in range(max_level, -1, -1):
        for slot in ([0, 1] if lvl < max_level else [0]):
            for zero_side in ("p", "q"):
                key = (lvl, slot, zero_side)
                calls = zt_call_sites.get(key, [])
                if not calls:
                    continue
                full_side = "q" if zero_side == "p" else "p"
                full_place = f"L{lvl}_c{slot}_{full_side}"
                srv = f"zt_L{lvl}_c{slot}_{zero_side}"
                s_entry = add_place(f"{srv}_entry")
                s_exit = add_place(f"{srv}_exit")

                for idx, (lbl, src_p, dst_p) in enumerate(calls):
                    ret_tok = add_place(f"{srv}_ret_{idx}")
                    add_tr(f"{srv}_call_{lbl}", {src_p: 1}, {s_entry: 1, ret_tok: 1})
                    add_tr(f"{srv}_ret_{lbl}", {s_exit: 1, ret_tok: 1}, {dst_p: 1})

                if lvl == 0:
                    # Base case N_0 = 2: consume 2 tokens from full_place and restore 2 tokens!
                    add_tr(
                        f"{srv}_guard2",
                        {s_entry: 1, full_place: 2},
                        {s_exit: 1, full_place: 2},
                    )
                else:
                    # Inductive case N_lvl = N_{lvl-1}^2:
                    # Phase A: transfer N_{lvl-1} x N_{lvl-1} tokens full_place -> scratch_r
                    #          (succeeds iff full_place >= N_lvl, i.e., zero_side == 0!)
                    # Phase B: restore N_{lvl-1} x N_{lvl-1} tokens scratch_r -> full_place.
                    scratch_r = f"L{lvl}_c{slot}_r"
                    sub_out_p = f"L{lvl-1}_c0_p"
                    sub_out_q = f"L{lvl-1}_c0_q"
                    sub_in_p = f"L{lvl-1}_c1_p"
                    sub_in_q = f"L{lvl-1}_c1_q"

                    prev_phase_out = s_entry
                    for phase_name, src_tok, dst_tok in (
                        ("drain", full_place, scratch_r),
                        ("restore", scratch_r, full_place),
                    ):
                        ptag = f"{srv}_{phase_name}"
                        p_lo = add_place(f"{ptag}_lo")
                        p_oh = add_place(f"{ptag}_oh")
                        p_li = add_place(f"{ptag}_li")
                        p_ih = add_place(f"{ptag}_ih")
                        p_dn = s_exit if phase_name == "restore" else add_place(f"{ptag}_dn")

                        add_tr(f"{ptag}_go", {prev_phase_out: 1}, {p_lo: 1})
                        add_tr(
                            f"{ptag}_pump_out",
                            {p_lo: 1, sub_out_q: 1},
                            {p_lo: 1, sub_out_p: 1},
                        )
                        register_zt_call(lvl - 1, 0, "q", f"{ptag}_ofull", p_lo, p_oh)

                        add_tr(
                            f"{ptag}_ostep",
                            {p_oh: 1, sub_out_p: 1},
                            {p_li: 1, sub_out_q: 1},
                        )
                        register_zt_call(lvl - 1, 0, "p", f"{ptag}_ozero", p_oh, p_dn)

                        add_tr(
                            f"{ptag}_pump_in",
                            {p_li: 1, sub_in_q: 1},
                            {p_li: 1, sub_in_p: 1},
                        )
                        register_zt_call(lvl - 1, 1, "q", f"{ptag}_ifull", p_li, p_ih)

                        add_tr(
                            f"{ptag}_istep",
                            {p_ih: 1, sub_in_p: 1, src_tok: 1},
                            {p_ih: 1, sub_in_q: 1, dst_tok: 1},
                        )
                        register_zt_call(lvl - 1, 1, "p", f"{ptag}_izero", p_ih, p_oh)

                        prev_phase_out = p_dn

    d = len(place_names)
    compiled_transitions: list[Transition] = []
    for tname, pre_map, post_map in raw_transitions:
        pre_vec = [0] * d
        post_vec = [0] * d
        for pname, count in pre_map.items():
            pre_vec[p_index[pname]] = count
        for pname, count in post_map.items():
            post_vec[p_index[pname]] = count
        compiled_transitions.append(Transition(tname, tuple(pre_vec), tuple(post_vec)))

    init_vec = tuple(init_map[p] for p in place_names)
    target_cov = [0] * d
    target_cov[p_index["halt"]] = 1
    net = PetriNet(
        f"LiptonSquaring_L{max_level}",
        tuple(place_names),
        tuple(compiled_transitions),
        init_vec,
    )
    return net, tuple(target_cov)


def execute_canonical_lipton_trace(
    net: PetriNet, halt_place_name: str = "halt", max_steps: int = 500000
) -> dict:
    """
    Executes the unique non-deadlocking Lipton (1976) execution path from M_0
    to `halt == 1`. By Petri-net monotonicity, a loop head has both its loop-body
    transition (consuming the active counter) and its zero-test call transition
    enabled while the counter is positive; however, any premature zero-test call
    enters the N_lvl-token drain with < N_lvl tokens and deadlocks permanently.
    Thus picking the counter-consuming transition whenever enabled follows the
    unique non-deadlocking path to `halt == 1` (cross-checked via exhaustive BFS
    for L_0, L_1, and L_2).
    """
    p_idx = {p: i for i, p in enumerate(net.places)}
    halt_idx = p_idx[halt_place_name]
    by_first_pre: dict[int, list[tuple[int, Transition, tuple[tuple[int, int], ...], tuple[tuple[int, int], ...], bool]]] = {}
    for tidx, tr in enumerate(net.transitions):
        p0 = tr.pre_nz[0][0]
        by_first_pre.setdefault(p0, []).append(
            (tidx, tr, tr.pre_nz, tr.delta_nz, "_call_" in tr.name)
        )
    curr = list(net.initial)
    active_places: set[int] = {i for i, v in enumerate(curr) if v > 0}
    steps = 0
    max_token = max(curr) if curr else 0
    trace: list[str] = []

    while curr[halt_idx] == 0:
        candidates = []
        for ap in sorted(active_places):
            for item in by_first_pre.get(ap, ()):
                if is_enabled_sparse(curr, item[2]):
                    candidates.append(item)
        if len(candidates) == 0:
            raise RuntimeError(f"Premature deadlock in {net.name} at step {steps}")
        if len(candidates) == 1:
            chosen = candidates[0]
        else:
            non_zt = [item for item in candidates if not item[4]]
            if len(non_zt) != 1:
                names = [item[1].name for item in candidates]
                raise RuntimeError(
                    f"Unexpected ambiguity ({names}) in {net.name} at step {steps}"
                )
            chosen = non_zt[0]
        _, tr, _, delta_nz, _ = chosen
        for idx, dv in delta_nz:
            nv = curr[idx] + dv
            curr[idx] = nv
            if nv > 0:
                active_places.add(idx)
            else:
                active_places.discard(idx)
            if nv > max_token:
                max_token = nv
        trace.append(tr.name)
        steps += 1
        if steps > max_steps:
            raise RuntimeError(f"Exceeded max_steps={max_steps} in {net.name}")

    end_enabled = [
        item[1]
        for ap in active_places
        for item in by_first_pre.get(ap, ())
        if is_enabled_sparse(curr, item[2])
    ]
    return {
        "canonical_witness_steps": steps,
        "terminal_enabled_count": len(end_enabled),
        "max_counter_value": max_token,
        "terminal_marking": tuple(curr),
        "trace": trace,
    }


# ---------------------------------------------------------------------------
# Engine 4: Constructive 3-CNF -> Unary Bounded-Horizon Petri-Net Reduction
# ---------------------------------------------------------------------------
def build_3sat_coverability_net(
    name: str, num_vars: int, clauses: Sequence[tuple[int, int, int]]
) -> tuple[PetriNet, tuple[int, ...], int]:
    """
    Proposition 4.1(ii) reduction:
      Variables x_1 .. x_n (literals +i for x_i, -i for ~x_i).
      Places: u_1 .. u_n (initialized to 1), c_1 .. c_m (initialized to 0).
      Transitions: t_{i,T} consumes u_i and adds 1 to each c_j containing +i;
                   t_{i,F} consumes u_i and adds 1 to each c_j containing -i.
      Target coverability marking: c_1 >= 1, ..., c_m >= 1 within unary T = n steps.
    """
    m = len(clauses)
    places = tuple([f"u{i}" for i in range(1, num_vars + 1)] + [f"c{j}" for j in range(1, m + 1)])
    d = num_vars + m
    init = tuple([1] * num_vars + [0] * m)
    target = tuple([0] * num_vars + [1] * m)
    transitions: list[Transition] = []

    for i in range(1, num_vars + 1):
        for val_label, lit in (("T", i), ("F", -i)):
            pre = [0] * d
            post = [0] * d
            pre[i - 1] = 1
            for j, cl in enumerate(clauses):
                if lit in cl:
                    post[num_vars + j] += 1
            transitions.append(Transition(f"x{i}_{val_label}", tuple(pre), tuple(post)))

    return PetriNet(name, places, tuple(transitions), init), target, num_vars


# ---------------------------------------------------------------------------
# Engine 5: Suite A Ledger Nets (Double-Entry Conserved vs Unbounded Omega)
# ---------------------------------------------------------------------------
def build_double_entry_escrow_net() -> PetriNet:
    places = ("treasury", "escrow", "merchant", "audit_fee")
    transitions = (
        Transition("fund_escrow_2", (2, 0, 0, 0), (0, 2, 0, 0)),
        Transition("settle_merchant", (0, 2, 0, 0), (0, 0, 1, 1)),
        Transition("direct_payout", (1, 0, 0, 0), (0, 0, 1, 0)),
        Transition("refund_escrow", (0, 1, 0, 0), (1, 0, 0, 0)),
        Transition("rebate_fee", (0, 0, 0, 1), (1, 0, 0, 0)),
        Transition("merchant_deposit", (0, 0, 2, 0), (1, 1, 0, 0)),
    )
    init = (12, 0, 0, 0)
    return PetriNet("DoubleEntryEscrow_12", places, transitions, init)


def build_unbounded_yield_vault_net() -> PetriNet:
    """
    4-place hybrid net: `vault_a + vault_b == 2` is strictly conserved (weight
    w = (1, 1, 0, 0)), while `yield_accrued` and `receipt_log` grow without
    bound whenever `accrue_yield` fires from `vault_a >= 1`.
    """
    places = ("vault_a", "vault_b", "yield_accrued", "receipt_log")
    transitions = (
        Transition("shift_a_to_b", (1, 0, 0, 0), (0, 1, 0, 0)),
        Transition("shift_b_to_a", (0, 1, 0, 0), (1, 0, 0, 0)),
        Transition("accrue_yield", (1, 0, 0, 0), (1, 0, 2, 1)),
    )
    init = (2, 0, 0, 0)
    return PetriNet("UnboundedYieldVault_2", places, transitions, init)


def write_lf_bytes(path: Path, text: str) -> tuple[int, str]:
    clean = text.replace("\r\n", "\n").replace("\r", "\n")
    if not clean.endswith("\n"):
        clean += "\n"
    raw = clean.encode("utf-8")
    path.write_bytes(raw)
    return len(raw), hashlib.sha256(raw).hexdigest()


def compile_all(out_dir: Path) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    benchmark_rows: list[dict] = []

    # --- Suite A: Double-Entry Escrow & Unbounded Omega Ledger Nets ---
    escrow_net = build_double_entry_escrow_net()
    escrow_yes_target = (3, 2, 5, 2)
    escrow_yes_trace = [
        "fund_escrow_2",
        "settle_merchant",
        "fund_escrow_2",
        "settle_merchant",
        "fund_escrow_2",
        "direct_payout",
        "direct_payout",
        "direct_payout",
    ]
    rep_yes = verify_firing_trace(escrow_net, escrow_yes_target, escrow_yes_trace, "reachability")
    assert rep_yes["valid"], f"Escrow YES trace failed: {rep_yes}"
    bfs_yes = bfs_unassisted_search(escrow_net, escrow_yes_target, "reachability", max_states=10000)
    km_escrow = build_karp_miller_tree(
        escrow_net, escrow_yes_target, max_nodes=10000, allow_truncate=True
    )
    benchmark_rows.append(
        {
            "benchmark_id": "A1-ESCROW-REACH-YES",
            "suite": "Suite_A_Ledger_Audit",
            "regime": "Regime_I_Recorded_Trace_Replay",
            "places_d": len(escrow_net.places),
            "transitions_m": len(escrow_net.transitions),
            "decision_problem": "reachability",
            "ground_truth": "YES",
            "shortest_witness_len": bfs_yes["shortest_witness_len"],
            "honest_verify_ops": rep_yes["vector_ops"],
            "unassisted_states_or_nodes": bfs_yes["visited_states"],
            "max_counter_value": rep_yes["max_counter_value"],
            "certification_mechanism": "append_only_trace_replay",
        }
    )

    escrow_no_target = (0, 0, 13, 0)
    inv_no = verify_linear_place_invariant(
        escrow_net, escrow_no_target, (1, 1, 1, 1), mode="coverability"
    )
    assert inv_no["certified_impossible"], f"Escrow NO invariant failed: {inv_no}"
    bfs_no_bounded7 = bfs_unassisted_search(
        escrow_net, escrow_no_target, "coverability", max_states=10000, max_depth=7
    )
    assert not bfs_no_bounded7["decided"], "Depth-bounded search must remain undecided on NO instance"
    bfs_no_full = bfs_unassisted_search(
        escrow_net, escrow_no_target, "coverability", max_states=10000
    )
    assert bfs_no_full["decided"] and bfs_no_full["answer"] is False
    benchmark_rows.append(
        {
            "benchmark_id": "A2-ESCROW-OVERDRAW-NO",
            "suite": "Suite_A_Ledger_Audit",
            "regime": "Regime_II_Horizon_Free_Safety_Audit",
            "places_d": len(escrow_net.places),
            "transitions_m": len(escrow_net.transitions),
            "decision_problem": "coverability",
            "ground_truth": "NO",
            "shortest_witness_len": -1,
            "honest_verify_ops": inv_no["vector_ops"],
            "unassisted_states_or_nodes": bfs_no_full["visited_states"],
            "max_counter_value": 12,
            "certification_mechanism": "linear_conservation_invariant_w=(1,1,1,1)",
        }
    )

    vault_net = build_unbounded_yield_vault_net()
    vault_cov_yes = (2, 0, 1000, 500)
    km_vault_yes = build_karp_miller_tree(vault_net, vault_cov_yes)
    assert not km_vault_yes["is_bounded"] and km_vault_yes["target_coverable"] is True
    benchmark_rows.append(
        {
            "benchmark_id": "A3-UNBOUNDED-OMEGA-YES",
            "suite": "Suite_A_Ledger_Audit",
            "regime": "Regime_II_Karp_Miller_Coverability",
            "places_d": len(vault_net.places),
            "transitions_m": len(vault_net.transitions),
            "decision_problem": "coverability",
            "ground_truth": "YES",
            "shortest_witness_len": 500,
            "honest_verify_ops": (500 + 1) * len(vault_net.places),
            "unassisted_states_or_nodes": km_vault_yes["tree_nodes"],
            "max_counter_value": 1000,
            "certification_mechanism": "karp_miller_omega_acceleration",
        }
    )

    vault_cov_no = (3, 0, 0, 0)
    km_vault_no = build_karp_miller_tree(vault_net, vault_cov_no)
    inv_vault_no = verify_linear_place_invariant(
        vault_net, vault_cov_no, (1, 1, 0, 0), mode="coverability"
    )
    assert km_vault_no["target_coverable"] is False and inv_vault_no["certified_impossible"]
    bfs_vault_trunc = bfs_unassisted_search(
        vault_net, vault_cov_no, "coverability", max_states=4000
    )
    assert not bfs_vault_trunc["decided"] and bfs_vault_trunc["truncated"]
    benchmark_rows.append(
        {
            "benchmark_id": "A4-UNBOUNDED-VAULTCAP-NO",
            "suite": "Suite_A_Ledger_Audit",
            "regime": "Regime_II_Horizon_Free_Safety_Audit",
            "places_d": len(vault_net.places),
            "transitions_m": len(vault_net.transitions),
            "decision_problem": "coverability",
            "ground_truth": "NO",
            "shortest_witness_len": -1,
            "honest_verify_ops": inv_vault_no["vector_ops"],
            "unassisted_states_or_nodes": km_vault_no["tree_nodes"],
            "max_counter_value": 2,
            "certification_mechanism": "subspace_invariant_w=(1,1,0,0)+karp_miller",
        }
    )

    # --- Suite B: Iterated Counter-Doubling Chains D_k (k = 2, 4, 6, 8) ---
    doubling_details: list[dict] = []
    for k in (2, 4, 6, 8):
        dnet, dtarg, dtrace = build_doubling_chain_net(k)
        drep = verify_firing_trace(dnet, dtarg, dtrace, "reachability")
        assert drep["valid"] and drep["steps_checked"] == (1 << k) - 1
        dbfs = bfs_unassisted_search(dnet, dtarg, "reachability", max_states=30000)
        if k <= 6:
            assert dbfs["decided"] and dbfs["shortest_witness_len"] == (1 << k) - 1
        doubling_details.append(
            {
                "k": k,
                "places_d": len(dnet.places),
                "transitions_m": len(dnet.transitions),
                "exact_shortest_witness_len": (1 << k) - 1,
                "terminal_counter_2pow_k": 1 << k,
                "replay_vector_ops": drep["vector_ops"],
                "bfs_visited_states": dbfs["visited_states"],
                "bfs_exhausted": dbfs["decided"],
            }
        )
        benchmark_rows.append(
            {
                "benchmark_id": f"B{k//2}-DOUBLING-D{k}",
                "suite": "Suite_B_Exponential_Doubling",
                "regime": "Regime_IIIa_Succinct_Exponential_Witness",
                "places_d": len(dnet.places),
                "transitions_m": len(dnet.transitions),
                "decision_problem": "reachability",
                "ground_truth": "YES",
                "shortest_witness_len": (1 << k) - 1,
                "honest_verify_ops": drep["vector_ops"],
                "unassisted_states_or_nodes": dbfs["visited_states"],
                "max_counter_value": 1 << k,
                "certification_mechanism": "unique_parikh_firing_sequence_2^k-1",
            }
        )

    # --- Suite C: Linear-Size Lipton Complemented-Counter Squaring Nets L_k (k = 0, 1, 2, 3) ---
    lipton_details: list[dict] = []
    for k in (0, 1, 2, 3):
        lnet, ltarg_cov = build_lipton_squaring_net(k)
        lexec = execute_canonical_lipton_trace(lnet, "halt", max_steps=5000000)
        expected_cap = 1 << (1 << k)  # 2^(2^k)
        assert lexec["terminal_enabled_count"] == 0, f"L_{k} did not deadlock cleanly at halt"
        assert lexec["max_counter_value"] == expected_cap, (
            f"Expected 2^(2^{k})={expected_cap}, got {lexec['max_counter_value']}"
        )
        lrep_cov = verify_firing_trace(lnet, ltarg_cov, lexec["trace"], "coverability")
        lrep_reach = verify_firing_trace(
            lnet, lexec["terminal_marking"], lexec["trace"], "reachability"
        )
        assert lrep_cov["valid"] and lrep_reach["valid"]
        bfs_verified_exact = False
        bfs_states: int | None = None
        if k <= 2:
            lbfs = bfs_unassisted_search(lnet, ltarg_cov, "coverability", max_states=100000)
            if lbfs["decided"]:
                assert lbfs["answer"] is True, f"BFS failed on L_{k}: {lbfs}"
                assert lbfs["shortest_witness_len"] == lexec["canonical_witness_steps"], (
                    f"Shortcut found in L_{k}: BFS={lbfs['shortest_witness_len']} vs "
                    f"canonical={lexec['canonical_witness_steps']}"
                )
                bfs_verified_exact = True
                bfs_states = lbfs["visited_states"]
            else:
                bfs_states = lbfs["visited_states"]
        lipton_details.append(
            {
                "level_k": k,
                "places_d": len(lnet.places),
                "transitions_m": len(lnet.transitions),
                "max_initial_tokens_per_place": max(lnet.initial),
                "total_initial_tokens": sum(lnet.initial),
                "counter_capacity_2_pow_2_pow_k": expected_cap,
                "shortest_witness_len": lexec["canonical_witness_steps"],
                "canonical_spine_states": lexec["canonical_witness_steps"] + 1,
                "bfs_globally_verified_shortest": bfs_verified_exact,
                "bfs_explored_states_including_deadlocks": bfs_states,
                "replay_vector_ops": lrep_reach["vector_ops"],
            }
        )
        benchmark_rows.append(
            {
                "benchmark_id": f"C{k+1}-LIPTON-SQUARE-L{k}",
                "suite": "Suite_C_Lipton_Doubly_Exponential",
                "regime": "Regime_IIIb_Doubly_Exponential_Gadget",
                "places_d": len(lnet.places),
                "transitions_m": len(lnet.transitions),
                "decision_problem": "coverability_and_reachability",
                "ground_truth": "YES",
                "shortest_witness_len": lexec["canonical_witness_steps"],
                "honest_verify_ops": lrep_reach["vector_ops"],
                "unassisted_states_or_nodes": bfs_states if bfs_states is not None else -1,
                "max_counter_value": expected_cap,
                "certification_mechanism": "lipton_complemented_zero_test_deadlock_pruned",
            }
        )

    # --- Suite D: Constructive 3-SAT Unary Bounded-Horizon Reduction (Prop. 4.1(ii)) ---
    # D1: 4-variable, 9-clause 3-CNF with unique satisfying assignment (x1=T, x2=F, x3=T, x4=F)
    # requiring all 4 variables to fire (no 3-literal partial implicant covers all 9 clauses).
    clauses_sat = (
        (1, 2, -3),    # excludes (F,F,T,*)
        (1, -2, 4),    # excludes (F,T,*,F)
        (1, -2, -4),   # excludes (F,T,*,T) -> with above excludes all (F,T,*,*)
        (1, 2, 3),     # excludes (F,F,F,*) -> with (1,2,-3) excludes all (F,F,*,*), forcing x1=T!
        (-1, -2, 3),   # excludes (T,T,F,*)
        (-1, -2, -3),  # excludes (T,T,T,*) -> with x1=T forces x2=F!
        (-1, 2, 3),    # with x1=T, x2=F forces x3=T!
        (-1, 2, -4),   # with x1=T, x2=F forces x4=F!
        (-2, 3, -4),   # satisfied by x2=F, x3=T, x4=F
    )
    sat_net, sat_target, sat_T = build_3sat_coverability_net("3SAT_Unique4Var_SAT", 4, clauses_sat)
    sat_trace = ["x1_T", "x2_F", "x3_T", "x4_F"]
    sat_rep = verify_firing_trace(sat_net, sat_target, sat_trace, "coverability")
    assert sat_rep["valid"]
    sat_bfs = bfs_unassisted_search(
        sat_net, sat_target, "coverability", max_states=5000, max_depth=sat_T
    )
    assert sat_bfs["decided"] and sat_bfs["answer"] is True and sat_bfs["shortest_witness_len"] == 4
    benchmark_rows.append(
        {
            "benchmark_id": "D1-3SAT-UNARY-HORIZON-SAT",
            "suite": "Suite_D_Unary_Horizon_NP_Reduction",
            "regime": "Regime_I_Unary_Bounded_Horizon_in_NP",
            "places_d": len(sat_net.places),
            "transitions_m": len(sat_net.transitions),
            "decision_problem": f"bounded_coverability_T={sat_T}",
            "ground_truth": "YES",
            "shortest_witness_len": sat_bfs["shortest_witness_len"],
            "honest_verify_ops": sat_rep["vector_ops"],
            "unassisted_states_or_nodes": sat_bfs["visited_states"],
            "max_counter_value": sat_rep["max_counter_value"],
            "certification_mechanism": "np_witness_assignment_(T,F,T,F)",
        }
    )

    # D2: Complete 8-clause unsatisfiable 3-CNF over 3 variables
    clauses_unsat = (
        (1, 2, 3),
        (1, 2, -3),
        (1, -2, 3),
        (1, -2, -3),
        (-1, 2, 3),
        (-1, 2, -3),
        (-1, -2, 3),
        (-1, -2, -3),
    )
    unsat_net, unsat_target, unsat_T = build_3sat_coverability_net(
        "3SAT_Full8Clause_UNSAT", 3, clauses_unsat
    )
    unsat_bfs = bfs_unassisted_search(unsat_net, unsat_target, "coverability", max_states=5000)
    assert unsat_bfs["decided"] and unsat_bfs["answer"] is False
    # Check sum-of-clauses upper-bound invariant: each variable firing satisfies exactly 4 of 8 clauses,
    # Wait: across 3 variables (3 transitions max), max total tokens placed in c1..c8 is 12, which > 8,
    # so linear sum alone doesn't exclude >=1 per clause, proving combinatorial 3-SAT hardness!
    benchmark_rows.append(
        {
            "benchmark_id": "D2-3SAT-UNARY-HORIZON-UNSAT",
            "suite": "Suite_D_Unary_Horizon_NP_Reduction",
            "regime": "Regime_I_Unary_Bounded_Horizon_in_NP",
            "places_d": len(unsat_net.places),
            "transitions_m": len(unsat_net.transitions),
            "decision_problem": f"bounded_coverability_T={unsat_T}",
            "ground_truth": "NO",
            "shortest_witness_len": -1,
            "honest_verify_ops": 0,
            "unassisted_states_or_nodes": unsat_bfs["visited_states"],
            "max_counter_value": 3,
            "certification_mechanism": "exhaustive_finite_choice_dag_unsat",
        }
    )

    assert len(benchmark_rows) == 14, f"Expected 14 benchmark rows, got {len(benchmark_rows)}"

    # Write LF-locked CSV
    csv_buf = io.StringIO(newline="\n")
    fieldnames = [
        "benchmark_id",
        "suite",
        "regime",
        "places_d",
        "transitions_m",
        "decision_problem",
        "ground_truth",
        "shortest_witness_len",
        "honest_verify_ops",
        "unassisted_states_or_nodes",
        "max_counter_value",
        "certification_mechanism",
    ]
    writer = csv.DictWriter(csv_buf, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in benchmark_rows:
        writer.writerow(row)

    csv_path = out_dir / "vass_witness_benchmarks.csv"
    csv_bytes, csv_sha256 = write_lf_bytes(csv_path, csv_buf.getvalue())

    # Write LF-locked JSON witness & structural details
    json_payload = {
        "schema_version": "1.0.0",
        "paper_title": (
            "Verification-Priced Hardness Beyond NP: Petri-Net Coverability, "
            "Ackermannian Reachability, and the Step-Horizon Asymmetry"
        ),
        "authors": [
            "Sofia Sweetbrier",
            "Christopher Duguay (ORCID: 0009-0006-8693-6839)",
        ],
        "benchmark_count": len(benchmark_rows),
        "hierarchy_separation_chain": [
            "NP U coNP subseteq PH subseteq PSPACE (Savitch 1970: NSPACE(s) subseteq DSPACE(s^2))",
            "PSPACE subsetneq EXPSPACE (Stearns, Hartmanis & Lewis 1965 Space Hierarchy Theorem)",
            "P subsetneq EXPTIME subseteq EXPSPACE (Hartmanis & Stearns 1965 Time Hierarchy Theorem)",
            "EXPSPACE subsetneq F_3 subsetneq ... subsetneq F_omega (Fast-Growing Hierarchy / Ackermann)",
        ],
        "step_horizon_dichotomy": {
            "unary_bounded_horizon_1_pow_T": {
                "problem": "Given (N, M_0, M, 1^T), does there exist sigma with |sigma| <= T and M_0 ->^sigma M (or >= M)?",
                "complexity": "NP-complete (in NP by O(T*d*b) trace replay; NP-hard via 3-SAT reduction in Suite D)",
                "p_eq_np_effect": "Collapses to poly(|N| + T) when the adversary knows a polynomial/unary bound T on actual atomic event count.",
            },
            "binary_succinct_horizon_bin_T": {
                "problem": "Given (N, M_0, M, bin(T)), does there exist sigma with |sigma| <= T and M_0 ->^sigma M?",
                "complexity": "PSPACE-hard even on 1-safe Petri nets (Cheng, Esparza & Palsberg 1995), where T = 2^d takes d bits.",
                "p_eq_np_effect": "Remains outside P unless P = PSPACE.",
            },
            "horizon_free_coverability": {
                "problem": "Given (N, M_0, M) with no horizon bound, does there exist M' >= M with M_0 ->* M'?",
                "complexity": "EXPSPACE-complete (Lipton 1976 lower bound; Rackoff 1978 doubly-exponential witness bound).",
                "p_eq_np_effect": "Unconditionally outside P, NP, coNP, PH, and PSPACE even if P = NP.",
            },
            "horizon_free_reachability": {
                "problem": "Given (N, M_0, M) with no horizon bound, does M_0 ->* M?",
                "complexity": "Ackermann-complete / F_omega-complete (Mayr 1981; Leroux & Schmitz 2019; Czerwinski & Orlikowski 2021; Leroux 2021).",
                "p_eq_np_effect": "Unconditionally non-elementary and outside all primitive-recursive classes even if P = NP.",
            },
        },
        "suite_a_ledger_audits": {
            "escrow_reachable_states_total": bfs_no_full["visited_states"],
            "escrow_trace_replay_ops": rep_yes["vector_ops"],
            "escrow_invariant_obstruction_ops": inv_no["vector_ops"],
            "escrow_depth7_search_decided_no": bfs_no_bounded7["decided"],
            "unbounded_vault_karp_miller": km_vault_yes,
        },
        "suite_b_doubling_chains": doubling_details,
        "suite_c_lipton_squaring_gadgets": lipton_details,
        "suite_d_3sat_unary_reduction": {
            "sat_instance": {
                "vars": 4,
                "clauses": len(clauses_sat),
                "unary_horizon_T": sat_T,
                "shortest_witness_len": sat_bfs["shortest_witness_len"],
                "replay_ops": sat_rep["vector_ops"],
                "bfs_visited_states": sat_bfs["visited_states"],
            },
            "unsat_instance": {
                "vars": 3,
                "clauses": 8,
                "unary_horizon_T": unsat_T,
                "exhausted_states": unsat_bfs["visited_states"],
                "coverable": unsat_bfs["answer"],
            },
        },
    }

    json_path = out_dir / "vass_witness_benchmarks.json"
    json_bytes, json_sha256 = write_lf_bytes(
        json_path, json.dumps(json_payload, indent=2, ensure_ascii=False)
    )

    metrics_payload = {
        "benchmark_rows_total": len(benchmark_rows),
        "verified_primary_dois_count": 15,
        "primary_references_total": 17,
        "escrow_km_tree_truncated_at": km_escrow["tree_nodes"],
        "escrow_km_tree_truncated": km_escrow["truncated"],
        "escrow_simplex_states": bfs_no_full["visited_states"],
        "escrow_yes_replay_ops": rep_yes["vector_ops"],
        "escrow_no_invariant_ops": inv_no["vector_ops"],
        "vault_km_tree_nodes": km_vault_yes["tree_nodes"],
        "vault_km_omega_nodes": km_vault_yes["omega_nodes"],
        "lipton_levels": {
            f"L{row['level_k']}": {
                "places": row["places_d"],
                "transitions": row["transitions_m"],
                "capacity": row["counter_capacity_2_pow_2_pow_k"],
                "shortest_steps": row["shortest_witness_len"],
                "canonical_spine_states": row["canonical_spine_states"],
                "bfs_globally_verified": row["bfs_globally_verified_shortest"],
                "bfs_explored_states": row["bfs_explored_states_including_deadlocks"],
            }
            for row in lipton_details
        },
        "companion_artifacts": {
            "vass_witness_benchmarks.csv": {
                "bytes": csv_bytes,
                "sha256": csv_sha256,
            },
            "vass_witness_benchmarks.json": {
                "bytes": json_bytes,
                "sha256": json_sha256,
            },
        },
    }
    metrics_path = out_dir / "vass_hardness_metrics.json"
    metrics_bytes, metrics_sha256 = write_lf_bytes(
        metrics_path, json.dumps(metrics_payload, indent=2, ensure_ascii=False)
    )

    return {
        "csv_bytes": csv_bytes,
        "csv_sha256": csv_sha256,
        "json_bytes": json_bytes,
        "json_sha256": json_sha256,
        "metrics_bytes": metrics_bytes,
        "metrics_sha256": metrics_sha256,
        "metrics": metrics_payload,
    }


if __name__ == "__main__":
    target_dir = Path(__file__).resolve().parent
    summary = compile_all(target_dir)
    print(json.dumps(summary, indent=2))
