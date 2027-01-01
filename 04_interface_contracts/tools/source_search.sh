#!/bin/bash
# The keyword searches behind the statement "no serialized interface artifact / no CLI exposure of the ownership
# summary was found" (RESEARCH_NOTES.md 1.4 and 1.5). Scope is exactly what is printed here: keyword searches over the
# listed directories of a Blood checkout at tag v0.0.28. It is NOT an audit of the whole tree.
#   bash tools/source_search.sh /path/to/blood-checkout > results/source_search/source_search.txt
set -u
SRC="${1:?usage: source_search.sh BLOOD_CHECKOUT}"
cd "$SRC" || exit 1
echo "checkout: $(git describe --tags --always 2>/dev/null) $(git rev-parse HEAD 2>/dev/null)"
DIRS="compiler docs std pkg apps skills"
echo "directories searched: $DIRS"
for d in $DIRS; do printf "  %-9s %6s .blood files, %4s .md files\n" "$d" "$(find $d -name '*.blood' | wc -l)" "$(find $d -name '*.md' | wc -l)"; done
echo
echo "## S1: words that would name an interface / summary artifact or digest (case-insensitive), non-test sources and docs"
grep -rInE -i "interface (file|artifact)|export(ed)? summar|summary file|interface digest|api fingerprint|iface.stem" $DIRS --include=*.blood --include=*.md 2>/dev/null | grep -v "_tests.blood" | cut -c1-170 | head -40
echo "(matches above: $(grep -rInE -i 'interface (file|artifact)|export(ed)? summar|summary file|interface digest|api fingerprint|iface.stem' $DIRS --include=*.blood --include=*.md 2>/dev/null | grep -v _tests.blood | wc -l))"
echo
echo "## S2: build outputs the CLI offers (--emit)"
grep -n "emit" compiler/drive/cli_parse.blood | head -5 | cut -c1-230
echo
echo "## S3: non-test files that name FactsSig or the ControlFlowLoan facet (where the summary is produced, stored or read)"
grep -rIl -E "FactsSig|ControlFlowLoan" $DIRS --include=*.blood | grep -v _tests.blood | sort
echo
echo "## S4: does any driver/CLI file render FactsSig, its hash or the ControlFlowLoan facet?"
echo "files under compiler/drive and compiler/drive_core naming them: $(grep -rIl -E 'FactsSig|ControlFlowLoan|sig_hash' compiler/drive compiler/drive_core --include=*.blood | grep -v _tests.blood | wc -l)"
grep -rIn -E "FactsSig|ControlFlowLoan|sig_hash" compiler/drive compiler/drive_core --include=*.blood | grep -v _tests.blood | cut -c1-170 | head -10
echo
echo "## S5: package metadata type"
grep -n "struct PkgMeta" -A8 -r compiler pkg --include=*.blood | grep -v _tests | head -12 | cut -c1-170
echo
echo "## S6: the declaration-level interface digest (iface_stem): definition, computation, and every non-test consumer outside the codec/ingest layer"
grep -n "iface_stem" compiler/def.blood | head -3 | cut -c1-170
grep -n "IFACE_STEM_DOMAIN" compiler/codec/codec.blood | head -3 | cut -c1-170
grep -rn "iface_stem" compiler --include=*.blood | grep -v "_tests\|compiler/codec/\|compiler/ingest/" | cut -c1-190 | head -12
echo "files naming iface_stem (non-test): $(grep -rIl iface_stem compiler pkg apps std --include=*.blood | grep -v _tests | wc -l); of those under compiler/drive that PRINT or RENDER it: $(grep -rIn iface_stem compiler/drive --include=*.blood | grep -v _tests | grep -ciE 'print|render|write_out|eprintln|format')"
