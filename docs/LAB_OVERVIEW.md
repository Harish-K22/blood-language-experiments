# Blood 0.0.28 against Rust, Python and C — a measured lab

Three comparisons, each built from ordinary programs with functional tests, every one actually compiled and run:

| comparison | question | programs |
|---|---|---|
| **Rust vs Blood** | does inferring ownership origins instead of writing lifetimes change which programs you can write? | 43-program acceptance matrix; a warehouse report in Blood and three Rust styles; a library/app drift experiment |
| **Python vs Blood** | what do typed effects and built-in deterministic testing catch that a good Python test suite does not? | an outbox relay (retry, backoff, jitter, audit log) with the same 7 tests; nine hidden-effect mutants; scheduler and property tests |
| **C vs Blood** | resource management and native execution | 8 resource/memory bugs; a manifest verifier checked against Python's `zlib.crc32`; three kernels against six C builds; C calling a Blood library |

Blood is **early pre-alpha** (its own README says so, and so does its security policy). Everything here is about release 0.0.28 on one AMD Ryzen 7 laptop under WSL2.

## What the measurements say, in ten lines

1. Of 43 small programs, **neither compiler accepted an unsafe one**; each wrongly refused 5 of the 11 safe ones, but *different* ones. Blood accepts "view of one field + helper that writes another" (Rust: `E0502`); Rust accepts "narrow which argument a returned view borrows" (Blood's second-stage verifier refuses it).
2. Blood's borrow precision is real but **lives in call summaries that are inferred, not written**: editing a library function's *body* made a downstream package fail while the library's printed signatures stayed byte-identical.
3. Of nine hidden effects planted in a pure helper, a well-built Python suite failed almost every run on two (both perturb a value the tests assert), was flaky or environment-dependent on two, and passed five while writing a 50 KB file, printing 24,912 lines, running 400× slower or spawning processes. Blood refused seven at compile time (`service_wiring`, naming the service and the call) — and **accepted two**: `dbg` and `std.perf.now_ns()`.
4. Deterministic testing (virtual clock, in-memory filesystem, fixed randomness, seeded properties with shrinking and replay tokens) works out of the box; `Random.Fixed` is stateless, and the native test engine refuses to pretend to schedule.
5. Descriptor bugs (leak, double close, stale descriptor) run silently in C, even under the sanitizers; in Blood they are compile errors. A leaky C verifier answered 240 of 300 entries with the wrong error once it ran out of descriptors.
6. Heap bugs: C at `-O2 -Wall -Wextra` is silent on four of five; Blood refuses the two ownership ones and turns the other two into exit-101 traps with a source location.
7. Native speed: a tie on dependency-bound kernels; on a byte histogram Blood is 1.24× clang's unchecked time and 0.80× clang's with bounds/overflow checks compiled in.
8. Costs: a 256 KB binary instead of 14 KB, ~1 s builds instead of ~0.1 s, and a different set of ownership papercuts to learn.
9. C → Blood interop (static library, 4 threads, trap codes) works as documented.
10. I got several things wrong on the way (ground truth, patches that did nothing, a harness that measured syscalls). They are listed in `OBSERVATIONS.md`; the archive is built so you can check the rest.

## Read in this order

| file | what it is |
|---|---|
| `OBSERVATIONS.md` | the analysis: findings with evidence and strength ratings; what went wrong |
| `RESULTS.md` | every measured number, generated from `results/` |
| `snippets/` | **25 Medium-ready snippets** (code and recorded output), each cut verbatim from a source that was compiled and tested; `INDEX.md` lists source, line and evidence |
| `EXPERIMENTS.md` | design, controls, and ten threats to validity |
| `RESEARCH_NOTES.md` | what the Blood repository says (architecture, rules, limits, benchmarks) and where the docs and the compiler disagreed |
| `REPRODUCE.md` | prerequisites and commands (`bash tools/run_all.sh`, ~15 min) |
| `REFERENCES.md` | repository paths and external links (all checked) |
| `SHA256SUMS.txt`, `OMITTED.txt` | integrity of the archive; what was left out and why |

## Directory map

```
01_ownership/   cases.py cases2.py (matrix)  app/{blood,rust} (warehouse)  drift/  extras/  run_*.py
02_effects/     blood/ python/ (outbox relay)  sched/ (scheduler, properties)  run_*.py
03_resources/   hazards.py  c/ blood/{verify,bench}  interop/  run_*.py
tools/          lablib.py runm.c run_part.sh run_all.sh make_report.py make_snippets.py package.py env.sh
results/        csv + json + one log per command, per experiment
snippets/       the Medium-ready code and output
```

## What an article can and cannot safely say

| you can say | you cannot say |
|---|---|
| "Blood refused all 32 unsafe programs in a 43-program matrix" | "Blood's ownership checker is sound" (its own docs say it has gaps; 19 adversarial probes are not a proof) |
| "A body-only edit in a library broke a downstream package while the library's signature did not change" | "Blood has better ergonomics than Rust" (it refused as many safe programs; different ones) |
| "Seven of nine hidden effects were refused at compile time; `dbg` and `std.perf.now_ns()` were not" | "In Blood you can't hide a clock read" (you can, through `std.perf.now_ns()`) |
| "In C, a stale descriptor read `/etc/passwd`, and AddressSanitizer did not notice" | "Blood is memory-safe" without the pre-alpha caveat |
| "On a byte histogram Blood ran at 1.24× clang's unchecked time" | "Blood is as fast as C" (two kernels tied; one did not; one machine) |
| "A Python suite with dependency injection failed reliably on two of nine hidden effects and let five through silently" | "Python can't do this" (Hypothesis, freezegun, import linters and `sys.audit` hooks exist; I used none) |

## Safety and footprint notes

- The experiments never touched or stopped any existing process on the machine; the heavy Python job that was already running was left alone. Blood's compiler was limited to two jobs (`BLOOD_JOBS=2`), runs were sequential, and the benchmark runner pinned one core.
- All generated data lives in a scratch directory that each step deletes; the only files written outside the lab are Blood's cache (`~/.cache/blood`, removed when it passes 100 MB) and `/tmp/relay-debug.log` (written deliberately by one mutant, removed after each run).
- Nothing was installed system-wide and nothing was uploaded anywhere.
