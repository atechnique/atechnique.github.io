#!/usr/bin/env python3
"""
Module 2 Lab: Synthetic Nulls (d_true = 0), Type M/S Errors & Severe Testing
============================================================================
Zero external dependencies (Python 3 standard library only).
License: GNU AGPLv3 | Attestation: probabilistic_structural

PLAIN-LANGUAGE STORY (Meeting Learners Where They Are At):
Suppose someone tests a new study habit or fertilizer on 40 plots/students
(20 in Group A, 20 in Group B) and measures 25 different outcomes—test scores,
attendance, sleep, mood, speed, and so on. They ask an AI to "find what worked,"
and the AI excitedly reports:
  "Outcome #14 improved with p = 0.021 and a large effect size (d = 0.76)!"

Should you celebrate? Not yet!
Before trusting ANY analysis script on real data, a metascientist runs the
GOLDEN RULE:
  Feed the exact same script fake random numbers where you KNOW the true effect
  is ZERO (d_true = 0.00). If your script still "discovers" big effects 70% of
  the time, your pipeline is a false-discovery factory!

    [Generate Fake World: d_true = 0.00, n = 20 per group, K = 25 outcomes]
                                   |
          +------------------------+------------------------+
          |                                                 |
          v                                                 v
    [Naive AI Pipeline]                              [Severe Audit Pipeline]
    Pick any outcome with p < 0.05                   Holm-Bonferroni + Mayo Severity
    -> ~72% False Discovery Rate!                    -> ~4-5% False Discovery Rate
    -> Every "hit" exaggerates truth (|d| > 0.64)    -> Flags weak warrant on big claims
"""
from __future__ import annotations

from dataclasses import dataclass
import math
import random
import statistics
from typing import List, Sequence, Tuple


def normal_cdf(z: float) -> float:
    """Exact standard normal cumulative distribution function Phi(z)."""
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def student_t_cdf(t_val: float, df: float, steps: int = 200) -> float:
    """
    Accurate Student-t CDF P(T <= t_val) using composite Simpson quadrature
    on the symmetric integral from 0 to |t_val| (pure Python math stdlib).
    Accurate to < 1e-9 for df >= 2.
    """
    if df <= 0:
        raise ValueError("df must be positive")
    if t_val == 0.0:
        return 0.5
    if df > 2000:
        return normal_cdf(t_val)

    x = abs(t_val)
    # Transform u = atan(s / sqrt(df)) in [0, atan(x / sqrt(df))] so even huge |t| integrates smoothly!
    upper = math.atan(x / math.sqrt(df))
    if steps % 2 == 1:
        steps += 1
    h = upper / steps
    log_norm = (
        math.lgamma(0.5 * (df + 1.0))
        - 0.5 * math.log(math.pi)
        - math.lgamma(0.5 * df)
    )

    def integrand(u: float) -> float:
        # s = sqrt(df) * tan(u), ds = sqrt(df) * sec^2(u) du
        # (1 + s^2/df)^(-(df+1)/2) * ds = sqrt(df) * cos^(df-1)(u) du / sqrt(df) = cos^(df-1)(u)
        cos_u = math.cos(u)
        if cos_u <= 0.0:
            return 0.0
        return math.exp(log_norm + (df - 1.0) * math.log(cos_u))

    total = integrand(0.0) + integrand(upper)
    for i in range(1, steps):
        weight = 4.0 if (i % 2 == 1) else 2.0
        total += weight * integrand(i * h)

    area_from_zero = (h / 3.0) * total
    prob = 0.5 + area_from_zero if t_val > 0 else 0.5 - area_from_zero
    return max(0.0, min(1.0, prob))


@dataclass
class TwoSampleResult:
    cohen_d: float
    t_stat: float
    df: float
    p_two_sided: float
    se_diff: float
    mean_diff: float


def two_sample_t_test(group_treat: Sequence[float], group_ctrl: Sequence[float]) -> TwoSampleResult:
    """Pooled two-sample Student t-test + Cohen's d standardized effect size."""
    n1, n2 = len(group_treat), len(group_ctrl)
    if n1 < 2 or n2 < 2:
        raise ValueError("Each group needs at least 2 observations.")

    m1 = statistics.fmean(group_treat)
    m2 = statistics.fmean(group_ctrl)
    v1 = statistics.variance(group_treat, m1)
    v2 = statistics.variance(group_ctrl, m2)

    df = float(n1 + n2 - 2)
    pooled_var = ((n1 - 1) * v1 + (n2 - 1) * v2) / df
    pooled_sd = math.sqrt(max(pooled_var, 1e-15))
    se_diff = pooled_sd * math.sqrt(1.0 / n1 + 1.0 / n2)

    mean_diff = m1 - m2
    cohen_d = mean_diff / pooled_sd
    t_stat = mean_diff / se_diff
    p_two = 2.0 * (1.0 - student_t_cdf(abs(t_stat), df))
    return TwoSampleResult(
        cohen_d=cohen_d,
        t_stat=t_stat,
        df=df,
        p_two_sided=p_two,
        se_diff=se_diff,
        mean_diff=mean_diff,
    )


def holm_bonferroni_adjust(p_values: Sequence[float]) -> List[float]:
    """Step-down Holm-Bonferroni adjusted p-values controlling familywise error rate."""
    m = len(p_values)
    indexed = sorted(enumerate(p_values), key=lambda pair: pair[1])
    adjusted = [0.0] * m
    running_max = 0.0
    for rank, (orig_idx, p_val) in enumerate(indexed):
        adj = min(1.0, p_val * (m - rank))
        running_max = max(running_max, adj)
        adjusted[orig_idx] = running_max
    return adjusted


def mayo_post_data_severity(
    observed_diff: float,
    se_diff: float,
    df: float,
    claimed_min_diff: float,
) -> float:
    """
    Deborah Mayo's Post-Data Severity SEV(T, x; mu > claimed_min_diff):
    Evaluates how severely the observed result has probed the flaw mu <= claimed_min_diff.
      SEV = P(T <= t_obs | mu = claimed_min_diff) = 1 - P(T > (obs - claimed)/se)
          = student_t_cdf((observed_diff - claimed_min_diff) / se_diff, df)
    Wait: if observed_diff just barely crossed p < 0.05, its severity for claiming
    mu > observed_diff is ALWAYS only 0.50 (a coin flip!), exposing Fallacy of Rejection!
    """
    t_discrepancy = (observed_diff - claimed_min_diff) / se_diff
    return student_t_cdf(t_discrepancy, df)


@dataclass
class SyntheticNullReport:
    n_simulations: int
    n_per_group: int
    k_outcomes: int
    naive_false_discovery_rate: float
    holm_false_discovery_rate: float
    mean_exaggerated_abs_d_when_naive_sig: float
    heavy_tail_naive_fdr: float


def run_synthetic_null_audit(
    n_simulations: int = 600,
    n_per_group: int = 20,
    k_outcomes: int = 25,
    seed: int = 20261130,
) -> SyntheticNullReport:
    """
    Simulates `n_simulations` studies where the TRUE effect is strictly ZERO (d_true = 0.0)
    across `k_outcomes` variables and `n_per_group` participants per cell.
    """
    rng = random.Random(seed)
    naive_study_hits = 0
    holm_study_hits = 0
    winning_abs_d: List[float] = []
    heavy_tail_hits = 0

    for _ in range(n_simulations):
        p_vals: List[float] = []
        d_vals: List[float] = []
        for _k in range(k_outcomes):
            g1 = [rng.gauss(0.0, 1.0) for _ in range(n_per_group)]
            g2 = [rng.gauss(0.0, 1.0) for _ in range(n_per_group)]
            res = two_sample_t_test(g1, g2)
            p_vals.append(res.p_two_sided)
            d_vals.append(res.cohen_d)

        sig_indices = [i for i, p in enumerate(p_vals) if p < 0.05]
        if sig_indices:
            naive_study_hits += 1
            for idx in sig_indices:
                winning_abs_d.append(abs(d_vals[idx]))

        adj_p = holm_bonferroni_adjust(p_vals)
        if any(p < 0.05 for p in adj_p):
            holm_study_hits += 1

        # Also check heavy-tailed skewed data (lognormal wait times / incomes, still d_true = 0!)
        ht_sig = False
        for _k in range(k_outcomes):
            g1_ht = [math.exp(rng.gauss(0.0, 1.1)) for _ in range(n_per_group)]
            g2_ht = [math.exp(rng.gauss(0.0, 1.1)) for _ in range(n_per_group)]
            if two_sample_t_test(g1_ht, g2_ht).p_two_sided < 0.05:
                ht_sig = True
                break
        if ht_sig:
            heavy_tail_hits += 1

    mean_sig_d = statistics.fmean(winning_abs_d) if winning_abs_d else 0.0
    return SyntheticNullReport(
        n_simulations=n_simulations,
        n_per_group=n_per_group,
        k_outcomes=k_outcomes,
        naive_false_discovery_rate=naive_study_hits / n_simulations,
        holm_false_discovery_rate=holm_study_hits / n_simulations,
        mean_exaggerated_abs_d_when_naive_sig=mean_sig_d,
        heavy_tail_naive_fdr=heavy_tail_hits / n_simulations,
    )


def run_demo() -> None:
    print("=== Module 2 Demo: Synthetic Null (d_true = 0) & Mayo Severity Audit ===")
    rep = run_synthetic_null_audit(n_simulations=600, n_per_group=20, k_outcomes=25)
    print(f"Simulated {rep.n_simulations} null studies (TRUE d = 0.00, n = {rep.n_per_group}/group, K = {rep.k_outcomes} outcomes):")
    print(f"  1. Naive 'report any p < 0.05' False Discovery Rate : {rep.naive_false_discovery_rate * 100:.1f}% (Disaster!)")
    print(f"  2. Average |Cohen's d| among naive 'significant' hits: {rep.mean_exaggerated_abs_d_when_naive_sig:.2f} (Type M Significance Cliff!)")
    print(f"  3. Skewed / Heavy-Tail Naive False Discovery Rate    : {rep.heavy_tail_naive_fdr * 100:.1f}%")
    print(f"  4. Holm-Bonferroni Guarded False Discovery Rate      : {rep.holm_false_discovery_rate * 100:.1f}% (Controlled <= 5%)")

    # Show Mayo Severity on a borderline "p = 0.03" small-sample result (obs diff = 0.70, se = 0.31, df = 38)
    print("\nMayo Post-Data Severity Curve on a borderline 'p = 0.03' result (diff = 0.70, SE = 0.31):")
    for target in (0.0, 0.25, 0.50, 0.70):
        sev = mayo_post_data_severity(observed_diff=0.70, se_diff=0.31, df=38.0, claimed_min_diff=target)
        print(f"  Claim: true effect > {target:.2f}  -->  Severity SEV = {sev:.3f}")


if __name__ == "__main__":
    run_demo()
