"""Experiment 1b - the same program written in Blood and in three Rust styles.

Measures: does it compile, do the tests pass, do all builds agree byte-for-byte on a
differential corpus, how many allocations does `report` make, how big/fast are the builds.
usage: python3 run_app.py <workdir>
"""
import random
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, first_diag, median, rust_diag, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent
VARIANTS = ["naive", "clone", "split"]
# Release-like flags with integer-overflow checks ON, because Blood's release mode keeps them on.
RUSTFLAGS = ["-C", "opt-level=3", "-C", "overflow-checks=yes", "-C", "debuginfo=0"]


def gen_input(rng, n, blanks=True, long_names=False):
    lines = []
    pad = "-warehouse-aisle-seven-shelf-three" if long_names else ""  # pushes labels past 23 bytes
    for i in range(n):
        lines.append(f"item-{i:06d}{pad},{rng.randrange(0, 100)}")
        if blanks and rng.random() < 0.02:
            lines.append("")
    return ("\n".join(lines) + "\n").encode()


def main(work):
    work = Path(work)
    lab = Lab("app", work)
    tool_versions(lab)
    rs, bl = work / "rust", work / "blood"
    shutil.copytree(HERE / "app" / "rust", rs)
    shutil.copytree(HERE / "app" / "blood", bl)

    # ---------- build everything
    bins = {}
    for v in VARIANTS:
        r = lab.run(f"rust-{v}-build", ["rustc", "--edition", "2021", *RUSTFLAGS, "--cfg", f'variant="{v}"',
                                         "warehouse.rs", "-o", f"wh_{v}"], cwd=rs)
        row = dict(step="build", impl=f"rust-{v}", ok=r.ok, wall_ms=round(r.wall_ms), rc=r.rc)
        if r.ok:
            bins[f"rust-{v}"] = rs / f"wh_{v}"
            row["bytes"] = (rs / f"wh_{v}").stat().st_size
        else:
            code, msg = rust_diag(r.etext())
            row.update(diag=code, msg=msg)
        lab.row(**row)
        # counted variant + tests
        if r.ok:
            lab.run(f"rust-{v}-build-counted", ["rustc", "--edition", "2021", *RUSTFLAGS, "--cfg", f'variant="{v}"',
                                                 "--cfg", "count_allocs", "warehouse.rs", "-o", f"whc_{v}"], cwd=rs)
            t = lab.run(f"rust-{v}-test-build", ["rustc", "--edition", "2021", "--test", "--cfg", f'variant="{v}"',
                                                  "warehouse.rs", "-o", f"wht_{v}"], cwd=rs)
            tr = lab.run(f"rust-{v}-test-run", [f"./wht_{v}"], cwd=rs)
            lab.row(step="test", impl=f"rust-{v}", ok=tr.ok, wall_ms=round(tr.wall_ms),
                    detail=[l for l in tr.text().splitlines() if "test result" in l][:1])

    b = lab.run("blood-build", ["blood", "build", "--release", "-o", "wh_blood"], cwd=bl, timeout=300)
    lab.row(step="build", impl="blood", ok=b.ok, wall_ms=round(b.wall_ms), rc=b.rc,
            bytes=(bl / "wh_blood").stat().st_size if b.ok else None)
    bins["blood"] = bl / "wh_blood"
    bc = lab.run("blood-build-counted", ["blood", "build", "--release", "warehouse.counted.main", "-o", "whc_blood"],
                 cwd=bl, timeout=300)
    bt = lab.run("blood-test", ["blood", "test"], cwd=bl, timeout=300)
    lab.row(step="test", impl="blood", ok=bt.ok, wall_ms=round(bt.wall_ms),
            detail=[l for l in bt.text().splitlines() if l.startswith("ok ")][:1])
    # the same Blood tests, across many seeds (the property test draws its input from the seed)
    bs = lab.run("blood-test-seeds", ["blood", "test", "--seeds", "0:200", "-k", "floor is reached"], cwd=bl, timeout=300)
    lab.row(step="test-seeds-200", impl="blood", ok=bs.ok, wall_ms=round(bs.wall_ms),
            detail=[l for l in (bs.text() + bs.etext()).splitlines() if l.startswith("ok ") or "pass" in l][:2])

    # ---------- differential corpus: identical stdout + exit status across compiled implementations
    rng = random.Random(20260101)
    corpus = [("empty", b"", 10), ("one", b"bolt,3\n", 10), ("blank-only", b"\n\n", 10),
              ("no-trailing-nl", b"a,1\nb,2", 5), ("floor-0", gen_input(rng, 200), 0),
              ("floor-50", gen_input(rng, 3000), 50), ("floor-1e6", gen_input(rng, 500), 1000000),
              ("big-20000", gen_input(rng, 20000), 10),
              ("bad-no-comma", b"a,1\nb\n", 10), ("bad-negative", b"a,1\nb,-1\n", 10),
              ("bad-overflow", b"a,99999999999999999999999\n", 10), ("bad-text", b"a,x\n", 10),
              ("utf8-names", "café,1\nnaïve,20\n".encode(), 10)]
    for impl, path in bins.items():
        s = lab.run(f"strip-{impl}", ["strip", "-o", str(path) + ".stripped", str(path)])
        lab.row(step="size", impl=impl, bytes_raw=path.stat().st_size,
                bytes_stripped=(Path(str(path) + ".stripped").stat().st_size if s.ok else None))
    agree = 0
    for name, data, floor in corpus:
        outs = {}
        for impl, path in bins.items():
            r = lab.run(f"diff-{name}-{impl}", [str(path), str(floor)], stdin=data, timeout=30)
            outs[impl] = (r.rc, r.out)
        ref = outs.get("rust-clone")
        same = all(o == ref for o in outs.values())
        agree += same
        lab.row(step="differential", case=name, bytes_in=len(data), floor=floor, agree=same,
                rcs={k: v[0] for k, v in outs.items()}, out_bytes=len(ref[1]) if ref else None)
    lab.facts["differential_agree"] = f"{agree}/{len(corpus)}"

    # ---------- allocation counts of `report` on the 20000-row input
    # Two corpora: short labels (<= 23 bytes, which Blood stores inline in the `str` itself)
    # and long labels (forced onto the heap in both languages). The long corpus is the fair one
    # for judging the borrow strategy; the short one mostly shows string representation.
    short = corpus[7][1]
    long_ = gen_input(random.Random(11), 20000, long_names=True)
    for corpus_name, data in (("short-labels", short), ("long-labels", long_)):
        for impl, exe in [("rust-clone", rs / "whc_clone"), ("rust-split", rs / "whc_split"), ("blood", bl / "whc_blood")]:
            if not exe.exists():
                continue
            r = lab.run(f"allocs-{corpus_name}-{impl}", [str(exe), "10"], stdin=data)
            lab.row(step="allocs", corpus=corpus_name, impl=impl, stderr=r.etext().strip())

    # ---------- run time (median of 9) and peak RSS on a larger input
    big2 = work / "input_100k.txt"
    big2.write_bytes(gen_input(random.Random(5), 100000))
    for impl, path in bins.items():
        walls, rss = [], []
        for i in range(9):
            r = lab.run(f"time-{impl}-{i}", [str(path), "50"], stdin_path=big2, timeout=60)
            walls.append(r.wall_ms)
            rss.append(r.rss_kib)
        lab.row(step="run-100k-rows", impl=impl, median_ms=round(median(walls), 2),
                min_ms=round(min(walls), 2), max_ms=round(max(walls), 2), maxrss_kib=max(rss))

    # ---------- dev loop: time to a verdict after a one-line edit
    src_rs = (rs / "warehouse.rs").read_text()
    src_bl = (bl / "main.blood").read_text()
    for edit in ("leaf-edit", "core-edit"):
        if edit == "leaf-edit":
            new_rs = src_rs.replace("None => 10,", "None => 11,")
            new_bl = src_bl.replace("else { 10 }", "else { 11 }")
        else:
            # semantics-preserving refactor inside the function that holds the borrow
            new_rs = src_rs.replace("c.restock(i, floor - c.stock[i]);",
                                    "let need = floor - c.stock[i];\n            c.restock(i, need);")
            new_bl = src_bl.replace("c.restock(i, floor - c.stock[i])",
                                    "let need = floor - c.stock[i]\n            c.restock(i, need)")
        for impl, kind in (("rust-clone", "check"), ("blood", "check")):
            times = []
            for i in range(3):
                # alternate content so each run sees a real edit
                (rs / "warehouse.rs").write_text(new_rs if i % 2 == 0 else src_rs)
                (bl / "main.blood").write_text(new_bl if i % 2 == 0 else src_bl)
                if impl == "rust-clone":
                    r = lab.run(f"loop-{edit}-{impl}-{i}", ["rustc", "--edition", "2021", "--emit=metadata", "--cfg",
                                                            'variant="clone"', "warehouse.rs", "-o", "wh.rmeta"], cwd=rs)
                else:
                    r = lab.run(f"loop-{edit}-{impl}-{i}", ["blood", "check"], cwd=bl, timeout=120)
                times.append(r.wall_ms)
            lab.row(step="dev-loop-" + edit, impl=impl, verb=kind, median_ms=round(median(times)),
                    runs=[round(t) for t in times])
        # full test verdict after the edit
        (rs / "warehouse.rs").write_text(new_rs)
        (bl / "main.blood").write_text(new_bl)
        t0 = lab.run(f"loop-{edit}-rust-test", ["sh", "-c", "rustc --edition 2021 --test --cfg 'variant=\"clone\"' warehouse.rs -o wht && ./wht"], cwd=rs)
        t1 = lab.run(f"loop-{edit}-blood-test", ["blood", "test"], cwd=bl, timeout=120)
        lab.row(step="dev-loop-" + edit + "-tests", impl="rust-clone(rustc --test + run)", ok=t0.ok, wall_ms=round(t0.wall_ms))
        lab.row(step="dev-loop-" + edit + "-tests", impl="blood test", ok=t1.ok, wall_ms=round(t1.wall_ms))
        (rs / "warehouse.rs").write_text(src_rs)
        (bl / "main.blood").write_text(src_bl)

    # ---------- lifetime-annotation burden (tokens), counted by simple regex on the sources
    import re
    for impl, text in [("rust-clone", src_rs), ("blood", src_bl)]:
        text = "\n".join(re.sub(r"//.*$", "", l) for l in text.splitlines())
        lab.row(step="annotations", impl=impl, lifetime_params=len(re.findall(r"'[a-z_]+\b(?!')", text)),
                view_keywords=len(re.findall(r"\bview\b", text)), mut_markers=len(re.findall(r"\bmut\b", text)),
                loc=len([l for l in text.splitlines() if l.strip() and not l.strip().startswith("//")]))
    lab.save()
    print("differential:", lab.facts["differential_agree"])
    for r in lab.rows:
        if r["step"] in ("build", "test", "allocs", "run-100k-rows") or r["step"].startswith("dev-loop"):
            print(r)


if __name__ == "__main__":
    main(sys.argv[1])
