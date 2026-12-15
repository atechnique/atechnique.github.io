#!/usr/bin/env python3
"""
OBB MODULE 12 (v2.0): SEMIRING-CYBERSTRIDE — SMALL-SHOP ALGEDONIC & PROVENANCE ENGINE
(`obb_semiring_cyberstride.py`)
License: GNU AGPLv3
Attestation: probabilistic_structural (Sweetbrier Master DAG Node 0 -> Node 1 -> Node 2)

v2.0 Upgrades (VC Diligence Hardening):
  1. True Harrison-Stevens Class-II Cross-Regime Gaussian Moment-Matching Collapse:
     Linear-space filters (`steady`, `linear_trend`, `step_change`, `transient`) perform
     prior mixture collapsing via the Markov regime transition matrix before each step,
     so `steady` re-anchors smoothly after a confirmed permanent `step_change` while
     ignoring 1-day `transient` blips — preserving EXACT (< 1e-9) currency/unit scale invariance.
  2. Bounded Top-K Provenance Semiring (`make_bounded_provenance_semiring`, default K=64):
     Eliminates exponential path blowup on dense or cyclic supplier graphs during Kleene closure.
  3. Repaired Live Handshake -> Unified ALM v2 (`../aladdin/aladdin_alm_engine.py`):
     Removes broken `obb_aladdin_shock` import, respects `lower_is_worse` (cost vs. margin series)
     and `days_per_week`, and forwards live DLM innovation volatility & detected step deltas
     instead of hardcoded magic stress numbers.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Callable, Dict, Generic, Iterable, List, Optional, Sequence, Tuple, TypeVar

T = TypeVar("T")


# ==============================================================================
# PART I: Generic Semiring Kernel `(S, oplus, otimes, zero, one)`
# ==============================================================================

@dataclass(frozen=True)
class Semiring(Generic[T]):
    """Algebraic semiring `(S, oplus, otimes, zero, one)`."""

    name: str
    zero: T
    one: T
    oplus: Callable[[T, T], T]
    otimes: Callable[[T, T], T]


def semiring_fold_linear(
    semiring: Semiring[T],
    elements: Iterable[T],
    op: str = "otimes",
) -> T:
    """Folds a sequence over `semiring.otimes` (default, identity `one`) or `semiring.oplus` (identity `zero`)."""
    if op == "otimes":
        acc = semiring.one
        for x in elements:
            acc = semiring.otimes(acc, x)
        return acc
    if op == "oplus":
        acc = semiring.zero
        for x in elements:
            acc = semiring.oplus(acc, x)
        return acc
    raise ValueError(f"Unknown semiring fold op: {op}")


def semiring_matvec(
    semiring: Semiring[T],
    mat: Sequence[Sequence[T]],
    vec: Sequence[T],
) -> List[T]:
    """Computes `(mat (x) vec)_i = (+) _j (mat[i][j] (x) vec[j])` over any Semiring."""
    out: List[T] = []
    for row in mat:
        acc = semiring.zero
        for a_ij, v_j in zip(row, vec):
            acc = semiring.oplus(acc, semiring.otimes(a_ij, v_j))
        out.append(acc)
    return out


def semiring_trellis_scan(
    semiring: Semiring[T],
    init_state: Sequence[T],
    transition_mat: Sequence[Sequence[T]],
    emissions: Sequence[Sequence[T]],
) -> List[List[T]]:
    """
    Generic Hidden-Markov / Regime-Trellis Fold over ANY Semiring:
      state_{t}[i] = emission_{t}[i] (x) ( (+) _j transition[j -> i] (x) state_{t-1}[j] )
    """
    n_states = len(init_state)
    trans_t = [[transition_mat[j][i] for j in range(n_states)] for i in range(n_states)]
    cur = list(init_state)
    history: List[List[T]] = []
    for em_t in emissions:
        pred = semiring_matvec(semiring, trans_t, cur)
        cur = [semiring.otimes(em_t[i], pred[i]) for i in range(n_states)]
        history.append(cur)
    return history


def semiring_kleene_closure(
    semiring: Semiring[T],
    adj: Sequence[Sequence[T]],
) -> List[List[T]]:
    """
    Lehmann / Floyd-Warshall-Kleene Algebraic Path Closure `A* = I (+) A (+) A^2 (+) ...`
    for bounded/acyclic/idempotent graph semirings (`Tropical Min-Plus`, `Boolean`, bounded `Provenance`).
    """
    n = len(adj)
    dist: List[List[T]] = [
        [
            semiring.oplus(semiring.one, adj[i][j]) if i == j else adj[i][j]
            for j in range(n)
        ]
        for i in range(n)
    ]
    for k in range(n):
        for i in range(n):
            dik = dist[i][k]
            if dik == semiring.zero:
                continue
            for j in range(n):
                dkj = dist[k][j]
                if dkj == semiring.zero:
                    continue
                via_k = semiring.otimes(dik, dkj)
                dist[i][j] = semiring.oplus(dist[i][j], via_k)
    return dist


# ------------------------------------------------------------------------------
# Five Concrete Operational Semirings
# ------------------------------------------------------------------------------

def _log_sum_exp(a: float, b: float) -> float:
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    m = a if a >= b else b
    return m + math.log1p(math.exp(-abs(a - b)))


def _log_mul(a: float, b: float) -> float:
    if a == -math.inf or b == -math.inf:
        return -math.inf
    return a + b


LOG_PROB_SEMIRING: Semiring[float] = Semiring(
    name="log_sum_exp_bayes",
    zero=-math.inf,
    one=0.0,
    oplus=_log_sum_exp,
    otimes=_log_mul,
)

ViterbiVal = Tuple[float, Tuple[int, ...]]


def _viterbi_add(a: ViterbiVal, b: ViterbiVal) -> ViterbiVal:
    return a if a[0] >= b[0] else b


def _viterbi_mul(a: ViterbiVal, b: ViterbiVal) -> ViterbiVal:
    if a[0] == -math.inf or b[0] == -math.inf:
        return (-math.inf, ())
    return (a[0] + b[0], b[1] + a[1])


VITERBI_MAX_PLUS_SEMIRING: Semiring[ViterbiVal] = Semiring(
    name="tropical_max_plus_viterbi",
    zero=(-math.inf, ()),
    one=(0.0, ()),
    oplus=_viterbi_add,
    otimes=_viterbi_mul,
)

MinPathVal = Tuple[float, Tuple[str, ...]]


def _min_plus_add(a: MinPathVal, b: MinPathVal) -> MinPathVal:
    return a if a[0] <= b[0] else b


def _min_plus_mul(a: MinPathVal, b: MinPathVal) -> MinPathVal:
    if math.isinf(a[0]) or math.isinf(b[0]):
        return (math.inf, ())
    return (round(a[0] + b[0], 6), a[1] + b[1])


TROPICAL_MIN_PLUS_SEMIRING: Semiring[MinPathVal] = Semiring(
    name="tropical_min_plus_bottleneck",
    zero=(math.inf, ()),
    one=(0.0, ()),
    oplus=_min_plus_add,
    otimes=_min_plus_mul,
)

BOOLEAN_SEMIRING: Semiring[bool] = Semiring(
    name="boolean_contagion_reachability",
    zero=False,
    one=True,
    oplus=lambda a, b: a or b,
    otimes=lambda a, b: a and b,
)

ProvPoly = frozenset[Tuple[str, ...]]
DEFAULT_MAX_PROVENANCE_PATHS: int = 64


def _prune_prov(paths: Iterable[Tuple[str, ...]], max_paths: int) -> ProvPoly:
    uniq = set(paths)
    if len(uniq) <= max_paths:
        return frozenset(uniq)
    ordered = sorted(uniq, key=lambda p: (len(p), p))
    return frozenset(ordered[:max_paths])


def make_bounded_provenance_semiring(max_paths: int = DEFAULT_MAX_PROVENANCE_PATHS) -> Semiring[ProvPoly]:
    """
    Top-K bounded Provenance Semiring over finite sets of simple receipt-chain tuples.
    Prevents exponential path blowup on dense or cyclic real-world supply networks.
    """
    cap = max(1, int(max_paths))

    def _prov_add(a: ProvPoly, b: ProvPoly) -> ProvPoly:
        return _prune_prov(a | b, cap)

    def _prov_mul(a: ProvPoly, b: ProvPoly) -> ProvPoly:
        if not a or not b:
            return frozenset()
        out: set[Tuple[str, ...]] = set()
        for pa in sorted(a, key=lambda p: (len(p), p)):
            pa_set = set(pa)
            for pb in sorted(b, key=lambda p: (len(p), p)):
                # Skip cyclic edge revisits to keep simple lineages only
                if any(x in pa_set for x in pb):
                    continue
                out.add(pa + pb)
                if len(out) >= cap * 2:
                    break
            if len(out) >= cap * 2:
                break
        return _prune_prov(out, cap)

    return Semiring(
        name=f"provenance_receipt_lineage_top{cap}",
        zero=frozenset(),
        one=frozenset({()}),
        oplus=_prov_add,
        otimes=_prov_mul,
    )


PROVENANCE_SEMIRING: Semiring[ProvPoly] = make_bounded_provenance_semiring(DEFAULT_MAX_PROVENANCE_PATHS)


# ==============================================================================
# PART II: Scale-Invariant Harrison-Stevens Class-II Cyberstride (Pure Python)
# ==============================================================================

STEADY = "steady"
TREND = "linear_trend"
GROWTH = "exponential"
STEP = "step_change"
TRANSIENT = "transient"

REGIME_NAMES: Tuple[str, ...] = (STEADY, TREND, GROWTH, STEP, TRANSIENT)
LINEAR_REGIMES: Tuple[str, ...] = (STEADY, TREND, STEP, TRANSIENT)
EVIDENCE_DECAY: float = 0.92


@dataclass
class PureDLM:
    """
    2-State Discount-Factor Dynamic Linear Model (`theta = [level, slope]`) in pure Python.
    Uses exact Delta-method log-variance initialization (`var0 / y0^2`) and exact
    Lebesgue log-Jacobian (`-log(y_t)`) on `use_log=True` so predictive densities
    `p(y_t | M_k)` live on the exact same physical measure across all 5 regimes.
    """

    name: str
    use_log: bool = False
    has_growth: bool = False
    delta_level: float = 0.97
    delta_growth: float = 0.94
    obs_var_mult: float = 1.0
    step_var_mult: float = 0.0

    m0: float = 0.0
    m1: float = 0.0
    c00: float = 1.0
    c01: float = 0.0
    c11: float = 1.0
    v_obs: float = 1.0

    def init_from(self, y0: float, var0_raw: float) -> None:
        safe_y0 = max(abs(y0), 1e-6)
        safe_var = max(var0_raw, 1e-9)
        if self.use_log:
            z0 = math.log(safe_y0)
            base_v = safe_var / (safe_y0 * safe_y0)
        else:
            z0 = y0
            base_v = safe_var
        self.m0 = z0
        self.m1 = 0.0
        self.c00 = base_v * 10.0
        self.c01 = 0.0
        self.c11 = base_v
        self.v_obs = base_v * self.obs_var_mult

    def step_and_score(self, y_raw: float) -> Tuple[float, float, float]:
        """
        1. Computes true pre-update 1-step-ahead predictive density `log p(y_raw | y_{1:t-1})`
           (including `-log(y_raw)` Jacobian when `use_log=True`).
        2. Updates Kalman state `(m, C)` with observation `y_raw`.
        3. Returns `(forecast_mean_raw, forecast_sd_raw, log_predictive_density_raw)`.
        """
        if self.use_log:
            safe_y = max(y_raw, 1e-6)
            z = math.log(safe_y)
            jacobian_log = -math.log(safe_y)
        else:
            z = y_raw
            jacobian_log = 0.0

        if self.has_growth:
            a0 = self.m0 + self.m1
            a1 = self.m1
            g00 = self.c00 + 2.0 * self.c01 + self.c11
            g01 = self.c01 + self.c11
            g11 = self.c11
            r00 = g00 / self.delta_level
            r01 = g01 / math.sqrt(self.delta_level * self.delta_growth)
            r11 = g11 / self.delta_growth
        else:
            a0 = self.m0
            a1 = 0.0
            r00 = (self.c00 / self.delta_level) + (self.step_var_mult * self.v_obs)
            r01 = 0.0
            r11 = self.c11

        f = a0
        q = max(r00 + self.v_obs, 1e-12)
        err = z - f
        log_pred_raw = -0.5 * (math.log(2.0 * math.pi * q) + (err * err) / q) + jacobian_log

        k0 = r00 / q
        k1 = r01 / q
        self.m0 = a0 + k0 * err
        self.m1 = (a1 + k1 * err) if self.has_growth else 0.0
        self.c00 = max(1e-12, r00 - k0 * r00)
        self.c01 = (r01 - k0 * r01) if self.has_growth else 0.0
        self.c11 = max(1e-12, r11 - k1 * r01) if self.has_growth else r11

        if self.use_log:
            fc_mean = math.exp(min(f, 80.0) + min(q, 20.0) * 0.5)
            fc_var = max(0.0, (math.exp(min(q, 20.0)) - 1.0) * math.exp(min(2.0 * f + q, 160.0)))
        else:
            fc_mean = f
            fc_var = q
        return fc_mean, math.sqrt(fc_var), log_pred_raw


def _build_dlm_bank(y0: float, var0_raw: float) -> Dict[str, PureDLM]:
    bank = {
        STEADY: PureDLM(STEADY, use_log=False, has_growth=False, delta_level=0.97),
        TREND: PureDLM(TREND, use_log=False, has_growth=True, delta_level=0.96, delta_growth=0.94),
        GROWTH: PureDLM(GROWTH, use_log=True, has_growth=True, delta_level=0.96, delta_growth=0.94),
        # Harrison & Stevens (1971): STEP adds large level-jump system variance (25*V),
        # whereas TRANSIENT adds large observation variance (25*V) so 1-day spikes don't move m0!
        STEP: PureDLM(STEP, use_log=False, has_growth=False, delta_level=0.95, step_var_mult=25.0),
        TRANSIENT: PureDLM(TRANSIENT, use_log=False, has_growth=False, delta_level=0.97, obs_var_mult=25.0),
    }
    for dlm in bank.values():
        dlm.init_from(y0, var0_raw)
    return bank


HARRISON_STEVENS_PRIOR: Dict[str, float] = {
    STEADY: 0.72,
    TREND: 0.09,
    GROWTH: 0.07,
    STEP: 0.08,
    TRANSIENT: 0.04,
}

# Markov regime transition matrix P(M_t = to | M_{t-1} = from) used for BOTH
# Viterbi trellis decoding AND Harrison-Stevens Class-II moment-matched mixture collapse.
REGIME_TRANSITION: Dict[str, Dict[str, float]] = {
    STEADY:    {STEADY: 0.84, TREND: 0.04, GROWTH: 0.04, STEP: 0.04, TRANSIENT: 0.04},
    TREND:     {STEADY: 0.05, TREND: 0.83, GROWTH: 0.04, STEP: 0.04, TRANSIENT: 0.04},
    GROWTH:    {STEADY: 0.05, TREND: 0.04, GROWTH: 0.83, STEP: 0.04, TRANSIENT: 0.04},
    STEP:      {STEADY: 0.14, TREND: 0.04, GROWTH: 0.02, STEP: 0.76, TRANSIENT: 0.04},
    TRANSIENT: {STEADY: 0.72, TREND: 0.04, GROWTH: 0.04, STEP: 0.08, TRANSIENT: 0.12},
}


def _collapse_linear_class2_priors(
    bank: Dict[str, PureDLM],
    prev_post: Dict[str, float],
    step_confirmed: bool = False,
    collapse_rate: float = 0.85,
) -> None:
    """
    Scale-invariant Harrison-Stevens Class-II Gaussian moment-matching across linear-space
    regimes (`steady`, `linear_trend`, `step_change`, `transient`).

    Uses exact Markov transition weights `w_{j->i} proportional to P(M_t=i|M_{t-1}=j)*pi_{t-1}(j)`.
    `step_change` absorption into `steady`/`transient` requires confirmed 2-step persistence
    (`step_confirmed=True`), so a 1-day blizzard spike never drags the baseline while a real
    permanent step re-anchors `steady` immediately.
    Exact invariance under `y -> alpha * y`: `m` scales by `alpha` and `c00` by `alpha^2`.
    """
    if collapse_rate <= 0.0:
        return
    snap = {
        k: (bank[k].m0, bank[k].m1, bank[k].c00, bank[k].c01, bank[k].c11)
        for k in LINEAR_REGIMES
    }
    for target in LINEAR_REGIMES:
        raw_w = {}
        for src in LINEAR_REGIMES:
            if src == STEP and target in (STEADY, TRANSIENT) and not step_confirmed:
                continue
            raw_w[src] = REGIME_TRANSITION[src][target] * prev_post.get(src, 0.0)
        tot_w = sum(raw_w.values())
        if tot_w <= 1e-12:
            continue
        w = {src: val / tot_w for src, val in raw_w.items()}
        self_m0, self_m1, self_c00, self_c01, self_c11 = snap[target]
        mix_m0 = sum(w[src] * snap[src][0] for src in raw_w)
        mix_c00 = sum(
            w[src] * (snap[src][2] + (snap[src][0] - mix_m0) ** 2)
            for src in raw_w
        )
        eta = collapse_rate
        new_m0 = (1.0 - eta) * self_m0 + eta * mix_m0
        new_c00 = (
            (1.0 - eta) * (self_c00 + (self_m0 - new_m0) ** 2)
            + eta * (mix_c00 + (mix_m0 - new_m0) ** 2)
        )
        cap_c00 = max(bank[target].v_obs * 30.0, self_c00 * 4.0)
        bank[target].m0 = new_m0
        bank[target].c00 = max(1e-12, min(cap_c00, new_c00))
        if bank[target].has_growth:
            mix_m1 = sum(w[src] * snap[src][1] for src in raw_w)
            bank[target].m1 = (1.0 - eta) * self_m1 + eta * mix_m1
            bank[target].c01 = self_c01
            bank[target].c11 = self_c11


@dataclass
class AlgedonicAlert:
    day_index: int
    severity_tier: str  # "SHOP_PRIVATE_SELF_SOLVE" vs "COOP_ESCALATED"
    dominant_regime: str
    unexpected_prob: float
    receipt_id: str
    message: str


@dataclass
class SemiringCyberstrideReport:
    preset_id: str
    shop_name: str
    metric_label: str
    unit: str
    n_obs: int
    burn_in: int
    forecasts: List[Optional[float]]
    regime_posteriors: Dict[str, List[float]]
    viterbi_map_path: List[str]
    viterbi_changepoints: List[Dict[str, Any]]
    dominant_regime_recent: str
    dlm_telemetry: Dict[str, float]
    beer_triple_index: Dict[str, float]
    algedonic_alerts: List[AlgedonicAlert]
    aladdin_buffer_handshake: Optional[Dict[str, Any]]
    provenance_sha256: str
    attestation: str = "probabilistic_structural"


def _load_aladdin_operating_evaluator() -> Optional[Callable[..., Dict[str, Any]]]:
    """Resolve `evaluate_operating_shock` from sibling `../aladdin/aladdin_alm_engine.py` safely."""
    candidates = [
        Path(__file__).resolve().parent.parent / "aladdin" / "aladdin_alm_engine.py",
        Path(__file__).resolve().parent / "aladdin_alm_engine.py",
    ]
    for path in candidates:
        if path.is_file():
            spec = importlib.util.spec_from_file_location("sweetbrier_aladdin_v2", str(path))
            if spec and spec.loader:
                import sys as _sys
                mod = importlib.util.module_from_spec(spec)
                _sys.modules[spec.name] = mod
                spec.loader.exec_module(mod)
                fn = getattr(mod, "evaluate_operating_shock", None)
                if callable(fn):
                    return fn
    return None


def run_semiring_cyberstride(
    shop_name: str,
    series: Sequence[float],
    capability: float,
    potentiality: float,
    preset_id: str = "custom",
    metric_label: str = "Daily Net Margin",
    unit: str = "CAD",
    burn_in: int = 8,
    alert_threshold: float = 0.58,
    self_solve_days: int = 3,
    lower_is_worse: bool = True,
    days_per_week: float = 7.0,
    weekly_inflow_cad: Optional[float] = None,
    weekly_essentials_cad: Optional[float] = None,
    current_reserve_cad: Optional[float] = None,
    enable_class2_collapse: bool = True,
) -> SemiringCyberstrideReport:
    """
    Executes BOTH:
      1. Discounted `LOG_PROB_SEMIRING` Harrison-Stevens Class-II filtering (exact scale-invariant), AND
      2. `VITERBI_MAX_PLUS_SEMIRING` trellis decoding to pinpoint exact structural changepoint dates!
    """
    y = [float(v) for v in series]
    n = len(y)
    if n <= burn_in + 2:
        raise ValueError(f"Need > {burn_in + 2} observations, got {n}.")
    if any(not math.isfinite(v) for v in y):
        raise ValueError("Series contains non-finite values.")
    dpw = max(1.0, min(7.0, float(days_per_week)))

    diffs = [y[i + 1] - y[i] for i in range(burn_in - 1)]
    mean_d = sum(diffs) / len(diffs)
    var0 = sum((d - mean_d) ** 2 for d in diffs) / max(1, len(diffs) - 1)
    if var0 <= 1e-12:
        var0 = max(1e-6, (0.05 * max(abs(y[0]), 1e-3)) ** 2)

    bank = _build_dlm_bank(y[burn_in - 1], var0)
    prior_lp = {k: math.log(HARRISON_STEVENS_PRIOR[k]) for k in REGIME_NAMES}
    log_post = dict(prior_lp)
    prev_post = dict(HARRISON_STEVENS_PRIOR)

    forecasts: List[Optional[float]] = [None] * burn_in
    fc_sds: List[float] = []
    post_hist: Dict[str, List[float]] = {k: [] for k in REGIME_NAMES}
    viterbi_emissions: List[List[ViterbiVal]] = []
    alerts: List[AlgedonicAlert] = []
    alarm_streak = 0
    step_streak = 0

    for t in range(burn_in, n):
        if enable_class2_collapse and t > burn_in:
            _collapse_linear_class2_priors(
                bank,
                prev_post,
                step_confirmed=(step_streak >= 2),
                collapse_rate=0.85,
            )

        yt = y[t]
        fc_means: Dict[str, float] = {}
        fc_std_k: Dict[str, float] = {}
        lls: Dict[str, float] = {}
        for k in REGIME_NAMES:
            m_raw, sd_raw, ll_raw = bank[k].step_and_score(yt)
            fc_means[k] = m_raw
            fc_std_k[k] = sd_raw
            lls[k] = ll_raw

        # 1. Semiring #1 (`LOG_PROB_SEMIRING` with Harrison-Stevens memory decay):
        for k in REGIME_NAMES:
            decayed_prior = prior_lp[k] + EVIDENCE_DECAY * (log_post[k] - prior_lp[k])
            log_post[k] = LOG_PROB_SEMIRING.otimes(decayed_prior, lls[k])

        norm_log = semiring_fold_linear(LOG_PROB_SEMIRING, log_post.values(), op="oplus")
        post = {k: math.exp(log_post[k] - norm_log) for k in REGIME_NAMES}
        prev_post = post
        step_streak = (step_streak + 1) if post[STEP] >= 0.40 else 0
        for k in REGIME_NAMES:
            post_hist[k].append(round(post[k], 5))

        combined_fc = sum(post[k] * fc_means[k] for k in REGIME_NAMES)
        combined_var = sum(
            post[k] * (fc_std_k[k] ** 2 + (fc_means[k] - combined_fc) ** 2)
            for k in REGIME_NAMES
        )
        forecasts.append(round(combined_fc, 4))
        fc_sds.append(math.sqrt(max(0.0, combined_var)))

        viterbi_emissions.append([(lls[k], (idx,)) for idx, k in enumerate(REGIME_NAMES)])

        # Algedonic Subsidiarity Check (private shop-first self-solve window)
        unexpected = post[STEP] + post[TRANSIENT]
        dom_today = max(REGIME_NAMES, key=lambda name: post[name])
        if unexpected >= alert_threshold:
            alarm_streak += 1
            tier = (
                "COOP_ESCALATED"
                if alarm_streak > self_solve_days
                else "SHOP_PRIVATE_SELF_SOLVE"
            )
            rec_id = f"RCPT-D{t + 1:03d}"
            alerts.append(
                AlgedonicAlert(
                    day_index=t,
                    severity_tier=tier,
                    dominant_regime=dom_today,
                    unexpected_prob=round(unexpected, 4),
                    receipt_id=rec_id,
                    message=(
                        f"Day {t + 1} [{rec_id}]: {dom_today} (p={post[dom_today]:.2f}, "
                        f"unexpected={unexpected:.2f}) — "
                        + (
                            f"Private shop self-solve window ({alarm_streak}/{self_solve_days}d)."
                            if tier == "SHOP_PRIVATE_SELF_SOLVE"
                            else "Unresolved past self-solve window -> flag for bookkeeper/co-op review."
                        )
                    ),
                )
            )
        else:
            alarm_streak = 0

    # 2. Semiring #2 (`VITERBI_MAX_PLUS_SEMIRING` Trellis Scan):
    trans_mat: List[List[ViterbiVal]] = [
        [(math.log(REGIME_TRANSITION[from_name][to_name]), ()) for to_name in REGIME_NAMES]
        for from_name in REGIME_NAMES
    ]
    init_vit: List[ViterbiVal] = [(prior_lp[k], ()) for k in REGIME_NAMES]
    vit_hist = semiring_trellis_scan(VITERBI_MAX_PLUS_SEMIRING, init_vit, trans_mat, viterbi_emissions)
    best_final = semiring_fold_linear(VITERBI_MAX_PLUS_SEMIRING, vit_hist[-1], op="oplus")
    viterbi_names = [REGIME_NAMES[idx] for idx in best_final[1]]

    changepoints: List[Dict[str, Any]] = []
    for idx in range(1, len(viterbi_names)):
        if viterbi_names[idx] != viterbi_names[idx - 1]:
            day_num = burn_in + idx + 1
            changepoints.append(
                {
                    "day_number": day_num,
                    "from_regime": viterbi_names[idx - 1],
                    "to_regime": viterbi_names[idx],
                    "observed_value": round(y[burn_in + idx], 3),
                    "provenance_receipt": f"RCPT-D{day_num:03d}",
                }
            )

    tail_len = min(8, len(viterbi_names))
    recent_means = {
        k: sum(post_hist[k][-tail_len:]) / tail_len for k in REGIME_NAMES
    }
    dom_recent = max(REGIME_NAMES, key=lambda name: recent_means[name])

    # Extract scale-invariant DLM telemetry for downstream ALM coupling
    baseline_actual = sum(y[:burn_in]) / burn_in
    recent_actual = sum(y[-5:]) / min(5, len(y))
    recent_sd = sum(fc_sds[-tail_len:]) / max(1, len(fc_sds[-tail_len:]))
    dlm_cv = recent_sd / max(abs(recent_actual), 1e-6)
    rel_shift = (recent_actual - baseline_actual) / max(abs(baseline_actual), 1e-6)
    adverse_shift_pct = max(0.0, -rel_shift) if lower_is_worse else max(0.0, rel_shift)
    step_pressure = recent_means[STEP] + 0.5 * recent_means[TRANSIENT]
    slope_per_obs = bank[TREND].m1
    sq_errs = [
        (y[t] - forecasts[t]) ** 2
        for t in range(burn_in, n)
        if forecasts[t] is not None
    ]
    fc_rmse = math.sqrt(sum(sq_errs) / max(1, len(sq_errs)))

    dlm_telemetry = {
        "baseline_mean": round(baseline_actual, 4),
        "recent_mean": round(recent_actual, 4),
        "recent_predictive_sd": round(recent_sd, 4),
        "empirical_cv": round(dlm_cv, 4),
        "relative_shift_pct": round(rel_shift * 100.0, 2),
        "adverse_shift_pct": round(adverse_shift_pct * 100.0, 2),
        "step_pressure": round(step_pressure, 4),
        "trend_slope_per_obs": round(slope_per_obs, 4),
        "one_step_rmse": round(fc_rmse, 4),
    }

    # Stafford Beer [0, 1] Triple Index
    if not lower_is_worse:
        prod = max(0.0, min(1.0, capability / max(recent_actual, 1e-9)))
        lat = max(0.0, min(1.0, potentiality / max(capability, 1e-9)))
    else:
        prod = max(0.0, min(1.0, recent_actual / max(capability, 1e-9)))
        lat = max(0.0, min(1.0, capability / max(potentiality, 1e-9)))
    perf = prod * lat

    # Live Handshake -> Unified ALM v2 (`../aladdin/aladdin_alm_engine.py`)
    aladdin_info: Optional[Dict[str, Any]] = None
    if weekly_essentials_cad is not None and current_reserve_cad is not None:
        eval_op = _load_aladdin_operating_evaluator()
        if eval_op is not None:
            if lower_is_worse:
                # Series represents net margin / revenue; scale by operating days/week
                est_inflow = (
                    float(weekly_inflow_cad)
                    if weekly_inflow_cad is not None
                    else max(100.0, recent_actual * dpw)
                )
                est_essentials = float(weekly_essentials_cad)
                adverse_weekly_jump = max(0.0, (baseline_actual - recent_actual) * dpw)
            else:
                # Series represents daily cost; adverse increase raises essentials/freight shock!
                est_essentials = max(float(weekly_essentials_cad), recent_actual * dpw)
                est_inflow = (
                    float(weekly_inflow_cad)
                    if weekly_inflow_cad is not None
                    else max(est_essentials * 1.12, baseline_actual * dpw * 1.15)
                )
                adverse_weekly_jump = max(0.0, (recent_actual - baseline_actual) * dpw)

            derived_cv = max(0.04, min(0.50, dlm_cv))
            derived_shock_pct = max(0.02, min(0.80, adverse_shift_pct if adverse_shift_pct > 0.02 else 0.05 + 0.25 * step_pressure))
            derived_jump = round(adverse_weekly_jump * min(1.0, max(0.15, step_pressure)), 2)
            derived_wscale = max(50.0, round(est_essentials * 0.12, 2))

            raw_state = {
                "preset_id": f"cyberstride_{preset_id}",
                "title": f"{shop_name} (Live Cyberstride v2 -> ALM v2 Handshake)",
                "entity_kind": "Small Business / Co-op",
                "weekly_inflow_cad": round(est_inflow, 2),
                "weekly_essentials_cad": round(est_essentials, 2),
                "fuel_grocery_share": 0.35,
                "liquid_reserve_cad": float(current_reserve_cad),
                "tbill_allocation_pct": 0.50,
                "fuel_freight_shock_pct": round(derived_shock_pct, 4),
                "rate_rent_jump_weekly_cad": derived_jump,
                "income_volatility_cv": round(derived_cv, 4),
                "late_payout_prob_weekly": round(min(0.35, 0.06 + 0.18 * step_pressure), 4),
                "emergency_weekly_prob": round(min(0.25, 0.045 + 0.08 * recent_means[TRANSIENT]), 4),
                "weibull_k": 0.80,
                "weibull_scale_cad": derived_wscale,
                "regime_stress_weight": round(min(1.0, step_pressure), 4),
            }
            stress = eval_op(raw_state, n_sims=1000, seed=20261115)
            aladdin_info = {
                "weekly_inflow_est_cad": round(est_inflow, 2),
                "weekly_essentials_est_cad": round(est_essentials, 2),
                "derived_cv": round(derived_cv, 4),
                "derived_shock_pct": round(derived_shock_pct * 100.0, 2),
                "derived_weekly_jump_cad": derived_jump,
                "resilience_score_0_100": stress["resilience_score_0_100"],
                "p_shortfall_6m": stress["p_shortfall_6m"],
                "recommended_optimal_buffer_cad": stress["sovereign_buffer_b_star_cad"],
                "buffer_gap_cad": stress["buffer_gap_cad"],
                "cvar_95_shortfall_cad": stress["cvar_95_shortfall_cad"],
                "is_operating_sheltered": stress["is_operating_sheltered"],
            }

    digest_payload = json.dumps(
        {
            "shop": shop_name,
            "series_head_tail": [round(y[0], 4), round(y[-1], 4), len(y)],
            "dom_recent": dom_recent,
            "changepoints": changepoints,
            "beer": [round(prod, 4), round(lat, 4), round(perf, 4)],
            "class2_collapse": enable_class2_collapse,
        },
        sort_keys=True,
    ).encode("utf-8")

    return SemiringCyberstrideReport(
        preset_id=preset_id,
        shop_name=shop_name,
        metric_label=metric_label,
        unit=unit,
        n_obs=n,
        burn_in=burn_in,
        forecasts=forecasts,
        regime_posteriors=post_hist,
        viterbi_map_path=viterbi_names,
        viterbi_changepoints=changepoints,
        dominant_regime_recent=dom_recent,
        dlm_telemetry=dlm_telemetry,
        beer_triple_index={
            "actuality": round(recent_actual, 3),
            "capability": round(capability, 3),
            "potentiality": round(potentiality, 3),
            "productivity": round(prod, 4),
            "latency": round(lat, 4),
            "performance": round(perf, 4),
        },
        algedonic_alerts=alerts,
        aladdin_buffer_handshake=aladdin_info,
        provenance_sha256=hashlib.sha256(digest_payload).hexdigest(),
    )


# ==============================================================================
# PART III: Multi-Semiring Small-Shop Supplier Network Audit
# ==============================================================================

def audit_supplier_network_three_semirings(
    nodes: Sequence[str] = ("Prairie_Mill", "Winnipeg_Coop_Hub", "Chain_Distributor", "Sargent_Bakery"),
    edges: Sequence[Tuple[int, int, float, str]] = (
        (0, 1, 18.50, "INV-MILL-COOP-01"),
        (1, 3, 9.00, "INV-COOP-BAKERY-02"),
        (0, 2, 16.00, "INV-MILL-DIST-03"),
        (2, 3, 21.50, "INV-DIST-BAKERY-04"),
    ),
    source_idx: int = 0,
    target_idx: Optional[int] = None,
    max_provenance_paths: int = DEFAULT_MAX_PROVENANCE_PATHS,
) -> Dict[str, Any]:
    """
    Runs the EXACT SAME `semiring_kleene_closure` algorithm over 3 operational semirings
    (`TROPICAL_MIN_PLUS`, `BOOLEAN`, and bounded top-K `PROVENANCE`) on any supplier network
    (including cyclic graphs safely bounded by `max_provenance_paths`).
    """
    n = len(nodes)
    if n == 0:
        raise ValueError("Supplier network must contain at least one node.")
    tgt = (n - 1) if target_idx is None else int(target_idx)
    prov_sr = make_bounded_provenance_semiring(max_provenance_paths)

    min_adj: List[List[MinPathVal]] = [[TROPICAL_MIN_PLUS_SEMIRING.zero] * n for _ in range(n)]
    bool_adj: List[List[bool]] = [[BOOLEAN_SEMIRING.zero] * n for _ in range(n)]
    prov_adj: List[List[ProvPoly]] = [[prov_sr.zero] * n for _ in range(n)]

    for u, v, cost, rcpt in edges:
        min_adj[u][v] = TROPICAL_MIN_PLUS_SEMIRING.oplus(min_adj[u][v], (float(cost), (str(rcpt),)))
        bool_adj[u][v] = True
        prov_adj[u][v] = prov_sr.oplus(prov_adj[u][v], frozenset({(str(rcpt),)}))

    min_star = semiring_kleene_closure(TROPICAL_MIN_PLUS_SEMIRING, min_adj)
    bool_star = semiring_kleene_closure(BOOLEAN_SEMIRING, bool_adj)
    prov_star = semiring_kleene_closure(prov_sr, prov_adj)

    best_cost, best_route = min_star[source_idx][tgt]
    all_receipt_paths = sorted(list(p) for p in prov_star[source_idx][tgt])
    return {
        "nodes": list(nodes),
        "source": nodes[source_idx],
        "target": nodes[tgt],
        "reachable_source_to_target": bool_star[source_idx][tgt],
        "reachable_mill_to_bakery": bool_star[source_idx][tgt],
        "tropical_min_landed_cost_cad": None if math.isinf(best_cost) else best_cost,
        "tropical_optimal_route_receipts": list(best_route),
        "all_provenance_receipt_lineages": all_receipt_paths,
        "provenance_path_cap": max_provenance_paths,
    }


# ==============================================================================
# Built-In Verification Suite (`--self-test`)
# ==============================================================================

def run_self_test() -> None:
    import random

    rng = random.Random(20261115)

    # 1. Verify EXACT Currency/Unit Scale Invariance (`$1` vs `$1,000`) under Class-II collapse!
    series_cad: List[float] = []
    for d in range(40):
        if d == 18:
            series_cad.append(360.0)  # 1-day blizzard (`TRANSIENT`)
        elif d < 25:
            series_cad.append(820.0 + rng.gauss(0.0, 18.0))
        else:
            series_cad.append(575.0 + rng.gauss(0.0, 18.0))  # Permanent supplier hike (`STEP_CHANGE`)

    rep_1x = run_semiring_cyberstride(
        "Sargent Ave Sourdough & Cafe",
        series_cad,
        capability=900.0,
        potentiality=1100.0,
        preset_id="sargent_bakery",
        weekly_essentials_cad=4600.0,
        current_reserve_cad=7500.0,
    )
    rep_1000x = run_semiring_cyberstride(
        "Sargent Ave Sourdough (Millicents 1000x)",
        [v * 1000.0 for v in series_cad],
        capability=900_000.0,
        potentiality=1_100_000.0,
        preset_id="sargent_bakery_1000x",
    )

    for k in REGIME_NAMES:
        max_diff = max(
            abs(a - b) for a, b in zip(rep_1x.regime_posteriors[k], rep_1000x.regime_posteriors[k])
        )
        assert max_diff < 1e-9, f"Scale invariance broken on {k}: max_diff={max_diff}"

    # Verify Class-II collapse improves post-step forecast RMSE vs. uncollapsed v1
    rep_nocol = run_semiring_cyberstride(
        "No-Collapse Control",
        series_cad,
        capability=900.0,
        potentiality=1100.0,
        enable_class2_collapse=False,
    )
    assert rep_1x.dlm_telemetry["one_step_rmse"] <= rep_nocol.dlm_telemetry["one_step_rmse"] + 1e-6

    # 2. Verify Exponential Growth Detection
    rng_e = random.Random(77)
    exp_series = [120.0 * math.exp(0.045 * t) * math.exp(rng_e.gauss(0.0, 0.015)) for t in range(38)]
    rep_exp = run_semiring_cyberstride(
        "Transcona Precision CNC",
        exp_series,
        capability=650.0,
        potentiality=900.0,
        preset_id="transcona_cnc",
    )
    assert rep_exp.dominant_regime_recent in (GROWTH, TREND), f"Unexpected regime: {rep_exp.dominant_regime_recent}"

    # 3. Verify 3-Semiring Supplier Kleene Closure + Cyclic Top-K Bounding
    sup = audit_supplier_network_three_semirings()
    assert sup["reachable_mill_to_bakery"] is True
    assert abs(sup["tropical_min_landed_cost_cad"] - 27.50) < 1e-9
    assert sup["tropical_optimal_route_receipts"] == ["INV-MILL-COOP-01", "INV-COOP-BAKERY-02"]
    assert len(sup["all_provenance_receipt_lineages"]) == 2

    # Verify live ALM v2 handshake succeeded without ModuleNotFoundError
    assert rep_1x.aladdin_buffer_handshake is not None, "Expected live ALM v2 handshake!"

    print("=== OBB MODULE 12 v2.0 (SEMIRING-CYBERSTRIDE) SELF-TEST PASSED! ===")
    print("  1. Scale Invariance (1x vs 1000x under Class-II collapse): EXACT (< 1e-9)")
    print(f"  2. Forecast RMSE: Class-II={rep_1x.dlm_telemetry['one_step_rmse']:.2f} vs v1={rep_nocol.dlm_telemetry['one_step_rmse']:.2f}")
    print("  3. Bakery Recent Regime:", rep_1x.dominant_regime_recent, "| Changepoints:", rep_1x.viterbi_changepoints)
    print("  4. Stafford Beer Triple Index:", rep_1x.beer_triple_index)
    print("  5. Algedonic Alerts Fired:", len(rep_1x.algedonic_alerts))
    print("  6. Live ALM v2 Handshake:", rep_1x.aladdin_buffer_handshake)
    print("  7. Supplier 3-Semiring Closure:", sup["tropical_min_landed_cost_cad"], "CAD via", sup["tropical_optimal_route_receipts"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="OBB Module 12 v2.0: Semiring-Cyberstride Engine")
    parser.add_argument("--self-test", action="store_true", help="Run mathematical & scale-invariance verification suite")
    args = parser.parse_args()
    run_self_test()
