"""Persistent scheduler grant re-arms the owner-bound remap STOP between cases.

The global exclusive worker and per-case receipt/lease proof stay unchanged.
Only the same grant owner may be re-armed; foreign owners fail closed.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from assembler_bench import px_remap_dispatch, remap_pilot_cli as cli
from assembler_bench import remap_runner
from fail_closed_guard import stop


def _grant(path, *, owner="owner-A", aliases=None, cohorts=None, expires=2_000_000_000):
    panel = path.parent / "panel.json"
    panel.write_text("{}")
    record = {
        "schema": px_remap_dispatch.GRANT_SCHEMA,
        "operator": owner,
        "aliases": aliases or [],
        "cohorts": cohorts or ["physical", "synthetic"],
        "panel_path": str(panel),
        "panel_sha256": remap_runner.PANEL_SHA256,
        "acceptance_effect": "none",
        "expires_at_utc": expires,
    }
    # the dispatch reads panel digest through cli.digest_file; stub by patching
    path.write_text(json.dumps(record))
    return record


class RemapPersistentStopTest(unittest.TestCase):
    def _dispatch(self, root, grant_path, *, execute=None):
        config = cli.ReadinessConfig(
            storage_conf=root / "storage.conf",
            lock_path=root / ".global-worker.lock",
            stop_path=root / ".remap-pilot.STOP",
            watchdog_path=root / "watchdog.json",
            guard_root=root,
        )
        probes = mock.Mock()
        probes.lock_free.return_value = True
        probes.watchdog.return_value = {"ready": True}
        probes.stop.return_value = {"armed": True, "owner": "owner-A"}
        return px_remap_dispatch.RemapDispatch(
            root, grant_path=grant_path, config=config, probes=probes,
            execute=execute or (lambda *a, **k: {"executed": True}),
            clock=lambda: 1_700_000_000.0,
        )

    def test_rearms_same_grant_owner_after_retirement(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "remap").mkdir()
            (root / "storage.conf").write_text("[storage]\ndriver=\"overlay\"\ngraphroot=\"/tmp/g\"\nrunroot=\"/tmp/r\"\n")
            grant_path = root / "remap-grant.json"
            _grant(grant_path, owner="owner-A")
            stop_path = root / ".remap-pilot.STOP"
            # simulate: previous successful case retired STOP
            self.assertFalse(stop_path.exists())
            d = self._dispatch(root, grant_path, execute=lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not execute in this shape")))
            # call precheck/arm path via a minimal arm; we only verify re-arm before execute
            arm = {"tool_id": "micall-remap", "cohort": "physical", "alias": "R001",
                   "image_sha256": remap_runner.IMAGE_ID}
            case = mock.Mock()
            case.r1.parent = root
            case.r1.name = "r1.fq.gz"
            case.r2.name = "r2.fq.gz"
            case.input_hashes.return_value = {"R1": "1" * 64, "R2": "2" * 64}
            with mock.patch.object(cli, "digest_file", return_value=remap_runner.PANEL_SHA256):
                with mock.patch.object(remap_runner, "isolate_reads", side_effect=ValueError("stop after arm")):
                    result = d(arm, case, global_stop_path=str(root / "STOP"))
            self.assertEqual(result["outcome"], "deferred")
            self.assertIn("reads_ValueError", result["blockers"])
            self.assertTrue(stop_path.exists())
            self.assertEqual(stop_path.read_text().strip(), "owner-A")

    def test_durable_admission_keeps_case_authorization_bounded(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            grant_path = root / "remap-grant.json"
            record = _grant(grant_path, expires=None)
            d = self._dispatch(root, grant_path)
            with mock.patch.object(cli, "digest_file", return_value=remap_runner.PANEL_SHA256):
                with self.assertRaisesRegex(ValueError, "expired"):
                    d._grant("R001")
                record["persistent"] = True
                grant_path.write_text(json.dumps(record))
                owner, panel, expires = d._grant("R001")
                self.assertEqual(owner, "owner-A")
                self.assertEqual(expires, d.clock() + d.ttl_seconds)
                d.clock = lambda: 2_100_000_000.0
                self.assertEqual(d._grant("H001")[2], d.clock() + d.ttl_seconds)
                record["expires_at_utc"] = 1_700_000_000
                grant_path.write_text(json.dumps(record))
                with self.assertRaisesRegex(ValueError, "expired"):
                    d._grant("R001")
                grant_path.unlink()
                with self.assertRaises(FileNotFoundError):
                    d._grant("R001")

    def test_foreign_owner_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "remap").mkdir()
            (root / "storage.conf").write_text("[storage]\ndriver=\"overlay\"\ngraphroot=\"/tmp/g\"\nrunroot=\"/tmp/r\"\n")
            grant_path = root / "remap-grant.json"
            _grant(grant_path, owner="owner-A")
            stop_path = root / ".remap-pilot.STOP"
            stop.arm(stop_path, "owner-B")
            d = self._dispatch(root, grant_path)
            arm = {"tool_id": "micall-remap", "cohort": "physical", "alias": "R001",
                   "image_sha256": remap_runner.IMAGE_ID}
            case = mock.Mock()
            case.r1.parent = root
            case.r1.name = "r1.fq.gz"
            case.r2.name = "r2.fq.gz"
            case.input_hashes.return_value = {"R1": "1" * 64, "R2": "2" * 64}
            with mock.patch.object(cli, "digest_file", return_value=remap_runner.PANEL_SHA256):
                result = d(arm, case, global_stop_path=str(root / "STOP"))
            self.assertEqual(result["outcome"], "deferred")
            self.assertTrue(any("stop_owner_unauthorized" in b for b in result["blockers"]))
            self.assertEqual(stop_path.read_text().strip(), "owner-B")


if __name__ == "__main__":
    unittest.main()
