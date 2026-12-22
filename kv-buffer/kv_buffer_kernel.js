/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
 *
 * SOVEREIGN MEMORY BUFFER B* FOR LLM KV-CACHE EVICTION & REWORK (`kv_buffer_kernel.js`)
 * Attestation: probabilistic_structural | Bit-Exact Companion to `llm_kv_buffer_bstar.py`
 *
 * Runs identically in Browser (`window.SweetbrierKvBuffer`) and Node.js (`require('./kv_buffer_kernel.js')`).
 * Zero external packages, zero network calls, zero `eval`, zero PII.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SweetbrierKvBuffer = factory();
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var KERNEL_VERSION = "1.0.0-kv-buffer-bstar";
  var BYTES_PER_GB = 1073741824.0;

  var BELNAP_RED = "RED";
  var BELNAP_GREY = "GREY";
  var BELNAP_EMPTY = "EMPTY";
  var BELNAP_CONFLICT = "CONFLICT";

  var TIER_1_LIVE_POSTERIOR = "TIER_1_LIVE_POSTERIOR";
  var TIER_2_INFRABAYESIAN_CREDAL = "TIER_2_INFRABAYESIAN_CREDAL";
  var TIER_3_WARMUP_SHRINKAGE = "TIER_3_WARMUP_SHRINKAGE";
  var TIER_4_PRIOR_ONLY = "TIER_4_PRIOR_ONLY";

  var PRIOR_ARRIVAL_ESS_REQ = 24.0;
  var PRIOR_GEN_ESS = 4.0;
  var WEIBULL_K_MIN = 0.35;
  var WEIBULL_K_MAX = 4.00;
  var TTFT_CAP_SEC = 180.0;
  var MAX_HEADROOM_FRAC = 0.70;
  var SWEEP_STEPS = 28;

  var ALLOWED_PAYLOAD_KEYS = {
    preset_id: true,
    kv_pool_gb: true,
    b_gb: true,
    kv_bytes_per_token: true,
    max_batch_c: true,
    prefill_tok_per_s: true,
    decode_tok_per_s: true,
    single_stream_tok_per_s: true,
    lambda_req_per_sec: true,
    prompt_tokens_mean: true,
    gen_tokens_mean: true,
    weibull_k: true,
    ttft_sla_sec: true,
    thrash_risk_ceiling: true,
    p_del_bounds: true,
    forgetting_gamma: true,
    window_duration_sec: true,
    observed_arrival_counts: true,
    observed_gen_tokens: true,
    n_draws: true,
    seed: true
  };

  var KV_PRESETS = {
    h100_80gb_cot_surge: {
      preset_id: "h100_80gb_cot_surge",
      label: "H100 80GB - Heavy CoT Reasoning Surge",
      hardware_note: "1x H100 80GB HBM3 (~24 GB KV pool, 32B/70B GQA FP8/BF16)",
      kv_pool_gb: 24.0,
      default_b_gb: 0.0,
      kv_bytes_per_token: 262144,
      max_batch_c: 48,
      prefill_tok_per_s: 24000.0,
      decode_tok_per_s: 2600.0,
      single_stream_tok_per_s: 95.0,
      lambda_req_per_sec: 0.53,
      prompt_tokens_mean: 2048.0,
      gen_tokens_mean: 1450.0,
      weibull_k: 0.68,
      ttft_sla_sec: 3.5,
      thrash_risk_ceiling: 0.05,
      p_del_bounds: [0.00, 0.12],
      forgetting_gamma: 0.88,
      window_duration_sec: 10.0
    },
    a100_4x80gb_enterprise_rag: {
      preset_id: "a100_4x80gb_enterprise_rag",
      label: "4xA100 320GB - Enterprise Long-Prompt RAG",
      hardware_note: "4x A100 80GB TP=4 (~120 GB KV pool, 70B FP16 long-context RAG)",
      kv_pool_gb: 120.0,
      default_b_gb: 0.0,
      kv_bytes_per_token: 327680,
      max_batch_c: 64,
      prefill_tok_per_s: 48000.0,
      decode_tok_per_s: 4200.0,
      single_stream_tok_per_s: 85.0,
      lambda_req_per_sec: 1.05,
      prompt_tokens_mean: 8192.0,
      gen_tokens_mean: 1200.0,
      weibull_k: 0.88,
      ttft_sla_sec: 4.0,
      thrash_risk_ceiling: 0.05,
      p_del_bounds: [0.00, 0.10],
      forgetting_gamma: 0.90,
      window_duration_sec: 10.0
    },
    edge_32gb_local_node: {
      preset_id: "edge_32gb_local_node",
      label: "32GB Sovereign Local Node (Farato-Brikama / Workstation)",
      hardware_note: "1x 32GB Local Node (~8 GB KV pool, 14B-32B quantized edge serving)",
      kv_pool_gb: 8.0,
      default_b_gb: 0.0,
      kv_bytes_per_token: 196608,
      max_batch_c: 24,
      prefill_tok_per_s: 6000.0,
      decode_tok_per_s: 680.0,
      single_stream_tok_per_s: 60.0,
      lambda_req_per_sec: 0.21,
      prompt_tokens_mean: 1536.0,
      gen_tokens_mean: 1200.0,
      weibull_k: 0.80,
      ttft_sla_sec: 3.5,
      thrash_risk_ceiling: 0.05,
      p_del_bounds: [0.00, 0.12],
      forgetting_gamma: 0.85,
      window_duration_sec: 10.0
    },
    custom: {
      preset_id: "custom",
      label: "Custom LLM Inference Node",
      hardware_note: "User-configured KV HBM pool, arrival load, and CoT tail",
      kv_pool_gb: 24.0,
      default_b_gb: 0.0,
      kv_bytes_per_token: 262144,
      max_batch_c: 32,
      prefill_tok_per_s: 18000.0,
      decode_tok_per_s: 2200.0,
      single_stream_tok_per_s: 85.0,
      lambda_req_per_sec: 0.55,
      prompt_tokens_mean: 2048.0,
      gen_tokens_mean: 1200.0,
      weibull_k: 0.85,
      ttft_sla_sec: 2.5,
      thrash_risk_ceiling: 0.05,
      p_del_bounds: [0.00, 0.10],
      forgetting_gamma: 0.88,
      window_duration_sec: 10.0
    }
  };

  function roundN(val, decimals) {
    var factor = Math.pow(10.0, decimals);
    var res = val >= 0.0
      ? Math.floor(val * factor + 0.5) / factor
      : Math.ceil(val * factor - 0.5) / factor;
    return res === 0 ? 0.0 : res;
  }

  function fmtFixed(val, decimals) {
    var r = roundN(val, decimals);
    if (r === 0) r = 0.0;
    return r.toFixed(decimals);
  }

  function lgammaLanczos(z) {
    var p = [
      0.99999999999980993,
      676.5203681218851,
      -1259.1392167224028,
      771.32342877765313,
      -176.61502916214059,
      12.507343278686905,
      -0.13857109526572012,
      9.9843695780195716e-6,
      1.5056327351493116e-7
    ];
    if (z < 0.5) {
      return Math.log(Math.PI) - Math.log(Math.sin(Math.PI * z)) - lgammaLanczos(1.0 - z);
    }
    var zm = z - 1.0;
    var x = p[0];
    for (var i = 1; i < 9; i++) {
      x += p[i] / (zm + i);
    }
    var t = zm + 7.5;
    return 0.5 * Math.log(2.0 * Math.PI) + (zm + 0.5) * Math.log(t) - t + Math.log(x);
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
        if (shape <= 0.0 || sc <= 0.0) {
          throw new Error("Gamma shape and scale must be > 0.");
        }
        if (shape < 1.0) {
          var u0 = Math.max(1e-12, rng.random());
          return rng.gamma(shape + 1.0, sc) * Math.pow(u0, 1.0 / shape);
        }
        var d = shape - (1.0 / 3.0);
        var c = 1.0 / Math.sqrt(9.0 * d);
        for (var attempt = 0; attempt < 100000; attempt++) {
          var x = rng.stdNormal();
          var v = 1.0 + c * x;
          if (v <= 0.0) continue;
          v = v * v * v;
          var u = Math.max(1e-12, rng.random());
          var x2 = x * x;
          if (u < 1.0 - 0.0331 * x2 * x2) return d * v * sc;
          if (Math.log(u) < 0.5 * x2 + d * (1.0 - v + Math.log(v))) return d * v * sc;
        }
        return d * sc;
      }
    };
    return rng;
  }

  function sortedQuantile(sortedVals, q) {
    var n = sortedVals.length;
    if (n === 0) return 0.0;
    if (n === 1) return sortedVals[0];
    var pos = Math.max(0.0, Math.min(1.0, q)) * (n - 1);
    var lo = Math.floor(pos);
    var hi = Math.min(n - 1, lo + 1);
    var frac = pos - lo;
    return sortedVals[lo] * (1.0 - frac) + sortedVals[hi] * frac;
  }

  function weibullMoments(k, scale) {
    if (k <= 0.0 || scale <= 0.0) {
      throw new Error("Weibull k and scale must be > 0.");
    }
    var lg1 = lgammaLanczos(1.0 + 1.0 / k);
    var g1 = Math.exp(lg1);
    var mean = scale * g1;
    var cs2, m3Ratio;
    if (k <= 0.15) {
      cs2 = 100.0;
      m3Ratio = 500.0;
    } else {
      var lg2 = lgammaLanczos(1.0 + 2.0 / k);
      var ratio2 = Math.exp(Math.min(30.0, lg2 - 2.0 * lg1));
      cs2 = Math.max(0.0, ratio2 - 1.0);
      var lg3 = lgammaLanczos(1.0 + 3.0 / k);
      m3Ratio = Math.min(500.0, Math.exp(Math.min(12.0, lg3 - 3.0 * lg1)));
    }
    return [mean, cs2, m3Ratio];
  }

  function erlangCWaitProb(numServers, rho) {
    if (numServers < 1) throw new Error("numServers must be >= 1.");
    if (rho <= 0.0) return 0.0;
    if (rho >= 1.0) return 1.0;
    var a = numServers * rho;
    var logTerms = [0.0];
    for (var k = 1; k < numServers; k++) {
      logTerms.push(logTerms[logTerms.length - 1] + Math.log(a) - Math.log(k));
    }
    var logCTerm = logTerms[logTerms.length - 1] + Math.log(a) - Math.log(numServers) - Math.log(1.0 - rho);
    var mx = logCTerm;
    for (var i = 0; i < logTerms.length; i++) {
      if (logTerms[i] > mx) mx = logTerms[i];
    }
    var denom = Math.exp(logCTerm - mx);
    for (var j = 0; j < logTerms.length; j++) {
      denom += Math.exp(logTerms[j] - mx);
    }
    return Math.exp(logCTerm - mx) / denom;
  }

  function allenCunneenWait(numServers, rho, meanS, cs2, ca2) {
    var ca = ca2 === undefined ? 1.0 : ca2;
    if (rho <= 0.0) return 0.0;
    if (rho >= 0.995) return Infinity;
    var pw = erlangCWaitProb(numServers, rho);
    return (pw / (numServers * (1.0 - rho))) * meanS * 0.5 * (ca + cs2);
  }

  function escapeAsciiJsonString(str) {
    return JSON.stringify(str).replace(/[\u0080-\uffff]/g, function (ch) {
      return "\\u" + ("0000" + ch.charCodeAt(0).toString(16)).slice(-4);
    });
  }

  function canonicalJson(obj) {
    if (obj === null || typeof obj !== "object") {
      if (typeof obj === "string") return escapeAsciiJsonString(obj);
      if (typeof obj === "number" && obj === 0) return "0";
      return JSON.stringify(obj);
    }
    if (Array.isArray(obj)) {
      return "[" + obj.map(canonicalJson).join(",") + "]";
    }
    var keys = Object.keys(obj).sort();
    var parts = [];
    for (var i = 0; i < keys.length; i++) {
      var k = keys[i];
      if (obj[k] === undefined) continue;
      parts.push(escapeAsciiJsonString(k) + ":" + canonicalJson(obj[k]));
    }
    return "{" + parts.join(",") + "}";
  }

  function sha256HexAsync(text) {
    if (typeof crypto !== "undefined" && crypto.subtle) {
      var data = new TextEncoder().encode(text);
      return crypto.subtle.digest("SHA-256", data).then(function (buf) {
        var bytes = new Uint8Array(buf);
        var hex = "";
        for (var i = 0; i < bytes.length; i++) {
          hex += ("00" + bytes[i].toString(16)).slice(-2);
        }
        return hex;
      });
    }
    if (typeof require === "function") {
      var nodeCrypto = require("crypto");
      return Promise.resolve(nodeCrypto.createHash("sha256").update(text, "utf8").digest("hex"));
    }
    return Promise.resolve("webcrypto-unavailable");
  }

  function requireNonBoolInt(val, name, lo, hi) {
    if (typeof val !== "number" || !Number.isInteger(val)) {
      throw new Error(name + " must be an integer (not bool), got " + String(val));
    }
    if (val < lo || (hi !== undefined && hi !== null && val > hi)) {
      throw new Error(name + " out of range [" + lo + ", " + hi + "]: " + val);
    }
    return val;
  }

  function requireFiniteFloat(val, name, lo, hi) {
    if (typeof val !== "number" || !Number.isFinite(val)) {
      throw new Error(name + " must be a finite number (not bool), got " + String(val));
    }
    if (val < lo || val > hi) {
      throw new Error(name + " must be in [" + lo + ", " + hi + "], got " + val);
    }
    return val;
  }

  function validateAndParseConfig(payload) {
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      throw new Error("payload must be an object.");
    }
    var keys = Object.keys(payload);
    for (var k = 0; k < keys.length; k++) {
      if (!ALLOWED_PAYLOAD_KEYS[keys[k]]) {
        throw new Error("Node 0 Zero-PII violation: forbidden payload field " + keys[k]);
      }
    }

    var presetId = String(payload.preset_id === undefined ? "h100_80gb_cot_surge" : payload.preset_id);
    if (!KV_PRESETS[presetId]) {
      throw new Error("Unknown preset_id=" + presetId);
    }
    var preset = KV_PRESETS[presetId];

    var kvPoolGb = requireFiniteFloat(payload.kv_pool_gb === undefined ? preset.kv_pool_gb : payload.kv_pool_gb, "kv_pool_gb", 1.0, 2048.0);
    var maxBGb = MAX_HEADROOM_FRAC * kvPoolGb;
    var bGb = requireFiniteFloat(payload.b_gb === undefined ? preset.default_b_gb : payload.b_gb, "b_gb", 0.0, maxBGb + 1e-9);
    bGb = Math.min(bGb, maxBGb);

    var kvBytesPerToken = requireNonBoolInt(payload.kv_bytes_per_token === undefined ? preset.kv_bytes_per_token : payload.kv_bytes_per_token, "kv_bytes_per_token", 1024, 16777216);
    var maxBatchC = requireNonBoolInt(payload.max_batch_c === undefined ? preset.max_batch_c : payload.max_batch_c, "max_batch_c", 1, 2048);
    var prefillTokPerS = requireFiniteFloat(payload.prefill_tok_per_s === undefined ? preset.prefill_tok_per_s : payload.prefill_tok_per_s, "prefill_tok_per_s", 100.0, 1e7);
    var decodeTokPerS = requireFiniteFloat(payload.decode_tok_per_s === undefined ? preset.decode_tok_per_s : payload.decode_tok_per_s, "decode_tok_per_s", 10.0, 1e6);
    var singleStreamTokPerS = requireFiniteFloat(
      payload.single_stream_tok_per_s === undefined ? preset.single_stream_tok_per_s : payload.single_stream_tok_per_s,
      "single_stream_tok_per_s",
      1.0,
      decodeTokPerS
    );
    var lambdaReqPerSec = requireFiniteFloat(payload.lambda_req_per_sec === undefined ? preset.lambda_req_per_sec : payload.lambda_req_per_sec, "lambda_req_per_sec", 0.001, 1000.0);
    var promptTokensMean = requireFiniteFloat(payload.prompt_tokens_mean === undefined ? preset.prompt_tokens_mean : payload.prompt_tokens_mean, "prompt_tokens_mean", 16.0, 262144.0);
    var genTokensMean = requireFiniteFloat(payload.gen_tokens_mean === undefined ? preset.gen_tokens_mean : payload.gen_tokens_mean, "gen_tokens_mean", 16.0, 131072.0);
    var weibullK = requireFiniteFloat(payload.weibull_k === undefined ? preset.weibull_k : payload.weibull_k, "weibull_k", WEIBULL_K_MIN, WEIBULL_K_MAX);
    var ttftSlaSec = requireFiniteFloat(payload.ttft_sla_sec === undefined ? preset.ttft_sla_sec : payload.ttft_sla_sec, "ttft_sla_sec", 0.05, 120.0);
    var thrashRiskCeiling = requireFiniteFloat(payload.thrash_risk_ceiling === undefined ? preset.thrash_risk_ceiling : payload.thrash_risk_ceiling, "thrash_risk_ceiling", 0.005, 0.50);

    var pBoundsRaw = payload.p_del_bounds === undefined ? preset.p_del_bounds : payload.p_del_bounds;
    if (!Array.isArray(pBoundsRaw) || pBoundsRaw.length !== 2) {
      throw new Error("p_del_bounds must be a 2-element array [p_L, p_U].");
    }
    var pDelLo = requireFiniteFloat(pBoundsRaw[0], "p_del_bounds[0]", 0.0, 0.65);
    var pDelHi = requireFiniteFloat(pBoundsRaw[1], "p_del_bounds[1]", pDelLo, 0.65);

    var forgettingGamma = requireFiniteFloat(payload.forgetting_gamma === undefined ? preset.forgetting_gamma : payload.forgetting_gamma, "forgetting_gamma", 0.70, 1.00);
    var windowDurationSec = requireFiniteFloat(payload.window_duration_sec === undefined ? preset.window_duration_sec : payload.window_duration_sec, "window_duration_sec", 1.0, 3600.0);

    var obsArrRaw = payload.observed_arrival_counts === undefined ? [] : payload.observed_arrival_counts;
    if (!Array.isArray(obsArrRaw)) {
      throw new Error("observed_arrival_counts must be an array of non-negative integers.");
    }
    var obsArr = [];
    for (var i = 0; i < obsArrRaw.length; i++) {
      obsArr.push(requireNonBoolInt(obsArrRaw[i], "observed_arrival_counts[" + i + "]", 0, 100000));
    }

    var obsGenRaw = payload.observed_gen_tokens === undefined ? [] : payload.observed_gen_tokens;
    if (!Array.isArray(obsGenRaw)) {
      throw new Error("observed_gen_tokens must be an array of positive numbers.");
    }
    var obsGen = [];
    for (var j = 0; j < obsGenRaw.length; j++) {
      obsGen.push(requireFiniteFloat(obsGenRaw[j], "observed_gen_tokens[" + j + "]", 1.0, 262144.0));
    }

    var nDraws = requireNonBoolInt(payload.n_draws === undefined ? 600 : payload.n_draws, "n_draws", 100, 5000);
    var seed = requireNonBoolInt(payload.seed === undefined ? 42 : payload.seed, "seed", 0, 0x7FFFFFFF);

    return {
      preset_id: presetId,
      preset_label: preset.label,
      hardware_note: preset.hardware_note,
      kv_pool_gb: kvPoolGb,
      b_gb: bGb,
      kv_bytes_per_token: kvBytesPerToken,
      max_batch_c: maxBatchC,
      prefill_tok_per_s: prefillTokPerS,
      decode_tok_per_s: decodeTokPerS,
      single_stream_tok_per_s: singleStreamTokPerS,
      lambda_req_per_sec: lambdaReqPerSec,
      prompt_tokens_mean: promptTokensMean,
      gen_tokens_mean: genTokensMean,
      weibull_k: weibullK,
      ttft_sla_sec: ttftSlaSec,
      thrash_risk_ceiling: thrashRiskCeiling,
      p_del_bounds: [pDelLo, pDelHi],
      forgetting_gamma: forgettingGamma,
      window_duration_sec: windowDurationSec,
      observed_arrival_counts: obsArr,
      observed_gen_tokens: obsGen,
      n_draws: nDraws,
      seed: seed
    };
  }

  function weightedWeibullProfileLogpost(uLogK, normVals, weights, uPrior, priorSd) {
    var k = Math.exp(uLogK);
    var wSum = 0.0;
    var sKNum = 0.0;
    var sumWLogT = 0.0;
    for (var i = 0; i < normVals.length; i++) {
      var v = normVals[i];
      var w = weights[i];
      wSum += w;
      sKNum += w * Math.pow(v, k);
      sumWLogT += w * Math.log(v);
    }
    if (wSum <= 0.0 || !Number.isFinite(sKNum) || sKNum <= 0.0) {
      return -1e18;
    }
    var sK = sKNum / wSum;
    var ll = wSum * Math.log(k) - wSum * Math.log(sK) + (k - 1.0) * sumWLogT - wSum;
    var diff = (uLogK - uPrior) / priorSd;
    return ll - 0.5 * diff * diff;
  }

  function optimizeWeibullProfile(normVals, weights, uPrior, priorSd, uLo, uHi) {
    var bestU = uPrior;
    var bestLp = -1e18;
    for (var gIdx = 0; gIdx < 49; gIdx++) {
      var uTry = uLo + (uHi - uLo) * (gIdx / 48.0);
      var lpTry = weightedWeibullProfileLogpost(uTry, normVals, weights, uPrior, priorSd);
      if (lpTry > bestLp) {
        bestLp = lpTry;
        bestU = uTry;
      }
    }
    var uHat = bestU;
    var h = 1e-3;
    for (var it = 0; it < 10; it++) {
      var f0 = weightedWeibullProfileLogpost(uHat, normVals, weights, uPrior, priorSd);
      var fp = weightedWeibullProfileLogpost(uHat + h, normVals, weights, uPrior, priorSd);
      var fm = weightedWeibullProfileLogpost(uHat - h, normVals, weights, uPrior, priorSd);
      var grad = (fp - fm) / (2.0 * h);
      var hess = (fp - 2.0 * f0 + fm) / (h * h);
      if (hess >= -1e-6) break;
      var step = Math.max(-0.25, Math.min(0.25, -grad / hess));
      var uCand = Math.max(uLo, Math.min(uHi, uHat + step));
      if (weightedWeibullProfileLogpost(uCand, normVals, weights, uPrior, priorSd) >= f0) {
        uHat = uCand;
      }
      if (Math.abs(step) < 1e-5) break;
    }
    var f0f = weightedWeibullProfileLogpost(uHat, normVals, weights, uPrior, priorSd);
    var fpf = weightedWeibullProfileLogpost(uHat + h, normVals, weights, uPrior, priorSd);
    var fmf = weightedWeibullProfileLogpost(uHat - h, normVals, weights, uPrior, priorSd);
    var negHess = Math.max(1.0 / (priorSd * priorSd), -(fpf - 2.0 * f0f + fmf) / (h * h));
    var sdU = Math.min(0.45, 1.0 / Math.sqrt(negHess));
    return [uHat, sdU];
  }

  function fitKvPosteriors(cfg) {
    var rng = createMulberry32(cfg.seed);
    var nDraws = cfg.n_draws;
    var gammaF = cfg.forgetting_gamma;

    var lam0 = cfg.lambda_req_per_sec;
    var meanG0 = cfg.gen_tokens_mean;
    var k0 = cfg.weibull_k;
    var pLo = cfg.p_del_bounds[0];
    var pHi = cfg.p_del_bounds[1];

    var obsArr = cfg.observed_arrival_counts;
    var nArrW = obsArr.length;
    var nEffArr = 0.0;
    var effExpSec = 0.0;
    for (var idx = 0; idx < nArrW; idx++) {
      var age = nArrW - 1 - idx;
      var wA = Math.pow(gammaF, age);
      nEffArr += wA * obsArr[idx];
      effExpSec += wA * cfg.window_duration_sec;
    }

    var alphaLam = PRIOR_ARRIVAL_ESS_REQ + nEffArr;
    var betaLam = (PRIOR_ARRIVAL_ESS_REQ / lam0) + effExpSec;
    var lamDraws = [];
    for (var i = 0; i < nDraws; i++) {
      lamDraws.push(rng.gamma(alphaLam, 1.0 / betaLam));
    }

    var obsGen = cfg.observed_gen_tokens;
    var nGen = obsGen.length;
    var uPrior = Math.log(k0);
    var uLo = Math.log(WEIBULL_K_MIN);
    var uHi = Math.log(WEIBULL_K_MAX);

    var kDraws = [];
    var scaleDraws = [];
    var meanGenDraws = [];
    var cs2Draws = [];
    var m3RatioDraws = [];
    var tier, kMap, sdU, meanGenHat;

    if (nGen === 0) {
      tier = nArrW === 0 ? TIER_4_PRIOR_ONLY : TIER_3_WARMUP_SHRINKAGE;
      kMap = k0;
      sdU = 0.18;
      meanGenHat = meanG0;
      for (var d0 = 0; d0 < nDraws; d0++) {
        var uD0 = Math.max(uLo, Math.min(uHi, uPrior + sdU * rng.stdNormal()));
        var kD0 = Math.exp(uD0);
        var mgD0 = meanG0 * Math.exp(0.18 * rng.stdNormal() - 0.5 * 0.18 * 0.18);
        var g10 = Math.exp(lgammaLanczos(1.0 + 1.0 / kD0));
        var scD0 = mgD0 / g10;
        var mom0 = weibullMoments(kD0, scD0);
        kDraws.push(kD0);
        scaleDraws.push(scD0);
        meanGenDraws.push(mom0[0]);
        cs2Draws.push(mom0[1]);
        m3RatioDraws.push(mom0[2]);
      }
    } else if (nGen < 3) {
      tier = TIER_3_WARMUP_SHRINKAGE;
      var wSum1 = nGen;
      var mgSum1 = 0.0;
      for (var g1i = 0; g1i < nGen; g1i++) mgSum1 += obsGen[g1i];
      var alphaG = PRIOR_GEN_ESS + wSum1;
      var betaG = PRIOR_GEN_ESS * meanG0 + mgSum1;
      meanGenHat = betaG / alphaG;
      kMap = k0;
      sdU = 0.22;
      for (var d1 = 0; d1 < nDraws; d1++) {
        var uD1 = Math.max(uLo, Math.min(uHi, uPrior + sdU * rng.stdNormal()));
        var kD1 = Math.exp(uD1);
        var rateD1 = rng.gamma(alphaG, 1.0 / betaG);
        var mgD1 = 1.0 / Math.max(1e-9, rateD1);
        var g11 = Math.exp(lgammaLanczos(1.0 + 1.0 / kD1));
        var scD1 = mgD1 / g11;
        var mom1 = weibullMoments(kD1, scD1);
        kDraws.push(kD1);
        scaleDraws.push(scD1);
        meanGenDraws.push(mom1[0]);
        cs2Draws.push(mom1[1]);
        m3RatioDraws.push(mom1[2]);
      }
    } else {
      tier = Math.abs(pHi - pLo) < 1e-12 ? TIER_1_LIVE_POSTERIOR : TIER_2_INFRABAYESIAN_CREDAL;
      var chunkSz = Math.max(1, Math.ceil(nGen / 6.0));
      var weights = [];
      var wSum2 = 0.0;
      var wgSum2 = 0.0;
      for (var wi = 0; wi < nGen; wi++) {
        var ww = Math.pow(gammaF, Math.floor((nGen - 1 - wi) / chunkSz));
        weights.push(ww);
        wSum2 += ww;
        wgSum2 += obsGen[wi] * ww;
      }
      var meanGEmp = wgSum2 / Math.max(1e-12, wSum2);
      var normVals = [];
      for (var ni = 0; ni < nGen; ni++) {
        normVals.push(obsGen[ni] / Math.max(1e-9, meanGEmp));
      }
      var priorSdK = 0.70;
      var optRes = optimizeWeibullProfile(normVals, weights, uPrior, priorSdK, uLo, uHi);
      var uHat = optRes[0];
      sdU = optRes[1];
      kMap = Math.exp(uHat);
      meanGenHat = (PRIOR_GEN_ESS * meanG0 + wSum2 * meanGEmp) / (PRIOR_GEN_ESS + wSum2);

      var priorRatio = meanG0 / Math.max(1e-9, meanGEmp);
      for (var d2 = 0; d2 < nDraws; d2++) {
        var uD2 = Math.max(uLo, Math.min(uHi, uHat + sdU * rng.stdNormal()));
        var kD2 = Math.exp(uD2);
        var g1D = Math.exp(lgammaLanczos(1.0 + 1.0 / kD2));
        var priorScNorm = priorRatio / g1D;
        var sumWtk = PRIOR_GEN_ESS * Math.pow(priorScNorm, kD2);
        for (var m = 0; m < normVals.length; m++) {
          sumWtk += weights[m] * Math.pow(normVals[m], kD2);
        }
        var invSk = rng.gamma(PRIOR_GEN_ESS + wSum2, 1.0 / Math.max(1e-12, sumWtk));
        var scReal = Math.pow(1.0 / Math.max(1e-12, invSk), 1.0 / kD2) * meanGEmp;
        var mom2 = weibullMoments(kD2, scReal);
        kDraws.push(kD2);
        scaleDraws.push(scReal);
        meanGenDraws.push(mom2[0]);
        cs2Draws.push(mom2[1]);
        m3RatioDraws.push(mom2[2]);
      }
    }

    var zBase = [];
    var zCot = [];
    var zTtft = [];
    for (var z1 = 0; z1 < nDraws; z1++) zBase.push(rng.stdNormal());
    for (var z2 = 0; z2 < nDraws; z2++) zCot.push(rng.stdNormal());
    for (var z3 = 0; z3 < nDraws; z3++) zTtft.push(rng.stdNormal());

    var lamSum = 0.0, kSum = 0.0, mgSum = 0.0;
    for (var sIdx = 0; sIdx < nDraws; sIdx++) {
      lamSum += lamDraws[sIdx];
      kSum += kDraws[sIdx];
      mgSum += meanGenDraws[sIdx];
    }

    return {
      output_tier: tier,
      alpha_lam: alphaLam,
      beta_lam: betaLam,
      lam_mean: alphaLam / betaLam,
      lam_draws_mean: lamSum / nDraws,
      k_map: kMap,
      k_draws_mean: kSum / nDraws,
      sd_log_k: sdU,
      mean_gen_hat: meanGenHat,
      mean_gen_draws_mean: mgSum / nDraws,
      n_arr_windows: nArrW,
      n_gen_samples: nGen,
      lam_draws: lamDraws,
      k_draws: kDraws,
      scale_draws: scaleDraws,
      mean_gen_draws: meanGenDraws,
      cs2_draws: cs2Draws,
      m3_ratio_draws: m3RatioDraws,
      z_base: zBase,
      z_cot: zCot,
      z_ttft: zTtft
    };
  }

  function buildPluginPosterior(post) {
    var nDraws = post.lam_draws.length;
    var lamPt = post.lam_mean;
    var kPt = post.k_draws_mean;
    var mgPt = post.mean_gen_draws_mean;
    var g1Pt = Math.exp(lgammaLanczos(1.0 + 1.0 / kPt));
    var scPt = mgPt / g1Pt;
    var mom = weibullMoments(kPt, scPt);
    var lamArr = [], kArr = [], scArr = [], mgArr = [], cs2Arr = [], m3Arr = [];
    for (var i = 0; i < nDraws; i++) {
      lamArr.push(lamPt);
      kArr.push(kPt);
      scArr.push(scPt);
      mgArr.push(mom[0]);
      cs2Arr.push(mom[1]);
      m3Arr.push(mom[2]);
    }
    return {
      output_tier: post.output_tier,
      lam_mean: lamPt,
      k_map: kPt,
      mean_gen_hat: mom[0],
      lam_draws: lamArr,
      k_draws: kArr,
      scale_draws: scArr,
      mean_gen_draws: mgArr,
      cs2_draws: cs2Arr,
      m3_ratio_draws: m3Arr,
      z_base: post.z_base,
      z_cot: post.z_cot,
      z_ttft: post.z_ttft
    };
  }

  function evalKvCorner(post, cfg, bGb, maxBatchC, pDel) {
    var lamDraws = post.lam_draws;
    var mgDraws = post.mean_gen_draws;
    var cs2Draws = post.cs2_draws;
    var m3Draws = post.m3_ratio_draws;
    var zBase = post.z_base;
    var zCot = post.z_cot;
    var zTtft = post.z_ttft;
    var nDraws = lamDraws.length;

    var kvPoolGb = cfg.kv_pool_gb;
    var wAdmitGb = Math.max(0.05, kvPoolGb - bGb);
    var kvPerTokGb = cfg.kv_bytes_per_token / BYTES_PER_GB;
    var lP = cfg.prompt_tokens_mean;
    var prefillTps = cfg.prefill_tok_per_s;
    var decodeTps = cfg.decode_tok_per_s;
    var rSingle = cfg.single_stream_tok_per_s;
    var ttftSla = cfg.ttft_sla_sec;
    var cF = maxBatchC;

    var invKeep = 1.0 / (1.0 - pDel);
    var tPrefillBase = lP / prefillTps;

    var ttfts = [];
    var activeKvs = [];
    var rhosEff = [];
    var evicts = [];

    var thrashCnt = 0;
    var slaBreachCnt = 0;
    var failCnt = 0;
    var satCnt = 0;
    var sumActiveKv = 0.0;
    var sumRhoEff = 0.0;
    var sumEvict = 0.0;

    for (var i = 0; i < nDraws; i++) {
      var lam0 = lamDraws[i];
      var lamTrue = lam0 * invKeep;
      var mg = mgDraws[i];
      var cs2 = cs2Draws[i];
      var m3Ratio = m3Draws[i];

      var tDecodeWork = mg / decodeTps;
      var meanWorkS = tPrefillBase + tDecodeWork;
      var cs2Work = (cs2 * tDecodeWork * tDecodeWork) / Math.max(1e-12, meanWorkS * meanWorkS);

      var rhoDecode0 = lam0 * tDecodeWork;
      var rEff0 = rSingle / (1.0 + rhoDecode0);
      var tRes0 = tPrefillBase + (mg / rEff0);
      var nRef0 = Math.max(1.0, lam0 * tRes0);

      var rhoDecode = lamTrue * tDecodeWork;
      var rhoPrefill = lamTrue * tPrefillBase;
      var rhoComputeBase = rhoPrefill + rhoDecode;

      var rEff = rSingle / (1.0 + rhoDecode);
      var tRes = tPrefillBase + (mg / rEff);
      var nUnth = lamTrue * tRes;

      var kvNomReq = (lP + 0.5 * mg) * kvPerTokGb;
      var denomIpTok = Math.max(1e-9, lP + 0.5 * (1.0 + cs2) * mg);
      var kvIpReq = denomIpTok * kvPerTokGb;
      var fTail = Math.min(0.45, (0.20 * cs2 * mg) / denomIpTok);

      var cv2Base = (1.5 / Math.max(1.0, nRef0)) + 0.06;
      var sigB = Math.sqrt(Math.log(1.0 + cv2Base));
      var burstArr = Math.exp(sigB * zBase[i] - 0.5 * sigB * sigB);
      var kvVisRaw = nUnth * kvIpReq * (1.0 - fTail) * burstArr;

      var kvAdmitCap = Math.min(wAdmitGb, cF * kvNomReq * (1.0 + 0.5 * cs2 * mg / Math.max(1e-9, lP + 0.5 * mg)));
      var kvVisAdmitted = Math.min(kvVisRaw, kvAdmitCap);
      var admitFrac = kvVisAdmitted / Math.max(1e-9, kvVisRaw);

      var genIpDenom = Math.max(1e-9, 0.5 * (1.0 + cs2));
      var cv2Cot = Math.min(3.0, ((1.0 / 3.0) * m3Ratio) / (nRef0 * genIpDenom * genIpDenom));
      var sigG = Math.sqrt(Math.log(1.0 + cv2Cot));
      var multCot = Math.exp(sigG * zCot[i] - 0.5 * sigG * sigG);

      var kvCotSurge = admitFrac * (nUnth * kvIpReq * fTail) * multCot;
      var activeKvGb = kvVisAdmitted + kvCotSurge;

      var pEv = 0.0;
      if (activeKvGb > kvPoolGb) {
        pEv = Math.min(0.85, (activeKvGb - kvPoolGb) / activeKvGb);
        for (var pic = 0; pic < 3; pic++) {
          var effKv = activeKvGb / Math.max(0.20, 1.0 - 0.5 * pEv);
          if (effKv > kvPoolGb) {
            pEv = Math.min(0.85, (effKv - kvPoolGb) / effKv);
          }
        }
      }

      var invSurv = 1.0 / Math.max(0.15, 1.0 - pEv);
      var rhoComputeEff = rhoComputeBase * invSurv;

      var cKvSlots = Math.max(1.0, wAdmitGb / Math.max(1e-9, kvNomReq));
      var cEff = Math.min(cF, cKvSlots);
      var cEffInt = Math.max(1, Math.floor(cEff));
      var rhoSlotEff = (nUnth / Math.max(1.0, cEff)) * invSurv;
      var rhoEff = rhoComputeEff >= rhoSlotEff ? rhoComputeEff : rhoSlotEff;

      var reworkPrefillPenalty = (pEv * invSurv) * (((lP + 0.5 * mg) / prefillTps) + 0.45 * tRes);
      var wCompute;
      if (rhoComputeEff < 0.995) {
        wCompute = (rhoComputeEff / (1.0 - rhoComputeEff)) * 0.5 * (1.0 + cs2Work) * tPrefillBase + reworkPrefillPenalty;
      } else {
        wCompute = 20.0 * tPrefillBase + (rhoComputeEff - 0.995) * 30.0 + reworkPrefillPenalty;
      }

      var wAdmit;
      if (rhoSlotEff < 0.995) {
        wAdmit = allenCunneenWait(cEffInt, rhoSlotEff, tRes, cs2, 1.0);
      } else {
        wAdmit = (rhoSlotEff - 0.995) * 30.0 + ((1.0 + cs2) / (2.0 * cEffInt)) * tRes;
      }

      var sigTtft = Math.sqrt(Math.log(1.0 + Math.min(3.0, 0.5 * (1.0 + cs2Work))));
      var ttftFactor = Math.exp(sigTtft * zTtft[i] - 0.5 * sigTtft * sigTtft);
      var ttftDraw = Math.min(TTFT_CAP_SEC, tPrefillBase + (wCompute + wAdmit) * ttftFactor);

      var isThrash = activeKvGb > kvPoolGb;
      var isSlaBreach = ttftDraw > ttftSla;
      var isSat = rhoEff >= 1.0;

      if (isThrash) thrashCnt += 1;
      if (isSlaBreach) slaBreachCnt += 1;
      if (isSat) satCnt += 1;
      if (isThrash || isSlaBreach || isSat) failCnt += 1;

      ttfts.push(ttftDraw);
      activeKvs.push(activeKvGb);
      rhosEff.push(rhoEff);
      evicts.push(pEv);
      sumActiveKv += activeKvGb;
      sumRhoEff += rhoEff;
      sumEvict += pEv;
    }

    ttfts.sort(function (a, b) { return a - b; });
    activeKvs.sort(function (a, b) { return a - b; });
    rhosEff.sort(function (a, b) { return a - b; });
    evicts.sort(function (a, b) { return a - b; });

    return {
      p_del: pDel,
      p_thrash: thrashCnt / nDraws,
      p_sla_breach: slaBreachCnt / nDraws,
      p_fail: failCnt / nDraws,
      p_safe: 1.0 - (failCnt / nDraws),
      p_saturation: satCnt / nDraws,
      mean_p_evict: sumEvict / nDraws,
      p95_p_evict: sortedQuantile(evicts, 0.95),
      p50_ttft_sec: sortedQuantile(ttfts, 0.50),
      p95_ttft_sec: sortedQuantile(ttfts, 0.95),
      p99_ttft_sec: sortedQuantile(ttfts, 0.99),
      mean_active_kv_gb: sumActiveKv / nDraws,
      p95_active_kv_gb: sortedQuantile(activeKvs, 0.95),
      mean_rho_eff: sumRhoEff / nDraws,
      p95_rho_eff: sortedQuantile(rhosEff, 0.95)
    };
  }

  function computeNaiveReference(post, cfg, maxBatchC) {
    var lamPt = post.lam_mean;
    var mgPt = post.mean_gen_hat;
    var lP = cfg.prompt_tokens_mean;
    var prefillTps = cfg.prefill_tok_per_s;
    var decodeTps = cfg.decode_tok_per_s;
    var rSingle = cfg.single_stream_tok_per_s;
    var kvPerTokGb = cfg.kv_bytes_per_token / BYTES_PER_GB;

    var tPrefill = lP / prefillTps;
    var rhoPrefill = lamPt * tPrefill;
    var rhoDecode = lamPt * (mgPt / decodeTps);
    var rhoNaive = rhoPrefill + rhoDecode;

    var rEffNaive = rSingle / (1.0 + rhoDecode);
    var nNaive = lamPt * (tPrefill + mgPt / rEffNaive);
    var naiveKvGb = nNaive * (lP + 0.5 * mgPt) * kvPerTokGb;
    var naiveKvUtil = naiveKvGb / cfg.kv_pool_gb;

    var naiveTtftMean = rhoNaive < 0.995 ? (tPrefill + (rhoNaive / (1.0 - rhoNaive)) * tPrefill) : Infinity;
    var naiveTtftP95 = Number.isFinite(naiveTtftMean) ? naiveTtftMean * 3.0 : Infinity;

    var naiveClaimsSafe = (rhoNaive < 0.85) &&
      (naiveKvUtil < 0.90) &&
      (nNaive < maxBatchC) &&
      Number.isFinite(naiveTtftP95) &&
      (naiveTtftP95 <= cfg.ttft_sla_sec);

    return {
      rho_naive: rhoNaive,
      naive_active_kv_gb: naiveKvGb,
      naive_kv_util_pct: naiveKvUtil * 100.0,
      naive_ttft_mean_sec: naiveTtftMean,
      naive_ttft_p95_proxy_sec: naiveTtftP95,
      naive_claims_safe: naiveClaimsSafe
    };
  }

  function classifyBelnapKv(post, cfg, bGb, maxBatchC) {
    var pLo = cfg.p_del_bounds[0];
    var pHi = cfg.p_del_bounds[1];
    var alpha = cfg.thrash_risk_ceiling;

    var opt = evalKvCorner(post, cfg, bGb, maxBatchC, pLo);
    var pess = pHi > pLo ? evalKvCorner(post, cfg, bGb, maxBatchC, pHi) : Object.assign({}, opt);

    var lowerPFail = Math.min(opt.p_fail, pess.p_fail);
    var upperPFail = Math.max(opt.p_fail, pess.p_fail);
    var lowerPThrash = Math.min(opt.p_thrash, pess.p_thrash);
    var upperPThrash = Math.max(opt.p_thrash, pess.p_thrash);
    var lowerPSafe = 1.0 - upperPFail;
    var upperPSafe = 1.0 - lowerPFail;

    var naive = computeNaiveReference(post, cfg, maxBatchC);
    var verdict, reason;

    if (naive.naive_claims_safe && lowerPFail > alpha) {
      verdict = BELNAP_CONFLICT;
      reason = "CONFLICT: Naive steady-state predicts SAFE (rho=" + fmtFixed(naive.rho_naive, 2) + " < 0.85, " +
        "naive KV=" + fmtFixed(naive.naive_active_kv_gb, 1) + "GB, p95 TTFT=" + fmtFixed(naive.naive_ttft_p95_proxy_sec, 2) + "s), " +
        "but heavy-tailed CoT + KV preemption breaches ceiling even at optimistic p_del=" + fmtFixed(pLo, 2) + " " +
        "(lower P(fail)=" + fmtFixed(lowerPFail * 100.0, 1) + "% > " + fmtFixed(alpha * 100.0, 1) + "%).";
    } else if (upperPFail <= alpha) {
      verdict = BELNAP_RED;
      reason = "RED (Certified Safe): Across entire credal band [" + fmtFixed(pLo, 2) + ", " + fmtFixed(pHi, 2) + "], " +
        "P(thrash or TTFT>" + fmtFixed(cfg.ttft_sla_sec, 1) + "s) in " +
        "[" + fmtFixed(lowerPFail * 100.0, 1) + "%, " + fmtFixed(upperPFail * 100.0, 1) + "%] <= " + fmtFixed(alpha * 100.0, 1) + "%.";
    } else if (lowerPFail > alpha) {
      verdict = BELNAP_GREY;
      reason = "GREY (Certified Overloaded): Fails thrash/TTFT ceiling even at optimistic p_del=" + fmtFixed(pLo, 2) + " " +
        "(lower P(fail)=" + fmtFixed(lowerPFail * 100.0, 1) + "% > " + fmtFixed(alpha * 100.0, 1) + "%). " +
        "Reserve headroom B* or shed load.";
    } else {
      verdict = BELNAP_EMPTY;
      reason = "EMPTY (Knightian Gap): Unlogged burst band [" + fmtFixed(pLo, 2) + ", " + fmtFixed(pHi, 2) + "] straddles " +
        "risk ceiling " + fmtFixed(alpha * 100.0, 1) + "% " +
        "(P(fail) in [" + fmtFixed(lowerPFail * 100.0, 1) + "%, " + fmtFixed(upperPFail * 100.0, 1) + "%]).";
    }

    return {
      belnap_verdict: verdict,
      verdict_reason: reason,
      opt_corner: opt,
      pess_corner: pess,
      lower_p_fail: lowerPFail,
      upper_p_fail: upperPFail,
      lower_p_thrash: lowerPThrash,
      upper_p_thrash: upperPThrash,
      lower_p_safe: lowerPSafe,
      upper_p_safe: upperPSafe,
      naive: naive
    };
  }

  function solveMinHeadroom(post, cfg, maxBatchC, buildCurve) {
    var kvPoolGb = cfg.kv_pool_gb;
    var alpha = cfg.thrash_risk_ceiling;
    var pHi = cfg.p_del_bounds[1];

    var curve = [];
    var firstRedIdx = null;
    var gridBs = [];

    for (var step = 0; step <= SWEEP_STEPS; step++) {
      var frac = MAX_HEADROOM_FRAC * (step / SWEEP_STEPS);
      var bTry = frac * kvPoolGb;
      gridBs.push(bTry);
      var isRed;
      if (buildCurve) {
        var ev = classifyBelnapKv(post, cfg, bTry, maxBatchC);
        isRed = ev.upper_p_fail <= alpha;
        curve.push({
          b_gb: roundN(bTry, 3),
          b_pct_pool: roundN(frac * 100.0, 1),
          lower_p_thrash: roundN(ev.lower_p_thrash, 4),
          upper_p_thrash: roundN(ev.upper_p_thrash, 4),
          lower_p_fail: roundN(ev.lower_p_fail, 4),
          upper_p_fail: roundN(ev.upper_p_fail, 4),
          p95_ttft_opt_sec: roundN(ev.opt_corner.p95_ttft_sec, 3),
          p95_ttft_pess_sec: roundN(ev.pess_corner.p95_ttft_sec, 3),
          mean_p_evict_pess: roundN(ev.pess_corner.mean_p_evict, 4),
          belnap_verdict: ev.belnap_verdict
        });
      } else {
        var pess = evalKvCorner(post, cfg, bTry, maxBatchC, pHi);
        isRed = pess.p_fail <= alpha;
      }

      if (isRed && firstRedIdx === null) {
        firstRedIdx = step;
      }
    }

    if (firstRedIdx === null) {
      return { feasible: false, b_star_gb: null, curve: curve };
    }

    var bStar;
    var maxBGb = MAX_HEADROOM_FRAC * kvPoolGb;
    if (firstRedIdx === 0) {
      bStar = 0.0;
    } else {
      var loB = gridBs[firstRedIdx - 1];
      var hiB = gridBs[firstRedIdx];
      for (var it = 0; it < 12; it++) {
        var mid = 0.5 * (loB + hiB);
        var pessM = evalKvCorner(post, cfg, mid, maxBatchC, pHi);
        if (pessM.p_fail <= alpha) {
          hiB = mid;
        } else {
          loB = mid;
        }
      }
      bStar = Math.min(maxBGb, Math.ceil(hiB * 1000.0 - 1e-12) / 1000.0);
    }

    return { feasible: true, b_star_gb: bStar, curve: curve };
  }

  function solveSafeBatchCap(post, cfg, bStarGb) {
    var kvPerTokGb = cfg.kv_bytes_per_token / BYTES_PER_GB;
    var kvNomMeanGb = (cfg.prompt_tokens_mean + 0.5 * post.mean_gen_hat) * kvPerTokGb;
    var maxBatchC = cfg.max_batch_c;

    if (bStarGb === null) {
      var cEst = Math.max(1, Math.min(maxBatchC, Math.floor((0.30 * cfg.kv_pool_gb) / Math.max(1e-9, kvNomMeanGb))));
      var evC = classifyBelnapKv(post, cfg, MAX_HEADROOM_FRAC * cfg.kv_pool_gb, cEst);
      return {
        recommended_c_star: cEst,
        belnap_verdict_at_b_star: evC.belnap_verdict,
        b_star_eval: evC
      };
    }

    var wAdmitStar = Math.max(0.05, cfg.kv_pool_gb - bStarGb);
    var cWatermark = Math.max(1, Math.floor(wAdmitStar / Math.max(1e-9, kvNomMeanGb)));
    var cStar = Math.min(maxBatchC, cWatermark);

    var evStar = classifyBelnapKv(post, cfg, bStarGb, cStar);
    if (evStar.belnap_verdict !== BELNAP_RED && cStar < maxBatchC) {
      for (var cTry = cStar + 1; cTry <= maxBatchC; cTry++) {
        var evTry = classifyBelnapKv(post, cfg, bStarGb, cTry);
        if (evTry.belnap_verdict === BELNAP_RED) {
          cStar = cTry;
          evStar = evTry;
          break;
        }
      }
    }

    return {
      recommended_c_star: cStar,
      belnap_verdict_at_b_star: evStar.belnap_verdict,
      b_star_eval: evStar
    };
  }

  function buildAladdinIsomorphism(cfg, post, curEval, bStarGb, jensenGapGb, cStar) {
    var pEvictPess = curEval.pess_corner.mean_p_evict;
    var thrashPess = curEval.upper_p_thrash;
    return {
      source_layer: "Aladdin Layer 3 v2.2.0 (Coupled Operating + Treasury ALM)",
      target_domain: "Continuous-Batching LLM KV-Cache Inference (vLLM / SGLang / TensorRT-LLM)",
      direct_pairs: {
        kv_pool_gb: "liquid_reserve_cad",
        B_star_gb: "sanctuary_floor_bstar_cad",
        p_evict_rework: "late_payout/rework",
        weibull_k: "repair_tail_k",
        thrash_prob: "ruin_prob_6m"
      },
      mappings: [
        {
          kv_symbol: "kv_pool_gb",
          aladdin_symbol: "liquid_reserve_cad",
          kv_value: roundN(cfg.kv_pool_gb, 3),
          physical_role: "Total available HBM KV buffer pool <-> Total liquid treasury reserve"
        },
        {
          kv_symbol: "B_star_gb",
          aladdin_symbol: "sanctuary_floor_bstar_cad",
          kv_value: bStarGb !== null ? roundN(bStarGb, 3) : null,
          physical_role: "Minimum reserved admission headroom achieving Belnap RED <-> Minimum cash sanctuary floor preventing ruin"
        },
        {
          kv_symbol: "p_evict_rework",
          aladdin_symbol: "late_payout/rework",
          kv_value: roundN(pEvictPess, 4),
          physical_role: "KV preemption & prefill recomputation feedback loop <-> Late AR settlement & emergency refinancing rework"
        },
        {
          kv_symbol: "weibull_k",
          aladdin_symbol: "repair_tail_k",
          kv_value: roundN(post.k_map, 3),
          physical_role: "Heavy-tailed CoT generation token shape k < 1 <-> Heavy-tailed equipment/operating shock shape k < 1"
        },
        {
          kv_symbol: "thrash_prob",
          aladdin_symbol: "ruin_prob_6m",
          kv_value: roundN(thrashPess, 4),
          physical_role: "Upper credal HBM eviction thrash probability <-> 6-month cash ruin probability P(cash < 0)"
        },
        {
          kv_symbol: "jensen_safety_gap_gb",
          aladdin_symbol: "bayesian_vs_plugin_surcharge_cad",
          kv_value: jensenGapGb !== null ? roundN(jensenGapGb, 3) : null,
          physical_role: "Extra KV headroom required by posterior uncertainty (B* - B_plugin) <-> Extra cash reserve required by NIG/Weibull posterior uncertainty"
        },
        {
          kv_symbol: "recommended_c_star",
          aladdin_symbol: "safe_operating_throughput_cap",
          kv_value: cStar,
          physical_role: "Safe concurrent batch slot cap aligned with kv_pool_gb - B* <-> Safe operating commitment cap under sanctuary floor"
        }
      ]
    };
  }

  function evaluateKvBuffer(payload) {
    var cfg = validateAndParseConfig(payload);
    var post = fitKvPosteriors(cfg);
    var pluginPost = buildPluginPosterior(post);

    var curEval = classifyBelnapKv(post, cfg, cfg.b_gb, cfg.max_batch_c);
    var solBayes = solveMinHeadroom(post, cfg, cfg.max_batch_c, true);
    var solPlugin = solveMinHeadroom(pluginPost, cfg, cfg.max_batch_c, false);

    var bStarGb = solBayes.b_star_gb;
    var bPluginGb = solPlugin.b_star_gb;
    var jensenGapGb = (bStarGb !== null && bPluginGb !== null) ? (bStarGb - bPluginGb) : null;
    var jensenGapPct = jensenGapGb !== null ? (100.0 * jensenGapGb / cfg.kv_pool_gb) : null;

    var cSol = solveSafeBatchCap(post, cfg, bStarGb);
    var bStarEval = cSol.b_star_eval;

    var lamSorted = post.lam_draws.slice().sort(function (a, b) { return a - b; });
    var mgSorted = post.mean_gen_draws.slice().sort(function (a, b) { return a - b; });
    var cs2Sorted = post.cs2_draws.slice().sort(function (a, b) { return a - b; });
    var kSorted = post.k_draws.slice().sort(function (a, b) { return a - b; });

    var iso = buildAladdinIsomorphism(cfg, post, curEval, bStarGb, jensenGapGb, cSol.recommended_c_star);

    var out = {
      kernel_version: KERNEL_VERSION,
      preset_id: cfg.preset_id,
      preset_label: cfg.preset_label,
      output_tier: post.output_tier,
      belnap_verdict: curEval.belnap_verdict,
      verdict_reason: curEval.verdict_reason,
      config: {
        kv_pool_gb: roundN(cfg.kv_pool_gb, 3),
        b_gb: roundN(cfg.b_gb, 3),
        active_allocatable_kv_gb: roundN(cfg.kv_pool_gb - cfg.b_gb, 3),
        kv_bytes_per_token: cfg.kv_bytes_per_token,
        max_batch_c: cfg.max_batch_c,
        prefill_tok_per_s: roundN(cfg.prefill_tok_per_s, 1),
        decode_tok_per_s: roundN(cfg.decode_tok_per_s, 1),
        single_stream_tok_per_s: roundN(cfg.single_stream_tok_per_s, 1),
        prompt_tokens_mean: roundN(cfg.prompt_tokens_mean, 1),
        ttft_sla_sec: roundN(cfg.ttft_sla_sec, 3),
        thrash_risk_ceiling: roundN(cfg.thrash_risk_ceiling, 4),
        p_del_bounds: [roundN(cfg.p_del_bounds[0], 3), roundN(cfg.p_del_bounds[1], 3)],
        forgetting_gamma: roundN(cfg.forgetting_gamma, 3),
        n_arrival_windows: post.n_arr_windows,
        n_gen_samples: post.n_gen_samples
      },
      online_posteriors: {
        lambda_req_per_sec_mean: roundN(post.lam_mean, 4),
        lambda_req_per_sec_ci80: [
          roundN(sortedQuantile(lamSorted, 0.10), 4),
          roundN(sortedQuantile(lamSorted, 0.90), 4)
        ],
        gen_tokens_mean_hat: roundN(post.mean_gen_hat, 1),
        gen_tokens_mean_ci80: [
          roundN(sortedQuantile(mgSorted, 0.10), 1),
          roundN(sortedQuantile(mgSorted, 0.90), 1)
        ],
        weibull_k_map: roundN(post.k_map, 3),
        weibull_k_ci80: [
          roundN(sortedQuantile(kSorted, 0.10), 3),
          roundN(sortedQuantile(kSorted, 0.90), 3)
        ],
        weibull_cs2_median: roundN(sortedQuantile(cs2Sorted, 0.50), 3)
      },
      current_operating_point: {
        b_gb: roundN(cfg.b_gb, 3),
        p_thrash_credal: [roundN(curEval.lower_p_thrash, 4), roundN(curEval.upper_p_thrash, 4)],
        p_sla_breach_credal: [
          roundN(curEval.opt_corner.p_sla_breach, 4),
          roundN(curEval.pess_corner.p_sla_breach, 4)
        ],
        p_fail_credal: [roundN(curEval.lower_p_fail, 4), roundN(curEval.upper_p_fail, 4)],
        kosoy_p_safe_interval: [roundN(curEval.lower_p_safe, 4), roundN(curEval.upper_p_safe, 4)],
        mean_p_evict_credal: [
          roundN(curEval.opt_corner.mean_p_evict, 4),
          roundN(curEval.pess_corner.mean_p_evict, 4)
        ],
        p50_ttft_sec_credal: [
          roundN(curEval.opt_corner.p50_ttft_sec, 3),
          roundN(curEval.pess_corner.p50_ttft_sec, 3)
        ],
        p95_ttft_sec_credal: [
          roundN(curEval.opt_corner.p95_ttft_sec, 3),
          roundN(curEval.pess_corner.p95_ttft_sec, 3)
        ],
        p95_active_kv_gb_credal: [
          roundN(curEval.opt_corner.p95_active_kv_gb, 3),
          roundN(curEval.pess_corner.p95_active_kv_gb, 3)
        ],
        mean_rho_eff_credal: [
          roundN(curEval.opt_corner.mean_rho_eff, 4),
          roundN(curEval.pess_corner.mean_rho_eff, 4)
        ]
      },
      sovereign_buffer_solution: {
        feasible: solBayes.feasible,
        b_star_gb: bStarGb !== null ? roundN(bStarGb, 3) : null,
        b_star_pct_of_pool: bStarGb !== null ? roundN(100.0 * bStarGb / cfg.kv_pool_gb, 2) : null,
        active_allocatable_kv_at_b_star_gb: bStarGb !== null ? roundN(cfg.kv_pool_gb - bStarGb, 3) : null,
        b_plugin_gb: bPluginGb !== null ? roundN(bPluginGb, 3) : null,
        jensen_safety_gap_gb: jensenGapGb !== null ? roundN(jensenGapGb, 3) : null,
        jensen_safety_gap_pct: jensenGapPct !== null ? roundN(jensenGapPct, 2) : null,
        recommended_c_star: cSol.recommended_c_star,
        belnap_verdict_at_b_star: cSol.belnap_verdict_at_b_star,
        b_star_upper_p_thrash: roundN(bStarEval.upper_p_thrash, 4),
        b_star_upper_p_fail: roundN(bStarEval.upper_p_fail, 4),
        b_star_p95_ttft_credal: [
          roundN(bStarEval.opt_corner.p95_ttft_sec, 3),
          roundN(bStarEval.pess_corner.p95_ttft_sec, 3)
        ]
      },
      tier3_naive_reference: {
        rho_naive: roundN(curEval.naive.rho_naive, 4),
        naive_active_kv_gb: roundN(curEval.naive.naive_active_kv_gb, 3),
        naive_kv_util_pct: roundN(curEval.naive.naive_kv_util_pct, 2),
        naive_ttft_mean_sec: Number.isFinite(curEval.naive.naive_ttft_mean_sec) ? roundN(curEval.naive.naive_ttft_mean_sec, 3) : null,
        naive_ttft_p95_proxy_sec: Number.isFinite(curEval.naive.naive_ttft_p95_proxy_sec) ? roundN(curEval.naive.naive_ttft_p95_proxy_sec, 3) : null,
        naive_claims_safe: curEval.naive.naive_claims_safe
      },
      aladdin_isomorphism: iso,
      sweep_curve: solBayes.curve,
      attestation: "probabilistic_structural"
    };

    if (typeof require === "function") {
      var nodeCrypto = require("crypto");
      out.sha256_receipt = nodeCrypto.createHash("sha256").update(canonicalJson(out), "utf8").digest("hex");
    }
    return out;
  }

  return {
    KERNEL_VERSION: KERNEL_VERSION,
    BYTES_PER_GB: BYTES_PER_GB,
    KV_PRESETS: KV_PRESETS,
    BELNAP_RED: BELNAP_RED,
    BELNAP_GREY: BELNAP_GREY,
    BELNAP_EMPTY: BELNAP_EMPTY,
    BELNAP_CONFLICT: BELNAP_CONFLICT,
    TIER_1_LIVE_POSTERIOR: TIER_1_LIVE_POSTERIOR,
    TIER_2_INFRABAYESIAN_CREDAL: TIER_2_INFRABAYESIAN_CREDAL,
    TIER_3_WARMUP_SHRINKAGE: TIER_3_WARMUP_SHRINKAGE,
    TIER_4_PRIOR_ONLY: TIER_4_PRIOR_ONLY,
    roundN: roundN,
    lgammaLanczos: lgammaLanczos,
    createMulberry32: createMulberry32,
    weibullMoments: weibullMoments,
    erlangCWaitProb: erlangCWaitProb,
    allenCunneenWait: allenCunneenWait,
    canonicalJson: canonicalJson,
    sha256HexAsync: sha256HexAsync,
    evaluateKvBuffer: evaluateKvBuffer
  };
}));
