"""Experiment 1d - small Blood-only probes that did not fit the matrix.

refine: which guards does the checker accept as a proof for a refined parameter type?
usage: python3 run_extras.py <workdir>
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(work):
    work = Path(work)
    lab = Lab("extras", work)
    tool_versions(lab)
    d = work / "refine"
    shutil.copytree(HERE / "extras" / "refine", d)
    r = lab.run("refine-check", ["blood", "--all-errors", "check"], cwd=d, timeout=200)
    text = r.text() + r.etext()
    refused = set(re.findall(r"\(refine\.(j\d\w+)\)", text))
    names = re.findall(r"pub fn (j\d\w+)", (d / "main.blood").read_text())
    src = (d / "main.blood").read_text().splitlines()
    for n in names:
        i = next(k for k, l in enumerate(src) if f"pub fn {n}" in l)
        j = next((k for k in range(i + 1, len(src)) if src[k].startswith(("pub fn", "///", "@derive"))), len(src))
        block = " ".join(l.strip() for l in src[i:j] if l.strip())
        m = re.search(r"fails \{[^}]*\}\s*\{", block)
        body = block[m.end():].rstrip(" }") if m else block
        lab.row(case=n, accepted=n not in refused, guard=" ".join(body.split())[:110])
    lab.save()
    for row in lab.rows:
        print(row)


if __name__ == "__main__":
    main(sys.argv[1])
