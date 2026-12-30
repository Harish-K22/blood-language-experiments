"""Experiment 3d - C calls a Blood static library (4 threads, cross-checked), plus a deliberate trap.
usage: python3 run_interop.py <workdir>
"""
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(work):
    work = Path(work)
    lab = Lab("interop", work)
    tool_versions(lab)
    d = work / "interop"
    shutil.copytree(HERE / "interop", d)
    b = lab.run("blood-staticlib", ["blood", "build", "crc", "--release", "--emit", "staticlib", "--emit-header",
                                    "../crc.h", "-o", "../libcrc.a"], cwd=d / "crc", timeout=300)
    lab.row(step="build-staticlib", ok=b.ok, wall_ms=round(b.wall_ms), bytes=(d / "libcrc.a").stat().st_size if b.ok else None)
    c = lab.run("gcc-host", ["gcc", "-O2", "-Wall", "-Wextra", "host.c", "libcrc.a", "-pthread", "-ldl", "-lm", "-o", "host"], cwd=d)
    lab.row(step="build-host", ok=c.ok, wall_ms=round(c.wall_ms), warnings=c.etext().count("warning:"))
    r = lab.run("host-run", ["./host"], cwd=d, timeout=60)
    lab.row(step="run", rc=r.rc, output=r.text().strip().replace("\n", " | "), wall_ms=round(r.wall_ms, 1))
    lab.save()
    print(lab.rows)


if __name__ == "__main__":
    main(sys.argv[1])
