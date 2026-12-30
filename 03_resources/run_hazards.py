"""Experiment 3a - resource/memory hazards: C (plain, sanitizers) vs Blood 0.0.28.
usage: python3 run_hazards.py <workdir>
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from lablib import Lab, blood_pkg, first_diag, tool_versions  # noqa: E402
import hazards as H  # noqa: E402

PLAIN = ["gcc", "-std=c17", "-Wall", "-Wextra", "-O2"]
SAN = ["gcc", "-std=c17", "-g", "-O1", "-fsanitize=address,undefined", "-fno-omit-frame-pointer"]


def first_line(*texts):
    for t in texts:
        for l in t.splitlines():
            if l.strip():
                return l.strip()[:170]
    return ""


def main(work):
    work = Path(work)
    lab = Lab("hazards", work)
    tool_versions(lab)
    env_san = {"ASAN_OPTIONS": "detect_leaks=1:abort_on_error=0:detect_stack_use_after_return=0",
               "UBSAN_OPTIONS": "print_stacktrace=0:halt_on_error=1"}
    for c in H.CASES:
        d = work / "cases" / c["id"]
        (d / "c").mkdir(parents=True, exist_ok=True)
        (d / "blood").mkdir(parents=True, exist_ok=True)
        (d / "c" / "main.c").write_text(c["c"])
        (d / "blood" / "main.blood").write_text(c["blood"])
        blood_pkg(d / "blood", c["id"].split("_")[0])
        row = dict(id=c["id"], title=c["title"])

        b = lab.run(f"{c['id']}-gcc", PLAIN + ["-o", "plain", "main.c"], cwd=d / "c")
        warn = [l for l in b.etext().splitlines() if "warning:" in l]
        row["c_warnings"] = len(warn)
        row["c_first_warning"] = re.sub(r"^.*warning: ", "", warn[0])[:140] if warn else ""
        r = lab.run(f"{c['id']}-c-plain-run", ["./plain"], cwd=d / "c", timeout=20)
        row["c_plain_rc"] = r.rc
        row["c_plain"] = first_line(r.text(), r.etext())
        s = lab.run(f"{c['id']}-gcc-san", SAN + ["-o", "san", "main.c"], cwd=d / "c")
        rs = lab.run(f"{c['id']}-c-san-run", ["./san"], cwd=d / "c", env=env_san, timeout=60)
        row["c_san_rc"] = rs.rc
        m = re.search(r"(ERROR: \w+Sanitizer: [^\n]*|runtime error: [^\n]*)", rs.etext())
        row["c_san"] = (m.group(1)[:150] if m else first_line(rs.text()))

        bb = lab.run(f"{c['id']}-blood-build", ["blood", "build", "--release", "-o", "app"], cwd=d / "blood", timeout=200)
        if bb.ok:
            br = lab.run(f"{c['id']}-blood-run", ["./app"], cwd=d / "blood", timeout=20)
            row.update(blood="ACCEPTED", blood_rc=br.rc,
                       blood_run=first_line(br.text(), br.etext()))
        else:
            code, msg = first_diag(bb.etext() + bb.text())
            row.update(blood="REFUSED", blood_code=code, blood_msg=msg[:160])
        lab.row(**row)
        print(f"{c['id']:42s} c-warn={row['c_warnings']} plain(rc={row['c_plain_rc']}) san(rc={row['c_san_rc']}) "
              f"blood={row['blood']} {row.get('blood_code', '')} {row.get('blood_run', '')}", flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
