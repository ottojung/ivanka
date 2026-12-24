"""Natural-exit proofs inside a user namespace (the storage runner).

Inside ``podman unshare`` every process outside the namespace has an
unreadable /proc/PID/ns/pid, so its record is structurally unavailable even
though its stat (process group, start time) is readable.  Such a record can
never be a member of a group whose process group it does not name.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import copy_overlay, copy_recover, watchdog
from fail_closed_guard.errors import GuardExceeded

BOUND = {"state": "bound_group", "pid": 500, "pgid": 500, "fingerprint": [77, 4026532737]}


def outside(pid, pgid):
    return {"pid": pid, "pgid": pgid, "ppid": 1, "starttime": 10 + pid, "pid_ns": None,
            "structural_unavailable": True}


class UsernsAbsence(unittest.TestCase):
    def test_unreadable_namespace_of_other_groups_does_not_block_absence(self):
        table = {1: outside(1, 1), 24: outside(24, 24), 900: {"pid": 900, "pgid": 900,
                 "starttime": 5, "pid_ns": 4026532737, "structural_unavailable": False}}
        self.assertTrue(watchdog.group_absence_proven(BOUND, table))

    def test_unknown_or_matching_records_still_fail_closed(self):
        for record in ({"pid": 600, "pgid": None, "structural_unavailable": True},
                       outside(601, 500), outside(500, 42),
                       {"pid": None, "pgid": 7, "structural_unavailable": True}):
            self.assertFalse(watchdog.group_absence_proven(BOUND, {1: outside(1, 1), 2: record}))

    def test_readable_member_still_blocks(self):
        table = {501: {"pid": 501, "pgid": 500, "starttime": 3, "pid_ns": 1,
                       "structural_unavailable": False}}
        self.assertFalse(watchdog.group_absence_proven(BOUND, table))


class Recover(unittest.TestCase):
    def test_refuses_without_a_bound_copy_group(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "storage.conf"
            conf.write_text("")
            with patch.object(copy_recover.copy_overlay, "require_px_root"), \
                 patch.object(copy_recover.store, "verify_namespace"), \
                 patch.object(copy_recover.watchdog, "bound_from_lease",
                              return_value={"state": "absent"}), \
                 patch.object(copy_recover.lease, "release") as release:
                with self.assertRaises(GuardExceeded):
                    copy_recover.recover(tmp, "copy-abc", storage_conf=conf, graphroot="/g")
                release.assert_not_called()

    def test_releases_only_after_the_teardown_proof(self):
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "storage.conf"
            conf.write_text("")
            bound = dict(BOUND, mode="copy_overlay", graphroot="/g", baseline_ids=["x"])
            order = []
            with patch.object(copy_recover.copy_overlay, "require_px_root"), \
                 patch.object(copy_recover.store, "verify_namespace"), \
                 patch.object(copy_recover.watchdog, "bound_from_lease", return_value=bound), \
                 patch.object(copy_recover.copy_overlay, "_teardown",
                              side_effect=lambda *a, **k: order.append("teardown") or {"process_group": 500}), \
                 patch.object(copy_recover.watchdog, "append_group_evidence",
                              side_effect=lambda *a, **k: order.append("evidence")), \
                 patch.object(copy_recover.lease, "release",
                              side_effect=lambda *a, **k: order.append("release")):
                proof = copy_recover.recover(tmp, "copy-abc", storage_conf=conf, graphroot="/g")
            self.assertEqual(order, ["teardown", "evidence", "release"])
            self.assertEqual(proof, {"process_group": 500})


if __name__ == "__main__":
    unittest.main()
