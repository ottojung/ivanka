import unittest
from benchmarks.expanded.gate import summarize_gate, SCORE_ORIGIN
from benchmarks.uncovered_consensus import PHYSICAL_ORIGIN
from benchmarks.assembler_bench.uncovered_publication import Registry, REVISION
from benchmarks.assembler_bench.current_publish import monotone


class MigrationTests(unittest.TestCase):
    def test_px_stale_guard_checks_covered_evidence_after_migration(self):
        from benchmarks.assembler_bench.px_cohort_ingest import assert_no_stale_scores
        report = {"runs": [{"cohort": "real", "alignment_revision": REVISION,
                            "samples": [{"alias": "R001",
                                         "score": {"minia": 99, "skesa": None},
                                         "diagnostics": {
                                             "minia": {"covered_alignment_score": 10},
                                             "skesa": {"covered_alignment_score": 20}}}]}]}
        evidence = {"assemblers": [
            {"id": tool, "cases": [{"cohort": "real", "canonical_alias": "R001",
                                    "score": score}]}
            for tool, score in (("minia", 10), ("skesa", 20))]}
        assert_no_stale_scores(report, evidence)
        evidence["assemblers"][1]["cases"][0]["score"] = 21
        with self.assertRaisesRegex(ValueError, "preexisting sample score"):
            assert_no_stale_scores(report, evidence)

    def test_gate_never_compares_mixed_revisions(self):
        row = {"id": "R001", "cohort": "real", "input_sha256": "a"*64,
               "results": {
                   "ivanka": {"status": "success", "score": 10, "sha256": "b"*64,
                              "score_origin": PHYSICAL_ORIGIN},
                   "iva": {"status": "success", "score": 20, "sha256": "c"*64,
                           "score_origin": SCORE_ORIGIN}}}
        r = summarize_gate([row], real_count=1, cohorts=("real",))
        self.assertFalse(r["pass"])
        self.assertIn("R001:iva:invalid_success_evidence", r["errors"])
        self.assertEqual(r["comparisons"]["real"]["iva"]["score_pairs"], 0)

    def test_migrate_preserves_covered_and_leaves_unverified_missing(self):
        r = Registry.__new__(Registry)
        r.digest = "a"*64
        r.attached = {("real", "R001", "ivanka"): {
            "covered": {"score": 10}, "uncovered": {"score": 100, "score_origin": PHYSICAL_ORIGIN},
            "low_coverage": {"uncovered_final_acgt_bases": 100,
                             "covered_final_acgt_bases": 10,
                             "low_coverage_acgt_bases": 90,
                             "low_coverage_acgt_fraction": .9}}}
        run = {"cohort": "real", "id": "test", "images": {"ivanka": "b", "iva": "c"},
               "tools": ["ivanka", "iva"], "expected_sample_count": 1, "sample_count": 1,
               "samples": [{"alias": "R001", "score": {"ivanka": 10, "iva": 20},
                            "seconds": {"ivanka": 3, "iva": 4}, "failures": []}]}
        import copy
        old = {"runs": [copy.deepcopy(run)]}
        new = r.migrate({"runs": [run]})
        self.assertEqual(run["alignment_revision"], REVISION)
        self.assertEqual(run["samples"][0]["score"], {"ivanka": 100, "iva": None})
        self.assertEqual(run["samples"][0]["diagnostics"]["iva"]["covered_alignment_score"], 20)
        with self.assertRaises(ValueError):
            monotone(old, new)
        monotone(old, new, migrate_alignment=True)
        with self.assertRaises(ValueError):
            monotone(new, old)


class PhysicalAlignmentParityTests(unittest.TestCase):
    def test_literal_ambiguity_mismatch_preserves_exact_alignment(self):
        import random
        from benchmarks.reference_panel import best_panel_alignment
        from benchmarks.uncovered_scoring import physical_alignment
        rng = random.Random(721)
        for i in range(40):
            ref = "".join(rng.choices("ACGTN", k=100 + i))
            seq = list(ref)
            for n in rng.sample(range(len(seq)), 12):
                seq[n] = rng.choice("RYSWKMBDHVX-")
            seq = "".join(seq)
            sequences = [seq, seq[10:70], ref[::-1]]
            panel = (("r", ref), ("other", ref[::-1]))
            self.assertEqual(best_panel_alignment(sequences, panel),
                             physical_alignment(sequences, panel))
        self.assertEqual(physical_alignment([], (("r", "A"),))["score"], 0)
        with self.assertRaises(ValueError):
            physical_alignment(["A"], (("r", "R"),))
