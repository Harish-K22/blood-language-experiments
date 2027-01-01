"""ifacefp - an ownership-aware interface fingerprint for Blood packages (proof of concept).

WHERE THE OWNERSHIP INFORMATION COMES FROM
    Blood 0.0.28 infers, per function, a summary of what the body may change and what a returned
    view may borrow from (`blood.FactsSig`: `changes`, `result_origins`, ...). The released compiler
    does not print it. This tool therefore asks the compiler the only question it can answer from
    outside: it generates small *probe* functions, each holding a view of one column of a struct
    across one call (or mutating one argument while a returned view is live), and records whether
    `blood check` REFUSES the probe (`live_view`). Every footprint entry is a compiler verdict,
    not a regex over the library source. The library text is never scanned for writes.

WHAT IT CANNOT DO (see LIMITATIONS.md)
    * It sees only what a probe can distinguish: field-level writes of `Vec<..>` columns of struct
      parameters, and "a view returned from F stays tied to parameter P". Scalars, nested paths,
      `Map`/`Set`/enum payloads, `move` parameters and closures are reported as `unsupported`.
    * A refusal means "the compiler's summary conflicts", not "the body really writes there": the
      summary is a conservative approximation, and the verifier (`BIR`) can be stricter than the
      front end (see matrix cases c08b/c08c in 01_ownership).
    * One `blood check` per batch of probes; cost grows with (functions x columns).

The artifact is canonical JSON (sorted keys, no insignificant whitespace), hashed with SHA-256.
"""
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "blood-iface-contract/1"

# --------------------------------------------------------------------------- signature parsing


def split_top(text, sep=","):
    out, depth, cur = [], 0, ""
    for ch in text:
        if ch in "<([{":
            depth += 1
        elif ch in ">)]}":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def parse_sig(sig):
    """`pub fn ns.f(mut c: T, i: u64) -> view str needs { A } fails { B }` -> dict."""
    m = re.match(r"pub fn ([\w.]+)\(", sig)
    if not m:
        return None
    i, depth = m.end(), 1
    while i < len(sig) and depth:
        depth += {"(": 1, ")": -1}.get(sig[i], 0)
        i += 1
    params_txt, rest = sig[m.end():i - 1], sig[i:].strip()
    params = []
    for p in split_top(params_txt):
        pm = re.match(r"(?:(mut|move)\s+)?(\w+):\s*(.+)$", p)
        params.append({"mode": pm.group(1) or "", "name": pm.group(2), "type": pm.group(3).strip()} if pm else {"mode": "?", "name": p, "type": "?"})
    ret = None
    needs, fails = [], []
    rm = re.match(r"->\s*(.*?)(?=\s+(?:from|needs|fails|requires|ensures)\b|$)", rest)
    if rm:
        ret = rm.group(1).strip()
    for key, dest in (("needs", needs), ("fails", fails)):
        km = re.search(key + r"\s*\{([^}]*)\}", rest)
        if km:
            dest.extend(sorted(x.strip() for x in km.group(1).split(",") if x.strip()))
    fm = re.search(r"\bfrom\s*\{([^}]*)\}", rest)
    return {"name": m.group(1), "params": params, "ret": ret, "needs": needs, "fails": fails,
            "from": sorted(x.strip() for x in fm.group(1).split(",") if x.strip()) if fm else None}


def canon(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True)


def sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- reading the library through the CLI


def list_public(lab, ws, label, pattern):
    """Public items of the library as printed by `blood map --json --sig` (textual signatures)."""
    r = lab.run(label, ["blood", "--json", "map", "--sig", pattern], cwd=ws, timeout=120)
    data = json.loads(r.text())
    return [s for s in data["sigs"] if s.get("visibility") == "pub"]


def struct_fields(lab, ws, label, qname):
    """Fields of a struct as printed by `blood show` (declaration text, line-numbered)."""
    r = lab.run(label, ["blood", "show", qname], cwd=ws, timeout=120)
    fields = []
    for line in r.text().splitlines():
        m = re.match(r"\d+ \|\s+(?:pub\s+)?(\w+):\s*(.+?)\s*$", line)
        if m:
            fields.append((m.group(1), m.group(2)))
    return fields


# --------------------------------------------------------------------------- probe generation


def _arg_for(p, struct_local):
    t = p["type"]
    if t == "str":  # a literal serves a read borrow and a `move` parameter alike
        return '"x"' if p["mode"] != "mut" else None
    if p["mode"] == "move":
        return None
    if t in struct_local:
        return ("mut " if p["mode"] == "mut" else "") + struct_local[t]
    if t in ("u64", "u32", "u16", "u8", "i64", "i32"):
        return "0"
    if t == "bool":
        return "true"
    return None


def rows_suffix(f):
    """` needs { .. } fails { .. }` for a probe that calls `f`, so the probe is refused only for ownership reasons."""
    out = ""
    if f["needs"]:
        out += " needs { " + ", ".join(f["needs"]) + " }"
    if f["fails"]:
        out += " fails { " + ", ".join(f["fails"]) + " }"
    return out


def gen_probes(funcs, structs, lib_ns):
    """Return (probe_source, probes, unsupported). `funcs`: parsed sigs, `structs`: {type: [(field, type)]}."""
    lines, probes, unsupported = [], [], []
    local = {t: "c" for t in structs}
    for f in funcs:
        short = f["name"].replace(".", "_")
        struct_params = [p for p in f["params"] if p["type"] in structs]
        # -- write probes: one per (mut struct parameter, Vec column)
        for p in struct_params:
            if p["mode"] == "move":
                unsupported.append({"function": f["name"], "param": p["name"], "why": "move parameter: ownership transferred"})
                continue
            if p["mode"] != "mut":
                continue  # a read parameter cannot be written through: empty footprint by construction
            args = []
            ok = True
            for q in f["params"]:
                a = "mut c" if q is p else _arg_for(q, {q["type"]: "c"} if q["type"] in structs else {})
                if a is None:
                    ok = False
                    break
                args.append(a)
            if not ok:
                unsupported.append({"function": f["name"], "param": p["name"], "why": "a parameter type the probe generator cannot synthesize"})
                continue
            for fld, fty in structs[p["type"]]:
                if not fty.startswith("Vec<"):
                    unsupported.append({"function": f["name"], "param": p["name"], "field": fld, "why": f"column type {fty} not probed"})
                    continue
                pid = f"w_{short}_{p['name']}_{fld}"
                q_ = "?" if f["fails"] else ""
                lines += [f"pub fn {pid}(mut c: {lib_ns}.{p['type']}) -> u64{rows_suffix(f)} {{",
                          f"    let v = c.{fld}.view_of()",
                          f"    {f['name']}({', '.join(args)}){q_}",
                          "    v.len()", "}", ""]
                probes.append({"id": pid, "kind": "write", "function": f["name"], "param": p["name"], "field": fld})
        # -- origin probes for functions that return a view
        if f["ret"] and f["ret"].startswith("view"):
            sig_params, call_args, okk = [], [], True
            for q in f["params"]:
                if q["type"] in structs:
                    sig_params.append(f"mut {q['name']}: {lib_ns}.{q['type']}")
                    call_args.append(("mut " if q["mode"] == "mut" else "") + q["name"])
                elif q["type"] == "str" and q["mode"] != "move":
                    sig_params.append(f"mut {q['name']}: str")
                    call_args.append(q["name"])
                else:
                    a = _arg_for(q, {})
                    if a is None:
                        okk = False
                    call_args.append(a or "?")
            if not okk:
                unsupported.append({"function": f["name"], "why": "returned-view probe: unsupported parameter type"})
                continue
            for q in f["params"]:
                if q["type"] in structs:
                    mut = f"{q['name']}.{structs[q['type']][0][0]}.clear()"
                elif q["type"] == "str":
                    mut = f'{q["name"]}.push("!")'
                else:
                    continue
                pid = f"o_{short}_{q['name']}"
                q_ = "?" if f["fails"] else ""
                lines += [f"pub fn {pid}({', '.join(sig_params)}) -> u64{rows_suffix(f)} {{",
                          f"    let r = {f['name']}({', '.join(call_args)}){q_}",
                          f"    {mut}", "    r.len()", "}", ""]
                probes.append({"id": pid, "kind": "origin", "function": f["name"], "param": q["name"]})
    # controls: a call with no held view must compile; an inline write under a held view must be refused
    for f in funcs[:1]:
        pass
    return "\n".join(lines), probes, unsupported


def control_source(structs, lib_ns):
    t = next(iter(structs))
    fld = next(fl for fl, ty in structs[t] if ty.startswith("Vec<"))
    return "\n".join([
        f"pub fn ctl_positive(mut c: {lib_ns}.{t}) -> u64 {{",
        f"    let v = c.{fld}.view_of()",
        f"    c.{fld}.clear()", "    v.len()", "}", "",
        f"pub fn ctl_negative(mut c: {lib_ns}.{t}) -> u64 {{",
        f"    let v = c.{fld}.view_of()", "    v.len()", "}", ""])


PROBE_PKG = '''Package {
    name: "probes"
    version: "0.1.0"
    entry: "probes.main"
    deps: [Dep { name: "catalog_lib" }]
}
'''


def refused_functions(text, pkg):
    """Names of `pkg` functions the compiler refused, with the diagnostic code, from `blood check` output."""
    out = {}
    # access-phase refusals print `(pkg:pkg.fn)`; check-phase refusals (service_wiring, unhandled_failure,
    # type errors) print `(pkg.fn)`. Both formats are needed, or signature-level breakage is invisible.
    for m in re.finditer(r"rejected (\w+): [^\n]*?\((?:" + re.escape(pkg) + r":)?" + re.escape(pkg) + r"\.([\w.]+)\) at ", text):
        out.setdefault(m.group(2), m.group(1))
    for m in re.finditer(r"\[lower\] unsupported ownership: BIR ownership rule (\w+)[^\n]*?\(" + re.escape(pkg) + r":" + re.escape(pkg) + r"\.([\w.]+)\)", text):
        out[m.group(2)] = "lower:" + m.group(1)
    return out


# --------------------------------------------------------------------------- the artifact

HASH_SIG_KEYS = ("params", "ret", "needs", "fails", "from")


class ExtractionError(Exception):
    """The probe run cannot be trusted; no contract may be produced from it."""

    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = problems


class IncompleteContract(Exception):
    pass


def hashed_payload(fn):
    """EXACTLY what a function's hash covers. build_contract, rehash and diff_contracts all use this one definition,
    so a field can never contribute to a fingerprint without being visible to the diff."""
    # Canonical form: an absent `unsupported` / `unknown` and an empty list / false are the same statement, so they hash alike.
    own = {k: v for k, v in fn["ownership"].items() if not (k in ("unsupported", "unknown") and not v)}
    return {"schema": SCHEMA, "name": fn["name"], "signature": {k: fn["signature"][k] for k in HASH_SIG_KEYS},
            "ownership": own}


def rehash(contract):
    """Recompute every function hash and both package fingerprints from the content (in place)."""
    funcs = contract["functions"]
    for fn in funcs.values():
        fn["hash"] = sha256(canon(hashed_payload(fn)))
        fn["signature_only_hash"] = sha256(canon({"schema": SCHEMA, "name": fn["name"], "signature": hashed_payload(fn)["signature"]}))
    contract["package_fingerprint"] = sha256("\n".join(f"{n} {f['hash']}" for n, f in sorted(funcs.items())))
    contract["signature_only_fingerprint"] = sha256("\n".join(f"{n} {f['signature_only_hash']}" for n, f in sorted(funcs.items())))
    return contract


def build_contract(listing, probe_results, probes, unsupported, structs, controls_ok, probe_invalid=None):
    """listing: parsed sigs of public functions; probe_results: {probe_id: diag_code} (ownership refusals only);
    probe_invalid: {probe_id: diag_code} for probes refused for a NON-ownership reason (the footprint of that
    function is then recorded as unknown rather than guessed)."""
    probe_invalid = probe_invalid or {}
    funcs = {}
    for f in sorted(listing, key=lambda x: x["name"]):
        funcs[f["name"]] = {
            "name": f["name"],
            "signature": {"params": f["params"], "ret": f["ret"], "needs": f["needs"], "fails": f["fails"], "from": f["from"]},
            "ownership": {"may_change": {}, "result_borrows": []},
        }
    for pr in probes:
        fn = funcs.get(pr["function"])
        if fn is None:
            continue
        if pr["id"] in probe_invalid:
            fn["ownership"]["unknown"] = True
        hit = pr["id"] in probe_results
        if pr["kind"] == "write" and hit:
            fn["ownership"]["may_change"].setdefault(pr["param"], []).append(pr["field"])
        if pr["kind"] == "origin" and hit:
            fn["ownership"]["result_borrows"].append(pr["param"])
    # a function the probes could not fully assess is recorded as such INSIDE the hashed contract:
    # "unknown" must never look like "writes nothing"
    for u in unsupported:
        fn = funcs.get(u["function"])
        if fn is not None:
            fn["ownership"].setdefault("unsupported", []).append(canon({k: v for k, v in u.items() if k != "function"}))
    for fn in funcs.values():
        if "unsupported" in fn["ownership"]:
            fn["ownership"]["unsupported"] = sorted(set(fn["ownership"]["unsupported"]))
        fn["ownership"]["may_change"] = {k: sorted(v) for k, v in sorted(fn["ownership"]["may_change"].items())}
        fn["ownership"]["result_borrows"] = sorted(fn["ownership"]["result_borrows"])
    contract = {
        "schema": SCHEMA,
        "source_of_ownership_facts": "blood check verdicts on generated probe functions (compiler-as-oracle)",
        "functions": funcs,
        "unsupported": sorted(unsupported, key=canon),
        "controls_ok": controls_ok,
        "complete": True,
        "problems": [],
    }
    return rehash(contract)


# --------------------------------------------------------------------------- is the probe run trustworthy?

_REFUSAL_SITE = re.compile(r"^\[\w+\][^\n]*\(([^()\n]+)\) at [\w./-]+:\d+", re.M)


def all_refused_definitions(text):
    """Every definition named in a diagnostic line, any package, any phase (`pkg:pkg.fn` and `pkg.fn` forms)."""
    names = set()
    for m in _REFUSAL_SITE.finditer(text):
        raw = m.group(1)
        names.add(raw.split(":", 1)[1] if ":" in raw else raw)
    return names


def validate_run(rc, text, controls_ok, lib_compiles, n_functions):
    """Reasons why a probe run must not be turned into a contract. An empty list means the run was fully interpreted."""
    problems = []
    if n_functions == 0:
        problems.append("no public functions were found (`blood map --sig` returned nothing usable)")
    if not lib_compiles:
        problems.append("the library does not compile (its own diagnostics are in the output); probes were not evaluated")
    if controls_ok is None:
        problems.append("probe controls could not be generated (no struct with a Vec column)")
    elif controls_ok is not True:
        problems.append("probe controls failed: the compiler did not refuse the positive control and/or refused the negative control")
    summary = re.search(r"error: (\d+) definition\(s\) refused", text)
    parsed = all_refused_definitions(text)
    if rc != 0 and not summary:
        problems.append(f"`blood check` exited {rc} without a recognisable refusal summary; output cannot be interpreted")
    if rc == 0 and summary:
        problems.append("`blood check` exited 0 but reported refused definitions")
    if summary and int(summary.group(1)) != len(parsed):
        problems.append(f"the compiler reported {summary.group(1)} refused definitions but {len(parsed)} could be interpreted")
    return problems


# --------------------------------------------------------------------------- semantic diff


def _set(x):
    return set(x or [])


def diff_contracts(a, b):
    """Structured differences between two contract artifacts, per function. Complete by construction: every
    field the hash covers is compared, and a residual check emits an `other` event for anything left over."""
    for c in (a, b):
        if not c.get("complete", True) or c.get("package_fingerprint") is None:
            raise IncompleteContract("refusing to compare an incomplete contract: " + "; ".join(c.get("problems", ["no fingerprint"])))
    events = []
    fa, fb = a["functions"], b["functions"]
    for n in sorted(set(fa) | set(fb)):
        if n not in fa:
            events.append({"function": n, "kind": "added"})
            continue
        if n not in fb:
            events.append({"function": n, "kind": "removed"})
            continue
        x, y = fa[n], fb[n]
        sa, sb = x["signature"], y["signature"]
        for key in HASH_SIG_KEYS:
            if sa[key] != sb[key]:
                events.append({"function": n, "kind": "signature", "field": key, "before": sa[key], "after": sb[key]})
        oa, ob = x["ownership"], y["ownership"]
        ma, mb = oa["may_change"], ob["may_change"]
        for p in sorted(set(ma) | set(mb)):
            added = sorted(set(mb.get(p, [])) - set(ma.get(p, [])))
            gone = sorted(set(ma.get(p, [])) - set(mb.get(p, [])))
            if added or gone:
                events.append({"function": n, "kind": "may_change", "param": p, "added": added, "removed": gone, "before": ma.get(p, [])})
        if oa["result_borrows"] != ob["result_borrows"]:
            events.append({"function": n, "kind": "result_borrows", "added": sorted(set(ob["result_borrows"]) - set(oa["result_borrows"])),
                           "removed": sorted(set(oa["result_borrows"]) - set(ob["result_borrows"])), "before": oa["result_borrows"]})
        ua, ub = _set(oa.get("unsupported")), _set(ob.get("unsupported"))
        if ua != ub:
            events.append({"function": n, "kind": "unsupported", "added": sorted(ub - ua), "removed": sorted(ua - ub), "before": sorted(ua)})
        ka, kb = bool(oa.get("unknown", False)), bool(ob.get("unknown", False))
        if ka != kb:
            events.append({"function": n, "kind": "unknown", "before": ka, "after": kb})
        # residual: anything the hash covers that none of the events above explains must still be reported
        yy = json.loads(json.dumps(x))
        yy["signature"] = json.loads(json.dumps(y["signature"]))
        for k in ("may_change", "result_borrows", "unsupported", "unknown"):
            if k in ob:
                yy["ownership"][k] = json.loads(json.dumps(ob[k]))
            else:
                yy["ownership"].pop(k, None)
        if canon(hashed_payload(yy)) != canon(hashed_payload(y)):
            keys = sorted(k for k in set(oa) | set(ob) if oa.get(k) != ob.get(k) and k not in ("may_change", "result_borrows", "unsupported", "unknown"))
            events.append({"function": n, "kind": "other", "ownership_keys": keys})
    return events


def render_diff(events):
    if not events:
        return "no ownership-contract difference\n"
    out, cur = [], None
    for e in events:
        if e["function"] != cur:
            cur = e["function"]
            out.append(f"Function: {cur}")
        k = e["kind"]
        if k in ("added", "removed"):
            out.append(f"  {'+' if k == 'added' else '-'} public function {k}")
        elif k == "signature":
            out.append(f"  signature.{e['field']}: {e['before']} -> {e['after']}")
        elif k == "may_change":
            out.append(f"  may change parameter `{e['param']}` (fields):")
            for f in e["before"]:
                out.append(f"      {f}")
            for f in e["added"]:
                out.append(f"    + {f}")
            for f in e["removed"]:
                out.append(f"    - {f}")
        elif k in ("result_borrows", "unsupported"):
            out.append("  returned view borrows from parameters:" if k == "result_borrows" else "  parts the probes could not assess (unsupported):")
            for f in e["before"]:
                out.append(f"      {f}")
            for f in e["added"]:
                out.append(f"    + {f}")
            for f in e["removed"]:
                out.append(f"    - {f}")
        elif k == "unknown":
            out.append(f"  ownership footprint unknown (a probe was refused for a non-ownership reason): {e['before']} -> {e['after']}")
        elif k == "other":
            out.append(f"  other hashed ownership fields differ: {', '.join(e['ownership_keys']) or '(see contract JSON)'}")
    return "\n".join(out) + "\n"


def save(path, obj):
    Path(path).write_text(json.dumps(obj, sort_keys=True, indent=1) + "\n", encoding="utf-8", newline="\n")
