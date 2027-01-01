# Failed attempts (kept deliberately)

`matrix_run1_probe_gap/` is the first run of the 20-variant matrix. It shows two false negatives
(V13 and V18: the downstream compiler refused a new call site but the fingerprint did not change).
Cause: the probe generator did not synthesize an argument for a `move msg: str` parameter, so
`Catalog.note` and `Catalog.add` were never probed, and an unprobed function was recorded as
"no writes" instead of "unknown". Fixed in `src/ifacefp.py` (literal `str` arguments for `move`
parameters; unsupported functions are recorded inside the hashed contract). The later run in
`../matrix/` is the one reported in RESULTS.md.

## Second failed run (data not preserved)

After the probe gap was fixed, a second run still showed V15 (`needs`) and V19 (`fails`) leaving the
downstream package "compiling". The downstream-verdict parser recognised only the access-phase refusal
format `(pkg:pkg.fn)`; check-phase refusals (`service_wiring`, `unhandled_failure`, type errors) print
`(pkg.fn)`. The raw output of that run was deleted by a shell error before it could be moved here; the
defect and fix are described in `src/ifacefp.py` (`refused_functions`). The later run in `../matrix/` is
the one reported in RESULTS.md.
