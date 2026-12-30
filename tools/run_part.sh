#!/bin/bash
# usage: run_part.sh <part_dir> <script.py> <out_name> [args...]
# Copies the lab to a scratch directory on the local (fast) filesystem, runs one experiment
# script with the lab toolchain, copies the results back next to the sources, then removes
# the scratch copy.
set -u
LABROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
. "$LABROOT/tools/env.sh"
PART="$1"; SCRIPT="$2"; NAME="$3"; shift 3
SCRATCH="${LAB_SCRATCH:-$HOME/blood-lab}"
export LAB_SRC="$SCRATCH/src"
mkdir -p "$SCRATCH"
rm -rf "$LAB_SRC"; mkdir -p "$LAB_SRC"
( cd "$LABROOT" && tar --exclude=results --exclude=scratch --exclude=snippets --exclude=__pycache__ -cf - . ) | ( cd "$LAB_SRC" && tar xf - )
OUT="$SCRATCH/out/$NAME"; rm -rf "$OUT"; mkdir -p "$OUT"
cd "$LAB_SRC/$PART"
python3 -B "$SCRIPT" "$OUT" "$@"
rc=$?
DEST="$LABROOT/results/$NAME"; rm -rf "$DEST"; mkdir -p "$DEST"
cp -r "$OUT/." "$DEST/"
rm -rf "$OUT" "$LAB_SRC"
# Blood's per-workspace cache is regenerable; keep a disk image from growing
if [ "$(du -sm "$HOME/.cache/blood" 2>/dev/null | cut -f1)" -gt 100 ] 2>/dev/null; then rm -rf "$HOME/.cache/blood"; fi
echo "run_part rc=$rc -> results/$NAME"
exit $rc
