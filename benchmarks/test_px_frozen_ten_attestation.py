"""The frozen-ten attestation verifier fails closed on every unproven row."""
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from assembler_bench import verify_px_frozen_ten_attestation as verifier


TOOLS = ("skesa", "idba-ud", "minia", "ray", "unicycler",
         "tadpole", "soapdenovo2", "fermi-lite", "penguin", "savage")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *argv):
    subprocess.run(["git", "-C", str(root), *argv], check=True,
                   capture_output=True)


class FrozenTenVerifierTest(unittest.TestCase):
    """A wrong parent, digest or native path must never read as a pass."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.workspace = self.tmp / "workspace"
        self.workspace.mkdir()
        self.repo = self.tmp / "micall"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.name", "Test")
        git(self.repo, "config", "user.email", "test@example.invalid")
        git(self.repo, "config", "commit.gpgsign", "false")
        (self.repo / "README").write_text("frozen\n")
        git(self.repo, "add", "README")
        git(self.repo, "commit", "-q", "-m", "frozen")
        self.frozen = self._head()
        modules = self.repo / "micall" / "core"
        modules.mkdir(parents=True)
        self.commands = modules / "benchmark_assembler.py"
        self.denovo = modules / "denovo.py"
        self.commands.write_text("# fixed adapter\n")
        self.denovo.write_text("# fixed denovo\n")
        git(self.repo, "add", "micall")
        git(self.repo, "commit", "-q", "-m", "adapter")
        self.pin = self._head()
        self.manifest = self._manifest()

    def _head(self):
        return subprocess.run(
            ["git", "-C", str(self.repo), "rev-parse", "HEAD"],
            check=True, capture_output=True, text=True).stdout.strip()

    def _manifest(self):
        commands = sha(self.commands.read_bytes())
        denovo = sha(self.denovo.read_bytes())
        tools = {}
        for tool in TOOLS:
            native = self.workspace / "native" / f"{tool}.bin"
            native.parent.mkdir(exist_ok=True)
            native.write_bytes(f"native {tool}\n".encode())
            tools[tool] = {
                "adapter_commit": self.pin,
                "adapter_commands_sha256": commands,
                "adapter_denovo_sha256": denovo,
                "native_artifact": f"native/{tool}.bin",
                "native_sha256": sha(native.read_bytes()),
            }
        return {
            "frozen_upstream_master": self.frozen,
            "frozen_seven_manifest_sha256": "a" * 64,
            "tools": tools,
        }

    def verify(self):
        return verifier.verify(self.manifest, self.workspace, self.repo)

    def test_complete_manifest_passes_every_row(self):
        results = self.verify()
        self.assertEqual(len(results), 30)
        self.assertTrue(all(row["ok"] for row in results), results)

    def test_wrong_parent_is_rejected(self):
        (self.repo / "late").write_text("late\n")
        git(self.repo, "add", "late")
        git(self.repo, "commit", "-q", "-m", "late")
        late = self._head()
        self.manifest["tools"]["skesa"]["adapter_commit"] = late
        results = self.verify()
        failed = [row for row in results if not row["ok"]]
        self.assertEqual(len(failed), 1, results)
        self.assertEqual(failed[0]["tool"], "skesa")
        self.assertIn("frozen master", failed[0]["reason"])

    def test_wrong_module_digest_is_rejected(self):
        self.manifest["tools"]["ray"]["adapter_denovo_sha256"] = "0" * 64
        results = self.verify()
        failed = [row for row in results if not row["ok"]]
        self.assertEqual(len(failed), 1, results)
        self.assertEqual(failed[0]["kind"], "micall/core/denovo.py")
        self.assertEqual(failed[0]["tool"], "ray")

    def test_missing_native_artifact_is_rejected(self):
        (self.workspace / "native" / "penguin.bin").unlink()
        results = self.verify()
        failed = [row for row in results if not row["ok"]]
        self.assertEqual(len(failed), 1, results)
        self.assertEqual(failed[0]["kind"], "native")
        self.assertIn("FileNotFoundError", failed[0]["reason"])

    def test_symlinked_native_artifact_is_rejected(self):
        native = self.workspace / "native"
        real = native / "real.bin"
        real.write_bytes(b"real\n")
        link = native / "skesa.bin"
        link.unlink()
        link.symlink_to(real)
        results = self.verify()
        failed = [row for row in results if not row["ok"]]
        self.assertEqual(len(failed), 1, results)
        self.assertEqual(failed[0]["tool"], "skesa")
        self.assertIn("outside the declared root", failed[0]["reason"])

    def test_manifest_must_cover_exactly_ten_tools(self):
        del self.manifest["tools"]["savage"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_manifest_must_bind_the_frozen_seven_digest(self):
        self.manifest["frozen_seven_manifest_sha256"] = "not-a-digest"
        with self.assertRaises(ValueError):
            self.verify()


if __name__ == "__main__":
    unittest.main()
