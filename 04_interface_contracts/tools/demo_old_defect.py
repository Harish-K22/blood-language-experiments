"""Reproduce the reviewed defect on the pre-fix module, then show the fixed module on the same input.
usage: python tools/demo_old_defect.py      (standard library only)
The pre-fix source is kept in results/failed_attempts/ifacefp_before_review_fix.py.
"""
import copy
import importlib.util
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "src"))
import ifacefp as NEW  # noqa: E402

spec = importlib.util.spec_from_file_location("ifacefp_old", HERE / "results/failed_attempts/ifacefp_before_review_fix.py")
OLD = importlib.util.module_from_spec(spec)
spec.loader.exec_module(OLD)

c1 = json.loads((HERE / "results/blindspot/artifacts/B0/contract.json").read_text(encoding="utf-8"))
c2 = copy.deepcopy(c1)
own = c2["functions"]["catalog.Catalog.touch"]["ownership"]
own["unsupported"] = own["unsupported"] + [NEW.canon({"field": "extra", "param": "c", "why": "column type X not probed"})]


def old_rehash(c):  # the pre-fix hashing, verbatim formula
    for fn in c["functions"].values():
        fn["hash"] = OLD.sha256(OLD.canon({"schema": OLD.SCHEMA, "name": fn["name"], "signature": {k: fn["signature"][k] for k in ("params", "ret", "needs", "fails", "from")}, "ownership": fn["ownership"]}))
    c["package_fingerprint"] = OLD.sha256("\n".join(f"{n} {f['hash']}" for n, f in sorted(c["functions"].items())))
    return c


a, b = old_rehash(copy.deepcopy(c1)), old_rehash(c2)
print("pre-fix module, changed `unsupported` metadata:")
print("  fingerprints differ :", a["package_fingerprint"] != b["package_fingerprint"])
print("  semantic diff events:", len(OLD.diff_contracts(a, b)), " <- the defect: hashed change, empty diff")
a, b = NEW.rehash(copy.deepcopy(c1)), NEW.rehash(copy.deepcopy(c2))
ev = NEW.diff_contracts(a, b)
print("fixed module, same change:")
print("  fingerprints differ :", a["package_fingerprint"] != b["package_fingerprint"])
print("  semantic diff events:", len(ev))
print(NEW.render_diff(ev), end="")
