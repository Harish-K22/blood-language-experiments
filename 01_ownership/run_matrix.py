"""Experiment 1a - borrow-acceptance matrix (Rust 1.75 vs Blood 0.0.28).

usage (inside WSL, toolchain env sourced):  python3 run_matrix.py <workdir>
Materialises each case from cases.py as real files, compiles it with both toolchains,
runs whatever was accepted, and writes matrix.csv / matrix.json next to the logs.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, blood_pkg, first_diag, rust_diag, tool_versions  # noqa: E402
import cases as C  # noqa: E402


def verdict_class(verdict, safe):
    if verdict == "ACCEPT":
        return "ok" if safe else "UNSOUND-ACCEPT"
    return "false-positive" if safe else "ok"


def main(work):
    work = Path(work)
    work.mkdir(parents=True, exist_ok=True)
    lab = Lab("matrix", work)
    tool_versions(lab)
    for c in C.CASES:
        d = work / "matrix" / c["id"]
        (d / "rust").mkdir(parents=True, exist_ok=True)
        (d / "blood").mkdir(parents=True, exist_ok=True)
        if c["rs"]:
            (d / "rust" / "main.rs").write_text(c["rs"])
        (d / "blood" / "main.blood").write_text(c["blood"])
        blood_pkg(d / "blood", c["id"].split("_")[0])
        row = dict(id=c["id"], title=c["title"], safe=c["safe"])

        # ---- Rust
        if not c["rs"]:
            row.update(rust="n/a", rust_class="n/a")
            r = None
        else:
            r = lab.run(f"{c['id']}-rustc", ["rustc", "--edition", "2021", "-o", "bin", "main.rs"], cwd=d / "rust")
            row["rust_build_ms"] = round(r.wall_ms, 1)
        if r is None:
            pass
        elif r.ok:
            row["rust"] = "ACCEPT"
            o = lab.run(f"{c['id']}-rust-run", ["./bin"], cwd=d / "rust", timeout=20)
            row["rust_out"] = (o.text().strip() or o.etext().strip()[:80]).replace("\n", " | ")[:100]
            row["rust_rc"] = o.rc
        else:
            code, msg = rust_diag(r.etext())
            row.update(rust="REJECT", rust_code=code, rust_msg=msg)
        if r is not None:
            row["rust_class"] = verdict_class(row["rust"], c["safe"])

        # ---- extra Rust variants
        for name, src in c["rs_extra"].items():
            vd = d / f"rust_{name}"
            vd.mkdir(exist_ok=True)
            (vd / "main.rs").write_text(src.lstrip("\n"))
            rv = lab.run(f"{c['id']}-rustc-{name}", ["rustc", "--edition", "2021", "-o", "bin", "main.rs"], cwd=vd)
            code, msg = rust_diag(rv.etext())
            row[f"rust_{name}"] = "ACCEPT" if rv.ok else f"REJECT {code}"
            row[f"rust_{name}_msg"] = msg

        # ---- Blood
        b = lab.run(f"{c['id']}-blood-build", ["blood", "build", "--release", "-o", "app"], cwd=d / "blood", timeout=180)
        row["blood_build_ms"] = round(b.wall_ms, 1)
        if b.ok:
            row["blood"] = "ACCEPT"
            o = lab.run(f"{c['id']}-blood-run", ["./app"], cwd=d / "blood", timeout=20)
            row["blood_out"] = (o.text().strip() or o.etext().strip()[:80]).replace("\n", " | ")[:100]
            row["blood_rc"] = o.rc
        else:
            code, msg = first_diag(b.etext() + b.text())
            row.update(blood="REJECT", blood_code=code, blood_msg=msg)
        row["blood_class"] = verdict_class(row["blood"], c["safe"])
        lab.row(**row)
        print(f"{c['id']:36s} rust={row['rust']:6s} {row.get('rust_code',''):6s} "
              f"blood={row['blood']:6s} {row.get('blood_code',''):22s} {row['rust_class']}/{row['blood_class']}", flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
