"""Experiment 3c - native execution: C (gcc/clang, several flag sets) vs Blood release.

Same three kernels, same generated data, results cross-checked before any timing is reported.
Interleaved runs (A B C A B C ...) so slow drift on a shared machine hits every contender equally.
usage: python3 run_bench.py <workdir> [MIB] [OUTER]
"""
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, loadavg, median, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent
KERNELS = ["crc32", "fnv", "hist"]
CHECKED = ["-fsanitize=bounds,signed-integer-overflow,unsigned-integer-overflow", "-fsanitize-trap=all"]
C_BUILDS = {
    "gcc-O2": ["gcc", "-O2"],
    "gcc-O3-v3": ["gcc", "-O3", "-march=x86-64-v3"],
    "clang-O2-v3": ["clang", "-O2", "-march=x86-64-v3"],
    "clang-O3-v3": ["clang", "-O3", "-march=x86-64-v3"],
    "clang-O2-v3-checked": ["clang", "-O2", "-march=x86-64-v3"] + CHECKED,
}


def main(work, mib=32, outer=7):
    mib, outer = int(mib), int(outer)
    work = Path(work)
    lab = Lab("bench", work)
    tool_versions(lab)
    lab.facts.update(mib=mib, outer_runs=outer, inner_reps=5, taskset=shutil.which("taskset") is not None)
    cdir = work / "c"
    shutil.copytree(HERE / "c", cdir)
    bdir = work / "bench"
    shutil.copytree(HERE / "blood" / "bench", bdir)

    exe = {}
    for name, flags in C_BUILDS.items():
        r = lab.run(f"build-{name}", flags + ["-o", f"bench_{name}", "bench.c"], cwd=cdir)
        if r.ok:
            exe[name] = cdir / f"bench_{name}"
        lab.row(step="build", impl=name, ok=r.ok, wall_ms=round(r.wall_ms), bytes=(exe[name].stat().st_size if r.ok else None),
                err=r.etext()[:120])
    # Blood: cold (fresh store) then warm builds
    r = lab.run("build-blood-warm0", ["blood", "build", "--release", "-o", "bench_blood"], cwd=bdir, timeout=300)
    exe["blood-release"] = bdir / "bench_blood"
    lab.row(step="build", impl="blood-release", ok=r.ok, wall_ms=round(r.wall_ms), bytes=exe["blood-release"].stat().st_size)
    t = lab.run("blood-test", ["blood", "test"], cwd=bdir, timeout=300)
    lab.row(step="blood-tests", ok=t.ok, summary=[l for l in t.text().splitlines() if l.startswith("ok ")][:1])

    # link dependencies and stripped size
    for k, p in exe.items():
        ld = lab.run(f"ldd-{k}", ["ldd", str(p)])
        libs = sorted(l.split()[0] for l in ld.text().splitlines() if "=>" in l or l.strip().startswith("/"))
        s = lab.run(f"strip-{k}", ["strip", "-o", str(p) + ".stripped", str(p)])
        lab.row(step="binary", impl=k, raw_bytes=p.stat().st_size,
                stripped_bytes=Path(str(p) + ".stripped").stat().st_size if s.ok else None,
                linked_libs=" ".join(os.path.basename(l) for l in libs))

    # ---- cross-check results before timing anything
    pin = ["taskset", "-c", "2"] if shutil.which("taskset") else []
    ok_all = True
    for kern in KERNELS:
        results = {}
        for k, p in exe.items():
            r = lab.run(f"check-{kern}-{k}", pin + [str(p), kern, "4", "1"])
            results[k] = r.text().split("result=")[1].split()[0] if "result=" in r.text() else f"rc={r.rc}"
        same = len(set(results.values())) == 1
        ok_all &= same
        lab.row(step="cross-check", kernel=kern, agree=same, result=sorted(set(results.values()))[0] if same else str(results))
    lab.facts["all_results_agree"] = ok_all

    # ---- timing, interleaved
    samples = {(k, kern): [] for k in exe for kern in KERNELS}
    load = []
    for rep in range(outer):
        load.append(loadavg())
        for kern in KERNELS:
            for k, p in exe.items():
                r = lab.run(f"time-{kern}-{k}-{rep}", pin + [str(p), kern, str(mib), "5"], timeout=120)
                med = float(r.text().split("median_ms=")[1].split()[0])
                samples[(k, kern)].append(med)
    lab.facts["loadavg_samples"] = [round(x, 2) for x in load]
    base = {kern: median(samples[("clang-O2-v3", kern)]) for kern in KERNELS}
    for kern in KERNELS:
        for k in exe:
            v = samples[(k, kern)]
            lab.row(step="kernel-time", kernel=kern, impl=k, median_ms=round(median(v), 2), min_ms=round(min(v), 2),
                    max_ms=round(max(v), 2), mib_per_s=round(mib / (median(v) / 1000)), vs_clang_O2_v3=round(median(v) / base[kern], 2))

    # ---- start-up cost and whole-process wall for a tiny run
    for k, p in exe.items():
        walls, rss = [], []
        for i in range(40):
            r = lab.run(f"startup-{k}-{i}", [str(p), "crc32", "0", "1"])
            walls.append(r.wall_ms)
            rss.append(r.rss_kib)
        lab.row(step="startup", impl=k, median_ms=round(median(walls), 2), max_rss_kib=max(rss))
    lab.save()
    for r in lab.rows:
        if r["step"] in ("kernel-time", "binary", "startup", "cross-check", "build"):
            print({k: v for k, v in r.items() if k != "err"})


if __name__ == "__main__":
    main(*sys.argv[1:])
