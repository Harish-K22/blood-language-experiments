"""Experiment 2 - hidden effects: does the test suite (or the compiler) notice?

A pure helper (`backoff_ms`) quietly grows one outside dependency. The *same* test suite is run
against every mutant in both languages. Python: the suite is run 24 times, spread over ~9 seconds
and with an ambient environment variable set on every other run, because that is how hidden
effects actually bite (clock second flips, CI env differs from laptop). Blood: `blood test`.
usage: python3 run_effects.py <workdir>
"""
import inspect
import os
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, first_diag, median, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent

PY_ORIG = "    shift = min(attempt - 1, 20)\n    return min(p.base_ms << shift, p.cap_ms)\n"
BL_ORIG = "    let shift = std.num.min(attempt - 1, 20)\n    std.num.min(p.base_ms << shift, p.cap_ms)\n"

# id: (what, python body, blood body)
MUTANTS = {
    "M1-clock": ("reads the wall clock", PY_ORIG.replace("cap_ms)\n", "cap_ms) + int(time.time()) % 2\n"),
                 BL_ORIG.replace("cap_ms)\n", "cap_ms) + std.sys.Clock.now() % 2\n")),
    "M2-sleep": ("sleeps 20 ms for real", "    time.sleep(0.02)\n" + PY_ORIG,
                 "    std.sys.Clock.sleep(std.time.millis(20))\n" + BL_ORIG),
    "M3-random": ("adds 0 or 1 ms of randomness", PY_ORIG.replace("cap_ms)\n", "cap_ms) + random.randrange(2)\n"),
                  BL_ORIG.replace("cap_ms)\n", "cap_ms) + (std.rand.below(2) ?? 0)\n")),
    "M4-env": ("lets an env var override the cap",
               "    cap = int(os.environ.get('RELAY_CAP_MS', p.cap_ms))\n    shift = min(attempt - 1, 20)\n    return min(p.base_ms << shift, cap)\n",
               "    let cap = if std.sys.Env.var(\"RELAY_CAP_MS\") is .Some(_) { 150 } else { p.cap_ms }\n"
               "    let shift = std.num.min(attempt - 1, 20)\n    std.num.min(p.base_ms << shift, cap)\n"),
    "M5-file": ("appends to /tmp/relay-debug.log",
               "    with open('/tmp/relay-debug.log', 'a') as f:\n        f.write(f'{attempt}\\n')\n" + PY_ORIG,
               "    std.sys.write_text(\"/tmp/relay-debug.log\", \"x\\n\") ?? ()\n" + BL_ORIG),
    "M6-stdout": ("prints to stdout", "    print('backoff', attempt)\n" + PY_ORIG,
                  "    std.sys.Stdio.write_out(\"backoff\\n\") ?? ()\n" + BL_ORIG),
    "M7-stderr-dbg": ("prints to stderr (Blood: dbg)", "    print('backoff', attempt, file=sys.stderr)\n" + PY_ORIG,
                      "    let _ = dbg(attempt)\n" + BL_ORIG),
    "M8-process": ("spawns a subprocess", "    subprocess.run(['true'], check=False)\n" + PY_ORIG,
                   "    let _r: u64 = try { let _ = std.sys.Process.run(std.sys.command(\"true\"))?; 0 } catch { _ => 0 }\n" + BL_ORIG),
    "M9-perf-counter": ("reads the monotonic perf counter (Blood: std.perf.now_ns)",
                        PY_ORIG.replace("cap_ms)\n", "cap_ms) + int(time.perf_counter() * 1000) % 2\n"),
                        BL_ORIG.replace("cap_ms)\n", "cap_ms) + std.perf.now_ns() / 1000000 % 2\n")),
}

RUNS = 24
GAP_S = 0.37


SLOW = {"py-M2-sleep": 6}  # every run of this mutant takes ~20 s; fewer repeats are enough


def py_suite(lab, label, d):
    """Run the suite RUNS times; return pass count, median wall ms, stdout noise lines, side-effect file."""
    dbg = Path("/tmp/relay-debug.log")
    if dbg.exists():
        dbg.unlink()
    passes, walls, noise = 0, [], 0
    runs = SLOW.get(label, RUNS)
    for i in range(runs):
        env = {"RELAY_CAP_MS": "150"} if i % 2 else {}
        r = lab.run(f"{label}-run{i:02d}", ["python3", "-B", "-m", "unittest"], cwd=d, env=env, timeout=60)
        passes += r.ok
        walls.append(r.wall_ms)
        noise += sum(1 for l in r.text().splitlines() if l.startswith("backoff"))
        time.sleep(GAP_S)
    side = dbg.stat().st_size if dbg.exists() else 0
    if dbg.exists():
        dbg.unlink()
    return f"{passes}/{runs}", median(walls), noise, side


def main(work):
    work = Path(work)
    lab = Lab("effects", work)
    tool_versions(lab)
    py = work / "python"
    bl = work / "blood"
    shutil.copytree(HERE / "python", py)
    shutil.copytree(HERE / "blood", bl)

    # ---- the declared surface of each implementation (what a reader/tool can see without reading the body)
    sys.path.insert(0, str(py))
    import relay as relay_mod  # noqa: E402
    py_sig = str(inspect.signature(relay_mod.relay))
    sig = lab.run("blood-sig", ["blood", "show", "--sig", "outbox.relay", "outbox.backoff_ms"], cwd=bl)
    lab.facts["python_relay_signature"] = f"def relay{py_sig}"
    lab.facts["blood_relay_signature"] = sig.text().strip()

    # ---- baselines
    b0 = lab.run("blood-baseline-test", ["blood", "test"], cwd=bl, timeout=300)
    p0 = py_suite(lab, "py-M0", py)
    lab.row(mutant="M0-baseline", what="no change", py_pass=p0[0], py_suite_ms=round(p0[1]),
            py_stdout_noise=p0[2], py_side_file_bytes=p0[3], blood_ok=b0.ok, blood_verdict="tests pass",
            blood_ms=round(b0.wall_ms))
    for line in b0.text().splitlines():
        if line.startswith("ok "):
            lab.facts["blood_baseline_summary"] = line

    # ---- mutants
    src_py = (HERE / "python" / "relay.py").read_text()
    src_bl = (HERE / "blood" / "main.blood").read_text()
    assert PY_ORIG in src_py and BL_ORIG in src_bl
    for mid, (what, pybody, blbody) in MUTANTS.items():
        # a mutant that does not change the source would silently "survive" - refuse to run it
        assert pybody != PY_ORIG and blbody != BL_ORIG, f"{mid}: patch did not change the source"
        # Python
        (py / "relay.py").write_text("import random, subprocess, sys\n" + src_py.replace(PY_ORIG, pybody))
        pp = py_suite(lab, f"py-{mid}", py)
        (py / "relay.py").write_text(src_py)
        # Blood
        (bl / "main.blood").write_text(src_bl.replace(BL_ORIG, blbody))
        r = lab.run(f"blood-{mid}-test", ["blood", "test"], cwd=bl, timeout=300)
        text = r.text() + r.etext()
        code, msg = first_diag(text)
        if not code:
            m = re.search(r"refused [^\n]*?: \[(\w+)\] (rejected )?(\w+)", text)
            code = m.group(3) if m else ""
        refused = re.search(r"refused=(\d+)", text)
        runs_seen = ""
        if refused and int(refused.group(1)) > 0:
            verdict = "REFUSED at compile time"
        else:
            # the compiler accepted it: is the outcome stable? run the suite again a few times
            outcomes = []
            for k in range(8):
                rk = r if k == 0 else lab.run(f"blood-{mid}-test-{k}", ["blood", "test"], cwd=bl, timeout=300)
                tk = rk.text() + rk.etext()
                mm = re.search(r"passed=(\d+) failed=(\d+)", tk)
                outcomes.append(f"{mm.group(1)}p/{mm.group(2)}f" if mm else "?")
                time.sleep(GAP_S)
            runs_seen = " ".join(outcomes)
            verdict = ("ACCEPTED, tests pass" if all(o.endswith("0f") for o in outcomes) else
                       "ACCEPTED, tests FAIL" if not any(o.endswith("0f") for o in outcomes) else "ACCEPTED, tests flaky")
        lab.row(mutant=mid, what=what, py_pass=pp[0], py_suite_ms=round(pp[1]),
                py_stdout_noise=pp[2], py_side_file_bytes=pp[3], blood_ok=r.ok, blood_verdict=verdict,
                blood_diag=code, blood_msg=msg[:230], blood_runs=runs_seen, blood_ms=round(r.wall_ms))
        (bl / "main.blood").write_text(src_bl)
    lab.save()
    for r in lab.rows:
        print(f"{r['mutant']:15s} py {r['py_pass']:>6s} suite={r['py_suite_ms']:>5}ms noise={r['py_stdout_noise']} "
              f"file={r['py_side_file_bytes']}  | blood: {r['blood_verdict']} {r.get('blood_diag','')}")


if __name__ == "__main__":
    main(sys.argv[1])
