"""Test replay orchestration without privileged mounts in CI."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/with_private_replay_namespace.sh"
FAKE = """#!/usr/bin/env python3
import os
from pathlib import Path
import sys
name = Path(sys.argv[0]).name
args = sys.argv[1:]
if name == "stat":
    assert args == ["-c", "%d:%i", "/workspace"], args
    print(os.environ.get("TEST_WORKSPACE", "1:2"))
elif name == "readlink":
    assert args == ["/proc/self/ns/mnt"], args
    print(os.environ.get("TEST_NAMESPACE", "host"))
elif name == "podman":
    assert args[0] == "unshare", args
    os.environ["TEST_NAMESPACE"] = "shared"
    if os.environ.get("TEST_SCENARIO") == "wrong-shared-workspace":
        os.environ["TEST_WORKSPACE"] = "2:3"
    os.execvp(args[1], args[1:])
elif name == "unshare":
    assert args[:4] == ["--mount", "--propagation", "private", "--"], args
    scenario = os.environ.get("TEST_SCENARIO", "")
    if scenario == "unshare-failed":
        sys.exit(41)
    if scenario != "same-shared-namespace":
        os.environ["TEST_NAMESPACE"] = "host" if scenario == "same-host-namespace" else "private"
    if scenario == "wrong-private-workspace":
        os.environ["TEST_WORKSPACE"] = "2:3"
    os.execvp(args[4], args[4:])
else:
    raise AssertionError(name)
"""


class PrivateReplayNamespaceTests(unittest.TestCase):
    def invoke(self, scenario="", args=None):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake = root / "fake"
            fake.write_text(FAKE)
            fake.chmod(0o755)
            for name in ("stat", "readlink", "podman", "unshare"):
                (root / name).symlink_to(fake)
            env = {**os.environ, "PATH": str(root) + os.pathsep + os.environ["PATH"],
                   "TEST_SCENARIO": scenario, "TEST_NAMESPACE": "host",
                   "TEST_WORKSPACE": "1:2"}
            command = [sys.executable, "-c",
                       "import os,sys; print(os.environ['TEST_NAMESPACE'], *sys.argv[1:]); sys.exit(17)",
                       "two words", "literal; argument"] if args is None else args
            return subprocess.run(["/bin/sh", str(SCRIPT), *command],
                                  env=env, capture_output=True, text=True)

    def test_private_namespace_and_argument_exit_status_preservation(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 17, result.stderr)
        self.assertEqual(result.stdout, "private two words literal; argument\n")

    def test_ambiguous_namespace_or_workspace_never_runs_command(self):
        for scenario in ("same-shared-namespace", "same-host-namespace",
                         "wrong-shared-workspace", "wrong-private-workspace"):
            with self.subTest(scenario=scenario):
                result = self.invoke(scenario)
                self.assertEqual(result.returncode, 2, result.stderr)
                self.assertIn("historical replay refused", result.stderr)
                self.assertEqual(result.stdout, "")

    def test_unshare_failure_is_not_retried_in_shared_namespace(self):
        result = self.invoke("unshare-failed")
        self.assertEqual(result.returncode, 41, result.stderr)
        self.assertEqual(result.stdout, "")

    def test_requires_command(self):
        result = self.invoke(args=[])
        self.assertEqual(result.returncode, 2)
        self.assertIn("usage:", result.stderr)
