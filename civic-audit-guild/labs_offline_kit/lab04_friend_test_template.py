#!/usr/bin/env python3
"""
Module 4 Lab: Train-the-Trainers — "The Friend Test" Micro-Lab & Self-Grader
============================================================================
Zero external dependencies (Python 3 standard library only).
License: GNU AGPLv3 | Attestation: probabilistic_structural

HOW YOU GRADUATE AS A TRAINER ("Each One Teach Five"):
You haven't truly learned a quantitative or computer science concept until you
can meet a friend where they are at, explain the idea in plain human words,
draw the flowchart/DAG, and prove your code doesn't lie under a Synthetic Null!

Copy `ExampleSolarColdRoomLesson` below to create your own localized 20-minute
micro-lab, then run `python labs_offline_kit/lab04_friend_test_template.py`
to verify that all 4 graduation gates pass offline.
"""
from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Callable, List

from lab02_synthetic_null_mc import two_sample_t_test


# Gatekeeper buzzwords that must NEVER appear in the opening plain-language story
_UNGLOSSED_JARGON = (
    "homoscedasticity",
    "gauss-markov",
    "eigenvalue",
    "asymptotic",
    "martingale",
    "isomorphism",
    "heteroskedastic",
)


@dataclass
class FriendTestMicroLab:
    """Structure every trainee fills out to create a reusable 20-minute community lesson."""

    title: str
    author_name: str
    plain_language_story: str
    ascii_flowchart_or_dag: str
    # Function(true_effect, seed) -> p_value on simulated data
    run_simulation_fn: Callable[[float, int], float]


@dataclass
class FriendTestAuditReport:
    passed_all_gates: bool
    gate1_warm_plain_language: bool
    gate2_flowchart_first: bool
    gate3_synthetic_null_honest: bool
    gate4_real_signal_detected: bool
    feedback_notes: List[str]


def evaluate_friend_test(lab: FriendTestMicroLab) -> FriendTestAuditReport:
    """
    Deterministically checks all 4 Train-the-Trainers graduation gates:
      Gate 1: Plain-language story >= 80 chars and free of unglossed gatekeeper jargon.
      Gate 2: Explicit ASCII flowchart or DAG ('->' or '-->') present before code.
      Gate 3: Under Synthetic Null (true_effect = 0.0), false positive rate across 100 runs <= 12%.
      Gate 4: Under strong true signal (true_effect = 1.0), detection power across 100 runs >= 80%.
    """
    notes: List[str] = []

    story_lower = lab.plain_language_story.strip().lower()
    jargon_hits = [w for w in _UNGLOSSED_JARGON if w in story_lower]
    gate1 = len(story_lower) >= 80 and len(jargon_hits) == 0
    if not gate1:
        notes.append(f"Gate 1 Retry: Keep opening story >= 80 chars and replace jargon: {jargon_hits}")

    diag = lab.ascii_flowchart_or_dag.strip()
    gate2 = len(diag) >= 30 and ("->" in diag or "-->" in diag)
    if not gate2:
        notes.append("Gate 2 Retry: Include an explicit flowchart or causal DAG using '->' arrows.")

    # Gate 3: Synthetic Null check (true_effect = 0.0)
    null_hits = sum(1 for i in range(100) if lab.run_simulation_fn(0.0, 1000 + i) < 0.05)
    null_fpr = null_hits / 100.0
    gate3 = null_fpr <= 0.12
    if not gate3:
        notes.append(f"Gate 3 Retry: Synthetic Null false positive rate is {null_fpr * 100:.0f}% (must be <= 12%).")

    # Gate 4: Real-signal power check (true_effect = 1.0)
    sig_hits = sum(1 for i in range(100) if lab.run_simulation_fn(1.0, 5000 + i) < 0.05)
    power = sig_hits / 100.0
    gate4 = power >= 0.80
    if not gate4:
        notes.append(f"Gate 4 Retry: True-signal power is {power * 100:.0f}% (must be >= 80% at d=1.0).")

    passed = gate1 and gate2 and gate3 and gate4
    if passed:
        notes.append(
            f"PASSED (probabilistic_structural): Null FPR = {null_fpr * 100:.0f}%, Power@d=1.0 = {power * 100:.0f}%."
        )

    return FriendTestAuditReport(
        passed_all_gates=passed,
        gate1_warm_plain_language=gate1,
        gate2_flowchart_first=gate2,
        gate3_synthetic_null_honest=gate3,
        gate4_real_signal_detected=gate4,
        feedback_notes=notes,
    )


# ---------------------------------------------------------------------------
# Reference Example Micro-Lab: Brikama Solar Cold-Storage Spoilage Audit
# ---------------------------------------------------------------------------
def _solar_cooler_sim(true_effect: float, seed: int) -> float:
    rng = random.Random(seed)
    # 30 crates in shaded solar cold-room vs 30 crates in unshaded room (controlling ambient temp)
    shaded = [10.0 + true_effect + rng.gauss(0.0, 1.0) for _ in range(30)]
    unshaded = [10.0 + rng.gauss(0.0, 1.0) for _ in range(30)]
    return two_sample_t_test(shaded, unshaded).p_two_sided


EXAMPLE_SOLAR_MICRO_LAB = FriendTestMicroLab(
    title="Does Roof Shade Save Battery Power in a Market Cold-Room?",
    author_name="Sample Gambian Peer-Instructor Cohort",
    plain_language_story=(
        "A women's vegetable cooperative wants to know whether weaving a palm-leaf shade "
        "canopy above their solar cold-storage roof actually keeps crates cooler by afternoon, "
        "or if daily weather swings are fooling them. Before spending cooperative savings, "
        "we compare 30 shaded days against 30 unshaded days—and test our script on zero-effect "
        "fake weather first so we know our code cannot invent fake savings."
    ),
    ascii_flowchart_or_dag=(
        "[Hot Afternoon Sun] -> [Cold-Room Temperature]\n"
        "[Roof Shade Canopy] -> [Cold-Room Temperature] -> [Freshness Hours Saved]"
    ),
    run_simulation_fn=_solar_cooler_sim,
)


def run_demo() -> None:
    print("=== Module 4 Demo: Train-the-Trainers 'Friend Test' Self-Grader ===")
    report = evaluate_friend_test(EXAMPLE_SOLAR_MICRO_LAB)
    print(f"Lesson Title : {EXAMPLE_SOLAR_MICRO_LAB.title}")
    print(f"Gate 1 (Warm Plain-Language Story) : {report.gate1_warm_plain_language}")
    print(f"Gate 2 (Flowchart / DAG First)     : {report.gate2_flowchart_first}")
    print(f"Gate 3 (Synthetic Null d=0 Honest) : {report.gate3_synthetic_null_honest}")
    print(f"Gate 4 (True Signal Power >= 80%)  : {report.gate4_real_signal_detected}")
    for note in report.feedback_notes:
        print(f"Result       : {note}")


if __name__ == "__main__":
    run_demo()
