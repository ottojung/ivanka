#!/usr/bin/env python3
"""Fixture tests for the bounded runner (no third-party dependencies).

The fixtures are generated nonclinical ACGT inputs (``fixture_validation``);
the child is a deterministic FASTA consumer, never the frozen stitcher.  The
real stitcher is exercised only by ``fixture_harness.py``, which needs a
MiCall pin and is not part of this fast suite.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import bounded_stitcher as bs
import fixture_validation as fv

CONSUMER = HERE / "fixture_consumer.py"

MIB = 1024 * 1024


class FixtureGenerationTests(unittest.TestCase):
    def test_generation_is_deterministic(self):
        first = fv.generate_fixtures()
        second = fv.generate_fixtures()
        self.assertEqual({name: fixture.content for name, fixture in first.items()},
                         {name: fixture.content for name, fixture in second.items()})

    def test_structural_facts_match_the_generated_bytes(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        paths = fv.write_fixtures(directory)
        for name, fixture in fv.generate_fixtures().items():
            with self.subTest(fixture=name):
                self.assertEqual(paths[name].read_bytes(), fixture.content)
                if fixture.contigs is None:
                    with self.assertRaises(ValueError):
                        fv.read_fasta(paths[name])
                    continue
                records = fv.read_fasta(paths[name])
                self.assertEqual(len(records), fixture.contigs)
                self.assertEqual(sum(len(sequence) for _n, sequence in records),
                                 fixture.total_bases)
                sequences = [sequence for _n, sequence in records]
                self.assertEqual(fv.max_kmer_occurrences(sequences),
                                 fixture.max_kmer_occurrences)

    def test_absent_fixture_is_never_written(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        directory = Path(tmp.name)
        paths = fv.write_fixtures(directory)
        self.assertNotIn(fv.ABSENT_FIXTURE, {path.name for path in paths.values()})
        self.assertFalse((directory / fv.ABSENT_FIXTURE).exists())

    def test_declared_bound_is_a_valid_profile(self):
        profile = bs.Profile(fv.DECLARED_HARD_LIMIT, fv.DECLARED_SOFT_LIMIT,
                             fv.DECLARED_ADDRESS_SPACE, fv.DECLARED_WALL_SECONDS)
        self.assertLess(profile.soft_limit, profile.hard_limit)
        self.assertGreaterEqual(profile.address_space, 1 * 1024 ** 3)
        self.assertGreater(profile.wall_seconds, 0)


class BoundedFixtureRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.directory = Path(self.tmp.name)
        self.paths = fv.write_fixtures(self.directory / "fixtures")
        self.fixtures = fv.generate_fixtures()
        self.idle = lambda: (True, "test idle")

    def profile(self, *, soft=fv.DECLARED_SOFT_LIMIT,
                hard=fv.DECLARED_HARD_LIMIT,
                address=fv.DECLARED_ADDRESS_SPACE,
                wall=fv.DECLARED_WALL_SECONDS):
        return bs.Profile(hard, soft, address, wall)

    def run_consumer(self, name, *, allocate=0, hold=0.0, profile=None, input_path=None):
        out = self.directory / "runs" / name
        summary = out / "summary.json"
        record = bs.run_bounded(
            [sys.executable, str(CONSUMER),
             str(input_path or self.paths[name]), str(summary),
             "--allocate-bytes", str(allocate),
             "--hold-seconds", str(hold)],
            profile or self.profile(), out,
            sampler_interval=0.01, idle_check=self.idle,
        )
        return record, summary

    def read_summary(self, path):
        return json.loads(path.read_text())

    def test_perfect_input_is_transported_and_summarized(self):
        # Hold the allocation across several sampler intervals so the sampled
        # tree peak cannot race a short-lived child.
        record, summary_path = self.run_consumer("perfect", allocate=32 * MIB, hold=0.2)
        self.assertEqual(record["classification"], "success")
        self.assertEqual(record["exit_code"], 0)
        summary = self.read_summary(summary_path)
        self.assertEqual(summary["input_sha256"], self.fixtures["perfect"].sha256)
        self.assertEqual(summary["contigs"], 3)
        self.assertEqual(summary["total_bases"], 1900)
        self.assertEqual(summary["max_kmer_occurrences_30"], 2)
        # The declared bound is measured, not just asserted: the child really
        # held the allocation and the sampled tree peak saw it.
        self.assertGreaterEqual(record["sampled_tree_peak_rss_bytes"], 32 * MIB)
        self.assertLessEqual(record["sampled_tree_peak_rss_bytes"],
                             fv.DECLARED_HARD_LIMIT)
        self.assertLessEqual(record["child_ru_maxrss_bytes"], fv.DECLARED_HARD_LIMIT)
        self.assertLess(record["sampled_tree_peak_rss_bytes"],
                        fv.DECLARED_SOFT_LIMIT)
        self.assertEqual(record["profile"], {
            "hard_limit": fv.DECLARED_HARD_LIMIT,
            "soft_limit": fv.DECLARED_SOFT_LIMIT,
            "address_space": fv.DECLARED_ADDRESS_SPACE,
            "wall_seconds": fv.DECLARED_WALL_SECONDS,
        })
        on_disk = json.loads((self.directory / "runs" / "perfect" / "measure.json").read_text())
        self.assertEqual(on_disk, record)

    def test_ambiguous_repeat_is_preserved_byte_for_byte(self):
        record, summary_path = self.run_consumer("ambiguous-repeat", allocate=8 * MIB)
        self.assertEqual(record["classification"], "success")
        summary = self.read_summary(summary_path)
        self.assertEqual(summary["input_sha256"],
                         self.fixtures["ambiguous-repeat"].sha256)
        expected = fv.read_fasta(self.paths["ambiguous-repeat"])
        self.assertEqual([(row["name"], row["length"]) for row in summary["records"]],
                         [(name, len(sequence)) for name, sequence in expected])
        # The repeated unit is visible in the input, so this case exercises
        # ambiguity rather than being another unique-overlap run: one 30-mer
        # occurs in all three contigs, while exact overlaps alone give at
        # most 2.
        self.assertEqual(summary["max_kmer_occurrences_30"], 3)
        self.assertGreater(summary["max_kmer_occurrences_30"], 2)
        self.assertGreater(summary["repeated_kmers_30"], 0)
        self.assertLessEqual(record["sampled_tree_peak_rss_bytes"],
                             fv.DECLARED_HARD_LIMIT)

    def test_low_depth_fixture_runs_within_the_declared_bound(self):
        record, summary_path = self.run_consumer("low-depth", allocate=16 * MIB)
        self.assertEqual(record["classification"], "success")
        summary = self.read_summary(summary_path)
        self.assertEqual(summary["contigs"], 2)
        self.assertEqual(summary["total_bases"], 440)
        self.assertEqual(self.fixtures["low-depth"].shortest_overlap, 45)
        self.assertLessEqual(record["sampled_tree_peak_rss_bytes"],
                             fv.DECLARED_HARD_LIMIT)

    def test_empty_fixture_is_a_legitimate_zero_contig_input(self):
        record, summary_path = self.run_consumer("empty")
        self.assertEqual(record["classification"], "success")
        summary = self.read_summary(summary_path)
        self.assertEqual((summary["contigs"], summary["total_bases"]), (0, 0))

    def test_absent_artifact_is_refused_before_any_output(self):
        absent = self.directory / "fixtures" / fv.ABSENT_FIXTURE
        with self.assertRaises(ValueError):
            bs.verify_input_identity(absent, "0" * 64)
        out = self.directory / "runs" / "absent"
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            bs.main(["run", "--out", str(out), "--no-idle-gate",
                     "--input", str(absent),
                     "--expected-input-sha256", "0" * 64,
                     "--", sys.executable, str(CONSUMER),
                     str(absent), str(out / "summary.json")])
        self.assertNotEqual(raised.exception.code, 0)
        self.assertFalse((out / "status.jsonl").exists())
        self.assertFalse((out / "measure.json").exists())
        self.assertFalse((out / "summary.json").exists())

    def test_malformed_fixture_fails_honestly(self):
        record, summary_path = self.run_consumer("malformed")
        self.assertEqual(record["classification"], "child_error")
        self.assertNotEqual(record["exit_code"], 0)
        # No fabricated summary for an input that is not FASTA.
        self.assertFalse(summary_path.exists())
        self.assertTrue((self.directory / "runs" / "malformed" / "measure.json").is_file())
        self.assertIn("sequence before any header",
                      (self.directory / "runs" / "malformed" / "stdout.log").read_text())

    def test_soft_limit_stops_a_fixture_child(self):
        record, summary_path = self.run_consumer(
            "perfect", allocate=256 * MIB,
            profile=self.profile(soft=64 * MIB, hard=128 * MIB, address=1 * 1024 ** 3),
        )
        self.assertEqual(record["classification"], "soft_limit")
        self.assertNotEqual(record["exit_code"], 0)
        self.assertFalse(summary_path.exists())
        self.assertGreaterEqual(record["sampled_tree_peak_rss_bytes"], 64 * MIB)
