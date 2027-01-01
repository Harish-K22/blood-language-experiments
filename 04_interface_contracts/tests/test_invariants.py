"""Invariant tests over the recorded results (no compiler needed).  Run:  python -m unittest discover -s tests -v

Two kinds of assertion: (1) the fingerprint invariants the design promises; (2) the limitations that were
OBSERVED, asserted as they are, so that a change in behaviour (tool, compiler or fixtures) is noticed rather
than silently absorbed.
"""
import csv
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import ifacefp as F  # noqa: E402

R = ROOT / "results"


def rows(name):
    with open(R / name / f"{name}.csv", newline="", encoding="utf-8") as f:
        return {r.get("id") or r.get("case"): r for r in csv.DictReader(f)}


def contract(exp, vid):
    return json.loads((R / exp / "artifacts" / vid / "contract.json").read_text(encoding="utf-8"))


NO_CHANGE = ["V01", "V02", "V03", "V04", "V05", "V10b", "V12"]           # hypothesis: fingerprint unchanged
CHANGE = ["V06", "V07", "V08", "V09", "V11", "V13", "V14", "V15", "V16", "V17", "V18", "V19"]


class Canonicalisation(unittest.TestCase):
    def test_canon_is_key_order_independent(self):
        self.assertEqual(F.canon({"b": 1, "a": [2, 1]}), F.canon({"a": [2, 1], "b": 1}))

    def test_parse_sig_separates_ownership_modes_needs_fails(self):
        p = F.parse_sig("pub fn catalog.Catalog.restock(mut c: Catalog, i: u64) -> view str needs { std.sys.Clock, A } fails { std.NotFound }")
        self.assertEqual([x["mode"] for x in p["params"]], ["mut", ""])
        self.assertEqual(p["ret"], "view str")
        self.assertEqual(p["needs"], ["A", "std.sys.Clock"])
        self.assertEqual(p["fails"], ["std.NotFound"])

    def test_diff_of_equal_contracts_is_empty(self):
        c = contract("matrix", "V00")
        self.assertEqual(F.diff_contracts(c, c), [])
        self.assertIn("no ownership-contract difference", F.render_diff([]))

    def test_stored_hashes_recompute_from_content(self):
        for vid in ("V00", "V06", "V15"):
            c = contract("matrix", vid)
            for n, fn in c["functions"].items():
                sig = {k: fn["signature"][k] for k in ("params", "ret", "needs", "fails", "from")}
                self.assertEqual(fn["hash"], F.sha256(F.canon({"schema": F.SCHEMA, "name": n, "signature": sig, "ownership": fn["ownership"]})))
            self.assertEqual(c["package_fingerprint"], F.sha256("\n".join(f"{n} {f['hash']}" for n, f in sorted(c["functions"].items()))))


class DiffCompleteness(unittest.TestCase):
    """Regression for a reviewed defect: `unsupported` and `unknown` were hashed but invisible to the diff.
    Rule under test: for ANY two complete contracts, the fingerprints differ if and only if the semantic diff is non-empty."""

    @staticmethod
    def base():
        import copy
        c = copy.deepcopy(contract("blindspot", "B0"))      # has an `unsupported` entry (the Map column)
        return F.rehash(c)

    def mutate(self, fn):
        import copy
        c = copy.deepcopy(self.base())
        fn(c)
        return F.rehash(c)

    def check(self, c2, kind=None):
        c1 = self.base()
        events = F.diff_contracts(c1, c2)
        self.assertNotEqual(c1["package_fingerprint"], c2["package_fingerprint"])
        self.assertTrue(events, "fingerprints differ but the semantic diff is empty")
        if kind:
            self.assertIn(kind, {e["kind"] for e in events})
        return events

    def test_changed_unsupported_metadata_is_reported(self):
        def edit(c):
            own = c["functions"]["catalog.Catalog.touch"]["ownership"]
            own["unsupported"] = own["unsupported"] + [F.canon({"field": "extra", "param": "c", "why": "column type X not probed"})]
        events = self.check(self.mutate(edit), "unsupported")
        self.assertIn("extra", F.render_diff(events))

    def test_removed_unsupported_metadata_is_reported(self):
        self.check(self.mutate(lambda c: c["functions"]["catalog.Catalog.touch"]["ownership"].pop("unsupported")), "unsupported")

    def test_unknown_flag_is_reported(self):
        self.check(self.mutate(lambda c: c["functions"]["catalog.Catalog.touch"]["ownership"].__setitem__("unknown", True)), "unknown")

    def test_unrecognised_hashed_ownership_key_is_reported_not_silent(self):
        events = self.check(self.mutate(lambda c: c["functions"]["catalog.Catalog.touch"]["ownership"].__setitem__("future_field", [1])), "other")
        self.assertIn("future_field", F.render_diff(events))

    def test_every_hashed_component_is_covered(self):
        touch = "catalog.Catalog.touch"
        muts = {
            "signature.params": lambda c: c["functions"][touch]["signature"]["params"].append({"mode": "", "name": "z", "type": "u64"}),
            "signature.ret": lambda c: c["functions"][touch]["signature"].__setitem__("ret", "u64"),
            "signature.needs": lambda c: c["functions"][touch]["signature"].__setitem__("needs", ["std.sys.Clock"]),
            "signature.fails": lambda c: c["functions"][touch]["signature"].__setitem__("fails", ["std.NotFound"]),
            "signature.from": lambda c: c["functions"][touch]["signature"].__setitem__("from", ["c"]),
            "may_change": lambda c: c["functions"][touch]["ownership"]["may_change"].__setitem__("c", ["names"]),
            "result_borrows": lambda c: c["functions"][touch]["ownership"]["result_borrows"].append("c"),
            "function added": lambda c: c["functions"].__setitem__("catalog.zzz", {**c["functions"][touch], "name": "catalog.zzz"}),
            "function removed": lambda c: c["functions"].pop(touch),
        }
        for name, fn in muts.items():
            with self.subTest(name):
                self.check(self.mutate(fn))

    def test_absent_and_empty_metadata_are_equivalent(self):
        """Regression: `unsupported` absent vs [] (and `unknown` absent vs False) must not give different fingerprints."""
        import copy
        base = copy.deepcopy(contract("blindspot", "B0"))
        touch = "catalog.Catalog.touch"
        base["functions"][touch]["ownership"].pop("unsupported", None)
        base["functions"][touch]["ownership"].pop("unknown", None)
        a = F.rehash(copy.deepcopy(base))
        for key, empty in (("unsupported", []), ("unknown", False)):
            b = copy.deepcopy(base)
            b["functions"][touch]["ownership"][key] = empty
            b = F.rehash(b)
            self.assertEqual(a["package_fingerprint"], b["package_fingerprint"], key)
            self.assertEqual(F.diff_contracts(a, b), [], key)
            self.assertEqual(F.diff_contracts(b, a), [], key)

    def test_noop_rehash_changes_nothing(self):
        c1 = self.base()
        c2 = self.mutate(lambda c: None)
        self.assertEqual(c1["package_fingerprint"], c2["package_fingerprint"])
        self.assertEqual(F.diff_contracts(c1, c2), [])

    def test_all_recorded_contract_pairs_agree(self):
        cs = {v: contract("matrix", v) for v in sorted(rows("matrix"))}
        bs = {v: contract("blindspot", v) for v in ("B0", "BA", "BB")}
        pairs = 0
        for group in (cs, bs):
            names = sorted(group)
            for i, a in enumerate(names):
                for b in names[i + 1:]:
                    ev = F.diff_contracts(group[a], group[b])
                    same = group[a]["package_fingerprint"] == group[b]["package_fingerprint"]
                    self.assertEqual(same, not ev, f"{a} vs {b}")
                    pairs += 1
        self.assertGreater(pairs, 150)

    def test_incomplete_contracts_cannot_be_compared(self):
        import copy
        bad = copy.deepcopy(self.base())
        bad["complete"], bad["package_fingerprint"], bad["problems"] = False, None, ["x"]
        with self.assertRaises(F.IncompleteContract):
            F.diff_contracts(self.base(), bad)
        with self.assertRaises(F.IncompleteContract):
            F.diff_contracts(bad, self.base())


class ValidateRun(unittest.TestCase):
    """validate_run() decides whether a probe run may become a contract. Healthy run = a recorded real one."""

    def healthy(self):
        return (R / "matrix/artifacts/V00/blood_check_output.txt").read_text(encoding="utf-8")

    def test_recorded_healthy_run_has_no_problems(self):
        self.assertEqual(F.validate_run(1, self.healthy(), True, True, 7), [])

    def test_library_failure(self):
        self.assertTrue(any("does not compile" in p for p in F.validate_run(1, self.healthy(), True, False, 7)))

    def test_controls_failed_or_absent(self):
        self.assertTrue(any("controls failed" in p for p in F.validate_run(1, self.healthy(), False, True, 7)))
        self.assertTrue(any("could not be generated" in p for p in F.validate_run(1, self.healthy(), None, True, 7)))

    def test_silent_success_is_not_a_contract(self):
        self.assertTrue(F.validate_run(0, "ok: check\n", False, True, 7))

    def test_crash_without_summary(self):
        self.assertTrue(any("recognisable refusal summary" in p for p in F.validate_run(139, "Segmentation fault (core dumped)\n", True, True, 7)))

    def test_count_mismatch(self):
        broken = self.healthy().replace("error: ", "error: 9", 1)
        self.assertTrue(any("could be interpreted" in p for p in F.validate_run(1, broken, True, True, 7)))

    def test_exit_zero_with_refusals(self):
        self.assertTrue(any("exited 0 but reported" in p for p in F.validate_run(0, self.healthy(), True, True, 7)))

    def test_no_functions(self):
        self.assertTrue(any("no public functions" in p for p in F.validate_run(1, self.healthy(), True, True, 0)))


class FailClosed(unittest.TestCase):
    """Recorded end-to-end cases (results/failsafe): each distortion must be refused by the API and the CLI."""

    @classmethod
    def setUpClass(cls):
        cls.r = rows("failsafe")

    def test_healthy_control_succeeds(self):
        self.assertEqual(self.r["F0"]["api"], "returned a contract")
        self.assertEqual(self.r["F0"]["cli_exit"], "0")

    def test_every_distortion_fails_closed(self):
        for cid in ("F1", "F2", "F3", "F4", "F5"):
            r = self.r[cid]
            self.assertEqual(r["api"], "ExtractionError", cid)
            self.assertEqual(r["expected_problem_matches"], "True", cid)
            self.assertEqual(r["cli_exit"], "3", cid)
            self.assertEqual(r["cli_wrote_file"], "False", cid)
            self.assertEqual(r["incomplete_flag"], "False", cid)        # --allow-incomplete marks the artifact incomplete...
            self.assertEqual(r["incomplete_fingerprint"], "", cid)        # ...with no fingerprint
            self.assertEqual(r["diff_exit"], "2", cid)                    # ...and diff refuses it


class Matrix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = rows("matrix")

    def test_probe_controls_behave(self):
        for vid, r in self.m.items():
            self.assertEqual(r["controls_ok"], "True", vid)

    def test_no_change_edits_keep_the_fingerprint(self):
        base = self.m["V00"]["fingerprint"]
        for vid in NO_CHANGE:
            self.assertEqual(self.m[vid]["fingerprint"], base, vid)
            self.assertEqual(self.m[vid]["diff_functions"], "", vid)

    def test_changing_edits_change_the_fingerprint_and_name_the_function(self):
        base = self.m["V00"]["fingerprint"]
        expected = {"V06": "restock", "V07": "restock", "V08": "restock", "V09": "restock", "V11": "restock", "V13": "note",
                    "V14": "total", "V15": "restock", "V16": "restock", "V17": "restock", "V18": "note", "V19": "restock"}
        for vid in CHANGE:
            self.assertNotEqual(self.m[vid]["fingerprint"], base, vid)
            self.assertEqual(self.m[vid]["diff_functions"], "catalog.Catalog." + expected[vid], vid)

    def test_no_false_negative_in_the_matrix(self):
        for vid, r in self.m.items():
            if r["downstream_broken"] == "True":
                self.assertEqual(r["fingerprint_changed"], "True", vid)

    def test_every_downstream_break_is_attributed_to_a_changed_function(self):
        for vid, r in self.m.items():
            if r["downstream_broken"] == "True":
                self.assertEqual(r["callee_in_semantic_diff"], "True", vid)

    def test_a_changed_fingerprint_is_not_always_a_break(self):  # observed, asserted on purpose
        harmless = [v for v in CHANGE if self.m[v]["downstream_broken"] != "True"]
        self.assertEqual(sorted(harmless), ["V07", "V11", "V14"])

    def test_known_limitation_returned_view_origin_narrowing_is_invisible(self):
        self.assertEqual(self.m["V10a"]["fingerprint_changed"], "False")          # hypothesis was True
        self.assertEqual(self.m["V10a"]["hypothesis_matches_fingerprint"], "False")

    def test_published_breaking_edit_keeps_the_textual_listing(self):
        self.assertEqual(self.m["V06"]["listing_digest_changed"], "False")
        self.assertEqual(self.m["V06"]["fingerprint_changed"], "True")

    def test_signature_only_edits_are_visible_to_both(self):
        for vid in ("V11", "V15", "V19"):
            self.assertEqual(self.m[vid]["listing_digest_changed"], "True", vid)


class CutOff(unittest.TestCase):
    """The compiler's own invalidation follows the summary: equal summary -> no caller woken; changed -> callers woken."""

    @classmethod
    def setUpClass(cls):
        cls.by = {}
        with open(R / "cutoff/cutoff.csv", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                cls.by.setdefault(r["id"], []).append(int(r["producers"]))

    def test_equal_summary_wakes_no_caller(self):
        for vid in ("V02", "V04", "V12"):
            self.assertEqual(self.by[vid], [3, 3], vid)
        for vid in ("V01", "V03"):
            self.assertEqual(self.by[vid], [0, 0], vid)

    def test_changed_summary_wakes_exactly_the_two_callers(self):
        for vid in ("V06", "V07", "V13", "V16", "V17", "V18"):
            self.assertEqual(self.by[vid], [5, 5], vid)

    def test_runs_are_repeatable(self):
        for vid, xs in self.by.items():
            self.assertEqual(len(set(xs)), 1, vid)


class Reproduction(unittest.TestCase):
    def test_published_observations_reproduce(self):
        r = rows("repro")
        self.assertEqual({k: v["downstream"] for k, v in r.items()},
                         {"E0": "builds", "E1": "REFUSED", "E2": "builds", "E3": "builds", "E4": "REFUSED"})
        for k, v in r.items():
            self.assertEqual(v["listing_digest"], v["published_listing_digest"], k)
            self.assertEqual(v["restock_signature_digest_unchanged"], "True", k)
            self.assertEqual(v["published_downstream"], v["downstream"], k)
        self.assertEqual(r["E0"]["listing_digest"], r["E1"]["listing_digest"])       # E1: body-only, listing identical
        self.assertNotEqual(r["E0"]["listing_digest"], r["E4"]["listing_digest"])    # E4: a public function was ADDED

    def test_fixtures_identical_to_published(self):
        self.assertTrue(json.loads((R / "repro/repro.json").read_text(encoding="utf-8"))["facts"]["fixtures_identical_to_published"])

    def test_proposed_fingerprint_separates_the_five_cases_as_expected(self):
        r = rows("repro")
        self.assertEqual({k: v["fingerprint_changed"] for k, v in r.items()},
                         {"E0": "False", "E1": "True", "E2": "False", "E3": "True", "E4": "True"})


class Stability(unittest.TestCase):
    def test_identical_across_workspace_paths(self):
        s = json.loads((R / "stability/stability.json").read_text(encoding="utf-8"))["facts"]["summary"]
        for vid in ("V00", "V05", "V06"):
            self.assertTrue(all(s[vid].values()), vid)
        self.assertTrue(s["V06_differs_from_V00"])
        self.assertTrue(s["V05_equals_V00"])


class BlindSpot(unittest.TestCase):
    def test_map_column_write_breaks_downstream_without_moving_the_fingerprint(self):  # observed limitation
        r = rows("blindspot")
        self.assertEqual(r["BB"]["downstream_refused"], "b1_tag_across_touch")
        self.assertEqual(r["BB"]["fingerprint_changed"], "False")
        self.assertIn("tags", r["BB"]["touch_unsupported"])                           # ...but the artifact says so
        self.assertEqual(r["BA"]["fingerprint_changed"], "True")


if __name__ == "__main__":
    unittest.main()
