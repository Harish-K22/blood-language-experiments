"""Experiment 4d - is the fingerprint stable? Same library, different workspace paths, fresh caches, repeated runs.

The contract of the unmodified library (V00) and of the library with the published E1 edit (V06) is extracted
three times each in workspaces with different directory names and depths. The canonical JSON must be
byte-identical within a group, and the V06 fingerprint must differ from V00.
usage: python3 run_stability.py <workdir>
"""
import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403
from variants import VARIANTS  # noqa: E402

HERE = Path(__file__).resolve().parent
PATHS = ["ws_a", "a_much_longer_workspace_directory_name", "deep/er/path/ws"]


def main(work):
    work = Path(work)
    lab = Lab("stability", work)
    tool_versions(lab)
    base_text = (HERE / "fixtures/matrix/lib/catalog.blood").read_text()
    groups = {}
    for vid in ("V00", "V06", "V05"):
        edit = next(v for v in VARIANTS if v["id"] == vid)["edit"]
        for rep, rel in enumerate(PATHS):
            ws = work / "ws" / vid / rel
            ws.parent.mkdir(parents=True, exist_ok=True)
            shutil.copytree(HERE / "fixtures/matrix", ws)
            (ws / "lib/catalog.blood").write_text(edit(base_text))
            env, cdir = cache_env(f"{vid}_{rep}")
            whole, per_fn, _ = X.fn_digest_table(lab, ws, f"{vid}-{rep}", "catalog")
            contract, _, meta = X.extract_contract(lab, ws, f"{vid}-{rep}", "catalog_lib", "catalog", env=env)
            drop_cache(cdir)
            blob = F.canon(contract)
            h = hashlib.sha256(blob.encode()).hexdigest()
            groups.setdefault(vid, []).append((rel, h, contract["package_fingerprint"], whole))
            lab.row(variant=vid, workspace_path=rel, contract_json_sha256=h[:16], package_fingerprint=contract["package_fingerprint"][:16],
                    listing_digest=whole, cold_check_ms=meta["check_ms"])
            print(vid, rel, h[:16], contract["package_fingerprint"][:16], whole, flush=True)
    summary = {}
    for vid, items in groups.items():
        summary[vid] = dict(identical_contract_json=len({i[1] for i in items}) == 1,
                            identical_fingerprint=len({i[2] for i in items}) == 1,
                            identical_listing_digest=len({i[3] for i in items}) == 1)
    summary["V06_differs_from_V00"] = groups["V06"][0][2] != groups["V00"][0][2]
    summary["V05_equals_V00"] = groups["V05"][0][2] == groups["V00"][0][2]
    lab.facts["summary"] = summary
    lab.save()
    print(summary)


if __name__ == "__main__":
    main(sys.argv[1])
