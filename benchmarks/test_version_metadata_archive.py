"""Exercise the archive with generic metadata fixtures only."""
import hashlib
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench import version_metadata_archive as a
from benchmarks.assembler_bench import version_publication as v


class MetadataArchiveTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.registry = self.root / "registry"
        self.registry.mkdir()
        self.folder = self.registry / a.DIRECTORY

    def file(self, name, data):
        p = self.root / name
        p.write_bytes(data)
        return str(p), hashlib.sha256(data).hexdigest()

    def register(self, name, plans):
        path = self.root / name
        path.write_bytes(v.encode({"schema":"ivanka.p1.development-campaign.v1",
                                   "plans":plans}))
        return v.register("overlay", path, v.digest(path.read_bytes()),
                          registry=self.registry)

    def test_dry_run_and_exact_idempotent_archive(self):
        artifact, artifact_pin = self.file("executable", b"not metadata")
        plan, pin = self.file("plan.json", v.encode({
            "artifact_path":artifact,"artifact_sha256":artifact_pin}))
        self.register("source.json", [{"path":plan,"sha256":pin}]*2)
        self.register("source2.json", [{"path":plan,"sha256":pin}])
        dry = a.archive_registry(self.registry)
        self.assertFalse(dry["applied"])
        self.assertEqual(dry["counts"]["new_files"],1)
        self.assertFalse(self.folder.exists())
        applied = a.archive_registry(self.registry, apply=True)
        self.assertEqual(applied["new_bytes"],Path(plan).stat().st_size)
        self.assertEqual((self.folder/(pin+".json")).read_bytes(),
                         Path(plan).read_bytes())
        self.assertEqual(len(list(self.folder.iterdir())),1)
        again = a.archive_registry(self.registry, apply=True)
        self.assertEqual(again["counts"]["existing_files"],1)
        self.assertEqual(again["new_bytes"],0)
        self.assertFalse(again["replay_authorized"])
        self.assertFalse(again["deletion_authorized"])

    def test_budget_and_missing_or_changed_source_never_create_archive(self):
        plan,pin=self.file("plan.json",b"{}")
        self.register("source.json",[{"path":plan,"sha256":pin},
                                    {"path":str(self.root/"missing.json"),"sha256":"a"*64}])
        result=a.archive_registry(self.registry,apply=True,max_new_bytes=1)
        self.assertEqual(result["counts"]["budget_deferred"],1)
        self.assertFalse(self.folder.exists())
        Path(plan).write_bytes(b'{"changed":true}')
        result=a.archive_registry(self.registry,apply=True)
        self.assertEqual(result["counts"]["unavailable_metadata_references"],2)
        self.assertFalse(self.folder.exists())

    def test_existing_wrong_archive_is_not_overwritten(self):
        plan,pin=self.file("plan.json",b"{}")
        self.register("source.json",[{"path":plan,"sha256":pin}])
        self.folder.mkdir(mode=0o700)
        target=self.folder/(pin+".json")
        target.write_bytes(b"wrong")
        result=a.archive_registry(self.registry,apply=True)
        self.assertEqual(result["counts"]["archive_errors"],1)
        self.assertEqual(target.read_bytes(),b"wrong")

    def test_oversized_metadata_is_not_archived(self):
        from unittest.mock import patch
        plan,pin=self.file("plan.json",b'{"larger":true}')
        self.register("source.json",[{"path":plan,"sha256":pin}])
        with patch.object(a.dependencies,"MAX_METADATA_BYTES",4):
            result=a.archive_registry(self.registry,apply=True)
        self.assertEqual(result["counts"]["unavailable_metadata_references"],1)
        self.assertFalse(self.folder.exists())

    def test_preserved_digest_after_source_disappears_is_not_replay(self):
        plan,pin=self.file("plan.json",b"{}")
        self.register("source.json",[{"path":plan,"sha256":pin}])
        a.archive_registry(self.registry,apply=True)
        Path(plan).unlink()
        report=a.archive_registry(self.registry)
        self.assertEqual(report["counts"]["unavailable_metadata_references"],1)
        self.assertEqual(report["counts"]["unavailable_source_archive_verified_digests"],1)
        self.assertEqual(report["new_bytes"],0)
        self.assertFalse(report["replay_authorized"])
        target=self.folder/(pin+".json")
        target.write_bytes(b"changed")
        report=a.archive_registry(self.registry,apply=True)
        self.assertEqual(report["counts"]["unavailable_source_archive_invalid_digests"],1)
        self.assertEqual(target.read_bytes(),b"changed")
        target.unlink()
        report=a.archive_registry(self.registry)
        self.assertEqual(report["counts"]["unavailable_source_archive_missing_digests"],1)
