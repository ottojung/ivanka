"""The guard pins must describe the admission module this tree executes.

The PX guard verifies module bytes before it authorizes a retry, so a pin
that lags the admission source refuses every authorization against the
deployed checkout.  The admission pin and its signed identity manifest are
updated together; these tests fail if either half drifts again.
"""
import hashlib
import json
import unittest
from pathlib import Path

from assembler_bench import px_guard_source as guard

ROOT = Path(__file__).resolve().parents[1]
ADMISSION = "benchmarks/assembler_bench/exploratory_space.py"
IDENTITY = Path("benchmarks/assembler_bench/px_guard_identity.json")


class PxGuardIdentity(unittest.TestCase):
    def test_admission_pin_tracks_source_tree(self):
        actual = hashlib.sha256((ROOT / ADMISSION).read_bytes()).hexdigest()
        self.assertEqual(guard.EXPECTED[ADMISSION], actual)
        self.assertEqual(guard.DEPLOYED_EXPECTED[ADMISSION], actual)

    def test_identity_manifest_matches_deployed_map(self):
        blob = (ROOT / IDENTITY).read_bytes()
        identity = json.loads(blob)
        self.assertEqual(hashlib.sha256(blob).hexdigest(), guard.IDENTITY_SHA256)
        self.assertEqual(identity["schema"], guard.IDENTITY_SCHEMA)
        self.assertEqual(identity["source_commit"], guard.DEPLOYED_HEAD)
        self.assertEqual(identity["sources"], guard.DEPLOYED_EXPECTED)


if __name__ == "__main__":
    unittest.main()
