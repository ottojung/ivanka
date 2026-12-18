"""A candidate likelihood refused at the primary budget may be retried once, beside it."""
import json
import tempfile
import unittest
from pathlib import Path

from benchmarks import work_candidate_synthetic_diagnostics as diag
from benchmarks.assembler_bench import exact_likelihood as exact


def refusal(**changes):
    proof = {"schema": exact.SCHEMA, "policy": exact.POLICY, "binding_sha256": "b" * 64,
             "implementation": {}, "cell_budget": exact.CELL_BUDGET,
             "charged_cells": exact.CELL_BUDGET + 1, "pairs": 1000,
             "status": "budget_exceeded", "value": None}
    proof.update(changes)
    return proof


class LikelihoodRetryTest(unittest.TestCase):
    def write(self, folder, proof, *, mode="likelihood", batch="/b", sample="R176"):
        path = Path(folder) / (sample + ".json")
        path.write_text(json.dumps({"mode": mode, "likelihood": proof,
                                    "binding": {"batch": batch, "sample": sample}}))
        return path

    def test_primary_refusal_is_returned(self):
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, refusal())
            self.assertEqual(diag.prior_likelihood_refusal(path, Path("/b"), "R176"), refusal())

    def test_only_primary_budget_refusals_retry(self):
        cases = [refusal(status="measured", value=1.0),
                 refusal(cell_budget=exact.RETRY_CELL_BUDGET),
                 refusal(schema=exact.RETRY_SCHEMA)]
        for proof in cases:
            with tempfile.TemporaryDirectory() as folder:
                path = self.write(folder, proof)
                with self.assertRaisesRegex(ValueError, "primary budget refusal"):
                    diag.prior_likelihood_refusal(path, Path("/b"), "R176")

    def test_refusal_must_be_of_the_same_batch_and_mode(self):
        with tempfile.TemporaryDirectory() as folder:
            for kwargs in ({"batch": "/other"}, {"mode": "fast"}):
                path = self.write(folder, refusal(), **kwargs)
                with self.assertRaisesRegex(ValueError, "primary budget refusal"):
                    diag.prior_likelihood_refusal(path, Path("/b"), "R176")

    def test_retry_never_writes_over_the_refusals(self):
        with tempfile.TemporaryDirectory() as folder:
            with self.assertRaisesRegex(ValueError, "beside, never over"):
                diag.backfill({}, [], folder, aligner=None, aligner_sha=None,
                              aligner_version=None, scratch=None, likelihood_only=True,
                              retry_from=folder)
            with self.assertRaisesRegex(ValueError, "beside, never over"):
                diag.backfill({}, [], Path(folder) / "out", aligner=None, aligner_sha=None,
                              aligner_version=None, scratch=None, likelihood_only=False,
                              retry_from=folder)

    def test_cli_requires_likelihood_mode(self):
        base = ["--snapshot-repository", "/r", "--out", "/o", "--snapshot", "s",
                "--identity", "i", "--batch", "/b", "--retry-refused-from", "/p"]
        with self.assertRaises(SystemExit):
            diag.parse_args(base + ["--aligner", "/a", "--scratch", "/s",
                                    "--aligner-sha", "x", "--aligner-version", "v"])
        self.assertEqual(diag.parse_args(base + ["--likelihood-only"]).retry_refused_from, Path("/p"))


if __name__ == "__main__":
    unittest.main()
