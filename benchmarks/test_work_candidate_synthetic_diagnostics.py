"""Candidate backfill reuses scientific validators and retains the image binding."""
import copy
import unittest
from unittest.mock import patch

from benchmarks import read_metrics_continuity, read_metrics_kmer_support
from benchmarks import work_candidate_synthetic_diagnostics as c
from benchmarks.assembler_bench import continuity_support, kmer_support
from benchmarks.read_metrics_oracle import rc
from benchmarks.work_retained_rival_refresh import revalidate_records


class CandidateDiagnostics(unittest.TestCase):
    def fixture(self):
        seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
        pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
        binding = {"sample": "H001", "identity": "a"*64, "batch": "/arm",
                   "uncovered_sha256": "b"*64}
        base = c.base_proof(binding, len(pairs), len(pairs))
        report = {"schema": c.SCHEMA, "qualification_claim": False, "binding": binding,
                  "base": base, "mode": "fast", "instructions": None,
                  "coverage": {"status": "no_eligible_uncovered_sequence"},
                  "clipping": {"status": "no_primary_mapped_bases"},
                  "clipping_policy": {"binary_sha256": "c"*64, "version": "test",
                                      "flags": list(c.FLAGS), "method": c.METHOD,
                                      "reference_policy": c.REFERENCE_POLICY},
                  "continuity": continuity_support.make_proof(
                      base, "uncovered", read_metrics_continuity.evaluate([seq], pairs)),
                  "kmer": kmer_support.make_proof(
                      base, "uncovered", read_metrics_kmer_support.evaluate([seq], pairs))}
        return binding, report

    def test_measured_values_and_exact_version_rebinding(self):
        binding, report = self.fixture()
        version = {"identity": binding["identity"]}
        kw = {"aligner_sha": "c"*64, "aligner_version": "test"}
        with patch.object(c, "bind", return_value=(binding, (), b"", {})):
            rows = c.records(version, report, "source", **kw)
            self.assertEqual({r["metric"] for r in rows},
                             {"continuity", "kmer_precision", "kmer_recall"})
            self.assertEqual(revalidate_records({}, rows, reader=lambda _: report,
                                               version=version, **kw),
                             {"continuity": 1, "kmer_precision": 1, "kmer_recall": 1})
            with self.assertRaisesRegex(ValueError, "exact version"):
                revalidate_records({}, rows, reader=lambda _: report, **kw)
            with self.assertRaisesRegex(ValueError, "source/value differs"):
                revalidate_records({}, [{**rows[0], "value": "99999"}],
                                   reader=lambda _: report, version=version, **kw)
            for key, value in (("binding", {**binding, "identity": "d"*64}),
                               ("instructions", 100)):
                bad = {**report, key: value}
                with self.subTest(key=key), self.assertRaises(ValueError):
                    c.records(version, bad, "source", **kw)
            bad = copy.deepcopy(report)
            bad["kmer"]["values"]["molecule_kmer_precision"] = 0
            with self.assertRaises(ValueError):
                c.records(version, bad, "source", **kw)

    def test_publication_requires_unique_successful_original_case(self):
        row = {"cohort": "synthetic", "canonical_alias": "H001", "outcome": "success"}
        self.assertEqual(c.published_case({"cases": [row]}, "H001"), row)
        for cases in ([], [row,row], [{**row,"outcome":"failure"}],
                      [{**row,"input_variant":True}]):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                c.published_case({"cases":cases}, "H001")


if __name__ == "__main__":
    unittest.main()
