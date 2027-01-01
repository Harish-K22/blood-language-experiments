#!/bin/bash
# Reproduce every experiment of 04_interface_contracts, then rebuild RESULTS.md and run the invariant tests.
#   bash 04_interface_contracts/tools/run_all04.sh        (about 5 minutes)
# All Blood caches and scratch files live in /dev/shm (see env04.sh); nothing is written to the disk image.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
R="$HERE/run04.sh"
fail=0
for pair in "run_repro.py repro" "run_matrix.py matrix" "run_stability.py stability" "run_blindspot.py blindspot" "run_cutoff.py cutoff" "run_failsafe.py failsafe"; do
  echo "=== $pair"; bash "$R" $pair || fail=1
done
python3 "$HERE/make_results.py" || fail=1
( cd "$HERE/.." && python3 -m unittest discover -s tests ) || fail=1
find "$HERE/../results" -name "env-clang.out" -exec sed -i "s#/home/[A-Za-z0-9_.-]*/#/home/user/#g" {} + 2>/dev/null
echo "run_all04 finished, failures=$fail"
exit $fail
