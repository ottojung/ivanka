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
        self.assertIn("R001:candidate_alignment_unavailable", r["errors"])
        self.assertEqual(r["comparisons"]["real"]["iva"]["weighted_alignment_pairs"], 0)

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

    def test_verified_legacy_source_is_available_to_raw_join(self):
        from types import SimpleNamespace
        from copy import deepcopy
        from benchmarks.assembler_bench.mixture_canonical import base_measurement
        from benchmarks.assembler_bench.mixture_publication import base_key
        source = {"image_sha256": "a"*64, "covered_sha256": "b"*64,
                  "reads": {"R1": "c"*64, "R2": "d"*64}}
        r = Registry.__new__(Registry)
        r.digest = "e"*64
        r.attached = {}
        rescore = {"covered": {"score": 10},
                   "uncovered": {"score": 100, "score_origin": PHYSICAL_ORIGIN},
                   "low_coverage": {}}
        r.extended = SimpleNamespace(digest="f"*64,
            lookup=lambda *args: rescore,
            entries={"real:R053:minia": {"source": source}})
        run = {"cohort": "real", "id": "test", "images": {"minia": "a"*64},
               "tools": ["minia"], "expected_sample_count": 1, "sample_count": 1,
               "samples": [{"alias": "R053", "score": {"minia": 10},
                            "seconds": {}, "failures": [],
                            "measurement_evidence": {"minia": {}}}]}
        old = deepcopy(run)
        r.migrate({"runs": [run]})
        row = run["samples"][0]
        expected = {"alias": "R053", "tool": "minia",
                    "image_sha256": source["image_sha256"],
                    "covered_sha256": source["covered_sha256"], "score": 123}
        registry = {"base": {base_key("R053", "minia", source["image_sha256"],
                                  source["covered_sha256"]): expected}}
        self.assertEqual(base_measurement(row, "minia", registry), expected)
        self.assertEqual(row["score"]["minia"], 100)
        bad = deepcopy(old)
        bad["samples"][0]["measurement_evidence"]["minia"]["image_sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "legacy canonical source differs"):
            r.migrate({"runs": [bad]})
        r.extended.lookup = lambda *args: None
        r.migrate({"runs": [old]})
        self.assertEqual(old["samples"][0]["measurement_evidence"]["minia"], {})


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


class LegacyCorrectionTests(unittest.TestCase):
    def setUp(self):
        from copy import deepcopy
        from benchmarks.assembler_bench.uncovered_legacy_pilots import CORRECTION
        self.proof = deepcopy(CORRECTION)
        p = self.proof
        self.case = {
            "cohort": "synthetic", "canonical_alias": "H192",
            "score": p["historical_covered_score"],
            "input_sha256": p["historical_input_sha256"],
            "truth_sha256": p["historical_truth_sha256"],
            "output_sha256": p["historical_scratch_output_sha256"],
        }
        self.evidence = {"assemblers": [{"id": "unicycler", "cases": [self.case]}]}
        self.run = {"cohort": "synthetic", "id": "test",
                    "images": {"unicycler": "a"}, "tools": ["unicycler"],
                    "expected_sample_count": 1, "sample_count": 1,
                    "samples": [{"alias": "H192", "score": {"unicycler": self.case["score"]},
                                 "seconds": {}, "failures": [],
                                 "measurement_evidence": {"unicycler": deepcopy(self.case)}}]}
        self.registry = Registry.__new__(Registry)
        self.registry.digest = "a"*64
        from benchmarks.uncovered_consensus import SYNTHETIC_ORIGIN
        self.registry.attached = {("synthetic", "H192", "unicycler"): {
            "covered": {"score": p["corrected_covered_score"]},
            "uncovered": {"score": 9943.998294904695, "score_origin": SYNTHETIC_ORIGIN},
            "low_coverage": {},
            "legacy_covered_truth_correction": self.proof,
        }}

    def test_exact_correction_preserved_across_refresh(self):
        from copy import deepcopy
        from benchmarks.assembler_bench.px_cohort_ingest import assert_no_stale_scores
        from benchmarks.assembler_bench.public_validation import check_joined_measurements
        old = {"runs": [deepcopy(self.run)]}
        new = self.registry.migrate({"runs": [deepcopy(self.run)]})
        run = new["runs"][0]
        row = run["samples"][0]
        self.assertEqual(row["diagnostics"]["unicycler"]["covered_alignment_score"],
                         self.proof["corrected_covered_score"])
        self.assertEqual(row["measurement_evidence"]["unicycler"]["input_sha256"],
                         self.proof["canonical_input_sha256"])
        self.assertEqual(check_joined_measurements(run, self.evidence), {"unicycler": {"H192"}})
        assert_no_stale_scores(new, self.evidence)
        monotone(old, new, migrate_alignment=True)
        monotone(new, deepcopy(new))
        # Existing migrated-but-unavailable arm can acquire the exact proof.
        missing = deepcopy(new)
        missing_row = missing["runs"][0]["samples"][0]
        missing_row["score"]["unicycler"] = None
        missing_row["diagnostics"]["unicycler"]["covered_alignment_score"] = self.case["score"]
        missing_row["measurement_evidence"]["unicycler"] = deepcopy(self.case)
        monotone(missing, new)
        bad = deepcopy(new)
        bad["runs"][0]["samples"][0]["measurement_evidence"]["unicycler"].pop("legacy_covered_truth_correction")
        with self.assertRaises(ValueError):
            monotone(new, bad)

    def test_canonical_collision_keeps_corrected_pilot_separate(self):
        from copy import deepcopy
        from benchmarks.assembler_bench.px_cohort_ingest import _corrected_pilot_collision
        report = self.registry.migrate({"runs": [deepcopy(self.run)]})
        item = self.evidence["assemblers"][0]
        for key in ("source_commit", "adapter_commit", "image_sha256"):
            item[key] = "a"
        proof = self.proof
        case = dict(self.case, score=proof["corrected_covered_score"],
                    input_sha256=proof["canonical_input_sha256"],
                    output_sha256=proof["covered_output_sha256"],
                    source_commit="a", adapter_commit="a", image_sha256="a")
        self.assertTrue(_corrected_pilot_collision(report, item, case))
        for key in ("score", "input_sha256", "output_sha256", "image_sha256"):
            self.assertFalse(_corrected_pilot_collision(report, item, dict(case, **{key: None})))
        self.assertFalse(_corrected_pilot_collision(report, item, dict(case, canonical_alias="H193")))

    def test_wrong_alias_and_evidence_are_rejected(self):
        from copy import deepcopy
        from benchmarks.assembler_bench.uncovered_legacy_pilots import check_correction
        from benchmarks.assembler_bench.public_validation import check_joined_measurements
        with self.assertRaises(ValueError):
            check_correction("synthetic", "H193", "unicycler", self.proof,
                             self.proof["corrected_covered_score"])
        new = self.registry.migrate({"runs": [deepcopy(self.run)]})
        row = new["runs"][0]["samples"][0]
        row["measurement_evidence"]["unicycler"]["truth_sha256"] = "f"*64
        with self.assertRaises(ValueError):
            check_joined_measurements(new["runs"][0], self.evidence)
