import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
from scripts import p1_frozen_rival_restore as r


class FrozenRivalRestoreTests(unittest.TestCase):
    def test_invalid_roster(self):
        for tools in ([], ["iva","iva"], ["ivanka"], ["remap"]):
            with self.assertRaisesRegex(ValueError,"roster"):
                r.plan(tools)

    def test_existing_image_drift_never_writes_receipt(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(r,"identity",side_effect=[{"id":"a"},{"id":"b"}]), \
                 patch.object(r,"inspect",return_value=(0,"a"*64)), \
                 patch.object(r.subprocess,"run") as run:
                with self.assertRaisesRegex(ValueError,"identity changed"):
                    r.transfer(row,{}, {},p,p)
                run.assert_not_called()
                self.assertFalse((p/"iva.json").exists())

    def test_inspect_failure_is_not_absence(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(r,"identity",return_value={"id":"a"}), \
                 patch.object(r,"inspect",return_value=(125,"")), \
                 patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=125)) as run:
                with self.assertRaisesRegex(ValueError,"absence"):
                    r.transfer(row,{}, {},p,p)
                self.assertEqual(run.call_count,1)
                self.assertFalse((p/"iva.json").exists())

    def test_copy_preserves_identity_and_seals_receipt(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(r,"identity",return_value={"id":"a"}), \
                 patch.object(r,"inspect",return_value=(125,"")), \
                 patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=1)) as run:
                r.transfer(row,{}, {},p,p)
                self.assertEqual(run.call_count,3)
                self.assertTrue((p/"iva.json").is_file())

    def test_local_store_copy_uses_exact_local_source(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(r,"identity",return_value={"id":"a"}), \
                 patch.object(r,"inspect",return_value=(125,"")), \
                 patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=1)) as run:
                r.transfer(row,{}, {},p,p,method="local-store")
                self.assertEqual(run.call_count,2)
                args=run.call_args_list[1].args[0]
                self.assertEqual(args[:4],["podman","pull","--retry","0"])
                self.assertTrue(args[4].startswith("containers-storage:[overlay@"))
                self.assertTrue(args[4].endswith("]"+row["image"]))
                self.assertTrue((p/"iva.json").is_file())

    def test_named_reference_requires_exact_source_and_nonconflicting_target(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40,
             "source_name":"localhost/micall:minimal-8458f9e5-iva-20261117"}
        with patch.object(r,"inspect",return_value=(0,"a"*64)), \
             patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=1)):
            self.assertTrue(r.named_reference(row,{},{}).endswith("]"+row["source_name"]))
            with self.assertRaisesRegex(ValueError,"restored destination name absent"):
                r.named_reference(row,{},{},require_target=True)
        with patch.object(r,"inspect",return_value=(0,"b"*64)), \
             patch.object(r.subprocess,"run") as run:
            with self.assertRaisesRegex(ValueError,"archived image name identity"):
                r.named_reference(row,{},{})
            run.assert_not_called()
        with patch.object(r,"inspect",side_effect=[(0,"a"*64),(0,"b"*64)]), \
             patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=0)):
            with self.assertRaisesRegex(ValueError,"destination image name conflict"):
                r.named_reference(row,{},{})
        with self.assertRaisesRegex(ValueError,"unexpected archived image name"):
            r.named_reference({**row,"source_name":"docker.io/other:latest"},{},{})

    def test_named_copy_rechecks_names_and_immutable_image(self):
        row={"tool":"iva","image":"a"*64,"source_commit":"b"*40,
             "source_name":"localhost/micall:minimal-8458f9e5-iva-20261117"}
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            with patch.object(r,"identity",return_value={"id":"a"}), \
                 patch.object(r,"inspect",return_value=(125,"")), \
                 patch.object(r,"named_reference",return_value="containers-storage:[overlay@/a+/b]"+row["source_name"]) as ref, \
                 patch.object(r.subprocess,"run",return_value=SimpleNamespace(returncode=1)) as run:
                r.transfer(row,{}, {},p,p,method="named-local-store")
                self.assertEqual(ref.call_count,2)
                self.assertEqual(ref.call_args_list[1].kwargs,{"require_target":True})
                self.assertEqual(run.call_args_list[1].args[0][-1],ref.return_value)
                self.assertTrue((p/"iva.json").is_file())
