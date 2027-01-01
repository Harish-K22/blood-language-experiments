"""Command line for the ownership-aware interface fingerprint (proof of concept).

  extract  --ws DIR --lib-pkg NAME --ns NAMESPACE --out contract.json [--allow-incomplete]
  diff     before.json after.json                                          (human-readable semantic diff)
  blame    before.json after.json --src FILE --line N                      (which changed library function does the failing line call?)

`extract` writes a `probes/` package into the workspace it is given; run it on a copy. It FAILS CLOSED: if the
library does not compile, the compiler controls misbehave, or the compiler output cannot be fully interpreted, it
prints the problems, writes nothing and exits 3. With --allow-incomplete it writes an artifact marked
`complete: false` with no fingerprint; `diff` and `blame` refuse such artifacts (exit 2).
Exit status of `diff`: 0 = contracts equal, 1 = they differ, 2 = cannot compare.
"""
import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "tools"))
import ifacefp as F  # noqa: E402


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def blame(events, source_line, functions):
    """Library functions named on `source_line` that the semantic diff reports as changed (heuristic join)."""
    import re
    changed = {e["function"] for e in events}
    hits = []
    for q in sorted(functions, key=len, reverse=True):
        short = q.split(".")[-1]
        if re.search(r"[.\s(]" + re.escape(short) + r"\(", source_line) and q in changed:
            hits.append(q)
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ifacefp", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("extract")
    e.add_argument("--ws", required=True)
    e.add_argument("--lib-pkg", required=True)
    e.add_argument("--ns", required=True)
    e.add_argument("--out", required=True)
    e.add_argument("--allow-incomplete", action="store_true")
    d = sub.add_parser("diff")
    d.add_argument("before")
    d.add_argument("after")
    b = sub.add_parser("blame")
    b.add_argument("before")
    b.add_argument("after")
    b.add_argument("--src", required=True)
    b.add_argument("--line", type=int, required=True)
    a = ap.parse_args(argv)
    if a.cmd == "extract":
        from lablib import Lab
        import extract as X
        with tempfile.TemporaryDirectory() as tmp:
            lab = Lab("cli", tmp)
            try:
                contract, _, _ = X.extract_contract(lab, a.ws, "cli", a.lib_pkg, a.ns, strict=not a.allow_incomplete)
            except F.ExtractionError as e:
                print("extraction failed; nothing written:", file=sys.stderr)
                for p in e.problems:
                    print(f"  - {p}", file=sys.stderr)
                return 3
        F.save(a.out, contract)
        if not contract["complete"]:
            print(f"{a.out}: INCOMPLETE contract written (no fingerprint):", file=sys.stderr)
            for p in contract["problems"]:
                print(f"  - {p}", file=sys.stderr)
            return 3
        unknown = [n for n, f in contract["functions"].items() if f["ownership"].get("unknown") or f["ownership"].get("unsupported")]
        print(f"{a.out}: {len(contract['functions'])} public functions, package fingerprint {contract['package_fingerprint']}")
        if unknown:
            print(f"warning: ownership only partly assessed for: {', '.join(unknown)} (see `unsupported`/`unknown` in the artifact)", file=sys.stderr)
        return 0
    before, after = load(a.before), load(a.after)
    try:
        events = F.diff_contracts(before, after)
    except F.IncompleteContract as e:
        print(str(e), file=sys.stderr)
        return 2
    if a.cmd == "diff":
        sys.stdout.write(F.render_diff(events))
        return 1 if events else 0
    line = Path(a.src).read_text(encoding="utf-8").splitlines()[a.line - 1]
    hits = blame(events, line, after["functions"])
    if hits:
        print(f"{a.src}:{a.line}: `{line.strip()}` calls {', '.join(hits)}, whose ownership contract changed:")
        sys.stdout.write(F.render_diff([e for e in events if e["function"] in hits]))
        return 1
    print(f"{a.src}:{a.line}: no function on this line has a changed contract")
    return 0


if __name__ == "__main__":
    sys.exit(main())
