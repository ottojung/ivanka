"""The checked-out reviewed launcher must match its prospective pin."""
import unittest
from benchmarks.expanded.p1_bounded_pilot_runner import verify_copy_overlay_admission_pins

class CopyOverlayAdmissionPin(unittest.TestCase):
    def test_checked_out_reviewed_launcher(self):
        result = verify_copy_overlay_admission_pins()
        self.assertEqual(result["race_amendment"], "31f054af2fcf483ac4cb7a15635ead8b278e80eb")
        self.assertEqual(result["parallel_spawn_amendment"],
                         "bb12f0ae1b35ecb017409f304d394e94c48950d9")
        self.assertFalse(result["deployed"])
        self.assertFalse(result["build_executed"])
