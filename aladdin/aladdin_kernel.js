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

  var KERNEL_VERSION = "2.0.0";
  var HORIZON_WEEKS = 26;
  var DEFAULT_N_SIMS = 2500;
  var DEFAULT_TBILL_APY = 0.0425;
  var DEFAULT_CREDIT_LINE_APR = 0.12;
  var SAFETY_RUIN_CEILING = 0.05;
  var WEIBULL_K_MIN = 0.30;
  var WEIBULL_K_MAX = 8.00;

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

  function evaluateOperatingShock(rawState, nSims, seed, returnWorldState) {
    var N = nSims === undefined ? DEFAULT_N_SIMS : nSims;
    var sd = seed === undefined ? 42 : seed;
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
    for (var d = 0; d < HORIZON_WEEKS; d++) discFactors.push(Math.pow(growth, -(d + 1)));

    var macroLoad = Math.min(0.92, rhoWw * (1.0 + 0.15 * regimeStress));
    var idioLoad = Math.sqrt(Math.max(0.0, 1.0 - macroLoad * macroLoad));

    var totE = 0.0, totR = 0.0, totI = 0.0, totW = 0.0;
    var totInvoicedLate = 0.0, totRecoveredInH = 0.0, totEndingAr = 0.0, totCreditDef = 0.0;
    var minBalances = [], shortfalls = [], reqBuffers = [], overdraftInterests = [], worldMacros = [];
    var weekMatrix = [];
    for (var wIdx = 0; wIdx <= HORIZON_WEEKS; wIdx++) weekMatrix.push([]);

    for (var s = 0; s < N; s++) {
      var zMacro = rng.unitStudentT(opTailDf);
      worldMacros.push(zMacro);

      var worldMult = Math.exp(Math.max(-0.60, Math.min(1.50, -0.14 * zMacro + 0.08 * rng.stdNormal())));
      var delayedRec = new Array(HORIZON_WEEKS + 22).fill(0.0);
      var cash = bCur, minC = bCur, discCum = 0.0, minDiscCum = 0.0, odInterest = 0.0;
      weekMatrix[0].push(bCur);

      var worldPLate = Math.min(0.65, pLate * (1.0 + Math.max(0.0, -zMacro) * 0.25));

      for (var t = 0; t < HORIZON_WEEKS; t++) {
        var pumpNoise = (rng.random() + rng.random()) * 0.02;
        var eDrag = fgBase * (shockPct * worldMult + pumpNoise);
        var rDrag = rateJump;

        var incNoise = 0.0;
        if (incStd > 0.0) {
          var epsT = rng.unitStudentT(opTailDf);
          incNoise = incStd * (macroLoad * (zMacro / Math.sqrt(HORIZON_WEEKS)) * 2.5 + idioLoad * epsT);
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
          if (t + lagW < HORIZON_WEEKS) {
            delayedRec[t + lagW] += recoverable;
            totRecoveredInH += recoverable;
          } else {
            totEndingAr += recoverable;
          }
        }

        var netInc = incNoise - lateDip + delayedRec[t];
        var iDrag = Math.max(0.0, -netInc);

        var wDrag = 0.0;
        if (rng.random() < pEmerg) {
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
    for (var wk = 0; wk <= HORIZON_WEEKS; wk++) {
      var ws = weekMatrix[wk].slice().sort(asc);
      fanP05.push(roundN(ws[Math.max(0, Math.floor(0.05 * N))], 2));
      fanP50.push(roundN(ws[Math.floor(N / 2)], 2));
      fanP95.push(roundN(ws[Math.min(N - 1, Math.floor(0.95 * N))], 2));
    }

    var tbillYield6m = roundN(bCur * tbillPct * (Math.pow(1.0 + tbillApy, 0.5) - 1.0), 2);
    var avgLateInv = totInvoicedLate / N;
    var avgRecH = totRecoveredInH / N;
    var avgEndAr = totEndingAr / N;
    var avgDef = totCreditDef / N;

    var res = {
      kernel_version: KERNEL_VERSION,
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
      weekly_savings_step_cad: roundN(bGap / HORIZON_WEEKS, 2),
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
    if (returnWorldState) {
      res._world_state = {
        world_macros: worldMacros,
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
        var chi2P = rngP.gamma(0.5 * df, 2.0);
        var tMix = Math.sqrt((df - 2.0) / Math.max(1e-12, chi2P));
        var inCrisis = (zm < -1.5) || (regimeStress >= 0.60);
        var L = inCrisis ? cholCrisis : cholBase;
        var idio0 = rngP.stdNormal();
        var zRaw = [
          rhoWw * zm + Math.sqrt(Math.max(0.0, 1.0 - rhoWw * rhoWw)) * idio0,
          rngP.stdNormal(),
          rngP.stdNormal(),
          rngP.stdNormal()
        ];
        var portRet = 0.0;
        for (var si = 0; si < 4; si++) {
          var corrZ = 0.0;
          for (var sj = 0; sj <= si; sj++) corrZ += L[si][sj] * zRaw[sj];
          var shockI = si < 3 ? (corrZ * tMix) : corrZ;
          portRet += w[si] * (mus6m[si] + vols6m[si] * shockI);
        }
        var pLoss = Math.max(0.0, -portRet * cap);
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
        n_coupled_worlds: nW,
        wrong_way_corr: roundN(rhoWw, 3),
        crisis_corr_target: roundN(cRho, 3),
        crisis_analytical_cvar99_pct: roundN(crisisCvar99Pct * 100.0, 2),
        mc_portfolio_cvar99_cad: roundN(mcPortCvar99, 2),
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
    evaluatePortfolioAlmGate: evaluatePortfolioAlmGate,
    studentTCdf: studentTCdf,
    studentTPpf: studentTPpf,
    studentTPdf: studentTPdf,
    escapeCsvCell: escapeCsvCell
  };
}));
