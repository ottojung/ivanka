"""No private inputs or assembly execution: small exact table fixtures."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assembler_bench.current_exact import (
    Readback, Registry, SOURCE_SHA256, MODULE_COMMIT, METHOD,
    binding, key, verify, sha,
)
from assembler_bench.exact_cache import sidecar
from produce_exact_coverage import summarize


class CurrentExactTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.final = self.root / "conseq.csv"
        self.final.write_text("region,consensus-percent-cutoff,sequence\nfixture,MAX,ACGT\n")
        self.reads = ["1"*64, "2"*64]
        self.image = "3"*64
        self.source = binding(self.image, self.reads, sha(self.final))
        self.folder = sidecar(self.root, "real", "private-fixture", "iva", candidate="iva")
        self.folder.mkdir(parents=True)
        self.table = self.folder / "exact_coverage.csv"
        self.table.write_text(
            "contig,position,exact_coverage,exact_coverage_overlapped\n"
            "fixture,1,2,1\nfixture,2,0,0\nfixture,3,1,0\nfixture,4,4,3\n")
        self.doc = {
            "method": METHOD, "overlap_size": 70,
            "micall_fork_source_commit": MODULE_COMMIT,
            "micall_exact_coverage_module_sha256": SOURCE_SHA256,
            "source_image_sha256": self.image,
            "source_fastq_sha256": self.reads,
            "source_conseq_sha256": self.source["conseq_sha256"],
            "contig": "fixture", "bases": 4,
            "selected_sequence_sha256": hashlib.sha256(b"ACGT").hexdigest(),
            "exact_coverage_sha256": sha(self.table),
            "tracks": {"exact_coverage": summarize([2,0,1,4]),
                       "exact_coverage_overlapped": summarize([1,0,0,3])},
            "uncovered": 1,
        }
        self.seal()

    def seal(self):
        (self.folder / "provenance.json").write_text(json.dumps(self.doc))

    def args(self):
        return ("real", "private-fixture", "iva", self.image, self.reads,
                self.final, self.source["conseq_sha256"])

    def test_readback_and_registry_match_exact_arm(self):
        b = Readback(self.root, self.root)
        metrics, profile = b.attach(*self.args())
        self.assertEqual(metrics["exact_coverage_zero_count"], 1)
        self.assertEqual(profile["inner_70"], [1,0,0,3])
        path = self.root / "registry.json"
        digest = b.write(path)
        self.assertNotIn("private-fixture", path.read_text())
        self.assertNotIn(str(self.root), path.read_text())
        r = Registry(path, digest)
        self.assertEqual(r.attach(*self.args()), (metrics, profile))
        r.finish()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            r.attach(*self.args())
        with self.assertRaisesRegex(ValueError, "unmatched"):
            Registry(path, digest).finish()
        with self.assertRaisesRegex(ValueError, "digest"):
            Registry(path, "a"*64)
        self.assertIn(key("real", "private-fixture", "iva"), b.entries)

    def test_changed_source_and_summary_never_attach(self):
        self.doc["source_fastq_sha256"] = self.reads[::-1]
        self.seal()
        b = Readback(self.root, self.root)
        self.assertEqual(b.attach(*self.args()), ({}, None))
        self.assertEqual(b.counts["real:rejected"], 1)
        self.doc["source_fastq_sha256"] = self.reads
        self.doc["tracks"]["exact_coverage"]["mean"] += 1
        self.seal()
        with self.assertRaisesRegex(ValueError, "summary"):
            verify(self.folder, self.final, self.source)

    def test_invalid_inner_depth_and_missing(self):
        self.table.write_text(self.table.read_text().replace("fixture,2,0,0", "fixture,2,0,1"))
        self.doc["exact_coverage_sha256"] = sha(self.table)
        self.seal()
        with self.assertRaisesRegex(ValueError, "depth"):
            verify(self.folder, self.final, self.source)
        (self.folder / "provenance.json").unlink()
        b = Readback(self.root, self.root)
        self.assertEqual(b.attach(*self.args()), ({}, None))
        self.assertEqual(b.counts["real:missing"], 1)

    def test_registry_rechecks_binding(self):
        b = Readback(self.root, self.root)
        b.attach(*self.args())
        path = self.root / "registry.json"
        r = Registry(path, b.write(path))
        args = list(self.args())
        args[4] = self.reads[::-1]
        with self.assertRaisesRegex(ValueError, "source differs"):
            r.attach(*args)
        self.assertEqual(r.attach(*self.args())[0]["exact_coverage_length"], 4)


class ExactMonotoneTest(unittest.TestCase):
    def test_previously_verified_diagnostics_cannot_disappear(self):
        import copy
        from assembler_bench.current_publish import monotone
        run = {"cohort":"real", "id":"real", "images":{"iva":"3"*64},
               "tools":["iva"], "expected_sample_count":1,
               "tool_progress":{"iva":{"finished":1}},
               "samples":[{"alias":"R001","score":{"iva":1},"seconds":{"iva":1},
                           "diagnostics":{"iva":{"exact_coverage_zero_count":2}},
                           "exact_profiles":{"iva":{"coverage_csv_sha256":"4"*64}}}]}
        prior = {"runs":[run]}
        now = copy.deepcopy(prior)
        monotone(prior, now)
        now["runs"][0]["samples"][0]["diagnostics"]["iva"].clear()
        with self.assertRaisesRegex(ValueError, "metric changed"):
            monotone(prior, now)
        now = copy.deepcopy(prior)
        now["runs"][0]["samples"][0]["exact_profiles"].clear()
        with self.assertRaisesRegex(ValueError, "profile changed"):
            monotone(prior, now)


class PublicExactProfileTest(unittest.TestCase):
    def fixture(self):
        # A short final bin tests weighted, not unweighted, mean validation.
        from assembler_bench.metric_catalog_exact import values
        full = summarize([3] * 64 + [0])
        inner = summarize([1] * 64 + [0])
        return {
            "score": {"iva": 1},
            "diagnostics": {"iva": values({"tracks": {
                "exact_coverage": full,
                "exact_coverage_overlapped": inner}})},
            "exact_profiles": {"iva": {
                "selected_length": 65,
                "implementation_sha256": SOURCE_SHA256,
                "selected_sequence_sha256": "1" * 64,
                "coverage_csv_sha256": "2" * 64,
                "full_span": full["depth_profile"],
                "inner_70": inner["depth_profile"]}},
        }

    def test_profile_consistent(self):
        from assembler_bench.public_case_metrics import validate_exact_profiles
        sample = self.fixture()
        validate_exact_profiles(sample, ["iva"])
        # The same report can carry unrelated neutral diagnostic metadata.
        sample["diagnostics"]["iva"]["runtime_note"] = "fixture"
        validate_exact_profiles(sample, ["iva"])

    def test_profile_inconsistent(self):
        from assembler_bench.public_case_metrics import validate_exact_profiles
        for name, mutate in (
            ("mean", lambda s: s["diagnostics"]["iva"].update(
                exact_coverage_mean=1)),
            ("zero_count", lambda s: s["diagnostics"]["iva"].update(
                exact_coverage_zero_count=66)),
            ("breadth", lambda s: s["diagnostics"]["iva"].update(
                exact_coverage_breadth_ge_100=1)),
            ("bins", lambda s: s["exact_profiles"]["iva"]["full_span"].pop()),
            ("interior", lambda s: s["exact_profiles"]["iva"]["inner_70"].__setitem__(0, 4)),
            ("failure", lambda s: s.update(failures=["iva"])),
            ("missing", lambda s: s["score"].clear()),
        ):
            with self.subTest(name=name):
                sample = self.fixture()
                mutate(sample)
                with self.assertRaises(ValueError):
                    validate_exact_profiles(sample, ["iva"])

    def test_rounding_is_not_a_breadth_error(self):
        from assembler_bench.public_case_metrics import validate_exact_profiles
        sample = self.fixture()
        m = sample["diagnostics"]["iva"]
        m["exact_coverage_breadth_ge_3"] = m["exact_coverage_breadth_ge_1"] + 1e-16
        validate_exact_profiles(sample, ["iva"])
