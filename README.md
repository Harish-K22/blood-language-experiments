# Blood Language: An Experimental Study of Ownership, Effects and Resource Management

Companion repository for the Medium article *Why Do We Need Another Programming Language in the Age of AI?*

This repository contains the programs, tests, scripts, raw measurements and compiler diagnostics from an exploratory comparison of three specific mechanisms in the [Blood programming language](https://blood-lang.org) (release 0.0.28, [source](https://github.com/anomalyco/blood)) against Rust, Python and C. It is **not** a ranking of programming languages. Blood describes itself as early pre-alpha; every result applies to that release, one laptop and the programs published here.

Nothing here measures AI coding agents. The repository makes no claim that Blood improves agent performance, reduces token use or yields more reliable AI-generated software.

## The three experiments

| # | Comparison | Question | Programs |
|---|---|---|---|
| 1 | Rust vs Blood (`01_ownership/`) | What changes when ownership origins are inferred rather than written as lifetimes? | 43-program borrow-acceptance matrix; a warehouse restock report in Blood and three Rust styles; a two-package experiment that edits a function body but not its signature |
| 2 | Python vs Blood (`02_effects/`) | What do typed effects (`needs`) and built-in deterministic testing catch that a good Python suite does not? | An outbox retry relay with the same 7 tests in both languages; nine planted hidden effects; scheduler and seeded-property tests |
| 3 | C vs Blood (`03_resources/`) | How do linear resource types and `defer` compare with manual cleanup, and what does native execution cost? | 8 resource/memory bugs; a manifest verifier (leaky C, corrected C, Blood) checked against Python's `zlib.crc32`; CRC-32 / FNV-1a / byte-histogram kernels against six C builds; a C host calling a Blood library |

Intentionally rejected programs are part of the design: matrix programs labelled *unsafe* and the hazard programs are expected to be refused or to trap. Rows where the result differs from expectation (false positives, accepted-but-flaky mutants) are reported as findings, not hidden. The final recorded run had no unexpected build or test failures; mistakes made while developing the experiments are listed in `OBSERVATIONS.md`.

## Follow-up: ownership-aware interface contracts (`04_interface_contracts/`)

A reader asked whether the inferred ownership footprint should be part of a package's interface artifact, since the contract-drift result above shows a body-only edit breaking a downstream package while the printed signatures stay identical. [`04_interface_contracts/`](04_interface_contracts/) investigates this: what Blood 0.0.28 already computes (source-level reading), a proof-of-concept extractor that hashes a function's signature plus ownership behaviour probed through the compiler's own `blood check` verdicts, a 21-state test matrix, and a fail-closed CLI. In that matrix (one library, one application) the proposed fingerprint detected 9 of 9 downstream breaks, against 2 of 9 for a textual signature digest, with 3 false positives; a separate fixture contains a missed break (a `Map` column), and narrowing a returned view is invisible. Start with [`04_interface_contracts/README.md`](04_interface_contracts/README.md) and [`COMMENT_FINDINGS.md`](04_interface_contracts/COMMENT_FINDINGS.md). The experiments above and their recorded results are unchanged; this directory has its own `SHA256SUMS.txt`.

## Key recorded findings

All numbers are read from `results/` (full tables in `RESULTS.md`).

**Ownership (Rust 1.75 vs Blood 0.0.28)**

| Finding | Evidence |
|---|---|
| 43 programs (32 unsafe, 11 safe): neither compiler accepted an unsafe program | `results/matrix` |
| Each wrongly refused 5 of the 11 safe programs, but different ones. Rust only: `c02`, `c05`, `c13`; Blood only: `c07c`, `c08b`, `c08c`; both: `c04`, `c15a` | `results/matrix` |
| Warehouse report: Rust refuses the direct translation (`E0502`); Blood accepts it. The Rust workarounds (clone, split borrows) compile and agree with Blood on 13/13 differential inputs | `results/app` |
| Allocation events for the Rust workarounds: 64,153 (clone) vs 44,153 (split) for 20,000 rows. Blood's counter is defined differently and is not directly comparable | `results/app` |
| Two borrowed-view narrowing cases (`c08b`, `c08c`) pass Blood's front-end check but are refused by the BIR verifier (`LenderKilled`) | `results/matrix` |
| Editing only the body of a library function made the downstream package fail with `live_view`, while the library's printed signatures stayed identical (digest `2a25bc40bff1`) | `results/drift` |
| 19 adversarial programs: no unsound acceptance found (this is not a proof of soundness) | `results/matrix` |

**Typed effects (Python 3.12 vs Blood)**

| Finding | Evidence |
|---|---|
| Both implementations pass the same 7 functional tests | `results/effects` |
| Of nine effects planted in a pure helper, Blood refused seven at compile time (`service_wiring`) | `results/effects` |
| Blood accepted two: `dbg` (documented) and `std.perf.now_ns()`; the latter made tests fail intermittently (`5p/2f` to `6p/1f` over 8 runs) | `results/effects` |
| Python suite (dependency injection, 24 runs): failed almost always for 2 mutants (0/24 and 1/24 passing), flaky or environment-dependent for 2 (12/24 each), passed all runs for 5 (including a ~400x slower suite, a 49,824-byte file written and 24,912 stdout lines) | `results/effects` |
| `Random.Fixed` is stateless; the native test engine refuses deterministic-scheduler tests; a planted bug was found at seed 7, shrunk and replayed | `results/sched` |

**Resource management (C vs Blood)**

| Implementation (300 entries, `ulimit -n 64`) | Correct error reports | `Too many open files` (wrong) |
|---|---:|---:|
| C, leaky cleanup | 60 | 240 |
| C, `goto cleanup` | 300 | 0 |
| Blood (linear `Fd` + `defer`) | 300 | 0 |

All three matched the `zlib.crc32` oracle on the normal manifest. Descriptor-misuse programs ran silently in C (also under ASan/UBSan/LSan) and were compile errors in Blood. See `results/hazards` and `results/verify`.

**Native performance** (32 MiB, median ms, pinned core; Clang C = `clang -O2 -march=x86-64-v3`, Checked = same plus bounds and overflow checks)

| Operation | Clang C | Checked Clang C | Blood |
|---|---:|---:|---:|
| CRC-32 | 63.33 | 63.54 | 65.42 |
| FNV-1a | 32.75 | 32.76 | 32.78 |
| Byte histogram | 9.25 | 14.38 | 11.52 |

Blood's binary was 256 KB (stripped C: about 14 KB) and its build took about 1 s (C: 0.07-0.13 s). The clean-room re-run reproduced these medians within 3.3% (`VERIFICATION.md`).

## Repository structure

```
01_ownership/   cases.py cases2.py (matrix)  app/{blood,rust}  drift/{blood,rust}  extras/  run_*.py
02_effects/     blood/  python/  sched/  run_*.py
03_resources/   hazards.py  c/  blood/{verify,bench}  interop/  run_*.py
04_interface_contracts/   follow-up study with its own README, src/, tests/, fixtures/, results/, SHA256SUMS.txt
tools/          harness, run_part.sh, run_all.sh, make_report.py, make_snippets.py, compare_runs.py, package.py
results/        csv + json + one log (.cmd/.out/.err) per command, per experiment
snippets/       25 article snippets cut verbatim from tested sources (INDEX.md maps each to source and evidence)
docs/           LAB_OVERVIEW.md (original archive README), PUBLICATION.md (what changed for publication)
RESULTS.md  OBSERVATIONS.md  EXPERIMENTS.md  RESEARCH_NOTES.md  REFERENCES.md  REPRODUCE.md  VERIFICATION.md
SHA256SUMS.txt  OMITTED.txt         checksums and omitted-file list of the original archive
SHA256SUMS.publication.txt          checksums of the files as published
```

## Environment

| Item | Version recorded |
|---|---|
| Blood | 0.0.28 (`#de7e0ab5`, store vintage `#b6a0044a`), source tag `v0.0.28` |
| Rust | rustc 1.75.0 (single files, no cargo) |
| Python | 3.12.3 (standard library only) |
| GCC / Clang | 13.3.0 (Ubuntu 13.3.0-6ubuntu2~24.04) / 18.1.3 |
| CPU | AMD Ryzen 7 5800H, 16 logical CPUs |
| OS | WSL2 Ubuntu 24.04, kernel 5.15.167.4-microsoft-standard-WSL2 |

Also needed: `taskset`, `strip`, `ldd`. Blood requires Clang 16+. See `REPRODUCE.md`; set `BLOOD_TC` (see `tools/env.sh`) if your toolchain is not on `PATH`.

## Reproducing

Run from the repository root on Linux or WSL2. Each step copies the sources to a scratch directory (`$LAB_SCRATCH`, default `~/blood-lab`), writes `results/<name>/`, then cleans up.

```sh
bash tools/run_part.sh 01_ownership run_matrix.py  matrix    # borrow matrix
bash tools/run_part.sh 01_ownership run_app.py     app       # warehouse report
bash tools/run_part.sh 01_ownership run_drift.py   drift     # body-only edit across packages
bash tools/run_part.sh 01_ownership run_extras.py  extras    # refinement-type guards
bash tools/run_part.sh 02_effects   run_effects.py effects   # hidden-effect mutants (about 5 min)
bash tools/run_part.sh 02_effects   run_sched.py   sched     # scheduler, seeds, shrink, replay
bash tools/run_part.sh 03_resources run_hazards.py hazards   # C vs Blood bugs
bash tools/run_part.sh 03_resources run_verify.py  verify    # manifest verifier, fd exhaustion
bash tools/run_part.sh 03_resources run_bench.py   bench     # CRC-32 / FNV-1a / histogram
bash tools/run_part.sh 03_resources run_interop.py interop   # C host calling Blood
python3 tools/make_report.py && python3 tools/make_snippets.py
```

Complete suite (about 15 minutes): `bash tools/run_all.sh`. Compare a new run with the recorded one: `python3 tools/compare_runs.py <recorded_dir> <new_dir>`.

## Known limitations

- One machine (a WSL2 laptop with other work running), one OS layer, Blood 0.0.28 only; timings are not portable.
- Blood is pre-alpha and its documentation says acceptance rules will change. Rust 1.75 is old, so diagnostic text will differ on current stable.
- Matrix ground-truth labels (safe/unsafe) are the author's judgement; the programs are included so they can be challenged.
- Programs are small; nothing here measures large-codebase behaviour, compile-time scaling or concurrency performance.
- The nine effect mutants are hand-written and illustrate a mechanism; they are not a base rate. Python was given its best case (dependency injection, standard library only; Hypothesis was not used).
- Three benchmark kernels only. Allocation counters differ between runtimes.
- Compiled binaries and 35 run outputs over 256 KiB were left out of the archive (`OMITTED.txt`); the runners regenerate them. Local usernames in recorded logs were redacted (`docs/PUBLICATION.md`).
- A refinement-type guard refusal inside `outbox.relay` was reproduced but not minimised (`tools/bisect_guard.sh`).
- This publication was prepared without re-running the experiments; the evidence is the recorded run plus the clean-room re-run described in `VERIFICATION.md`.

## Links and disclosure

- Blood website: <https://blood-lang.org>; repository: <https://github.com/anomalyco/blood>
- Claude Code (Anthropic) assisted with implementing and running these experiments and with preparing this repository. Reported results are the recorded outputs of the scripts in this repository.

## License

No license has been assigned yet (see `docs/PUBLICATION.md`). Blood itself is MIT-licensed by its authors and is not redistributed here, with one exception: `04_interface_contracts/results/newer_version_check/` holds unmodified copies of five Blood v0.0.30 source files and two release-note texts as evidence, with the MIT license text alongside (`LICENSE.blood-MIT.txt`, copyright (c) 2026 Anomaly).
