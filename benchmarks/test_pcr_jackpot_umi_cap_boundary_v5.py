"""Declaration tests for the v5 cap-boundary and residual matrix."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded import pcr_jackpot_umi_cap_boundary_v5 as v5


class DeclarationTests(unittest.TestCase):
    def test_declared_matrix_shape(self):
        self.assertEqual(v5.NEW_CAPS, (20, 24, 28))
        self.assertEqual(v5.RESIDUAL_CAPS, (32, 96, 128))
        self.assertEqual(v5.SEALED_CAPS, (16, 32))
        self.assertEqual(v5.BOUNDARY_SEEDS, tuple(range(1072, 1080)))
        self.assertEqual(v5.RESIDUAL_SEED, 1082)
        self.assertEqual(v5.PRIMARY_CAP, 64)

    def test_every_case_has_read_and_sealed_expectations(self):
        seeds = set(v5.BOUNDARY_SEEDS) | {v5.RESIDUAL_SEED}
        self.assertEqual(set(v5.EXPECTED_READS), seeds)
        self.assertEqual(set(v5.EXPECTED_SEALED), seeds)
        for digests in v5.EXPECTED_READS.values():
            self.assertEqual(len(digests), 2)
            self.assertTrue(all(len(digest) == 64 for digest in digests))

    def test_sealed_digests_reads_the_seal_format(self):
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "SEAL.sha256").write_text(
                "abc123  off/case.fasta\ndef456  on64/case.fasta\n")
            self.assertEqual(v5.sealed_digests(Path(directory)),
                             {"off/case.fasta": "abc123",
                              "on64/case.fasta": "def456"})


if __name__ == "__main__":
    unittest.main()
