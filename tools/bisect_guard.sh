# Bisect why `if base >= 1 { std.rand.below(base)? }` was refused inside outbox.relay.
. "$(dirname "$0")/env.sh"
W=$HOME/blood-lab/bis; rm -rf $W; mkdir -p $W
SRC="$(cd "$(dirname "$0")/../02_effects/blood" && pwd)"
try() { # name, sed-expr
  d=$W/$1; mkdir -p $d; cp "$SRC/package.blood" "$SRC/main.blood" $d/; (cd $d && sed -i "$2" main.blood && r=$(blood --all-errors check 2>&1 | grep -c "type_mismatch"); echo "$1: type_mismatch_count=$r")
}
G='s|        let jitter = if std.rand.Bound.check(base) is .Some(b) { std.rand.below(b)? } else { 0 }|        let jitter = if base >= 1 { std.rand.below(base)? } else { 0 }|'
try v0_guard_as_written "$G"
try v1_guard_no_attempt_break "$G; /if attempt >= p.max_attempts { break/d"
try v2_guard_no_audit_before "$G; /audit(audit_path, \"\$at attempt=\$attempt failed/d"
try v3_guard_no_receipt_block "$G; /if receipt is .Some(id) {/,/^        }/d"
try v4_guard_param_not_field "$G; s|let base = p.base_ms|let base: u64 = p.base_ms|"
rm -rf $W
