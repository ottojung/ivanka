"""PX service readiness must not start a supervisor that cannot load its cohort.

Observed live: one missing synthetic read pair made ``load_cohort`` raise inside
``--supervise`` while ``--check-ready`` had just reported the service ready. The
s6 loop then restarted the supervisor immediately, producing an unbounded
traceback stream with no terminal result and no arm dispatched.
"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_execution


class CohortPresenceAdmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def run_ready(self):
        argv = ["px_execution", "--registry", str(self.root / "registry.json"),
                "--root", str(self.root), "--check-ready"]
        with patch.object(sys, "argv", argv), \
                patch.object(px_execution.exploratory_policy, "checked",
                             return_value={}), \
                patch.object(px_execution, "checked_baseline",
                             return_value=self.root / "baseline.json"), \
                patch.object(px_execution.exploratory_policy, "EXPERIMENTAL",
                             []), \
                patch.object(px_execution.px_remap_dispatch,
                             "RemapDispatch") as remap:
            remap.return_value.ready.return_value = True
            return px_execution.main()

    def test_missing_frozen_case_refuses_readiness(self):
        with patch.object(px_execution, "load_physical", return_value=[]), \
                patch.object(
                    px_execution, "load_synthetic",
                    side_effect=ValueError(
                        "original synthetic read pair is missing: "
                        "adapter_tails-s000")):
            self.assertEqual(self.run_ready(), 1)

    def test_present_frozen_cases_keep_readiness(self):
        with patch.object(px_execution, "load_physical", return_value=[]), \
                patch.object(px_execution, "load_synthetic", return_value=[]):
            self.assertEqual(self.run_ready(), 0)


if __name__ == "__main__":
    unittest.main()
