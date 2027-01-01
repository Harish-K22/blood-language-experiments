# Experimental design

Compiler: `blood 0.0.28`. Every experiment uses the released binary; nothing was built from source. All Blood caches and scratch files live in `/dev/shm` (`tools/env04.sh`), one cold cache per run, because the WSL disk image sits on a nearly full system drive.

## Layout

```
fixtures/drift_original/   byte-identical copy of the published two-package fixtures (01_ownership/drift/blood)
fixtures/matrix/           library (8 public functions) + application (6 call sites) for the test matrix
fixtures/blindspot/        library/application with a Map column (an unsupported probe type)
src/ifacefp.py             the fingerprint: probe generation, contract artifact, canonical hashing, semantic diff
src/extract.py, harness.py, variants.py, ifacefp_cli.py
run_repro.py    4a  reproduce E0-E4
run_matrix.py   4b  21 library states (baseline + 20 edits)
run_cutoff.py   4c  compiler re-check work after each edit (--self-profile)
run_stability.py 4d fingerprint stability
run_blindspot.py 4e a by-design blind spot
tests/          invariant tests over the recorded results
tools/          run04.sh, run_all04.sh, make_results.py, compare04.py, make_snippets.py
results/        csv/json/artifacts/logs, plus failed_attempts/, compiler_build_attempt/, newer_version_check/
```

## 4a. Reproduction (`run_repro.py`)

Same five edits as `01_ownership/run_drift.py`, applied to a copy of the published fixtures (checked byte-identical). For each case: the edit as a unified diff, `blood map --sig` listing (whole-listing digest **and** per-function digest), the proposed contract, library and downstream verdicts with diagnostic code and location, cold and warm check times. The downstream verdicts and listing digests are compared with `results/drift/drift.csv`. Purpose: confirm the original observations and find out why E4's digest moved.

## 4b. Test matrix (`run_matrix.py`, `src/variants.py`)

Hypotheses were written into `variants.py` **before** the first run (fingerprint changes? which function should the diff name? what kind of change?). 21 states of the library: baseline; whitespace/comments; local variable; arithmetic rewrite; reordering; private-helper extraction; additional written field (direct, one helper, two nested helpers); removed write; a different public function written; returned-view origin narrowed (`pick`) and moved (`label`); public parameter type; added private function; added public function; new `needs`; rare-branch write; dead-branch write; new `fails`. For each: the textual listing, contract, semantic diff against the baseline, and the verdict of the unmodified application per call site. The application's six call sites each hold a view of one column across one call, so an edit's effect is visible per site. Controls in every run: a probe with a call but no held view must compile, a probe with an inline write under a held view must be refused.

## 4c. Compiler cut-off (`run_cutoff.py`)

Warm the cache with the unmodified workspace, apply **one** edit, run `blood --self-profile check`, read the number of stage producers in the query wave. Two independent repetitions with separate caches. No probe package is present. Tests an internal mechanism from outside: does the compiler re-check downstream callers only when the summary changed?

## 4d. Stability (`run_stability.py`)

Baseline, the published E1 edit and a pure refactor, each extracted in three workspaces with different names/depths and fresh caches. Canonical JSON must be byte-identical within a group.

## 4e. Blind spot (`run_blindspot.py`)

A `Map<str, str>` column (not supported by the probes). Edit BA writes a `Vec` column, edit BB writes the `Map` column; the downstream verdict is the ground truth; the prediction (written beforehand): BA detected, BB missed.

## 4f. Fail-closed extraction (`run_failsafe.py`)

Added after an independent review. Six cases: F0 healthy control; F1 the library has a type error; F2-F5 wrap the real `blood` in a shim that makes `check` silently succeed (F2), crash with uninterpretable output (F3), report a wrong refusal count (F4), or lose the positive control line (F5). Required: the API raises `ExtractionError`; the CLI exits 3 and writes nothing; with `--allow-incomplete` the artifact is `complete: false` with no fingerprint; `diff` exits 2 on it. Result: F0 succeeds, F1-F5 all fail closed (`results/failsafe`, `RESULTS.md` section 8).

## Failure attribution

Computed from 4b by `tools/make_results.py`: for each downstream-breaking edit, (1) the first downstream diagnostic, (2) the `blood map --sig` diff, (3) the semantic diff, and whether each names the library function that is called on the failing source line. The function on the failing line is found by a regex on the downstream source line; the same join is the proposed tool's `blame` command. It measures the information available, not a causal analysis.

## What the fingerprint contains

Per public function: name; parsed signature (parameter modes, names, types, return type, `needs`, `fails`, declared `from`); ownership part: `may_change` (parameter → sorted column names whose probe was refused), `result_borrows` (parameters whose mutation conflicts with the returned view), and `unsupported` reasons. Schema `blood-iface-contract/1`. Canonical JSON (sorted keys, compact separators, ASCII), SHA-256 per function, package fingerprint = SHA-256 of the sorted `name hash` lines. Bodies are never hashed. A second hash over the signature part alone (`signature_only_fingerprint`) is stored so a reader can tell which part moved.

## Compiler attempt

An attempt to build a patched compiler failed for memory reasons; see `results/compiler_build_attempt/README.md`. It is part of the design record because it is why the oracle approach was used.
