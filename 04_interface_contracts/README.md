# 04 Interface contracts: should inferred ownership footprints be part of the interface artifact?

Follow-up experiment to the contract-drift result in `01_ownership` (a body-only edit to a library function breaks a downstream package whose printed signatures are byte-identical). A reader suggested hashing the inferred footprint into the interface artifact so that such a change becomes a visible interface diff. This directory investigates that suggestion on Blood 0.0.28.

Exploratory and limited to one small library and one application. It does not measure AI coding agents.

## Answers in brief

| question | answer | where |
|---|---|---|
| Does Blood already infer and hash such a summary? | **Yes.** Every function has a `FactsSig` (per-parameter `reads`/`changes`, returned-view origins, stored borrows, host-capability reach) with a content hash, published as its own `ControlFlowLoan` facet. | `RESEARCH_NOTES.md` §1 |
| Is it used for invalidation? | **Yes**, as the cache key of callers: equal-summary edits re-ran 3 stage producers, changed-summary edits re-ran 5 (the two downstream callers). | `RESULTS.md` §5 |
| Is it exposed? | **Not that I could find.** In keyword searches of the v0.0.28 source (not an audit) no released command prints it; `blood show --sig` extracts declaration text from the source file; I found no package artifact carrying it. The five v0.0.30 source files compared are unchanged in the relevant parts; no v0.0.30 binary was run. | `RESEARCH_NOTES.md` §1.5, §4 |
| Are `needs`/`fails` the same thing? | No. They are declared, live in the `Effects` facet, and already appear in the textual signature. | §0 table |
| Can an ownership-aware interface diff be built? | A proof of concept built on the compiler's own `blood check` verdicts (probe functions) did: in the main 21-state matrix 9 of 9 downstream breaks moved its fingerprint (the textual listing moved for 2 of 9). That 9/9 is restricted to that matrix; a separate fixture has one downstream break it misses (a `Map` column, flagged `unsupported`), and narrowing a returned view's origin is invisible. | `RESULTS.md` §2 |
| Does a changed fingerprint mean a break? | No: 3 of 12 changes broke nothing in this application. | `OBSERVATIONS.md` C2 |
| Does it improve failure attribution? | In the main matrix it named the changed function for 9 of 9 breaks; the compiler's own diagnostic named it for 1 of 9. Detecting, attributing, proving a break and preventing it are different capabilities; only the first two are addressed. | `RESULTS.md` §3 |
| Where does it fail? | Returned-view origin changes (V10a) and writes to unsupported column types (`Map`) are missed. | `LIMITATIONS.md` |
| Was the compiler itself patched? | **No.** A self-build exceeded the machine's memory; evidence in `results/compiler_build_attempt/`. | `RESEARCH_NOTES.md` §3 |

## Contents

```
README.md  RESEARCH_NOTES.md  EXPERIMENTS.md  RESULTS.md  OBSERVATIONS.md  LIMITATIONS.md
REPRODUCE.md  VERIFICATION.md  REFERENCES.md  COMMENT_FINDINGS.md
src/        ifacefp.py (contract, hashing, diff)  extract.py  harness.py  variants.py  ifacefp_cli.py
fixtures/   drift_original/ (published fixtures, byte-identical)  matrix/  blindspot/
tests/      test_invariants.py (21 assertions over the recorded results)
tools/      run04.sh  run_all04.sh  env04.sh  make_results.py  compare04.py  make_snippets.py  cli_demo.sh
results/    repro/ matrix/ cutoff/ stability/ blindspot/ analysis/ cli_demo/
            failed_attempts/  compiler_build_attempt/  newer_version_check/
snippets/   six short excerpts from the recorded results
run_*.py    the five experiments
```

## Existing Blood behaviour versus what was added here

| existing (0.0.28) | added by this directory |
|---|---|
| inferred `FactsSig`, its hash, publication as `ControlFlowLoan`, early cut-off of callers | nothing: only observed from outside (`run_cutoff.py`) |
| `blood map/show --sig`: declaration text | an oracle-based extraction of an ownership-aware per-function contract (`src/ifacefp.py`), its canonical JSON and SHA-256 fingerprint, a semantic diff, a `blame` join to a failing source line |

The prototype is **not** Blood's summary: it is the compiler's refusal pattern on generated probes, restricted to `Vec` columns and parameter-level view origins (`LIMITATIONS.md`).

## Run

```sh
bash 04_interface_contracts/tools/run_all04.sh      # about 4 minutes, under 1 GB, all caches in /dev/shm
```

See `REPRODUCE.md`. Tested on WSL2 Ubuntu 24.04 with `blood 0.0.28`.
