#!/bin/bash
# usage: bash 04_interface_contracts/tools/run04.sh <script.py> <out_name> [args...]
# Runs one experiment script of this directory with every cache and scratch file in /dev/shm
# (see env04.sh), then copies the results to results/<out_name>/ and frees the scratch space.
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
. "$ROOT/tools/env.sh"
. "$HERE/env04.sh"
SCRIPT="$1"; NAME="$2"; shift 2
export LAB_SRC="$BLOOD04_ROOT/src"
rm -rf "$LAB_SRC"; mkdir -p "$LAB_SRC"
( cd "$ROOT" && tar --exclude=./04_interface_contracts/results --exclude=./.git --exclude=__pycache__ --exclude=./snippets -cf - . ) | ( cd "$LAB_SRC" && tar xf - )
OUT="$BLOOD04_ROOT/out/$NAME"; rm -rf "$OUT"; mkdir -p "$OUT"
cd "$LAB_SRC/04_interface_contracts"
python3 -B "$SCRIPT" "$OUT" "$@"
rc=$?
DEST="$HERE/../results/$NAME"; rm -rf "$DEST"; mkdir -p "$DEST"
cp -r "$OUT/." "$DEST/"
rm -rf "$OUT" "$LAB_SRC"
echo "run04 rc=$rc -> 04_interface_contracts/results/$NAME"
exit $rc
