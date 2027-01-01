# Verification

Performed 2027-01-01 on the machine that produced the results (WSL2 Ubuntu 24.04, AMD Ryzen 7 5800H, `blood 0.0.28 (#de7e0ab5, store vintage #b6a0044a)`, Python 3.12.3 inside WSL, 3.10 on the Windows side for the report scripts). What was and was not actually run:

| check | how | result |
|---|---|---|
| published fixtures unchanged | `fixtures/drift_original` compared byte for byte with `01_ownership/drift/blood` (`run_repro.py` asserts it) | identical |
| published observations reproduce | E0-E4 verdicts, diagnostic code and location, and both listing digests compared with `results/drift/drift.csv` | all equal |
| tests | `python -m unittest discover -s tests` (40 assertions: fingerprint invariants, hypotheses, no false negative in the matrix, the cut-off producer counts, the observed limitations, the diff/fingerprint equivalence over >150 recorded contract pairs, `validate_run`, and the recorded fail-closed cases) | pass, in the working tree and in the clean workspace |
| **clean rerun, separate workspace** | the whole repository working tree (without `.git` and without this directory's `results/`) copied to a different directory; `tools/run_all04.sh` run there: five experiments, `make_results.py`, the tests; fresh `/dev/shm` caches | exit 0, tests pass (21 at the first delivery, 39 after the review fixes) |
| deterministic agreement | `tools/compare04.py recorded fresh`: 528 result fields and 86 artifact files (every `contract.json`, semantic diff, library edit diff and textual listing) | **0 differences** |
| what differed | only `RESULTS.md` timing cells (12 lines: cold/warm check milliseconds) | expected |
| same code as the clean run | every file under `src/`, `run_*.py`, `tests/`, `fixtures/` and the run/compare/results tools compared with the clean-run copy | identical (33 files); `tools/cli_demo.sh` and `tools/make_snippets.py` were added afterwards and did not produce any compared result |
| stability | fingerprints and canonical contract JSON identical for V00/V05/V06 across three workspace paths with different names and depths, each with a fresh cache (`results/stability`); the CLI demo reproduced the matrix fingerprints `0de580cf...` and `944b5d7f...` from a fourth path | identical |
| repeatability of the compiler cut-off counts | two independent runs per edit; counts also equal in the clean workspace | identical |
| original published files unchanged | `git status` of the publication repository shows only the untracked `04_interface_contracts/`; 0 modified tracked files; `sha256sum -c SHA256SUMS.publication.txt` | 0 failures |
| **review archive** | `blood-interface-contracts-followup.zip` extracted to a fresh directory; its `SHA256SUMS.txt` (2,354 files) checked; this directory's recorded `results/` for the five experiments deleted there; `tools/run_all04.sh` run from the extracted copy (so the archive must be self-sufficient); compared with the recorded results | exit 0, tests pass (21 at the first delivery, 39 after the review fixes), **0 differences** in 528 fields and 86 artifact files (12 timing lines in `RESULTS.md`). That build of the archive differs from the final one only in this file and in `SHA256SUMS.txt` |
| patched vs unpatched compiler | not applicable: no patched compiler exists (`results/compiler_build_attempt/`) | n/a |
| external processes | the running ESMA processes were checked alive before, during and after; all caches were in `/dev/shm`; nothing was written to the WSL disk image | untouched |

## Re-verification after the independent review (second delivery)

| check | how | result |
|---|---|---|
| full rerun of the fixed code | `tools/run_all04.sh` in the working tree (five original experiments, the new fail-closed experiment 4f, `make_results.py`, tests) | `failures=0`, 40 tests pass |
| original results preserved | previous `results/` kept outside the tree, compared with the rerun (`results/rerun_comparison.txt`) | package fingerprint and all per-function hashes identical in all 29 contracts; all 4 other CSV result files identical (timing/path columns ignored); `stability.csv` differs only in `contract_json_sha256`, because contract files now carry the keys `complete` and `problems` |
| healthy runs pass the strict validator | matrix V00-V19, repro, stability and blind-spot extractions all passed `validate_run` | no false refusal |
| defect reproduced then fixed | `results/failed_attempts/defect_demo.txt`: the pre-fix module gives different fingerprints and 0 diff events; the fixed module reports the `unsupported` change | as described |
| fail-closed | `results/failsafe`: F1-F5 raise `ExtractionError`, exit 3, write nothing, and `--allow-incomplete` artifacts carry no fingerprint and are refused by `diff` | pass |
| published repository files | `git status`: only the untracked `04_interface_contracts/`; `sha256sum -c SHA256SUMS.publication.txt` | 0 failures |
| privacy scan | grep of this directory for the user name, home paths, drive paths, e-mail addresses, tokens and key patterns; `/home/<user>` in tool-version logs replaced by `/home/user` | no remaining hits other than the word "secret" inside third-party release notes |

## Not verified

- Anything about v0.0.29 or v0.0.30 beyond a source-level comparison of five files (`facts.blood`, `sig.blood`, `show.blood`, `body.blood`, `cli_parse.blood`) and a keyword search of the release notes; the `dev` branch was not inspected and no binary was installed.
- Absence of any interface artifact or CLI exposure of the ownership summary: only keyword searches of the v0.0.28 source (`results/source_search/`), not an audit.
- Anything on another machine, OS or Blood build.
- Effects on AI coding agents (not measured).
- The internal `FactsSig` itself (it could not be read; the proof of concept uses compiler verdicts on probes).

## Checksums

`SHA256SUMS.txt` in this directory lists every file of the experiment as packaged. It is regenerated by `tools/package04.py`; that script also builds the follow-up archive.
