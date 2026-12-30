"""Experiment 1c - contract drift: edit a callee's BODY (never its signature), re-check the caller.

Blood infers what a callee may write; Rust spells it in the signature. So:
  * Blood: a body edit can break a caller in another package while `blood show --sig` is unchanged.
  * Rust:  the same intent needs a signature change (visible in a diff), and the error lands in the
           library author's own edit, not in a downstream crate.
usage: python3 run_drift.py <workdir>
"""
import hashlib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, first_diag, median, rust_diag, tool_versions  # noqa: E402

HERE = Path(__file__).resolve().parent


def sig_digest(lab, cwd, label):
    r = lab.run(label, ["blood", "map", "--sig", "catalog.*"], cwd=cwd)
    return hashlib.sha256(r.out).hexdigest()[:12], r.text()


def main(work):
    work = Path(work)
    lab = Lab("drift", work)
    tool_versions(lab)
    ws = work / "blood"
    shutil.copytree(HERE / "drift" / "blood", ws)
    lib = ws / "catalog_lib" / "catalog.blood"
    base = lib.read_text()

    edits = {
        "E0-baseline": base,
        "E1-body-writes-names (same field the app views)": base.replace(
            "    c.stock[i] += n\n", '    c.stock[i] += n\n    c.names[i] = "RESTOCKED"\n'),
        "E2-body-refactor (same footprint)": base.replace(
            "    c.stock[i] += n\n", "    let m = n\n    c.stock[i] += m\n"),
        "E3-body-also-writes-audit (a third field)": base.replace(
            "    c.stock[i] += n\n", '    c.stock[i] += n\n    c.audit.push("restocked")\n'),
        "E4-body-calls-helper-that-writes-names": base.replace(
            "    c.stock[i] += n\n", "    c.stock[i] += n\n    Catalog.tidy(mut c, i)\n") +
            '\npub fn Catalog.tidy(mut c: Catalog, i: u64) { c.names[i] = "tidy" }\n',
    }
    digests = {}
    for name, src in edits.items():
        lib.write_text(src)
        d, sigtext = sig_digest(lab, ws, f"sig-{name[:2]}")
        digests[name[:2]] = d
        times, last = [], None
        for k in range(3):
            # touch the file so the checker must look again (content identical on k>0 => cache hit)
            r = lab.run(f"check-{name[:2]}-{k}", ["blood", "check"], cwd=ws, timeout=120)
            times.append(r.wall_ms)
            last = r
        code, msg = first_diag(last.etext() + last.text())
        where = ""
        for line in (last.etext() + last.text()).splitlines():
            if " at " in line and ".blood:" in line:
                where = line[line.rfind(" at ") + 4:].strip()
                break
        lab.row(step="blood", edit=name, ok=last.ok, diag=code, where=where,
                sig_digest=d, first_check_ms=round(times[0]), repeat_check_ms=round(median(times[1:])),
                msg=msg[:160])
    lab.facts["blood_signature_digests"] = digests

    # ---------------- Rust: two crates built with rustc
    rs = work / "rust"
    shutil.copytree(HERE / "drift" / "rust", rs)
    libsrc = (rs / "catalog_lib.rs").read_text()

    def build(tag):
        a = lab.run(f"rust-lib-{tag}", ["rustc", "--edition", "2021", "--crate-type=lib", "catalog_lib.rs"], cwd=rs)
        if not a.ok:
            code, msg = rust_diag(a.etext())
            return dict(stage="lib", ok=False, diag=code, msg=msg)
        b = lab.run(f"rust-app-{tag}", ["rustc", "--edition", "2021", "--extern", "catalog_lib=libcatalog_lib.rlib",
                                         "-L", ".", "report_app.rs", "-o", "app"], cwd=rs)
        if not b.ok:
            code, msg = rust_diag(b.etext())
            return dict(stage="app", ok=False, diag=code, msg=msg)
        return dict(stage="app", ok=True, diag="", msg="")

    rust_edits = {
        "R0-baseline": libsrc,
        "R1-body-refactor (same signature)": libsrc.replace("    stock[i] += n;\n", "    let m = n;\n    stock[i] += m;\n"),
        "R2-body-tries-to-write-names (no such access)": libsrc.replace(
            "    stock[i] += n;\n", '    stock[i] += n;\n    names[i] = "RESTOCKED".to_string();\n'),
        "R3-signature-grows-names (the honest way)": libsrc.replace(
            "pub fn restock(stock: &mut [u64], i: usize, n: u64) {\n    stock[i] += n;\n",
            "pub fn restock(stock: &mut [u64], names: &mut Vec<String>, i: usize, n: u64) {\n"
            '    stock[i] += n;\n    names[i] = "RESTOCKED".to_string();\n'),
    }
    for name, src in rust_edits.items():
        (rs / "catalog_lib.rs").write_text(src)
        res = build(name[:2])
        sigline = [l for l in src.splitlines() if l.startswith("pub fn restock(")][0]
        lab.row(step="rust", edit=name, signature=sigline, **res)
    lab.save()
    for r in lab.rows:
        print({k: v for k, v in r.items() if k not in ("msg",)})


if __name__ == "__main__":
    main(sys.argv[1])
