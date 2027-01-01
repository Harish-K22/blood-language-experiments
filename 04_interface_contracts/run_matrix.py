"""Experiment 4b - the test matrix: 20 library edits, each judged four ways.

For every edit of the library we record (1) the textual signature listing as `blood map --sig` prints it,
(2) the proposed ownership-aware contract and its fingerprint, (3) the semantic diff against the unmodified
library, (4) what the downstream package's compiler verdict actually is, per call site.
usage: python3 run_matrix.py <workdir>
"""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403
from variants import VARIANTS  # noqa: E402

HERE = Path(__file__).resolve().parent


def main(work):
    work = Path(work)
    lab = Lab("matrix", work)
    tool_versions(lab)
    base_text = (HERE / "fixtures/matrix/lib/catalog.blood").read_text()
    base_contract = None
    base_app = None
    rows = []
    for v in VARIANTS:
        tag = v["id"]
        ws = work / "ws" / tag
        shutil.copytree(HERE / "fixtures/matrix", ws)
        new_text = v["edit"](base_text)
        (ws / "lib/catalog.blood").write_text(new_text)
        env, cdir = cache_env(tag)
        whole, per_fn, listing_text = X.fn_digest_table(lab, ws, tag, "catalog")
        contract, text, meta = X.extract_contract(lab, ws, tag, "catalog_lib", "catalog", env=env)
        warm = lab.run(f"{tag}-check-warm", ["blood", "--all-errors", "check"], cwd=ws, env=env, timeout=300)
        drop_cache(cdir)
        app_ref = X.app_verdicts(text, "report_app")
        lib_diag = X.lib_errors(text, "catalog_lib")
        outdir = work / "artifacts" / tag
        outdir.mkdir(parents=True)
        F.save(outdir / "contract.json", contract)
        (outdir / "catalog.blood").write_text(new_text)
        (outdir / "blood_check_output.txt").write_text(text)
        (outdir / "blood_map_sig.txt").write_text(listing_text)
        if tag == "V00":
            base_contract, base_app, base_per_fn, base_whole = contract, app_ref, per_fn, whole
        events = F.diff_contracts(base_contract, contract)
        (outdir / "semantic_diff_vs_V00.txt").write_text(F.render_diff(events))
        changed_fns = sorted({e["function"] for e in events})
        own_changed = sorted({e["function"] for e in events if e["kind"] in ("may_change", "result_borrows")})
        sig_changed_text = sorted(n for n in per_fn if base_per_fn.get(n) != per_fn[n]) + sorted(set(base_per_fn) - set(per_fn))
        site = first_site(text, "app")
        known = list(contract["functions"])
        row = dict(
            id=tag, title=v["title"], hypothesis_contract_changes=v["contract_changes"],
            hypothesis_functions=";".join(v["functions"]), hypothesis_kind=v["kind"],
            lib_compiles=contract["lib_compiles"], lib_diag=(lib_diag[0][:160] if lib_diag else ""),
            app_refused=";".join(sorted(app_ref)), app_newly_refused=";".join(sorted(set(app_ref) - set(base_app))),
            app_diag_codes=";".join(sorted(set(app_ref.values()))),
            listing_digest=whole, listing_digest_changed=whole != base_whole,
            textual_sig_changed_functions=";".join(sig_changed_text),
            fingerprint=contract["package_fingerprint"][:16],
            fingerprint_changed=contract["package_fingerprint"] != base_contract["package_fingerprint"],
            signature_only_fp_changed=contract["signature_only_fingerprint"] != base_contract["signature_only_fingerprint"],
            diff_functions=";".join(changed_fns), diff_ownership_functions=";".join(own_changed),
            controls_ok=contract["controls_ok"], probe_count=contract["probe_count"],
            cold_check_ms=meta["check_ms"], warm_check_ms=round(warm.wall_ms),
            callee_at_failure_site=callee_at(ws / "app", (site[0].split("/", 1)[1] if site[0] else None, site[1]), known) if site[0] else "",
        )
        row["hypothesis_matches_fingerprint"] = (row["fingerprint_changed"] == v["contract_changes"])
        row["hypothesis_matches_functions"] = (sorted(changed_fns) == sorted(v["functions"]))
        row["downstream_broken"] = bool(set(app_ref) - set(base_app)) or not contract["lib_compiles"]
        row["callee_in_semantic_diff"] = (row["callee_at_failure_site"] in changed_fns) if row["callee_at_failure_site"] else ""
        rows.append(row)
        lab.row(**row)
        print(f"{tag:5s} fp_changed={str(row['fingerprint_changed']):5s} hyp={str(v['contract_changes']):5s} "
              f"listing_changed={str(row['listing_digest_changed']):5s} downstream_new_refusals={row['app_newly_refused'] or '-'} "
              f"diff={row['diff_functions'] or '-'}", flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
