"""Experiment 4c - does Blood already invalidate downstream work by an ownership-summary comparison?

The compiler documents (compiler/query/stage/body.blood:3-7) that "a body edit that leaves the facts equal
wakes no loan caller, and a changed inferred loan wakes exactly the callers that read it". This measures it from
outside: warm the cache with the unmodified workspace, apply ONE library edit, run `blood --self-profile check`
and read the number of stage producers the query wave had to run. No probes package is involved.
usage: python3 run_cutoff.py <workdir>
"""
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403
from variants import VARIANTS  # noqa: E402

HERE = Path(__file__).resolve().parent
PICK = ["V01", "V02", "V03", "V04", "V05", "V12", "V06", "V07", "V08", "V09", "V13", "V16", "V17", "V18"]


def wave(text):
    m = re.search(r"query wave\s+\((\d+)/(\d+) roots, (\d+) failed, (\d+) checks, (\d+) producers, (\d+) retries, (\d+) rebuilds\)", text)
    return dict(roots=int(m.group(2)), failed=int(m.group(3)), checks=int(m.group(4)), producers=int(m.group(5)),
                retries=int(m.group(6)), rebuilds=int(m.group(7))) if m else None


def main(work):
    work = Path(work)
    lab = Lab("cutoff", work)
    tool_versions(lab)
    base = (HERE / "fixtures/matrix/lib/catalog.blood").read_text()
    vs = {v["id"]: v for v in VARIANTS}
    for vid in PICK:
        for rep in range(2):  # two independent repetitions, each with its own cache
            tag = f"{vid}_{rep}"
            ws = work / "ws" / tag
            shutil.copytree(HERE / "fixtures/matrix", ws)
            env, cdir = cache_env(tag)
            lab.run(f"{tag}-warm", ["blood", "check"], cwd=ws, env=env, timeout=300)
            (ws / "lib/catalog.blood").write_text(vs[vid]["edit"](base))
            r = lab.run(f"{tag}-edit-check", ["blood", "--self-profile", "check"], cwd=ws, env=env, timeout=300)
            w = wave(r.text() + r.etext()) or {}
            drop_cache(cdir)
            lab.row(id=vid, rep=rep, title=vs[vid]["title"], contract_changes_hyp=vs[vid]["contract_changes"],
                    producers=w.get("producers"), checks=w.get("checks"), retries=w.get("retries"), rebuilds=w.get("rebuilds"),
                    verdict="ok" if r.ok else "refused", wall_ms=round(r.wall_ms))
            print(tag, w, "ok" if r.ok else "refused", flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
