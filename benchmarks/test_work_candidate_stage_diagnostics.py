"""Only the exact retained native source enters a separate stage diagnostic."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from benchmarks import work_candidate_stage_diagnostics as c
from benchmarks.read_metrics_oracle import rc


class CandidateStageDiagnostics(unittest.TestCase):
    def fixture(self, folder):
        native = folder / "assembly_test" / "contigs.fasta"
        native.parent.mkdir(parents=True)
        seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
        native.write_text(">c\n" + seq + "\n")
        seal = {"native_outputs": {"assembly_test/contigs.fasta": c.vp.digest(native.read_bytes())},
                "metrics": {"outputs": {}}}
        raw = json.dumps(seal).encode()
        (folder / "terminal_evidence.json").write_bytes(raw)
        binding = {"batch": str(folder.parent), "case_id": folder.name,
                   "seal_sha256": c.vp.digest(raw), "sample": "R001"}
        return binding, native, seq

    def test_native_pin_and_sibling_mismatch(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "case"
            binding, native, seq = self.fixture(folder)
            sequences, sources = c.native_source(binding)
            self.assertEqual(sequences, [seq])
            self.assertEqual(sources["assembly_test/contigs.fasta"]["provenance"], "pinned")
            copy = folder / "unstitched_contigs.fasta"
            copy.write_bytes(native.read_bytes())
            self.assertEqual(c.native_source(binding)[0], [seq])
            native.unlink()
            with self.assertRaisesRegex(ValueError, "no retained pinned native FASTA"):
                c.native_source(binding)
            native.write_bytes(copy.read_bytes())
            copy.write_text(">c\n" + rc(seq) + "\n")
            with self.assertRaisesRegex(ValueError, "conflicting raw assembly copies"):
                c.native_source(binding)
            copy.unlink()
            native.write_text(">c\nAAAA\n")
            with self.assertRaisesRegex(ValueError, "digest differs"):
                c.native_source(binding)

    def test_same_sample_and_no_qualification_claim(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "case"
            binding, _, seq = self.fixture(folder)
            pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
            with patch.object(c, "bind", return_value=(binding, ("r1", "r2"), b"", {})), \
                 patch.object(c, "original_pair_sample", return_value=(pairs, len(pairs))), \
                 patch.object(c.uncovered_consensus, "whole_seed_rows",
                              return_value={"x": ("x", seq)}), \
                 patch.object(c.kmer_support, "verify_implementation"), \
                 patch.object(c.continuity_support, "verify_implementation"), \
                 patch.object(c.exact_likelihood, "verify_implementation"), \
                 patch.object(c, "stage_metrics", wraps=c.stage_metrics) as compute:
                report = c.calculate(folder.parent, {})
                self.assertTrue(report["same_sequence_multiset"])
                self.assertFalse(report["qualification_claim"])
                self.assertFalse(report["publication_eligible"])
                self.assertEqual(report["sampling"]["sampled_pairs"], len(pairs))
                self.assertEqual(report["stages"]["native"], report["stages"]["uncovered"])
                compute.assert_called_once()


    def test_stage_likelihood_refusal_skips_discarded_prefix(self):
        from benchmarks import read_metrics_exact_factorized as scalar
        from benchmarks.read_metrics_oracle import Config
        seq = "ACGT" * 100
        pairs = [(("ACGT" * 10, "I" * 40), ("ACGT" * 10, "I" * 40))] * 3
        cfg = Config()
        cap = scalar.evaluate([seq], pairs[:1], cfg,
                              cell_budget=10**9, compare_seeded=False)["charged_cells"]
        self.assertGreater(cap, 0)
        expected = scalar.evaluate([seq], pairs, cfg, cell_budget=cap, compare_seeded=False)
        self.assertEqual(expected["exact_status"], "budget_exceeded")
        with patch.object(c.exact_likelihood, "CELL_BUDGET", cap), \
             patch.object(scalar, "oriented_log_sum", side_effect=AssertionError("placement evaluated")):
            report = c.stage_metrics([seq], pairs, cfg)
        self.assertEqual(report["likelihood"], expected)

    def test_different_stages_remain_separate(self):
        with TemporaryDirectory() as temp:
            folder = Path(temp) / "case"
            binding, _, seq = self.fixture(folder)
            pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
            with patch.object(c, "bind", return_value=(binding, ("r1", "r2"), b"", {})), \
                 patch.object(c, "original_pair_sample", return_value=(pairs, len(pairs))), \
                 patch.object(c.uncovered_consensus, "whole_seed_rows",
                              return_value={"x": ("x", seq[:20])}), \
                 patch.object(c.kmer_support, "verify_implementation"), \
                 patch.object(c.continuity_support, "verify_implementation"), \
                 patch.object(c.exact_likelihood, "verify_implementation"), \
                 patch.object(c, "stage_metrics", wraps=c.stage_metrics) as compute:
                report = c.calculate(folder.parent, {})
                self.assertFalse(report["same_sequence_multiset"])
                self.assertEqual(compute.call_count, 2)
                self.assertEqual(report["stages"]["native"]["contig_lengths"], [len(seq)])
                self.assertEqual(report["stages"]["uncovered"]["contig_lengths"], [20])
                self.assertEqual(compute.call_args_list[0].args[1],
                                 compute.call_args_list[1].args[1])
                from benchmarks.work_candidate_synthetic_diagnostics import records
                with self.assertRaisesRegex(ValueError, "unexpected candidate diagnostic report"):
                    records({}, report, "stage", aligner_sha="", aligner_version="")



if __name__ == "__main__":
    unittest.main()
