import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from assembler_bench import uncovered_legacy_pilots as legacy


class CompactProofTests(unittest.TestCase):
    def test_exact_prior_only_when_both_trimmed_mates_absent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"scratch").mkdir()
            source = {"covered_sha256": "a"*64}
            entry = {"source": source, "rescore": {
                "legacy_covered_truth_correction": legacy.CORRECTION,
                "uncovered": {"output_sha256": "b"*64}}}
            digest = hashlib.sha256(json.dumps(entry, sort_keys=True,
                separators=(",", ":")).encode()).hexdigest()
            with patch.object(legacy, "H192_VERIFIED_ENTRY_SHA256", digest), \
                 patch.object(legacy, "read_final", side_effect=lambda _, uncovered=True:
                              {"sha256": "b"*64 if uncovered else "a"*64}):
                legacy.verify_trimmed_or_prior(root, [], source, entry)
                with self.assertRaises(ValueError):
                    legacy.verify_trimmed_or_prior(root, [], source, None)
                with self.assertRaises(ValueError):
                    legacy.verify_trimmed_or_prior(root, [], dict(source, changed=True), entry)
                with patch.object(legacy, "read_final", return_value={"sha256": "c"*64}):
                    with self.assertRaises(ValueError):
                        legacy.verify_trimmed_or_prior(root, [], source, entry)
                (root/"scratch/trimmed1.fastq").write_text("partial")
                with patch.object(legacy, "verify_trimmed_input", side_effect=ValueError("partial")):
                    with self.assertRaisesRegex(ValueError, "partial"):
                        legacy.verify_trimmed_or_prior(root, [], source, entry)

    def test_retained_compressed_table_and_flattened_scratch_are_exact(self):
        from benchmarks.compressed_tables import compress_table, TableError
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            table = root / "nuc.csv"
            data = b"seed,depth\nA,17\n"
            table.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            self.assertTrue(legacy._matches_table(table, root, digest))
            compress_table(table)
            self.assertFalse(table.exists())
            self.assertTrue(legacy._matches_table(table, root, digest))
            self.assertFalse(legacy._matches_table(table, root, "0"*64))
            frame = root / "nuc.csv.zst"
            frame.write_bytes(b"corrupt")
            with self.assertRaises(TableError):
                legacy._matches_table(table, root, digest)
            (root/"conseq.csv").write_bytes(b"sample,region,sequence\nS,A,ACGT\n")
            flat = root/"scratch_conseq.csv"
            old = b"region,sequence\nA,ACGT\n"
            flat.write_bytes(old)
            pin = hashlib.sha256(old).hexdigest()
            self.assertTrue(legacy._historical_scratch_matches(root, pin))
            (root/"scratch").mkdir()
            (root/"scratch/conseq.csv").write_bytes(old)
            self.assertTrue(legacy._historical_scratch_matches(root, pin))
            (root/"scratch/conseq.csv").write_bytes(b"conflict")
            self.assertFalse(legacy._historical_scratch_matches(root, pin))
            (root/"scratch/conseq.csv").unlink()
            (root/"conseq.csv").write_bytes(b"sample,region,sequence\nS,A,AAAA\n")
            self.assertFalse(legacy._historical_scratch_matches(root, pin))

    def test_corrected_collision_requires_exact_prior_and_equal_scientific_bytes(self):
        proof = legacy.CORRECTION
        source = {"cohort":"synthetic", "alias":"H192", "tool":"unicycler",
                  "image_sha256":"a"*64, "reads":proof["canonical_input_sha256"],
                  "covered_sha256":proof["covered_output_sha256"], "legacy_pilot":{}}
        current = {k:v for k,v in source.items() if k != "legacy_pilot"}
        case = {"score":proof["historical_covered_score"]}
        prior = {"source":source,"rescore":{"legacy_covered_truth_correction":proof,
                                           "uncovered":{"output_sha256":"b"*64}}}
        pin = hashlib.sha256(json.dumps(prior,sort_keys=True,separators=(",",":")).encode()).hexdigest()
        with patch.object(legacy,"H192_VERIFIED_ENTRY_SHA256",pin), \
             patch.object(legacy,"read_final",return_value={"sha256":"b"*64}):
            args = (source,Path("/old"),case,current,Path("/new"),proof["corrected_covered_score"],prior)
            legacy.verify_corrected_indexed(*args)
            for i,value in [(3,dict(current,image_sha256="c"*64)),(5,case["score"]),(6,None)]:
                changed=list(args);changed[i]=value
                with self.assertRaises(ValueError):
                    legacy.verify_corrected_indexed(*changed)
            with patch.object(legacy,"read_final",side_effect=[{"sha256":"b"*64},{"sha256":"c"*64}]):
                with self.assertRaises(ValueError):
                    legacy.verify_corrected_indexed(*args)
