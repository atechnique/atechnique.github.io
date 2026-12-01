#!/usr/bin/env Rscript
# =============================================================================
# Public Audit Receipt #000 (JDG-2026-000) — Base-R Independent Replication
# Zero CRAN packages required! Replicates the Dosage-Selection Trap & Seat Cost
# Multiplier for School Boards & Ministries of Education.
# License: GNU AGPLv3 | Attestation: probabilistic_structural
# =============================================================================

set.seed(20261201)

n_assigned <- 4000
n_control  <- 4000
tau_true   <- 0.00  # Strictly ZERO software effect!

u_a    <- rnorm(n_assigned)
mins_a <- pmax(0, 14.0 + 13.5 * u_a + rnorm(n_assigned, 0, 6.0))
gain_a <- 0.48 * u_a + tau_true + rnorm(n_assigned, 0, 0.88)

u_c    <- rnorm(n_control)
gain_c <- 0.48 * u_c + rnorm(n_control, 0, 0.88)

cohen_d <- function(x, y) {
  nx <- length(x); ny <- length(y)
  sp <- sqrt(((nx - 1) * var(x) + (ny - 1) * var(y)) / (nx + ny - 2))
  (mean(x) - mean(y)) / sp
}

itt_tt <- t.test(gain_a, gain_c, var.equal = TRUE)
itt_d  <- cohen_d(gain_a, gain_c)

active_mask <- mins_a >= 30.0
vend_tt     <- t.test(gain_a[active_mask], gain_a[!active_mask], var.equal = TRUE)
vend_d      <- cohen_d(gain_a[active_mask], gain_a[!active_mask])

cat("=== Public Audit Receipt #000 (Base-R Replication) ===\n")
cat(sprintf("  Planted Software Causal Effect (tau) : %+.2f SD\n", tau_true))
cat(sprintf("  Unbiased RCT Intention-to-Treat (ITT): %+.3f SD (p = %.3f)\n", itt_d, itt_tt$p.value))
cat(sprintf("  Share Reaching >= 30 Min/Week        : %.1f%%\n", 100 * mean(active_mask)))
cat(sprintf("  Spurious Vendor 'Dosage' Effect      : %+.2f SD (t = %.1f, p = %.2e)\n\n",
            vend_d, vend_tt$statistic, vend_tt$p.value))

enrolled   <- 130000
seat_price <- 35.00
total_usd  <- enrolled * seat_price
cat(sprintf("=== Seat-License Multiplier (%d seats @ $%.2f = $%s/yr) ===\n",
            enrolled, seat_price, format(total_usd, big.mark = ",")))
for (r in c(1.00, 0.17, 0.08, 0.04, 0.02)) {
  eff <- total_usd / round(enrolled * r)
  cat(sprintf("  Take-up %5.1f%% -> Effective Cost = $%7.2f / active student (%.1fx)\n",
              100 * r, eff, eff / seat_price))
}
