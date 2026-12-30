"""Experiment 3b - the manifest verifier in C (goto-cleanup, leaky) and Blood.

Oracle: Python's zlib.crc32. Checks: identical output, fd-leak consequences under a low
descriptor limit, LeakSanitizer on the leaky variant, source size of the resource-handling function.
usage: python3 run_verify.py <workdir>
"""
import os
import random
import re
import shutil
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, median, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent
CC = ["gcc", "-std=c17", "-Wall", "-Wextra", "-O2"]
SAN = ["gcc", "-std=c17", "-g", "-O1", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]


def make_tree(root: Path):
    rng = random.Random(424242)
    (root / "files").mkdir(parents=True)
    lines, expected = [], []
    sizes = [0, 1, 65535, 65536, 65537, 131072] + [rng.randrange(0, 100_000) for _ in range(194)]
    for i, size in enumerate(sizes):
        p = root / "files" / f"f{i:03d}.bin"
        data = rng.randbytes(size)
        p.write_bytes(data)
        crc = zlib.crc32(data)
        if i % 20 == 7:  # a wrong checksum
            lines.append(f"{(crc ^ 1):08x} {p}")
            expected.append(f"FAIL {p}")
        else:
            lines.append(f"{crc:08x} {p}")
            expected.append(f"OK {p}")
    for i in range(5):  # missing files
        p = root / "files" / f"missing{i}.bin"
        lines.append(f"00000000 {p}")
        expected.append(f"MISSING {p}")
    for i in range(3):  # directories: open() works, read() fails with EISDIR
        p = root / "files" / f"dir{i}"
        p.mkdir()
        lines.append(f"00000000 {p}")
        expected.append(f"ERROR {p}: Is a directory")
    locked = root / "files" / "locked.bin"
    locked.write_bytes(b"secret")
    locked.chmod(0)
    lines.append(f"00000000 {locked}")
    expected.append(f"ERROR {locked}: Permission denied")
    lines.insert(10, "")  # a blank line in the middle is skipped
    fail = sum(e.startswith("FAIL") for e in expected)
    miss = sum(e.startswith("MISSING") for e in expected)
    err = sum(e.startswith("ERROR") for e in expected)
    ok = sum(e.startswith("OK") for e in expected)
    expected.append(f"ok={ok} fail={fail} missing={miss} error={err}")
    (root / "manifest.txt").write_text("\n".join(lines) + "\n")
    (root / "expected.txt").write_text("\n".join(expected) + "\n")
    # leak scenario: many entries pointing at one directory
    (root / "dirs.txt").write_text("".join(f"00000000 {root / 'files' / 'dir0'}\n" for _ in range(300)))
    return sum(sizes)


def main(work):
    work = Path(work)
    lab = Lab("verify", work)
    tool_versions(lab)
    tree = work / "tree"
    total = make_tree(tree)
    lab.facts["tree_bytes"] = total
    cdir = work / "c"
    shutil.copytree(HERE / "c", cdir)
    bdir = work / "verify"
    shutil.copytree(HERE / "blood" / "verify", bdir)

    # ---- builds
    builds = {
        "c-goto": lab.run("build-c-goto", CC + ["-o", "verify_goto", "verify.c"], cwd=cdir),
        "c-leaky": lab.run("build-c-leaky", CC + ["-DVARIANT_LEAKY", "-o", "verify_leaky", "verify.c"], cwd=cdir),
        "blood": lab.run("build-blood", ["blood", "build", "--release", "-o", "verify_blood"], cwd=bdir, timeout=300),
    }
    exe = {"c-goto": cdir / "verify_goto", "c-leaky": cdir / "verify_leaky", "blood": bdir / "verify_blood"}
    for k, r in builds.items():
        lab.row(step="build", impl=k, ok=r.ok, wall_ms=round(r.wall_ms), bytes=exe[k].stat().st_size if r.ok else None,
                warnings=len([l for l in r.etext().splitlines() if "warning:" in l]))
    # sanitizer builds of both C variants
    lab.run("build-c-goto-san", SAN + ["-o", "verify_goto_san", "verify.c"], cwd=cdir)
    lab.run("build-c-leaky-san", SAN + ["-DVARIANT_LEAKY", "-o", "verify_leaky_san", "verify.c"], cwd=cdir)

    # ---- functional: identical to the oracle
    expected = (tree / "expected.txt").read_text()
    manifest = str(tree / "manifest.txt")
    for k, path in exe.items():
        r = lab.run(f"run-{k}", [str(path), manifest], timeout=60)
        lines_got = r.text().splitlines()
        lines_exp = expected.splitlines()
        diff = [(g, e) for g, e in zip(lines_got, lines_exp) if g != e]
        lab.row(step="functional", impl=k, rc=r.rc, lines=len(lines_got), matches_oracle=(r.text() == expected),
                first_diff=str(diff[0]) if diff else "", wall_ms=round(r.wall_ms, 1), maxrss_kib=r.rss_kib)

    # ---- tests
    t = lab.run("blood-test", ["blood", "test"], cwd=bdir, timeout=300)
    lab.row(step="blood-tests", ok=t.ok, summary=[l for l in t.text().splitlines() if l.startswith("ok ")][:1])

    # ---- fd-leak consequence: 300 entries pointing at a directory, descriptor limit 64
    for k, path in exe.items():
        r = lab.run(f"emfile-{k}", ["sh", "-c", f"ulimit -n 64; exec {path} {tree / 'dirs.txt'}"], timeout=60)
        out = r.text()
        n_dir = len(re.findall(r"Is a directory", out))
        n_emfile = len(re.findall(r"Too many open files", out))
        n_other = len([l for l in out.splitlines() if l.startswith("ERROR")]) - n_dir - n_emfile
        lab.row(step="fd-limit-64", impl=k, rc=r.rc, correct_errors=n_dir, wrong_errors_EMFILE=n_emfile, other_errors=n_other)

    # ---- sanitizers on a small manifest of 20 directory entries (leaks fd + nothing on heap?)
    small = work / "dirs20.txt"
    small.write_text("".join(f"00000000 {tree / 'files' / 'dir0'}\n" for _ in range(20)))
    env = {"ASAN_OPTIONS": "detect_leaks=1", "UBSAN_OPTIONS": "halt_on_error=1"}
    for k, exename in (("c-goto", "verify_goto_san"), ("c-leaky", "verify_leaky_san")):
        r = lab.run(f"asan-{k}", [str(cdir / exename), str(small)], env=env, timeout=60)
        e = r.etext()
        m = re.search(r"SUMMARY: AddressSanitizer: ([^\n]*)", e)
        lab.row(step="leaksanitizer-20-dir-entries", impl=k, rc=r.rc, summary=m.group(1) if m else "clean",
                direct_leaks=len(re.findall(r"Direct leak", e)))

    # ---- performance: 100 runs of the 200-file manifest, interleaved, median
    times = {k: [] for k in exe}
    for rep in range(15):
        for k, path in exe.items():
            r = lab.run(f"perf-{k}-{rep}", [str(path), manifest], timeout=60)
            times[k].append(r.wall_ms)
    for k, v in times.items():
        lab.row(step="perf-manifest-200-files", impl=k, median_ms=round(median(v), 1), min_ms=round(min(v), 1),
                max_ms=round(max(v), 1), mib_hashed=round(total / 1048576, 1))

    # ---- size of the resource-handling function in each language (non-blank, non-comment lines)
    def count(path, start, stop, nth=0):
        lines = path.read_text().splitlines()
        i = [n for n, l in enumerate(lines) if start in l][nth]
        j = next(n for n in range(i + 1, len(lines)) if stop(lines[n]))
        return len([l for l in lines[i:j + 1] if l.strip() and not l.strip().startswith(("//", "/*", "*"))])
    c_loc = count(HERE / "c" / "verify.c", "static enum verdict verify_file", lambda l: l == "}", nth=1)
    b_loc = count(HERE / "blood" / "verify" / "main.blood", "pub fn verify_file", lambda l: l == "}")
    lab.row(step="loc-verify_file", c_goto_variant_loc=c_loc, blood_loc=b_loc,
            note="non-blank, non-comment lines of the function that owns the descriptor and the buffer")
    for name in ("manifest.txt", "expected.txt"):  # small; keep as evidence
        shutil.copy(tree / name, work / name)
    (tree / "files" / "locked.bin").chmod(0o644)
    shutil.rmtree(tree)  # regenerated from its seed on every run
    lab.save()
    for r in lab.rows:
        print(r)


if __name__ == "__main__":
    main(sys.argv[1])
