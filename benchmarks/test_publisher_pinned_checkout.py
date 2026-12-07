from pathlib import Path
import subprocess
import shutil
import tempfile
import unittest
from benchmarks.assembler_bench.pinned_checkout import ensure, git


class PinnedDependencyTests(unittest.TestCase):
    def test_restore_absent_and_refuse_drift(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            repo, target = root/"repo", root/"dependency"
            repo.mkdir()
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            (repo/"source").write_text("pinned")
            git(repo, "add", "source")
            git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            pin = git(repo, "rev-parse", "HEAD")
            self.assertTrue(ensure(repo, target, pin))
            self.assertFalse(ensure(repo, target, pin))
            self.assertEqual((target/"source").read_text(), "pinned")
            (target/"source").write_text("changed")
            with self.assertRaisesRegex(ValueError, "source drift"):
                ensure(repo, target, pin)
            self.assertEqual((target/"source").read_text(), "changed")
            link = root/"link"
            link.symlink_to(target)
            with self.assertRaises(ValueError):
                ensure(repo, link, pin)
            missing = root/"missing"
            with self.assertRaises(subprocess.CalledProcessError):
                ensure(repo, missing, "a"*40)
            self.assertFalse(missing.exists())

    def test_restored_dependency_does_not_borrow_source_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            repo, target = root/"repo", root/"dependency"
            repo.mkdir()
            git(repo, "init", "-q")
            (repo/"source").write_text("pinned")
            git(repo, "add", "source")
            git(repo, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                "-c", "commit.gpgsign=false", "commit", "-qm", "fixture")
            pin = git(repo, "rev-parse", "HEAD")
            self.assertTrue(ensure(repo, target, pin))
            self.assertTrue((target/".git").is_dir())
            self.assertFalse((target/".git/objects/info/alternates").exists())
            shutil.rmtree(repo/".git")
            self.assertEqual(git(target, "rev-parse", "HEAD"), pin)
            self.assertEqual(git(target, "status", "--porcelain"), "")
            self.assertFalse(ensure(repo, target, pin))
            self.assertEqual((target/"source").read_text(), "pinned")
