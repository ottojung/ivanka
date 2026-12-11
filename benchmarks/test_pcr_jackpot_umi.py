"""Fast checks for the benchmark-only PCR-jackpot UMI experiment."""
import gzip
import re
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.expanded import pcr_jackpot_umi as u
from benchmarks.expanded import synthetic as s


def read(path):
    with gzip.open(path, "rt", encoding="ascii") as stream:
        return stream.read()


def small_pools():
    pairs = {"jackpot": 500, "clonal": 200, "independent": 13,
             "coordinate-collision": 200, "umi-collision": 200,
             "umi-error": 200}
    return {name: {**spec, "pairs": pairs[name]}
            for name, spec in u.POOLS.items()}


class UmiTests(unittest.TestCase):
    def test_umis_are_deterministic_distinct_and_twelve_nt(self):
        tags = u.umis()
        self.assertEqual(tags, u.umis())
        self.assertEqual(len(tags), 13)
        self.assertEqual(len(set(tags)), 13)
        self.assertTrue(all(len(tag) == 12 and set(tag) <= set("ACGT")
                            for tag in tags))
        self.assertNotEqual(u.mutate_umi(tags[0]), tags[0])
        self.assertEqual(len(u.mutate_umi(tags[0])), 12)

    def test_jackpot_umi_reads_are_existing_reads_plus_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(u.POOLS, small_pools()):
                u.generate_case(root, "jackpot", 0)
            s.generate_case(root / "plain", "pcr_jackpot", 0, 500)
            for mate in ("R1", "R2"):
                observed = read(root / "jackpot-s000/reads" / f"{mate}.fastq.gz")
                expected = read(root / "plain/pcr_jackpot-s000/reads"
                                / f"{mate}.fastq.gz")
                self.assertEqual(
                    re.sub(r" UB:Z:[ACGT]{12}", "", observed), expected)

    def test_cluster_phase_never_opens_hidden_truth(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(u.POOLS, small_pools()):
                u.generate_case(root, "jackpot", 0)
            case = root / "jackpot-s000"
            (case / "hidden-truth").rename(case / "hidden-truth-sealed")
            record = u.cluster_case(case)
            self.assertEqual(len(record["clusters"]), 13)
            self.assertEqual(record["pairs"], 500)

    def test_all_pools_meet_small_predeclared_controls(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, clusters = Path(tmp) / "cases", Path(tmp) / "clusters"
            with patch.dict(u.POOLS, small_pools()):
                for pool in u.POOLS:
                    u.generate_case(root, pool, 0)
                for case in sorted(p for p in root.iterdir() if p.is_dir()):
                    u.write_clusters(case, clusters / f"{case.name}.json")
                verdict = u.evaluate_matrix(root, clusters)
            self.assertTrue(verdict["go"], verdict["pools"])
            observed = {row["pool"]: row["observed_clusters"]
                        for row in verdict["cases"]}
            self.assertEqual(observed, u.EXPECTED_CLUSTERS)


if __name__ == "__main__":
    unittest.main()
