"""Compare two result trees (the recorded run and a fresh re-run) on everything that should be
deterministic: verdicts, diagnostic codes, exit codes, differential agreement, counts. Timings and
inherently flaky counts get a tolerance and are reported, not failed.
usage: python tools/compare_runs.py <recorded_lab_dir> <fresh_lab_dir>
"""
import csv
import sys
from pathlib import Path


def rows(root, name):
    p = Path(root) / "results" / name / f"{name}.csv"
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def pick(r, keys):
    return {k: r.get(k, "") for k in keys}


def main(a, b):
    diffs, notes = [], []

    def cmp(name, keyf, fields, tolerant=()):
        ra = {keyf(r): r for r in rows(a, name)}
        rb = {keyf(r): r for r in rows(b, name)}
        for k in sorted(set(ra) | set(rb)):
            if k not in ra or k not in rb:
                diffs.append(f"{name}: row {k} only in {'recorded' if k in ra else 'fresh'}")
                continue
            for f in fields:
                if ra[k].get(f, "") != rb[k].get(f, ""):
                    diffs.append(f"{name}: {k}.{f}: recorded={ra[k].get(f, '')!r} fresh={rb[k].get(f, '')!r}")
            for f, tol in tolerant:
                try:
                    x, y = float(ra[k].get(f, "").split("/")[0]), float(rb[k].get(f, "").split("/")[0])
                except ValueError:
                    continue
                if abs(x - y) > tol:
                    notes.append(f"{name}: {k}.{f}: recorded={ra[k].get(f)} fresh={rb[k].get(f)} (outside tolerance {tol})")

    cmp("matrix", lambda r: r["id"], ["safe", "rust", "rust_code", "blood", "blood_code", "rust_class", "blood_class", "rust_out", "blood_out"])
    cmp("app", lambda r: (r["step"], r.get("impl", ""), r.get("case", ""), r.get("corpus", "")),
        ["ok", "diag", "agree", "stderr"])
    cmp("drift", lambda r: (r["step"], r["edit"]), ["ok", "diag", "where", "sig_digest", "stage"])
    cmp("extras", lambda r: r["case"], ["accepted"])
    cmp("effects", lambda r: r["mutant"], ["blood_verdict", "blood_diag"],
        tolerant=[("py_pass", 3)])
    cmp("sched", lambda r: (r["step"], r.get("test", ""), r.get("engine", "")),
        ["ok", "found", "seed", "assertion", "reproduced"])
    cmp("hazards", lambda r: r["id"], ["c_plain_rc", "c_san_rc", "blood", "blood_code", "blood_rc", "blood_run"])
    cmp("verify", lambda r: (r["step"], r.get("impl", "")),
        ["matches_oracle", "correct_errors", "wrong_errors_EMFILE", "summary", "ok"])
    cmp("bench", lambda r: (r["step"], r.get("impl", ""), r.get("kernel", "")),
        ["agree", "result", "ok"], tolerant=[("median_ms", 1e9)])
    cmp("interop", lambda r: r["step"], ["ok", "rc", "output"])

    # timing ratios: report anything that moved by more than 35 %
    ka = {(r["impl"], r["kernel"]): float(r["median_ms"]) for r in rows(a, "bench") if r["step"] == "kernel-time"}
    kb = {(r["impl"], r["kernel"]): float(r["median_ms"]) for r in rows(b, "bench") if r["step"] == "kernel-time"}
    for k in ka:
        if k in kb and abs(kb[k] / ka[k] - 1) > 0.35:
            notes.append(f"bench timing moved >35%: {k}: {ka[k]} -> {kb[k]} ms")

    print(f"deterministic differences: {len(diffs)}")
    for d in diffs:
        print("  DIFF", d)
    print(f"notes (tolerance exceeded, not failures): {len(notes)}")
    for n in notes:
        print("  note", n)
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
