"""The PX maintenance hint treats every boundary representation as present.

``maintenance_requested`` is the supervisor's drain hint. Like the
authoritative ``resource_pool.Slot`` admission gate and the retirement and
recovery paths, it must fail closed: a dangling, cyclic, self-referential or
replaced sentinel is a presence signal, not an absent file.
"""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock

from assembler_bench import px_parallel_supervisor as parallel


class MaintenanceBoundaryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.supervisor = MagicMock()
        self.supervisor.root = self.root
        self.supervisor._stopped.return_value = False

    def assert_maintenance(self, expected):
        self.assertIs(parallel.maintenance_requested(self.supervisor), expected)

    def test_absent_boundary_does_not_request_maintenance(self):
        self.assert_maintenance(False)

    def test_regular_boundary_requests_maintenance(self):
        (self.root / "P1_BOUNDARY_CLAIM").write_text("hold\n")
        self.assert_maintenance(True)

    def test_dangling_boundary_symlink_requests_maintenance(self):
        (self.root / "P1_BOUNDARY_CLAIM").symlink_to(
            self.root / "missing-claim-target")
        self.assert_maintenance(True)

    def test_self_referential_boundary_symlink_requests_maintenance(self):
        (self.root / "P1_BOUNDARY_CLAIM").symlink_to(
            self.root / "P1_BOUNDARY_CLAIM")
        self.assert_maintenance(True)

    def test_cyclic_boundary_symlinks_request_maintenance(self):
        marker = self.root / "P1_BOUNDARY_CLAIM"
        peer = self.root / "cycle-peer"
        marker.symlink_to(peer)
        peer.symlink_to(marker)
        self.assert_maintenance(True)

    def test_replaced_boundary_symlink_requests_maintenance(self):
        target = self.root / "foreign-sentinel"
        target.write_text("foreign\n")
        (self.root / "P1_BOUNDARY_CLAIM").symlink_to(target)
        self.assert_maintenance(True)

    def test_stop_still_requests_maintenance(self):
        self.supervisor._stopped.return_value = True
        self.assert_maintenance(True)


if __name__ == "__main__":
    unittest.main()
