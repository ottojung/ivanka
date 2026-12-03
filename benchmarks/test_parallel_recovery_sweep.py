"""Sweep discovery is advisory and exact recovery remains authoritative."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

from fail_closed_guard import parallel_recovery_sweep as s, resource_pool
from fail_closed_guard.errors import GuardExceeded


class SweepTests(unittest.TestCase):
    def test_dead_candidates_only_and_refusal_preserves_claims(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "state/parallel-claims"
            directory.mkdir(parents=True)
            for name in ("a", "b", "c"):
                (directory/name).write_bytes(name.encode())
            def parse(path, _):
                pid = {"a": 5, "b": 6, "c": 7}[path.name]
                return {"controller": {"pid": pid}, "lease_id": path.name}, None
            exact = Mock(side_effect=[GuardExceeded("parallel_recovery_task_present"),
                                      Path("/audit/verified")])
            with patch.object(resource_pool, "read_budget", return_value=(None, "pin")), \
                 patch.object(resource_pool, "_parse", side_effect=parse):
                rows = s.sweep(root, graphroot="/fixture", storage_sha="f"*64,
                               snapshot=lambda: {5: {}}, recover=exact)
            self.assertEqual([r["state"] for r in rows], ["refused", "recovered"])
            self.assertEqual([c.kwargs["ident"] for c in exact.call_args_list], ["b", "c"])
            self.assertEqual(len(list(directory.iterdir())), 3)

    def test_bounded_recovery_and_unsafe_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            directory = root / "state/parallel-claims"
            directory.mkdir(parents=True)
            for i in range(5):
                (directory/str(i)).write_bytes(b"claim")
            exact = Mock(return_value=Path("/audit/verified"))
            with patch.object(resource_pool, "read_budget", return_value=(None, "pin")), \
                 patch.object(resource_pool, "_parse", return_value=(
                     {"controller":{"pid":8},"lease_id":"dead"},None)):
                rows=s.sweep(root,graphroot="/fixture",storage_sha="f"*64,
                             limit=2,snapshot=lambda:{},recover=exact)
            self.assertEqual(len(rows),2)
            self.assertEqual(exact.call_count,2)
            with self.assertRaises(ValueError):
                s.sweep(root,graphroot="/fixture",storage_sha="f"*64,limit=0)
