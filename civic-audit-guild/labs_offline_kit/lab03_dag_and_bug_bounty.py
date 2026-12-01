#!/usr/bin/env python3
"""
Module 3 Lab: Data & Science Bug Bounties — Colliders, Bad Screening & Ledger Loops
===================================================================================
Zero external dependencies (Python 3 standard library only).
License: GNU AGPLv3 | Attestation: probabilistic_structural

PLAIN-LANGUAGE STORY (Meeting Learners Where They Are At):
Why do smart researchers and AI scripts reach the exact opposite of the truth
even when their arithmetic has zero typos? Because correlation tables cannot
see the direction of arrows!

In this Bug Bounty lab, you hunt down 3 real-world forensic bugs:

  BOUNTY #1: THE COLLIDER TRAP (X -> Admitted <- Y)
    In the general applicant pool, Coding Skill (X) and Family Connections (Y)
    are completely unrelated (r = 0). A program admits anyone with high Skill
    OR strong Connections. Inside the admitted cohort, Skill and Connections
    suddenly look NEGATIVELY correlated! Conditioning on a collider invents a
    fake relationship out of thin air.

  BOUNTY #2: SUPER-NORMAL CONTROL SCREENING
    Two groups have the exact same true health outcome (d_true = 0). However,
    researchers exclude anyone with everyday stress/hardship from the Control
    group while keeping stressed people in the Clinical group. Result: background
    hardship gets mislabeled as a "group signature"!

  BOUNTY #3: THE ZERO-BALANCE CIRCULAR LEDGER (A -> B -> C -> A)
    Coop_A sends D50,000 to Vendor_B, Vendor_B sends D50,000 to Shell_C, and
    Shell_C sends D50,000 right back to Coop_A. Every account's net balance
    change is D0! Net-balance checks miss it completely, while Topological Cycle
    Genus (beta_1 = |E| - |V| + c) catches `genus = 1` immediately.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
import statistics
from typing import Dict, List, Sequence, Set, Tuple

from lab02_synthetic_null_mc import two_sample_t_test


def pearson_r(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Pure-Python Pearson correlation coefficient."""
    if len(xs) != len(ys) or len(xs) < 2:
        raise ValueError("Inputs must have equal length >= 2.")
    mx = statistics.fmean(xs)
    my = statistics.fmean(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = math.sqrt(sum((x - mx) ** 2 for x in xs))
    den_y = math.sqrt(sum((y - my) ** 2 for y in ys))
    if den_x == 0.0 or den_y == 0.0:
        return 0.0
    return num / (den_x * den_y)


def cinelli_hazlett_rv(t_stat: float, df: float, q: float = 1.0) -> float:
    """
    Cinelli & Hazlett (2020, JRSS-B) Robustness Value RV_q:
    Computes the minimum share of residual variance (0.0 to 1.0) that an
    unobserved confounder would have to explain in BOTH treatment and outcome
    to reduce the estimated effect by fraction `q` (q=1.0 -> reduce all the way to 0).
    """
    if df <= 0 or q <= 0:
        raise ValueError("df and q must be positive.")
    f_q = q * (abs(t_stat) / math.sqrt(df))
    f2 = f_q * f_q
    rv = 0.5 * (math.sqrt(f2 * f2 + 4.0 * f2) - f2)
    return max(0.0, min(1.0, rv))


# ---------------------------------------------------------------------------
# BOUNTY #1: Collider Bias (X -> C <- Y)
# ---------------------------------------------------------------------------
def simulate_collider_bounty(n: int = 2000, seed: int = 42) -> Tuple[float, float]:
    """
    Returns (population_r, conditioned_on_collider_r).
    True causal graph: Skill (X) -> Admitted (C) <- Connections (Y), with X _|_ Y.
    """
    rng = random.Random(seed)
    xs = [rng.gauss(0.0, 1.0) for _ in range(n)]
    ys = [rng.gauss(0.0, 1.0) for _ in range(n)]
    # Admitted if X + Y > 0.8 (a classic collider!)
    admitted_pairs = [(x, y) for x, y in zip(xs, ys) if (x + y) > 0.8]
    pop_r = pearson_r(xs, ys)
    cond_r = pearson_r([p[0] for p in admitted_pairs], [p[1] for p in admitted_pairs])
    return pop_r, cond_r


# ---------------------------------------------------------------------------
# BOUNTY #2: Asymmetric "Super-Normal Control" Screening
# ---------------------------------------------------------------------------
@dataclass
class ScreeningAuditResult:
    asymmetric_flag: bool
    focal_stress_rate: float
    control_stress_rate: float
    biased_cohen_d: float
    biased_p_value: float
    symmetric_cohen_d: float


def audit_super_normal_controls(seed: int = 99) -> ScreeningAuditResult:
    """
    Demonstrates & detects Asymmetric Control Screening:
    True group difference is 0.0, background stress occurs in ~35% of people and
    shifts the score by -1.2 SD. Dropping stressed participants ONLY from Controls
    manufactures a huge fake effect unless the screening audit catches it!
    """
    rng = random.Random(seed)
    n_raw = 60

    focal_raw: List[Tuple[int, float]] = []
    ctrl_raw: List[Tuple[int, float]] = []
    for _ in range(n_raw):
        s_f = 1 if rng.random() < 0.35 else 0
        focal_raw.append((s_f, rng.gauss(0.0, 1.0) - 1.2 * s_f))

        s_c = 1 if rng.random() < 0.35 else 0
        ctrl_raw.append((s_c, rng.gauss(0.0, 1.0) - 1.2 * s_c))

    # BUGGY RESEARCHER PIPELINE: drops stressed==1 from controls ONLY!
    focal_kept = focal_raw
    ctrl_super_normal = [row for row in ctrl_raw if row[0] == 0]

    focal_stress_rate = sum(r[0] for r in focal_kept) / len(focal_kept)
    ctrl_stress_rate = sum(r[0] for r in ctrl_super_normal) / len(ctrl_super_normal)

    biased_test = two_sample_t_test(
        [r[1] for r in focal_kept],
        [r[1] for r in ctrl_super_normal],
    )
    symmetric_test = two_sample_t_test(
        [r[1] for r in focal_raw],
        [r[1] for r in ctrl_raw],
    )

    # Deterministic Audit Rule: flag if covariate exclusion rate differs by > 15 percentage points
    asymmetric_flag = abs(focal_stress_rate - ctrl_stress_rate) > 0.15

    return ScreeningAuditResult(
        asymmetric_flag=asymmetric_flag,
        focal_stress_rate=focal_stress_rate,
        control_stress_rate=ctrl_stress_rate,
        biased_cohen_d=biased_test.cohen_d,
        biased_p_value=biased_test.p_two_sided,
        symmetric_cohen_d=symmetric_test.cohen_d,
    )


# ---------------------------------------------------------------------------
# BOUNTY #3: Topological Ledger Cycle Genus (beta_1 = |E| - |V| + c)
# ---------------------------------------------------------------------------
@dataclass
class LedgerCycleAudit:
    net_balances: Dict[str, float]
    all_nets_zero: bool
    vertices: int
    edges: int
    connected_components: int
    cycle_genus_beta1: int
    wash_loop_detected: bool


def audit_ledger_cycles(transfers: Sequence[Tuple[str, str, float]]) -> LedgerCycleAudit:
    """
    Audits a list of (sender, receiver, amount) transactions.
    Computes both point-in-time net balance changes AND the topological first Betti
    number (cycle genus) beta_1 = |E| - |V| + c on active transfer edges.
    """
    nets: Dict[str, float] = {}
    undirected_adj: Dict[str, Set[str]] = {}
    active_edges = 0

    for sender, receiver, amount in transfers:
        if amount <= 0:
            continue
        active_edges += 1
        nets[sender] = nets.get(sender, 0.0) - amount
        nets[receiver] = nets.get(receiver, 0.0) + amount
        undirected_adj.setdefault(sender, set()).add(receiver)
        undirected_adj.setdefault(receiver, set()).add(sender)

    # Count connected components via BFS/DFS
    visited: Set[str] = set()
    components = 0
    for node in undirected_adj:
        if node not in visited:
            components += 1
            stack = [node]
            visited.add(node)
            while stack:
                cur = stack.pop()
                for nb in undirected_adj[cur]:
                    if nb not in visited:
                        visited.add(nb)
                        stack.append(nb)

    v_count = len(undirected_adj)
    beta_1 = active_edges - v_count + components
    all_zero = all(abs(val) < 1e-9 for val in nets.values())

    return LedgerCycleAudit(
        net_balances=nets,
        all_nets_zero=all_zero,
        vertices=v_count,
        edges=active_edges,
        connected_components=components,
        cycle_genus_beta1=beta_1,
        wash_loop_detected=(beta_1 > 0),
    )


def run_demo() -> None:
    print("=== Module 3 Demo: The 3-Bug Forensic Data & Ledger Bounty ===")

    pop_r, cond_r = simulate_collider_bounty()
    print(f"\n[Bounty #1 - Collider Bias] Full population r(Skill, Connections) = {pop_r:+.3f}")
    print(f"             Inside Admitted Cohort (Collider C=1): r = {cond_r:+.3f} (Spurious negative flip!)")

    scr = audit_super_normal_controls()
    print(f"\n[Bounty #2 - Super-Normal Controls] True d = 0.00 | Symmetric d = {scr.symmetric_cohen_d:+.2f}")
    print(f"             Biased d after dropping stressed controls only = {scr.biased_cohen_d:+.2f} (p = {scr.biased_p_value:.4f})")
    print(f"             Automated Screening Asymmetry Flag Triggered? {scr.asymmetric_flag}")

    wash_tx = [
        ("Coop_Brikama", "Vendor_Kanifing", 50_000.0),
        ("Vendor_Kanifing", "Affiliate_Banjul", 50_000.0),
        ("Affiliate_Banjul", "Coop_Brikama", 50_000.0),
    ]
    led = audit_ledger_cycles(wash_tx)
    print(f"\n[Bounty #3 - Circular Wash Ledger] Every account net balance == D0? {led.all_nets_zero}")
    print(f"             Topological Cycle Genus beta_1 = {led.cycle_genus_beta1} -> Wash Loop Caught? {led.wash_loop_detected}")

    rv = cinelli_hazlett_rv(t_stat=2.10, df=45.0)
    print(f"\n[Bonus - Cinelli-Hazlett OVB] For t = 2.10 (df = 45), Robustness Value RV_q=1 = {rv * 100:.1f}%")
    print("         (An unmeasured confounder explaining ~27% of residual variance wipes out the result.)")


if __name__ == "__main__":
    run_demo()
