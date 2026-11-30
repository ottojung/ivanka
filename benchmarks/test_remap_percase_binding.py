"""Minimal regression for independent per-case manifest validation."""
import copy
import unittest

from assembler_bench import remap_cohort_publication as pub
from assembler_bench import remap_runner as runner


def case(alias, cohort, first):
    reads = {"R1": first * 64, "R2": "b" * 64}
    inputs = {"read_sha256": reads, "paired_input_sha256": runner.digest(reads),
              "canonical_manifest_sha256": runner.single_case_manifest(
                  alias, reads["R1"], reads["R2"])}
    record = {"alias": alias, "cohort": cohort, "inputs": inputs}
    return record, {"alias": alias, "cohort": cohort, "read_sha256": reads}


class PerCaseBindingTests(unittest.TestCase):
    def test_distinct_cases_and_isolated_bad_delivery(self):
        first, original1 = case("R001", "real", "a")
        second, original2 = case("R002", "real", "c")
        bad = copy.deepcopy(second)
        bad["inputs"]["canonical_manifest_sha256"] = first["inputs"]["canonical_manifest_sha256"]
        manifest = {"cases": [original1, original2]}
        good, proof = pub.filter_deliveries_against_original(
            {"real": [{"run_id": "remap-fixture", "receipts": [first, second, bad],
                       "plans": [first, second, second]}]}, manifest)
        self.assertEqual(good["real"][0]["receipts"], [first, second])
        self.assertEqual(len(set(proof["per_case_manifests"].values())), 2)
        self.assertEqual(len(proof["skipped"]), 1)
