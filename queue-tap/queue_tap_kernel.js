/* SPDX-License-Identifier: AGPL-3.0-or-later
 * Copyright (c) 2026 Christopher Vivian Duguay (uh-oh! TECHNIQUE / Sweetbrier)
 *
 * ZERO-PII MOBILE QUEUE TAP-COUNTER & INFRABAYESIAN DELETION KERNEL (`queue_tap_kernel.js`)
 * Attestation: probabilistic_structural | Bit-Exact Companion to `queue_tap_infrabayes.py`
 *
 * Runs identically in Browser (`window.SweetbrierQueueTap`) and Node.js (`require('./queue_tap_kernel.js')`).
 * Zero external packages, zero network calls, zero `eval`, zero PII.
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.SweetbrierQueueTap = factory();
  }
}(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var KERNEL_VERSION = "1.0.0-queue-tap-infrabayes";

  var BELNAP_RED = "RED";
  var BELNAP_GREY = "GREY";
  var BELNAP_EMPTY = "EMPTY";
  var BELNAP_CONFLICT = "CONFLICT";

  var TIER_1_LIVE_POSTERIOR = "TIER_1_LIVE_POSTERIOR";
  var TIER_2_INFRABAYESIAN_CREDAL = "TIER_2_INFRABAYESIAN_CREDAL";
  var TIER_3_WARMUP_SHRINKAGE = "TIER_3_WARMUP_SHRINKAGE";
  var TIER_4_PRIOR_ONLY = "TIER_4_PRIOR_ONLY";

  var ALLOWED_EVENT_KINDS = { arrival: true, served: true, walkaway: true, staff: true };
  var ALLOWED_EVENT_KEYS = { t_ms: true, kind: true, value: true };

  var PRIOR_ARRIVAL_ESS_MIN = 5.0;
  var PRIOR_SERVICE_ESS = 2.0;
  var PRIOR_WALKAWAY_ALPHA = 0.5;
  var PRIOR_WALKAWAY_BETA = 9.5;
  var WEIBULL_K_MIN = 0.35;
  var WEIBULL_K_MAX = 4.00;
  var OVERLOAD_CAP_MIN = 240.0;

  var VENUE_PRESETS = {
    agape_table_breakfast: {
      preset_id: "agape_table_breakfast",
      label: "Agape Table Breakfast Line",
      prior_arrival_per_min: 1.80,
      prior_service_mean_min: 1.60,
      prior_weibull_k: 1.15,
      default_servers: 3,
      default_sla_minutes: 12.0,
      default_sla_confidence: 0.90,
      default_bucket_minutes: 5.0,
      default_forgetting_gamma: 0.85,
      default_p_del_bounds: [0.00, 0.15]
    },
    cafe_morning_rush: {
      preset_id: "cafe_morning_rush",
      label: "Cafe Morning Rush",
      prior_arrival_per_min: 0.90,
      prior_service_mean_min: 2.20,
      prior_weibull_k: 0.85,
      default_servers: 2,
      default_sla_minutes: 8.0,
      default_sla_confidence: 0.90,
      default_bucket_minutes: 5.0,
      default_forgetting_gamma: 0.85,
      default_p_del_bounds: [0.00, 0.12]
    },
    public_counter_msa: {
      preset_id: "public_counter_msa",
      label: "Public Intake Counter (MSA)",
      prior_arrival_per_min: 0.35,
      prior_service_mean_min: 9.50,
      prior_weibull_k: 0.72,
      default_servers: 4,
      default_sla_minutes: 25.0,
      default_sla_confidence: 0.90,
      default_bucket_minutes: 10.0,
      default_forgetting_gamma: 0.90,
      default_p_del_bounds: [0.00, 0.18]
    },
    custom: {
      preset_id: "custom",
      label: "Custom Counter / Queue",
      prior_arrival_per_min: 1.00,
      prior_service_mean_min: 2.00,
      prior_weibull_k: 1.00,
      default_servers: 2,
      default_sla_minutes: 10.0,
      default_sla_confidence: 0.90,
      default_bucket_minutes: 5.0,
      default_forgetting_gamma: 0.88,
      default_p_del_bounds: [0.00, 0.15]
    }
  };

  function roundN(val, decimals) {
    var factor = Math.pow(10.0, decimals);
    return val >= 0.0
      ? Math.floor(val * factor + 0.5) / factor
      : Math.ceil(val * factor - 0.5) / factor;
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
        if (alpha <= 0.0 || beta <= 0.0) {
          throw new Error("Beta alpha and beta must be > 0.");
        }
        var g1 = rng.gamma(alpha, 1.0);
        var g2 = rng.gamma(beta, 1.0);
        var tot = g1 + g2;
        return tot > 0.0 ? (g1 / tot) : (alpha / (alpha + beta));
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
    var g1 = Math.exp(lgammaLanczos(1.0 + 1.0 / k));
    var mean = scale * g1;
    var cs2;
    if (k <= 0.15) {
      cs2 = 100.0;
    } else {
      var lg2 = lgammaLanczos(1.0 + 2.0 / k);
      var ratio = Math.exp(Math.min(30.0, lg2 - 2.0 * Math.log(g1)));
      cs2 = Math.max(0.0, ratio - 1.0);
    }
    return [mean, cs2];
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

  function canonicalJson(obj) {
    if (obj === null || typeof obj !== "object") {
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
      parts.push(JSON.stringify(k) + ":" + canonicalJson(obj[k]));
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
      throw new Error(name + " must be a finite number, got " + String(val));
    }
    if (val < lo || val > hi) {
      throw new Error(name + " must be in [" + lo + ", " + hi + "], got " + val);
    }
    return val;
  }

  function validateEventsZeroPii(events, sessionStartMs, nowMs) {
    var cleaned = [];
    for (var idx = 0; idx < events.length; idx++) {
      var ev = events[idx];
      if (!ev || typeof ev !== "object" || Array.isArray(ev)) {
        throw new Error("Event " + idx + " must be an object.");
      }
      var keys = Object.keys(ev);
      for (var k = 0; k < keys.length; k++) {
        if (!ALLOWED_EVENT_KEYS[keys[k]]) {
          throw new Error("Node 0 Zero-PII violation: forbidden event field " + keys[k]);
        }
      }
      var tMs = requireNonBoolInt(ev.t_ms, "events[" + idx + "].t_ms", 0);
      if (tMs < sessionStartMs || tMs > nowMs) {
        throw new Error("events[" + idx + "].t_ms=" + tMs + " outside session window [" + sessionStartMs + ", " + nowMs + "]");
      }
      var kind = ev.kind;
      if (!ALLOWED_EVENT_KINDS[kind]) {
        throw new Error("events[" + idx + "].kind=" + String(kind) + " invalid.");
      }
      var item = { t_ms: tMs, kind: kind };
      if (kind === "staff") {
        item.value = requireNonBoolInt(ev.value, "events[" + idx + "].value", 1, 200);
      } else if (ev.value !== undefined && ev.value !== null) {
        throw new Error("events[" + idx + "] kind=" + kind + " must not carry a value field.");
      }
      cleaned.push({ t_ms: tMs, idx: idx, item: item });
    }
    cleaned.sort(function (a, b) {
      return a.t_ms !== b.t_ms ? (a.t_ms - b.t_ms) : (a.idx - b.idx);
    });
    return cleaned.map(function (c) { return c.item; });
  }

  function extractTapStatistics(events, sessionStartMs, nowMs, initialQueueLength, initialServers, bucketMinutes, forgettingGamma) {
    var elapsedMin = Math.max(0.0, (nowMs - sessionStartMs) / 60000.0);
    var nBuckets = Math.max(1, Math.ceil(Math.max(1e-6, elapsedMin) / bucketMinutes));

    var bucketArr = [];
    var bucketSrv = [];
    var bucketWalk = [];
    var bucketDur = [];
    for (var b = 0; b < nBuckets; b++) {
      bucketArr.push(0.0);
      bucketSrv.push(0.0);
      bucketWalk.push(0.0);
      if (elapsedMin > 0.0) {
        var startB = b * bucketMinutes;
        var endB = Math.min(elapsedMin, (b + 1) * bucketMinutes);
        bucketDur.push(Math.max(0.0, endB - startB));
      } else {
        bucketDur.push(0.0);
      }
    }

    var fifo = [];
    for (var i = 0; i < initialQueueLength; i++) fifo.push(null);
    var curC = initialServers;
    var totalArr = 0;
    var totalSrv = 0;
    var totalWalk = 0;
    var unloggedArrivalHits = 0;
    var prevServedMin = null;
    var serviceSamples = [];
    var sojournSamples = [];

    for (var eIdx = 0; eIdx < events.length; eIdx++) {
      var ev = events[eIdx];
      var tMin = (ev.t_ms - sessionStartMs) / 60000.0;
      var bIdx = Math.min(nBuckets - 1, Math.max(0, Math.floor(tMin / bucketMinutes)));
      if (ev.kind === "arrival") {
        totalArr += 1;
        bucketArr[bIdx] += 1.0;
        fifo.push(tMin);
      } else if (ev.kind === "served") {
        totalSrv += 1;
        bucketSrv[bIdx] += 1.0;
        var qBefore = fifo.length;
        if (qBefore > 0) {
          var tArr = fifo.shift();
          if (tArr !== null) {
            var soj = Math.max(0.05, tMin - tArr);
            sojournSamples.push(soj);
            if (qBefore <= curC) {
              serviceSamples.push([soj, tMin, true]);
            }
          }
          if (qBefore > curC && prevServedMin !== null) {
            var dtDep = tMin - prevServedMin;
            if (dtDep > 0.01) {
              serviceSamples.push([Math.max(0.05, curC * dtDep), tMin, false]);
            }
          }
        } else {
          unloggedArrivalHits += 1;
          if (prevServedMin !== null) {
            var dtDep2 = tMin - prevServedMin;
            if (dtDep2 > 0.05 && dtDep2 < 60.0) {
              serviceSamples.push([Math.max(0.05, dtDep2), tMin, false]);
            }
          }
        }
        prevServedMin = tMin;
      } else if (ev.kind === "walkaway") {
        totalWalk += 1;
        bucketWalk[bIdx] += 1.0;
        if (fifo.length > 0) fifo.pop();
      } else if (ev.kind === "staff") {
        curC = ev.value;
      }
    }

    var nEffArr = 0.0;
    var nEffSrv = 0.0;
    var nEffWalk = 0.0;
    var effExpMin = 0.0;
    for (var bb = 0; bb < nBuckets; bb++) {
      var age = nBuckets - 1 - bb;
      var w = Math.pow(forgettingGamma, age);
      nEffArr += w * bucketArr[bb];
      nEffSrv += w * bucketSrv[bb];
      nEffWalk += w * bucketWalk[bb];
      effExpMin += w * bucketDur[bb];
    }

    var weightedService = [];
    var nDirect = 0;
    var nBusy = 0;
    for (var sIdx = 0; sIdx < serviceSamples.length; sIdx++) {
      var sVal = serviceSamples[sIdx][0];
      var sTMin = serviceSamples[sIdx][1];
      var isDir = serviceSamples[sIdx][2];
      var sb = Math.min(nBuckets - 1, Math.max(0, Math.floor(sTMin / bucketMinutes)));
      var sw = Math.pow(forgettingGamma, nBuckets - 1 - sb);
      weightedService.push([sVal, sw, isDir]);
      if (isDir) nDirect += 1;
      else nBusy += 1;
    }

    return {
      elapsed_min: elapsedMin,
      n_buckets: nBuckets,
      queue_now: fifo.length,
      current_servers: curC,
      total_arrivals: totalArr,
      total_served: totalSrv,
      total_walkaways: totalWalk,
      unlogged_arrival_hits: unloggedArrivalHits,
      n_eff_arrivals: nEffArr,
      n_eff_served: nEffSrv,
      n_eff_walkaways: nEffWalk,
      eff_exposure_min: effExpMin,
      weighted_service: weightedService,
      n_direct_service: nDirect,
      n_busy_service: nBusy,
      sojourn_samples: sojournSamples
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

  function fitOnlineTapPosteriors(stats, preset, pDelBounds, nDraws, seed) {
    var rng = createMulberry32(seed);
    var lam0 = preset.prior_arrival_per_min;
    var meanS0 = preset.prior_service_mean_min;
    var k0 = preset.prior_weibull_k;

    var alphaLam = lam0 * PRIOR_ARRIVAL_ESS_MIN + stats.n_eff_arrivals;
    var betaLam = PRIOR_ARRIVAL_ESS_MIN + stats.eff_exposure_min;
    var lamDraws = [];
    for (var i = 0; i < nDraws; i++) {
      lamDraws.push(rng.gamma(alphaLam, 1.0 / betaLam));
    }

    var alphaW = PRIOR_WALKAWAY_ALPHA + stats.n_eff_walkaways;
    var betaW = PRIOR_WALKAWAY_BETA + stats.n_eff_served;
    var walkDraws = [];
    for (var j = 0; j < nDraws; j++) {
      walkDraws.push(rng.beta(alphaW, betaW));
    }

    var ws = stats.weighted_service;
    var nSrvSamples = ws.length;
    var nDirect = stats.n_direct_service;
    var uPrior = Math.log(k0);
    var uLo = Math.log(WEIBULL_K_MIN);
    var uHi = Math.log(WEIBULL_K_MAX);

    var kDraws = [];
    var scaleDraws = [];
    var meanSDraws = [];
    var cs2Draws = [];
    var tier, kMap, sdU, meanSHat;

    if (nSrvSamples === 0) {
      tier = TIER_4_PRIOR_ONLY;
      kMap = k0;
      sdU = 0.28;
      meanSHat = meanS0;
      for (var d0 = 0; d0 < nDraws; d0++) {
        var uD0 = Math.max(uLo, Math.min(uHi, uPrior + sdU * rng.stdNormal()));
        var kD0 = Math.exp(uD0);
        var msD0 = meanS0 * Math.exp(0.32 * rng.stdNormal() - 0.5 * 0.32 * 0.32);
        var g10 = Math.exp(lgammaLanczos(1.0 + 1.0 / kD0));
        var scD0 = msD0 / g10;
        var mom0 = weibullMoments(kD0, scD0);
        kDraws.push(kD0);
        scaleDraws.push(scD0);
        meanSDraws.push(mom0[0]);
        cs2Draws.push(mom0[1]);
      }
    } else if (nSrvSamples < 3) {
      tier = TIER_3_WARMUP_SHRINKAGE;
      var wSum1 = 0.0;
      var wsSum1 = 0.0;
      for (var w1 = 0; w1 < ws.length; w1++) {
        wSum1 += ws[w1][1];
        wsSum1 += ws[w1][0] * ws[w1][1];
      }
      var alphaMu = 3.0 + wSum1;
      var betaMu = 3.0 * meanS0 + wsSum1;
      meanSHat = betaMu / alphaMu;
      kMap = k0;
      sdU = 0.26;
      for (var d1 = 0; d1 < nDraws; d1++) {
        var uD1 = Math.max(uLo, Math.min(uHi, uPrior + sdU * rng.stdNormal()));
        var kD1 = Math.exp(uD1);
        var muD1 = rng.gamma(alphaMu, 1.0 / betaMu);
        var msD1 = 1.0 / Math.max(1e-6, muD1);
        var g11 = Math.exp(lgammaLanczos(1.0 + 1.0 / kD1));
        var scD1 = msD1 / g11;
        var mom1 = weibullMoments(kD1, scD1);
        kDraws.push(kD1);
        scaleDraws.push(scD1);
        meanSDraws.push(mom1[0]);
        cs2Draws.push(mom1[1]);
      }
    } else {
      tier = Math.abs(pDelBounds[1] - pDelBounds[0]) < 1e-12
        ? TIER_1_LIVE_POSTERIOR
        : TIER_2_INFRABAYESIAN_CREDAL;
      var wSum2 = 0.0;
      var wsSum2 = 0.0;
      for (var w2 = 0; w2 < ws.length; w2++) {
        wSum2 += ws[w2][1];
        wsSum2 += ws[w2][0] * ws[w2][1];
      }
      var meanSEmp = wsSum2 / Math.max(1e-12, wSum2);
      var normVals = [];
      var weights = [];
      for (var w3 = 0; w3 < ws.length; w3++) {
        normVals.push(ws[w3][0] / Math.max(1e-9, meanSEmp));
        weights.push(ws[w3][1]);
      }
      var priorSdK = nDirect >= 3 ? 0.65 : 0.25;

      var bestU = uPrior;
      var bestLp = -1e18;
      for (var gIdx = 0; gIdx < 49; gIdx++) {
        var uTry = uLo + (uHi - uLo) * (gIdx / 48.0);
        var lpTry = weightedWeibullProfileLogpost(uTry, normVals, weights, uPrior, priorSdK);
        if (lpTry > bestLp) {
          bestLp = lpTry;
          bestU = uTry;
        }
      }

      var uHat = bestU;
      var h = 1e-3;
      for (var it = 0; it < 10; it++) {
        var f0 = weightedWeibullProfileLogpost(uHat, normVals, weights, uPrior, priorSdK);
        var fp = weightedWeibullProfileLogpost(uHat + h, normVals, weights, uPrior, priorSdK);
        var fm = weightedWeibullProfileLogpost(uHat - h, normVals, weights, uPrior, priorSdK);
        var grad = (fp - fm) / (2.0 * h);
        var hess = (fp - 2.0 * f0 + fm) / (h * h);
        if (hess >= -1e-6) break;
        var step = Math.max(-0.25, Math.min(0.25, -grad / hess));
        var uCand = Math.max(uLo, Math.min(uHi, uHat + step));
        if (weightedWeibullProfileLogpost(uCand, normVals, weights, uPrior, priorSdK) >= f0) {
          uHat = uCand;
        }
        if (Math.abs(step) < 1e-5) break;
      }

      var f0f = weightedWeibullProfileLogpost(uHat, normVals, weights, uPrior, priorSdK);
      var fpf = weightedWeibullProfileLogpost(uHat + h, normVals, weights, uPrior, priorSdK);
      var fmf = weightedWeibullProfileLogpost(uHat - h, normVals, weights, uPrior, priorSdK);
      var negHess = Math.max(1.0 / (priorSdK * priorSdK), -(fpf - 2.0 * f0f + fmf) / (h * h));
      sdU = Math.min(0.45, 1.0 / Math.sqrt(negHess));
      kMap = Math.exp(uHat);
      meanSHat = (PRIOR_SERVICE_ESS * meanS0 + wSum2 * meanSEmp) / (PRIOR_SERVICE_ESS + wSum2);

      var priorRatio = meanS0 / Math.max(1e-9, meanSEmp);
      for (var d2 = 0; d2 < nDraws; d2++) {
        var uD2 = Math.max(uLo, Math.min(uHi, uHat + sdU * rng.stdNormal()));
        var kD2 = Math.exp(uD2);
        var g1D = Math.exp(lgammaLanczos(1.0 + 1.0 / kD2));
        var priorScNorm = priorRatio / g1D;
        var sumWtk = PRIOR_SERVICE_ESS * Math.pow(priorScNorm, kD2);
        for (var m = 0; m < normVals.length; m++) {
          sumWtk += weights[m] * Math.pow(normVals[m], kD2);
        }
        var invSk = rng.gamma(PRIOR_SERVICE_ESS + wSum2, 1.0 / Math.max(1e-12, sumWtk));
        var scReal = Math.pow(1.0 / Math.max(1e-12, invSk), 1.0 / kD2) * meanSEmp;
        var mom2 = weibullMoments(kD2, scReal);
        kDraws.push(kD2);
        scaleDraws.push(scReal);
        meanSDraws.push(mom2[0]);
        cs2Draws.push(mom2[1]);
      }
    }

    var zIndiv = [];
    for (var z = 0; z < nDraws; z++) zIndiv.push(rng.stdNormal());

    return {
      output_tier: tier,
      alpha_lam: alphaLam,
      beta_lam: betaLam,
      lam_mean: alphaLam / betaLam,
      alpha_walk: alphaW,
      beta_walk: betaW,
      walk_mean: alphaW / (alphaW + betaW),
      k_map: kMap,
      sd_log_k: sdU,
      mean_service_hat: meanSHat,
      lam_draws: lamDraws,
      walk_draws: walkDraws,
      k_draws: kDraws,
      scale_draws: scaleDraws,
      mean_s_draws: meanSDraws,
      cs2_draws: cs2Draws,
      z_indiv: zIndiv
    };
  }

  function evalCornerForServers(post, queueNow, numServers, slaMinutes, pDel) {
    var lamDraws = post.lam_draws;
    var msDraws = post.mean_s_draws;
    var cs2Draws = post.cs2_draws;
    var zIndiv = post.z_indiv;
    var nDraws = lamDraws.length;

    var invKeep = 1.0 / (1.0 - pDel);
    var lEff = queueNow * invKeep;
    var cF = numServers;

    var waits = [];
    var rhos = [];
    var slaOk = 0;
    var satCnt = 0;
    var sumRho = 0.0;

    for (var i = 0; i < nDraws; i++) {
      var lamTrue = lamDraws[i] * invKeep;
      var ms = msDraws[i];
      var cs2 = cs2Draws[i];
      var rho = (lamTrue * ms) / cF;
      rhos.push(rho);
      sumRho += rho;
      if (rho >= 1.0) satCnt += 1;

      var wBacklog = lEff >= cF
        ? ((lEff - cF + 1.0) / cF) * ms + ((1.0 + cs2) / (2.0 * cF)) * ms
        : 0.0;

      var meanW;
      if (rho < 0.995) {
        var wSs = allenCunneenWait(numServers, rho, ms, cs2, 1.0);
        meanW = wBacklog >= wSs ? wBacklog : wSs;
      } else {
        meanW = wBacklog + (rho - 0.995) * 30.0 + ((1.0 + cs2) / (2.0 * cF)) * ms;
      }
      if (meanW > OVERLOAD_CAP_MIN) meanW = OVERLOAD_CAP_MIN;

      var wDraw;
      if (meanW <= 1e-6) {
        wDraw = 0.0;
      } else {
        var varRel = (0.5 * (1.0 + cs2)) / Math.max(1.0, lEff + 1.0);
        var sigma = Math.sqrt(Math.log(1.0 + Math.min(4.0, varRel)));
        wDraw = meanW * Math.exp(sigma * zIndiv[i] - 0.5 * sigma * sigma);
        if (wDraw > OVERLOAD_CAP_MIN) wDraw = OVERLOAD_CAP_MIN;
      }

      waits.push(wDraw);
      if (wDraw <= slaMinutes) slaOk += 1;
    }

    waits.sort(function (a, b) { return a - b; });
    rhos.sort(function (a, b) { return a - b; });

    return {
      p_del: pDel,
      p_sla_met: slaOk / nDraws,
      p_saturation: satCnt / nDraws,
      p10_wait: sortedQuantile(waits, 0.10),
      p50_wait: sortedQuantile(waits, 0.50),
      p90_wait: sortedQuantile(waits, 0.90),
      p95_wait: sortedQuantile(waits, 0.95),
      mean_rho: sumRho / nDraws,
      p90_rho: sortedQuantile(rhos, 0.90)
    };
  }

  function classifyBelnapForServers(post, queueNow, numServers, slaMinutes, slaConfidence, pDelBounds) {
    var opt = evalCornerForServers(post, queueNow, numServers, slaMinutes, pDelBounds[0]);
    var pess = pDelBounds[1] > pDelBounds[0]
      ? evalCornerForServers(post, queueNow, numServers, slaMinutes, pDelBounds[1])
      : Object.assign({}, opt);

    var lowerPSafe = Math.min(opt.p_sla_met, pess.p_sla_met);
    var upperPSafe = Math.max(opt.p_sla_met, pess.p_sla_met);
    var lowerPSat = Math.min(opt.p_saturation, pess.p_saturation);
    var upperPSat = Math.max(opt.p_saturation, pess.p_saturation);

    var lamPt = post.lam_mean;
    var msPt = post.mean_service_hat;
    var rhoNaive = (lamPt * msPt) / numServers;
    var mmcMean = rhoNaive < 0.995 ? allenCunneenWait(numServers, rhoNaive, msPt, 1.0, 1.0) : Infinity;
    var mmcP95Proxy = Number.isFinite(mmcMean) ? mmcMean * 3.0 : Infinity;
    var naiveClaimsSafe = (rhoNaive < 0.95) && Number.isFinite(mmcP95Proxy) && (mmcP95Proxy <= slaMinutes);

    var verdict, reason;
    if (naiveClaimsSafe && (upperPSafe < slaConfidence || lowerPSat > 0.05)) {
      verdict = BELNAP_CONFLICT;
      reason = "CONFLICT: Naive M/M/c predicts safe (rho=" + rhoNaive.toFixed(2) + ", proxy p95=" + mmcP95Proxy.toFixed(1) + "m <= " + slaMinutes.toFixed(1) + "m), " +
        "but heavy-tailed Bayesian + backlog reality fails even at optimistic p_del=" + pDelBounds[0].toFixed(2) + " " +
        "(upper P(SLA)=" + (upperPSafe * 100.0).toFixed(1) + "% < " + (slaConfidence * 100.0).toFixed(0) + "%).";
    } else if (lowerPSafe >= slaConfidence && upperPSat <= 0.05) {
      verdict = BELNAP_RED;
      reason = "RED (Certified Safe): Across entire missingness band [" + pDelBounds[0].toFixed(2) + ", " + pDelBounds[1].toFixed(2) + "], " +
        "P(wait <= " + slaMinutes.toFixed(1) + "m) in [" + (lowerPSafe * 100.0).toFixed(1) + "%, " + (upperPSafe * 100.0).toFixed(1) + "%] >= " + (slaConfidence * 100.0).toFixed(0) + "% " +
        "and upper saturation prob " + (upperPSat * 100.0).toFixed(1) + "% <= 5%.";
    } else if (upperPSafe < slaConfidence || lowerPSat > 0.05) {
      verdict = BELNAP_GREY;
      reason = "GREY (Certified Overloaded): Fails SLA or stability even at optimistic p_del=" + pDelBounds[0].toFixed(2) + " " +
        "(upper P(SLA)=" + (upperPSafe * 100.0).toFixed(1) + "%, lower P(sat)=" + (lowerPSat * 100.0).toFixed(1) + "%). Add staff!";
    } else {
      verdict = BELNAP_EMPTY;
      reason = "EMPTY (Knightian Gap): Unlogged missingness [" + pDelBounds[0].toFixed(2) + ", " + pDelBounds[1].toFixed(2) + "] " +
        "straddles the SLA threshold (Kosoy credence [" + (lowerPSafe * 100.0).toFixed(1) + "%, " + (upperPSafe * 100.0).toFixed(1) + "%]). " +
        "Log walk-aways or narrow missingness!";
    }

    var throughputGuarantee = Math.min(1.0, 1.0 / Math.max(1.0, pess.mean_rho));
    return {
      belnap_verdict: verdict,
      verdict_reason: reason,
      opt_corner: opt,
      pess_corner: pess,
      lower_p_safe: lowerPSafe,
      upper_p_safe: upperPSafe,
      lower_p_sat: lowerPSat,
      upper_p_sat: upperPSat,
      rho_naive: rhoNaive,
      mmc_mean: mmcMean,
      mmc_p95_proxy: mmcP95Proxy,
      naive_claims_safe: naiveClaimsSafe,
      throughput_guarantee: throughputGuarantee
    };
  }

  function findRecommendedRoster(post, queueNow, slaMinutes, slaConfidence, pDelBounds, minStaff) {
    var mStaff = minStaff === undefined ? 1 : minStaff;
    var lamS = post.lam_draws.slice().sort(function (a, b) { return a - b; });
    var msS = post.mean_s_draws.slice().sort(function (a, b) { return a - b; });
    var worstLoad = (sortedQuantile(lamS, 0.90) / (1.0 - pDelBounds[1])) * sortedQuantile(msS, 0.90);
    var cStart = Math.max(mStaff, Math.floor(worstLoad) + 1);
    var cCap = Math.max(25, Math.ceil(worstLoad * 3.0) + 12);

    var cLowCheck = Math.max(mStaff, cStart - 2);
    var bestC = cCap;
    var bestEv = null;
    for (var cTry = cLowCheck; cTry <= cCap; cTry++) {
      var ev = classifyBelnapForServers(post, queueNow, cTry, slaMinutes, slaConfidence, pDelBounds);
      if (ev.belnap_verdict === BELNAP_RED) {
        bestC = cTry;
        bestEv = ev;
        break;
      }
    }
    if (!bestEv) {
      bestEv = classifyBelnapForServers(post, queueNow, cCap, slaMinutes, slaConfidence, pDelBounds);
      bestC = cCap;
    }

    return {
      recommended_c_star: bestC,
      belnap_verdict_at_c_star: bestEv.belnap_verdict,
      c_star_throughput_guarantee: roundN(bestEv.throughput_guarantee, 4),
      c_star_lower_p_sla_met: roundN(bestEv.lower_p_safe, 4),
      c_star_p95_wait_credal: [
        roundN(bestEv.opt_corner.p95_wait, 2),
        roundN(bestEv.pess_corner.p95_wait, 2)
      ]
    };
  }

  function gradeBookedForecasts(bookedForecasts, sortedEvents) {
    var graded = [];
    var absErrs = [];
    var cov80Hits = 0;
    var slaHits = 0;

    for (var i = 0; i < bookedForecasts.length; i++) {
      var fc = bookedForecasts[i];
      var lockMs = requireNonBoolInt(fc.locked_at_ms, "forecast.locked_at_ms", 0);
      var qAhead = requireNonBoolInt(fc.queue_len_at_lock, "forecast.queue_len_at_lock", 0);
      var p50 = requireFiniteFloat(fc.pred_p50_min, "forecast.pred_p50_min", 0.0, 1000.0);
      var p10 = requireFiniteFloat(fc.pred_p10_min, "forecast.pred_p10_min", 0.0, 1000.0);
      var p90 = requireFiniteFloat(fc.pred_p90_min, "forecast.pred_p90_min", 0.0, 1000.0);
      var sla = requireFiniteFloat(fc.sla_minutes, "forecast.sla_minutes", 0.1, 1000.0);

      var exitsSeen = 0;
      var realizedMs = null;
      for (var j = 0; j < sortedEvents.length; j++) {
        var ev = sortedEvents[j];
        if (ev.t_ms <= lockMs) continue;
        if (ev.kind === "served") {
          if (exitsSeen >= qAhead) {
            realizedMs = ev.t_ms;
            break;
          }
          exitsSeen += 1;
        } else if (ev.kind === "walkaway") {
          exitsSeen += 1;
        }
      }

      if (realizedMs === null) {
        graded.push({
          id: String(fc.id === undefined ? "" : fc.id),
          locked_at_ms: lockMs,
          status: "PENDING",
          remaining_ahead: Math.max(0, qAhead - exitsSeen),
          realized_wait_min: null,
          abs_err_min: null,
          in_80_interval: null,
          met_sla: null
        });
      } else {
        var realMin = Math.max(0.0, (realizedMs - lockMs) / 60000.0);
        var err = Math.abs(realMin - p50);
        var in80 = (p10 <= realMin && realMin <= p90);
        var met = (realMin <= sla);
        absErrs.push(err);
        if (in80) cov80Hits += 1;
        if (met) slaHits += 1;
        graded.push({
          id: String(fc.id === undefined ? "" : fc.id),
          locked_at_ms: lockMs,
          status: "GRADED",
          remaining_ahead: 0,
          realized_wait_min: roundN(realMin, 2),
          abs_err_min: roundN(err, 2),
          in_80_interval: in80,
          met_sla: met
        });
      }
    }

    var nGraded = absErrs.length;
    var errSum = 0.0;
    for (var k = 0; k < nGraded; k++) errSum += absErrs[k];

    return {
      total_booked: graded.length,
      n_graded: nGraded,
      n_pending: graded.length - nGraded,
      mae_min: nGraded > 0 ? roundN(errSum / nGraded, 2) : null,
      coverage_80_pct: nGraded > 0 ? roundN((100.0 * cov80Hits) / nGraded, 1) : null,
      realized_sla_pct: nGraded > 0 ? roundN((100.0 * slaHits) / nGraded, 1) : null,
      entries: graded
    };
  }

  function evaluateQueueTapSession(payload) {
    if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
      throw new Error("payload must be an object.");
    }
    var presetId = String(payload.venue_preset === undefined ? "agape_table_breakfast" : payload.venue_preset);
    if (!VENUE_PRESETS[presetId]) {
      throw new Error("Unknown venue_preset=" + presetId);
    }
    var preset = VENUE_PRESETS[presetId];

    var sessionStartMs = requireNonBoolInt(payload.session_start_ms === undefined ? 0 : payload.session_start_ms, "session_start_ms", 0);
    var nowMs = requireNonBoolInt(payload.now_ms === undefined ? sessionStartMs : payload.now_ms, "now_ms", sessionStartMs);
    var initialQ = requireNonBoolInt(payload.initial_queue_length === undefined ? 0 : payload.initial_queue_length, "initial_queue_length", 0, 5000);
    var initialC = requireNonBoolInt(payload.initial_servers === undefined ? preset.default_servers : payload.initial_servers, "initial_servers", 1, 200);
    var slaMinutes = requireFiniteFloat(payload.sla_minutes === undefined ? preset.default_sla_minutes : payload.sla_minutes, "sla_minutes", 0.5, 240.0);
    var slaConf = requireFiniteFloat(payload.sla_confidence === undefined ? preset.default_sla_confidence : payload.sla_confidence, "sla_confidence", 0.50, 0.99);
    var bucketMinutes = requireFiniteFloat(payload.bucket_minutes === undefined ? preset.default_bucket_minutes : payload.bucket_minutes, "bucket_minutes", 1.0, 60.0);
    var forgettingGamma = requireFiniteFloat(payload.forgetting_gamma === undefined ? preset.default_forgetting_gamma : payload.forgetting_gamma, "forgetting_gamma", 0.70, 1.00);

    var pBoundsRaw = payload.p_del_bounds === undefined ? preset.default_p_del_bounds : payload.p_del_bounds;
    if (!Array.isArray(pBoundsRaw) || pBoundsRaw.length !== 2) {
      throw new Error("p_del_bounds must be a 2-element array [p_L, p_U].");
    }
    var pDelLo = requireFiniteFloat(pBoundsRaw[0], "p_del_bounds[0]", 0.0, 0.70);
    var pDelHi = requireFiniteFloat(pBoundsRaw[1], "p_del_bounds[1]", pDelLo, 0.70);
    var pDelBounds = [pDelLo, pDelHi];

    var nDraws = requireNonBoolInt(payload.n_draws === undefined ? 600 : payload.n_draws, "n_draws", 50, 5000);
    var seed = requireNonBoolInt(payload.seed === undefined ? 42 : payload.seed, "seed", 0, 0x7FFFFFFF);

    var eventsRaw = payload.events === undefined ? [] : payload.events;
    if (!Array.isArray(eventsRaw)) throw new Error("events must be an array.");
    var sortedEvents = validateEventsZeroPii(eventsRaw, sessionStartMs, nowMs);

    var bookedRaw = payload.booked_forecasts === undefined ? [] : payload.booked_forecasts;
    if (!Array.isArray(bookedRaw)) throw new Error("booked_forecasts must be an array.");

    var stats = extractTapStatistics(sortedEvents, sessionStartMs, nowMs, initialQ, initialC, bucketMinutes, forgettingGamma);
    var post = fitOnlineTapPosteriors(stats, preset, pDelBounds, nDraws, seed);

    var curC = stats.current_servers;
    var qNow = stats.queue_now;
    var curEval = classifyBelnapForServers(post, qNow, curC, slaMinutes, slaConf, pDelBounds);
    var roster = findRecommendedRoster(post, qNow, slaMinutes, slaConf, pDelBounds, 1);
    var ledger = gradeBookedForecasts(bookedRaw, sortedEvents);

    var lamSorted = post.lam_draws.slice().sort(function (a, b) { return a - b; });
    var msSorted = post.mean_s_draws.slice().sort(function (a, b) { return a - b; });
    var cs2Sorted = post.cs2_draws.slice().sort(function (a, b) { return a - b; });
    var walkSorted = post.walk_draws.slice().sort(function (a, b) { return a - b; });

    var out = {
      kernel_version: KERNEL_VERSION,
      venue_preset: presetId,
      output_tier: post.output_tier,
      belnap_verdict: curEval.belnap_verdict,
      verdict_reason: curEval.verdict_reason,
      session_state: {
        elapsed_min: roundN(stats.elapsed_min, 2),
        queue_now: qNow,
        current_servers: curC,
        total_arrivals: stats.total_arrivals,
        total_served: stats.total_served,
        total_walkaways: stats.total_walkaways,
        unlogged_arrival_hits: stats.unlogged_arrival_hits,
        n_direct_service_samples: stats.n_direct_service,
        n_busy_service_samples: stats.n_busy_service,
        forgetting_gamma: roundN(forgettingGamma, 3),
        bucket_minutes: roundN(bucketMinutes, 1)
      },
      online_posteriors: {
        arrival_per_min_mean: roundN(post.lam_mean, 4),
        arrival_per_min_ci80: [
          roundN(sortedQuantile(lamSorted, 0.10), 4),
          roundN(sortedQuantile(lamSorted, 0.90), 4)
        ],
        service_mean_min_hat: roundN(post.mean_service_hat, 3),
        service_mean_min_ci80: [
          roundN(sortedQuantile(msSorted, 0.10), 3),
          roundN(sortedQuantile(msSorted, 0.90), 3)
        ],
        weibull_k_map: roundN(post.k_map, 3),
        weibull_cs2_median: roundN(sortedQuantile(cs2Sorted, 0.50), 3),
        walkaway_rate_mean: roundN(post.walk_mean, 4),
        walkaway_rate_ci80: [
          roundN(sortedQuantile(walkSorted, 0.10), 4),
          roundN(sortedQuantile(walkSorted, 0.90), 4)
        ]
      },
      credal_wait_prediction: {
        p_del_bounds: [roundN(pDelLo, 3), roundN(pDelHi, 3)],
        stated_sla_minutes: roundN(slaMinutes, 2),
        sla_confidence_target: roundN(slaConf, 3),
        pred_p10_wait_min_credal: [
          roundN(curEval.opt_corner.p10_wait, 2),
          roundN(curEval.pess_corner.p10_wait, 2)
        ],
        pred_p50_wait_min_credal: [
          roundN(curEval.opt_corner.p50_wait, 2),
          roundN(curEval.pess_corner.p50_wait, 2)
        ],
        pred_p90_wait_min_credal: [
          roundN(curEval.opt_corner.p90_wait, 2),
          roundN(curEval.pess_corner.p90_wait, 2)
        ],
        pred_p95_wait_min_credal: [
          roundN(curEval.opt_corner.p95_wait, 2),
          roundN(curEval.pess_corner.p95_wait, 2)
        ],
        kosoy_p_sla_met_interval: [
          roundN(curEval.lower_p_safe, 4),
          roundN(curEval.upper_p_safe, 4)
        ]
      },
      system_state_and_staffing: {
        rho_credal: [
          roundN(curEval.opt_corner.mean_rho, 4),
          roundN(curEval.pess_corner.mean_rho, 4)
        ],
        p_saturation_credal: [
          roundN(curEval.lower_p_sat, 4),
          roundN(curEval.upper_p_sat, 4)
        ],
        current_throughput_guarantee: roundN(curEval.throughput_guarantee, 4),
        recommended_c_star: roster.recommended_c_star,
        delta_servers_needed: roster.recommended_c_star - curC,
        c_star_throughput_guarantee: roster.c_star_throughput_guarantee,
        c_star_lower_p_sla_met: roster.c_star_lower_p_sla_met,
        c_star_p95_wait_credal: roster.c_star_p95_wait_credal
      },
      tier3_naive_mmc_reference: {
        rho_naive: roundN(curEval.rho_naive, 4),
        mmc_mean_wait_min: Number.isFinite(curEval.mmc_mean) ? roundN(curEval.mmc_mean, 2) : null,
        mmc_p95_proxy_min: Number.isFinite(curEval.mmc_p95_proxy) ? roundN(curEval.mmc_p95_proxy, 2) : null,
        naive_claims_safe: curEval.naive_claims_safe
      },
      booked_ledger_summary: ledger,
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
    VENUE_PRESETS: VENUE_PRESETS,
    BELNAP_RED: BELNAP_RED,
    BELNAP_GREY: BELNAP_GREY,
    BELNAP_EMPTY: BELNAP_EMPTY,
    BELNAP_CONFLICT: BELNAP_CONFLICT,
    TIER_1_LIVE_POSTERIOR: TIER_1_LIVE_POSTERIOR,
    TIER_2_INFRABAYESIAN_CREDAL: TIER_2_INFRABAYESIAN_CREDAL,
    TIER_3_WARMUP_SHRINKAGE: TIER_3_WARMUP_SHRINKAGE,
    TIER_4_PRIOR_ONLY: TIER_4_PRIOR_ONLY,
    createMulberry32: createMulberry32,
    lgammaLanczos: lgammaLanczos,
    weibullMoments: weibullMoments,
    erlangCWaitProb: erlangCWaitProb,
    allenCunneenWait: allenCunneenWait,
    canonicalJson: canonicalJson,
    sha256HexAsync: sha256HexAsync,
    evaluateQueueTapSession: evaluateQueueTapSession,
    gradeBookedForecasts: gradeBookedForecasts
  };
}));
