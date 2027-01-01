"""Compare two copies of 04_interface_contracts/results on everything that must be deterministic.
usage: python tools/compare04.py <recorded_dir> <fresh_dir>     (each is a 04_interface_contracts directory)
Timings are not compared. Fingerprints, digests, verdicts, diagnostics and producer counts must be equal.
"""
import csv
import json
import sys
from pathlib import Path

SPEC = {
    "matrix": ["id", ["fingerprint", "listing_digest", "listing_digest_changed", "fingerprint_changed", "signature_only_fp_changed", "app_refused", "app_diag_codes",
                      "diff_functions", "diff_ownership_functions", "lib_compiles", "controls_ok", "probe_count", "callee_at_failure_site"]],
    "repro": ["id", ["listing_digest", "downstream", "downstream_codes", "downstream_site", "restock_signature_digest", "restock_contract_hash", "restock_may_change",
                     "package_fingerprint", "fingerprint_changed", "diff_functions", "published_downstream"]],
    "stability": [None, ["variant", "workspace_path", "contract_json_sha256", "package_fingerprint", "listing_digest"]],
    "blindspot": ["id", ["downstream_refused", "fingerprint", "fingerprint_changed", "touch_may_change", "touch_unsupported"]],
    "cutoff": [None, ["id", "rep", "producers", "checks", "verdict"]],
}


def rows(root, name):
    with open(Path(root) / "results" / name / f"{name}.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def main(a, b):
    diffs, n = [], 0
    for name, (key, cols) in SPEC.items():
        ra, rb = rows(a, name), rows(b, name)
        if len(ra) != len(rb):
            diffs.append(f"{name}: row count {len(ra)} vs {len(rb)}")
            continue
        for x, y in zip(ra, rb):
            for c in cols:
                n += 1
                if x.get(c, "") != y.get(c, ""):
                    diffs.append(f"{name}[{x.get(key or 'id', '')}].{c}: {x.get(c)!r} vs {y.get(c)!r}")
    # the artifacts themselves: every contract.json and semantic diff must be byte-identical
    art = 0
    for exp in ("matrix", "repro", "blindspot"):
        for p in sorted((Path(a) / "results" / exp / "artifacts").rglob("*")):
            if p.is_file() and p.name in ("contract.json", "semantic_diff_vs_V00.txt", "semantic_diff_vs_E0.txt", "library_edit.diff", "blood_map_sig.txt"):
                q = Path(b) / p.relative_to(a)
                art += 1
                if not q.exists():
                    diffs.append(f"artifact missing: {p.relative_to(a)}")
                elif p.name == "contract.json":
                    # `complete`/`problems` were added to the artifact after review; they are not hashed, so ignore them only
                    strip = lambda t: {k: v for k, v in json.loads(t).items() if k not in ("complete", "problems")}
                    if strip(p.read_text(encoding="utf-8")) != strip(q.read_text(encoding="utf-8")):
                        diffs.append(f"artifact differs: {p.relative_to(a)}")
                elif p.read_bytes() != q.read_bytes():
                    diffs.append(f"artifact differs: {p.relative_to(a)}")
    print(f"compared {n} fields and {art} artifact files: {len(diffs)} differences")
    for d in diffs[:40]:
        print("  DIFF", d)
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
