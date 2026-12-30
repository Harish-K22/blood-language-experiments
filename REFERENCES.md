# References

Every URL below returned HTTP 200 on 2026-12-30 (checked with a `HEAD` request from the machine that produced the results). Whether a page *supports the sentence it is cited for* was checked by reading it only where noted; the repository paths were read in full.

## Blood (primary sources)

Repository: <https://github.com/anomalyco/blood> — cloned and read at commit `c3b7430d145ebedb7248e0b92a86780d14c8c211` (2026-12-30). Website: <https://blood-lang.org>. The compiler used for every measurement is the **0.0.28 release binary** (`blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)`); the checkout is tagged `v0.0.28` (`git tag --points-at HEAD`), so source and binary are the same release.

Paths inside the repository that this lab relies on (all read in full unless marked *skimmed*):

| path | used for |
|---|---|
| `README.md`, `.github/SECURITY.md` | claims, status warning, "known gaps" statement, what Blood does and does not protect |
| `AGENTS.md`, `docs/invariants.md`, `docs/compiler-workflow.md` *(skimmed)* | architecture owners, rules for contributors |
| `skills/blood/SKILL.md`, `skills/blood/references/{language,traps}.md` | the official agent skill: syntax, idioms, pitfalls (it states it matches `v0.0.27`) |
| `docs/guide/{ownership,effects,testing,traps,concurrency,ffi,perf,packages}.md` | language guide topics (the same text `blood guide <topic>` prints) |
| `docs/features/ownership-spec.md` and `docs/features/examples/ownership-spec/*.blood` | the 16 ownership rules and their example programs |
| `compiler/README.md`, `compiler/own/**`, `compiler/prove/README.md` | pipeline map; ownership analysis (per-function summaries, SCC solving, `from` ceilings); the BIR verifier |
| `bench/README.md`, `bench/manifest.json`, `bench/wasm/README.md` | the repository's own benchmark registry and what it does not claim |
| `docs/targets.md`, `docs/windows-bootstrap.md` | supported targets and the Windows status |
| `examples/c-host/`, `examples/c-library/` | C ↔ Blood interop build steps |
| `releases/pending/v0.0.28.md` | what changed in the release used |

## Rust

- Error index: [E0502](https://doc.rust-lang.org/error_codes/E0502.html), [E0499](https://doc.rust-lang.org/error_codes/E0499.html), [E0505](https://doc.rust-lang.org/error_codes/E0505.html), [E0506](https://doc.rust-lang.org/error_codes/E0506.html), [E0515](https://doc.rust-lang.org/error_codes/E0515.html), [E0106](https://doc.rust-lang.org/error_codes/E0106.html) — the codes `rustc 1.75` printed for the matrix.
- Non-lexical lifetimes RFC (the origin of "problem case #3", the conditional-return pattern in matrix case `c13`): <https://rust-lang.github.io/rfcs/2094-nll.html>
- Lifetime annotations in function signatures (why `fn pick(a:&str,b:&str)->&str` needs `<'a>`): <https://doc.rust-lang.org/book/ch10-03-lifetime-syntax.html>

## C and tooling

- AddressSanitizer: <https://clang.llvm.org/docs/AddressSanitizer.html> · LeakSanitizer: <https://clang.llvm.org/docs/LeakSanitizer.html> · UndefinedBehaviorSanitizer: <https://clang.llvm.org/docs/UndefinedBehaviorSanitizer.html>
- `open(2)` — a successful call returns the lowest-numbered unused descriptor (why a stale descriptor can read another file, hazard `r3`): <https://man7.org/linux/man-pages/man2/open.2.html> · `close(2)`: <https://man7.org/linux/man-pages/man2/close.2.html> · `getrlimit(2)` / `RLIMIT_NOFILE` (the descriptor limit in the leak experiment): <https://man7.org/linux/man-pages/man2/getrlimit.2.html>
- LLVM language reference (the backend Blood's release builds go through): <https://llvm.org/docs/LangRef.html>

## Python

- `unittest`: <https://docs.python.org/3/library/unittest.html> · `unittest.mock` (the usual alternative to injected dependencies; not used here): <https://docs.python.org/3/library/unittest.mock.html> · `zlib.crc32` (the independent oracle for the verifier): <https://docs.python.org/3/library/zlib.html>
- Hypothesis (property-based testing with shrinking for Python — **not used**; the Python suite uses a plain seeded loop, so the comparison with Blood's `--seeds`/shrink/replay is against the standard library only): <https://hypothesis.readthedocs.io/en/latest/>

## Algorithms

- CRC-32 (ISO-HDLC), check value `0xCBF43926` for `"123456789"`: <https://reveng.sourceforge.io/crc-catalogue/17plus.htm>
- FNV-1a: <http://www.isthe.com/chongo/tech/comp/fnv/>
