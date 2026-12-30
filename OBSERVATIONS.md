# Observations

Technical findings, most interesting first within each comparison. Each has its evidence (a file under `results/` or a case id) and a strength rating: **solid** = reproduced, mechanism understood; **suggestive** = reproduced, mechanism not isolated; **narrow** = true of this program only. Numbers are from `RESULTS.md`; ratios are more trustworthy than milliseconds on this shared laptop.

No finding below says "Blood is better" or "Blood is worse". Where it looks better, the sentence says what it is better *at*; where it looks worse, the same.

---

## 1. Rust vs Blood — ownership and lifetime inference

**1.1 Same number of wrongly refused programs, different programs.** Of 43 small programs (32 unsafe, 11 safe; the one arena program has no Rust twin), neither compiler accepted an unsafe one. Each refused 5 of the 11 safe ones. Shared: `c04` (a view returned by a whole-struct accessor, then a sibling write) and `c15a` (views of `v[0]` and `v[1]`). Rust only: `c02` (helper that writes a sibling field), `c05` (accessor on one field, helper on another), `c13` (return a view in one branch, mutate in the other). Blood only: `c08b`, `c08c` (narrowing which argument a returned view borrows), `c07c` (`.clone()` on a view). *Evidence: `results/matrix`.* **solid** (the label "safe" is my judgement; the programs are in the archive so you can disagree).

**1.2 Blood's field sensitivity is real, and it stops at the function boundary of the *view*.** A view taken straight from a field path survives a helper that writes only another field (`c02`: accepted; Rust: E0502). A view *returned by a function that takes the whole struct* locks the whole struct (`c04`): a returned view's origins are named by *parameters* (ownership rule 11, `-> view str from { a, b }`; the compiler's own comment says a `from` row "names parameters alone" for trait operations, and the experiments are consistent with that for plain functions). Pass the field instead of the struct (`c05`) and it is accepted again. The practical rule that falls out: **write the accessor against the column, not the container**. *Evidence: `matrix` c02/c04/c05; `docs/features/ownership-spec.md` rule 11.* **solid** for the behaviour; the mechanism is my reading of the docs and source comments.

**1.3 Two checkers, and the later one wins.** Narrowing a returned view's origin passes the front-end check — the diagnostic for the *unsafe* twin is a normal `live_view` — but the program is then refused by the BIR verifier with `unsupported ownership: BIR ownership rule LenderKilled`. This holds for inferred narrowing (body returns only `a`) and for `from { a }`. In 0.0.28 Blood therefore behaves like Rust with one shared lifetime for the arguments of a returned view; the extra precision Rust gets from `'a`/`'b` is not available. The repository documents the verifier as a deliberately fail-closed second line ("certificate-checking verifier"). *Evidence: `matrix` c08b, c08c; `compiler/prove/README.md`.* **solid**

**1.4 The contract is inferred, so a body edit can break a caller in another package, and the signature does not show it.** Editing only the body of `Catalog.restock` in the library (adding one write to the column the app holds a view of) made the downstream app fail with `live_view` at `report_app/main.blood:9:13`. `blood map --sig` for the library was byte-identical before and after (same digest `2a25bc40bff1`). The message names the app's view and call (`label borrows c`) but not the library edit that changed what `restock` writes; it does not say *why* `restock` now conflicts. A body-only edit that stays within the same columns (a refactor), or writes an unrelated third column, did not break anything; routing the same write through a new helper function broke it again. I found no syntax for declaring a write footprint in the docs. The Rust twin cannot do this: the same intent needs a signature change (`restock(stock: &mut [u64], names: &mut Vec<String>, …)`), which fails the downstream crate with `E0061` at the call, and a body that reaches for a column it was not given fails inside the library (`E0425`). *Evidence: `results/drift`.* **solid**. Whether this matters depends on whether you publish libraries: it is the semver question, moved from the signature into the body.

**1.5 The workarounds Rust needs are cheap here, but they are not free.** In the warehouse program the direct Rust translation is refused (`E0502`, twice). The two ordinary fixes both compile, pass the same tests and match Blood byte for byte on 13 differential inputs: *clone the label* (exactly one extra allocation per row: 64,153 vs 44,153 allocation events for 20,000 rows) or *make the helpers take the column* (free functions instead of methods on the catalog — the API shape changes). Neither program contains a lifetime parameter or a `view` keyword: the difference between them is which programs are accepted, not how much is written. *Evidence: `results/app`.* **narrow** (one program).

**1.6 The allocation numbers need a caution.** Blood showed 25 allocations for 20,000 output lines on short labels, which looks spectacular and is mostly Blood's 23-byte inline `str`. With labels forced past 23 bytes Blood shows 22,074 against Rust's 44,123 (split). The two counters are also defined differently (Rust's includes `realloc`). Only the Rust clone-vs-split delta is a clean comparison. *Evidence: `results/app` allocs rows.* **solid** as a caution, **narrow** as a result.

**1.7 No unsound acceptance found — and that is a weak statement.** 19 adversarial programs (mutually recursive functions, nested vectors, a view threaded through `loop` state, a `fork` capturing a view while the parent clears the source, `Box::set` under a view, a view in a returned tuple, struct update, arena escape, …) were all refused for the intended reason. The repository itself says the checker "still accepts some unsafe programs"; absence in 19 probes is not evidence of absence. One program I *thought* would expose a hole (`match` binding an enum payload, then reassigning the enum) turned out to be safe: the payload is moved out, and the contents survived forced allocator reuse. *Evidence: `matrix` h01–h19.* **suggestive**

**1.8 Small papercuts that cost me real time.**
(a) `.clone()` on a variable of type `view str` copies the *borrow*; returning it is `view_escapes`. The docs say so, and I still wrote it twice; `.to_owned()` is the call that makes an owner (`c07c`).
(b) A refined parameter type (`std.rand.Bound = u64 where self >= 1`) is discharged by a guard on a *local* (`if base >= 1`), not by the same guard on a *field path* (`if p.base_ms >= 1`) — `type_mismatch` with the fix spelled out. In one real function (`outbox.relay`) a guarded local was refused until I removed an *earlier* `audit(…)?` line; I could not reproduce it in 3 minimal programs (`tools/bisect_guard.sh` shows the bisect). *Evidence: `results/extras`.* **suggestive**

**1.9 Edit-to-verdict time is a tie at this scale.** `blood check` after a one-line edit: about 27–65 ms; `rustc --emit=metadata`: about 48–53 ms. Running the tests after an edit outside the code the tests reach: `blood test` 144 ms vs 382 ms for `rustc --test` + run (no incremental caching on the rustc side here); after an edit *inside* the function the tests reach: 439 ms vs 422 ms. The README's "0.2 seconds on a 3.6 M-line tree" claim is not tested here. **narrow**

---

## 2. Python vs Blood — typed effects and deterministic testing

**2.1 The headline result: of nine hidden effects planted in a pure helper, the best-case Python suite failed reliably on two, was flaky on two, and let five through.** Python is the *favourable* case: every dependency injected through a `Deps` object, no mocks, no module-level `time` or `random`. The same helper then quietly grew one extra dependency:

| hidden effect | Python suite (24 runs) | Blood |
|---|---|---|
| random draw | **0/24 pass** (caught — only because it perturbs an asserted value) | refused, `service_wiring` |
| wall-clock read | 12/24 pass (flaky) | refused |
| env var overrides a cap | 12/24 pass (passes only when the variable is unset: "works on my machine") | refused |
| monotonic perf counter | 1/24 pass (caught almost every run, same reason) | **accepted**; tests fail differently on each run (`5p/2f … 6p/1f`) |
| real 20 ms sleep | 6/6 pass, suite 21 s instead of 0.05 s | refused |
| append to a file | 24/24 pass, 49,824 bytes written outside | refused |
| `print` | 24/24 pass, 24,912 lines on stdout | refused |
| subprocess | 24/24 pass, suite 13× slower | refused |
| stderr print / `dbg` | 24/24 pass | **accepted** (documented) |

Seven of nine were refused by Blood at compile time with the same diagnostic, `service_wiring`, which names the missing service and the exact call: *"this call needs `std.sys.Clock`, which the enclosing definition does not hold — write `needs { std.sys.Clock }` on it, or provide it at the root"*. *Evidence: `results/effects`.* **solid** for this program; the mutants are hand-written, so the table shows a mechanism, not a base rate.

**2.2 Blood's effect row is not closed.** The two accepted mutants are the interesting part. `dbg(x)` is documented as needing no service. `std.perf.now_ns()` is listed in the packages guide among calls that need no capability ("`std.perf.now_ns()` needs no `.Clock`"; the sentence is about package capabilities, but it holds for the `needs` row too), and it *does* read the clock: planting it in `backoff_ms` made the tests fail intermittently, exactly the failure mode the `needs` row is supposed to prevent. So "the signature lists every dependency" is true for **services**, not for **everything that can observe the world**. If you write "you can't hide a clock read in Blood", that is false; "you can't hide a `std.sys.Clock` read" is true. **solid**

**2.3 What the typed row buys, concretely.** `blood show --sig outbox.relay` prints `needs { Transport, std.sys.Clock, std.sys.Random, std.sys.Fs } fails { AuditFailed, std.os.Errno }`; the Python signature, `relay(job, p, audit_path, d: Deps)`, says nothing about which of `Deps`' five members the function touches. And `backoff_ms`, pure in both programs, is *provably* effect-free in Blood's (modulo 2.2) and merely "pure by convention" in Python. **solid**

**2.4 The deterministic-testing half works well, with a sharp edge.** All seven tests are deterministic and exact: the relay's clock is `std.sys.Clock.Test` (sleep advances virtual time at once), the audit file is `std.sys.MemFs`, randomness is `std.sys.Random.Fixed`, and the failing transport is a four-line user-defined `layer`. The edge: `Random.Fixed` is **stateless**: it returns the same bytes on every call, so jitter is a constant and a test cannot see two different draws without writing a stateful layer. The Python suite's injected `rng` has no such limitation. **solid**

**2.5 Properties: seeds, shrinking and replay are built in.** A property with a planted `u32` shift bug (`base << attempt`) was found at seed 7 of `--seeds 0:200` in 0.3 s, shrunk (192 probes) to a reduced token, and `blood test --replay '<token>'` reproduced the failure (158 ms). Python's standard library has none of this; Hypothesis does, and I deliberately did not install it, so this is a comparison with the standard library only. **solid** / **narrow**

**2.6 The deterministic scheduler is honest about its limits.** `Tasks.Deterministic` tests (`race` of two sleeps; `with_timeout`) pass on the VM engine and are **refused** on the native engine with a message saying a native run "executes `fiber_spawn` inline and `fiber_sleep` as a no-op, so it tests no interleaving: use `--engine vm`". The concurrency guide's prose suggests such a test might silently mis-order natively; the tool refuses instead. **solid**

**2.7 Size is a wash.** Relay plus helpers: 77 non-blank non-comment lines (Blood) vs 90 (Python); tests 87 vs 83. Python's cost is the `Deps` discipline, not lines; Blood's is learning `service`/`layer`/`provide`. **narrow**

---

## 3. C vs Blood — resource management and native execution

**3.1 Descriptor bugs are invisible to the sanitizers and refused by the type system.** Three file-descriptor programs (leak on an error path, double close, a stale descriptor reading another file) ran silently in C: exit 0 plain, exit 0 under AddressSanitizer + UBSan + LeakSanitizer. The stale-descriptor program printed `a==b: 1, read 4 bytes via the stale descriptor: root` — it read `/etc/passwd` through a closed descriptor's reused number. In Blood `Fd` is a `linear` type: all three are compile errors (`linear_not_consumed`, `use_after_move`, `use_after_move`). *Evidence: `results/hazards` r1–r3.* **solid**

**3.2 Heap bugs: C at `-O2 -Wall -Wextra` is silent about most, and the optimizer can erase the bug.** Of the five heap/arithmetic bugs, four ran to completion with exit 0 (use-after-free printed a garbage byte; the overflow write printed `wrote p[8]`; signed overflow wrapped to −2147483648; the leak printed `done`) and only the double free aborted (exit 134). Under AddressSanitizer / UBSan / LeakSanitizer all five were caught; the three descriptor bugs were not. Blood refused use-after-free and double free (`use_after_move`) at compile time, turned the overflow write into a deterministic `bounds_check` trap and the signed overflow into an `integer_overflow` trap (both exit 101 with the source location), and cannot express the heap leak. **Caveat that surprised me:** as first written, my use-after-free and double-free C programs were deleted by gcc's optimizer; even AddressSanitizer saw nothing and the double free printed "survived". I had to make the pointer `volatile`. *Evidence: `results/hazards`.* **solid**

**3.3 The verifier shows what a descriptor leak costs.** The leaky C `verify_file` (two early returns that forget `close`/`free`) produced output identical to the oracle on a normal manifest. Under `ulimit -n 64` with 300 entries pointing at a directory it reported **60 correct errors and 240 wrong ones** (`Too many open files`) — the real error was masked after the 61st entry. LeakSanitizer reported 1,310,720 bytes leaked in 20 allocations. The `goto cleanup` C version and the Blood version, which closes through `defer` and a linear `Fd`, reported 300/300 correct. All three matched Python's `zlib.crc32` oracle byte for byte, ran in the same ~21 ms (I/O-bound), and the resource-owning function is 20 lines in C vs 17 in Blood. The honest comparison is leaky-C vs *disciplined* C vs Blood: disciplined C is as correct, and Blood makes the leaky version unrepresentable. *Evidence: `results/verify`.* **solid**

**3.4 Native speed: a tie where the work is a dependency chain, a gap where it is a memory loop.** On 32 MiB, CRC-32 (table) and FNV-1a were within 3% of clang `-O2 -march=x86-64-v3` for every build including Blood. The byte histogram separated them: gcc `-O2` 1.82× the time of clang-v3, **Blood release 1.24×**, and clang with bounds + overflow checks compiled in 1.55× — i.e. Blood's checked build ran in 0.80× the time of the closest checked-C analogue and 1.24× the unchecked one. Three kernels, one machine, one core: it says Blood's always-on checks cost about a quarter on a tight indexing loop, not more. **narrow**

**3.5 What native execution costs elsewhere.** A Blood binary is 256 KB (it links only libc dynamically, like the C builds, but carries its runtime) against 14 KB for the stripped C programs; compile is about 1.0 s against 0.07–0.13 s; start-up is the same (about 0.55–0.6 ms) and peak RSS within 0.2 MiB. **narrow**

**3.6 Interop works as documented.** A Blood `@export` library built as a static archive was called from a C host on four pthreads: 1,000 random buffers, 0 mismatches against C's own CRC, and an out-of-range call returned 0 with `blood_last_trap_code() == 4` instead of killing the process. **solid**

---

## What went wrong on my side (so you can trust the rest)

1. **Wrong ground truth, four times.** Two Rust twins were not equivalent to the Blood program (`h09`, `h14`), one probe had no Rust analogue (`h19`), and three probes were refused for a reason other than the one I intended (`h11`, `h12`, `h15`). All are fixed and the table now shows the intended reason.
2. **Two mutants silently did nothing.** My first patch pattern (`cap)\n`) never matched the source (`cap_ms)\n`), so "M1: clock" and "M3: random" ran unchanged and "passed 24/24". The runner now asserts every mutant changes the source.
3. **A classifier called a test failure a compile refusal.** The first run of mutant M9 showed "REFUSED at compile time" because I tested `not ok`. It was actually an *accepted* program whose tests failed — the most interesting row in Part 2.
4. **My first timing harness measured the wrong thing twice.** Feeding stdin through a Python pipe added 0.27 s of system time per run, and per-line writes in both programs measured syscalls. Python's `wait4` also reported a 25 MiB RSS floor for every child. Fixed with file stdin, buffered output and a 1 MiB `runm` wrapper.
5. **Bugs the optimizer deleted** (3.2).
6. **A full system drive.** Partway through, the Windows C: drive reported 7 MB free. The WSL2 disk image lives there and my runs had added ~470 MB to it (my own scratch copies and Blood's per-workspace cache). I deleted only what I had created and made the harness clean up after itself. I cannot tell how much free space there was before I started; see the final message.
