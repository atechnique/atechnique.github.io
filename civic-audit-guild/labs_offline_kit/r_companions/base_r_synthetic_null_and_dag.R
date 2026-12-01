#!/usr/bin/env Rscript
# =============================================================================
# Base-R Companion Script (Zero CRAN Packages Required!)
# For Biostatistics, Epidemiology & Quantitative Psychology Trainees
# (MRC Unit The Gambia at LSHTM Fajara / UTG Stats / University of Manitoba)
# License: GNU AGPLv3 | Attestation: probabilistic_structural
# =============================================================================

set.seed(20261130)

cat("=== 1. Synthetic Null Audit in Base R (TRUE d = 0.00, n = 20/cell, K = 25) ===\n")
n_sims <- 400
n_cell <- 20
k_vars <- 25

naive_hits <- 0
holm_hits  <- 0
exaggerated_d <- numeric(0)

for (s in seq_len(n_sims)) {
  p_vec <- numeric(k_vars)
  d_vec <- numeric(k_vars)
  for (k in seq_len(k_vars)) {
    g1 <- rnorm(n_cell, mean = 0, sd = 1)
    g2 <- rnorm(n_cell, mean = 0, sd = 1)
    tt <- t.test(g1, g2, var.equal = TRUE)
    p_vec[k] <- tt$p.value
    s_pool <- sqrt(((n_cell - 1) * var(g1) + (n_cell - 1) * var(g2)) / (2 * n_cell - 2))
    d_vec[k] <- (mean(g1) - mean(g2)) / s_pool
  }
  sig <- which(p_vec < 0.05)
  if (length(sig) > 0) {
    naive_hits <- naive_hits + 1
    exaggerated_d <- c(exaggerated_d, abs(d_vec[sig]))
  }
  if (any(p.adjust(p_vec, method = "holm") < 0.05)) {
    holm_hits <- holm_hits + 1
  }
}

cat(sprintf("  Naive 'any p < 0.05' False Discovery Rate : %.1f%%\n", 100 * naive_hits / n_sims))
cat(sprintf("  Mean |Cohen's d| among false positives    : %.2f (Type M Exaggeration!)\n", mean(exaggerated_d)))
cat(sprintf("  Holm-Bonferroni Guarded FDR               : %.1f%%\n\n", 100 * holm_hits / n_sims))

cat("=== 2. Collider Bias Demo in Base R (Skill -> Admitted <- Connections) ===\n")
N <- 3000
skill       <- rnorm(N)
connections <- rnorm(N)
admitted    <- (skill + connections) > 0.8

cat(sprintf("  Full Population cor(Skill, Connections)      : %+.3f\n", cor(skill, connections)))
cat(sprintf("  Inside Admitted Only (Conditioning Collider) : %+.3f\n\n",
            cor(skill[admitted], connections[admitted])))

cat("=== 3. Cinelli & Hazlett (2020) Omitted-Variable Robustness Value (RV_q=1) ===\n")
cinelli_hazlett_rv <- function(t_stat, df, q = 1.0) {
  f_q <- q * (abs(t_stat) / sqrt(df))
  f2  <- f_q^2
  0.5 * (sqrt(f2^2 + 4 * f2) - f2)
}
rv_demo <- cinelli_hazlett_rv(t_stat = 2.10, df = 45)
cat(sprintf("  For t = 2.10 (df = 45), RV_q=1 = %.1f%% of residual variance.\n", 100 * rv_demo))
