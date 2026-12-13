import unittest

from benchmarks.uncovered_report import (
    BELOW_90_PERSISTENT, BELOW_90_UNDETERMINED, BELOW_WORST_DEPTH1_ONLY,
    BELOW_WORST_PERSISTENT, DEPTH_EXTENSION_SUSPECT, case_report, summarize)


def arm(score, reference=None, support=None):
    value = {"score": score}
    if reference is not None:
        value["reference"] = reference
    if support is not None:
        value["support"] = support
    return value


def case(name="R001", candidate=100, rivals=None, covered=100,
         covered_rivals=None, reference=None, rival_references=None,
         support=None, rival_support=None):
    rivals = rivals or {"iva": 100}
    covered_rivals = covered_rivals if covered_rivals is not None else dict(rivals)
    arms = {tool: arm(score, (rival_references or {}).get(tool),
                      (rival_support or {}).get(tool))
            for tool, score in rivals.items()}
    covered_arms = {tool: arm(score) for tool, score in covered_rivals.items()}
    return {"id": name, "candidate": arm(candidate, reference, support),
            "rivals": arms, "candidate_covered": arm(covered),
            "rivals_covered": covered_arms}


class UncoveredReportTests(unittest.TestCase):
    def test_below_90_cleared_at_depth_100_is_depth_extension_suspect(self):
        row = case_report(case(candidate=100, rivals={"iva": 200},
                               covered=100, covered_rivals={"iva": 100}))
        self.assertTrue(row["below_90"])
        self.assertEqual(row["persistence"], "depth1_only")
        self.assertEqual(row["below_90_label"], DEPTH_EXTENSION_SUSPECT)
        self.assertEqual(row["best_margin"], 100)
        self.assertEqual(row["best_margin_covered"], 0)

    def test_below_90_persistent(self):
        row = case_report(case(candidate=100, rivals={"iva": 200},
                               covered=100, covered_rivals={"iva": 200}))
        self.assertEqual(row["persistence"], "persistent")
        self.assertEqual(row["below_90_label"], BELOW_90_PERSISTENT)
        self.assertEqual(row["best_margin_covered"], 100)

    def test_below_worst_only_is_stable(self):
        row = case_report(case(candidate=130, rivals={"iva": 140},
                               covered=130, covered_rivals={"iva": 140}))
        self.assertFalse(row["below_90"])
        self.assertTrue(row["below_worst"])
        self.assertEqual(row["violation_class"], "below_worst_only")
        self.assertEqual(row["below_worst_label"], BELOW_WORST_PERSISTENT)
        self.assertEqual(row["worst_margin"], 10)

    def test_below_worst_depth1_only(self):
        row = case_report(case(candidate=130, rivals={"iva": 140},
                               covered=130, covered_rivals={"iva": 120}))
        self.assertEqual(row["below_worst_label"], BELOW_WORST_DEPTH1_ONLY)

    def test_both_disjuncts_are_reported_separately(self):
        row = case_report(case(candidate=100, rivals={"iva": 200, "abyss": 110},
                               covered=100, covered_rivals={"iva": 111, "abyss": 110}))
        self.assertEqual(row["violation_class"], "both")
        self.assertEqual(row["below_90_label"], DEPTH_EXTENSION_SUSPECT)
        self.assertEqual(row["below_worst_label"], BELOW_WORST_PERSISTENT)

    def test_missing_covered_rival_is_undetermined_not_cleared(self):
        row = case_report(case(candidate=100, rivals={"iva": 200},
                               covered=100, covered_rivals={}))
        self.assertTrue(row["below_90"])
        self.assertEqual(row["persistence"], "undetermined")
        self.assertEqual(row["below_90_label"], BELOW_90_UNDETERMINED)
        self.assertEqual(row["missing_covered_rivals"], "iva")

    def test_same_target_view_excludes_other_references(self):
        row = case_report(case(
            candidate=100, rivals={"iva": 95, "abyss": 500},
            covered=100, covered_rivals={"iva": 95, "abyss": 500},
            reference="HIV1-CON", rival_references={"iva": "HIV1-CON", "abyss": "HCV-1a"}))
        self.assertTrue(row["below_90"])
        self.assertEqual(row["same_target_rivals"], "iva")
        self.assertFalse(row["same_target_below_90"])
        self.assertEqual(row["same_target_best_margin"], -5)

    def test_same_target_absent_leaves_view_empty(self):
        row = case_report(case(candidate=100, rivals={"iva": 500},
                               reference="HIV1-CON", rival_references={"iva": "HCV-1a"}))
        self.assertEqual(row["same_target_rivals"], "")
        self.assertIsNone(row["same_target_below_90"])

    def test_support_denominator_counts_published_covered_tools(self):
        row = case_report(case(
            candidate=100, rivals={"iva": 100, "abyss": 100, "spades": 100},
            covered=100, covered_rivals={"iva": 100, "abyss": 100},
            support={"supported_bases": 100, "distinct_keys": 50},
            rival_support={"iva": {"supported_bases": 120, "distinct_keys": 60},
                           "spades": {"supported_bases": 90, "distinct_keys": 40}}))
        self.assertEqual(row["weight_tools_with_u"], 2)
        self.assertEqual(row["support_tools"], 2)
        self.assertEqual(row["support_base_losses"], "iva")
        self.assertEqual(row["support_key_losses"], "iva")
        self.assertEqual(row["worst_base_deficit"], -20)

    def test_pass_case_has_no_labels(self):
        row = case_report(case(candidate=100, rivals={"iva": 100}))
        self.assertEqual(row["violation_class"], "pass")
        self.assertIsNone(row["below_90_label"])
        self.assertIsNone(row["below_worst_label"])

    def test_summary_counts_labels_and_requires_generation(self):
        rows = [case_report(case(name="R001", candidate=100, rivals={"iva": 200},
                                 covered=100, covered_rivals={"iva": 100})),
                case_report(case(name="R002", candidate=100, rivals={"iva": 200},
                                 covered=100, covered_rivals={"iva": 200})),
                case_report(case(name="R003", candidate=100, rivals={"iva": 100}))]
        summary = summarize(rows, "fixture generation")
        self.assertTrue(summary["diagnostic_only"])
        self.assertEqual(summary["cases"], 3)
        self.assertEqual(summary["violations"], 2)
        self.assertEqual(summary["below_90"], 2)
        self.assertEqual(summary["below_90_labels"],
                         {BELOW_90_PERSISTENT: 1, DEPTH_EXTENSION_SUSPECT: 1})
        self.assertEqual(summary["persistent"], ["R002"])
        with self.assertRaises(ValueError):
            summarize(rows, "")


if __name__ == "__main__":
    unittest.main()
