"""Shared helpers for the lab runners. Standard library only; runs under Linux (WSL).

Every external command goes through `Lab.run()`. It launches the command through `runm`
(tools/runm.c, compiled on first use) so that exit status, wall time, user/system CPU and
peak RSS describe *that child only*, and it keeps raw stdout/stderr/cmd files on disk so the
numbers in RESULTS.md can always be traced to a log.
"""
import csv
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

LAB = Path(os.environ.get("LAB_SRC", Path(__file__).resolve().parent.parent))


class Res:
    def __init__(self, label, argv, rc, wall_ms, user_s, sys_s, rss_kib, out, err):
        self.label, self.argv, self.rc = label, argv, rc
        self.wall_ms, self.user_s, self.sys_s, self.rss_kib = wall_ms, user_s, sys_s, rss_kib
        self.out, self.err = out, err

    @property
    def ok(self):
        return self.rc == 0

    def text(self):
        return self.out.decode(errors="replace")

    def etext(self):
        return self.err.decode(errors="replace")


class Lab:
    """One experiment session: a log directory plus a flat list of result rows."""

    def __init__(self, name, workdir):
        self.name = name
        self.work = Path(workdir)
        self.logs = self.work / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.rows = []
        self.facts = {}
        self.runm = self._build_runm()

    def _build_runm(self):
        exe = Path(os.environ.get("RUNM_BIN", self.work.parent / "runm"))
        if not exe.exists():
            exe.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["gcc", "-O2", "-o", str(exe), str(Path(__file__).with_name("runm.c"))], check=True)
        return exe

    def run(self, label, argv, cwd=None, env=None, timeout=120, stdin=None, stdin_path=None):
        """Run argv; `stdin` is bytes (written to a file first), `stdin_path` an existing file."""
        safe = re.sub(r"[^A-Za-z0-9_.+-]", "_", label)
        so, se = self.logs / (safe + ".out"), self.logs / (safe + ".err")
        stats = self.logs / (safe + ".stats")
        if stats.exists():
            stats.unlink()
        e = dict(os.environ)
        if env:
            e.update(env)
        if stdin is not None:
            stdin_path = self.logs / (safe + ".in")
            stdin_path.write_bytes(stdin)
        fin = open(stdin_path, "rb") if stdin_path else subprocess.DEVNULL
        t0 = time.perf_counter()
        timed_out = False
        with open(so, "wb") as fo, open(se, "wb") as fe:
            p = subprocess.Popen([str(self.runm), str(stats)] + [str(a) for a in argv], cwd=cwd, env=e,
                                 stdout=fo, stderr=fe, stdin=fin, start_new_session=True)
            try:
                p.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
        if stdin_path:
            fin.close()
        outer_wall = (time.perf_counter() - t0) * 1000
        if stats.exists() and not timed_out:
            code, rss, user, sys_, wall = stats.read_text().split()
            rc, rss, user, sys_, wall = int(code), int(rss), float(user), float(sys_), float(wall)
        else:
            rc, rss, user, sys_, wall = (124 if timed_out else 125), 0, 0.0, 0.0, outer_wall
        out, err = so.read_bytes(), se.read_bytes()
        (self.logs / (safe + ".cmd")).write_text(
            f"cwd={cwd}\nargv={argv!r}\nrc={rc}\nwall_ms={wall:.3f}\nuser_s={user:.4f}\n"
            f"sys_s={sys_:.4f}\nmaxrss_kib={rss}\n")
        return Res(label, argv, rc, wall, user, sys_, rss, out, err)

    def row(self, **kv):
        self.rows.append(kv)

    def save(self):
        self.facts["loadavg_end"] = loadavg()
        for f in self.logs.glob("*.in"):  # keep the zip small: big inputs regenerate from their seeds
            if f.stat().st_size > 65536:
                f.unlink()
        (self.work / f"{self.name}.json").write_text(
            json.dumps({"facts": self.facts, "rows": self.rows}, indent=1, default=str))
        if self.rows:
            keys = []
            for r in self.rows:
                for k in r:
                    if k not in keys:
                        keys.append(k)
            with open(self.work / f"{self.name}.csv", "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                for r in self.rows:
                    w.writerow({k: ("" if v is None else v) for k, v in r.items()})


def loadavg():
    return os.getloadavg()[0]


def tool_versions(lab):
    """Record toolchain versions + machine state once per session (evidence for REPRODUCE.md)."""
    for name, argv in [("blood", ["blood", "--version"]), ("rustc", ["rustc", "--version"]),
                       ("gcc", ["gcc", "--version"]), ("clang", ["clang", "--version"]),
                       ("python", [sys.executable, "--version"])]:
        try:
            r = lab.run("env-" + name, argv)
            lab.facts[name] = r.text().splitlines()[0] if r.text() else r.etext().splitlines()[0]
        except Exception as ex:  # tool missing
            lab.facts[name] = f"unavailable: {ex}"
    lab.facts["loadavg_start"] = loadavg()
    lab.facts["cpus"] = os.cpu_count()
    for line in Path("/proc/cpuinfo").read_text().splitlines():
        if line.startswith("model name"):
            lab.facts["cpu"] = line.split(":", 1)[1].strip()
            break
    lab.facts["kernel"] = os.uname().release


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    return xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2


def blood_pkg(dirpath, name, entry=True):
    """Write a minimal package.blood next to main.blood."""
    body = f'Package {{\n    name: "{name}"\n    version: "0.1.0"\n'
    if entry:
        body += f'    entry: "{name}.main"\n'
    body += "}\n"
    Path(dirpath, "package.blood").write_text(body)


def first_diag(err_text):
    """Return (code, one-line message) of the first refusal in `blood` output."""
    m = re.search(r"rejected (\w+): ([^\n]*)", err_text)
    if m:
        return m.group(1), m.group(2)[:200]
    m = re.search(r"\[lower\] unsupported ownership: BIR ownership rule (\w+): ([^\n]*)", err_text)
    if m:
        return "lower:" + m.group(1), m.group(2)[:200]
    m = re.search(r"error(?:\[(\w+)\])?: ([^\n]*)", err_text)
    if m:
        return m.group(1) or "error", m.group(2)[:200]
    return "", ""


def rust_diag(err_text):
    m = re.search(r"error(?:\[(E\d+)\])?: ([^\n]*)", err_text)
    return (m.group(1) or "error", m.group(2)[:200]) if m else ("", "")


def stage(src, dst):
    if Path(dst).exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst)
