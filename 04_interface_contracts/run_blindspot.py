"""Experiment 4e - a blind spot by design: a write to a column type the probes do not support (`Map`).

Edit A writes a `Vec` column (supported), edit B writes the `Map` column (unsupported). The compiler's verdict on
the downstream call sites is the ground truth; the question is whether the fingerprint moves.
usage: python3 run_blindspot.py <workdir>
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403

HERE = Path(__file__).resolve().parent
BASE_BODY = "    let _ = c.names.len()\n"
EDITS = {
    "B0": ("baseline", BASE_BODY),
    "BA": ("touch writes the Vec column `names` (supported)", '    c.names.push("x")\n'),
    "BB": ("touch writes the Map column `tags` (unsupported by the probes)", '    c.tags.insert("a", "x")\n'),
}


def main(work):
    work = Path(work)
    lab = Lab("blindspot", work)
    tool_versions(lab)
    base = (HERE / "fixtures/blindspot/lib/catalog.blood").read_text()
    base_c = None
    for eid, (desc, body) in EDITS.items():
        ws = work / "ws" / eid
        shutil.copytree(HERE / "fixtures/blindspot", ws)
        (ws / "lib/catalog.blood").write_text(base.replace(BASE_BODY, body))
        env, cdir = cache_env(eid)
        c, out, meta = X.extract_contract(lab, ws, eid, "catalog_lib", "catalog", env=env)
        drop_cache(cdir)
        if eid == "B0":
            base_c = c
        refused = X.app_verdicts(out, "report_app")
        touch = c["functions"]["catalog.Catalog.touch"]["ownership"]
        d = work / "artifacts" / eid
        d.mkdir(parents=True)
        F.save(d / "contract.json", c)
        (d / "blood_check_output.txt").write_text(out)
        lab.row(id=eid, description=desc, lib_compiles=c["lib_compiles"], downstream_refused=";".join(sorted(refused)),
                fingerprint=c["package_fingerprint"][:16], fingerprint_changed=c["package_fingerprint"] != base_c["package_fingerprint"],
                touch_may_change=str(touch["may_change"]), touch_unsupported=str(touch.get("unsupported", [])))
        print(eid, desc, "| downstream refused:", sorted(refused), "| fp changed:", c["package_fingerprint"] != base_c["package_fingerprint"], "| unsupported:", touch.get("unsupported"))
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
