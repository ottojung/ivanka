"""Matched evidence is not a best-of-version score or a qualification."""
import copy
import json
import unittest

from benchmarks.assembler_bench import raw_multitruth_deficit_audit as d
from benchmarks.assembler_bench import raw_multitruth_audit as a

INPUT = ("a"*64, "b"*64, (("truth_0", "c"*64, 10), ("truth_1", "d"*64, 10)))


def arm(score=5000., *, weak=0., strong=1., unmatched=1, identity=INPUT):
    return {"state": "native_fasta", "score": score, "weak_truth": weak,
            "strong_truth": strong, "unmatched": unmatched, "image": "e"*64,
            "input_identity": identity, "covered": 8000, "uncovered": 9000}


def bases(**updates):
    return {**{t: {"state": "raw_unavailable"} for t in d.RIVALS}, **updates}


def version(identity, arms, *, excluded=0, unverified=0):
    return ({"identity": identity, "source_commit": "9"*40, "kind": "overlay"},
            arms, excluded, unverified)


class DeficitAuditTests(unittest.TestCase):
    def test_exact_threshold_is_inclusive_and_incompatible_rival_excluded(self):
        r = d.compare_case(arm(9000, weak=.8, unmatched=0),
            bases(iva=arm(10000, weak=1., unmatched=0),
                  abyss=arm(10000, weak=1., identity=("foreign",)),
                  velvet=arm(10000, weak=1., unmatched=0)))
        self.assertEqual(r["matched_rivals"], 2)
        self.assertEqual(r["best_observed_rivals"], ["iva", "velvet"])
        self.assertEqual(r["observed_floor"], 9000)
        self.assertFalse(r["below_observed_floor"])
        self.assertEqual(r["floor_shortfall"], 0)
        self.assertAlmostEqual(r["weak_truth_gap"], .2)
        self.assertEqual(r["rivals"]["abyss"]["comparison_status"], "incompatible_input")

    def test_missing_candidate_and_no_matching_rivals_are_undefined(self):
        for state in ("raw_unavailable", "execution_failure", "not_observed"):
            with self.subTest(state=state):
                r = d.compare_case({"state": state}, bases(iva=arm(10000)))
                self.assertIsNone(r["below_observed_floor"])
                self.assertIsNone(r["best_observed_score"])
                self.assertEqual(r["candidate"], {"state": state})
                self.assertEqual(r["rivals"]["iva"]["comparison_status"], "candidate_unavailable")
        r = d.compare_case(arm(0), bases(iva=arm(10000, identity=("foreign",))))
        self.assertIsNone(r["below_observed_floor"])
        self.assertEqual(r["candidate"]["score"], 0)

    def test_measured_zero_is_a_deficit_not_missing(self):
        r = d.compare_case(arm(0), bases(iva=arm(10000, weak=1.)))
        self.assertTrue(r["below_observed_floor"])
        self.assertEqual(r["floor_shortfall"], 9000)

    def test_partial_rival_evidence_is_not_all_six(self):
        r = d.compare_case(arm(5000), bases(iva=arm(10000, weak=1.)))
        self.assertFalse(r["all_six_matched"])
        self.assertTrue(r["below_observed_floor"])
        self.assertEqual(r["floor_shortfall"], 4000)
        self.assertEqual(r["rivals"]["spades"]["comparison_status"], "rival_unavailable")

    def test_alternatives_are_separate_and_missing_is_not_failure(self):
        selected, b, c, foreign = ("1"*64, "2"*64, "3"*64, "4"*64)
        rows = {x: {"family": "equal_strains"} for x in ("H001", "H002", "H003", "H004")}
        rivals = {x: bases(iva=arm(10000, weak=1., unmatched=0)) for x in rows}
        no = {"state": "not_observed"}
        unknown = {"state": "raw_unavailable", "original_input_unverified": True}
        observed = {
            selected: version(selected, {"H001":arm(4000), "H002":arm(5000),
                                        "H003":no, "H004":arm(9000)}),
            b: version(b, {"H001":{**arm(9000, weak=.8, unmatched=0), "source_commit":"b"*40}, "H002":no,
                           "H003":arm(10000), "H004":no}, excluded=3),
            c: version(c, {"H001":no, "H002":arm(9500, weak=.9, unmatched=0),
                           "H003":no, "H004":no}),
            foreign: version(foreign, {"H001":arm(10000, identity=("foreign",)),
                                      "H002":unknown, "H003":no, "H004":no}, unverified=1)}
        before = copy.deepcopy(observed)
        result = d.panel(rows, rivals, observed, selected)
        self.assertEqual(result["candidate_measured"], 3)
        self.assertEqual(result["comparable_cases"], 3)
        self.assertEqual(result["below_observed_floor"], 2)
        self.assertEqual(result["priority_deficit_aliases"], ["H001", "H002"])
        self.assertEqual(result["cases_with_alternate_meeting_observed_floor"], ["H001", "H002"])
        self.assertEqual(result["deficits_without_alternate_meeting_observed_floor"], [])
        versions = {v["identity"]:v for v in result["per_alternative_version"]}
        self.assertEqual(versions[b]["matched"], 1)
        self.assertEqual(versions[b]["measured_source_commits"], ["b"*40])
        self.assertEqual(d.public_arm(observed[b][1]["H001"])["source_commit"], "b"*40)
        self.assertEqual(versions[b]["missing"], 1)
        self.assertEqual(versions[b]["meets_same_observed_floor"], 1)
        self.assertEqual(versions[c]["meets_same_observed_floor"], 1)
        self.assertEqual(versions[foreign]["incompatible"], 1)
        self.assertEqual(versions[foreign]["matched"], 0)
        # No alternative actually measures both deficits; the count of
        # evidence-bearing aliases is not a coherent two-case pass.
        self.assertFalse(result["qualification_claim"])
        self.assertFalse(result["cohort_adopted"])
        self.assertEqual(result["by_family"], {"equal_strains": {"below":2, "unresolved":1, "at_or_above":1}})
        self.assertEqual(result["rows"][0]["candidate"]["score"], 4000)
        self.assertEqual(observed, before)
        encoded = json.dumps(result)
        for private in ("input_identity", "covered", "uncovered", INPUT[0], INPUT[1], INPUT[2][0][1]):
            self.assertNotIn(private, encoded)

    def test_unrepresented_exact_version_refused(self):
        with self.assertRaisesRegex(ValueError, "not separately represented"):
            d.panel({}, {}, {}, "1"*64)
        with self.assertRaisesRegex(ValueError, "exact version"):
            d.summarize({}, {}, "preferred")

    def test_duplicate_even_if_first_version_has_no_cases(self):
        from benchmarks.test_raw_multitruth_audit import RawAuditTests
        fixture = RawAuditTests()
        fixture.setUp()
        rows, base, registry, view, add = fixture.version_fixture()
        version = add("1"*64, "H001")
        empty = {**version, "cases": []}
        with self.assertRaisesRegex(ValueError, "duplicate version identity"):
            list(a.observe_versions({"image_versions": [empty, version]}, registry, rows, view, base))
        with self.assertRaisesRegex(ValueError, "unbound version raw"):
            list(a.observe_versions({"image_versions": [empty]}, registry, rows, view, base))
