import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import px_remap_read_mount_gc as gc
from assembler_bench import px_remap_dispatch as dispatch
from assembler_bench import remap_runner

class MountRetirementTest(unittest.TestCase):
    def test_only_surviving_hardlinks_removed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            originals = root / "originals"
            originals.mkdir()
            a, b = originals / "R1.fastq.gz", originals / "R2.fastq.gz"
            a.write_bytes(b"read one")
            b.write_bytes(b"read two")
            mount = root / "remap/reads/remap-reads-abc"
            mount.mkdir(parents=True)
            os.link(a, mount / a.name)
            os.link(b, mount / b.name)
            source = gc.inventory((a,b))
            self.assertEqual(gc.retire_links(root,mount,source),2)
            self.assertTrue(mount.exists())
            self.assertEqual(gc.retire_links(root,mount,source,apply=True),2)
            self.assertFalse(mount.exists())
            self.assertEqual(a.read_bytes(), b"read one")
            self.assertEqual(b.read_bytes(), b"read two")

    def test_unknown_or_unique_files_refused(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            a = root / "R1.fastq.gz"
            a.write_bytes(b"original")
            mount = root / "remap/reads/remap-reads-abc"
            mount.mkdir(parents=True)
            os.link(a, mount / a.name)
            (mount / "unknown").write_bytes(b"unique")
            with self.assertRaises(ValueError):
                gc.retire_links(root,mount,gc.inventory((a,)),apply=True)
            self.assertEqual(len(list(mount.iterdir())),2)

    def test_dispatch_cleans_after_gate_failure(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            case = mock.Mock()
            case.r1, case.r2 = root / "R1", root / "R2"
            case.input_hashes.return_value = {"R1":"1"*64,"R2":"2"*64}
            mount = root / "remap/reads/remap-reads-abc"
            d = dispatch.RemapDispatch(root,grant_path=root/"grant")
            arm = {"alias":"R001","cohort":"physical","tool_id":"micall-remap",
                   "image_sha256":remap_runner.IMAGE_ID}
            with mock.patch.object(d,"_grant",return_value=("owner",root/"panel",2e9)), \
                 mock.patch.object(d,"_precheck",return_value=[]), \
                 mock.patch.object(d,"_gate_files",side_effect=ValueError("gate")), \
                 mock.patch.object(dispatch.stop,"ensure_armed"), \
                 mock.patch.object(remap_runner,"isolate_reads",return_value=mount), \
                 mock.patch.object(gc,"retire_owned_mount") as cleanup:
                result=d(arm,case)
            self.assertEqual(result["outcome"],"deferred")
            cleanup.assert_called_once_with(root,mount,(case.r1,case.r2))
