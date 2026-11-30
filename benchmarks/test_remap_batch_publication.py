"""Batch publication preserves receipt-level joins and final derived matrices."""
import copy
import unittest
from unittest.mock import patch

from assembler_bench import remap_diagnostic as remap


def registry():
    return {"schema": remap.REGISTRY_SCHEMA, "tool_id": remap.TOOL_ID,
            "label": remap.LABEL, "method_kind": remap.METHOD_KIND, "de_novo": False,
            "invocation": "micall analyze sample", "image": {"sha256": "a" * 64,
                "reuse": "frozen-clinical-base"}, "source_commit": "b" * 40,
            "frozen_master_commit": "b" * 40, "reference_panel_sha256": "c" * 64,
            "inputs": {"real": "d" * 64, "synthetic": "d" * 64},
            "guard": {"max_wall_seconds": 2400, "max_rss_bytes": 4_000_000_000,
                      "cpu_allocation": 2, "exclusive_execution_slot": True,
                      "kernel_enforcement": False}, "acceptance_effect": "none",
            "enabled": True}


def delivery(alias, cohort, score):
    reads = {"R1": "e" * 64, "R2": "f" * 64}
    case = {"alias": alias, "status": "measured", "score": score, "seconds": 1,
            "reference_panel_sha256": "c" * 64, "canonical_manifest_sha256": "d" * 64,
            "receipt_sha256": "1" * 64, "read_sha256": reads}
    rows = {"schema": remap.ROWS_SCHEMA, "tool_id": remap.TOOL_ID,
            "method_kind": remap.METHOD_KIND, "mode": remap.METHOD_KIND, "denovo": False,
            "run_id": "remap-" + alias.lower(), "image_sha256": "a" * 64,
            "frozen_master_commit": "b" * 40, "invocation_sha256": "2" * 64,
            "cohort": cohort, "cases": [case]}
    return rows, {alias: {"read_sha256": reads, "canonical_manifest_sha256": "d" * 64}}


def run(cohort, aliases):
    return {"cohort": cohort, "tools": ["iva"], "expected_sample_count": len(aliases),
            "samples": [{"alias": a, "score": {"iva": 1}, "seconds": {"iva": 1}}
                        for a in aliases]}


class BatchPublicationTests(unittest.TestCase):
    def test_batch_equals_sequential_and_refreshes_once_per_run(self):
        report = {"schema": "ivanka.assembler-bench.public.v1", "runs": [
            run("real", ["R001", "R002"]), run("synthetic", ["H001"]),
            run("combined", ["R-R001", "R-R002", "S-H001"])]}
        original = copy.deepcopy(report)
        deliveries = [delivery("R001", "real", 2), delivery("R002", "real", 3),
                      delivery("H001", "synthetic", 4)]
        expected = report
        joins = []
        for rows, inputs in deliveries:
            expected, joined = remap.merge_diagnostic_report(expected, registry(), rows, inputs)
            joins.append(joined)
        with patch.object(remap, "public_matrix", wraps=remap.public_matrix) as matrix:
            actual, counts = remap.merge_diagnostic_reports(report, registry(), deliveries)
            self.assertEqual(matrix.call_count, 3)
        self.assertEqual(actual, expected)
        self.assertEqual(counts, joins)
        self.assertEqual(report, original)
        conflicting = delivery("R001", "real", 99)
        with self.assertRaises(ValueError):
            remap.merge_diagnostic_reports(report, registry(), deliveries + [conflicting])
        self.assertEqual(report, original)
