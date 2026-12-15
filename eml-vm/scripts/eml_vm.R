# ==============================================================================
# eml_vm.R — Zero-Dependency Base R Polarity-Typed EML Bytecode VM & Reverse AD
# ==============================================================================
# BSA-R / PARHDM Cross-Language Parity Runtime (Base R Only — 0 External Packages)
#
# Executes the exact same 3-opcode Polarity-Typed EML JSON schema as:
#   - Python (`eml_dag_exporter.py`, `bayesian-queue-repo/eml_queue_vm.py`)
#   - Browser JS (`eml_cobordism_vm_sandbox.html`)
#   - Formal Proof (`bsa-r/lean/PolarityTypedEML.lean`)
#
# License: GNU AGPLv3 | Attestation: probabilistic_structural
# ==============================================================================

OP_EML_POS    <- 0L  # exp(u) + c^2       -> polarity: POS (R>0)
OP_EML_SIGNED <- 1L  # exp(u) - ln(v_pos) -> polarity: SIGNED (R)
OP_MUL        <- 2L  # p * q              -> polarity: SIGNED (R)

# ------------------------------------------------------------------------------
# Minimal Zero-Dependency Base R JSON Parser (RFC 8259 subset for EML JSON)
# ------------------------------------------------------------------------------
parse_json_str <- function(txt) {
  chars <- strsplit(txt, "", fixed = TRUE)[[1L]]
  n <- length(chars)
  pos <- 1L

  skip_ws <- function() {
    while (pos <= n && chars[pos] %in% c(" ", "\t", "\n", "\r")) {
      pos <<- pos + 1L
    }
  }

  parse_string <- function() {
    pos <<- pos + 1L # skip opening "
    buf <- character(0L)
    while (pos <= n) {
      ch <- chars[pos]
      if (ch == "\"") {
        pos <<- pos + 1L
        return(paste0(buf, collapse = ""))
      }
      if (ch == "\\") {
        pos <<- pos + 1L
        esc <- chars[pos]
        if (esc == "n") buf <- c(buf, "\n")
        else if (esc == "r") buf <- c(buf, "\r")
        else if (esc == "t") buf <- c(buf, "\t")
        else if (esc == "u") {
          hex <- paste0(chars[(pos + 1L):(pos + 4L)], collapse = "")
          buf <- c(buf, intToUtf8(strtoi(hex, 16L)))
          pos <<- pos + 4L
        } else {
          buf <- c(buf, esc)
        }
        pos <<- pos + 1L
      } else {
        buf <- c(buf, ch)
        pos <<- pos + 1L
      }
    }
    stop("Unterminated JSON string")
  }

  parse_number <- function() {
    start <- pos
    while (pos <= n && grepl("^[0-9eE.+\\-]$", chars[pos])) {
      pos <<- pos + 1L
    }
    as.numeric(paste0(chars[start:(pos - 1L)], collapse = ""))
  }

  parse_array <- function() {
    pos <<- pos + 1L # skip [
    skip_ws()
    out <- list()
    if (pos <= n && chars[pos] == "]") {
      pos <<- pos + 1L
      return(out)
    }
    idx <- 1L
    repeat {
      skip_ws()
      out[[idx]] <- parse_value()
      idx <- idx + 1L
      skip_ws()
      if (pos <= n && chars[pos] == ",") {
        pos <<- pos + 1L
      } else if (pos <= n && chars[pos] == "]") {
        pos <<- pos + 1L
        return(out)
      } else {
        stop(sprintf("Malformed JSON array at pos %d", pos))
      }
    }
  }

  parse_object <- function() {
    pos <<- pos + 1L # skip {
    skip_ws()
    out <- list()
    if (pos <= n && chars[pos] == "}") {
      pos <<- pos + 1L
      return(out)
    }
    repeat {
      skip_ws()
      key <- parse_string()
      skip_ws()
      if (pos > n || chars[pos] != ":") stop(sprintf("Expected ':' at pos %d", pos))
      pos <<- pos + 1L
      skip_ws()
      val <- parse_value()
      out[[key]] <- val
      skip_ws()
      if (pos <= n && chars[pos] == ",") {
        pos <<- pos + 1L
      } else if (pos <= n && chars[pos] == "}") {
        pos <<- pos + 1L
        return(out)
      } else {
        stop(sprintf("Malformed JSON object at pos %d", pos))
      }
    }
  }

  parse_value <- function() {
    skip_ws()
    if (pos > n) stop("Unexpected end of JSON")
    ch <- chars[pos]
    if (ch == "{") return(parse_object())
    if (ch == "[") return(parse_array())
    if (ch == "\"") return(parse_string())
    if (ch == "t") { pos <<- pos + 4L; return(TRUE) }
    if (ch == "f") { pos <<- pos + 5L; return(FALSE) }
    if (ch == "n") { pos <<- pos + 4L; return(NULL) }
    return(parse_number())
  }

  parse_value()
}

read_eml_json <- function(path) {
  txt <- paste(readLines(path, warn = FALSE, encoding = "UTF-8"), collapse = "\n")
  obj <- parse_json_str(txt)
  if (!is.null(obj$program) && is.list(obj$program$ops)) return(obj$program)
  obj
}

# ------------------------------------------------------------------------------
# Static Polarity Type Checker (Mirrors Lean 4 + Python + JS verifyProgram())
# ------------------------------------------------------------------------------
verify_eml_program <- function(prog) {
  errors <- character(0L)
  if (!is.list(prog) || is.null(prog$inputs) || is.null(prog$ops) || is.null(prog$readout)) {
    return(list(ok = FALSE, errors = "Malformed program object", polarities = character(0L), byte_length = 0L))
  }
  n_in <- length(prog$inputs)
  n_ops <- length(prog$ops)
  polarities <- character(n_in + n_ops)
  for (i in seq_len(n_in)) {
    pol <- prog$inputs[[i]]$polarity
    if (is.null(pol) || !(pol %in% c("POS", "SIGNED"))) {
      errors <- c(errors, sprintf("input[%d]: invalid polarity", i - 1L))
      pol <- "SIGNED"
    }
    polarities[i] <- pol
  }

  edge_count <- 0L

  check_lin <- function(lin, label, cur_slot_0, require_pos) {
    if (!is.list(lin) || is.null(lin$terms)) {
      errors <<- c(errors, sprintf("%s: missing linear form", label))
      return()
    }
    b <- as.numeric(lin$b)
    if (length(b) != 1L || !is.finite(b)) {
      errors <<- c(errors, sprintf("%s: non-finite bias", label))
      return()
    }
    terms <- lin$terms
    edge_count <<- edge_count + length(terms)
    any_pos_w <- FALSE
    for (t in terms) {
      idx0 <- as.integer(t$idx)
      w <- as.numeric(t$w)
      if (is.na(idx0) || idx0 < 0L || idx0 >= cur_slot_0) {
        errors <<- c(errors, sprintf("%s: illegal register idx %d >= %d", label, idx0, cur_slot_0))
        next
      }
      if (!is.finite(w)) {
        errors <<- c(errors, sprintf("%s: non-finite weight", label))
        next
      }
      if (require_pos) {
        if (polarities[idx0 + 1L] != "POS") {
          errors <<- c(errors, sprintf(
            "POLARITY TYPE ERROR at %s: reg r%d is %s, expected POS (R>0) for ln()",
            label, idx0, polarities[idx0 + 1L]
          ))
        }
        if (w < 0.0) {
          errors <<- c(errors, sprintf("POLARITY TYPE ERROR at %s: negative weight %g into ln() port", label, w))
        }
        if (w > 0.0) any_pos_w <- TRUE
      }
    }
    if (require_pos) {
      if (b < 0.0) {
        errors <<- c(errors, sprintf("POLARITY TYPE ERROR at %s: negative bias %g into ln() port", label, b))
      }
      if (!(b > 0.0 || any_pos_w)) {
        errors <<- c(errors, sprintf("POLARITY TYPE ERROR at %s: degenerate ln(0) port", label))
      }
    }
  }

  for (k in seq_len(n_ops)) {
    inst <- prog$ops[[k]]
    cur_slot_0 <- n_in + k - 1L
    op <- as.integer(inst$op)
    if (op == OP_EML_POS) {
      check_lin(inst$u, sprintf("op[%d](EML_POS.u)", k - 1L), cur_slot_0, FALSE)
      if (!is.finite(as.numeric(inst$c))) errors <- c(errors, sprintf("op[%d]: non-finite c", k - 1L))
      polarities[n_in + k] <- "POS"
    } else if (op == OP_EML_SIGNED) {
      check_lin(inst$u, sprintf("op[%d](EML_SIGNED.u)", k - 1L), cur_slot_0, FALSE)
      check_lin(inst$v, sprintf("op[%d](EML_SIGNED.v)", k - 1L), cur_slot_0, TRUE)
      polarities[n_in + k] <- "SIGNED"
    } else if (op == OP_MUL) {
      check_lin(inst$p, sprintf("op[%d](MUL.p)", k - 1L), cur_slot_0, FALSE)
      check_lin(inst$q, sprintf("op[%d](MUL.q)", k - 1L), cur_slot_0, FALSE)
      polarities[n_in + k] <- "SIGNED"
    } else {
      errors <- c(errors, sprintf("op[%d]: unknown opcode %d", k - 1L, op))
      polarities[n_in + k] <- "SIGNED"
    }
  }

  check_lin(prog$readout, "readout", n_in + n_ops, FALSE)
  byte_length <- n_ops * 10L + edge_count * 9L + 8L
  list(ok = length(errors) == 0L, errors = errors, polarities = polarities, byte_length = byte_length)
}

# ------------------------------------------------------------------------------
# Exact Forward + Reverse-Mode AD Evaluator (Strict Unclamped IEEE-754 double)
# ------------------------------------------------------------------------------
eval_eml_with_grad <- function(prog, input_values) {
  n_in <- length(prog$inputs)
  n_ops <- length(prog$ops)
  if (length(input_values) != n_in) {
    stop(sprintf("Expected %d inputs, got %d", n_in, length(input_values)))
  }

  vals <- numeric(n_in + n_ops)
  for (i in seq_len(n_in)) {
    vf <- as.numeric(input_values[i])
    if (prog$inputs[[i]]$polarity == "POS" && !(vf > 0.0)) {
      stop(sprintf("Input '%s' declared POS (R>0), got %g", prog$inputs[[i]]$name, vf))
    }
    vals[i] <- vf
  }

  cache_a <- numeric(n_ops)
  cache_b <- numeric(n_ops)

  eval_lin <- function(lin) {
    acc <- as.numeric(lin$b)
    for (t in lin$terms) {
      acc <- acc + as.numeric(t$w) * vals[as.integer(t$idx) + 1L]
    }
    acc
  }

  for (k in seq_len(n_ops)) {
    inst <- prog$ops[[k]]
    dst <- n_in + k
    op <- as.integer(inst$op)
    if (op == OP_EML_POS) {
      u <- eval_lin(inst$u)
      eu <- exp(u)
      c_val <- as.numeric(inst$c)
      cache_a[k] <- eu
      vals[dst] <- eu + c_val * c_val
    } else if (op == OP_EML_SIGNED) {
      u <- eval_lin(inst$u)
      v <- eval_lin(inst$v)
      if (!(v > 0.0)) stop(sprintf("Domain violation v=%g at op[%d]", v, k - 1L))
      eu <- exp(u)
      cache_a[k] <- eu
      cache_b[k] <- v
      vals[dst] <- eu - log(v)
    } else if (op == OP_MUL) {
      p <- eval_lin(inst$p)
      q <- eval_lin(inst$q)
      cache_a[k] <- p
      cache_b[k] <- q
      vals[dst] <- p * q
    } else {
      stop(sprintf("Unknown opcode %d", op))
    }
  }

  f_val <- eval_lin(prog$readout)

  # Reverse-mode AD
  adj <- numeric(n_in + n_ops)
  for (t in prog$readout$terms) {
    adj[as.integer(t$idx) + 1L] <- adj[as.integer(t$idx) + 1L] + as.numeric(t$w)
  }

  if (n_ops > 0L) {
    for (k in seq(n_ops, 1L, by = -1L)) {
      g <- adj[n_in + k]
      if (g == 0.0) next
      inst <- prog$ops[[k]]
      op <- as.integer(inst$op)
      if (op == OP_EML_POS) {
        du <- g * cache_a[k]
        for (t in inst$u$terms) {
          idx1 <- as.integer(t$idx) + 1L
          adj[idx1] <- adj[idx1] + du * as.numeric(t$w)
        }
      } else if (op == OP_EML_SIGNED) {
        du <- g * cache_a[k]
        dv <- -g / cache_b[k]
        for (t in inst$u$terms) {
          idx1 <- as.integer(t$idx) + 1L
          adj[idx1] <- adj[idx1] + du * as.numeric(t$w)
        }
        for (t in inst$v$terms) {
          idx1 <- as.integer(t$idx) + 1L
          adj[idx1] <- adj[idx1] + dv * as.numeric(t$w)
        }
      } else if (op == OP_MUL) {
        dp <- g * cache_b[k]
        dq <- g * cache_a[k]
        for (t in inst$p$terms) {
          idx1 <- as.integer(t$idx) + 1L
          adj[idx1] <- adj[idx1] + dp * as.numeric(t$w)
        }
        for (t in inst$q$terms) {
          idx1 <- as.integer(t$idx) + 1L
          adj[idx1] <- adj[idx1] + dq * as.numeric(t$w)
        }
      }
    }
  }

  list(f = f_val, grad = adj[seq_len(n_in)])
}

eval_eml_program <- function(prog, input_values) {
  eval_eml_with_grad(prog, input_values)$f
}

# ------------------------------------------------------------------------------
# Standalone Parity Self-Test (run via: Rscript bsa-r/r/eml_vm.R)
# ------------------------------------------------------------------------------
if (sys.nframe() == 0L) {
  cat("=== BASE R (0-DEP) POLARITY-TYPED EML VM PARITY AUDIT ===\n")

  # 1. Verify ill-typed program is rejected statically
  bad_prog <- list(
    inputs = list(list(name = "z1", polarity = "SIGNED")),
    ops = list(list(
      op = OP_EML_SIGNED,
      u = list(terms = list(), b = 0),
      v = list(terms = list(list(idx = 0, w = -0.2555)), b = 1)
    )),
    readout = list(terms = list(list(idx = 1, w = 1)), b = 0)
  )
  bad_v <- verify_eml_program(bad_prog)
  cat(sprintf("Ill-typed rejected: %s | %s\n", !bad_v$ok, paste(bad_v$errors, collapse = "; ")))
  if (bad_v$ok) stop("FAIL: ill-typed program was not rejected!")

  # 2. Cross-check all 4 exported PyTorch DAGs via cross_check_manifest.json
  manifest_path <- "c:/Users/Vivian/Desktop/DreamLLM/eml_exported_dags/cross_check_manifest.json"
  manifest <- parse_json_str(paste(readLines(manifest_path, warn = FALSE), collapse = "\n"))

  check_artifact <- function(file_path, probes_list, py_outputs) {
    prog <- read_eml_json(file_path)
    v <- verify_eml_program(prog)
    if (!v$ok) stop(sprintf("VERIFY FAILED on %s: %s", file_path, paste(v$errors, collapse = "; ")))
    max_py_err <- 0.0
    max_ad_err <- 0.0
    h <- 1e-6
    for (i in seq_along(probes_list)) {
      pt <- as.numeric(unlist(probes_list[[i]]))
      res <- eval_eml_with_grad(prog, pt)
      max_py_err <- max(max_py_err, abs(res$f - as.numeric(py_outputs[[i]])))
      for (d in seq_along(pt)) {
        pt_p <- pt; pt_p[d] <- pt_p[d] + h
        pt_m <- pt; pt_m[d] <- pt_m[d] - h
        fd <- (eval_eml_program(prog, pt_p) - eval_eml_program(prog, pt_m)) / (2.0 * h)
        max_ad_err <- max(max_ad_err, abs(res$grad[d] - fd))
      }
    }
    cat(sprintf(
      "%-35s | ops=%d (%3dB) | max|Py-R|=%.2e | max_R_AD=%.2e\n",
      basename(file_path), length(prog$ops), v$byte_length, max_py_err, max_ad_err
    ))
    if (max_py_err > 1e-13 || max_ad_err > 1e-7) {
      stop(sprintf("PARITY FAILURE on %s!", file_path))
    }
  }

  for (entry in manifest) {
    check_artifact(entry$file, entry$probes, entry$py_outputs)
  }

  # 3. Cross-check live Gemini-discovered bayesian-queue-repo/verified_queue_bound.json
  qb_path <- "c:/Users/Vivian/Desktop/DreamLLM/bayesian-queue-repo/verified_queue_bound.json"
  qb <- read_eml_json(qb_path)
  qb_probes <- lapply(qb$meta$verification_probes, function(x) x$inputs)
  qb_outs   <- lapply(qb$meta$verification_probes, function(x) x$py_output)
  check_artifact(qb_path, qb_probes, qb_outs)

  cat("ALL 5 BASE-R PARITY & REVERSE-AD CHECKS PASSED.\n")
}
