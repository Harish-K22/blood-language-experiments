"""Cut the Medium-ready snippets out of the verified sources and prove they are verbatim.

Code snippets are taken between `snippet:NAME` / `end-snippet` marker lines (the marker lines are
dropped), or whole files, or line ranges of recorded program output. For every snippet we check:
  1. the extracted text is non-empty and appears verbatim in its source file;
  2. the evidence rows that say the *source* built / tested / agreed exist in results/*.csv and passed.
Run from anywhere:  python tools/make_snippets.py   (Windows or Linux, standard library only)
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
OUT = LAB / "snippets"


def S(name, title, lang, src, marker=None, lines=None, evidence=(), note=""):
    return dict(name=name, title=title, lang=lang, src=src, marker=marker, lines=lines, evidence=evidence, note=note)


M = "results/matrix/matrix"
SNIPPETS = [
    # ---- 1. Rust vs Blood: ownership and lifetime inference
    S("01-blood-report", "Blood: hold a label while helpers run (accepted)", "blood",
      "01_ownership/app/blood/main.blood", marker="report",
      evidence=[("app", dict(step="build", impl="blood", ok="True")), ("app", dict(step="test", impl="blood", ok="True")),
                ("app", dict(step="differential", agree="True"))]),
    S("02-rust-report-naive", "Rust: the direct translation (refused, E0502)", "rust",
      "01_ownership/app/rust/warehouse.rs", marker="report_naive",
      evidence=[("app", dict(step="build", impl="rust-naive", ok="False", diag="E0502"))]),
    S("03-rust-report-clone", "Rust workaround 1: clone the label", "rust",
      "01_ownership/app/rust/warehouse.rs", marker="report_clone",
      evidence=[("app", dict(step="build", impl="rust-clone", ok="True")), ("app", dict(step="test", impl="rust-clone", ok="True"))]),
    S("04-rust-report-split", "Rust workaround 2: helpers take the column, not the struct", "rust",
      "01_ownership/app/rust/warehouse.rs", marker="report_split",
      evidence=[("app", dict(step="build", impl="rust-split", ok="True")), ("app", dict(step="test", impl="rust-split", ok="True"))]),
    S("05-blood-sibling-field", "Blood: a view of one field survives a helper that writes another", "blood",
      f"{M}/c02_helper_sibling_field/blood/main.blood",
      evidence=[("matrix", dict(id="c02_helper_sibling_field", blood="ACCEPT", rust="REJECT"))]),
    S("06-blood-branch-return", "Blood: return a view in one branch, mutate in the other (accepted)", "blood",
      f"{M}/c13_branch_return_then_mutate/blood/main.blood",
      evidence=[("matrix", dict(id="c13_branch_return_then_mutate", blood="ACCEPT", rust="REJECT"))]),
    S("07-rust-branch-return", "Rust: the same function (refused, E0502)", "rust",
      f"{M}/c13_branch_return_then_mutate/rust/main.rs",
      evidence=[("matrix", dict(id="c13_branch_return_then_mutate", rust="REJECT"))]),
    S("08-blood-drift-diagnostic", "Blood: what the downstream author sees after the library edit", "text",
      "results/drift/logs/check-E1-2.err", lines=(1, 10),
      evidence=[("drift", dict(step="blood", ok="False", diag="live_view"))],
      note="recorded output of `blood check`; the library's printed signatures were byte-identical before and after"),
    S("09-blood-narrowing-refused", "Blood: narrowing a returned view's origin passes `access`, fails in the verifier", "blood",
      f"{M}/c08c_inferred_narrow_origin/blood/main.blood",
      evidence=[("matrix", dict(id="c08c_inferred_narrow_origin", blood="REJECT", blood_code="lower:LenderKilled"))]),
    # ---- 2. Python vs Blood: typed effects and deterministic testing
    S("10-blood-service", "Blood: a service and a layer", "blood", "02_effects/blood/main.blood", marker="service",
      evidence=[("effects", dict(mutant="M0-baseline", blood_ok="True"))]),
    S("11-blood-relay", "Blood: the relay; every dependency is in `needs`", "blood", "02_effects/blood/main.blood", marker="relay",
      evidence=[("effects", dict(mutant="M0-baseline", blood_ok="True"))]),
    S("12-python-relay", "Python: the same relay with injected dependencies", "python", "02_effects/python/relay.py", marker="relay",
      evidence=[("effects", dict(mutant="M0-baseline", py_pass="24/24"))]),
    S("13-blood-hidden-effect-refused", "Blood: a pure helper that grows a clock read is refused", "text",
      "results/effects/logs/blood-M1-clock-test.err", lines=(r"rejected service_wiring", 4),
      evidence=[("effects", dict(mutant="M1-clock", blood_diag="service_wiring"))],
      note="recorded output of `blood test` on the M1 mutant"),
    S("14-blood-property-shrink", "Blood: a failing property, shrunk, with a replay command", "text",
      "results/sched/logs/property-seeds.err", lines=(r"fail cases=", 5),
      evidence=[("sched", dict(step="replay", reproduced="True"))]),
    S("15-blood-native-refusal", "Blood: the native engine refuses to fake a deterministic scheduler", "text",
      "results/sched/logs/responds-native.err", lines=(r"^refused sched", 1),
      evidence=[("sched", dict(step="scheduler", engine="native", ok="False"))]),
    S("22-rust-e0502-output", "Rust: what the naive warehouse report is refused with", "text",
      "results/app/logs/rust-naive-build.err", lines=(1, 11),
      evidence=[("app", dict(step="build", impl="rust-naive", diag="E0502"))]),
    # ---- 3. C vs Blood: resource management and native execution
    S("23-blood-linear-fd-refusal", "Blood: a path that forgets to close the descriptor does not compile", "text",
      "results/hazards/logs/r1_fd_leak_on_error_path-blood-build.err", lines=(1, 9),
      evidence=[("hazards", dict(id="r1_fd_leak_on_error_path", blood="REFUSED", blood_code="linear_not_consumed"))]),
    S("24-asan-use-after-free", "C: AddressSanitizer on the use-after-free", "text",
      "results/hazards/logs/r4_heap_use_after_free-c-san-run.err", lines=(1, 4),
      evidence=[("hazards", dict(id="r4_heap_use_after_free", blood="REFUSED", c_san_rc="1"))]),
    S("25-blood-bounds-trap", "Blood: the out-of-bounds write is a deterministic trap (exit 101)", "text",
      "results/hazards/logs/r6_heap_overflow_write-blood-run.err", lines=(1, 1),
      evidence=[("hazards", dict(id="r6_heap_overflow_write", blood="ACCEPTED", blood_rc="101"))]),
    S("16-blood-verify-file", "Blood: stream a file; the descriptor is released on every path", "blood",
      "03_resources/blood/verify/main.blood", marker="verify_file",
      evidence=[("verify", dict(step="functional", impl="blood", matches_oracle="True")), ("verify", dict(step="blood-tests", ok="True"))]),
    S("17-c-verify-file-leaky", "C: the same function with two early returns that leak", "c",
      "03_resources/c/verify.c", marker="verify_file_c_leaky",
      evidence=[("verify", dict(step="fd-limit-64", impl="c-leaky", wrong_errors_EMFILE="240"))]),
    S("18-c-verify-file-goto", "C: the same function with goto cleanup", "c",
      "03_resources/c/verify.c", marker="verify_file_c_goto",
      evidence=[("verify", dict(step="functional", impl="c-goto", matches_oracle="True"))]),
    S("19-c-stale-descriptor", "C: a stale descriptor silently reads another file", "c",
      "results/hazards/cases/r3_stale_descriptor_reads_other_file/c/main.c",
      evidence=[("hazards", dict(id="r3_stale_descriptor_reads_other_file", blood="REFUSED", blood_code="use_after_move"))]),
    S("20-blood-kernels", "Blood: the three benchmark kernels", "blood", "03_resources/blood/bench/main.blood", marker="kernels",
      evidence=[("bench", dict(step="cross-check", kernel="hist", agree="True"))]),
    S("21-blood-export", "Blood: a function a C program can call", "blood", "03_resources/interop/crc/crc.blood", marker="export",
      evidence=[("interop", dict(step="run", rc="0"))]),
]


def load_csv(name):
    p = LAB / "results" / name / f"{name}.csv"
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def norm(text):
    """Recorded output is shortened for publication: the scratch-directory prefix and the home directory
    are dropped. This is the only edit applied to a `.txt` snippet; code snippets are never touched."""
    text = re.sub(r"/home/[^/\s]+/blood-lab/out/[^/\s]+/", "", text)
    return re.sub(r"/home/[^/\s]+", "~", text)


def extract(sn):
    src = LAB / sn["src"]
    text = src.read_text(encoding="utf-8", errors="replace")
    if sn["lang"] == "text":
        text = norm(text)
    lines = text.splitlines()
    if sn["marker"]:
        start = next(i for i, l in enumerate(lines) if re.search(r"snippet:" + re.escape(sn["marker"]) + r"\b", l))
        end = next(i for i in range(start + 1, len(lines)) if "end-snippet" in lines[i])
        body = lines[start + 1:end]
        first = start + 2
    elif sn["lines"] and isinstance(sn["lines"][0], str):
        pattern, count = sn["lines"]  # start at the first line matching `pattern`, take `count` lines
        a = next(i for i, l in enumerate(lines) if re.search(pattern, l))
        body, first = lines[a:a + count], a + 1
    elif sn["lines"]:
        a, b = sn["lines"]
        body, first = lines[a - 1:b], a
    else:
        body, first = lines, 1
    while body and not body[0].strip():
        body.pop(0)
        first += 1
    while body and not body[-1].strip():
        body.pop()
    return "\n".join(body) + "\n", first, text


def main():
    OUT.mkdir(exist_ok=True)
    for old in OUT.glob("*"):
        old.unlink()
    ext = {"blood": "blood", "rust": "rs", "python": "py", "c": "c", "text": "txt"}
    cache, report, problems = {}, [], []
    for sn in SNIPPETS:
        try:
            body, first, full = extract(sn)
        except (StopIteration, FileNotFoundError) as e:
            problems.append(f"{sn['name']}: cannot extract ({type(e).__name__}: {sn['src']})")
            continue
        if not body.strip() or body.strip() not in full:
            problems.append(f"{sn['name']}: extracted text is empty or not verbatim in {sn['src']}")
            continue
        ev_ok = []
        for csvname, want in sn["evidence"]:
            rows = cache.setdefault(csvname, load_csv(csvname))
            hit = [r for r in rows if all(str(r.get(k, "")) == v for k, v in want.items())]
            ev_ok.append(bool(hit))
            if not hit:
                problems.append(f"{sn['name']}: evidence missing in {csvname}.csv: {want}")
        fname = f"{sn['name']}.{ext[sn['lang']]}"
        (OUT / fname).write_text(body, encoding="utf-8", newline="\n")
        nlines = len(body.splitlines())
        report.append(dict(file=fname, title=sn["title"], source=sn["src"], from_line=first, lines=nlines,
                           sha256=hashlib.sha256(body.encode()).hexdigest()[:16], evidence_rows_found=ev_ok, note=sn["note"]))
    idx = ["# Medium-ready snippets", "",
           "Every file here is cut **verbatim** from a source file that was compiled and tested in this lab "
           "(or, for `.txt`, from a recorded log). `tools/make_snippets.py` regenerates them and fails if a snippet is "
           "empty, not verbatim in its source, or if the evidence rows for its source (build, tests, differential "
           "agreement, recorded refusal) are missing from `results/`.", "",
           "| file | what it shows | source | lines | evidence |", "|---|---|---|---|---|"]
    for r in report:
        idx.append(f"| `{r['file']}` | {r['title']} | `{r['source']}` from line {r['from_line']} | {r['lines']} | "
                   f"{'all ' + str(len(r['evidence_rows_found'])) + ' rows found' if all(r['evidence_rows_found']) else 'MISSING'} |")
    idx += ["", "Notes:", "",
            "- `.txt` snippets are recorded program output. The only edit is shortening the scratch-directory prefix and the home "
            "directory in file paths (`/home/<user>/blood-lab/out/<run>/` is removed, `/home/<user>` becomes `~`)."]
    idx += [f"- `{r['file']}`: {r['note']}" for r in report if r["note"]]
    (OUT / "INDEX.md").write_text("\n".join(idx) + "\n", encoding="utf-8")
    (OUT / "verification.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    print(f"{len(report)} snippets written, {len(problems)} problems")
    for p in problems:
        print("PROBLEM:", p)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
