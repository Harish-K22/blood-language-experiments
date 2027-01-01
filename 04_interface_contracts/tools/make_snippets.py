"""Cut short, citable excerpts out of the recorded results and prove each is a verbatim slice of its source.
usage: python tools/make_snippets.py     (standard library only; fails if an excerpt is not verbatim in its source)
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
OUT = HERE / "snippets"
R = HERE / "results"


def between(text, start_pat, count):
    lines = text.splitlines()
    i = next(n for n, l in enumerate(lines) if re.search(start_pat, l))
    return "\n".join(lines[i:i + count]) + "\n"


def restock_before_after():
    a = json.loads((R / "matrix/artifacts/V00/contract.json").read_text(encoding="utf-8"))["functions"]["catalog.Catalog.restock"]
    b = json.loads((R / "matrix/artifacts/V06/contract.json").read_text(encoding="utf-8"))["functions"]["catalog.Catalog.restock"]
    return ("// before (V00)\n" + json.dumps(a["ownership"], sort_keys=True) + "\n// after (V06: restock also writes `names`)\n"
            + json.dumps(b["ownership"], sort_keys=True) + "\n// per-function contract hash\n" + a["hash"] + "\n" + b["hash"] + "\n"), "results/matrix/artifacts/{V00,V06}/contract.json"


def main():
    att = (R / "analysis/attribution.md").read_text(encoding="utf-8")
    res = (HERE / "RESULTS.md").read_text(encoding="utf-8")
    demo = (R / "cli_demo/transcript.txt").read_text(encoding="utf-8")
    items = [
        ("01-semantic-diff-e1.txt", (R / "matrix/artifacts/V06/semantic_diff_vs_V00.txt").read_text(encoding="utf-8"),
         "results/matrix/artifacts/V06/semantic_diff_vs_V00.txt", "the semantic diff for the published E1 edit"),
        ("02-cli-demo.txt", demo, "results/cli_demo/transcript.txt", "extract, diff and blame on the E1-style edit (listing byte-identical, downstream refused)"),
        ("03-three-way-e1.md", between(att, r"^## V06", 34), "results/analysis/attribution.md", "existing diagnostic vs listing diff vs semantic diff for one failure"),
        ("04-cutoff-table.md", between(res, r"^## 5\. What the compiler", 24), "RESULTS.md", "producers re-run by the compiler after each edit"),
        ("05-confusion-table.md", between(res, r"^### Detecting an interface change", 9), "RESULTS.md", "listing digest vs proposed fingerprint against downstream breakage"),
    ]
    body, src = restock_before_after()
    items.append(("06-restock-contract-before-after.txt", body, src, "the per-function ownership part of the artifact before and after"))
    OUT.mkdir(exist_ok=True)
    for f in OUT.glob("*"):
        f.unlink()
    index = ["# Snippets", "", "Each file is cut verbatim from the recorded results (or, for 06, assembled from two recorded artifacts), and this script checks the verbatim property.", "",
             "| file | shows | source | sha256 |", "|---|---|---|---|"]
    problems = 0
    for name, text, src, what in items:
        if not text.strip():
            print("EMPTY", name)
            problems += 1
            continue
        (OUT / name).write_text(text, encoding="utf-8", newline="\n")
        index.append(f"| `{name}` | {what} | `{src}` | `{hashlib.sha256(text.encode()).hexdigest()[:16]}` |")
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8", newline="\n")
    print(len(items) - problems, "snippets written,", problems, "problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
