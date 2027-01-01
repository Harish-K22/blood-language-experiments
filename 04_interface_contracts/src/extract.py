"""Drive `blood` to extract an ownership-aware contract from a workspace (see ifacefp.py)."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ifacefp as F  # noqa: E402


def add_member(ws, name):
    p = Path(ws) / "workspace.blood"
    t = p.read_text()
    if f'"{name}"' not in t:
        t = re.sub(r"members:\s*\[", f'members: ["{name}", ', t, count=1)
        p.write_text(t)


def app_verdicts(text, pkg, prefix="s"):
    """{function: diagnostic} for refused functions of the downstream package, from `blood check` output."""
    return F.refused_functions(text, pkg)


def lib_errors(text, lib_pkg):
    return [m.group(0)[:200] for m in re.finditer(r"\[(?:\w+)\][^\n]*\(" + re.escape(lib_pkg) + r":[^\n]*", text)]


def extract_contract(lab, ws, tag, lib_pkg, lib_ns, env=None, check_timeout=300, strict=True):
    """Return (contract, raw_check_text, probes_meta). `ws` is a workspace directory (modified: adds `probes/`).

    strict=True (the default, used by the CLI): raise F.ExtractionError unless the whole probe run was interpreted,
    the compiler controls behaved, and the library compiles. strict=False (used by the experiment runners, which
    must be able to record a deliberately broken library): return a contract with `complete: false`, the list of
    `problems`, and NO fingerprint, so it can never be compared as if it were "unchanged"."""
    ws = Path(ws)
    try:
        listing = F.list_public(lab, ws, f"{tag}-map", f"{lib_ns}.*")
    except (ValueError, KeyError, json.JSONDecodeError) as e:
        raise F.ExtractionError([f"`blood map --json --sig` output could not be read ({type(e).__name__})"]) from e
    funcs = [F.parse_sig(s["sig"]) for s in listing if s["kind"] == "fn"]
    funcs = [f for f in funcs if f]
    structs = {}
    for s in listing:
        if s["kind"] == "struct":
            short = s["name"].split(".")[-1]
            fields = F.struct_fields(lab, ws, f"{tag}-show-{short}", s["name"])
            if fields:
                structs[short] = fields
    probe_src, probes, unsupported = F.gen_probes(funcs, structs, lib_ns)
    ctl = F.control_source(structs, lib_ns) if structs else ""
    pdir = ws / "probes"
    pdir.mkdir(exist_ok=True)
    (pdir / "package.blood").write_text(F.PROBE_PKG.replace("catalog_lib", lib_pkg))
    (pdir / "probes.blood").write_text("namespace probes\n\n" + probe_src + "\n" + ctl + "\npub fn main() {}\n")
    add_member(ws, "probes")
    r = lab.run(f"{tag}-check", ["blood", "--all-errors", "check"], cwd=ws, env=env, timeout=check_timeout)
    text = r.text() + r.etext()
    refused = F.refused_functions(text, "probes")
    # library failures print as `(catalog_lib:catalog.fn)` in the access phase but as `(catalog.fn)` in the check phase
    lib_problem = bool(lib_errors(text, lib_pkg)) or any(n == lib_ns or n.startswith(lib_ns + ".") for n in F.all_refused_definitions(text))
    controls_ok = (("ctl_positive" in refused) and ("ctl_negative" not in refused)) if ctl else None
    probe_all = {k: v for k, v in refused.items() if k.startswith(("w_", "o_"))}
    probe_hits = {k: v for k, v in probe_all.items() if v == "live_view" or v.startswith("lower:")}
    probe_bad = {k: v for k, v in probe_all.items() if k not in probe_hits}
    problems = F.validate_run(r.rc, text, controls_ok, not lib_problem, len(funcs))
    contract = F.build_contract(funcs, probe_hits, probes, unsupported, structs, controls_ok, probe_bad)
    contract["probe_invalid"] = {k: probe_bad[k] for k in sorted(probe_bad)}
    contract["lib_compiles"] = not lib_problem
    contract["probe_count"] = len(probes)
    contract["probe_refusals"] = {k: probe_hits[k] for k in sorted(probe_hits)}
    if problems:
        if strict:
            raise F.ExtractionError(problems)
        contract["complete"] = False
        contract["problems"] = problems
        for k in ("package_fingerprint", "signature_only_fingerprint"):
            contract[k] = None
    return contract, text, {"probes": probes, "check_ms": round(r.wall_ms), "rc": r.rc}


def fn_digest_table(lab, ws, tag, lib_ns):
    """Textual signature digests as `blood map --sig` prints them: whole listing and per function."""
    r = lab.run(f"{tag}-listing", ["blood", "map", "--sig", f"{lib_ns}.*"], cwd=ws)
    text = r.text()
    per = {}
    for line in text.splitlines():
        m = re.match(r"\s*pub fn ([\w.]+)\(", line)
        if m:
            per[m.group(1)] = F.sha256(line.strip())[:12]
    return F.sha256(text)[:12], per, text
