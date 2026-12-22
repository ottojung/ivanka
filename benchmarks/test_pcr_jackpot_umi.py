"""Tests for the opt-in benchmark-only PCR jackpot UMI mode."""
import gzip
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import pcr_jackpot_umi as umi
from benchmarks.expanded.synthetic import (
    PCR_JACKPOT_UMI_MODE, generate_case)

# Digests produced by the unchanged generator before UMI support was added.
UNCHANGED = {
    ("clonal", 0, 20): {
        "hidden-truth/haplotypes.fasta":
            "19e27f04d39b3a96106e3cc236e6a34ed474a885b2713295a7ba81c7b9b9f97a",
        "reads/R1.fastq.gz":
            "8f8079998117e9b4cdd802856ba0151d5228b889004ee7b12265840ceafe5dad",
        "reads/R2.fastq.gz":
            "ab045c7194f2676b6c076a963128599fbe1e7ee11fd0110d2212755f62b81392"},
    ("pcr_jackpot", 0, 20): {
        "hidden-truth/haplotypes.fasta":
            "19e27f04d39b3a96106e3cc236e6a34ed474a885b2713295a7ba81c7b9b9f97a",
        "reads/R1.fastq.gz":
            "dde027adaf8d4dee48060cbff94d9885064afe47c4112a31f58aa89bed8bd2f0",
        "reads/R2.fastq.gz":
            "9060a3ccc761ed0586307f2b1209905626322ec4f5d4a7de692e049245606874"},
    ("pcr_jackpot", 7, 100): {
        "hidden-truth/haplotypes.fasta":
            "c0cfd8616dbaf639b2670ab26ad2a277748f64fd04bf406f558155a1f598b2d2",
        "reads/R1.fastq.gz":
            "2d3aa0db82c741dac2bc16b61074937e0cab7221e5283dbfe634f20816a61b1d",
        "reads/R2.fastq.gz":
            "ca3d121629d1c1f8d75c257ad64f275c1ed4ae3e5eb81ee7e9ed1f3e636f0820"},
}


class UnchangedModeTests(unittest.TestCase):
    def test_off_mode_output_is_byte_identical(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for (family, seed, pairs), expected in UNCHANGED.items():
                manifest = generate_case(root, family, seed, pairs)
                self.assertEqual(manifest["sha256"], expected)
                self.assertNotIn("synthetic_mode", manifest)

    def test_off_mode_has_no_umi_token(self):
        with tempfile.TemporaryDirectory() as temp:
            case = Path(temp) / "pcr_jackpot-s000"
            generate_case(temp, "pcr_jackpot", 0, 20)
            with gzip.open(case / "reads/R1.fastq.gz", "rt") as stream:
                header = stream.readline()
            self.assertNotIn("UB:Z:", header)


class UmiModeTests(unittest.TestCase):
    def generate(self, root, pool, pairs, seed=0):
        return generate_case(root, "pcr_jackpot", seed, pairs,
                             umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool)

    def test_header_token_on_both_mates_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = self.generate(temp, "jackpot", 100)
            self.assertEqual(manifest["synthetic_mode"], PCR_JACKPOT_UMI_MODE)
            self.assertEqual(manifest["umi_pool"], "jackpot")
            self.assertEqual(manifest["umi_molecule_count"], 13)
            self.assertEqual(manifest["umi_length"], 12)
            case = Path(temp) / "pcr_jackpot-jackpot-s000"
            first = umi.read_umi_pairs(case / "reads/R1.fastq.gz")
            second = umi.read_umi_pairs(case / "reads/R2.fastq.gz")
            self.assertEqual(first, second)
            self.assertEqual(len(set(first)), 13)

    def test_declared_pool_semantics(self):
        with tempfile.TemporaryDirectory() as temp:
            expected = {
                # pool: (pairs, clusters, merges, splits, coordinate keys)
                "jackpot": (300, 13, 0, 0, 13),
                "clonal": (300, 1, 0, 0, 1),
                "independent": (13, 13, 0, 0, 13),
                "coordinate-collision": (200, 2, 0, 0, 1),
                "umi-collision": (200, 1, 1, 0, 2),
                "umi-error": (500, 2, 0, 1, 1),
            }
            for pool, (pairs, clusters, merges, splits, coordinates) in \
                    expected.items():
                self.generate(temp, pool, pairs)
                case = Path(temp) / f"pcr_jackpot-{pool}-s000"
                read_clusters = umi.read_clusters(case)
                labels = json.loads((case / umi.LABELS_FILE).read_text())
                metrics = umi.evaluate(read_clusters, labels, case)
                self.assertEqual(metrics["cluster_count"], clusters, pool)
                self.assertEqual(metrics["cross_molecule_merges"], merges, pool)
                self.assertEqual(metrics["molecule_splits"], splits, pool)
                self.assertEqual(metrics["coordinate_key_clusters"],
                                 coordinates, pool)

    def test_rejects_invalid_combinations(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "requires pcr_jackpot"):
                generate_case(temp, "clonal", 0, 20,
                              umi_mode=PCR_JACKPOT_UMI_MODE)
            with self.assertRaisesRegex(ValueError, "unknown UMI pool"):
                generate_case(temp, "pcr_jackpot", 0, 20,
                              umi_mode=PCR_JACKPOT_UMI_MODE,
                              umi_pool="not-a-pool")
            with self.assertRaisesRegex(ValueError, "unknown UMI mode"):
                generate_case(temp, "pcr_jackpot", 0, 20, umi_mode="other")
            with self.assertRaisesRegex(ValueError, "at least 13"):
                generate_case(temp, "pcr_jackpot", 0, 12,
                              umi_mode=PCR_JACKPOT_UMI_MODE,
                              umi_pool="independent")


class MixturePoolTests(unittest.TestCase):
    def test_schedule_is_the_declared_ladder(self):
        from collections import Counter
        from benchmarks.expanded.synthetic import _mixture_schedule
        from benchmarks.expanded.synthetic import (
            UMI_MIXTURE_LADDER, UMI_MIXTURE_STRATUM_MOLECULES)
        amplified = UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)
        independent = 5
        total = independent + UMI_MIXTURE_STRATUM_MOLECULES * sum(UMI_MIXTURE_LADDER)
        schedule = _mixture_schedule(7, amplified + independent, total)
        counts = Counter(schedule)
        self.assertEqual(len(schedule), total)
        for stratum, copies in enumerate(UMI_MIXTURE_LADDER):
            for molecule in range(stratum * UMI_MIXTURE_STRATUM_MOLECULES,
                                  (stratum + 1) * UMI_MIXTURE_STRATUM_MOLECULES):
                self.assertEqual(counts[molecule], copies)
        for molecule in range(amplified, amplified + independent):
            self.assertEqual(counts[molecule], 1)

    def test_mixture_manifest_and_labels(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp, \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_LADDER", (2,)), \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_STRATUM_MOLECULES", 2):
            manifest = generate_case(
                temp, "pcr_jackpot", 0, 20,
                umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="mixture",
                umi_molecules=2 + 16)
            self.assertEqual(manifest["umi_pool"], "mixture")
            self.assertEqual(manifest["pairs"], 20)
            self.assertEqual(manifest["umi_mixture_ladder"], [2])
            self.assertEqual(manifest["umi_mixture_stratum_molecules"], 2)
            self.assertEqual(manifest["umi_independent_molecules"], 16)
            case = Path(temp) / "pcr_jackpot-mixture-m18-s000"
            labels = json.loads((case / "hidden-truth/molecule-labels.json").read_text())
            counts = {}
            for pair in labels["pairs"]:
                counts[pair["molecule"]] = counts.get(pair["molecule"], 0) + 1
            self.assertEqual(sorted(counts.values()), [1] * 16 + [2, 2])


class LadderRegionTests(unittest.TestCase):
    def test_region_confines_every_ladder_fragment(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp, \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_LADDER", (2,)), \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_STRATUM_MOLECULES", 2):
            manifest = generate_case(
                temp, "pcr_jackpot", 0, 20,
                umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="mixture",
                umi_molecules=2 + 16, umi_ladder_region=(100, 500))
            self.assertEqual(manifest["umi_ladder_region"], [100, 500])
            case = Path(temp) / "pcr_jackpot-mixture-m18-s000"
            labels = json.loads(
                (case / "hidden-truth/molecule-labels.json").read_text())
            for molecule in labels["molecules"][:2]:
                start = molecule["fragment_start"]
                self.assertGreaterEqual(start, 100)
                self.assertLessEqual(
                    start + molecule["fragment_insert"], 500)

    def test_default_manifest_has_no_region(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temp, \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_LADDER", (2,)), \
                patch("benchmarks.expanded.synthetic.UMI_MIXTURE_STRATUM_MOLECULES", 2):
            manifest = generate_case(
                temp, "pcr_jackpot", 0, 20,
                umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="mixture",
                umi_molecules=2 + 16)
            self.assertNotIn("umi_ladder_region", manifest)


class MatrixTests(unittest.TestCase):
    def test_small_matrix_is_go(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            summary = umi.run_matrix(root / "data", root / "out",
                                     seeds=(0,), pools=umi.UMI_POOLS)
            self.assertTrue(summary["go"])
            self.assertEqual(summary["per_pool"]["jackpot"]["cluster_counts"],
                             [13])
            self.assertEqual(
                summary["per_pool"]["coordinate-collision"]["outcomes"],
                ["pass"])
            self.assertEqual(
                summary["per_pool"]["umi-collision"]["outcomes"],
                ["declared-merge"])
            self.assertEqual(summary["per_pool"]["umi-error"]["outcomes"],
                             ["declared-split"])


if __name__ == "__main__":
    unittest.main()
