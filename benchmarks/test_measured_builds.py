import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from benchmarks import measured_builds as mb


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True,
                          text=True).stdout.strip()


class MeasuredBuildsTest(unittest.TestCase):
    def repo(self, root):
        git(root, "init", "-q")
        git(root, "config", "user.email", "t@example.invalid")
        git(root, "config", "user.name", "t")
        git(root, "config", "commit.gpgsign", "false")
        for path in ("src/lib.rs", "tests/a.rs", "source_lints/x", "Cargo.toml",
                     "Cargo.lock", "build.rs", "README.md"):
            p = Path(root, path)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(path + "\n")
        git(root, "add", ".")
        git(root, "commit", "-q", "-m", "a")

    def test_key_ignores_non_build_paths_and_tracks_build_paths(self):
        with tempfile.TemporaryDirectory() as root:
            self.repo(root)
            first = mb.build_key(cwd=root)
            Path(root, "README.md").write_text("changed\n")
            git(root, "commit", "-qam", "docs")
            self.assertEqual(mb.build_key(cwd=root), first)
            Path(root, "src/lib.rs").write_text("changed\n")
            git(root, "commit", "-qam", "src")
            self.assertNotEqual(mb.build_key(cwd=root), first)

    def test_check_finds_only_registered_builds(self):
        with tempfile.TemporaryDirectory() as root:
            self.repo(root)
            reg = Path(root, "reg.json")
            reg.write_text(json.dumps({"schema": "ivanka.measured-builds.v1", "builds": [
                {"build_key": mb.build_key(cwd=root), "source": "s"}]}))
            self.assertEqual(mb.check(cwd=root, path=reg)["source"], "s")
            Path(root, "src/lib.rs").write_text("unmeasured\n")
            git(root, "commit", "-qam", "src")
            self.assertIsNone(mb.check(cwd=root, path=reg))

    def test_main_carries_a_measured_build(self):
        # AGENTS.md "Main carries only measured Ivanka builds": enforced on CI runs
        # for pushes to main (GitHub sets these variables in every step).
        if not (os.environ.get("GITHUB_EVENT_NAME") == "push"
                and os.environ.get("GITHUB_REF") == "refs/heads/main"):
            self.skipTest("only on pushes to main")
        root = Path(__file__).resolve().parent.parent
        self.assertIsNotNone(mb.check("HEAD", cwd=root),
                             "main's Ivanka build tree is not a measured build")

    def test_registry_rows_are_well_formed(self):
        rows = mb.registry()
        self.assertTrue(rows)
        for row in rows:
            self.assertEqual(len(row["build_key"]), 64)
            self.assertEqual(len(row["source"]), 40)


if __name__ == "__main__":
    unittest.main()
