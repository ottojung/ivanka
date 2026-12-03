"""An interrupted generated-data transaction is not arbitrary checkout drift."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from assembler_bench import publisher_transaction as txn


class PublisherTransactionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.repo=self.root/"repo"
        self.repo.mkdir()
        self.marker=self.root/"transaction.json"
        self.asset=self.repo/"site/bench/data/runs.json.gz"
        self.asset.parent.mkdir(parents=True)
        self.asset.write_bytes(b"original")
        self.source=self.repo/"source.py"
        self.source.write_text("initial")
        self.git("init","-q")
        self.git("add",".")
        self.commit("initial")

    def git(self,*args):
        return txn.git(self.repo,*args)

    def commit(self,message):
        self.git("-c","user.name=Test","-c","user.email=test@example.test",
                 "-c","commit.gpgsign=false","commit","-qm",message)

    def test_interrupted_data_transaction_recovers_and_preserves_index(self):
        txn.begin(self.repo,self.marker)
        self.asset.write_bytes(b"staged")
        self.git("add",str(self.asset))
        self.asset.write_bytes(b"worktree")
        result=txn.recover(self.repo,self.marker)
        self.assertTrue((result/"transaction.json").is_file())
        self.assertEqual((result/"asset-0").read_bytes(),b"worktree")
        self.assertIn(b"staged",(result/"index.patch").read_bytes())
        self.assertEqual(self.asset.read_bytes(),b"original")
        self.assertFalse(self.marker.exists())
        self.assertEqual(self.git("status","--porcelain"),b"")
        self.assertIsNone(txn.recover(self.repo,self.marker))

    def test_unmarked_dirty_checkout_refuses(self):
        self.asset.write_bytes(b"foreign")
        with self.assertRaisesRegex(ValueError,"unmarked"):
            txn.recover(self.repo,self.marker)
        self.assertEqual(self.asset.read_bytes(),b"foreign")

    def test_source_and_untracked_data_changes_refuse(self):
        txn.begin(self.repo,self.marker)
        self.asset.write_bytes(b"interrupted")
        self.source.write_text("foreign edit")
        with self.assertRaisesRegex(ValueError,"unowned"):
            txn.recover(self.repo,self.marker)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.asset.read_bytes(),b"interrupted")
        self.git("restore","source.py")
        extra=self.asset.with_name("runs.json")
        extra.write_text("untracked")
        with self.assertRaisesRegex(ValueError,"unowned"):
            txn.recover(self.repo,self.marker)
        self.assertTrue(extra.exists())

    def test_dirty_new_base_refuses_and_clean_new_commit_is_retained(self):
        txn.begin(self.repo,self.marker)
        self.asset.write_bytes(b"published")
        self.git("add",str(self.asset))
        self.commit("publication")
        current=txn.head(self.repo)
        self.asset.write_bytes(b"foreign after commit")
        with self.assertRaisesRegex(ValueError,"base changed"):
            txn.recover(self.repo,self.marker)
        self.git("restore",str(self.asset))
        archive=txn.recover(self.repo,self.marker)
        self.assertEqual(self.git("rev-parse","refs/ivanka-publisher/recovery/"+archive.name).decode().strip(),current)
        self.assertEqual(self.asset.read_bytes(),b"published")

    def test_finish_and_partial_git_operation(self):
        txn.begin(self.repo,self.marker)
        (self.repo/".git/MERGE_HEAD").write_text(txn.head(self.repo))
        with self.assertRaisesRegex(ValueError,"Git operation"):
            txn.recover(self.repo,self.marker)
        (self.repo/".git/MERGE_HEAD").unlink()
        txn.finish(self.repo,self.marker)
        self.assertFalse(self.marker.exists())

    def test_archive_failure_preserves_original_state(self):
        txn.begin(self.repo,self.marker)
        self.asset.write_bytes(b"interrupted")
        original=txn.write
        def fail(path,data):
            if path.name=="worktree.patch":
                raise OSError("disk full")
            original(path,data)
        with patch.object(txn,"write",side_effect=fail):
            with self.assertRaises(OSError):
                txn.recover(self.repo,self.marker)
        self.assertTrue(self.marker.exists())
        self.assertEqual(self.asset.read_bytes(),b"interrupted")

    def test_concurrent_asset_change_refuses_restore(self):
        txn.begin(self.repo,self.marker)
        self.asset.write_bytes(b"interrupted")
        original=txn.write
        def drift(path,data):
            original(path,data)
            if path.name=="asset-0":
                self.asset.write_bytes(b"newer bytes")
        with patch.object(txn,"write",side_effect=drift):
            with self.assertRaisesRegex(ValueError,"state changed"):
                txn.recover(self.repo,self.marker)
        self.assertEqual(self.asset.read_bytes(),b"newer bytes")
        self.assertTrue(self.marker.exists())
