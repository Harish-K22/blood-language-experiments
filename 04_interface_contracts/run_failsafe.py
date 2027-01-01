"""Experiment 4f - the extractor must fail closed.

Each case makes the probe run untrustworthy in a different way and checks that (1) the API raises ExtractionError,
(2) the CLI exits 3 and writes nothing, (3) with --allow-incomplete the artifact is marked incomplete, carries no
fingerprint, and `diff` refuses it (exit 2). Case F0 is the healthy control and must succeed.

F1 the library does not compile (a genuine type error in the library)
F2 `blood check` silently "succeeds" (exit 0, `ok: check`): the positive control is not refused
F3 `blood check` crashes with output that cannot be interpreted
F4 the refusal summary count does not match the diagnostics (truncated or altered output)
F5 the positive control line disappears from otherwise normal output

F2-F5 wrap the real `blood` in a shim that forwards everything except the output of `check`.
usage: python3 run_failsafe.py <workdir>
"""
import os
import shutil
import stat
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403

HERE = Path(__file__).resolve().parent
SHIM = """#!/bin/bash
case " $* " in *" check "*) ;; *) exec "$REAL_BLOOD" "$@" ;; esac
out=$("$REAL_BLOOD" "$@" 2>&1); rc=$?
case "$SHIM_MODE" in
  silent_ok)    echo "ok: check"; exit 0 ;;
  garbage)      echo "Segmentation fault (core dumped)"; exit 139 ;;
  miscount)     echo "$out" | sed -E 's/error: ([0-9]+) definition\\(s\\) refused/error: 999 definition(s) refused/'; exit $rc ;;
  drop_control) echo "$out" | grep -v "ctl_positive"; exit $rc ;;
  *)            echo "$out"; exit $rc ;;
esac
"""
CASES = [
    ("F0", "healthy control", None, None, "ok"),
    ("F1", "library does not compile", None, "lib_type_error", "the library does not compile"),
    ("F2", "check silently succeeds", "silent_ok", None, "probe controls failed"),
    ("F3", "check crashes, output uninterpretable", "garbage", None, "without a recognisable refusal summary"),
    ("F4", "refusal count does not match diagnostics", "miscount", None, "could be interpreted"),
    ("F5", "positive control missing from output", "drop_control", None, "probe controls failed"),
]


def main(work):
    work = Path(work)
    lab = Lab("failsafe", work)
    tool_versions(lab)
    shim_dir = work / "shim"
    shim_dir.mkdir()
    shim = shim_dir / "blood"
    shim.write_text(SHIM)
    shim.chmod(shim.stat().st_mode | stat.S_IEXEC)
    real = shutil.which("blood")
    base_text = (HERE / "fixtures/matrix/lib/catalog.blood").read_text()
    good_json = None
    for cid, title, mode, libedit, expect in CASES:
        ws = work / "ws" / cid
        shutil.copytree(HERE / "fixtures/matrix", ws)
        if libedit:
            (ws / "lib/catalog.blood").write_text(base_text.replace("    c.stock[i] += n\n", '    c.stock[i] += "not a number"\n'))
        cenv, cdir = cache_env(cid)
        env = dict(cenv)
        if mode:
            env.update(PATH=f"{shim_dir}:{os.environ['PATH']}", SHIM_MODE=mode, REAL_BLOOD=real)
        row = dict(id=cid, title=title)
        # (1) API
        try:
            contract, _, _ = X.extract_contract(lab, ws, cid, "catalog_lib", "catalog", env=env, strict=True)
            row.update(api="returned a contract", api_problems="", api_fingerprint=contract["package_fingerprint"][:16])
            if cid == "F0":
                good_json = contract
        except F.ExtractionError as e:
            row.update(api="ExtractionError", api_problems=" | ".join(e.problems), api_fingerprint="")
        drop_cache(cdir)
        # (2) CLI: a fresh copy of the workspace (extract adds a probes/ package to what it is given)
        ws2 = work / "ws_cli" / cid
        shutil.copytree(HERE / "fixtures/matrix", ws2)
        if libedit:
            (ws2 / "lib/catalog.blood").write_text(base_text.replace("    c.stock[i] += n\n", '    c.stock[i] += "not a number"\n'))
        cenv2, cdir2 = cache_env(cid + "cli")
        cli_env = dict(os.environ)
        cli_env.update(cenv2)
        if mode:
            cli_env.update(PATH=f"{shim_dir}:{os.environ['PATH']}", SHIM_MODE=mode, REAL_BLOOD=real)
        out_json = work / f"{cid}.json"
        def extract_cmd(ws_, out_, *extra):
            return [sys.executable, "-B", str(HERE / "src/ifacefp_cli.py"), "extract", "--ws", str(ws_), "--lib-pkg", "catalog_lib",
                    "--ns", "catalog", "--out", str(out_), *extra]
        p = subprocess.run(extract_cmd(ws2, out_json), env=cli_env, capture_output=True, text=True, timeout=300)
        row.update(cli_exit=p.returncode, cli_wrote_file=out_json.exists(), cli_stderr=" / ".join(p.stderr.split("\n")[:3]).strip()[:200])
        # (3) --allow-incomplete, then diff against the healthy artifact
        if cid != "F0":
            ws3 = work / "ws_cli3" / cid
            shutil.copytree(HERE / "fixtures/matrix", ws3)
            if libedit:
                (ws3 / "lib/catalog.blood").write_text(base_text.replace("    c.stock[i] += n\n", '    c.stock[i] += "not a number"\n'))
            inc = work / f"{cid}_incomplete.json"
            p2 = subprocess.run(extract_cmd(ws3, inc, "--allow-incomplete"), env=cli_env, capture_output=True, text=True, timeout=300)
            import json
            d = json.loads(inc.read_text()) if inc.exists() else {}
            good = work / "F0.json"
            p3 = subprocess.run([sys.executable, "-B", str(HERE / "src/ifacefp_cli.py"), "diff", str(good), str(inc)], capture_output=True, text=True) if good.exists() and inc.exists() else None
            row.update(incomplete_exit=p2.returncode, incomplete_flag=d.get("complete"), incomplete_fingerprint=d.get("package_fingerprint"),
                       diff_exit=(p3.returncode if p3 else ""), diff_message=(p3.stderr.strip().split("\n")[0][:120] if p3 else ""))
        drop_cache(cdir2)
        row["expected_problem_matches"] = expect in row["api_problems"] if cid != "F0" else row["api"] == "returned a contract"
        lab.row(**row)
        print(cid, title, "| API:", row["api"], "| CLI exit:", row["cli_exit"], "wrote:", row["cli_wrote_file"], "| incomplete:", row.get("incomplete_flag"),
              "fp:", row.get("incomplete_fingerprint"), "| diff exit:", row.get("diff_exit"), "| problems:", row["api_problems"][:110], flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
