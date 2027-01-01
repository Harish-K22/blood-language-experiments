"""Experiment 4a - reproduce the published two-package drift experiment (E0-E4) and look inside it.

Uses a byte-identical copy of the published fixtures (fixtures/drift_original) and the same five edits as
01_ownership/run_drift.py. For each case it records the exact edit, the textual signatures (whole-listing
digest AND per-function digest), the proposed contract, the library verdict and the downstream verdict.
usage: python3 run_repro.py <workdir>
"""
import csv
import difflib
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))
from harness import *  # noqa: E402,F401,F403

HERE = Path(__file__).resolve().parent
PUBLISHED = HERE.parent / "01_ownership" / "drift" / "blood"
PUBLISHED_CSV = HERE.parent / "results" / "drift" / "drift.csv"
BODY = "    c.stock[i] += n\n"

EDITS = {
    "E0": ("baseline", lambda b: b),
    "E1": ("body writes names (the column the app views)", lambda b: b.replace(BODY, BODY + '    c.names[i] = "RESTOCKED"\n')),
    "E2": ("body refactor, same footprint", lambda b: b.replace(BODY, "    let m = n\n    c.stock[i] += m\n")),
    "E3": ("body also writes audit", lambda b: b.replace(BODY, BODY + '    c.audit.push("restocked")\n')),
    "E4": ("body calls a new PUBLIC helper that writes names",
           lambda b: b.replace(BODY, BODY + "    Catalog.tidy(mut c, i)\n") + '\npub fn Catalog.tidy(mut c: Catalog, i: u64) { c.names[i] = "tidy" }\n'),
}


def main(work):
    work = Path(work)
    lab = Lab("repro", work)
    tool_versions(lab)
    # the fixtures must be byte-identical to the published ones
    same = all((HERE / "fixtures/drift_original" / p.relative_to(PUBLISHED)).read_bytes() == p.read_bytes()
               for p in PUBLISHED.rglob("*") if p.is_file())
    lab.facts["fixtures_identical_to_published"] = same
    published = {}
    if PUBLISHED_CSV.exists():
        for r in csv.DictReader(open(PUBLISHED_CSV, newline="", encoding="utf-8")):
            if r["step"] == "blood":
                published[r["edit"][:2]] = r
    base = (HERE / "fixtures/drift_original/catalog_lib/catalog.blood").read_text()
    base_contract = None
    for eid, (desc, edit) in EDITS.items():
        ws = work / "ws" / eid
        shutil.copytree(HERE / "fixtures/drift_original", ws)
        text = edit(base)
        (ws / "catalog_lib/catalog.blood").write_text(text)
        env, cdir = cache_env(eid)
        whole, per_fn, listing = X.fn_digest_table(lab, ws, eid, "catalog")
        contract, out, meta = X.extract_contract(lab, ws, eid, "catalog_lib", "catalog", env=env)
        warm = lab.run(f"{eid}-warm", ["blood", "--all-errors", "check"], cwd=ws, env=env, timeout=300)
        drop_cache(cdir)
        if eid == "E0":
            base_contract, base_per_fn = contract, per_fn
        events = F.diff_contracts(base_contract, contract)
        app_refused = X.app_verdicts(out, "report_app")
        outdir = work / "artifacts" / eid
        outdir.mkdir(parents=True)
        F.save(outdir / "contract.json", contract)
        (outdir / "library_edit.diff").write_text("".join(difflib.unified_diff(
            base.splitlines(True), text.splitlines(True), "catalog.blood (E0)", f"catalog.blood ({eid})")))
        (outdir / "blood_map_sig.txt").write_text(listing)
        (outdir / "blood_check_output.txt").write_text(out)
        (outdir / "semantic_diff_vs_E0.txt").write_text(F.render_diff(events))
        restock = "catalog.Catalog.restock"
        pub = published.get(eid, {})
        lab.row(
            id=eid, description=desc, lib_compiles=contract["lib_compiles"],
            downstream=("REFUSED" if app_refused else "builds"), downstream_codes=";".join(sorted(set(app_refused.values()))),
            downstream_site=X.lib_errors.__module__ and (next(iter(__import__("re").findall(r"at (report_app/main.blood:\d+:\d+)", out)), "")),
            listing_digest=whole, published_listing_digest=pub.get("sig_digest", ""),
            listing_digest_matches_published=(whole == pub.get("sig_digest", "")) if pub else "",
            restock_signature_text=next((l.strip() for l in listing.splitlines() if ".restock(" in l), ""),
            restock_signature_digest=per_fn.get(restock, ""),
            restock_signature_digest_unchanged=(per_fn.get(restock) == base_per_fn.get(restock)),
            functions_in_listing=len(per_fn), internal_compiler_fingerprint="not exposed by blood 0.0.28",
            restock_contract_hash=contract["functions"][restock]["hash"][:16],
            restock_may_change=";".join(f"{k}:{'+'.join(v)}" for k, v in contract["functions"][restock]["ownership"]["may_change"].items()),
            package_fingerprint=contract["package_fingerprint"][:16],
            fingerprint_changed=contract["package_fingerprint"] != base_contract["package_fingerprint"],
            diff_functions=";".join(sorted({e["function"] for e in events})),
            published_downstream=("REFUSED" if pub.get("ok") == "False" else "builds") if pub else "",
            cold_check_ms=meta["check_ms"], warm_check_ms=round(warm.wall_ms),
        )
        r = lab.rows[-1]
        print(f"{eid} downstream={r['downstream']:7s} published={r['published_downstream']:7s} listing={whole} "
              f"(published {r['published_listing_digest']}) restock_sig_unchanged={r['restock_signature_digest_unchanged']} "
              f"fp_changed={r['fingerprint_changed']} diff={r['diff_functions']}", flush=True)
    lab.save()


if __name__ == "__main__":
    main(sys.argv[1])
