/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
 *
 * UNIFIED ALM & HEAVY-TAILED BAYESIAN QUEUE KERNEL v2.0 (`aladdin_kernel.js`)
 * Attestation: probabilistic_structural | Bit-Exact Companion to `aladdin_alm_engine.py`
 *
 * Runs identically in Browser (`window.SweetbrierALM`) and Node.js (`require('./aladdin_kernel.js')`)
 * so both WebCrypto SHA-256 verification and automated Python-vs-JS parity tests cover the
 * EXACT executing browser math. Zero external packages, zero `eval`/`exec`.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SweetbrierALM = factory();
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var KERNEL_VERSION = "2.1.1";
  var HORIZON_WEEKS = 26;
  var DEFAULT_N_SIMS = 2500;
  var DEFAULT_TBILL_APY = 0.0425;
  var DEFAULT_CREDIT_LINE_APR = 0.12;
  var SAFETY_RUIN_CEILING = 0.05;
  var WEIBULL_K_MIN = 0.30;
  var WEIBULL_K_MAX = 8.00;
  var DEFAULT_PRIOR_STRENGTH_WEEKS = 20.0;
  var DEFAULT_FORGETTING_FACTOR = 1.0;
  var BAYESIAN_LATE_SEED_XOR = 0x9E3779B9;
  var BAYESIAN_EMERG_SEED_XOR = 0x85EBCA6B;

  function roundN(val, decimals) {
    var factor = Math.pow(10, decimals);
    return Math.round((val + Number.EPSILON) * factor) / factor;
  }

  function clamp(val, lo, hi) {
    if (typeof val !== "number" || !Number.isFinite(val)) {
      throw new Error("Expected finite number, got " + String(val));
    }
    return Math.max(lo, Math.min(hi, val));
  }

  // Exact Lanczos log-gamma (matches Python math.lgamma to ~1e-14)
  function lgamma(z) {
    var p = [
      0.99999999999980993, 676.5203681218851, -1259.1392167224028,
      771.32342877765313, -176.61502916214059, 12.507343278686905,
      -0.13857109526572012, 9.9843695780195716e-6, 1.5056327351493116e-7
    ];
    if (z < 0.5) return Math.log(Math.PI) - Math.log(Math.sin(Math.PI * z)) - lgamma(1.0 - z);
    z -= 1.0;
    var x = p[0];
    for (var i = 1; i < 9; i++) x += p[i] / (z + i);
    var t = z + 7.5;
    return 0.5 * Math.log(2.0 * Math.PI) + (z + 0.5) * Math.log(t) - t + Math.log(x);
  }

  function createMulberry32(seed) {
    var state = (seed === undefined ? 42 : seed) >>> 0;
    var rng = {
      random: function () {
        state = (state + 0x6D2B79F5) >>> 0;
        var t = state;
        t = Math.imul(t ^ (t >>> 15), t | 1) >>> 0;
        t = (t ^ ((t + (Math.imul(t ^ (t >>> 7), t | 61) >>> 0)) >>> 0)) >>> 0;
        t = (t ^ (t >>> 14)) >>> 0;
        return t / 4294967296.0;
      },
      stdNormal: function () {
        var u1 = Math.max(1e-12, rng.random());
        var u2 = rng.random();
        return Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
      },
      gamma: function (shape, scale) {
        var sc = scale === undefined ? 1.0 : scale;
        if (shape <= 0.0 || sc <= 0.0) throw new Error("Gamma shape and scale must be > 0.");
        if (shape < 1.0) {
          var u0 = Math.max(1e-12, rng.random());
          return rng.gamma(shape + 1.0, sc) * Math.pow(u0, 1.0 / shape);
        }
        var d = shape - (1.0 / 3.0);
        var c = 1.0 / Math.sqrt(9.0 * d);
        while (true) {
          var x = rng.stdNormal();
          var v = 1.0 + c * x;
          if (v <= 0.0) continue;
          v = v * v * v;
          var u = Math.max(1e-12, rng.random());
          var x2 = x * x;
          if (u < 1.0 - 0.0331 * x2 * x2) return d * v * sc;
          if (Math.log(u) < 0.5 * x2 + d * (1.0 - v + Math.log(v))) return d * v * sc;
        }
      },
      beta: function (alpha, beta) {
        if (alpha <= 0.0 || beta <= 0.0) throw new Error("Beta alpha and beta must be > 0.");
        var g1 = rng.gamma(alpha, 1.0);
        var g2 = rng.gamma(beta, 1.0);
        var tot = g1 + g2;
        return tot > 0.0 ? (g1 / tot) : (alpha / (alpha + beta));
      },
      unitStudentT: function (df) {
        if (df >= 100.0) return rng.stdNormal();
        var z = rng.stdNormal();
        var chi2 = rng.gamma(0.5 * df, 2.0);
        var rawT = z / Math.sqrt(Math.max(1e-12, chi2 / df));
        return rawT * Math.sqrt((df - 2.0) / df);
      }
    };
    return rng;
  }

  var ALADDIN_PRESETS = {
    osborne_coffee_shop: {
      preset_id: "osborne_coffee_shop",
      label: "☕ Osborne / Corydon Shop",
      title: "Osborne / Corydon Independent Shop — Freight, Lease Renewal & -35C Freeze",
      entity_kind: "Independent B2B Shop",
      weekly_inflow_cad: 9400.0,
      weekly_essentials_cad: 8650.0,
      fuel_grocery_share: 0.28,
      liquid_reserve_cad: 9500.0,
      tbill_allocation_pct: 0.55,
      fuel_freight_shock_pct: 0.22,
      rate_rent_jump_weekly_cad: 240.0,
      income_volatility_cv: 0.14,
      late_payout_prob_weekly: 0.07,
      ar_invoice_share: 0.42,
      ar_base_delay_weeks: 1.8,
      ar_weibull_k: 0.85,
      ar_queue_rho: 0.58,
      credit_default_rate: 0.02,
      emergency_weekly_prob: 0.050,
      weibull_k: 0.78,
      weibull_scale_cad: 1250.0,
      op_tail_df: 4.5,
      wrong_way_corr: 0.45,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: DEFAULT_CREDIT_LINE_APR
    },
    supply_chain_buffer: {
      preset_id: "supply_chain_buffer",
      label: "🌾 Food Hub / Ag Co-op",
      title: "Prairie Food-Hub & Ag Supply Depot — Diesel, Flour & Reefer Tail Buffer",
      entity_kind: "Food Hub / Ag Co-op",
      weekly_inflow_cad: 18500.0,
      weekly_essentials_cad: 16900.0,
      fuel_grocery_share: 0.44,
      liquid_reserve_cad: 24000.0,
      tbill_allocation_pct: 0.65,
      fuel_freight_shock_pct: 0.28,
      rate_rent_jump_weekly_cad: 320.0,
      income_volatility_cv: 0.14,
      late_payout_prob_weekly: 0.08,
      ar_invoice_share: 0.45,
      ar_base_delay_weeks: 2.2,
      ar_weibull_k: 0.78,
      ar_queue_rho: 0.68,
      credit_default_rate: 0.025,
      emergency_weekly_prob: 0.060,
      weibull_k: 0.74,
      weibull_scale_cad: 2400.0,
      op_tail_df: 4.2,
      wrong_way_corr: 0.50,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: DEFAULT_CREDIT_LINE_APR
    },
    parish_coop_treasury: {
      preset_id: "parish_coop_treasury",
      label: "⛪ Parish / Union / Co-op",
      title: "Parish Hall, Union Local & Co-op Treasury — Winter Surge & Boiler Shield",
      entity_kind: "Civic / Co-op Treasury",
      weekly_inflow_cad: 4800.0,
      weekly_essentials_cad: 4450.0,
      fuel_grocery_share: 0.36,
      liquid_reserve_cad: 8200.0,
      tbill_allocation_pct: 0.70,
      fuel_freight_shock_pct: 0.24,
      rate_rent_jump_weekly_cad: 60.0,
      income_volatility_cv: 0.15,
      late_payout_prob_weekly: 0.06,
      ar_invoice_share: 0.35,
      ar_base_delay_weeks: 1.6,
      ar_weibull_k: 0.90,
      ar_queue_rho: 0.48,
      credit_default_rate: 0.015,
      emergency_weekly_prob: 0.045,
      weibull_k: 0.75,
      weibull_scale_cad: 980.0,
      op_tail_df: 5.0,
      wrong_way_corr: 0.35,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: DEFAULT_CREDIT_LINE_APR
    },
    rideshare_contractor: {
      preset_id: "rideshare_contractor",
      label: "🚕 Trades / Indie Contractor",
      title: "Winnipeg Trades & Indie Contractor — Fuel, Invoice Lag & Equipment Shield",
      entity_kind: "Independent Contractor",
      weekly_inflow_cad: 1180.0,
      weekly_essentials_cad: 990.0,
      fuel_grocery_share: 0.42,
      liquid_reserve_cad: 1450.0,
      tbill_allocation_pct: 0.80,
      fuel_freight_shock_pct: 0.30,
      rate_rent_jump_weekly_cad: 25.0,
      income_volatility_cv: 0.18,
      late_payout_prob_weekly: 0.09,
      ar_invoice_share: 0.48,
      ar_base_delay_weeks: 2.4,
      ar_weibull_k: 0.72,
      ar_queue_rho: 0.65,
      credit_default_rate: 0.03,
      emergency_weekly_prob: 0.065,
      weibull_k: 0.72,
      weibull_scale_cad: 520.0,
      op_tail_df: 4.0,
      wrong_way_corr: 0.50,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: 0.145
    },
    wpg_household: {
      preset_id: "wpg_household",
      label: "🏡 Winnipeg Household",
      title: "Winnipeg Family Household — Heating, Grocery & -35C Furnace Stress Test",
      entity_kind: "Household",
      weekly_inflow_cad: 1520.0,
      weekly_essentials_cad: 1360.0,
      fuel_grocery_share: 0.30,
      liquid_reserve_cad: 2100.0,
      tbill_allocation_pct: 0.60,
      fuel_freight_shock_pct: 0.25,
      rate_rent_jump_weekly_cad: 45.0,
      income_volatility_cv: 0.06,
      late_payout_prob_weekly: 0.05,
      ar_invoice_share: 0.30,
      ar_base_delay_weeks: 1.2,
      ar_weibull_k: 1.05,
      ar_queue_rho: 0.40,
      credit_default_rate: 0.01,
      emergency_weekly_prob: 0.055,
      weibull_k: 0.76,
      weibull_scale_cad: 440.0,
      op_tail_df: 5.5,
      wrong_way_corr: 0.35,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: 0.135
    }
  };

  var ASSET_SLEEVES = [
    { id: "ca_div_tsx", name: "Canadian Dividend & TSX Value", mu_ann: 0.078, vol_ann: 0.145 },
    { id: "us_equity", name: "US Broad & Growth Equity", mu_ann: 0.092, vol_ann: 0.185 },
    { id: "real_asset", name: "Prairie Real Assets, Energy & Ag", mu_ann: 0.072, vol_ann: 0.210 },
    { id: "sovereign_tbill", name: "Short-Duration Sovereign T-Bills", mu_ann: 0.0425, vol_ann: 0.008 }
  ];

  var SLEEVE_CORR = [
    [1.00, 0.74, 0.62, 0.02],
    [0.74, 1.00, 0.45, -0.04],
    [0.62, 0.45, 1.00, 0.05],
    [0.02, -0.04, 0.05, 1.00]
  ];

  // ============================================================================
  // LAYER 2: SCALE-INVARIANT HEAVY-TAILED BAYESIAN M/G/c QUEUE ENGINE
  // ============================================================================

  function weibullMoments(k, scale) {
    var kSafe = clamp(k, WEIBULL_K_MIN, WEIBULL_K_MAX);
    var sSafe = Math.max(1e-12, scale);
    var lg1 = lgamma(1.0 + 1.0 / kSafe);
    var lg2 = lgamma(1.0 + 2.0 / kSafe);
    var meanS = sSafe * Math.exp(lg1);
    var cs2 = Math.max(0.0, Math.exp(lg2 - 2.0 * lg1) - 1.0);
    return { mean: meanS, cs2: cs2 };
  }

  function erlangCWaitProb(numServers, rho) {
    var c = Math.max(1, Math.floor(numServers));
    if (rho <= 0.0) return 0.0;
    if (rho >= 1.0) return 1.0;
    var a = c * rho;
    var logNum = c * Math.log(a) - lgamma(c + 1.0) - Math.log(1.0 - rho);
    var logTerms = [logNum];
    for (var k = 0; k < c; k++) {
      logTerms.push(k > 0 ? (k * Math.log(a) - lgamma(k + 1.0)) : 0.0);
    }
    var m = Math.max.apply(null, logTerms);
    var sumExp = 0.0;
    for (var i = 0; i < logTerms.length; i++) sumExp += Math.exp(logTerms[i] - m);
    var logDen = m + Math.log(sumExp);
    return Math.max(0.0, Math.min(1.0, Math.exp(logNum - logDen)));
  }

  function allenCunneenWait(numServers, rho, meanService, cs2, ca2) {
    var ca2Val = ca2 === undefined ? 1.0 : ca2;
    if (rho <= 1e-12) return 0.0;
    if (rho >= 0.995) return Infinity;
    var pWait = erlangCWaitProb(numServers, rho);
    var mu = 1.0 / Math.max(1e-12, meanService);
    return (pWait / (numServers * mu * (1.0 - rho))) * 0.5 * (ca2Val + cs2);
  }

  function weibullProfileLogPost(uLogK, normTimes, priorSd) {
    var psd = priorSd === undefined ? 1.25 : priorSd;
    var k = Math.exp(uLogK);
    var n = normTimes.length;
    var sumXk = 0.0;
    var sumLogX = 0.0;
    for (var i = 0; i < n; i++) {
      var lx = Math.log(normTimes[i]);
      sumLogX += lx;
      sumXk += Math.exp(k * lx);
    }
    var eta = Math.max(1e-12, Math.pow(sumXk / n, 1.0 / k));
    var ll = n * Math.log(k) - n * k * Math.log(eta) + (k - 1.0) * sumLogX - n;
    var lp = -0.5 * Math.pow(uLogK / psd, 2);
    return { val: ll + lp, eta: eta };
  }

  function evaluateBayesianQueueMgc(arrivalCounts, serviceTimes, opts) {
    var o = opts || {};
    var c = Math.max(1, Math.floor(o.num_servers === undefined ? 1 : o.num_servers));
    var unitScale = clamp(o.service_to_arrival_unit_scale === undefined ? 1.0 : o.service_to_arrival_unit_scale, 1e-9, 1e9);
    var nDraws = Math.max(200, Math.floor(o.n_posterior_draws === undefined ? 2000 : o.n_posterior_draws));
    var seed = o.seed === undefined ? 42 : o.seed;

    var arr = arrivalCounts.map(Number);
    var srv = serviceTimes.map(Number);
    if (arr.length < 2 || arr.some(function (x) { return !Number.isFinite(x) || x < 0; })) {
      throw new Error("arrivalCounts must have >= 2 finite non-negative observations.");
    }
    if (srv.length < 3 || srv.some(function (x) { return !Number.isFinite(x) || x <= 0; })) {
      throw new Error("serviceTimes must have >= 3 finite strictly positive observations.");
    }

    var meanSEmp = srv.reduce(function (a, b) { return a + b; }, 0) / srv.length;
    var normS = srv.map(function (x) { return x / meanSEmp; });

    var meanArr = arr.reduce(function (a, b) { return a + b; }, 0) / arr.length;
    var varArr = arr.reduce(function (acc, x) { return acc + Math.pow(x - meanArr, 2); }, 0) / Math.max(1, arr.length - 1);
    var ca2 = meanArr > 0.0 ? Math.max(0.25, Math.min(10.0, varArr / Math.max(meanArr, 1e-9))) : 1.0;

    var uLo = Math.log(WEIBULL_K_MIN);
    var uHi = Math.log(WEIBULL_K_MAX);
    var phi = (Math.sqrt(5.0) - 1.0) * 0.5;
    var a = uLo, b = uHi;
    var x1 = b - phi * (b - a), x2 = a + phi * (b - a);
    var f1 = weibullProfileLogPost(x1, normS).val;
    var f2 = weibullProfileLogPost(x2, normS).val;
    for (var it = 0; it < 55; it++) {
      if (f1 < f2) {
        a = x1; x1 = x2; f1 = f2;
        x2 = a + phi * (b - a);
        f2 = weibullProfileLogPost(x2, normS).val;
      } else {
        b = x2; x2 = x1; f2 = f1;
        x1 = b - phi * (b - a);
        f1 = weibullProfileLogPost(x1, normS).val;
      }
    }
    var uHat = 0.5 * (a + b);
    var hatRes = weibullProfileLogPost(uHat, normS);
    var lpHat = hatRes.val, etaHat = hatRes.eta;
    var kHat = Math.exp(uHat);

    var eps = 1e-3;
    var lpP = weibullProfileLogPost(Math.min(uHi, uHat + eps), normS).val;
    var lpM = weibullProfileLogPost(Math.max(uLo, uHat - eps), normS).val;
    var hU = Math.max(1.0, -(lpP - 2.0 * lpHat + lpM) / (eps * eps));
    var sdU = Math.min(0.65, 1.0 / Math.sqrt(hU));
    var sdLogEta = Math.min(0.65, 1.0 / Math.sqrt(Math.max(1.0, normS.length * kHat * kHat)));

    var sumArr = arr.reduce(function (acc, x) { return acc + x; }, 0);
    var alphaPost = 1.0 + sumArr;
    var betaPost = (1.0 / Math.max(meanArr, 1e-3)) + arr.length;

    var rng = createMulberry32(seed);
    var rhoDraws = [], kDraws = [], cs2Draws = [], waitDraws = [], totalDraws = [], mmDraws = [];
    for (var r = 0; r < nDraws; r++) {
      var lamR = rng.gamma(alphaPost, 1.0 / betaPost);
      var uR = clamp(uHat + rng.stdNormal() * sdU, uLo, uHi);
      var kR = Math.exp(uR);
      var etaR = etaHat * Math.exp(clamp(rng.stdNormal() * sdLogEta, -1.5, 1.5));
      var mom = weibullMoments(kR, meanSEmp * etaR);
      var rhoR = (lamR * mom.mean * unitScale) / c;
      var wqR = allenCunneenWait(c, rhoR, mom.mean, mom.cs2, ca2);
      var wqMm = allenCunneenWait(c, rhoR, mom.mean, 1.0, 1.0);
      rhoDraws.push(rhoR);
      kDraws.push(kR);
      cs2Draws.push(mom.cs2);
      waitDraws.push(wqR);
      totalDraws.push(Number.isFinite(wqR) ? (wqR + mom.mean) : Infinity);
      mmDraws.push(wqMm);
    }

    var asc = function (x, y) { return x - y; };
    var rhoS = rhoDraws.slice().sort(asc);
    var kS = kDraws.slice().sort(asc);
    var cs2S = cs2Draws.slice().sort(asc);
    var finWaits = waitDraws.filter(Number.isFinite).sort(asc);
    var finTotals = totalDraws.filter(Number.isFinite).sort(asc);
    var finMm = mmDraws.filter(Number.isFinite).sort(asc);

    function pct(sortedArr, q) {
      if (!sortedArr.length) return null;
      var idx = Math.min(sortedArr.length - 1, Math.max(0, Math.floor(q * sortedArr.length)));
      return sortedArr[idx];
    }

    var pSat = rhoDraws.filter(function (x) { return x >= 1.0; }).length / nDraws;
    var rhoMed = pct(rhoS, 0.50) || 0.0;
    var rhoP95 = pct(rhoS, 0.95) || 0.0;
    var kMed = pct(kS, 0.50) || kHat;
    var cs2Med = pct(cs2S, 0.50) || 1.0;
    var waitP50 = pct(finWaits, 0.50);
    var waitP95 = pct(finWaits, 0.95);
    var totP50 = pct(finTotals, 0.50);
    var totP95 = pct(finTotals, 0.95);
    var mmP50 = pct(finMm, 0.50);
    var htMult = (waitP50 !== null && mmP50 !== null && mmP50 > 1e-12) ? roundN(waitP50 / mmP50, 3) : null;

    var qStatus = "STABLE_FLOW";
    if (pSat >= 0.05) qStatus = "SATURATED_CRITICAL";
    else if (waitP95 === null || waitP95 > 2.5 * meanSEmp || rhoP95 >= 0.88) qStatus = "HEAVY_TAIL_WAIT_WARNING";
    else if (rhoMed >= 0.72 || cs2Med >= 2.0) qStatus = "ELEVATED_CONGESTION";

    return {
      inference_method: "scale_invariant_laplace_conjugate",
      num_servers: c,
      empirical_arrival_rate: roundN(meanArr, 6),
      arrival_dispersion_ca2: roundN(ca2, 4),
      empirical_mean_service_time: roundN(meanSEmp, 6),
      weibull_k_map: roundN(kHat, 4),
      weibull_k_median: roundN(kMed, 4),
      weibull_k_hdi95: [roundN(pct(kS, 0.025) || kHat, 4), roundN(pct(kS, 0.975) || kHat, 4)],
      weibull_scale_map: roundN(meanSEmp * etaHat, 6),
      service_cs2_median: roundN(cs2Med, 4),
      rho_median: roundN(rhoMed, 4),
      rho_p95: roundN(rhoP95, 4),
      rho_hdi95: [roundN(pct(rhoS, 0.025) || 0.0, 4), roundN(pct(rhoS, 0.975) || 0.0, 4)],
      p_saturation: roundN(pSat, 4),
      expected_wait_p50: waitP50 !== null ? roundN(waitP50, 6) : null,
      expected_wait_p95: waitP95 !== null ? roundN(waitP95, 6) : null,
      total_settlement_p50: totP50 !== null ? roundN(totP50, 6) : null,
      total_settlement_p95: totP95 !== null ? roundN(totP95, 6) : null,
      heavy_tail_vs_mmc_wait_multiplier: htMult,
      queue_regime_status: qStatus,
      attestation: "probabilistic_structural"
    };
  }

  // ============================================================================
  // LAYER 3: COUPLED OPERATING + TREASURY ALM ENGINE v2.0
  // ============================================================================

  function cholesky4x4(mat) {
    var n = mat.length;
    var L = [];
    for (var r = 0; r < n; r++) L.push(new Array(n).fill(0.0));
    for (var i = 0; i < n; i++) {
      for (var j = 0; j <= i; j++) {
        var s = 0.0;
        for (var k = 0; k < j; k++) s += L[i][k] * L[j][k];
        if (i === j) L[i][j] = Math.sqrt(Math.max(1e-12, mat[i][i] - s));
        else L[i][j] = (mat[i][j] - s) / L[j][j];
      }
    }
    return L;
  }

  function blendCrisisCorr(baseCorr, stressBlend, crisisRho) {
    var b = clamp(stressBlend, 0.0, 1.0);
    var cr = crisisRho === undefined ? 0.85 : crisisRho;
    var out = baseCorr.map(function (row) { return row.slice(); });
    for (var i = 0; i < 3; i++) {
      for (var j = 0; j < 3; j++) {
        if (i !== j) out[i][j] = (1.0 - b) * baseCorr[i][j] + b * Math.max(baseCorr[i][j], cr);
      }
    }
    return out;
  }

  function getNum(obj, key, defVal) {
    return (obj && obj[key] !== undefined && obj[key] !== null) ? Number(obj[key]) : defVal;
  }

  function evaluateOperatingShock(rawState, nSims, seed, returnWorldState, horizonWeeks, bayesianUpdates) {
    var N = nSims === undefined ? DEFAULT_N_SIMS : nSims;
    var sd = seed === undefined ? 42 : seed;
    var hWeeks = Math.max(4, Math.min(104, Math.floor(horizonWeeks === undefined ? HORIZON_WEEKS : horizonWeeks)));
    if (typeof N !== "number" || !Number.isInteger(N) || N < 50) {
      throw new Error("nSims must be an integer >= 50.");
    }

    var inflow0 = clamp(getNum(rawState, "weekly_inflow_cad", 1520.0), 50.0, 500000.0);
    var outflow0 = clamp(getNum(rawState, "weekly_essentials_cad", 1360.0), 50.0, 500000.0);
    var fgShare = clamp(getNum(rawState, "fuel_grocery_share", 0.30), 0.05, 0.85);
    var bCur = clamp(getNum(rawState, "liquid_reserve_cad", 2100.0), 0.0, 5000000.0);
    var tbillPct = clamp(getNum(rawState, "tbill_allocation_pct", 0.60), 0.0, 1.0);
    var shockPct = clamp(getNum(rawState, "fuel_freight_shock_pct", 0.25), 0.0, 1.50);
    var rateJump = clamp(getNum(rawState, "rate_rent_jump_weekly_cad", 45.0), 0.0, 50000.0);
    var incCv = clamp(getNum(rawState, "income_volatility_cv", 0.08), 0.0, 0.75);
    var pLate = clamp(getNum(rawState, "late_payout_prob_weekly", 0.05), 0.0, 0.50);
    var arShare = clamp(getNum(rawState, "ar_invoice_share", 0.42), 0.05, 0.90);
    var arBaseDelay = clamp(getNum(rawState, "ar_base_delay_weeks", 1.8), 0.5, 12.0);
    var arWeibullK = clamp(getNum(rawState, "ar_weibull_k", 0.85), WEIBULL_K_MIN, 4.0);
    var arQueueRho = clamp(getNum(rawState, "ar_queue_rho", 0.55), 0.05, 0.96);
    var creditDefRate = clamp(getNum(rawState, "credit_default_rate", 0.02), 0.0, 0.35);
    var pEmerg = clamp(getNum(rawState, "emergency_weekly_prob", 0.055), 0.0, 0.50);
    var weibullK = clamp(getNum(rawState, "weibull_k", 0.76), 0.40, 3.00);
    var wScale = clamp(getNum(rawState, "weibull_scale_cad", 440.0), 25.0, 250000.0);
    var opTailDf = clamp(getNum(rawState, "op_tail_df", 4.5), 2.6, 50.0);
    var rhoWw = clamp(getNum(rawState, "wrong_way_corr", 0.45), 0.0, 0.90);
    var tbillApy = clamp(getNum(rawState, "sovereign_tbill_apy", DEFAULT_TBILL_APY), 0.0, 0.25);
    var creditApr = clamp(getNum(rawState, "credit_line_apr", DEFAULT_CREDIT_LINE_APR), 0.0, 0.45);
    var regimeStress = clamp(getNum(rawState, "regime_stress_weight", 0.0), 0.0, 1.0);

    var bayesCfg = (bayesianUpdates !== undefined && bayesianUpdates !== null)
      ? bayesianUpdates
      : (rawState && rawState.bayesian_updates !== undefined && rawState.bayesian_updates !== null ? rawState.bayesian_updates : null);
    var bayesInfo = null;
    var lateBayesActive = false;
    var emergBayesActive = false;
    var samplePosterior = true;
    var lateA = 1.0, lateB = 1.0, emergA = 1.0, emergB = 1.0;
    var latePostMean = pLate, emergPostMean = pEmerg;
    var paramRngLate = null, paramRngEmerg = null;
    if (bayesCfg !== null) {
      bayesInfo = resolveLayer3BetaPosteriors(pLate, pEmerg, bayesCfg);
      samplePosterior = !!bayesInfo.sample_posterior;
      var lateCh = bayesInfo.channels.late_payout_prob_weekly;
      var emergCh = bayesInfo.channels.emergency_weekly_prob;
      lateBayesActive = !!lateCh.channel_active;
      emergBayesActive = !!emergCh.channel_active;
      lateA = Number(lateCh.alpha_post);
      lateB = Number(lateCh.beta_post);
      latePostMean = Number(lateCh.posterior_mean);
      emergA = Number(emergCh.alpha_post);
      emergB = Number(emergCh.beta_post);
      emergPostMean = Number(emergCh.posterior_mean);
      if (lateBayesActive && samplePosterior) {
        paramRngLate = createMulberry32((sd ^ BAYESIAN_LATE_SEED_XOR) >>> 0);
      }
      if (emergBayesActive && samplePosterior) {
        paramRngEmerg = createMulberry32((sd ^ BAYESIAN_EMERG_SEED_XOR) >>> 0);
      }
    }

    var rng = createMulberry32(sd);
    var baseMargin = inflow0 - outflow0;
    var fgBase = outflow0 * fgShare;
    var incStd = inflow0 * incCv;
    var invK = 1.0 / weibullK;
    var wCap = wScale * 50.0;

    var cs2Ar = weibullMoments(arWeibullK, 1.0).cs2;
    var arInvK = 1.0 / arWeibullK;
    var arGammaInv = 1.0 / Math.exp(lgamma(1.0 + arInvK));
    var congestionMult = 1.0 + Math.min(4.0, 0.25 * (1.0 + cs2Ar) * (arQueueRho / Math.max(0.04, 1.0 - arQueueRho)));
    var effArDelayScale = arBaseDelay * congestionMult * arGammaInv;

    var weeklyRf = Math.pow(1.0 + tbillApy, 1.0 / 52.0) - 1.0;
    var rEff = tbillPct * weeklyRf;
    var growth = 1.0 + rEff;
    var weeklyBorrow = Math.pow(1.0 + creditApr, 1.0 / 52.0) - 1.0;
    var borrowGrowth = 1.0 + weeklyBorrow;
    var discFactors = [];
    for (var d = 0; d < hWeeks; d++) discFactors.push(Math.pow(growth, -(d + 1)));

    var macroLoad = Math.min(0.92, rhoWw * (1.0 + 0.15 * regimeStress));
    var idioLoad = Math.sqrt(Math.max(0.0, 1.0 - macroLoad * macroLoad));

    var totE = 0.0, totR = 0.0, totI = 0.0, totW = 0.0;
    var totInvoicedLate = 0.0, totRecoveredInH = 0.0, totEndingAr = 0.0, totCreditDef = 0.0;
    var minBalances = [], shortfalls = [], reqBuffers = [], overdraftInterests = [], worldMacros = [], worldMacrosGauss = [];
    var weekMatrix = [];
    for (var wIdx = 0; wIdx <= hWeeks; wIdx++) weekMatrix.push([]);

    for (var s = 0; s < N; s++) {
      var zMacroGauss = rng.stdNormal();
      var zMacro;
      if (opTailDf >= 100.0) {
        zMacro = zMacroGauss;
      } else {
        var chi2M = rng.gamma(0.5 * opTailDf, 2.0);
        zMacro = (zMacroGauss / Math.sqrt(Math.max(1e-12, chi2M / opTailDf))) * Math.sqrt((opTailDf - 2.0) / opTailDf);
      }
      worldMacros.push(zMacro);
      worldMacrosGauss.push(zMacroGauss);

      var worldMult = Math.exp(Math.max(-0.60, Math.min(1.50, -0.14 * zMacro + 0.08 * rng.stdNormal())));
      var delayedRec = new Array(hWeeks + 22).fill(0.0);
      var cash = bCur, minC = bCur, discCum = 0.0, minDiscCum = 0.0, odInterest = 0.0;
      weekMatrix[0].push(bCur);

      var worldPLate;
      if (lateBayesActive) {
        var pLateWorld = paramRngLate !== null ? paramRngLate.beta(lateA, lateB) : latePostMean;
        var lateCap = Math.max(0.65, pLateWorld);
        worldPLate = Math.min(lateCap, pLateWorld * (1.0 + Math.max(0.0, -zMacro) * 0.25));
      } else {
        worldPLate = Math.min(0.65, pLate * (1.0 + Math.max(0.0, -zMacro) * 0.25));
      }
      var worldPEmerg = emergBayesActive
        ? (paramRngEmerg !== null ? paramRngEmerg.beta(emergA, emergB) : emergPostMean)
        : pEmerg;

      for (var t = 0; t < hWeeks; t++) {
        var pumpNoise = (rng.random() + rng.random()) * 0.02;
        var eDrag = fgBase * (shockPct * worldMult + pumpNoise);
        var rDrag = rateJump;

        var incNoise = 0.0;
        if (incStd > 0.0) {
          var epsT = rng.unitStudentT(opTailDf);
          incNoise = incStd * (macroLoad * (zMacro / Math.sqrt(hWeeks)) * 2.5 + idioLoad * epsT);
        }

        var lateDip = 0.0;
        if (rng.random() < worldPLate) {
          lateDip = arShare * inflow0;
          var badDebt = lateDip * creditDefRate;
          var recoverable = lateDip - badDebt;
          var uAr = Math.min(0.9999, Math.max(1e-6, rng.random()));
          var lagRaw = effArDelayScale * Math.pow(-Math.log(1.0 - uAr), arInvK);
          var lagW = Math.max(1, Math.min(20, Math.floor(lagRaw + 0.5)));
          totInvoicedLate += lateDip;
          totCreditDef += badDebt;
          if (t + lagW < hWeeks) {
            delayedRec[t + lagW] += recoverable;
            totRecoveredInH += recoverable;
          } else {
            totEndingAr += recoverable;
          }
        }

        var netInc = incNoise - lateDip + delayedRec[t];
        var iDrag = Math.max(0.0, -netInc);

        var wDrag = 0.0;
        if (rng.random() < worldPEmerg) {
          var u = Math.min(0.99998, Math.max(1e-6, rng.random()));
          wDrag = Math.min(wCap, wScale * Math.pow(-Math.log(1.0 - u), invK));
        }

        totE += eDrag; totR += rDrag; totI += iDrag; totW += wDrag;
        var dt = baseMargin + netInc - eDrag - rDrag - wDrag;
        discCum += discFactors[t] * dt;
        if (discCum < minDiscCum) minDiscCum = discCum;

        if (cash >= 0.0) {
          cash = cash * growth + dt;
        } else {
          odInterest += (-cash) * weeklyBorrow;
          cash = cash * borrowGrowth + dt;
        }

        if (cash < minC) minC = cash;
        weekMatrix[t + 1].push(cash);
      }
      minBalances.push(minC);
      shortfalls.push(Math.max(0.0, -minC));
      reqBuffers.push(Math.max(0.0, -minDiscCum));
      overdraftInterests.push(odInterest);
    }

    var asc = function (a, b) { return a - b; };
    var sfSorted = shortfalls.slice().sort(asc);
    var reqSorted = reqBuffers.slice().sort(asc);
    var minSorted = minBalances.slice().sort(asc);
    var odSorted = overdraftInterests.slice().sort(asc);

    var nRuin = minBalances.filter(function (m) { return m < 0.0; }).length;
    var pSf = nRuin / N;
    var tailIdx = Math.max(0, Math.floor(0.95 * N));
    var cvar95 = sfSorted.slice(tailIdx).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, N - tailIdx);
    var odCvar95 = odSorted.slice(tailIdx).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, N - tailIdx);

    var targetIdx = Math.min(N - 1, Math.round((1.0 - SAFETY_RUIN_CEILING) * N));
    var rawBStar = reqSorted[targetIdx];
    var bStar = rawBStar > 0.0 ? Math.ceil((rawBStar + 1.0) / 10.0) * 10.0 : 0.0;
    var bGap = Math.max(0.0, roundN(bStar - bCur, 2));

    var monthlyEss = Math.max(1.0, 4.0 * outflow0);
    var ruinPen = Math.min(55.0, pSf * 110.0);
    var tailPen = Math.min(25.0, 25.0 * (cvar95 / monthlyEss));
    var gapPen = bStar > 0.0 ? Math.min(20.0, 20.0 * (bGap / Math.max(1.0, bStar))) : 0.0;
    var score = roundN(Math.max(0.0, Math.min(100.0, 100.0 - (ruinPen + tailPen + gapPen))), 1);

    var dragKeys = [
      "energy_freight_pass_through",
      "rate_lease_renewal_step_up",
      "income_volatility_ar_queue_lag",
      "weibull_heavy_tail_repairs"
    ];
    var avgDrags = {
      energy_freight_pass_through: roundN(totE / N, 2),
      rate_lease_renewal_step_up: roundN(totR / N, 2),
      income_volatility_ar_queue_lag: roundN(totI / N, 2),
      weibull_heavy_tail_repairs: roundN(totW / N, 2)
    };
    var totDrag = dragKeys.reduce(function (acc, k) { return acc + avgDrags[k]; }, 0);
    var attrPct = {};
    if (totDrag > 1e-6) {
      var topK = dragKeys[0];
      var topVal = -1.0;
      var sumPct = 0.0;
      dragKeys.forEach(function (k) {
        var pv = roundN((avgDrags[k] / totDrag) * 100.0, 1);
        attrPct[k] = pv;
        sumPct += pv;
        if (pv > topVal) { topVal = pv; topK = k; }
      });
      var diff = roundN(100.0 - sumPct, 1);
      attrPct[topK] = roundN(attrPct[topK] + diff, 1);
    } else {
      dragKeys.forEach(function (k) { attrPct[k] = 25.0; });
    }

    var fanP05 = [], fanP50 = [], fanP95 = [];
    for (var wk = 0; wk <= hWeeks; wk++) {
      var ws = weekMatrix[wk].slice().sort(asc);
      fanP05.push(roundN(ws[Math.max(0, Math.floor(0.05 * N))], 2));
      fanP50.push(roundN(ws[Math.floor(N / 2)], 2));
      fanP95.push(roundN(ws[Math.min(N - 1, Math.floor(0.95 * N))], 2));
    }

    var tbillYield6m = roundN(bCur * tbillPct * (Math.pow(1.0 + tbillApy, hWeeks / 52.0) - 1.0), 2);
    var avgLateInv = totInvoicedLate / N;
    var avgRecH = totRecoveredInH / N;
    var avgEndAr = totEndingAr / N;
    var avgDef = totCreditDef / N;

    var res = {
      kernel_version: KERNEL_VERSION,
      horizon_weeks: hWeeks,
      n_sims: N,
      seed: sd,
      title: String((rawState && rawState.title) || "Custom Operating Scenario"),
      resilience_score_0_100: score,
      p_shortfall_6m: roundN(pSf, 4),
      p_shortfall_pct: roundN(pSf * 100.0, 2),
      cvar_95_shortfall_cad: roundN(cvar95, 2),
      overdraft_interest_cvar95_cad: roundN(odCvar95, 2),
      p05_min_cash_cad: roundN(minSorted[Math.max(0, Math.floor(0.05 * N))], 2),
      current_reserve_cad: roundN(bCur, 2),
      sovereign_buffer_b_star_cad: roundN(bStar, 2),
      buffer_gap_cad: bGap,
      weekly_savings_step_cad: roundN(bGap / hWeeks, 2),
      tbill_yield_6m_cad: tbillYield6m,
      sovereign_tbill_apy: roundN(tbillApy, 4),
      credit_line_apr: roundN(creditApr, 4),
      is_operating_sheltered: pSf <= SAFETY_RUIN_CEILING,
      ar_conservation_audit: {
        avg_deferred_invoiced_cad: roundN(avgLateInv, 2),
        avg_collected_in_horizon_cad: roundN(avgRecH, 2),
        avg_ending_ar_pipeline_cad: roundN(avgEndAr, 2),
        avg_credit_defaults_cad: roundN(avgDef, 2),
        conservation_residual_cad: roundN(avgLateInv - (avgRecH + avgEndAr + avgDef), 6),
        queue_congestion_multiplier: roundN(congestionMult, 3)
      },
      attribution_pct: attrPct,
      attribution_cad_6m: avgDrags,
      fan_chart_26w: { p05: fanP05, p50: fanP50, p95: fanP95 }
    };
    if (bayesInfo !== null) {
      res.bayesian_ledger = bayesInfo;
    }
    if (returnWorldState) {
      res._world_state = {
        world_macros: worldMacros,
        world_macros_gauss: worldMacrosGauss,
        operating_shortfalls: shortfalls,
        op_tail_df: opTailDf,
        wrong_way_corr: rhoWw,
        regime_stress_weight: regimeStress
      };
    }
    return res;
  }

  // --- Exact Student-t CDF / PPF / PDF ---
  function betacf(a, b, x) {
    var qab = a + b, qap = a + 1.0, qam = a - 1.0, c = 1.0;
    var d = 1.0 - qab * x / qap;
    if (Math.abs(d) < 1e-30) d = 1e-30;
    d = 1.0 / d;
    var h = d;
    for (var m = 1; m < 200; m++) {
      var m2 = 2 * m;
      var aa = m * (b - m) * x / ((qam + m2) * (a + m2));
      d = 1.0 + aa * d; if (Math.abs(d) < 1e-30) d = 1e-30;
      c = 1.0 + aa / c; if (Math.abs(c) < 1e-30) c = 1e-30;
      d = 1.0 / d; h *= d * c;
      aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2));
      d = 1.0 + aa * d; if (Math.abs(d) < 1e-30) d = 1e-30;
      c = 1.0 + aa / c; if (Math.abs(c) < 1e-30) c = 1e-30;
      d = 1.0 / d; var del = d * c; h *= del;
      if (Math.abs(del - 1.0) < 1e-14) break;
    }
    return h;
  }

  function betaincReg(a, b, x) {
    if (x <= 0) return 0;
    if (x >= 1) return 1;
    var bt = Math.exp(lgamma(a + b) - lgamma(a) - lgamma(b) + a * Math.log(x) + b * Math.log(1.0 - x));
    return x < (a + 1.0) / (a + b + 2.0) ? bt * betacf(a, b, x) / a : 1.0 - bt * betacf(b, a, 1.0 - x) / b;
  }

  function betaPpf(q, alpha, beta) {
    if (typeof q !== "number" || !Number.isFinite(q)) throw new Error("q must be a finite number in [0, 1].");
    if (alpha <= 0.0 || beta <= 0.0) throw new Error("Beta alpha and beta must be > 0.");
    if (q <= 0.0) return 0.0;
    if (q >= 1.0) return 1.0;
    var lo = 0.0, hi = 1.0;
    for (var i = 0; i < 64; i++) {
      var mid = 0.5 * (lo + hi);
      if (betaincReg(alpha, beta, mid) < q) lo = mid; else hi = mid;
    }
    return 0.5 * (lo + hi);
  }

  function computeBetaConjugatePosterior(opts) {
    var o = opts || {};
    var priorMean = o.prior_mean;
    var priorStrength = o.prior_strength_weeks === undefined ? DEFAULT_PRIOR_STRENGTH_WEEKS : o.prior_strength_weeks;
    var obsWeeks = o.observed_weeks === undefined ? 0 : o.observed_weeks;
    var obsEvents = o.observed_events === undefined ? 0.0 : o.observed_events;
    var eventHist = o.event_history === undefined ? null : o.event_history;
    var gamma = o.discount_factor === undefined ? DEFAULT_FORGETTING_FACTOR : o.discount_factor;

    if (typeof priorMean !== "number" || !Number.isFinite(priorMean) || priorMean < 0.0 || priorMean > 1.0) {
      throw new Error("prior_mean must lie in [0, 1], got " + String(priorMean));
    }
    if (typeof priorStrength !== "number" || !Number.isFinite(priorStrength) || priorStrength < 2.0 || priorStrength > 500.0) {
      throw new Error("prior_strength_weeks must lie in [2, 500], got " + String(priorStrength));
    }
    if (typeof gamma !== "number" || !Number.isFinite(gamma) || gamma <= 0.50 || gamma > 1.0) {
      throw new Error("discount_factor must lie in (0.5, 1.0], got " + String(gamma));
    }

    var p0 = Math.max(1e-4, Math.min(1.0 - 1e-4, priorMean));
    var alpha0 = Math.max(1e-3, p0 * priorStrength);
    var beta0 = Math.max(1e-3, (1.0 - p0) * priorStrength);

    var nObsRaw = 0, kObsRaw = 0.0, nEff = 0.0, kEff = 0.0, sourceKind = "aggregate_counts";
    if (eventHist !== null) {
      if (!Array.isArray(eventHist)) throw new Error("event_history must be an Array of binary values.");
      nObsRaw = eventHist.length;
      for (var idx = 0; idx < nObsRaw; idx++) {
        var rawY = eventHist[idx];
        var y;
        if (typeof rawY === "boolean") {
          y = rawY ? 1 : 0;
        } else if (typeof rawY === "number" && (rawY === 0 || rawY === 1)) {
          y = rawY;
        } else {
          throw new Error("event_history entries must be binary (0 or 1), got " + String(rawY));
        }
        var age = (nObsRaw - 1) - idx;
        var w = gamma < 1.0 ? Math.pow(gamma, age) : 1.0;
        nEff += w;
        if (y === 1) {
          kObsRaw += 1.0;
          kEff += w;
        }
      }
      sourceKind = "weekly_binary_history";
    } else {
      if (typeof obsWeeks !== "number" || !Number.isInteger(obsWeeks) || obsWeeks < 0) {
        throw new Error("observed_weeks must be a non-negative integer, got " + String(obsWeeks));
      }
      if (typeof obsEvents !== "number" || !Number.isFinite(obsEvents) || obsEvents < 0.0 || obsEvents > obsWeeks + 1e-9) {
        throw new Error("observed_events must satisfy 0 <= events <= observed_weeks.");
      }
      var kIn = Math.min(obsWeeks, obsEvents);
      nObsRaw = obsWeeks;
      kObsRaw = kIn;
      if (nObsRaw === 0) {
        nEff = 0.0;
        kEff = 0.0;
      } else if (gamma >= 1.0 - 1e-12) {
        nEff = nObsRaw;
        kEff = kIn;
      } else {
        nEff = (1.0 - Math.pow(gamma, nObsRaw)) / (1.0 - gamma);
        kEff = nEff * (kIn / nObsRaw);
      }
    }

    var alphaPost = alpha0 + kEff;
    var betaPost = beta0 + Math.max(0.0, nEff - kEff);
    var denom = alphaPost + betaPost;
    var postMean = alphaPost / denom;
    var postSd = Math.sqrt((alphaPost * betaPost) / (denom * denom * (denom + 1.0)));
    var ci90Lo = betaPpf(0.05, alphaPost, betaPost);
    var ci90Hi = betaPpf(0.95, alphaPost, betaPost);
    var priorWeightShare = (alpha0 + beta0) / denom;
    var empRate = nEff > 0.0 ? (kEff / nEff) : null;

    return {
      source_kind: sourceKind,
      observed_weeks: nObsRaw,
      observed_events: roundN(kObsRaw, 4),
      effective_weeks: roundN(nEff, 4),
      effective_events: roundN(kEff, 4),
      discount_factor: roundN(gamma, 4),
      prior_mean: roundN(priorMean, 6),
      prior_strength_weeks: roundN(priorStrength, 2),
      alpha_0: roundN(alpha0, 6),
      beta_0: roundN(beta0, 6),
      alpha_post: roundN(alphaPost, 6),
      beta_post: roundN(betaPost, 6),
      posterior_mean: roundN(postMean, 6),
      posterior_sd: roundN(postSd, 6),
      ci90_low: roundN(ci90Lo, 6),
      ci90_high: roundN(ci90Hi, 6),
      posterior_shift: roundN(postMean - priorMean, 6),
      prior_weight_share: roundN(priorWeightShare, 4),
      empirical_rate: empRate !== null ? roundN(empRate, 6) : null,
      channel_active: nObsRaw > 0
    };
  }

  function resolveLayer3BetaPosteriors(pLatePrior, pEmergPrior, bayesianUpdates) {
    if (!bayesianUpdates || typeof bayesianUpdates !== "object" || Array.isArray(bayesianUpdates)) {
      throw new Error("bayesian_updates must be a plain object.");
    }
    var baseN0 = bayesianUpdates.prior_strength_weeks === undefined ? DEFAULT_PRIOR_STRENGTH_WEEKS : Number(bayesianUpdates.prior_strength_weeks);
    var lateN0 = bayesianUpdates.late_prior_strength_weeks === undefined ? baseN0 : Number(bayesianUpdates.late_prior_strength_weeks);
    var emergN0 = bayesianUpdates.emergency_prior_strength_weeks === undefined ? baseN0 : Number(bayesianUpdates.emergency_prior_strength_weeks);
    var gamma = bayesianUpdates.discount_factor === undefined ? DEFAULT_FORGETTING_FACTOR : Number(bayesianUpdates.discount_factor);
    var samplePost = bayesianUpdates.sample_posterior === undefined ? true : !!bayesianUpdates.sample_posterior;
    var updLate = bayesianUpdates.update_late_payout === undefined ? true : !!bayesianUpdates.update_late_payout;
    var updEmerg = bayesianUpdates.update_emergency === undefined ? true : !!bayesianUpdates.update_emergency;

    var obsWksGlobal = bayesianUpdates.observed_weeks === undefined ? 0 : bayesianUpdates.observed_weeks;
    if (typeof obsWksGlobal !== "number" || !Number.isInteger(obsWksGlobal) || obsWksGlobal < 0) {
      throw new Error("observed_weeks must be a non-negative integer, got " + String(obsWksGlobal));
    }

    var lateHist = bayesianUpdates.late_payout_history === undefined ? null : bayesianUpdates.late_payout_history;
    var lateCnt = bayesianUpdates.late_payout_weeks === undefined ? null : bayesianUpdates.late_payout_weeks;
    var lateHasObs = updLate && ((lateHist !== null && lateHist.length > 0) || (lateCnt !== null && obsWksGlobal > 0));
    var postLate;
    if (updLate && lateHist !== null) {
      postLate = computeBetaConjugatePosterior({
        prior_mean: pLatePrior,
        prior_strength_weeks: lateN0,
        event_history: lateHist,
        discount_factor: gamma
      });
    } else if (lateHasObs) {
      postLate = computeBetaConjugatePosterior({
        prior_mean: pLatePrior,
        prior_strength_weeks: lateN0,
        observed_weeks: obsWksGlobal,
        observed_events: Number(lateCnt),
        discount_factor: gamma
      });
    } else {
      postLate = computeBetaConjugatePosterior({
        prior_mean: pLatePrior,
        prior_strength_weeks: lateN0,
        observed_weeks: 0,
        observed_events: 0.0,
        discount_factor: gamma
      });
    }

    var emergHist = bayesianUpdates.emergency_history === undefined ? null : bayesianUpdates.emergency_history;
    var emergCnt = bayesianUpdates.emergency_weeks === undefined ? null : bayesianUpdates.emergency_weeks;
    var emergHasObs = updEmerg && ((emergHist !== null && emergHist.length > 0) || (emergCnt !== null && obsWksGlobal > 0));
    var postEmerg;
    if (updEmerg && emergHist !== null) {
      postEmerg = computeBetaConjugatePosterior({
        prior_mean: pEmergPrior,
        prior_strength_weeks: emergN0,
        event_history: emergHist,
        discount_factor: gamma
      });
    } else if (emergHasObs) {
      postEmerg = computeBetaConjugatePosterior({
        prior_mean: pEmergPrior,
        prior_strength_weeks: emergN0,
        observed_weeks: obsWksGlobal,
        observed_events: Number(emergCnt),
        discount_factor: gamma
      });
    } else {
      postEmerg = computeBetaConjugatePosterior({
        prior_mean: pEmergPrior,
        prior_strength_weeks: emergN0,
        observed_weeks: 0,
        observed_events: 0.0,
        discount_factor: gamma
      });
    }

    var anyActive = !!(postLate.channel_active || postEmerg.channel_active);
    var maxObsWks = Math.max(postLate.observed_weeks, postEmerg.observed_weeks);
    var mode = !anyActive ? "cold_start_exact" : (samplePost ? "posterior_predictive_beta" : "plug_in_posterior_mean_beta");

    return {
      phase: "layer3_phase1_conjugate_beta",
      mode: mode,
      sample_posterior: samplePost,
      observed_weeks: maxObsWks,
      prior_strength_weeks: roundN(baseN0, 2),
      discount_factor: roundN(gamma, 4),
      cold_start_identical_to_fixed_engine: !anyActive,
      channels: {
        late_payout_prob_weekly: postLate,
        emergency_weekly_prob: postEmerg
      }
    };
  }

  function evaluatePosteriorPredictiveBStar(rawState, bayesianUpdates, nSims, seed, horizonWeeks) {
    var N = nSims === undefined ? DEFAULT_N_SIMS : nSims;
    var sd = seed === undefined ? 42 : seed;
    var hW = horizonWeeks === undefined ? HORIZON_WEEKS : horizonWeeks;
    var cleanState = Object.assign({}, rawState);
    delete cleanState.bayesian_updates;

    var coldRep = evaluateOperatingShock(cleanState, N, sd, false, hW, null);
    var fullCfg = Object.assign({}, bayesianUpdates, { sample_posterior: true });
    var fullRep = evaluateOperatingShock(cleanState, N, sd, false, hW, fullCfg);
    var ledger = fullRep.bayesian_ledger;

    var bCold = Number(coldRep.sovereign_buffer_b_star_cad);
    var bPost = Number(fullRep.sovereign_buffer_b_star_cad);
    var learningAttr;

    if (ledger.mode === "cold_start_exact") {
      learningAttr = {
        b_star_cold_start_cad: roundN(bCold, 2),
        b_star_plug_in_mean_cad: roundN(bCold, 2),
        b_star_posterior_predictive_cad: roundN(bPost, 2),
        total_b_star_shift_cad: 0.0,
        late_payout_channel_delta_cad: 0.0,
        emergency_channel_delta_cad: 0.0,
        interaction_residual_cad: 0.0,
        parameter_uncertainty_surcharge_cad: 0.0,
        dominant_learning_channel: "none_cold_start"
      };
    } else {
      var plugRep = evaluateOperatingShock(cleanState, N, sd, false, hW, Object.assign({}, fullCfg, { sample_posterior: false }));
      var bPlug = Number(plugRep.sovereign_buffer_b_star_cad);

      var lateRep = evaluateOperatingShock(cleanState, N, sd, false, hW, Object.assign({}, fullCfg, { update_late_payout: true, update_emergency: false }));
      var bLate = Number(lateRep.sovereign_buffer_b_star_cad);

      var emergRep = evaluateOperatingShock(cleanState, N, sd, false, hW, Object.assign({}, fullCfg, { update_late_payout: false, update_emergency: true }));
      var bEmerg = Number(emergRep.sovereign_buffer_b_star_cad);

      var totShift = roundN(bPost - bCold, 2);
      var dLate = roundN(bLate - bCold, 2);
      var dEmerg = roundN(bEmerg - bCold, 2);
      var inter = roundN(totShift - (dLate + dEmerg), 2);
      var uncSurcharge = roundN(bPost - bPlug, 2);
      var dom;
      if (Math.abs(dEmerg) > Math.abs(dLate)) dom = "emergency_weekly_prob";
      else if (Math.abs(dLate) > Math.abs(dEmerg)) dom = "late_payout_prob_weekly";
      else if (Math.abs(dLate) > 0.0) dom = "tied_late_and_emergency";
      else dom = "no_net_buffer_change";

      learningAttr = {
        b_star_cold_start_cad: roundN(bCold, 2),
        b_star_plug_in_mean_cad: roundN(bPlug, 2),
        b_star_posterior_predictive_cad: roundN(bPost, 2),
        total_b_star_shift_cad: totShift,
        late_payout_channel_delta_cad: dLate,
        emergency_channel_delta_cad: dEmerg,
        interaction_residual_cad: inter,
        parameter_uncertainty_surcharge_cad: uncSurcharge,
        dominant_learning_channel: dom
      };
    }

    var out = Object.assign({}, fullRep);
    out.learning_attribution = learningAttr;
    out.attestation = "probabilistic_structural";
    return out;
  }

  function evaluateBayesianSensitivityPanel(rawState, bayesianUpdates, priorStrengths, nSims, seed, horizonWeeks) {
    var strengths = priorStrengths || [["weak", 6.0], ["preset", 20.0], ["strong", 52.0]];
    var N = nSims === undefined ? DEFAULT_N_SIMS : nSims;
    var sd = seed === undefined ? 42 : seed;
    var hW = horizonWeeks === undefined ? HORIZON_WEEKS : horizonWeeks;
    var cleanState = Object.assign({}, rawState);
    delete cleanState.bayesian_updates;

    var rows = [], bVals = [], presetB = 0.0, presetPw = 1.0, obsWksResolved = 0;
    for (var i = 0; i < strengths.length; i++) {
      var label = strengths[i][0];
      var n0 = Number(strengths[i][1]);
      var cfg = Object.assign({}, bayesianUpdates, { prior_strength_weeks: n0 });
      delete cfg.late_prior_strength_weeks;
      delete cfg.emergency_prior_strength_weeks;
      var rep = evaluateOperatingShock(cleanState, N, sd, false, hW, cfg);
      var led = rep.bayesian_ledger;
      obsWksResolved = Math.max(obsWksResolved, Number(led.observed_weeks));
      var chL = led.channels.late_payout_prob_weekly;
      var chE = led.channels.emergency_weekly_prob;
      var bVal = Number(rep.sovereign_buffer_b_star_cad);
      bVals.push(bVal);
      var maxPw = Math.max(Number(chL.prior_weight_share), Number(chE.prior_weight_share));
      if (label === "preset") { presetB = bVal; presetPw = maxPw; }
      rows.push({
        prior_label: label,
        prior_strength_weeks: roundN(n0, 2),
        sovereign_buffer_b_star_cad: roundN(bVal, 2),
        p_shortfall_pct: rep.p_shortfall_pct,
        cvar_95_shortfall_cad: rep.cvar_95_shortfall_cad,
        late_payout_posterior_mean: chL.posterior_mean,
        late_payout_ci90: [chL.ci90_low, chL.ci90_high],
        emergency_posterior_mean: chE.posterior_mean,
        emergency_ci90: [chE.ci90_low, chE.ci90_high],
        max_prior_weight_share: roundN(maxPw, 4)
      });
    }

    if (presetB <= 0.0 && bVals.length > 0) {
      var midIdx = Math.floor(bVals.length / 2);
      presetB = bVals[midIdx];
      presetPw = rows[midIdx].max_prior_weight_share;
    }
    var spread = bVals.length > 0 ? roundN(Math.max.apply(null, bVals) - Math.min.apply(null, bVals), 2) : 0.0;
    var relSpread = roundN(spread / Math.max(1.0, presetB), 4);
    var flag = (presetPw >= 0.50 || relSpread >= 0.10) ? "PRIOR_DOMINATED_OR_SENSITIVE" : "DATA_ANCHORED";

    return {
      kernel_version: KERNEL_VERSION,
      observed_weeks: obsWksResolved,
      discount_factor: roundN(bayesianUpdates.discount_factor === undefined ? DEFAULT_FORGETTING_FACTOR : Number(bayesianUpdates.discount_factor), 4),
      scenarios: rows,
      b_star_spread_cad: spread,
      relative_spread: relSpread,
      sensitivity_flag: flag,
      attestation: "probabilistic_structural"
    };
  }

  function studentTCdf(t, df) {
    if (t === 0) return 0.5;
    var ib = 0.5 * betaincReg(0.5 * df, 0.5, df / (df + t * t));
    return t < 0 ? ib : 1.0 - ib;
  }

  function studentTPpf(q, df) {
    if (q <= 0 || q >= 1) throw new Error("q must lie in (0, 1)");
    if (q === 0.5) return 0.0;
    var target = q < 0.5 ? q : (1.0 - q);
    var lo = -250.0, hi = 0.0;
    for (var i = 0; i < 70; i++) {
      var mid = 0.5 * (lo + hi);
      if (studentTCdf(mid, df) < target) lo = mid; else hi = mid;
    }
    return q < 0.5 ? lo : -lo;
  }

  function studentTPdf(t, df) {
    var lc = lgamma(0.5 * (df + 1.0)) - lgamma(0.5 * df) - 0.5 * Math.log(df * Math.PI);
    return Math.exp(lc - 0.5 * (df + 1.0) * Math.log1p((t * t) / df));
  }

  function evaluatePortfolioAlmGate(params) {
    var p = params || {};
    var cap = clamp(getNum(p, "portfolio_cad", 100000.0), 1000.0, 1e9);
    var df = clamp(getNum(p, "df_tail", 3.8), 2.5, 50.0);
    var lossCapPct = clamp(getNum(p, "max_loss_budget_pct", 0.14), 0.02, 0.60);
    var opRes = clamp(getNum(p, "operating_liquid_reserve_cad", 9500.0), 0.0, 1e8);
    var bStar = clamp(getNum(p, "sovereign_buffer_b_star_cad", 9500.0), 0.0, 1e8);
    var tbillApy = clamp(getNum(p, "sovereign_tbill_apy", DEFAULT_TBILL_APY), 0.0, 0.25);
    var cRho = clamp(getNum(p, "crisis_corr_target", 0.85), 0.50, 0.98);
    var sd = p.seed === undefined ? 104729 : p.seed;
    var coupled = p.coupled_world_state || null;

    var rawW = p.raw_weights || [0.35, 0.35, 0.20, 0.10];
    if (!Array.isArray(rawW) || rawW.length !== 4 || rawW.some(function (x) { return typeof x !== "number" || x < 0; })) {
      throw new Error("raw_weights must be 4 non-negative sleeve weights.");
    }
    var wSum = rawW.reduce(function (a, b) { return a + b; }, 0);
    var w = wSum > 0 ? rawW.map(function (x) { return x / wSum; }) : [0, 0, 0, 1];

    var sleeves = ASSET_SLEEVES.map(function (s) { return Object.assign({}, s); });
    sleeves[3].mu_ann = tbillApy;

    var horizonYr = 0.5;
    var mu6m = 0.0, var6m = 0.0;
    var cov6m = [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]];
    for (var i = 0; i < 4; i++) {
      mu6m += w[i] * sleeves[i].mu_ann * horizonYr;
      for (var j = 0; j < 4; j++) {
        cov6m[i][j] = SLEEVE_CORR[i][j] * sleeves[i].vol_ann * sleeves[j].vol_ann * horizonYr;
        var6m += w[i] * w[j] * cov6m[i][j];
      }
    }
    var sigma6m = Math.sqrt(Math.max(1e-12, var6m));

    var regimeStress = coupled && coupled.regime_stress_weight ? Number(coupled.regime_stress_weight) : 0.0;
    var crisisCorr = blendCrisisCorr(SLEEVE_CORR, Math.max(0.65, regimeStress), cRho);
    var varCrisis6m = 0.0;
    for (var ci = 0; ci < 4; ci++) {
      for (var cj = 0; cj < 4; cj++) {
        varCrisis6m += w[ci] * w[cj] * crisisCorr[ci][cj] * sleeves[ci].vol_ann * sleeves[cj].vol_ann * horizonYr;
      }
    }
    var sigmaCrisis6m = Math.sqrt(Math.max(1e-12, varCrisis6m));

    var riskAttr = {};
    var topSleeve = sleeves[0].id, topRiskVal = -1.0, riskSum = 0.0;
    for (var ri = 0; ri < 4; ri++) {
      var mv = 0.0;
      for (var rj = 0; rj < 4; rj++) mv += cov6m[ri][rj] * w[rj];
      mv *= w[ri];
      var rp = roundN((mv / Math.max(1e-12, var6m)) * 100.0, 1);
      riskAttr[sleeves[ri].id] = rp;
      riskSum += rp;
      if (rp > topRiskVal) { topRiskVal = rp; topSleeve = sleeves[ri].id; }
    }
    riskAttr[topSleeve] = roundN(riskAttr[topSleeve] + roundN(100.0 - riskSum, 1), 1);

    var q = 0.01, z99 = -2.3263478740408408;
    var phiZ99 = Math.exp(-0.5 * z99 * z99) / Math.sqrt(2.0 * Math.PI);
    var gaussVar99Pct = Math.max(0.0, -(mu6m + sigma6m * z99));
    var gaussCvar99Pct = Math.max(0.0, -mu6m + sigma6m * (phiZ99 / q));

    var scaleT = sigma6m * Math.sqrt((df - 2.0) / df);
    var tq = studentTPpf(q, df);
    var ftq = studentTPdf(tq, df);
    var studVar99Pct = Math.max(0.0, -(mu6m + scaleT * tq));
    var studCvar99Pct = Math.max(0.0, -mu6m + scaleT * (ftq / q) * ((df + tq * tq) / (df - 1.0)));

    var scaleTCrisis = sigmaCrisis6m * Math.sqrt((df - 2.0) / df);
    var crisisCvar99Pct = Math.max(0.0, -mu6m + scaleTCrisis * (ftq / q) * ((df + tq * tq) / (df - 1.0)));
    var tailMultiplier = studCvar99Pct / Math.max(1e-9, gaussCvar99Pct);

    var jointStress = null;
    if (coupled && Array.isArray(coupled.world_macros) && coupled.world_macros.length > 0) {
      var macros = coupled.world_macros;
      var macrosGauss = Array.isArray(coupled.world_macros_gauss) ? coupled.world_macros_gauss : null;
      var opSfs = coupled.operating_shortfalls;
      var nW = macros.length;
      var rhoWw = clamp(getNum(coupled, "wrong_way_corr", 0.45), 0.0, 0.90);
      var cholBase = cholesky4x4(SLEEVE_CORR);
      var cholCrisis = cholesky4x4(crisisCorr);
      var vols6m = sleeves.map(function (s) { return s.vol_ann * Math.sqrt(horizonYr); });
      var mus6m = sleeves.map(function (s) { return s.mu_ann * horizonYr; });

      var rngP = createMulberry32(sd);
      var portLosses = [], jointLosses = [], indepJointLosses = [];
      var shift = Math.max(1, Math.floor((nW * 37) / 100));

      for (var idx = 0; idx < nW; idx++) {
        var zm = macros[idx];
        var zmNorm = (macrosGauss !== null && idx < macrosGauss.length) ? macrosGauss[idx] : zm;
        var chi2P = rngP.gamma(0.5 * df, 2.0);
        var tMix = Math.sqrt((df - 2.0) / Math.max(1e-12, chi2P));
        var inCrisis = (zm < -1.5) || (regimeStress >= 0.60);
        var L = inCrisis ? cholCrisis : cholBase;
        var idio0 = rngP.stdNormal();
        var zRaw = [
          rhoWw * zmNorm + Math.sqrt(Math.max(0.0, 1.0 - rhoWw * rhoWw)) * idio0,
          rngP.stdNormal(),
          rngP.stdNormal(),
          rngP.stdNormal()
        ];
        var portRet = 0.0;
        for (var si = 0; si < 4; si++) {
          var corrZ = 0.0;
          for (var sj = 0; sj <= si; sj++) corrZ += L[si][sj] * zRaw[sj];
          var shockI = si < 3 ? (corrZ * tMix) : corrZ;
          var sleeveRet = Math.max(-1.0, mus6m[si] + vols6m[si] * shockI);
          portRet += w[si] * sleeveRet;
        }
        var pLoss = Math.min(cap, Math.max(0.0, -portRet * cap));
        portLosses.push(pLoss);
        jointLosses.push(pLoss + opSfs[idx]);
        indepJointLosses.push(pLoss + opSfs[(idx + shift) % nW]);
      }

      var asc = function (a, b) { return a - b; };
      var tail99 = Math.max(0, Math.floor(0.99 * nW));
      var tail95 = Math.max(0, Math.floor(0.95 * nW));
      var plS = portLosses.slice().sort(asc);
      var jlS = jointLosses.slice().sort(asc);
      var ilS = indepJointLosses.slice().sort(asc);

      var mcPortCvar99 = plS.slice(tail99).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, nW - tail99);
      var jointCvar99 = jlS.slice(tail99).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, nW - tail99);
      var indepCvar99 = ilS.slice(tail99).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, nW - tail99);
      var jointCvar95 = jlS.slice(tail95).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, nW - tail95);
      var wwSurcharge = Math.max(0.0, jointCvar99 - indepCvar99);

      jointStress = {
        copula_model: "elliptical_student_t_limited_liability",
        n_coupled_worlds: nW,
        wrong_way_corr: roundN(rhoWw, 3),
        crisis_corr_target: roundN(cRho, 3),
        crisis_analytical_cvar99_pct: roundN(crisisCvar99Pct * 100.0, 2),
        mc_portfolio_cvar99_cad: roundN(mcPortCvar99, 2),
        max_single_world_portfolio_loss_cad: roundN(plS[plS.length - 1], 2),
        coupled_joint_cvar95_cad: roundN(jointCvar95, 2),
        coupled_joint_cvar99_cad: roundN(jointCvar99, 2),
        independent_joint_cvar99_cad: roundN(indepCvar99, 2),
        wrong_way_surcharge_cad: roundN(wwSurcharge, 2),
        wrong_way_multiplier: roundN(jointCvar99 / Math.max(1.0, indepCvar99), 3)
      };
    }

    var effTailCvarPct = regimeStress >= 0.50 ? Math.max(studCvar99Pct, crisisCvar99Pct) : studCvar99Pct;
    var volMax = Math.max(w[0], w[1], w[2]);
    var seatBuf = opRes >= bStar;
    var seatTail = effTailCvarPct <= lossCapPct;
    var seatConc = volMax <= 0.65;
    var gSplit = (gaussCvar99Pct <= lossCapPct) && (effTailCvarPct > lossCapPct);

    var belnapState = "", gateColor = "", gateReason = "";
    if (!seatBuf) {
      belnapState = "FALSE (HOLD — FUND OPERATING BUFFER B* FIRST)";
      gateColor = "red";
      gateReason = "Operating reserve ($" + Math.round(opRes).toLocaleString("en-US") + ") is below your 6-month Sovereign Buffer floor B* ($" + Math.round(bStar).toLocaleString("en-US") + "). Shelter working capital before taking market drawdown risk.";
    } else if (gSplit) {
      belnapState = "CONTRADICTORY (⊤ — GAUSSIAN ILLUSION QUARANTINE)";
      gateColor = "violet";
      gateReason = "A standard Normal spreadsheet claims 99% CVaR is safe (" + (gaussCvar99Pct * 100).toFixed(1) + "% <= " + (lossCapPct * 100).toFixed(1) + "% cap), while fat-tailed Student-t(df=" + df.toFixed(1) + ") CVaR breaches at " + (effTailCvarPct * 100).toFixed(1) + "% ($" + Math.round(effTailCvarPct * cap).toLocaleString("en-US") + "). Quarantined!";
    } else if (!seatTail || !seatConc) {
      belnapState = "FALSE (HOLD — EXCEEDS TAIL OR CONCENTRATION CAP)";
      gateColor = "amber";
      gateReason = "Heavy-tail 99% CVaR (" + (effTailCvarPct * 100).toFixed(1) + "%) or single-sleeve concentration (" + Math.round(volMax * 100) + "% vs 65% cap) exceeds policy limits.";
    } else {
      belnapState = "TRUE (PASS — WITHIN SIMULATED ALM & FAT-TAIL BUDGET)";
      gateColor = "green";
      gateReason = "Operating reserve covers B* ($" + Math.round(bStar).toLocaleString("en-US") + "), single-sleeve cap holds (" + Math.round(volMax * 100) + "%), and fat-tailed 99% CVaR (" + (effTailCvarPct * 100).toFixed(1) + "% / $" + Math.round(effTailCvarPct * cap).toLocaleString("en-US") + ") fits within your " + (lossCapPct * 100).toFixed(1) + "% simulated loss budget.";
    }

    var almScore = roundN(Math.max(0.0, Math.min(100.0,
      100.0 - (seatBuf ? 0.0 : 40.0) - Math.max(0.0, (effTailCvarPct - lossCapPct) * 220.0) - Math.max(0.0, (volMax - 0.65) * 100.0)
    )), 1);

    var normWeights = {};
    for (var wi = 0; wi < 4; wi++) normWeights[sleeves[wi].id] = roundN(w[wi], 4);

    return {
      kernel_version: KERNEL_VERSION,
      portfolio_cad: roundN(cap, 2),
      normalized_weights: normWeights,
      expected_return_6m_pct: roundN(mu6m * 100.0, 2),
      volatility_6m_pct: roundN(sigma6m * 100.0, 2),
      crisis_volatility_6m_pct: roundN(sigmaCrisis6m * 100.0, 2),
      gaussian_var99_cad: roundN(gaussVar99Pct * cap, 2),
      gaussian_cvar99_pct: roundN(gaussCvar99Pct * 100.0, 2),
      gaussian_cvar99_cad: roundN(gaussCvar99Pct * cap, 2),
      student_t_df: df,
      student_t_var99_cad: roundN(studVar99Pct * cap, 2),
      student_t_cvar99_pct: roundN(studCvar99Pct * 100.0, 2),
      student_t_cvar99_cad: roundN(studCvar99Pct * cap, 2),
      crisis_student_t_cvar99_pct: roundN(crisisCvar99Pct * 100.0, 2),
      crisis_student_t_cvar99_cad: roundN(crisisCvar99Pct * cap, 2),
      effective_tail_cvar99_pct: roundN(effTailCvarPct * 100.0, 2),
      fat_tail_cvar_multiplier: roundN(tailMultiplier, 3),
      coupled_wrong_way_stress: jointStress,
      risk_attribution_pct: riskAttr,
      alm_discipline_score_0_100: almScore,
      belnap_gate_state: belnapState,
      gate_color: gateColor,
      gate_reason: gateReason,
      seats: {
        operating_buffer_covered: seatBuf,
        fat_tail_cvar_within_budget: seatTail,
        concentration_within_65pct: seatConc,
        gaussian_illusion_triggered: gSplit
      },
      decision_support_notice: "Quantitative risk simulation output only; not registered investment, legal, or fiduciary advice."
    };
  }

  // ============================================================================
  // PART IV: ZERO-PII LEDGER CSV PARSER, 3-LAYER AUTO-CALIBRATOR & BACKTESTER
  // ============================================================================

  var MONTH_MAP = {
    jan: 1, feb: 2, mar: 3, apr: 4, may: 5, jun: 6,
    jul: 7, aug: 8, sep: 9, oct: 10, nov: 11, dec: 12
  };
  var FUEL_COGS_KEYS = [
    "fuel", "diesel", "gas", "freight", "shipping", "courier", "ups", "fedex",
    "dhl", "wholesale", "roast", "green bean", "bean", "flour", "dairy", "milk",
    "grocery", "produce", "inventory", "cogs", "sysco", "gfs", "supplier", "materials"
  ];
  var FIXED_DEBT_KEYS = [
    "rent", "lease", "mortgage", "loan", "interest", "insurance", "hydro",
    "utility", "utilities", "payroll", "wages", "salary", "tax", "cra", "irs"
  ];
  var REPAIR_CAPEX_KEYS = [
    "repair", "boiler", "hvac", "furnace", "plumb", "electric", "refriger",
    "reefer", "compressor", "tow", "emergency", "parts", "maintenance",
    "equipment", "overhaul", "service call", "breakdown", "chargeback",
    "dispute", "refund"
  ];

  function daysFromCivil(y, m, d) {
    var yr = y - (m <= 2 ? 1 : 0);
    var era = Math.floor((yr >= 0 ? yr : yr - 399) / 400);
    var yoe = yr - era * 400;
    var mp = m <= 2 ? m + 9 : m - 3;
    var doy = Math.floor((153 * mp + 2) / 5) + d - 1;
    var doe = yoe * 365 + Math.floor(yoe / 4) - Math.floor(yoe / 100) + doy;
    return era * 146097 + doe - 719468;
  }

  function civilFromDays(z) {
    var z0 = z + 719468;
    var era = Math.floor((z0 >= 0 ? z0 : z0 - 146096) / 146097);
    var doe = z0 - era * 146097;
    var yoe = Math.floor((doe - Math.floor(doe / 1460) + Math.floor(doe / 36524) - Math.floor(doe / 146096)) / 365);
    var y = yoe + era * 400;
    var doy = doe - (365 * yoe + Math.floor(yoe / 4) - Math.floor(yoe / 100));
    var mp = Math.floor((5 * doy + 2) / 153);
    var d = doy - Math.floor((153 * mp + 2) / 5) + 1;
    var m = mp < 10 ? mp + 3 : mp - 9;
    if (m <= 2) y += 1;
    return String(y).padStart(4, "0") + "-" + String(m).padStart(2, "0") + "-" + String(d).padStart(2, "0");
  }

  function isDigits(s) {
    return /^\d+$/.test(s);
  }

  function parseDateToEpochDay(raw) {
    var s = String(raw === undefined || raw === null ? "" : raw).trim().replace(/^["']+|["']+$/g, "");
    if (!s) return null;
    if (s.length >= 10 && (s[4] === "-" || s[4] === "/") && (s[7] === "-" || s[7] === "/") && isDigits(s.slice(0, 4))) {
      var y0 = parseInt(s.slice(0, 4), 10), m0 = parseInt(s.slice(5, 7), 10), d0 = parseInt(s.slice(8, 10), 10);
      if (y0 >= 1970 && y0 <= 2100 && m0 >= 1 && m0 <= 12 && d0 >= 1 && d0 <= 31) {
        return daysFromCivil(y0, m0, d0);
      }
    }
    var tok = s.split(" ")[0].split("T")[0];
    var sep = tok.indexOf("/") !== -1 ? "/" : (tok.indexOf("-") !== -1 ? "-" : "");
    if (sep) {
      var parts = tok.split(sep);
      if (parts.length === 3) {
        if (isDigits(parts[0]) && isDigits(parts[1]) && isDigits(parts[2])) {
          var a = parseInt(parts[0], 10), b = parseInt(parts[1], 10), c = parseInt(parts[2], 10);
          if (c < 100) c += 2000;
          if (a > 31 && b >= 1 && b <= 12 && c >= 1 && c <= 31) return daysFromCivil(a, b, c);
          if (c >= 1970 && c <= 2100) {
            if (a > 12 && b >= 1 && b <= 12) return daysFromCivil(c, b, a);
            if (a >= 1 && a <= 12 && b >= 1 && b <= 31) return daysFromCivil(c, a, b);
          }
        } else if (isDigits(parts[0]) && isDigits(parts[2]) && MONTH_MAP[parts[1].slice(0, 3).toLowerCase()]) {
          var dm = parseInt(parts[0], 10), mm = MONTH_MAP[parts[1].slice(0, 3).toLowerCase()], ym = parseInt(parts[2], 10);
          if (ym < 100) ym += 2000;
          if (ym >= 1970 && ym <= 2100 && dm >= 1 && dm <= 31) return daysFromCivil(ym, mm, dm);
        }
      }
    }
    var toks = s.replace(/,/g, " ").split(/\s+/).filter(Boolean);
    if (toks.length >= 3 && MONTH_MAP[toks[0].slice(0, 3).toLowerCase()] && isDigits(toks[1]) && isDigits(toks[2])) {
      var mn = MONTH_MAP[toks[0].slice(0, 3).toLowerCase()], dn = parseInt(toks[1], 10), yn = parseInt(toks[2], 10);
      if (yn >= 1970 && yn <= 2100 && dn >= 1 && dn <= 31) return daysFromCivil(yn, mn, dn);
    }
    return null;
  }

  function parseMoney(raw) {
    var s = String(raw === undefined || raw === null ? "" : raw).trim();
    if (!s || s === "-" || s === "--" || s === "N/A" || s === "n/a" || s === "null" || s === "None") return null;
    var neg = false;
    if (s[0] === "(" && s[s.length - 1] === ")") {
      neg = true;
      s = s.slice(1, -1).trim();
    }
    s = s.replace(/CA\$|US\$|CAD|USD|[\$€£,\s]/g, "");
    if (!s) return null;
    var v = Number(s);
    if (!Number.isFinite(v)) return null;
    return neg ? -Math.abs(v) : v;
  }

  function parseCsvRows(csvText) {
    var txt = String(csvText || "");
    if (txt.charCodeAt(0) === 0xFEFF) txt = txt.slice(1);
    var rows = [], row = [], cell = "";
    var inQuotes = false;
    for (var i = 0; i < txt.length; i++) {
      var ch = txt[i];
      if (inQuotes) {
        if (ch === '"') {
          if (i + 1 < txt.length && txt[i + 1] === '"') { cell += '"'; i++; continue; }
          inQuotes = false;
        } else {
          cell += ch;
        }
      } else {
        if (ch === '"') inQuotes = true;
        else if (ch === ",") { row.push(cell.trim()); cell = ""; }
        else if (ch === "\n") {
          row.push(cell.trim()); cell = "";
          if (row.some(function (c) { return c !== ""; })) rows.push(row);
          row = [];
        } else if (ch !== "\r") {
          cell += ch;
        }
      }
    }
    if (cell || row.length) {
      row.push(cell.trim());
      if (row.some(function (c) { return c !== ""; })) rows.push(row);
    }
    return rows;
  }

  var RECURRING_NON_REPAIR_KEYS = [
    "software", "saas", "subscription", "cloud", "hosting", "license", "licence",
    "membership", "retainer", "payroll", "insurance", "lease", "rent", "accounting"
  ];
  var HARD_EMERGENCY_KEYS = [
    "emergency", "hvac", "boiler", "furnace", "compressor", "hydraulic",
    "plumbing", "roof", "breakdown", "chargeback", "dispute", "water damage"
  ];

  function classifyOutflowBucket(descLower) {
    var i;
    var isRecurring = RECURRING_NON_REPAIR_KEYS.some(function (kw) { return descLower.indexOf(kw) !== -1; });
    var isHardEmerg = HARD_EMERGENCY_KEYS.some(function (kw) { return descLower.indexOf(kw) !== -1; });
    if (isHardEmerg || (!isRecurring && REPAIR_CAPEX_KEYS.some(function (kw) { return descLower.indexOf(kw) !== -1; }))) {
      return "repair";
    }
    for (i = 0; i < FUEL_COGS_KEYS.length; i++) if (descLower.indexOf(FUEL_COGS_KEYS[i]) !== -1) return "fuel_cogs";
    if (isRecurring || FIXED_DEBT_KEYS.some(function (kw) { return descLower.indexOf(kw) !== -1; })) return "fixed";
    return "other";
  }

  function findCol(headers, candidates) {
    var i, j;
    for (i = 0; i < candidates.length; i++) {
      for (j = 0; j < headers.length; j++) if (headers[j] === candidates[i]) return j;
    }
    for (i = 0; i < candidates.length; i++) {
      for (j = 0; j < headers.length; j++) if (headers[j].indexOf(candidates[i]) !== -1) return j;
    }
    return null;
  }

  function parseLedgerCsv(csvText) {
    var rows = parseCsvRows(csvText);
    if (rows.length < 3) throw new Error("CSV must contain a header row and at least 2 transaction rows.");

    var hdrIdx = 0;
    for (var hi = 0; hi < Math.min(8, rows.length - 1); hi++) {
      var low = rows[hi].map(function (c) { return c.toLowerCase().trim(); });
      var hasDate = low.some(function (c) { return c.indexOf("date") !== -1 || c.indexOf("created") !== -1; });
      var hasAmt = low.some(function (c) {
        return ["amount", "net", "debit", "credit", "withdrawal", "deposit", "inflow", "total", "cashflow"].some(function (k) { return c.indexOf(k) !== -1; });
      });
      if (hasDate && hasAmt) { hdrIdx = hi; break; }
    }

    var headers = rows[hdrIdx].map(function (c) { return c.toLowerCase().trim(); });
    var dataRows = rows.slice(hdrIdx + 1);

    var colDate = findCol(headers, ["created (utc)", "created", "invoicedate", "invoice date", "date", "posted date", "transaction date"]);
    var colAvail = findCol(headers, ["available on (utc)", "available_on", "available on", "fullypaidondate", "paid date", "settlement date", "due date"]);
    var colType = findCol(headers, ["transaction type", "type", "source", "category"]);
    var colDesc = findCol(headers, ["memo/description", "description", "memo", "account", "split", "name", "details"]);
    var colNet = findCol(headers, ["net", "net_cashflow", "net cashflow", "cashflow"]);
    var colAmt = findCol(headers, ["amount", "total"]);
    var colIn = findCol(headers, ["inflow", "deposit", "credit", "credits", "money in"]);
    var colOut = findCol(headers, ["outflow", "withdrawal", "debit", "debits", "money out"]);
    var colBal = findCol(headers, ["balance", "running balance", "ending balance"]);
    var piiCols = [];
    headers.forEach(function (h, idx) {
      if (["name", "customer", "vendor", "memo", "description", "account", "email", "card", "id"].some(function (k) { return h.indexOf(k) !== -1; })) {
        piiCols.push(idx);
      }
    });

    if (colDate === null) throw new Error("Could not detect a Date / Created column in CSV header.");

    var hasStripeSig = headers.some(function (h) { return h.indexOf("available") !== -1; }) && headers.some(function (h) { return h.indexOf("created") !== -1; });
    var hasXeroSig = headers.some(function (h) { return h.indexOf("fullypaidondate") !== -1 || h.indexOf("invoicedate") !== -1; });
    var hasQboSig = headers.some(function (h) { return h.indexOf("transaction type") !== -1 || h.indexOf("memo/description") !== -1 || h.indexOf("split") !== -1; });
    var hasInOut = colIn !== null && colOut !== null;

    var fmt = "SIMPLE_CASHFLOW";
    if (hasStripeSig) fmt = "STRIPE_BALANCE";
    else if (hasXeroSig) fmt = "XERO_INVOICES";
    else if (hasQboSig) fmt = "QUICKBOOKS_ONLINE";
    else if (hasInOut && (headers[colIn].indexOf("deposit") !== -1 || headers[colIn].indexOf("credit") !== -1)) fmt = "BANK_FEED";
    else if (hasInOut) fmt = "SIMPLE_CASHFLOW";
    else if (colBal !== null) fmt = "BANK_FEED";

    var stripeHasCharges = false;
    if (fmt === "STRIPE_BALANCE" && colType !== null) {
      for (var si = 0; si < dataRows.length; si++) {
        if (colType < dataRows[si].length) {
          var t0 = dataRows[si][colType].toLowerCase();
          if (t0 === "charge" || t0 === "payment" || t0 === "payment_intent") { stripeHasCharges = true; break; }
        }
      }
    }

    var parsedTx = [];
    var skippedTransfers = 0, duplicateRowsSkipped = 0, piiRedacted = 0;
    var seenRowSigs = Object.create(null);
    for (var ri = 0; ri < dataRows.length; ri++) {
      var r = dataRows[ri];
      if (colDate >= r.length) continue;
      var day = parseDateToEpochDay(r[colDate]);
      if (day === null) continue;
      var rowSig = r.map(function (c) { return String(c).trim().toLowerCase(); }).join("|");
      if (seenRowSigs[rowSig]) {
        duplicateRowsSkipped++;
        continue;
      }
      seenRowSigs[rowSig] = true;
      for (var pi = 0; pi < piiCols.length; pi++) {
        if (piiCols[pi] < r.length && r[piiCols[pi]] !== "") piiRedacted++;
      }
      var txType = (colType !== null && colType < r.length) ? r[colType].toLowerCase() : "";
      if (fmt === "STRIPE_BALANCE" && stripeHasCharges && (txType === "payout" || txType === "transfer" || txType === "payout_cancel")) {
        skippedTransfers++;
        continue;
      }
      var descParts = [];
      if (colDesc !== null && colDesc < r.length) descParts.push(r[colDesc].toLowerCase());
      if (txType) descParts.push(txType);
      var descLow = descParts.join(" ");

      var inflow = 0.0, outflow = 0.0;
      if (hasInOut) {
        var vi = colIn < r.length ? parseMoney(r[colIn]) : null;
        var vo = colOut < r.length ? parseMoney(r[colOut]) : null;
        inflow = (vi !== null && vi > 0.0) ? Math.abs(vi) : 0.0;
        outflow = (vo !== null && vo !== 0.0) ? Math.abs(vo) : 0.0;
        if (vi !== null && vi < 0.0) outflow += Math.abs(vi);
      } else {
        var valCol = (fmt === "STRIPE_BALANCE" && colNet !== null) ? colNet : (colAmt !== null ? colAmt : colNet);
        if (valCol === null || valCol >= r.length) continue;
        var v = parseMoney(r[valCol]);
        if (v === null) continue;
        if (v >= 0.0) inflow = v; else outflow = -v;
      }

      var settleDays = null;
      if (colAvail !== null && colAvail < r.length && inflow > 0.0) {
        var availDay = parseDateToEpochDay(r[colAvail]);
        if (availDay !== null && availDay >= day) settleDays = Math.max(1, availDay - day);
      }
      var balVal = (colBal !== null && colBal < r.length) ? parseMoney(r[colBal]) : null;
      var bucket = outflow > 0.0 ? classifyOutflowBucket(descLow) : "revenue";
      parsedTx.push({ day: day, inflow: inflow, outflow: outflow, bucket: bucket, settleDays: settleDays, bal: balVal, ord: ri });
    }

    if (parsedTx.length < 4) throw new Error("Only " + parsedTx.length + " valid dated transactions parsed; need at least 4.");
    parsedTx.sort(function (a, b) { return a.day !== b.day ? a.day - b.day : a.ord - b.ord; });

    var outlierDateRowsQuarantined = 0;
    if (parsedTx[parsedTx.length - 1].day - parsedTx[0].day > 365) {
      var midI = Math.floor(parsedTx.length / 2);
      var leftCut = 0;
      for (var li = midI - 1; li >= 0; li--) {
        if (parsedTx[li + 1].day - parsedTx[li].day > 365) { leftCut = li + 1; break; }
      }
      var rightCut = parsedTx.length;
      for (var qi = midI + 1; qi < parsedTx.length; qi++) {
        if (parsedTx[qi].day - parsedTx[qi - 1].day > 365) { rightCut = qi; break; }
      }
      if (leftCut > 0 || rightCut < parsedTx.length) {
        outlierDateRowsQuarantined = leftCut + (parsedTx.length - rightCut);
        parsedTx = parsedTx.slice(leftCut, rightCut);
      }
    }
    if (parsedTx.length < 4) throw new Error("Only " + parsedTx.length + " valid transactions remain after date-outlier quarantine; need >= 4.");

    var minDay = parsedTx[0].day;
    var maxDay = parsedTx[parsedTx.length - 1].day;
    var numWeeks = Math.floor((maxDay - minDay) / 7) + 1;
    if (numWeeks < 6) throw new Error("Ledger spans only " + numWeeks + " weeks; need >= 6 calendar weeks.");
    if (numWeeks > 520) throw new Error("Ledger spans " + numWeeks + " weeks (>10 years); trim export to <= 520 weeks.");

    var wIn = new Array(numWeeks).fill(0.0);
    var wOut = new Array(numWeeks).fill(0.0);
    var wFuel = new Array(numWeeks).fill(0.0);
    var wFixed = new Array(numWeeks).fill(0.0);
    var wRep = new Array(numWeeks).fill(0.0);
    var wInvCnt = new Array(numWeeks).fill(0);
    var directSettleDays = [], settleWeekIdx = [], repairEvents = [], repairWeeks = [];
    var latestBal = null;

    parsedTx.forEach(function (tx) {
      var w = Math.floor((tx.day - minDay) / 7);
      wIn[w] += tx.inflow;
      wOut[w] += tx.outflow;
      if (tx.inflow > 0.0) wInvCnt[w] += 1;
      if (tx.bucket === "fuel_cogs") wFuel[w] += tx.outflow;
      else if (tx.bucket === "fixed") wFixed[w] += tx.outflow;
      else if (tx.bucket === "repair") {
        wRep[w] += tx.outflow;
        repairEvents.push(roundN(tx.outflow, 2));
        repairWeeks.push(w);
      }
      if (tx.settleDays !== null) {
        directSettleDays.push(tx.settleDays);
        settleWeekIdx.push(w);
      }
      if (tx.bal !== null) latestBal = tx.bal;
    });

    var wNet = [], wDates = [];
    for (var wk = 0; wk < numWeeks; wk++) {
      wNet.push(roundN(wIn[wk] - wOut[wk], 2));
      wDates.push(civilFromDays(minDay + wk * 7));
      wIn[wk] = roundN(wIn[wk], 2);
      wOut[wk] = roundN(wOut[wk], 2);
      wFuel[wk] = roundN(wFuel[wk], 2);
      wFixed[wk] = roundN(wFixed[wk], 2);
      wRep[wk] = roundN(wRep[wk], 2);
    }

    return {
      detected_format: fmt,
      zero_pii_verified: true,
      pii_fields_redacted_count: piiRedacted,
      rows_parsed: parsedTx.length,
      skipped_internal_transfers: skippedTransfers,
      duplicate_rows_skipped: duplicateRowsSkipped,
      outlier_date_rows_quarantined: outlierDateRowsQuarantined,
      start_date: civilFromDays(minDay),
      end_date: civilFromDays(maxDay),
      num_weeks: numWeeks,
      weekly_dates: wDates,
      weekly_inflows: wIn,
      weekly_outflows: wOut,
      weekly_net: wNet,
      weekly_fuel_cogs: wFuel,
      weekly_fixed: wFixed,
      weekly_repairs: wRep,
      weekly_invoice_counts: wInvCnt,
      direct_settlement_days: directSettleDays,
      settlement_week_indices: settleWeekIdx,
      repair_events_cad: repairEvents,
      repair_week_indices: repairWeeks,
      latest_ending_balance_cad: latestBal !== null ? roundN(latestBal, 2) : null
    };
  }

  function runCyberstrideLight(series, burnIn) {
    var y = series.map(Number);
    var n = y.length;
    var bi = Math.min(Math.max(4, burnIn === undefined ? 6 : burnIn), Math.max(4, n - 3));
    if (n <= bi + 1) throw new Error("Need > " + (bi + 1) + " observations for regime filter, got " + n);

    var minY = Math.min.apply(null, y);
    var maxY = Math.max.apply(null, y);
    var shift = minY <= 0.0 ? (Math.abs(minY) + Math.max(1.0, 0.1 * (maxY - minY))) : 0.0;
    var yp = y.map(function (v) { return v + shift; });

    var diffs = [];
    for (var i = 0; i < bi - 1; i++) diffs.push(yp[i + 1] - yp[i]);
    var meanD = diffs.reduce(function (a, b) { return a + b; }, 0) / diffs.length;
    var var0 = diffs.reduce(function (acc, d) { return acc + Math.pow(d - meanD, 2); }, 0) / Math.max(1, diffs.length - 1);
    if (var0 <= 1e-12) var0 = Math.max(1e-6, Math.pow(0.05 * Math.max(Math.abs(yp[0]), 1.0), 2));

    var names = ["steady", "linear_trend", "exponential", "step_change", "transient"];
    var priors = [0.72, 0.09, 0.07, 0.08, 0.04];
    var trans = [
      [0.84, 0.04, 0.04, 0.04, 0.04],
      [0.05, 0.83, 0.04, 0.04, 0.04],
      [0.05, 0.04, 0.83, 0.04, 0.04],
      [0.14, 0.04, 0.02, 0.76, 0.04],
      [0.72, 0.04, 0.04, 0.08, 0.12]
    ];
    var configs = [
      [false, false, 0.97, 0.94, 1.0, 0.0],
      [false, true,  0.96, 0.94, 1.0, 0.0],
      [true,  true,  0.96, 0.94, 1.0, 0.0],
      [false, false, 0.95, 0.94, 1.0, 25.0],
      [false, false, 0.97, 0.94, 25.0, 0.0]
    ];
    var y0 = Math.max(Math.abs(yp[bi - 1]), 1e-6);
    var models = configs.map(function (cfg) {
      var bv = cfg[0] ? (var0 / (y0 * y0)) : var0;
      return {
        useLog: cfg[0], hasG: cfg[1], dl: cfg[2], dg: cfg[3], svm: cfg[5],
        m0: cfg[0] ? Math.log(y0) : yp[bi - 1], m1: 0.0,
        c00: bv * 10.0, c01: 0.0, c11: bv, vObs: bv * cfg[4]
      };
    });

    var priorLp = priors.map(Math.log);
    var logPost = priorLp.slice();
    var prevPost = priors.slice();
    var stepStreak = 0;
    var postHist = [];
    var vitDp = priorLp.map(function (lp) { return { sc: lp, path: [] }; });
    var fcSds = [];
    var linIdx = [0, 1, 3, 4];

    for (var t = bi; t < n; t++) {
      if (t > bi) {
        var snap = models.map(function (m) { return [m.m0, m.m1, m.c00, m.c01, m.c11]; });
        linIdx.forEach(function (ti) {
          var rawW = [], totW = 0.0;
          linIdx.forEach(function (si) {
            if (si === 3 && (ti === 0 || ti === 4) && stepStreak < 2) return;
            var wv = trans[si][ti] * prevPost[si];
            rawW.push([si, wv]);
            totW += wv;
          });
          if (totW <= 1e-12) return;
          var mixM0 = rawW.reduce(function (acc, p) { return acc + (p[1] / totW) * snap[p[0]][0]; }, 0.0);
          var mixC00 = rawW.reduce(function (acc, p) { return acc + (p[1] / totW) * (snap[p[0]][2] + Math.pow(snap[p[0]][0] - mixM0, 2)); }, 0.0);
          var sm0 = snap[ti][0], sm1 = snap[ti][1], sc00 = snap[ti][2];
          var eta = 0.85;
          var nm0 = (1.0 - eta) * sm0 + eta * mixM0;
          var nc00 = (1.0 - eta) * (sc00 + Math.pow(sm0 - nm0, 2)) + eta * (mixC00 + Math.pow(mixM0 - nm0, 2));
          models[ti].m0 = nm0;
          models[ti].c00 = Math.max(1e-12, Math.min(Math.max(models[ti].vObs * 30.0, sc00 * 4.0), nc00));
          if (models[ti].hasG) {
            var mixM1 = rawW.reduce(function (acc, p) { return acc + (p[1] / totW) * snap[p[0]][1]; }, 0.0);
            models[ti].m1 = (1.0 - eta) * sm1 + eta * mixM1;
          }
        });
      }

      var yt = yp[t];
      var lls = [0, 0, 0, 0, 0], sds = [0, 0, 0, 0, 0];
      for (var k = 0; k < 5; k++) {
        var m = models[k];
        var z, jac;
        if (m.useLog) {
          var sy = Math.max(yt, 1e-6);
          z = Math.log(sy);
          jac = -Math.log(sy);
        } else {
          z = yt;
          jac = 0.0;
        }
        var a0, a1, r00, r01, r11;
        if (m.hasG) {
          a0 = m.m0 + m.m1; a1 = m.m1;
          var g00 = m.c00 + 2.0 * m.c01 + m.c11;
          var g01 = m.c01 + m.c11;
          var g11 = m.c11;
          r00 = g00 / m.dl;
          r01 = g01 / Math.sqrt(m.dl * m.dg);
          r11 = g11 / m.dg;
        } else {
          a0 = m.m0; a1 = 0.0;
          r00 = (m.c00 / m.dl) + (m.svm * m.vObs);
          r01 = 0.0; r11 = m.c11;
        }
        var q = Math.max(r00 + m.vObs, 1e-12);
        var err = z - a0;
        lls[k] = -0.5 * (Math.log(2.0 * Math.PI * q) + (err * err) / q) + jac;
        var k0 = r00 / q, k1 = r01 / q;
        m.m0 = a0 + k0 * err;
        m.m1 = m.hasG ? (a1 + k1 * err) : 0.0;
        m.c00 = Math.max(1e-12, r00 - k0 * r00);
        m.c01 = m.hasG ? (r01 - k0 * r01) : 0.0;
        m.c11 = m.hasG ? Math.max(1e-12, r11 - k1 * r01) : r11;
        if (m.useLog) {
          var fvar = Math.max(0.0, (Math.exp(Math.min(q, 20.0)) - 1.0) * Math.exp(Math.min(2.0 * a0 + q, 160.0)));
          sds[k] = Math.sqrt(fvar);
        } else {
          sds[k] = Math.sqrt(q);
        }
      }

      for (var k2 = 0; k2 < 5; k2++) {
        var dec = priorLp[k2] + 0.92 * (logPost[k2] - priorLp[k2]);
        logPost[k2] = dec + lls[k2];
      }
      var mx = Math.max.apply(null, logPost);
      var sumE = 0.0;
      for (var k3 = 0; k3 < 5; k3++) sumE += Math.exp(logPost[k3] - mx);
      var normL = mx + Math.log(sumE);
      var post = logPost.map(function (lp) { return Math.exp(lp - normL); });
      prevPost = post;
      stepStreak = post[3] >= 0.40 ? (stepStreak + 1) : 0;
      postHist.push(post);
      var combSd = 0.0;
      for (var k4 = 0; k4 < 5; k4++) combSd += post[k4] * sds[k4];
      fcSds.push(combSd);

      var newDp = [];
      for (var toI = 0; toI < 5; toI++) {
        var bestSc = -Infinity, bestPath = [];
        for (var frJ = 0; frJ < 5; frJ++) {
          var sc = vitDp[frJ].sc + Math.log(trans[frJ][toI]) + lls[toI];
          if (sc > bestSc) { bestSc = sc; bestPath = vitDp[frJ].path.concat([toI]); }
        }
        newDp.push({ sc: bestSc, path: bestPath });
      }
      vitDp = newDp;
    }

    var bestVit = vitDp[0];
    for (var vi = 1; vi < 5; vi++) if (vitDp[vi].sc > bestVit.sc) bestVit = vitDp[vi];
    var bp = bestVit.path;
    var cps = [];
    for (var ci = 1; ci < bp.length; ci++) {
      if (bp[ci] !== bp[ci - 1]) {
        cps.push({ week_index: bi + ci, from_regime: names[bp[ci - 1]], to_regime: names[bp[ci]] });
      }
    }

    var tail = Math.min(6, postHist.length);
    var recP = {};
    var rawRecP = {};
    var domRecent = names[0], domVal = -1.0;
    for (var rk = 0; rk < 5; rk++) {
      var sm = 0.0;
      for (var tj = 0; tj < tail; tj++) sm += postHist[postHist.length - tail + tj][rk];
      var avg = sm / tail;
      rawRecP[names[rk]] = avg;
      recP[names[rk]] = roundN(avg, 4);
      if (avg > domVal) { domVal = avg; domRecent = names[rk]; }
    }
    var stepPressure = Math.min(1.0, rawRecP.step_change + 0.5 * rawRecP.transient);
    var recSd = fcSds.slice(fcSds.length - tail).reduce(function (a, b) { return a + b; }, 0) / Math.max(1, tail);
    var baseMean = y.slice(0, bi).reduce(function (a, b) { return a + b; }, 0) / bi;
    var recLen = Math.min(5, n);
    var recMean = y.slice(n - recLen).reduce(function (a, b) { return a + b; }, 0) / recLen;

    return {
      dominant_regime_recent: domRecent,
      recent_posteriors: recP,
      step_pressure: roundN(stepPressure, 4),
      changepoints: cps,
      baseline_mean: roundN(baseMean, 2),
      recent_mean: roundN(recMean, 2),
      recent_predictive_sd: roundN(recSd, 2)
    };
  }

  function calibrateAlmFromLedger(parsedLedger, opts) {
    var o = opts || {};
    var nTot = parsedLedger.num_weeks;
    var endW = (o.upto_week === undefined || o.upto_week === null) ? nTot : Math.min(nTot, Math.max(6, Math.floor(o.upto_week)));
    var seed = o.seed === undefined ? 42 : o.seed;

    var wIn = parsedLedger.weekly_inflows.slice(0, endW);
    var wOut = parsedLedger.weekly_outflows.slice(0, endW);
    var wNet = parsedLedger.weekly_net.slice(0, endW);
    var wFuel = parsedLedger.weekly_fuel_cogs.slice(0, endW);
    var wRep = parsedLedger.weekly_repairs.slice(0, endW);
    var wInvCnt = parsedLedger.weekly_invoice_counts.slice(0, endW);

    var csRes = runCyberstrideLight(wNet, Math.min(6, Math.max(4, Math.floor(endW / 4))));
    var stepPressure = csRes.step_pressure;

    var wOpOut = [], wOpNet = [];
    for (var i = 0; i < endW; i++) {
      var oo = Math.max(0.0, wOut[i] - wRep[i]);
      wOpOut.push(oo);
      wOpNet.push(wIn[i] - oo);
    }

    var recK = Math.min(10, Math.max(4, Math.floor(endW / 3)));
    var meanInAll = wIn.reduce(function (a, b) { return a + b; }, 0) / endW;
    var meanOutAll = wOpOut.reduce(function (a, b) { return a + b; }, 0) / endW;
    var meanInRec = wIn.slice(endW - recK).reduce(function (a, b) { return a + b; }, 0) / recK;
    var meanOutRec = wOpOut.slice(endW - recK).reduce(function (a, b) { return a + b; }, 0) / recK;
    var blend = stepPressure >= 0.35 ? 0.65 : 0.30;
    var estInflow = Math.max(50.0, (1.0 - blend) * meanInAll + blend * meanInRec);
    var estOutflow = Math.max(50.0, (1.0 - blend) * meanOutAll + blend * meanOutRec);

    var varIn = wIn.reduce(function (acc, x) { return acc + Math.pow(x - meanInAll, 2); }, 0) / Math.max(1, endW - 1);
    var sdIn = Math.sqrt(Math.max(0.0, varIn));
    var meanNetAll = wOpNet.reduce(function (a, b) { return a + b; }, 0) / endW;
    var varNet = wOpNet.reduce(function (acc, x) { return acc + Math.pow(x - meanNetAll, 2); }, 0) / Math.max(1, endW - 1);
    var sdNet = Math.sqrt(Math.max(0.0, varNet));
    var empCv = clamp(Math.max(sdIn, sdNet) / Math.max(estInflow, 1.0), 0.05, 0.60);
    var seDrift = sdNet / Math.sqrt(endW);

    var inferredDf = 4.5;
    if (sdNet > 1e-6 && endW >= 8) {
      var m4 = wOpNet.reduce(function (acc, x) { return acc + Math.pow((x - meanNetAll) / sdNet, 4); }, 0) / endW;
      inferredDf = clamp(4.0 + 6.0 / Math.max(0.2, m4 - 3.0), 3.2, 12.0);
    }

    var totOut = wOpOut.reduce(function (a, b) { return a + b; }, 0);
    var totFuel = wFuel.reduce(function (a, b) { return a + b; }, 0);
    var fgShare = clamp((totOut > 1e-6 && totFuel > 0.0) ? (totFuel / totOut) : 0.30, 0.08, 0.80);
    var shockPct = clamp(0.08 + 0.08 * stepPressure, 0.06, 0.22);
    var rateJump = Math.max(0.0, roundN(seDrift * (0.95 + 0.40 * stepPressure), 2));

    var repEvents = [];
    var rawReps = parsedLedger.repair_events_cad || [];
    var rawRepWks = parsedLedger.repair_week_indices || [];
    for (var ri = 0; ri < rawReps.length; ri++) {
      if (rawRepWks[ri] < endW && rawReps[ri] > 0.0) repEvents.push(rawReps[ri]);
    }
    if (repEvents.length < 2) {
      var medOut = wOut.slice().sort(function (a, b) { return a - b; })[Math.floor(endW / 2)];
      repEvents = [];
      wOut.forEach(function (x) {
        if (x > 1.65 * medOut && (x - 1.65 * medOut) > 50.0) repEvents.push(roundN(x - 1.65 * medOut, 2));
      });
    }

    var pEmerg, wScale, weibullK;
    if (repEvents.length > 0) {
      pEmerg = clamp(repEvents.length / endW, 0.025, 0.35);
      wScale = clamp(repEvents.reduce(function (a, b) { return a + b; }, 0) / repEvents.length, 50.0, 150000.0);
      if (repEvents.length >= 3) {
        var meanR = repEvents.reduce(function (a, b) { return a + b; }, 0) / repEvents.length;
        var normR = repEvents.map(function (x) { return x / meanR; });
        var bestU = Math.log(0.78), bestLp = -Infinity;
        for (var gi = 0; gi < 25; gi++) {
          var uTry = Math.log(0.45) + (Math.log(2.2) - Math.log(0.45)) * (gi / 24.0);
          var lpV = weibullProfileLogPost(uTry, normR).val;
          if (lpV > bestLp) { bestLp = lpV; bestU = uTry; }
        }
        weibullK = clamp(Math.exp(bestU), 0.45, 2.2);
      } else {
        weibullK = 0.78;
      }
    } else {
      pEmerg = 0.04;
      wScale = clamp(estOutflow * 0.14, 75.0, 50000.0);
      weibullK = 0.80;
    }

    var directDays = [];
    var rawDays = parsedLedger.direct_settlement_days || [];
    var rawDayWks = parsedLedger.settlement_week_indices || [];
    for (var di = 0; di < rawDays.length; di++) {
      if (rawDayWks[di] < endW && rawDays[di] > 0.0) directDays.push(rawDays[di]);
    }

    var arSource, qRes, arK, arRho, arBaseDelay, pLate;
    if (directDays.length >= 4) {
      arSource = "direct_invoice_settlement_dates";
      var sumInv = wInvCnt.reduce(function (a, b) { return a + b; }, 0);
      var arrSeries = sumInv > 0 ? wInvCnt.map(function (c) { return Math.max(1, c); }) : new Array(endW).fill(1);
      var meanArrWk = arrSeries.reduce(function (a, b) { return a + b; }, 0) / arrSeries.length;
      var meanDWk = (directDays.reduce(function (a, b) { return a + b; }, 0) / directDays.length) / 7.0;
      var estC = Math.max(2, Math.ceil(meanArrWk * meanDWk * 1.45));
      qRes = evaluateBayesianQueueMgc(arrSeries, directDays, {
        num_servers: estC, service_to_arrival_unit_scale: 1.0 / 7.0, n_posterior_draws: 1000, seed: seed
      });
      arK = clamp(qRes.weibull_k_median, WEIBULL_K_MIN, 3.5);
      arRho = clamp(qRes.rho_median, 0.15, 0.92);
      arBaseDelay = clamp(meanDWk, 0.5, 10.0);
      var gt21 = directDays.filter(function (d) { return d > 21.0; }).length;
      pLate = clamp((gt21 / directDays.length) * 0.35 + 0.04, 0.03, 0.35);
    } else {
      arSource = "inferred_inflow_lumpiness_proxy";
      var lowInWks = wIn.filter(function (x) { return x < 0.65 * meanInAll; }).length;
      pLate = clamp(lowInWks / endW, 0.03, 0.30);
      arK = empCv > 0.16 ? 0.85 : 1.05;
      arRho = clamp(0.35 + empCv * 1.2 + 0.15 * stepPressure, 0.25, 0.85);
      arBaseDelay = clamp(1.2 + empCv * 4.0, 1.0, 5.0);
      qRes = {
        inference_method: "inferred_inflow_lumpiness_proxy",
        weibull_k_median: roundN(arK, 4),
        rho_median: roundN(arRho, 4),
        service_cs2_median: roundN(weibullMoments(arK, 1.0).cs2, 4),
        p_saturation: 0.0,
        expected_wait_p50: roundN(arBaseDelay * 7.0, 2),
        expected_wait_p95: roundN(arBaseDelay * 7.0 * 2.2, 2),
        queue_regime_status: arRho >= 0.72 ? "ELEVATED_CONGESTION" : "STABLE_FLOW"
      };
    }

    var bCur;
    if (o.default_reserve_cad !== undefined && o.default_reserve_cad !== null) {
      bCur = Math.max(0.0, Number(o.default_reserve_cad));
    } else if ((o.upto_week === undefined || o.upto_week === null) && parsedLedger.latest_ending_balance_cad !== null) {
      bCur = Math.max(0.0, Number(parsedLedger.latest_ending_balance_cad));
    } else {
      bCur = roundN(estOutflow * 2.0, 2);
    }

    var calState = {
      preset_id: "ledger_" + parsedLedger.detected_format.toLowerCase(),
      title: "Auto-Calibrated " + parsedLedger.detected_format + " Ledger (" + endW + " Weeks)",
      entity_kind: "Calibrated Real Ledger",
      weekly_inflow_cad: roundN(estInflow, 2),
      weekly_essentials_cad: roundN(estOutflow, 2),
      fuel_grocery_share: roundN(fgShare, 4),
      liquid_reserve_cad: roundN(bCur, 2),
      tbill_allocation_pct: 0.60,
      fuel_freight_shock_pct: roundN(shockPct, 4),
      rate_rent_jump_weekly_cad: roundN(rateJump, 2),
      income_volatility_cv: roundN(empCv, 4),
      late_payout_prob_weekly: roundN(pLate, 4),
      ar_invoice_share: 0.40,
      ar_base_delay_weeks: roundN(arBaseDelay, 3),
      ar_weibull_k: roundN(arK, 4),
      ar_queue_rho: roundN(arRho, 4),
      credit_default_rate: 0.02,
      emergency_weekly_prob: roundN(pEmerg, 4),
      weibull_k: roundN(weibullK, 4),
      weibull_scale_cad: roundN(wScale, 2),
      op_tail_df: roundN(inferredDf, 2),
      wrong_way_corr: 0.45,
      sovereign_tbill_apy: DEFAULT_TBILL_APY,
      credit_line_apr: DEFAULT_CREDIT_LINE_APR,
      regime_stress_weight: roundN(stepPressure, 4)
    };

    var repWkSeen = Object.create(null);
    var repEvList = parsedLedger.repair_events_cad || [];
    var repWkIdxList = parsedLedger.repair_week_indices || [];
    for (var rwi = 0; rwi < repEvList.length; rwi++) {
      if (repWkIdxList[rwi] < endW && repEvList[rwi] > 0.0) repWkSeen[repWkIdxList[rwi]] = true;
    }
    var emergWksCnt = Object.keys(repWkSeen).length;
    if (emergWksCnt === 0 && repEvents.length > 0) {
      var medOutRef = wOut.slice().sort(function (a, b) { return a - b; })[Math.floor(endW / 2)];
      for (var woi = 0; woi < endW; woi++) {
        if (wOut[woi] > 1.65 * medOutRef && (wOut[woi] - 1.65 * medOutRef) > 50.0) emergWksCnt++;
      }
    }
    emergWksCnt = Math.min(endW, emergWksCnt);

    var lateWksCnt = 0;
    if (directDays.length >= 4) {
      var lateWkSeen = Object.create(null);
      var dsList = parsedLedger.direct_settlement_days || [];
      var swList = parsedLedger.settlement_week_indices || [];
      for (var dsi = 0; dsi < dsList.length; dsi++) {
        if (swList[dsi] < endW && dsList[dsi] > 21.0) lateWkSeen[swList[dsi]] = true;
      }
      lateWksCnt = Math.min(endW, Object.keys(lateWkSeen).length);
    } else {
      lateWksCnt = Math.min(endW, wIn.filter(function (x) { return x < 0.65 * meanInAll; }).length);
    }

    var bayesCounts = {
      observed_weeks: endW,
      late_payout_weeks: lateWksCnt,
      emergency_weeks: emergWksCnt,
      prior_strength_weeks: DEFAULT_PRIOR_STRENGTH_WEEKS,
      discount_factor: stepPressure >= 0.35 ? 0.94 : 1.0,
      neutral_prior_late_payout_prob: 0.07,
      neutral_prior_emergency_prob: 0.05
    };

    return {
      weeks_used: endW,
      ar_calibration_source: arSource,
      layer1_cyberstride: csRes,
      layer2_bayesian_queue: qRes,
      bayesian_observed_counts: bayesCounts,
      calibrated_alm_state: calState
    };
  }

  function replayRealizedCashPath(startBuffer, realizedNetWeeks) {
    var weeklyRf = Math.pow(1.0 + DEFAULT_TBILL_APY, 1.0 / 52.0) - 1.0;
    var growth = 1.0 + 0.60 * weeklyRf;
    var weeklyBorrow = Math.pow(1.0 + DEFAULT_CREDIT_LINE_APR, 1.0 / 52.0) - 1.0;
    var borrowGrowth = 1.0 + weeklyBorrow;

    var cash = startBuffer, minCash = startBuffer, discCum = 0.0, minDisc = 0.0;
    for (var i = 0; i < realizedNetWeeks.length; i++) {
      var dt = realizedNetWeeks[i];
      discCum += Math.pow(growth, -(i + 1)) * dt;
      if (discCum < minDisc) minDisc = discCum;
      cash = cash >= 0.0 ? (cash * growth + dt) : (cash * borrowGrowth + dt);
      if (cash < minCash) minCash = cash;
    }
    return { breached: minCash < 0.0, deficit: Math.max(0.0, -minCash), minNeeded: Math.max(0.0, -minDisc) };
  }

  function kupiecPofLr(nWindows, nBreaches) {
    if (nWindows <= 0) return { lr_stat: 0.0, passes_5pct_ceiling: true };
    var pHat = nBreaches / nWindows;
    if (pHat <= SAFETY_RUIN_CEILING) return { lr_stat: 0.0, passes_5pct_ceiling: true };
    var pC = Math.min(1.0 - 1e-12, Math.max(1e-12, pHat));
    var llNull = nBreaches * Math.log(SAFETY_RUIN_CEILING) + (nWindows - nBreaches) * Math.log(1.0 - SAFETY_RUIN_CEILING);
    var llAlt = nBreaches * Math.log(pC) + (nWindows - nBreaches) * Math.log(1.0 - pC);
    var lr = Math.max(0.0, -2.0 * (llNull - llAlt));
    return { lr_stat: roundN(lr, 3), passes_5pct_ceiling: lr <= 3.841 };
  }

  function runWalkforwardBacktest(csvOrLedger, opts) {
    var o = opts || {};
    var ledger = typeof csvOrLedger === "string" ? parseLedgerCsv(csvOrLedger) : csvOrLedger;
    var nWeeks = ledger.num_weeks;
    var wOut = ledger.weekly_outflows;
    var wNet = ledger.weekly_net;
    var wDates = ledger.weekly_dates;

    var hEval = (o.eval_horizon_weeks !== undefined && o.eval_horizon_weeks !== null)
      ? Math.floor(o.eval_horizon_weeks)
      : Math.min(26, Math.max(8, Math.floor(nWeeks / 3)));
    var trainMin = Math.min(Math.max(8, Math.floor(o.min_train_weeks === undefined ? 16 : o.min_train_weeks)), Math.max(8, nWeeks - hEval - 1));
    var step = Math.max(1, Math.floor(o.step_weeks === undefined ? 2 : o.step_weeks));
    var nSims = Math.max(100, Math.floor(o.n_sims === undefined ? 600 : o.n_sims));
    var seed = o.seed === undefined ? 42 : o.seed;

    if (nWeeks < trainMin + hEval) {
      throw new Error("Ledger has " + nWeeks + " weeks; need >= " + (trainMin + hEval) + " weeks.");
    }

    var origins = [];
    for (var t0 = trainMin; t0 <= nWeeks - hEval; t0 += step) origins.push(t0);

    var timeline = [];
    var stats = {
      naive_2wk: { breaches: 0, deficits: [], buffers: [] },
      gaussian_95: { breaches: 0, deficits: [], buffers: [] },
      unified_v2: { breaches: 0, deficits: [], buffers: [] },
      unified_v21_bayes: { breaches: 0, deficits: [], buffers: [] }
    };

    origins.forEach(function (orig) {
      var trainOut = wOut.slice(0, orig);
      var trainNet = wNet.slice(0, orig);
      var meanOut = trainOut.reduce(function (a, b) { return a + b; }, 0) / orig;
      var meanNet = trainNet.reduce(function (a, b) { return a + b; }, 0) / orig;
      var varNet = trainNet.reduce(function (acc, x) { return acc + Math.pow(x - meanNet, 2); }, 0) / Math.max(1, orig - 1);
      var sdNet = Math.sqrt(Math.max(0.0, varNet));

      var bNaive = roundN(2.0 * meanOut, 2);
      var bGauss = 0.0;
      for (var h = 1; h <= hEval; h++) {
        var reqH = -h * meanNet + 1.6448536269514722 * sdNet * Math.sqrt(h);
        if (reqH > bGauss) bGauss = reqH;
      }
      bGauss = bGauss > 0.0 ? Math.ceil((bGauss + 1.0) / 10.0) * 10.0 : 0.0;

      var cal = calibrateAlmFromLedger(ledger, { upto_week: orig, seed: seed + orig });
      var opV2 = evaluateOperatingShock(cal.calibrated_alm_state, nSims, seed + orig, false, hEval);
      var bV2 = opV2.sovereign_buffer_b_star_cad;

      var bc = cal.bayesian_observed_counts;
      var bayesState = Object.assign({}, cal.calibrated_alm_state, {
        late_payout_prob_weekly: bc.neutral_prior_late_payout_prob,
        emergency_weekly_prob: bc.neutral_prior_emergency_prob
      });
      var opV21 = evaluateOperatingShock(bayesState, nSims, seed + orig, false, hEval, bc);
      var bV21 = opV21.sovereign_buffer_b_star_cad;

      var futNet = wNet.slice(orig, orig + hEval);
      var rN = replayRealizedCashPath(bNaive, futNet);
      var rG = replayRealizedCashPath(bGauss, futNet);
      var rV = replayRealizedCashPath(bV2, futNet);
      var rB = replayRealizedCashPath(bV21, futNet);

      [["naive_2wk", bNaive, rN], ["gaussian_95", bGauss, rG], ["unified_v2", bV2, rV], ["unified_v21_bayes", bV21, rB]].forEach(function (item) {
        var key = item[0], buf = item[1], rep = item[2];
        if (rep.breached) stats[key].breaches += 1;
        stats[key].deficits.push(rep.deficit);
        stats[key].buffers.push(buf);
      });

      timeline.push({
        origin_week: orig,
        origin_date: wDates[orig],
        detected_regime: cal.layer1_cyberstride.dominant_regime_recent,
        step_pressure: cal.layer1_cyberstride.step_pressure,
        naive_2wk_buffer_cad: roundN(bNaive, 2),
        gaussian_95_buffer_cad: roundN(bGauss, 2),
        unified_v2_buffer_cad: roundN(bV2, 2),
        unified_v21_bayes_buffer_cad: roundN(bV21, 2),
        realized_needed_buffer_cad: roundN(rN.minNeeded, 2),
        naive_breached: rN.breached,
        gaussian_breached: rG.breached,
        unified_v2_breached: rV.breached,
        unified_v21_bayes_breached: rB.breached
      });
    });

    var nWin = origins.length;
    var summary = {};
    ["naive_2wk", "gaussian_95", "unified_v2", "unified_v21_bayes"].forEach(function (key) {
      var st = stats[key];
      var kup = kupiecPofLr(nWin, st.breaches);
      summary[key] = {
        windows_evaluated: nWin,
        breach_count: st.breaches,
        breach_rate_pct: roundN((st.breaches / nWin) * 100.0, 2),
        max_unfunded_deficit_cad: roundN(Math.max.apply(null, st.deficits), 2),
        avg_unfunded_deficit_cad: roundN(st.deficits.reduce(function (a, b) { return a + b; }, 0) / nWin, 2),
        avg_starting_buffer_cad: roundN(st.buffers.reduce(function (a, b) { return a + b; }, 0) / nWin, 2),
        kupiec_pof_lr: kup.lr_stat,
        passes_5pct_calibration: kup.passes_5pct_ceiling
      };
    });

    return {
      kernel_version: KERNEL_VERSION,
      detected_format: ledger.detected_format,
      zero_pii_verified: true,
      num_weeks_total: nWeeks,
      eval_horizon_weeks: hEval,
      min_train_weeks: trainMin,
      windows_evaluated: nWin,
      benchmarks: summary,
      timeline: timeline,
      full_ledger_calibration: calibrateAlmFromLedger(ledger, { upto_week: null, seed: seed }),
      attestation: "probabilistic_structural"
    };
  }

  function generateSampleLedgerCsv(sampleId) {
    var sid = sampleId || "qbo_winnipeg_roastery";
    var rng = createMulberry32(202603);
    var startDay = daysFromCivil(2025, 1, 6);
    var lines, w, j, u;

    if (sid === "stripe_b2b_merchant") {
      lines = ["id,Type,Created (UTC),Available On (UTC),Amount,Fee,Net,Currency,Description"];
      var txId = 1000;
      for (w = 0; w < 60; w++) {
        var baseDay = startDay + w * 7;
        var regimeMult = w >= 32 ? 0.78 : 1.0;
        var nCharges = 5 + Math.floor(rng.random() * 4);
        var wkNet = 0.0;
        for (j = 0; j < nCharges; j++) {
          txId += 1;
          var cDay = baseDay + (j % 6);
          u = Math.min(0.999, Math.max(1e-4, rng.random()));
          var lagDays = Math.max(2, Math.min(42, Math.floor((w >= 32 ? 7.0 : 3.5) * Math.pow(-Math.log(1.0 - u), 1.0 / 0.72) + 0.5)));
          var amt = roundN((1650.0 * regimeMult) * (0.75 + rng.random() * 0.55), 2);
          var fee = roundN(amt * 0.029 + 0.30, 2);
          var net = roundN(amt - fee, 2);
          wkNet += net;
          lines.push("txn_" + txId + ",charge," + civilFromDays(cDay) + " 14:15:00," + civilFromDays(cDay + lagDays) + " 09:00:00," +
            amt.toFixed(2) + "," + fee.toFixed(2) + "," + net.toFixed(2) + ",cad,Wholesale B2B subscription invoice");
        }
        txId += 1;
        var opCost = roundN(6800.0 + (w >= 30 ? 1150.0 : 0.0) + rng.random() * 450.0, 2);
        lines.push("txn_" + txId + ",adjustment," + civilFromDays(baseDay + 3) + " 16:00:00," + civilFromDays(baseDay + 3) + " 16:00:00," +
          (-opCost).toFixed(2) + ",0.00," + (-opCost).toFixed(2) + ",cad,Supplier wholesale freight and cloud payroll");
        if (w === 22 || w === 37 || w === 46) {
          txId += 1;
          var refAmt = roundN(2900.0 + rng.random() * 2400.0, 2);
          lines.push("txn_" + txId + ",refund," + civilFromDays(baseDay + 4) + " 11:20:00," + civilFromDays(baseDay + 4) + " 11:20:00," +
            (-refAmt).toFixed(2) + ",0.00," + (-refAmt).toFixed(2) + ",cad,Emergency chargeback dispute refund");
        }
        txId += 1;
        lines.push("po_" + txId + ",payout," + civilFromDays(baseDay + 5) + " 08:00:00," + civilFromDays(baseDay + 6) + " 08:00:00," +
          (-roundN(wkNet, 2)).toFixed(2) + ",0.00," + (-roundN(wkNet, 2)).toFixed(2) + ",cad,STRIPE PAYOUT TO BANK");
      }
      return lines.join("\n") + "\n";
    }

    if (sid === "bank_trades_contractor") {
      lines = ["Date,Description,Withdrawal,Deposit,Balance"];
      var bal = 12500.0;
      for (w = 0; w < 56; w++) {
        var d0 = startDay + w * 7;
        if (rng.random() > (w >= 28 ? 0.24 : 0.10)) {
          var dep = roundN((w < 30 ? 3400.0 : 3050.0) * (0.75 + rng.random() * 0.55), 2);
          bal = roundN(bal + dep, 2);
          lines.push(civilFromDays(d0 + 1) + ",Client progress invoice deposit,," + dep.toFixed(2) + "," + bal.toFixed(2));
        }
        var fuel = roundN((w < 26 ? 980.0 : 1380.0) + rng.random() * 220.0, 2);
        bal = roundN(bal - fuel, 2);
        lines.push(civilFromDays(d0 + 2) + ",Diesel fuel and building materials supplier," + fuel.toFixed(2) + ",," + bal.toFixed(2));
        var fixed = roundN(1420.0 + (w >= 28 ? 160.0 : 0.0), 2);
        bal = roundN(bal - fixed, 2);
        lines.push(civilFromDays(d0 + 4) + ",Shop lease insurance and utilities," + fixed.toFixed(2) + ",," + bal.toFixed(2));
        if (w === 16 || w === 33 || w === 44) {
          var rep = roundN(2650.0 + rng.random() * 2100.0, 2);
          bal = roundN(bal - rep, 2);
          lines.push(civilFromDays(d0 + 5) + ",Emergency truck compressor hydraulic repair," + rep.toFixed(2) + ",," + bal.toFixed(2));
        }
      }
      return lines.join("\n") + "\n";
    }

    lines = ["Date,Transaction Type,Num,Name,Memo/Description,Account,Amount,Paid Date"];
    var invNum = 2000;
    for (w = 0; w < 64; w++) {
      var dq = startDay + w * 7;
      var coldSnap = (w === 18);
      var beanHike = (w >= 28);
      var posRev = roundN((5600.0 * (coldSnap ? 0.58 : 1.0)) * (0.88 + rng.random() * 0.24), 2);
      lines.push(civilFromDays(dq + 1) + ",Sales Receipt,POS-" + (w + 1) + ",Walk-In Counter,Daily cafe espresso counter sales,Sales Revenue," +
        posRev.toFixed(2) + "," + civilFromDays(dq + 2));
      for (j = 0; j < 3; j++) {
        invNum += 1;
        u = Math.min(0.999, Math.max(1e-4, rng.random()));
        var lagScale = beanHike ? 24.0 : 14.0;
        var settle = Math.max(5, Math.min(68, Math.floor(lagScale * Math.pow(-Math.log(1.0 - u), 1.0 / 0.76) + 0.5)));
        var wRev = roundN(1320.0 * (0.80 + rng.random() * 0.45), 2);
        lines.push(civilFromDays(dq + j + 1) + ",Invoice,INV-" + invNum + ",Local Wholesale Account " + (j + 1) +
          ",Roasted coffee bean wholesale delivery,Accounts Receivable," + wRev.toFixed(2) + "," + civilFromDays(dq + j + 1 + settle));
      }
      var cogs = roundN((3450.0 * (beanHike ? 1.26 : 1.0)) + rng.random() * 280.0, 2);
      lines.push(civilFromDays(dq + 2) + ",Bill,B-" + (w + 1) + ",Prairie Green Bean Co,Green bean wholesale milk dairy freight,Cost of Goods Sold," + (-cogs).toFixed(2) + ",");
      var fixQ = roundN(4850.0 + (beanHike ? 260.0 : 0.0) + (coldSnap ? 220.0 : 0.0), 2);
      lines.push(civilFromDays(dq + 4) + ",Expense,E-" + (w + 1) + ",Osborne Landlord,Shop lease payroll wages hydro utilities,Operating Expenses," + (-fixQ).toFixed(2) + ",");
      if (w === 14 || w === 31 || w === 47) {
        var repQ = roundN(3800.0 + rng.random() * 3400.0, 2);
        lines.push(civilFromDays(dq + 5) + ",Expense,REP-" + (w + 1) + ",Winnipeg Mechanical,Emergency espresso boiler furnace HVAC repair,Repairs & Maintenance," + (-repQ).toFixed(2) + ",");
      }
    }
    return lines.join("\n") + "\n";
  }

  // Formula-injection-safe RFC-4180 CSV cell serializer
  function escapeCsvCell(val) {
    var s = String(val === undefined || val === null ? "" : val);
    if (/^[=+\-@\t\r]/.test(s)) s = "'" + s;
    if (/[",\r\n]/.test(s)) s = '"' + s.replace(/"/g, '""') + '"';
    return s;
  }

  return {
    KERNEL_VERSION: KERNEL_VERSION,
    HORIZON_WEEKS: HORIZON_WEEKS,
    DEFAULT_N_SIMS: DEFAULT_N_SIMS,
    DEFAULT_TBILL_APY: DEFAULT_TBILL_APY,
    DEFAULT_CREDIT_LINE_APR: DEFAULT_CREDIT_LINE_APR,
    SAFETY_RUIN_CEILING: SAFETY_RUIN_CEILING,
    DEFAULT_PRIOR_STRENGTH_WEEKS: DEFAULT_PRIOR_STRENGTH_WEEKS,
    DEFAULT_FORGETTING_FACTOR: DEFAULT_FORGETTING_FACTOR,
    ALADDIN_PRESETS: ALADDIN_PRESETS,
    ASSET_SLEEVES: ASSET_SLEEVES,
    SLEEVE_CORR: SLEEVE_CORR,
    createMulberry32: createMulberry32,
    lgamma: lgamma,
    weibullMoments: weibullMoments,
    erlangCWaitProb: erlangCWaitProb,
    allenCunneenWait: allenCunneenWait,
    evaluateBayesianQueueMgc: evaluateBayesianQueueMgc,
    evaluateOperatingShock: evaluateOperatingShock,
    betaPpf: betaPpf,
    computeBetaConjugatePosterior: computeBetaConjugatePosterior,
    evaluatePosteriorPredictiveBStar: evaluatePosteriorPredictiveBStar,
    evaluateBayesianSensitivityPanel: evaluateBayesianSensitivityPanel,
    evaluatePortfolioAlmGate: evaluatePortfolioAlmGate,
    studentTCdf: studentTCdf,
    studentTPpf: studentTPpf,
    studentTPdf: studentTPdf,
    parseDateToEpochDay: parseDateToEpochDay,
    parseMoney: parseMoney,
    parseCsvRows: parseCsvRows,
    parseLedgerCsv: parseLedgerCsv,
    runCyberstrideLight: runCyberstrideLight,
    calibrateAlmFromLedger: calibrateAlmFromLedger,
    runWalkforwardBacktest: runWalkforwardBacktest,
    generateSampleLedgerCsv: generateSampleLedgerCsv,
    escapeCsvCell: escapeCsvCell
  };
}));
