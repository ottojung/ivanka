"""Quarantine of untracked publisher-checkout debris preserves evidence.

The neutral publisher refuses to run recovery from a checkout with untracked
files, so one stray build artifact stops publication forever. The quarantine
helper moves exactly those non-source paths aside with a manifest; tracked
source modifications must still fail closed and nothing may be deleted.
"""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from scripts import publisher_checkout
from benchmarks.assembler_bench import publisher_transaction


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args],
                                   stderr=subprocess.STDOUT)


class PublisherCheckoutQuarantineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.repo = self.root / "checkout"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "symbolic-ref", "HEAD", "refs/heads/main")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "tracked.txt").write_text("tracked\n")
        git(self.repo, "add", "tracked.txt")
        git(self.repo, "commit", "-q", "-m", "base")
        self.destination = self.root / "quarantine"

    def write(self, relative, data=b"debris\n"):
        path = self.repo / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def manifest(self):
        return json.loads((self.destination / "manifest.json").read_bytes())

    def test_generated_asset_allowlist_matches_transaction(self):
        self.assertEqual(publisher_checkout.GENERATED_ASSETS,
                         publisher_transaction.ASSETS)

    def test_service_invokes_the_colocated_isolated_helper(self):
        script = Path(publisher_checkout.__file__).with_name(
            "neutral_bench_publish_service.sh")
        text = script.read_text()
        self.assertIn('"$PY" -I "$(dirname "$0")/publisher_checkout.py" '
                      "quarantine", text)
        self.assertTrue(script.with_name("publisher_checkout.py").is_file())

    def test_clean_checkout_is_a_no_op(self):
        self.assertIsNone(publisher_checkout.quarantine(
            self.repo, self.destination))
        self.assertFalse(self.destination.exists())

    def test_untracked_files_are_moved_with_a_manifest(self):
        payload = b"first artifact\n"
        file = self.write("benchmarks/build/table.bin", payload)
        link = self.repo / "benchmarks" / "source_lints"
        link.symlink_to("../../tracked.txt")
        manifest = publisher_checkout.quarantine(self.repo, self.destination)
        self.assertEqual(manifest, self.destination / "manifest.json")
        document = self.manifest()
        self.assertEqual(document["schema"], publisher_checkout.SCHEMA)
        self.assertEqual(document["head"], git(
            self.repo, "rev-parse", "HEAD").decode().strip())
        entries = {row["path"]: row for row in document["entries"]}
        self.assertEqual(set(entries), {"benchmarks/build/table.bin",
                                        "benchmarks/source_lints"})
        self.assertEqual(entries["benchmarks/build/table.bin"]["sha256"],
                         hashlib.sha256(payload).hexdigest())
        self.assertEqual(entries["benchmarks/source_lints"]["kind"], "symlink")
        self.assertEqual(entries["benchmarks/source_lints"]["link_target"],
                         "../../tracked.txt")
        self.assertEqual(
            (self.destination / "benchmarks/build/table.bin").read_bytes(),
            payload)
        self.assertEqual((self.destination / "benchmarks/source_lints")
                         .readlink(), Path("../../tracked.txt"))
        self.assertFalse(file.exists())
        self.assertEqual(git(self.repo, "status", "--porcelain").strip(), b"")

    def test_tracked_modification_fails_closed_without_mutation(self):
        self.write("untracked.txt")
        tracked = self.repo / "tracked.txt"
        tracked.write_text("modified\n")
        with self.assertRaises(publisher_checkout.TrackedChanges):
            publisher_checkout.quarantine(self.repo, self.destination)
        self.assertFalse(self.destination.exists())
        self.assertEqual(tracked.read_text(), "modified\n")
        self.assertTrue((self.repo / "untracked.txt").exists())

    def test_staged_rename_is_a_tracked_change_not_untracked(self):
        git(self.repo, "mv", "tracked.txt", "renamed.txt")
        with self.assertRaises(publisher_checkout.TrackedChanges) as caught:
            publisher_checkout.quarantine(self.repo, self.destination)
        self.assertEqual([code for code, _ in caught.exception.args[0]],
                         ["R "])
        self.assertFalse(self.destination.exists())

    def test_untracked_name_starting_with_status_marker_stays_untracked(self):
        self.write("??odd-name")
        publisher_checkout.quarantine(self.repo, self.destination)
        self.assertTrue((self.destination / "??odd-name").is_file())

    def test_generated_publication_asset_is_not_quarantined(self):
        self.write("site/bench/data/runs.json", b"{}\n")
        self.assertIsNone(publisher_checkout.quarantine(
            self.repo, self.destination))

    def test_generated_publication_asset_modification_is_allowed(self):
        data = self.repo / "site/bench/data/runs.json"
        data.parent.mkdir(parents=True)
        data.write_text("old\n")
        git(self.repo, "add", str(data.relative_to(self.repo)))
        git(self.repo, "commit", "-q", "-m", "data")
        data.write_text("new\n")
        self.write("untracked.txt")
        publisher_checkout.quarantine(self.repo, self.destination)
        self.assertEqual(data.read_text(), "new\n")
        self.assertTrue((self.destination / "untracked.txt").is_file())

    def test_generated_publication_asset_deletion_is_drift(self):
        data = self.repo / "site/bench/data/runs.json"
        data.parent.mkdir(parents=True)
        data.write_text("old\n")
        git(self.repo, "add", str(data.relative_to(self.repo)))
        git(self.repo, "commit", "-q", "-m", "data")
        data.unlink()
        with self.assertRaises(publisher_checkout.TrackedChanges):
            publisher_checkout.quarantine(self.repo, self.destination)

    def test_dotdot_destination_cannot_normalize_into_repository(self):
        self.write("untracked.txt")
        destination = self.root / "missing" / ".." / self.repo.name / "q"
        with self.assertRaises(publisher_checkout.Unsafe):
            publisher_checkout.quarantine(self.repo, destination)
        self.assertTrue((self.repo / "untracked.txt").exists())
        self.assertFalse((self.repo / "q").exists())

    def test_symlinked_destination_parent_is_refused(self):
        real = self.root / "real"
        real.mkdir()
        link = self.root / "link"
        link.symlink_to(real)
        self.write("untracked.txt")
        with self.assertRaises(publisher_checkout.Unsafe):
            publisher_checkout.quarantine(self.repo, link / "quarantine")
        self.assertTrue((self.repo / "untracked.txt").exists())

    def test_destination_inside_repository_is_refused(self):
        self.write("untracked.txt")
        with self.assertRaises(publisher_checkout.Unsafe):
            publisher_checkout.quarantine(
                self.repo, self.repo / "quarantine")
        self.assertTrue((self.repo / "untracked.txt").exists())

    def test_existing_destination_is_never_reused(self):
        self.write("untracked.txt")
        self.destination.mkdir()
        (self.destination / "kept").write_text("keep\n")
        with self.assertRaises(publisher_checkout.Unsafe):
            publisher_checkout.quarantine(self.repo, self.destination)
        self.assertEqual((self.destination / "kept").read_text(), "keep\n")
        self.assertTrue((self.repo / "untracked.txt").exists())

    def test_special_file_is_not_reported_as_checkout_drift(self):
        # Git does not list a FIFO as untracked, so it is neither drift nor
        # moved: only paths Git reports may be quarantined.
        self.write("a-regular.txt")
        os.mkfifo(self.repo / "b-fifo")
        publisher_checkout.quarantine(self.repo, self.destination)
        self.assertTrue((self.destination / "a-regular.txt").is_file())
        self.assertTrue((self.repo / "b-fifo").exists())

    def test_entry_refuses_a_special_file(self):
        os.mkfifo(self.repo / "b-fifo")
        with self.assertRaises(publisher_checkout.Unsafe):
            publisher_checkout._entry(self.repo, "b-fifo")

    def test_second_quarantine_after_a_move_is_a_no_op(self):
        self.write("untracked.txt")
        publisher_checkout.quarantine(self.repo, self.destination)
        self.assertIsNone(publisher_checkout.quarantine(
            self.repo, self.root / "second"))

    def test_cli_reports_tracked_drift_with_exit_three(self):
        (self.repo / "tracked.txt").write_text("modified\n")
        self.assertEqual(publisher_checkout.main([
            "quarantine", "--repo", str(self.repo),
            "--destination", str(self.destination)]), 3)
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
