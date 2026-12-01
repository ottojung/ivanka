import tempfile
import unittest
from pathlib import Path

from benchmarks.uncovered_consensus import pair, read_final


U = "sample,seed,region,q-cutoff,consensus-percent-cutoff,seed-offset,region-offset,sequence\n"
C = "sample,region,q-cutoff,consensus-percent-cutoff,offset,sequence\n"


class UncoveredConsensusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, u, c):
        (self.root / "conseq_all.csv").write_text(U + u)
        (self.root / "conseq.csv").write_text(C + c)

    def test_same_whole_seed_includes_g2p_remap_and_wholly_low_depth(self):
        self.write("s,1-HIV,,15,MAX,0,,ACGTXXacgt\n"
                   "s,HIV,RT,15,MAX,0,0,GGGG\n"
                   "s,2-HCV,,15,MAX,0,,TTTT\n"
                   "s,HIV1-CON-XX-Consensus-seed,,15,MAX,4,,AAA\n"
                   "s,unnumbered,,15,MAX,0,,ACGN\n"
                   "s,unnumbered,,15,0.100,0,,AAAA\n",
                   "s,1-HIV,15,MAX,1,CGTXXa\n"
                   "s,unnumbered,15,MAX,0,AC\n")
        u, c, m = pair(self.root)
        self.assertEqual(u["sequences"],
                         ["ACGTXXACGT", "TTTT", "AAA", "ACGN"])
        self.assertEqual(c["sequences"], ["CGTXXA", "AC"])
        self.assertEqual(m, {"uncovered_final_acgt_bases": 18,
                             "covered_final_acgt_bases": 6,
                             "low_coverage_acgt_bases": 12,
                             "low_coverage_acgt_fraction": 12/18})

    def test_empty_not_missing(self):
        self.write("", "")
        u, _, m = pair(self.root)
        self.assertEqual(u["sequences"], [])
        self.assertIsNone(m["low_coverage_acgt_fraction"])
        (self.root / "conseq_all.csv").unlink()
        with self.assertRaises(FileNotFoundError):
            read_final(self.root)

    def test_duplicate_and_missing_identity_fail(self):
        line = "s,a,,15,MAX,0,,AAA\n"
        self.write(line * 2, "")
        with self.assertRaises(ValueError):
            pair(self.root)
        self.write(line, "s,b,15,MAX,0,AAA\n")
        with self.assertRaises(ValueError):
            pair(self.root)
        self.write(line, "s,a,15,MAX,0,CCC\n")
        with self.assertRaises(ValueError):
            pair(self.root)

    def test_conflicting_scratch_output_rejected(self):
        self.write("s,a,,15,MAX,0,,AAA\n", "")
        (self.root / "scratch").mkdir()
        (self.root / "scratch/conseq_all.csv").write_text(U)
        with self.assertRaises(ValueError):
            pair(self.root)

    def test_exact_single_sample_collation_accepts_only_matching_rows(self):
        self.write("s,a,,15,MAX,0,,AAA\n"
                   "s,a,RT,15,0.100,0,0,CCC\n", "s,a,15,MAX,0,AAA\n")
        scratch = self.root / "scratch"
        scratch.mkdir()
        for name in ("conseq_all.csv", "conseq.csv"):
            data = (self.root / name).read_text()
            (scratch / name).write_text("".join(
                line.split(",", 1)[1] + "\n" for line in data.splitlines()))
        u, c, _ = pair(self.root)
        self.assertEqual(u["source_output"], "conseq_all.csv")
        self.assertEqual(c["source_output"], "conseq.csv")
        self.assertEqual(u["sequences"], ["AAA"])
        path = scratch / "conseq_all.csv"
        path.write_text(path.read_text().replace("CCC", "GGG"))
        with self.assertRaisesRegex(ValueError, "conflicting final"):
            pair(self.root)
