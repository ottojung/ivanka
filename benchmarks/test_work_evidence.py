"""Signed work input boundaries: no fact from an unauthenticated flag."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import branch_data
from benchmarks.test_workplan import good_panel
from benchmarks.work_evidence import (
    ARTIFACT_SCHEMA, SCHEMA, latest_tag, load_bundle, manifest,
    panel_from_snapshot, ram_repeat_spans, select_version,
)

MAIN, SNAPSHOT, SOURCE, IMAGE = "1" * 40, "2" * 40, "3" * 40, "4" * 64
REFS = {"refs/heads/main": MAIN, branch_data.REF: SNAPSHOT}
VERSION = {"tool": "ivanka", "kind": "image", "identity": IMAGE,
           "container_image_id": IMAGE, "source_commit": SOURCE,
           "preferred": True, "source_epoch": 1}
BINDING = dict(main_head=MAIN, snapshot=SNAPSHOT, source=SOURCE, identity=IMAGE)


def write_object(folder, value):
    raw = json.dumps(value, sort_keys=True).encode()
    pin = hashlib.sha256(raw).hexdigest()
    (folder / (pin + ".json")).write_bytes(raw)
    return pin


class WorkEvidence(unittest.TestCase):
    def make_bundle(self, root, artifacts):
        (root / "objects").mkdir()
        (root / "receipts").mkdir()
        receipt = write_object(root / "receipts", {"actual_verifier_output": "fixture"})
        pins = [write_object(root / "objects", {
            "schema": ARTIFACT_SCHEMA, **BINDING,
            "verification": {"receipt_sha256": receipt}, **a})
                for a in artifacts]
        doc = {"schema": SCHEMA, **BINDING, "artifacts": pins}
        raw = json.dumps(doc).encode()
        (root / "current.json").write_bytes(raw)
        (root / "current.json.sig").write_bytes(b"fixture signature")
        return pins, receipt

    def verifier(self, raw, signature):
        self.assertTrue(raw)
        self.assertEqual(signature, b"fixture signature")

    def test_attested_fact_and_resolution_binding(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_bundle(root, [
                {"kind": "fact", "name": "synthetic_admitted", "verified": True},
                {"kind": "resolution", "sample": "p", "tool": "iva",
                 "metric": "retired_instructions", "reason": "historical_unrecoverable"},
                {"kind": "repeat_noise", "axis": "ram", "sample": "p", "span": 8192},
                {"kind": "tag_baseline", "tag": "v0.1.0-alpha.8"},
            ])
            facts, resolved, noise, panel, tag = load_bundle(
                root, REFS, VERSION, good_panel(), verifier=self.verifier)
            self.assertEqual(facts, {"synthetic_admitted"})
            self.assertEqual(resolved["p", "iva", "retired_instructions"],
                             "historical_unrecoverable")
            self.assertEqual(noise["ram"]["p"], 8192)
            self.assertEqual(panel, good_panel())
            self.assertEqual(tag, "v0.1.0-alpha.8")
            with self.assertRaisesRegex(ValueError, "stale"):
                load_bundle(root, {**REFS, branch_data.REF: "9" * 40},
                            VERSION, good_panel(), verifier=self.verifier)

    def test_tampered_artifact_and_receipt_fail_closed(self):
        for target in ("objects", "receipts"):
            with self.subTest(target=target), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                pins, receipt = self.make_bundle(root, [
                    {"kind": "fact", "name": "synthetic_admitted", "verified": True}])
                pin = pins[0] if target == "objects" else receipt
                (root / target / (pin + ".json")).write_text("{}")
                with self.assertRaisesRegex(ValueError, "digest differs"):
                    load_bundle(root, REFS, VERSION, good_panel(), verifier=self.verifier)

    def test_signature_failure_and_conflicting_metric_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            self.make_bundle(root, [
                {"kind": "metric", "sample": "p", "tool": "ivanka",
                 "metric": "covered_alignment", "value": 99999}])
            def reject(*_):
                raise ValueError("invalid signature")
            with self.assertRaisesRegex(ValueError, "invalid signature"):
                load_bundle(root, REFS, VERSION, good_panel(), verifier=reject)
            with self.assertRaisesRegex(ValueError, "conflicts"):
                load_bundle(root, REFS, VERSION, good_panel(), verifier=self.verifier)

    def test_version_selection_never_mixes_images(self):
        overlay = {**VERSION, "kind": "overlay", "identity": "5" * 64,
                   "source_epoch": 999}
        evidence = {"image_versions": [VERSION, overlay]}
        self.assertEqual(select_version(evidence), VERSION)
        with self.assertRaises(ValueError):
            select_version(evidence, overlay["identity"])
        with self.assertRaises(ValueError):
            select_version({"image_versions": [VERSION, {**VERSION,
                "identity": "6" * 64, "container_image_id": "6" * 64}]})

    def test_canonical_manifest_and_partial_snapshot(self):
        def run(cohort, prefix, count):
            return {"cohort": cohort, "expected_sample_count": count,
                    "source_manifest_sha256": "1" * 64,
                    "alignment_revision": "uncovered_whole_seed_max_v1",
                    "tools": ["ivanka", "iva", "abyss", "haploflow", "megahit",
                              "spades", "velvet"],
                    "samples": [{"alias": f"{prefix}{i:03d}",
                                 "failures": ["abyss"],
                                 "score": {"iva": 999},
                                 "diagnostics": {"iva": {
                                     "covered_alignment_score": 900,
                                     "peak_ram_observed_mib": 1,
                                     "uncovered_exact_mean_pair_nll": 20,
                                     "exact_coverage_breadth_ge_1": 1,
                                     "kernel_instructions_user": 1234}}}
                                for i in range(1, count + 1)]}
        report = {"runs": [run("real", "R", 198), run("synthetic", "H", 464)]}
        self.assertEqual(len(manifest(report)), 2)
        version = {**VERSION, "cases": [
            {"cohort": "real", "canonical_alias": "R001", "outcome": "success",
             "covered_score": 950, "input_sha256": "8" * 64,
             "evidence_sha256": "9" * 64, "diagnostics": {}},
            {"cohort": "synthetic", "canonical_alias": "H001-1111111111111111",
             "input_variant": "1" * 64, "outcome": "success", "covered_score": 9999},
        ]}
        panel = panel_from_snapshot(report, {}, version)
        self.assertEqual(len(panel.rows), 662)
        r = next(r for r in panel.rows if r.id == "R001")
        self.assertEqual(r.value("covered_alignment", "ivanka"), 950)
        self.assertEqual(r.value("covered_alignment", "iva"), 900)
        self.assertEqual(r.value("peak_ram", "iva"), 1048576)
        self.assertEqual(r.value("likelihood", "iva"), 20)
        self.assertIsNone(r.value("exact_coverage", "iva"))
        self.assertIsNone(r.value("retired_instructions", "iva"))
        self.assertIsNone(r.value("covered_alignment", "abyss"))
        h = next(r for r in panel.rows if r.id == "H001")
        self.assertFalse(h.success("ivanka"))
        report["runs"][0]["samples"].pop()
        with self.assertRaises(ValueError):
            manifest(report)

    def test_repeat_ranges_require_distinct_successful_receipts(self):
        case = {"canonical_alias": "R001", "input_sha256": "8" * 64,
                "outcome": "success", "evidence_sha256": "9" * 64,
                "diagnostics": {"peak_ram_observed_mib": 10}}
        other = {**case, "evidence_sha256": "a" * 64,
                 "diagnostics": {"peak_ram_observed_mib": 12}}
        self.assertEqual(ram_repeat_spans({"cases": [case], "other_attempts": [case]}), {})
        self.assertEqual(ram_repeat_spans({"cases": [case], "other_attempts": [other]}),
                         {"R001": 2 * 1048576})

    def test_latest_tag_numeric_order_not_lexicographic(self):
        refs = ("a refs/tags/v0.1.0-alpha.9^{}\n"
                "b refs/tags/v0.1.0-alpha.10^{}\n"
                "c refs/tags/v0.1.0-alpha.99\n"
                "d refs/tags/assembler-bench-independent-2026-11-24^{}\n")
        with patch("benchmarks.work_evidence.subprocess.check_output", return_value=refs):
            self.assertEqual(latest_tag(), "v0.1.0-alpha.10")


if __name__ == "__main__":
    unittest.main()
