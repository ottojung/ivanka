"""Distinct scratch copies are preserved without overwriting each other.

A terminal arm may hold a sealed root table, an older promoted copy named
``scratch_<table>`` and a third, different copy still inside scratch. Promotion
must keep every distinct scientific variant under a deterministic name instead
of refusing forever and retaining the whole scratch tree.
"""
from pathlib import Path
import hashlib
import tempfile
import unittest

from benchmarks import retained_artifacts as r
from benchmarks.retention_policy import allowed


def _digest(data):
    return hashlib.sha256(data).hexdigest()


class ScratchVariantPolicyTests(unittest.TestCase):
    def test_exact_content_qualified_variant_is_allowlisted(self):
        digest = "0123456789abcdef"
        for name in ("nuc.csv", "unstitched_conseq.csv", "unstitched_contigs.csv"):
            self.assertTrue(allowed(f"scratch_{digest}_{name}"), name)
            self.assertTrue(allowed(f"scratch_{digest}_{name}.zst"), name)
        self.assertTrue(allowed(
            f"scratch_{digest}_nuc.csv.zst.meta.json"))

    def test_only_the_exact_variant_shape_is_allowlisted(self):
        digest = "0123456789abcdef"
        for name in (
            f"scratch_{digest}_random.csv",
            f"scratch_{digest}_terminal_evidence.json",
            f"scratch_{digest[:-1]}_nuc.csv",
            f"scratch_{digest}_nuc.csv.bak",
            f"scratch_{digest.upper()}_nuc.csv",
            f"scratch_{digest}_nuc.csv/extra",
            f"scratch_{digest}_../nuc.csv",
        ):
            self.assertFalse(allowed(name), name)


class ScratchVariantPromotionTests(unittest.TestCase):
    def _three_variants(self, root):
        scratch = root / "scratch"
        scratch.mkdir()
        (root / "nuc.csv").write_bytes(b"sealed\n")
        (root / "scratch_nuc.csv").write_bytes(b"second\n")
        (scratch / "nuc.csv").write_bytes(b"third\n")
        return root / r.promotion_variant_name("nuc.csv", _digest(b"third\n"))

    def test_third_distinct_copy_gets_a_content_qualified_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = self._three_variants(root)
            plan = r._promotion_plan(root)
            self.assertEqual([(source.name, destination.name) for source, destination in plan],
                             [("nuc.csv", target.name)])

    def test_third_distinct_copy_survives_terminal_retire(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = self._three_variants(root)
            source = {"image": "a" * 64}
            seal, _ = r.seal_terminal_evidence(root, {"metrics": {"outputs": {
                "nuc.csv": {"sha256": _digest(b"sealed\n")}}}}, source)
            result = r.terminal_retire(root, evidence_path=seal,
                                       source_hashes=source,
                                       container_dead=True,
                                       compress_tables=False)
            self.assertTrue(result["policy_verified"])
            self.assertFalse((root / "scratch").exists())
            self.assertEqual((root / "nuc.csv").read_bytes(), b"sealed\n")
            self.assertEqual((root / "scratch_nuc.csv").read_bytes(), b"second\n")
            self.assertEqual(target.read_bytes(), b"third\n")

    def test_existing_variant_with_the_same_content_is_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = self._three_variants(root)
            target.write_bytes(b"third\n")
            plan = r._promotion_plan(root)
            self.assertEqual([destination.name for _, destination in plan],
                             [target.name])
            r.promote_finals(root)
            self.assertEqual(target.read_bytes(), b"third\n")

    def test_existing_variant_with_different_content_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = self._three_variants(root)
            target.write_bytes(b"collision\n")
            with self.assertRaisesRegex(ValueError, "conflicting final artifact"):
                r._promotion_plan(root)

    def test_variant_target_may_not_be_a_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            target = self._three_variants(root)
            outside = root.parent / "outside"
            outside.write_bytes(b"outside\n")
            target.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, "nonregular retained artifact"):
                r._promotion_plan(root)


if __name__ == "__main__":
    unittest.main()
