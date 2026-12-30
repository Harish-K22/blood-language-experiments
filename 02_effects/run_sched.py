"""Experiment 2b - Blood's deterministic scheduler and seeded property tests.

1. race/with_timeout tests under Tasks.Deterministic: run on the VM engine and the native engine.
2. a property test against a planted bug: seed search, shrinking, replay token, replay.
usage: python3 run_sched.py <workdir>
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent


def summary(r):
    for l in reversed((r.text() + r.etext()).splitlines()):
        if l.startswith(("ok listed", "listed=")):
            return l.strip()
    return (r.text() + r.etext()).strip().splitlines()[-1] if (r.text() + r.etext()).strip() else ""


def main(work):
    work = Path(work)
    lab = Lab("sched", work)
    tool_versions(lab)
    d = work / "sched"
    shutil.copytree(HERE / "sched", d)

    for engine in ("vm", "native"):
        for k in ("responds", "timeout"):
            r = lab.run(f"{k}-{engine}", ["blood", "test", "--engine", engine, "-k", k], cwd=d, timeout=300)
            refusal = ""
            m = re.search(r"refused [^:]+: (the test runs VM fibers[^\n]*)", r.text() + r.etext())
            if m:
                refusal = m.group(1)[:190]
            lab.row(step="scheduler", test=k, engine=engine, ok=r.ok, summary=summary(r), refusal=refusal,
                    wall_ms=round(r.wall_ms))

    # property test with a planted bug
    r = lab.run("property-seeds", ["blood", "test", "-k", "delays never", "--seeds", "0:200"], cwd=d, timeout=300)
    out = r.text() + r.etext()
    fail = re.search(r"fail cases=(\d+) seed=(\d+): ([^\n]*)", out)
    orig = re.search(r"original: ([^\n]+)", out)
    red = re.search(r"reduced: ([^\n]+)", out)
    shrink = re.search(r"shrink: ([^\n]*)", out)
    lab.row(step="property", ok=r.ok, found=bool(fail), seed=fail.group(2) if fail else None,
            assertion=fail.group(3) if fail else None, shrink=shrink.group(1) if shrink else None,
            original_token_suffix=orig.group(1)[-8:] if orig else None,
            reduced_token_suffix=red.group(1)[-8:] if red else None, wall_ms=round(r.wall_ms))
    if red:
        token = red.group(1).strip()
        rr = lab.run("property-replay", ["blood", "test", "--replay", token, "--engine", "vm"], cwd=d, timeout=120)
        again = re.search(r"assertion_failed: ([^\n]*)", rr.text() + rr.etext())
        lab.row(step="replay", ok=rr.ok, reproduced=bool(again), assertion=again.group(1) if again else None,
                wall_ms=round(rr.wall_ms))
    lab.save()
    for r in lab.rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
