# Experiment design

Three comparisons, as asked. Each uses **ordinary programs with functional tests**, an independent check where one exists, and a negative result is a result. None of the programs is taken from the Blood documentation; where the docs have a nearby example I say how mine differs.

## Layout

```
01_ownership/   Rust vs Blood — ownership and lifetime inference
  cases.py cases2.py   43 small programs, each in Rust and in Blood, with a ground-truth label  -> run_matrix.py
  app/{blood,rust}     a warehouse restock report: one Blood program, three Rust styles           -> run_app.py
  drift/{blood,rust}   a library and an app; edit the library BODY only                         -> run_drift.py
  extras/refine        which guards discharge a refined parameter type                          -> run_extras.py
02_effects/     Python vs Blood — typed effects and deterministic testing
  blood/ python/       an outbox relay (retry, exponential backoff, jitter, audit log), same 7 tests  -> run_effects.py
  sched/               race / timeout under the deterministic scheduler; a seeded property with a planted bug -> run_sched.py
03_resources/   C vs Blood — resource management and native execution
  hazards.py           8 resource and memory bugs written in both languages                    -> run_hazards.py
  c/ blood/verify      a manifest verifier (stream files, CRC-32, report OK/FAIL/MISSING/ERROR) -> run_verify.py
  c/bench.c blood/bench three kernels, six builds                                              -> run_bench.py
  interop/             C host calling a Blood static library from 4 threads                    -> run_interop.py
tools/          harness (lablib.py, runm.c), run_part.sh, run_all.sh, make_report.py, make_snippets.py
results/        everything measured, one directory per experiment
snippets/       Medium-ready code, cut verbatim from verified sources
```

## 1. Rust vs Blood — ownership and lifetime inference

**Question.** The README promises memory safety "with no garbage collector and no lifetime parameters". What does inferring origins instead of writing them buy a programmer, what does it cost, and does the checker still refuse the unsafe programs?

**1a — acceptance matrix (43 programs).** Each program is small enough that its safety can be decided by reading it; the label `safe` is *my* judgement (not either compiler's) and is stored beside the source. Every program is compiled by `rustc 1.75` and `blood build --release`; accepted programs are run. Classes: *ok*, *false-positive* (safe program refused), *UNSOUND-ACCEPT* (unsafe program accepted — which would be a finding about the checker). 19 cases (`h01`–`h19`) are adversarial: they were written to find holes (recursion through summaries, nested containers, loop-carried views, `fork` capturing a view, `Box`, enum payloads, struct update, tuples of views, arenas). Several of my first drafts were wrong in ways the table makes visible and I fixed (see "what went wrong" in `OBSERVATIONS.md`).

**1b — the warehouse program.** A catalog of parallel columns (names, stock, audit trail) with a CSV-style parser and a `report` function that holds a label while calling two helpers (`restock`, `note`) that each write one other column. This is the situation where Blood's field-sensitive call summaries and Rust's `&mut self` disagree. Rust has three versions selected by `--cfg`: *naive* (the direct translation), *clone*, *split* (helpers take the one column). Controls: all three compiled Rust/Blood programs must produce **byte-identical output on 13 differential inputs** including malformed ones; unit tests in each language (the Blood suite includes a seeded property); allocation counts on two corpora (short labels that fit Blood's 23-byte inline `str`, and long labels that do not), with a note that the two runtimes count differently; run time as a median of 9 on 100 k rows with *buffered output in both languages* (my first version wrote one syscall per line and measured the kernel, not the programs); a "time to verdict after a one-line edit" loop.

**1c — contract drift.** Two Blood packages (`catalog_lib`, `report_app`) and two Rust crates. Five edits to the library's function **body** that never touch its signature; after each, re-check the downstream program and record where the error is reported and whether `blood map --sig` output changed (it is hashed). The Rust twin shows what a body-only edit can and cannot do when the signature spells out which column the helper may touch.

**1d — refinement guards.** Eleven tiny functions that pass a guarded value to `std.rand.below`, whose parameter is `u64 where self >= 1`.

## 2. Python vs Blood — typed effects and deterministic testing

**Question.** In a codebase whose tests fake the clock, the randomness and the filesystem, what happens when someone later adds a dependency the tests don't know about?

**The program.** `relay(job, policy, audit_path)` sends a job through a transport, retries with `base * 2^(n-1)` (capped) plus jitter, sleeps between attempts and appends one audit line per attempt. Blood: `needs { Transport, Clock, Random, Fs }` with a user-defined `service Transport`. Python: the most test-friendly style I know — every dependency is a field of a `Deps` dataclass, no module-level `time`/`random`. Seven identical tests in each language: first-try delivery with no sleep, exact backoff schedule on a fake clock, giving up, cap, unwritable audit trail, same-inputs-same-transcript, and a property over many random policies (200 seeds in Python; Blood's tape-driven test run for 8 seeds per default invocation).

**2a — mutants.** Nine hand-written mutants add *one* hidden dependency to the pure helper `backoff_ms` (wall-clock read, 20 ms real sleep, randomness, env var, file append, stdout print, stderr/`dbg`, subprocess, monotonic perf counter). Each patch is asserted to change the source (the first version of two mutants silently did not; the run now refuses an unchanged mutant). Python: the suite is run 24 times, spread over ≈ 9 s so a clock-parity bug can show, with an ambient environment variable set on alternate runs; I record the pass rate, suite time, stdout noise and bytes written outside the test's world. Blood: `blood test` verdict and the diagnostic.

**2b — scheduler and properties.** `race` and `with_timeout` tests under `std.tasks.Tasks.Deterministic` on the VM engine and the native engine; a property test against a deliberately buggy `base << attempt` on `u32`, searched with `--seeds 0:200`, shrunk, and replayed from the printed token. The Python suite has no equivalent of shrinking or replay tokens without a third-party library, and I did not install one.

## 3. C vs Blood — resource management and native execution

**3a — hazards.** Eight bugs written in both languages: leak a descriptor on an error path, double close, read through a stale descriptor, heap use-after-free, double free, heap overflow write, signed overflow, heap leak. C is built with `gcc -O2 -Wall -Wextra` (run) and with `-fsanitize=address,undefined` (run, with LeakSanitizer). Two of the C programs needed a `volatile` pointer: without it the optimizer deleted the bug, so even AddressSanitizer saw nothing and the double free "survived" — a fact worth knowing about C, recorded in `OBSERVATIONS.md`.

**3b — the verifier.** `verify MANIFEST` reads `<crc32-hex> <path>` lines, streams each file in 64 KiB chunks and prints `OK`/`FAIL`/`MISSING`/`ERROR` per entry plus a summary. Three implementations: C with `goto cleanup`, C with two leaky early returns, Blood with `defer` and a linear `Fd`. A deterministic tree of 200 files (0 B to 131 072 B, chunk-boundary sizes included), 5 missing paths, 3 directories (open succeeds, read fails `EISDIR`) and one `chmod 000` file; **Python's `zlib.crc32` is the oracle**, and every implementation must match it byte for byte. The leak experiment runs 300 entries under `ulimit -n 64`; LeakSanitizer runs on 20.

**3c — native execution.** CRC-32 (table), FNV-1a 64, byte histogram, over 32 MiB of xorshift data. Blood release is built through clang at x86-64-v3 by default, so the C contenders are gcc `-O2`, gcc `-O3 -march=x86-64-v3`, clang `-O2`/`-O3 -march=x86-64-v3`, and clang with bounds and overflow checks turned on (`-fsanitize=bounds,signed-integer-overflow,unsigned-integer-overflow -fsanitize-trap=all`), the closest C analogue to Blood's always-on checks. Results are cross-checked across all six builds before timing; runs are interleaved; each timing is the median of 5 in-process repetitions, and the reported number is the median of 7 process runs pinned to one core.

**3d — interop.** Blood exports `crc_crc32` and `crc_nth` with `@export`; `blood build --emit staticlib --emit-header`; a C host calls it from 4 pthreads on 1000 random buffers against its own CRC, then provokes a trap.

## Harness notes

- `tools/runm.c` is a 1 MiB forked-and-exec'd wrapper that reports exit status, wall time, user/system CPU and peak RSS **of one child**. Python's `wait4` reports a 25 MiB floor for every child (the forked interpreter's footprint), which my first version did; the RSS numbers in this archive come from `runm`.
- Every command's argv, status and timings are in `results/*/logs/*.cmd`; raw output beside it.
- Large generated inputs are not stored; they are regenerated from fixed seeds.

## Threats to validity (read before quoting any number)

1. **One machine, one OS layer.** WSL2 on a laptop that was also running other jobs. Timings are medians of interleaved runs, with load average recorded, but they are not portable. Ratios are more robust than milliseconds.
2. **Blood is pre-alpha.** Its own docs say acceptance rules will change. Everything here describes 0.0.28.
3. **Rust is 1.75 (December 2023)** built from a source tarball. Borrow-checking verdicts for these programs should match current stable; diagnostic text will not.
4. **Ground truth is mine.** I labelled each matrix program safe or unsafe by reading it. I got several wrong at first (listed in `OBSERVATIONS.md`); a reader may disagree with others.
5. **Programs are small.** Whole-program effects of a checker (error locality in a 100 k-line codebase, compile-time scaling) are not measured.
6. **Mutants are hand-written**, nine of them, all in one helper. They illustrate a mechanism; they do not estimate how often real hidden effects look like these.
7. **Python is given its best case** (dependency injection, no mocks, 200-seed loop) and **no third-party libraries**. Hypothesis, freezegun or similar would change the testing comparison (not the effect-typing one).
8. **Allocation counters differ** between the Rust and Blood runtimes; only the Rust-clone vs Rust-split delta is clean. Blood's inline 23-byte strings dominate its count on short labels.
9. **Kernels are three**, simple, single-threaded, and memory-bound or dependency-bound; they say nothing about vectorizable numeric code, allocation-heavy code or concurrency.
10. **C results depend on the optimizer** (two bug programs vanished at `-O2` until made `volatile`).
