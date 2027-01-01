"""Library edits for the test matrix. Each variant is a text transform of fixtures/matrix/lib/catalog.blood.

`hypothesis` is written BEFORE running anything. Fields:
  contract_changes: does the ownership-aware contract of any function change? (True/False)
  functions:        the public functions expected to appear in the semantic diff
  kind:             which part of the contract is expected to change: ownership | signature | both | none
"""


def sub(old, new):
    def f(text):
        assert old in text, f"base text does not contain: {old!r}"
        return text.replace(old, new, 1)
    return f


def chain(*fs):
    def f(text):
        for g in fs:
            text = g(text)
        return text
    return f


RESTOCK_BODY = "    c.stock[i] += n\n"

VARIANTS = [
    dict(id="V00", title="no modification", edit=lambda t: t, contract_changes=False, functions=[], kind="none"),
    dict(id="V01", title="whitespace and comment changes", kind="none", contract_changes=False, functions=[],
         edit=sub(RESTOCK_BODY, "    // bump the counter for one item\n\n    c.stock[i]   +=   n\n")),
    dict(id="V02", title="local variable introduced/renamed", kind="none", contract_changes=False, functions=[],
         edit=sub("pub fn Catalog.count(c: Catalog) -> u64 { c.names.len() }",
                  "pub fn Catalog.count(c: Catalog) -> u64 {\n    let total = c.names.len()\n    total\n}")),
    dict(id="V03", title="internal arithmetic refactor (`+=` becomes `x = x + n`)", kind="none", contract_changes=False, functions=[],
         edit=sub(RESTOCK_BODY, "    c.stock[i] = c.stock[i] + n\n")),
    dict(id="V04", title="reorder independent operations in `add`", kind="none", contract_changes=False, functions=[],
         edit=sub("    c.names.push(name)\n    c.stock.push(qty)\n", "    c.stock.push(qty)\n    c.names.push(name)\n")),
    dict(id="V05", title="extract existing logic into a private helper", kind="none", contract_changes=False, functions=[],
         edit=chain(sub(RESTOCK_BODY, "    bump(mut c, i, n)\n"),
                    lambda t: t + "\npriv fn bump(mut c: Catalog, i: u64, n: u64) { c.stock[i] += n }\n")),
    dict(id="V06", title="restock also writes `names` (the published E1)", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub(RESTOCK_BODY, RESTOCK_BODY + '    c.names[i] = "restocked"\n')),
    dict(id="V07", title="restock no longer writes `stock` (removed mutation)", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub(RESTOCK_BODY, "    let _ = i\n    let _ = n\n")),
    dict(id="V08", title="restock writes `names` through one private helper", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=chain(sub(RESTOCK_BODY, RESTOCK_BODY + "    tidy(mut c, i)\n"),
                    lambda t: t + '\npriv fn tidy(mut c: Catalog, i: u64) { c.names[i] = "tidy" }\n')),
    dict(id="V09", title="restock writes `names` through two nested private helpers", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=chain(sub(RESTOCK_BODY, RESTOCK_BODY + "    outer(mut c, i)\n"),
                    lambda t: t + '\npriv fn outer(mut c: Catalog, i: u64) { inner(mut c, i) }\npriv fn inner(mut c: Catalog, i: u64) { c.names[i] = "deep" }\n')),
    dict(id="V10a", title="`pick` now always returns `a` (returned-view origin narrowed)", kind="ownership", contract_changes=True,
         functions=["catalog.pick"], edit=sub("{ if first { a } else { b } }", "{ let _ = first\n    let _ = b\n    a }")),
    dict(id="V10b", title="`label` now lends from `audit` instead of `names`", kind="none", contract_changes=False,
         functions=[], edit=sub("{ c.names[i] }", "{ c.audit[i] }")),
    dict(id="V11", title="public parameter type changes (`n: u64` becomes `n: u32`)", kind="signature", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=chain(sub("i: u64, n: u64) {\n    c.stock[i] += n", "i: u64, n: u32) {\n    c.stock[i] += n.to_u64()"))),
    dict(id="V12", title="add an unrelated private function", kind="none", contract_changes=False, functions=[],
         edit=lambda t: t + "\npriv fn unrelated(mut v: Vec<u64>) { v.push(1) }\n"),
    dict(id="V13", title="a different public function (`note`) also writes `names`", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.note"],
         edit=sub("    c.audit.push(msg)\n", '    c.audit.push(msg)\n    c.names.push("n")\n')),
    dict(id="V14", title="add a new public function", kind="signature", contract_changes=True,
         functions=["catalog.Catalog.total"],
         edit=lambda t: t + "\n/// Sum of all stock.\npub fn Catalog.total(c: Catalog) -> u64 { c.stock.len() }\n"),
    dict(id="V15", title="restock gains a service dependency (`needs { std.sys.Clock }`)", kind="signature", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub("pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) {\n    c.stock[i] += n\n}",
                  "pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) needs { std.sys.Clock } {\n    let _ = std.sys.Clock.now()\n    c.stock[i] += n\n}")),
    dict(id="V16", title="restock writes `names` only on a rare data-dependent branch", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub(RESTOCK_BODY, RESTOCK_BODY + '    if n == 123456 { c.names[i] = "rare" }\n')),
    dict(id="V17", title="restock writes `names` on a branch that can never run (`if false`)", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub(RESTOCK_BODY, RESTOCK_BODY + '    if false { c.names[i] = "dead" }\n')),
    dict(id="V18", title="note also writes `stock`", kind="ownership", contract_changes=True,
         functions=["catalog.Catalog.note"],
         edit=sub("    c.audit.push(msg)\n", "    c.audit.push(msg)\n    c.stock.push(0)\n")),
    dict(id="V19", title="restock gains a failure (`fails { std.NotFound }`)", kind="signature", contract_changes=True,
         functions=["catalog.Catalog.restock"],
         edit=sub("pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) {\n    c.stock[i] += n\n}",
                  "pub fn Catalog.restock(mut c: Catalog, i: u64, n: u64) fails { std.NotFound } {\n    if i >= c.stock.len() { fail std.NotFound {} }\n    c.stock[i] += n\n}")),
]
