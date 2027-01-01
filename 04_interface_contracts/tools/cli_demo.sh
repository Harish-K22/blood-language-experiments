#!/bin/bash
# End-to-end demonstration of src/ifacefp_cli.py on copies of the matrix fixtures (published E1-style edit).
#   bash 04_interface_contracts/tools/cli_demo.sh
set -u
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
. "$ROOT/tools/env.sh"
. "$HERE/env04.sh"
W="$BLOOD04_ROOT/cli"; rm -rf "$W"; mkdir -p "$W"
cp -r "$HERE/../fixtures/matrix" "$W/ws_before"; cp -r "$HERE/../fixtures/matrix" "$W/ws_after"
sed -i 's|    c.stock\[i\] += n|    c.stock[i] += n\n    c.names[i] = "restocked"|' "$W/ws_after/lib/catalog.blood"
CLI() { python3 -B "$HERE/../src/ifacefp_cli.py" "$@"; }
cd "$W"
echo "\$ ifacefp extract (before)"; CLI extract --ws ws_before --lib-pkg catalog_lib --ns catalog --out before.json
echo "\$ ifacefp extract (after)";  CLI extract --ws ws_after  --lib-pkg catalog_lib --ns catalog --out after.json
echo "\$ blood map --sig 'catalog.*' before/after identical?"
( cd ws_before && blood map --sig 'catalog.*' ) > sig_before.txt; ( cd ws_after && blood map --sig 'catalog.*' ) > sig_after.txt
cmp -s sig_before.txt sig_after.txt && echo "  yes: byte-identical signature listings"
echo "\$ blood check (after)  -> downstream result"; ( cd ws_after && blood check 2>&1 | grep -m1 "rejected" | cut -c1-200 )
echo "\$ ifacefp diff before.json after.json"; CLI diff before.json after.json; echo "(exit $?)"
echo "\$ ifacefp blame ... --src app/main.blood --line 10"; CLI blame before.json after.json --src ws_after/app/main.blood --line 10 | sed 's|ws_after/||'; echo "(exit ${PIPESTATUS[0]})"
rm -rf "$W"
