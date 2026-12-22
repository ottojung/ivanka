"""A service checkout stays verifiable when its shared git parent is gone."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts.service_source_guard import (SourceMismatch, capture, identity,
                                          load_manifest, verify, write_status,
                                          status_document)


def git(root, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(root), *arguments], text=True,
        env={**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "test@example.invalid",
             "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "test@example.invalid",
             "LC_ALL": "C"}).strip()


class ServiceSourceGuardTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.source = self.root/"source"
        self.source.mkdir()

    def write(self, relative, content, mode=0o644):
        path = self.source/relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
        path.chmod(mode)
        return path

    def manifest(self, pin=None):
        path = self.root/"manifest.json"
        document = capture(self.source, pin)
        path.write_bytes(json.dumps(document, sort_keys=True,
                                    separators=(",", ":")).encode()+b"\n")
        return path

    def test_content_manifest_verifies_a_dangling_worktree_parent(self):
        parent = self.root/"parent"
        parent.mkdir()
        git(parent, "init", "-q")
        (parent/"tracked").write_text("base\n")
        git(parent, "add", "tracked")
        git(parent, "commit", "-q", "-m", "base")
        worktree = self.root/"worktree"
        git(parent, "worktree", "add", "-q", str(worktree))
        (worktree/"tracked").write_text("service source\n")
        (worktree/"extra").write_text("second file\n")
        manifest = self.root/"service-manifest.json"
        document = capture(worktree)
        manifest.write_bytes(json.dumps(document).encode()+b"\n")
        head = git(worktree, "rev-parse", "HEAD")
        self.assertEqual(document["pin"], head)
        # Remove the parent repository: the worktree .git file now dangles.
        subprocess.check_call(["rm", "-rf", str(parent)])
        report = verify(worktree, manifest)
        self.assertEqual(report["pin"], head)
        self.assertTrue(report["git_state"].startswith("unavailable:"), report)
        self.assertEqual(report["entries"], len(document["entries"]))
        # Content still decides after the parent is gone.
        (worktree/"extra").write_text("changed\n")
        with self.assertRaises(SourceMismatch):
            verify(worktree, manifest)

    def test_git_head_is_checked_when_the_parent_is_available(self):
        git(self.source, "init", "-q")
        self.write("one", b"one")
        git(self.source, "add", "one")
        git(self.source, "commit", "-q", "-m", "one")
        manifest = self.manifest()
        self.assertEqual(verify(self.source, manifest)["git_state"], "head_verified")
        self.write("two", b"two")
        git(self.source, "add", "two")
        git(self.source, "commit", "-q", "-m", "two")
        with self.assertRaisesRegex(SourceMismatch, "HEAD"):
            verify(self.source, manifest)

    def test_manifest_digest_pin_rejects_a_rewritten_manifest(self):
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        from scripts.service_source_guard import digest_bytes
        pin = digest_bytes(manifest.read_bytes())
        self.assertEqual(verify(self.source, manifest, pin)["pin"], "a"*40)
        document = json.loads(manifest.read_bytes())
        document["pin"] = "b"*40
        document["identity_sha256"] = identity(document)
        manifest.write_bytes(json.dumps(document).encode())
        with self.assertRaisesRegex(SourceMismatch, "file digest"):
            verify(self.source, manifest, pin)

    def test_inconsistent_identity_and_bad_shape_fail_closed(self):
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        document = json.loads(manifest.read_bytes())
        document["pin"] = "b"*40
        manifest.write_bytes(json.dumps(document).encode())
        with self.assertRaisesRegex(SourceMismatch, "identity"):
            verify(self.source, manifest)
        for broken in ({}, {"schema": "x"}, {"schema": document["schema"],
                                             "pin": "a"*40, "entries": [{"path": "../x"}]}):
            manifest.write_bytes(json.dumps(broken).encode())
            with self.assertRaises(SourceMismatch):
                verify(self.source, manifest)

    def test_extra_missing_changed_mode_and_symlink_all_fail(self):
        self.write("keep", b"keep")
        self.write("exec", b"run", 0o755)
        (self.source/"link").symlink_to("keep")
        manifest = self.manifest("a"*40)
        original = (self.source/"keep").read_bytes()
        self.assertEqual(verify(self.source, manifest)["entries"], 3)
        cases = [
            ("extra", lambda: self.write("extra", b"extra"),
             lambda: (self.source/"extra").unlink()),
            ("missing", lambda: (self.source/"keep").unlink(),
             lambda: self.write("keep", original)),
            ("content", lambda: self.write("keep", b"different"),
             lambda: self.write("keep", original)),
            ("mode", lambda: (self.source/"exec").chmod(0o644),
             lambda: (self.source/"exec").chmod(0o755)),
            ("setuid", lambda: (self.source/"exec").chmod(0o4755),
             lambda: (self.source/"exec").chmod(0o755)),
            ("symlink", lambda: (self.source/"link").unlink() or (self.source/"link").symlink_to("exec"),
             lambda: (self.source/"link").unlink() or (self.source/"link").symlink_to("keep")),
        ]
        for label, change, restore in cases:
            with self.subTest(label):
                change()
                with self.assertRaises(SourceMismatch):
                    verify(self.source, manifest)
                restore()
                self.assertEqual(verify(self.source, manifest)["pin"], "a"*40)

    def test_root_directory_mode_is_part_of_the_pin(self):
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        self.source.chmod(0o700)
        with self.assertRaisesRegex(SourceMismatch, "root mode"):
            verify(self.source, manifest)

    def test_unreadable_subtree_fails_capture_instead_of_being_omitted(self):
        if os.geteuid() == 0:
            self.skipTest("root ignores directory permissions")
        self.write("sub/secret", b"secret")
        (self.source/"sub").chmod(0)
        self.addCleanup((self.source/"sub").chmod, 0o755)
        with self.assertRaisesRegex(SourceMismatch, "cannot read source tree"):
            capture(self.source, "a"*40)

    def test_enclosing_repository_head_is_not_borrowed(self):
        parent = self.root/"enclosing"
        parent.mkdir()
        git(parent, "init", "-q")
        (parent/"tracked").write_text("x\n")
        git(parent, "add", "tracked")
        git(parent, "commit", "-q", "-m", "base")
        source = parent/"service"
        source.mkdir()
        (source/"one").write_text("one")
        document = capture(source, "a"*40)
        manifest = self.root/"enclosing-manifest.json"
        manifest.write_bytes(json.dumps(document).encode()+b"\n")
        report = verify(source, manifest)
        self.assertTrue(report["git_state"].startswith("unavailable:"), report)
        self.assertEqual(report["pin"], "a"*40)

    def test_outside_check_rejects_a_symlink_that_lives_in_the_source(self):
        from scripts.service_source_guard import main
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        target = self.root/"outside.json"
        trapped = self.source/"outside.json"
        trapped.symlink_to(target)
        self.assertEqual(main(["verify", "--source", str(self.source),
                               "--manifest", str(manifest),
                               "--status", str(trapped)]), 1)
        self.assertFalse(target.exists())
        self.assertTrue(trapped.is_symlink())
        self.assertEqual(main(["capture", "--source", str(self.source),
                               "--pin", "a"*40, "--out", str(trapped)]), 1)
        self.assertFalse(target.exists())
        self.assertTrue(trapped.is_symlink())

    def test_special_file_and_missing_source_are_refused(self):
        os.mkfifo(self.source/"pipe")
        with self.assertRaisesRegex(SourceMismatch, "special"):
            capture(self.source, "a"*40)
        (self.source/"pipe").unlink()
        with self.assertRaisesRegex(SourceMismatch, "absolute"):
            capture(Path("relative"), "a"*40)

    def test_status_is_atomic_and_outside_the_source(self):
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        report = verify(self.source, manifest)
        status = self.root/"status.json"
        write_status(status, status_document(self.source, "verified", **report))
        document = json.loads(status.read_bytes())
        self.assertEqual(document["state"], "verified")
        self.assertEqual(document["pin"], "a"*40)
        self.assertEqual(sorted(path.name for path in self.root.iterdir()),
                         ["manifest.json", "source", "status.json"])

    def test_cli_refuses_a_status_path_inside_the_source_without_writing_it(self):
        from scripts.service_source_guard import main
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        trapped = self.source/"status.json"
        self.assertEqual(main(["verify", "--source", str(self.source),
                               "--manifest", str(manifest),
                               "--status", str(trapped)]), 1)
        self.assertFalse(trapped.exists())
        alias = self.root/"alias"
        alias.symlink_to(self.source, target_is_directory=True)
        self.assertEqual(main(["verify", "--source", str(self.source),
                               "--manifest", str(manifest),
                               "--status", str(alias/"status.json")]), 1)
        self.assertFalse(trapped.exists())

    def test_capture_requires_a_pin_without_git(self):
        self.write("one", b"one")
        with self.assertRaisesRegex(SourceMismatch, "pin"):
            capture(self.source)
        self.assertEqual(capture(self.source, "a"*40)["pin"], "a"*40)

    def test_manifest_round_trips_through_its_own_digest(self):
        self.write("one", b"one")
        manifest = self.manifest("a"*40)
        document, digest = load_manifest(manifest)
        self.assertEqual(document["identity_sha256"], identity(document))
        self.assertEqual(len(digest), 64)


if __name__ == "__main__":
    unittest.main()
