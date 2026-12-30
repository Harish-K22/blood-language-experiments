# Verification of this archive

Done on 2026-12-30 on the machine that produced the results, after the last edit to any source file except this note.

1. **Integrity.** `SHA256SUMS.txt` lists every file in the archive (4,472 files including the two manifests); each was re-hashed from the zip and matched. `OMITTED.txt` lists the 100 files left out (65 compiled artefacts, 35 run outputs over 256 KiB) with size and hash, so nothing was dropped silently.
2. **Clean-room re-run.** The zip was extracted into a new directory, its `results/` folder was **deleted**, and `bash tools/run_all.sh` was run from the extracted copy: ten experiments, then `make_report.py` and `make_snippets.py`. Exit status 0, "failures=0", `RESULTS.md` regenerated (316 lines), 25 snippets regenerated with 0 problems.
3. **Agreement with the recorded run** (`python tools/compare_runs.py <recorded> <fresh>`): **0 deterministic differences** and 0 tolerance notes across all ten experiments. Concretely:
   - the 43 matrix rows have identical Rust verdict, Rust code, Blood verdict, Blood code, classes and program output;
   - every build / test / differential / diagnostic / exit-code column of the warehouse, drift, extras, hazards, verifier, scheduler and interop experiments is identical;
   - the nine mutants have identical Blood verdicts; Python pass counts are identical for the deterministic mutants and moved only where the effect is timing-dependent (M1 wall clock: 12/24 recorded, 13/24 fresh; M9 perf counter: 1/24 and 0/24);
   - benchmark kernel medians agreed within 3.3 % (for example Blood `hist` 11.52 ms vs 11.51 ms; clang `crc32` 63.33 ms vs 65.4 ms).
4. **Snippets.** Each is cut verbatim from a source file; the extraction fails if a snippet is empty, not verbatim, or if the evidence rows (build, test, differential agreement, recorded refusal) for its source are missing from `results/`. This was re-checked in the fresh run.

## What this does and does not show

It shows the archive is complete and that the experiments are repeatable **on this machine with this toolchain** (Blood 0.0.28, rustc 1.75, gcc 13.3, clang 18.1, Python 3.12, WSL2 on an AMD Ryzen 7 5800H). It does not show portability: other CPUs, kernels, newer compilers and newer Blood releases will move timings and may move verdicts (see `REPRODUCE.md`, section 5).
