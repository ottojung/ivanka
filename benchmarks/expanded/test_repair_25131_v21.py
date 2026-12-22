"""Focused bounded tests for the v21 verifier logic (no runner import)."""
import unittest

from .verify_repair_25131_v21 import (AMPLIFIED_MOLECULES, canonical,
                                      canonical_multiset, decide,
                                      journal_problems, map_to_truth)


def contig(independent=True, truth_support=1.0):
    return {"truth_support": truth_support,
            "molecule": {"independent": independent}}


def panel(dense_t=None, mixture_t=None, dense_added=None, mixture_added=None,
          healthy_added=None):
    dense_t = dense_t or {}
    mixture_t = mixture_t or {}
    dense_added = dense_added or {}
    mixture_added = mixture_added or {}
    healthy_added = healthy_added or {}
    per_case = {}
    for seed in range(25400, 25496):
        t = dense_t.get(seed, 0.99)
        added = list(dense_added.get(seed, []))
        if seed in healthy_added and t >= 0.9:
            added = added + list(healthy_added[seed])
        per_case[seed] = {
            "off": {"truth31_union_recovery": 0.99},
            "clamp": {"truth31_union_recovery": t},
            "retain2": {"truth31_union_recovery": t,
                        "added_contig_count": len(added),
                        "added_contigs": added},
        }
    for seed in range(25496, 25502):
        t = mixture_t.get(seed, 0.99)
        added = list(mixture_added.get(seed, []))
        per_case[seed] = {
            "off": {"truth31_union_recovery": 0.7},
            "clamp": {"truth31_union_recovery": t},
            "retain2": {"truth31_union_recovery": t,
                        "added_contig_count": len(added),
                        "added_contigs": added},
        }
    return per_case


class CanonicalTests(unittest.TestCase):
    def test_reverse_complement_is_same_canonical_contig(self):
        sequence = "ACGTTGCAACGT"
        rc = sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]
        self.assertEqual(canonical(sequence), canonical(rc))

    def test_multiset_counts_duplicates(self):
        counts = canonical_multiset(["ACGT", "ACGT", "TTTT"])
        self.assertEqual(sum(counts.values()), 3)


class MappingTests(unittest.TestCase):
    def test_exact_contig_maps_to_its_offset(self):
        import random
        truth = "".join(random.Random(7).choices("ACGT", k=1000))
        sequence = truth[50:170]
        self.assertEqual(map_to_truth(sequence, truth), (50, 170))

    def test_unrelated_sequence_does_not_map(self):
        truth = "ACGT" * 100
        sequence = "G" * 200
        self.assertIsNone(map_to_truth(sequence, truth))


class JournalTests(unittest.TestCase):
    def events(self, names):
        return [(f"2026-12-22T00:{i:02d}:00+00:00", name)
                for i, name in enumerate(names)]

    def test_one_cycle_is_ordered(self):
        self.assertEqual(journal_problems(self.events(
            ["cases-sealed", "arms-started", "arms-completed",
             "seal-verified", "truth-opened", "scored"])), [])

    def test_relaunch_after_scoring_failure_is_ordered(self):
        names = ["cases-sealed", "arms-started", "arms-completed",
                 "seal-verified", "truth-opened",
                 "cases-sealed", "arms-started", "arms-completed",
                 "seal-verified", "truth-opened", "scored"]
        self.assertEqual(journal_problems(self.events(names)), [])

    def test_truth_before_seal_is_flagged(self):
        names = ["cases-sealed", "arms-started", "truth-opened",
                 "seal-verified", "scored"]
        self.assertTrue(journal_problems(self.events(names)))


class DecisionTests(unittest.TestCase):
    def test_no_truncation_is_inconclusive_not_a_pass(self):
        decision = decide(panel(), [])
        self.assertEqual(decision["verdict"], "INCONCLUSIVE-NO-TRUNCATION")

    def test_repair_on_truncated_seed(self):
        decision = decide(panel(dense_t={25400: 0.70},
                                dense_added={25400: [contig()]}), [])
        # retain2 T defaults to clamp unless overridden; force the repair.
        self.assertEqual(decision["repair_set"], [25400])
        self.assertEqual(decision["verdict"], "REPAIR-NOT-OBSERVED")

    def test_repair_requires_margin_and_independence(self):
        per_case = panel(dense_t={25400: 0.70},
                         dense_added={25400: [contig(independent=False)]})
        per_case[25400]["retain2"]["truth31_union_recovery"] = 0.96
        decision = decide(per_case, [])
        self.assertEqual(decision["repair_set"], [25400])
        self.assertEqual(decision["repaired"], [])
        self.assertEqual(decision["verdict"], "BURDEN-FAILS")

    def test_successful_repair(self):
        per_case = panel(dense_t={25400: 0.70},
                         dense_added={25400: [contig()]})
        per_case[25400]["retain2"]["truth31_union_recovery"] = 0.96
        decision = decide(per_case, [])
        self.assertEqual(decision["repaired"], [25400])
        self.assertEqual(decision["verdict"], "REPAIR-OBSERVED")

    def test_regression_precedes_repair(self):
        per_case = panel(dense_t={25400: 0.70, 25401: 0.99},
                         dense_added={25400: [contig()]})
        per_case[25400]["retain2"]["truth31_union_recovery"] = 0.96
        per_case[25401]["retain2"]["truth31_union_recovery"] = 0.90
        decision = decide(per_case, [])
        self.assertEqual(decision["verdict"], "REGRESSION-FAILS")

    def test_healthy_seed_with_added_contig_fails_burden(self):
        decision = decide(panel(healthy_added={25402: [contig()]}), [])
        self.assertFalse(decision["conditions"]["B-honest-burden"])
        self.assertEqual(decision["verdict"], "BURDEN-FAILS")

    def test_mixture_amplification_fails(self):
        decision = decide(panel(mixture_added={25496: [
            contig(independent=False)]}), [])
        self.assertFalse(decision["conditions"]["A-amplification-control"])
        # B already requires independent support for every added contig,
        # so the binding first-applicable verdict names B.
        self.assertEqual(decision["verdict"], "BURDEN-FAILS")

    def test_mixture_inert_is_acceptable(self):
        decision = decide(panel(), [])
        self.assertTrue(decision["conditions"]["A-amplification-control"])

    def test_invalid_precedes_everything(self):
        decision = decide(panel(), ["V0: synthetic"])
        self.assertEqual(decision["verdict"], "INVALID")


if __name__ == "__main__":
    unittest.main()
