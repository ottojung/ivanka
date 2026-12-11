"""A support publication cycle observes each immutable stage binding once."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks import test_exact_likelihood_publication as exact
from benchmarks import test_kmer_support_publication as kmer
from benchmarks import test_continuity_support_publication as continuity
from benchmarks import test_paired_consistency_publication as paired


class SupportPublicationReadbackTests(unittest.TestCase):
    def test_appended_proof_waits_until_next_projection(self):
        for fixture in (kmer, continuity, paired):
            with self.subTest(family=fixture.e.KEY):
                b=fixture.base(uncovered=False)
                p=fixture.proof(b)
                r=fixture.report(b)
                store=Mock()
                store.get.side_effect=[None,p,p]
                before=deepcopy(r)
                self.assertEqual(fixture.e.apply(r,store),0)
                self.assertEqual(r,before)
                self.assertEqual(store.get.call_count,1)
                self.assertEqual(fixture.e.apply(r,store),2)
                self.assertEqual(store.get.call_count,2)
                self.assertEqual(r["runs"][0]["samples"][0][fixture.e.KEY],
                                 r["runs"][1]["samples"][0][fixture.e.KEY])
                self.assertIsNot(r["runs"][0]["samples"][0][fixture.e.KEY]["ivanka"]["covered"],
                                 r["runs"][1]["samples"][0][fixture.e.KEY]["ivanka"]["covered"])

    def test_projection_does_not_copy_unrelated_evidence(self):
        class Unrelated:
            def __deepcopy__(self, memo):
                raise AssertionError("unrelated evidence copied")

        for fixture in (exact, kmer, continuity, paired):
            with self.subTest(family=fixture.e.KEY):
                b = fixture.base(uncovered=False)
                proof = fixture.proof(b)
                r = fixture.report(b)
                untouched = Unrelated()
                row = r["runs"][0]["samples"][0]
                row["unrelated"] = untouched
                before = row["diagnostics"]["ivanka"].copy()
                store = Mock()
                store.get.return_value = proof
                original_validate = fixture.e.validate_report

                def reject(candidate):
                    self.assertIs(candidate["runs"][0]["samples"][0]["unrelated"], untouched)
                    self.assertEqual(row["diagnostics"]["ivanka"], before)
                    self.assertNotIn(fixture.e.KEY, row)
                    original_validate(candidate)
                    raise ValueError("projection refused")

                with patch.object(fixture.e, "validate_report", side_effect=lambda candidate: (
                        original_validate(candidate) if candidate is r else reject(candidate))):
                    with self.assertRaisesRegex(ValueError, "projection refused"):
                        fixture.e.apply(r, store)
                self.assertEqual(row["diagnostics"]["ivanka"], before)
                self.assertNotIn(fixture.e.KEY, row)
                self.assertEqual(fixture.e.apply(r, store), 2)
                self.assertIs(row["unrelated"], untouched)
                self.assertIsNot(r["runs"][0]["samples"][0][fixture.e.KEY]["ivanka"]["covered"],
                                 r["runs"][1]["samples"][0][fixture.e.KEY]["ivanka"]["covered"])

    def test_readonly_cache_never_creates_or_writes(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for fixture in (kmer,continuity,paired):
                path=root/fixture.e.KEY
                with self.assertRaises((OSError,ValueError)):
                    fixture.e.Cache(path,readonly=True)
                self.assertFalse(path.exists())
                writer=fixture.e.Cache(path)
                b=fixture.base()
                proof=fixture.proof(b)
                writer.put(b,"covered",proof)
                before={p.name:p.read_bytes() for p in path.iterdir()}
                reader=fixture.e.Cache(path,readonly=True)
                self.assertEqual(reader.get(b,"covered"),proof)
                self.assertIsNone(reader.get(b,"uncovered"))
                with self.assertRaisesRegex(ValueError,"read-only"):
                    reader.put(b,"covered",proof)
                self.assertEqual(before,{p.name:p.read_bytes() for p in path.iterdir()})
