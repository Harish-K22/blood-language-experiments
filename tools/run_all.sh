#!/bin/bash
# Reproduce every experiment, then rebuild RESULTS.md and the snippets.
#   bash tools/run_all.sh            (about 12-15 minutes, mostly idle waiting in the Python mutants)
# Each step writes results/<name>/ (csv + json + one log per command). Nothing outside this
# directory and a scratch directory ($LAB_SCRATCH, default ~/blood-lab) is written.
set -u
LABROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
R="$LABROOT/tools/run_part.sh"
fail=0
step() { echo "=== $*"; bash "$R" "$@" || fail=1; }
step 01_ownership run_matrix.py matrix
step 01_ownership run_app.py    app
step 01_ownership run_drift.py  drift
step 01_ownership run_extras.py extras
step 02_effects   run_effects.py effects
step 02_effects   run_sched.py   sched
step 03_resources run_hazards.py hazards
step 03_resources run_verify.py  verify
step 03_resources run_bench.py   bench
step 03_resources run_interop.py interop
python3 "$LABROOT/tools/make_report.py" || fail=1
python3 "$LABROOT/tools/make_snippets.py" || fail=1
echo "run_all finished, failures=$fail"
exit $fail
