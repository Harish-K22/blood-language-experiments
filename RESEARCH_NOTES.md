# Research notes: what the Blood repository says, and what I checked

Source: <https://github.com/anomalyco/blood>, tag `v0.0.28`, commit `c3b7430d145ebedb7248e0b92a86780d14c8c211`. The checkout is a single grafted commit, so there is no history to read. Everything below was read from the files named; the last section lists the claims I **did not** test.

## 1. What the project says about itself

- *"A stupidly fast language for building anything."* A general-purpose language that compiles to native code and WebAssembly. The compiler is written in Blood and is self-hosting (`AGENTS.md`).
- **Status banner, first thing in the README:** *early pre-alpha, no backward compatibility before 1.0; the ownership checker has known gaps; the cryptography and TLS are unaudited; do not use them in production.* `SECURITY.md` repeats it and adds: the checker "still accepts some unsafe programs"; `requires`/`ensures` are runtime contracts, not proofs; `std.Map` has a predictable hash (use `std.SecureMap` for untrusted keys); `allow_ffi: true` is trusted native code, not a sandbox; Windows is experimental throughout 0.x.
- **Headline claims (README):** incremental checking ("checking a one-line change to a compiler function took about 0.2 seconds" in Blood's own 3.6 M lines); services listed in signatures so tests can replace them, with property-based testing and model checking; memory safety by compile-time ownership "with no garbage collector and no lifetime parameters"; structured concurrency; compile-time code generation with `@derive`; "batteries included"; WebAssembly output "25% to 27% smaller than the Rust version after gzip" (`bench/wasm/README.md`, which itself says *"Speed numbers are left out until they are measured again"*).
- **Platforms (README, `docs/targets.md`):** macOS 15+ on Apple silicon and Linux x86-64 / arm64 are the supported hosts (Clang 16+ required, x86-64-v3 CPU by default); Windows x86-64 is experimental, with a documented bootstrap from a Linux or macOS machine. This lab ran the Linux x86-64 release under WSL2 Ubuntu 24.04.

## 2. Compiler architecture (from `compiler/README.md`, `docs/invariants.md`, `compiler/prove/README.md`, and the source tree)

Pipeline map, as the repository states it:

| stage | directories | non-test lines (measured) | test lines (measured) |
|---|---|---|---|
| front end: lex, parse, resolve | `syntax/`, `ingest/`, `resolve/`, `rewrite/` | 33 k + 33 k | 19 k + 17 k |
| types, derives, compile-time evaluation | `check/`, `derive/`, `eval/`, `comptime/` | 171 k (`check/`) | 104 k |
| ownership, CFG, BIR verification | `cfg/`, `own/`, `prove/`, `bir/`, `ir/` | 41 k + 130 k + 81 k + 16 k + 11 k | 23 k + 79 k + 53 k + 8 k + 5 k |
| codegen, linking, backends | `codegen/`, `emit/`, `llvm/`, `link/`, `dev*/` | 24 k + 169 k + 201 k + 50 k | 10 k + 97 k + 133 k + 29 k |
| store, query engine, serialization | `store_v2/`, `query/`, `codec/` | 28 k + 160 k | 16 k + 97 k |
| driver, diagnostics, lint, tooling | `drive/`, `drive_core/`, `lint/`, `lsp/`, … | 305 k (`drive/`) + 44 k (`lint/`) | 185 k + 21 k |

(Line counts: `find DIR -name '*.blood' | xargs cat | wc -l`, tests = files matching `*_tests.blood`. Only the directories shown were counted; `ingest/`, `rewrite/`, `derive/`, `eval/`, `comptime/`, `dev*/`, `codec/`, `drive_core/`, `lsp/` were not. Also measured: `std/` 552 k, `pkg/` 1.71 M, `apps/` 421 k lines.)

Things worth knowing that I verified by reading code and then by experiment:

1. **Ownership is an interprocedural summary analysis.** `compiler/own/sig/` computes, for every function, what its result may borrow from (origins) and what it may change; recursion is solved as a fixpoint over strongly connected components (`own/sig/scc.blood`). Callers are checked against these inferred summaries, which is why `docs/features/ownership-spec.md` says *"an edit to a body can make a caller fail, and the caller is rechecked in the same run."* Experiment 1c measures exactly that.
2. **A second, independent check exists below the front end.** `compiler/prove/README.md`: the BIR verifier "is a certificate-checking verifier"; direct emission requires a `VerifiedUnit` token minted only after `verify_direct_unit`; ownership checks live in `prove/verify_bir_own.blood`. It is fail-closed ("unproved claims fail"). Experiment 1a found a program the front end accepts and this layer refuses (`c08b`, `c08c`; rule `LenderKilled`).
3. **Result origins name parameters, not fields.** Ownership rule 11 (`-> view str from { a, b }`) and a comment in `compiler/own/sig/ceiling.blood` ("a `from` row names parameters alone", written about trait and layer operations) point the same way; it is consistent with matrix cases `c04` vs `c05`: a view returned from an accessor that takes the whole struct locks the whole struct; an accessor that takes the field itself does not.
4. **The incremental story is the query engine.** `pkg/core/query.blood` (`Stage<R>`, tracked reads, `CacheKey`), `compiler/store_v2/`, `compiler/query/`. `docs/invariants.md` forbids bespoke caches ("one canonical thing").
5. **Process rules are strict and visible.** `AGENTS.md` bans new `.sh`, `.ps1`, `.py` tooling inside the repo (Rust is confined to three benchmark directories; Python is "forbidden", enforced by a `kaizen` check), bans back-compat shims before 1.0, and requires measuring before optimising. This lab is outside the repository, so it is not bound by those rules.

## 3. Language surface relevant to the three comparisons

- **Ownership (16 rules, `docs/features/ownership-spec.md`; 15 built, rule 15 "a capturing closure can't be kept yet" is a design):** `x: T` read borrow, `mut x: T` exclusive, `move x: T` takes ownership; a *place* is a local or path into one; views (`view T`, slices, `Vec<view T>`) live until their holder's last use; a live view blocks writes to its place but **not to sibling fields**; a `mut` call conflicts only with the places the callee changes; returned views carry their sources' origins, optionally narrowed with `from { … }`; `linear` types must be consumed exactly once (`std.os.Fd`, `Shared<T>`, `Task<T,E>`); `defer`/`errdefer` run on structured exits, **not on traps**.
- **Effects (`docs/guide/effects.md`):** `fn f(..) -> U needs { S } fails { E }`. `needs` lists services (including `std.sys.Fs`, `Clock`, `Random`, `Env`, `Stdio`, `Process`, and user-defined `service`s); `provide { Layer } { … }` wires implementations at `main` or in tests; helpers cannot provide host services (`service_wiring`); `fails` lists error types, and `?`, `??`, `try/catch` handle them. Stateless and stateful test layers ship in `std`: `MemFs`, `Clock.Test`/`Clock.Fixed`, `Env.Test`, `Stdio.Capture`, `Random.Fixed`.
- **Testing (`docs/guide/testing.md`):** `test "…" { assert … }`; a test taking `(seed: u64, mut t: std.Tape)` runs seeds 0–7 by default and draws input from the tape; failures are shrunk and print a `--replay` token; `--seeds`, `--fuzz`, `--engine vm|native`; `pkg/verify` adds property, model-checking and simulation drivers; `std.tasks.Tasks.Deterministic` runs forks as VM fibers with virtual-time `sleep`.
- **Traps (`docs/guide/traps.md`):** `bounds_check`, `integer_overflow` (checked in release builds too), `division_by_zero`, `shift_out_of_bounds`, `utf8_boundary`, `requires_violation`, `use_after_free`, `double_free`, budgets. A built program exits **101** on a trap, 1 on an uncaught failure. `@overflow(wrap)` is per-function and opt-in.
- **C interop (`docs/guide/ffi.md`, `examples/c-host`):** `extern service` imports C symbols; `@export` plus `blood build … --emit staticlib|cdylib --emit-header` exports Blood functions with `(ptr, len)` slices; a trap in an exported function returns a zero result and sets a per-thread code (`blood_last_trap_code()`).

## 4. The official agent skill

`skills/blood/SKILL.md` and `skills/blood/references/*` are written for a coding agent; the skill says its syntax table matches **v0.0.27**. I read it first and wrote every Blood program in this lab from it plus `blood guide …` and `blood map --sig …` (which print signatures from the installed standard library). Observed against 0.0.28: the syntax table held for everything I used. Where the *prose* diverged from the compiler, I record it in the table below. The compiler's own diagnostics were the most useful documentation: every refusal names a code, the expression and a hint.

## 5. Where documentation and behaviour differed (all reproduced; see `RESULTS.md`)

| what the docs say | what 0.0.28 did | evidence |
|---|---|---|
| a signature can name a returned view's origins (`-> view str from { a, b }`; the guide says it "sets ceiling"); a returned view carries its sources' origins | Narrowing a returned view's origin (by inference or by `from { a }`) is **accepted by the front-end access check but refused by the BIR verifier** (`lower: unsupported ownership … LenderKilled`) when the caller then mutates the other argument | matrix `c08b`, `c08c` |
| `.clone()` "duplicates an owner"; `s[a..b].clone()` gives an owned `str` | on a *variable of type* `view str`, `.clone()` copies the borrow; returning it is `view_escapes`. `.to_owned()` is the owner-making call | matrix `c07c` |
| concurrency guide: *"Natively, deterministic forks run inline: the first `race` arm can beat a shorter sleep"* | the test runner **refuses** such a test on the native engine with a clear message ("a native run … tests no interleaving: use --engine vm") instead of running it | `results/sched` |
| refined parameter types are discharged by guards ("`if n <= 100 { .. }`") | guards on a **local** work; the same guard on a **field path** (`if p.base_ms >= 1`) is `type_mismatch`; and inside `outbox.relay` a guard on a local was refused until one earlier `audit(…)?` line was removed (not minimised; `tools/bisect_guard.sh`) | `results/extras`, bisect log |
| ownership guide: field-sensitive borrows ("a view of `g.name` survives `advance(mut g)`") | true for a view taken **directly from a field path**; **not** for a view returned by a method that takes the whole struct | matrix `c02` vs `c04` |

## 6. Benchmarks the repository ships

`bench/manifest.json` registers 29 suites: 15 `active`, 14 `planned`. The runner is `blood-dev bench-run`; the CLI suite compares Blood tools (`bgrep`, `bfd`, `bjq`, `bawk`, `bdiff`, `bwc`, `bsed`, `bsort`, `bdu`, `bhash`) with `rg`, `fd`, `jq`, `awk`, `diff`, `wc`, `sed`, `sort`, `du`, `sha256sum` on deterministic corpora, refuses to record a timing unless every contender produced byte-identical output, and says plainly that fewer than six paired runs can only be "Inconclusive". Other suites: 1BRC, JSON, SQLite, compression, a native UI, a WebAssembly duel, an io_uring suite, a test-runner suite and an incremental-rebuild suite. I did **not** run any of them: they need `blood-dev`, `clang-23` and rival tools this machine does not have, and several are heavy. The lab's own native-execution experiment (3c) is deliberately small and uses the three-kernel design described in `EXPERIMENTS.md`.

## 7. Known limitations the docs state (`docs/guide/traps.md` "Not here yet", plus `SECURITY.md`)

No imports (full paths for everything but the prelude); no `dyn`, no associated types, no generic trait methods; no `as` casts (`x.to_u64()`); no `Map.iter()`/`Vec.iter()`; **second-class closures** (a capturing closure can be passed to a call but not stored; they cannot name failures); no `String`/`Substring` (use `str` or `Bytes`); no guaranteed tail calls; `defer` does not run on traps; unseeded `Map`/`Set` (`SecureMap` for untrusted keys); `Vec.get`, `Map.get`, `to_str()` clone on a hit (prefer `get_view`); `blood test` exits 2 when it matches nothing; Windows is experimental; ownership-checker gaps are acknowledged.

## 8. What I did **not** verify

The 0.2-second incremental claim on Blood's own tree (needs the full checkout built; the lab's incremental numbers are for ~100-line programs only); the WebAssembly size claim; native UI, SQL, HTTP, TLS, crypto and the 128 first-party packages; macOS and Windows behaviour; arm64; the `pkg/verify` model checker; the `--fuzz` mode of `blood test`; multi-threaded performance; the LSP; and anything about Blood on machines other than one AMD Ryzen 7 5800H laptop under WSL2.
