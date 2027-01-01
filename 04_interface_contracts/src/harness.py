"""Small helpers shared by the experiment runners of 04_interface_contracts."""
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "tools"))
sys.path.insert(0, str(HERE))
from lablib import Lab, tool_versions  # noqa: E402,F401
import ifacefp as F  # noqa: E402,F401
import extract as X  # noqa: E402,F401


def cache_env(tag):
    """A private, empty Blood cache directory for one run, so every run is cold. Returns (env, path)."""
    root = Path(os.environ.get("BLOOD04_ROOT", "/dev/shm/blood04"))
    d = root / f"cache_{tag}"
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    d.chmod(0o700)
    return {"BLOOD_CACHE_DIR": str(d)}, d


def drop_cache(path):
    shutil.rmtree(path, ignore_errors=True)


def first_site(text, pkg):
    """(file, line) of the first refusal located in package `pkg` files, from the diagnostic arrows."""
    m = re.search(r"at (" + re.escape(pkg) + r"/[\w./]+):(\d+):(\d+)", text)
    return (m.group(1), int(m.group(2))) if m else (None, None)


def callee_at(ws, site, known):
    """Heuristic attribution used ONLY to score failure attribution: the library function named on the
    source line the diagnostic points at. `known` = library function names (qualified)."""
    f, line = site
    if not f:
        return None
    src = (Path(ws) / f).read_text().splitlines()[line - 1]
    for q in sorted(known, key=len, reverse=True):
        short = q.split(".")[-1]
        if re.search(r"[.\s(]" + re.escape(short) + r"\(", src):
            return q
    return None


def app_first_diag(text, pkg):
    m = re.search(r"\[\w+\] rejected \w+:[^\n]*\(" + re.escape(pkg) + r":[^\n]*", text)
    return m.group(0)[:300] if m else ""
