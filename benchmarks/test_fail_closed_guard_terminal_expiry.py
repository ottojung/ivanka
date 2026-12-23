"""Bounded lifetime and moved-file rules for terminal STOP reservations.

A producer that dies without ``finish`` and a run folder that is moved or
copied to another disk must never block measurements forever, while anything
ambiguous still fails closed. No live host mutation: every case runs in a
private temporary root.
"""
import io
import json
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from assembler_bench import px_attempt_retention
from fail_closed_guard import lease, terminal
from fail_closed_guard.errors import GuardExceeded
from scripts import core_parallel_campaign as campaign

OWNER = "pxb-canary-20261222T2230Z"
CID = "a" * 64


class _Root(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="guard-terminal-expiry-")
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.stop = self.root / "STOP"

    def arm(self, **kwargs):
        record = terminal.arm(self.root, OWNER, slot="p1-0454", **kwargs)
        return record, record["nonce"]

    def audits(self):
        return [event for event in lease.events(self.root)
                if event.get("event") == terminal.AUDIT_EVENT]

    def backup(self, nonce):
        return terminal._dir(self.root) / ("STOP." + nonce + ".bak")

    def move_stop(self, data=None):
        """Simulate a copy to another disk: same bytes, new file instance."""
        before = os.stat(self.stop)
        copy = self.root / "STOP.copy-tmp"
        shutil.copyfile(self.stop, copy)
        if data is not None:
            copy.write_bytes(data)
        os.replace(copy, self.stop)
        after = os.stat(self.stop)
        self.assertNotEqual((before.st_dev, before.st_ino),
                            (after.st_dev, after.st_ino))


class ExpiryTests(_Root):
    def test_arm_records_bounded_expiry(self):
        record, nonce = self.arm()
        self.assertEqual(record["expires_at"],
                         record["armed_at"] + terminal.DEFAULT_MAX_SECONDS)
        self.assertEqual(terminal.read(self.root, nonce)["expires_at"],
                         record["expires_at"])
        self.assertEqual(terminal.DEFAULT_MAX_SECONDS, 6 * 3600)

    def test_expired_unfinished_reservation_is_retired_as_failure(self):
        record, nonce = self.arm(max_seconds=60)
        result = terminal.consume_all(self.root, now=record["armed_at"] + 61)
        self.assertEqual(result, [{
            "slot": "p1-0454", "status": "recovered", "outcome": "failure",
            "reason": terminal.EXPIRED_REASON, "event": terminal.AUDIT_EVENT}])
        self.assertFalse(self.stop.exists())
        final = terminal.read(self.root, nonce)
        self.assertEqual(final["outcome"], "failure")
        self.assertEqual(final["reason"], "expired_without_outcome")
        self.assertEqual(final["evidence"]["expires_at"], record["expires_at"])
        self.assertEqual(self.backup(nonce).read_bytes(),
                         (OWNER + "\n").encode())
        audits = self.audits()
        self.assertEqual(len(audits), 1)
        self.assertEqual(audits[0]["outcome"], "failure")
        self.assertEqual(audits[0]["reason"], terminal.EXPIRED_REASON)
        self.assertNotIn("stop_identity_moved", audits[0])
        # The existing strict journal parser still accepts the audit.
        px_attempt_retention._leases(self.root)
        # A late producer finish cannot rewrite the immutable outcome.
        with self.assertRaises(GuardExceeded) as caught:
            terminal.terminal(self.root, nonce, "success")
        self.assertEqual(caught.exception.reason, "record_conflict")
        # Replay is a no-op.
        self.assertEqual(terminal.consume_all(self.root,
                                              now=record["armed_at"] + 62), [])
        self.assertEqual(len(self.audits()), 1)

    def test_unexpired_unfinished_reservation_stays(self):
        record, nonce = self.arm(max_seconds=60)
        self.assertEqual(
            terminal.consume_all(self.root, now=record["armed_at"] + 59), [])
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, nonce, now=record["armed_at"] + 59)
        self.assertEqual(caught.exception.reason, "record_unavailable")
        self.assertTrue(self.stop.is_file())
        self.assertIsNone(terminal.read(self.root, nonce)["outcome"])
        self.assertEqual(self.audits(), [])
        self.assertFalse(self.backup(nonce).exists())

    def test_legacy_record_without_expiry_uses_default_lifetime(self):
        record, nonce = self.arm()
        legacy = {k: v for k, v in record.items() if k != "expires_at"}
        data = terminal._canonical(legacy) + b"\n"
        terminal._path(self.root, nonce).write_bytes(data)
        (terminal._dir(self.root) / terminal.CURRENT).write_bytes(data)
        self.assertNotIn("expires_at", terminal.read(self.root, nonce))
        armed = record["armed_at"]
        self.assertEqual(
            terminal.consume_all(
                self.root, now=armed + terminal.DEFAULT_MAX_SECONDS - 1), [])
        self.assertTrue(self.stop.is_file())
        result = terminal.consume_all(
            self.root, now=armed + terminal.DEFAULT_MAX_SECONDS + 1)
        self.assertEqual(result[0]["status"], "recovered")
        self.assertEqual(result[0]["reason"], terminal.EXPIRED_REASON)
        self.assertFalse(self.stop.exists())

    def test_recorded_expiry_is_capped_at_maximum_lifetime(self):
        record, nonce = self.arm()
        forever = dict(record, expires_at=record["armed_at"] + 10 ** 9)
        data = terminal._canonical(forever) + b"\n"
        terminal._path(self.root, nonce).write_bytes(data)
        (terminal._dir(self.root) / terminal.CURRENT).write_bytes(data)
        result = terminal.consume_all(
            self.root, now=record["armed_at"] + terminal.MAX_MAX_SECONDS + 1)
        self.assertEqual(result[0]["status"], "recovered")

    def test_malformed_expiry_is_invalid(self):
        record, nonce = self.arm()
        for bad in ("soon", True, record["armed_at"] - 1, float("nan")):
            with self.subTest(bad=bad):
                text = json.dumps(dict(record, expires_at=bad))
                terminal._path(self.root, nonce).write_text(text)
                with self.assertRaises(GuardExceeded) as caught:
                    terminal.read(self.root, nonce)
                self.assertEqual(caught.exception.reason, "record_invalid")

    def test_active_lease_blocks_expired_retirement(self):
        record, nonce = self.arm(max_seconds=60)
        lease.acquire(self.root, "live", "pilot", cid=CID, owner=OWNER)
        later = record["armed_at"] + 61
        self.assertEqual(terminal.consume_all(self.root, now=later), [
            {"slot": "p1-0454", "status": "deferred", "reason": "lease_active"}])
        self.assertTrue(self.stop.is_file())
        # Nothing is written before every check passed.
        self.assertIsNone(terminal.read(self.root, nonce)["outcome"])
        self.assertEqual(self.audits(), [])
        lease.release(self.root, "live", owner=OWNER, cid=CID)
        self.assertEqual(terminal.consume_all(self.root, now=later)[0]["status"],
                         "recovered")
        self.assertFalse(self.stop.exists())

    def test_busy_lock_blocks_expired_retirement(self):
        import fcntl
        record, nonce = self.arm(max_seconds=60)
        with (self.root / terminal.LOCK_NAME).open("a+") as held:
            fcntl.flock(held.fileno(), fcntl.LOCK_EX)
            result = terminal.consume_all(self.root,
                                          now=record["armed_at"] + 61)
            fcntl.flock(held.fileno(), fcntl.LOCK_UN)
        self.assertEqual(result[0]["reason"], "reservation_lock_busy")
        self.assertTrue(self.stop.is_file())
        self.assertIsNone(terminal.read(self.root, nonce)["outcome"])

    def test_expired_superseded_record_cannot_retire_newer_reservation(self):
        old, old_nonce = self.arm(max_seconds=60)
        newer, _ = self.arm()
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, old_nonce, now=old["armed_at"] + 61)
        self.assertEqual(caught.exception.reason, "record_superseded")
        self.assertTrue(self.stop.is_file())
        self.assertIsNone(terminal.read(self.root, old_nonce)["outcome"])
        # The current (newer, unexpired) reservation stays too.
        self.assertEqual(terminal.consume_all(self.root,
                                              now=old["armed_at"] + 61), [])
        self.assertTrue(self.stop.is_file())


class ArmLifetimeBoundsTests(_Root):
    def test_api_bounds(self):
        for bad in (59, terminal.MAX_MAX_SECONDS + 1, True, "600",
                    float("inf"), float("nan")):
            with self.subTest(bad=bad):
                with self.assertRaises(GuardExceeded) as caught:
                    terminal.arm(self.root, OWNER, max_seconds=bad)
                self.assertEqual(caught.exception.reason, "lifetime_invalid")
                self.assertFalse(self.stop.exists())
        for good in (terminal.MIN_MAX_SECONDS, terminal.MAX_MAX_SECONDS):
            with self.subTest(good=good):
                record = terminal.arm(self.root, OWNER, max_seconds=good)
                self.assertEqual(record["expires_at"],
                                 record["armed_at"] + good)

    def test_cli_bounds(self):
        for bad in ("59", str(terminal.MAX_MAX_SECONDS + 1)):
            with self.subTest(bad=bad):
                with redirect_stderr(io.StringIO()), \
                        self.assertRaises(SystemExit) as caught:
                    terminal.main(["arm", "--root", str(self.root),
                                   "--owner", OWNER, "--max-seconds", bad])
                self.assertEqual(caught.exception.code, 2)
                self.assertFalse(self.stop.exists())
        out = io.StringIO()
        with patch("sys.stdout", out):
            terminal.main(["arm", "--root", str(self.root), "--owner", OWNER,
                           "--max-seconds", "120"])
        record = json.loads(out.getvalue())
        self.assertEqual(record["expires_at"], record["armed_at"] + 120)


class MovedStopTests(_Root):
    def test_copied_stop_with_finished_record_is_retired(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        self.move_stop()
        result = terminal.consume_all(self.root)
        self.assertEqual(result[0]["status"], "recovered")
        self.assertEqual(result[0]["outcome"], "success")
        self.assertFalse(self.stop.exists())
        audits = self.audits()
        self.assertEqual(len(audits), 1)
        self.assertIs(audits[0]["stop_identity_moved"], True)
        # The strict retention parser accepts the marked audit ...
        px_attempt_retention._leases(self.root)
        # ... but only with the marker exactly True.
        path = self.root / ".worker-lease.jsonl"
        path.write_text(json.dumps(dict(audits[0], stop_identity_moved=False))
                        + "\n")
        with self.assertRaisesRegex(ValueError, "unknown worker lease schema"):
            px_attempt_retention._leases(self.root)

    def test_copied_stop_of_expired_unfinished_record_is_retired(self):
        record, nonce = self.arm(max_seconds=60)
        self.move_stop()
        result = terminal.consume_all(self.root, now=record["armed_at"] + 61)
        self.assertEqual(result[0]["status"], "recovered")
        self.assertEqual(result[0]["reason"], terminal.EXPIRED_REASON)
        self.assertIs(self.audits()[0]["stop_identity_moved"], True)
        self.assertFalse(self.stop.exists())

    def test_whole_folder_copied_to_another_path_is_retired(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "failure", reason="helper_copy")
        with tempfile.TemporaryDirectory(prefix="guard-terminal-moved-") as t:
            moved = Path(t) / "copy"
            shutil.copytree(self.root, moved)
            result = terminal.consume_all(moved)
            self.assertEqual(result[0]["status"], "recovered")
            self.assertFalse((moved / "STOP").exists())
        # The original folder is untouched by the copy's consumer.
        self.assertTrue(self.stop.is_file())

    def test_copied_stop_with_superseded_record_stays(self):
        old, old_nonce = self.arm()
        terminal.terminal(self.root, old_nonce, "success")
        newer, _ = self.arm()  # same owner bytes, pointer moves to newer
        self.move_stop()
        with self.assertRaises(GuardExceeded) as caught:
            terminal.consume(self.root, old_nonce)
        self.assertEqual(caught.exception.reason, "record_superseded")
        self.assertTrue(self.stop.is_file())
        self.assertEqual(self.audits(), [])

    def test_copied_stop_with_different_bytes_stays(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        self.move_stop(data=(OWNER + "\n\n").encode())
        result = terminal.consume_all(self.root)
        self.assertEqual(result, [{"slot": "p1-0454", "status": "deferred",
                                   "reason": "record_mismatch"}])
        self.assertTrue(self.stop.is_file())
        self.assertEqual(self.audits(), [])

    def test_recreated_stop_after_retirement_still_fails_closed(self):
        """ABA: a retired nonce never retires a later identical-bytes STOP."""
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        terminal.consume_all(self.root)
        self.stop.write_text(OWNER + "\n")
        self.assertEqual(terminal.consume_all(self.root), [
            {"slot": "p1-0454", "status": "deferred",
             "reason": "stop_instance_mismatch"}])
        self.assertTrue(self.stop.is_file())
        self.assertEqual(len(self.audits()), 1)

    def test_active_lease_blocks_moved_retirement(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        self.move_stop()
        lease.acquire(self.root, "live", "pilot", cid=CID, owner=OWNER)
        self.assertEqual(terminal.consume_all(self.root)[0]["reason"],
                         "lease_active")
        self.assertTrue(self.stop.is_file())


class CampaignPregrantConsumeTests(_Root):
    def _args(self, **extra):
        launcher = self.root / "runner.py"
        receipt = self.root / "receipt.json"
        launcher.write_text("pass")
        receipt.write_text("{}")
        base = dict(
            out=self.root, owner="test", runner=launcher,
            runner_sha256=campaign.sha(launcher), receipt=receipt,
            receipt_sha256=campaign.sha(receipt), python="python3",
            image="a" * 64, commit="b" * 40, priority=1,
            lease_root=self.root, calibration_rival=None,
            calibration_plan=None, calibration_plan_sha256=None,
            retained_image=False, register_core_version=True, armed=True)
        base.update(extra)
        return SimpleNamespace(**base)

    def _run_one(self, args, case, **patches):
        with patch.object(campaign.runner, "parallel_slot_path",
                          return_value=self.root / "grant"), \
                patch.object(campaign, "check_manifest", return_value={}), \
                patch.object(campaign.subprocess, "run",
                             return_value=SimpleNamespace(returncode=0)), \
                patch.object(campaign, "retained_watchdog_refusal",
                             return_value=None), \
                patch.object(campaign, "capacity_hint", return_value=True), \
                patch.object(campaign, "terminal_summary_valid",
                             return_value=True), \
                patch.object(campaign.resource_pool, "_create"), \
                patch.object(campaign, "sha", side_effect=lambda p: (
                    args.runner_sha256 if Path(p) == args.runner else
                    args.receipt_sha256 if Path(p) == args.receipt
                    else "0" * 64)), \
                patch.object(campaign, "issue_grant") as issue:
            if "consume_all" in patches:
                with patch.object(campaign.stop_terminal, "consume_all",
                                  side_effect=patches["consume_all"]) as hook:
                    row = campaign.run_one(args, case, {})
                return row, issue, hook
            row = campaign.run_one(args, case, {})
            return row, issue, None

    def test_finished_stop_is_retired_before_the_grant(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        seen = []
        real = campaign.stop_terminal.consume_all

        def spy(root):
            seen.append(Path(root))
            return real(root)
        row, issue, hook = self._run_one(self._args(), "R101", consume_all=spy)
        self.assertEqual(seen, [self.root])
        issue.assert_called_once()
        self.assertEqual(row["status"], "controller_terminal")
        self.assertFalse(self.stop.exists())
        log = (self.root / "R101" / "controller.log").read_text()
        self.assertIn("PREGRANT_STOP_CONSUME", log)
        self.assertEqual(len(self.audits()), 1)

    def test_consume_refusal_is_logged_and_existing_checks_still_run(self):
        self.arm()  # unfinished, unexpired: the STOP must stay a barrier

        def refuse(root):
            raise campaign._GuardExceeded("journal_unreadable")
        row, issue, hook = self._run_one(self._args(), "R102",
                                         consume_all=refuse)
        hook.assert_called_once_with(self.root)
        issue.assert_not_called()
        self.assertEqual(row["status"], "pregrant_capacity_deferred")
        self.assertEqual(row["pregrant_reason"], "STOP")
        self.assertTrue(self.stop.is_file())
        log = (self.root / "R102" / "controller.log").read_text()
        self.assertIn("journal_unreadable", log)

    def test_unfinished_unexpired_stop_still_defers_grant(self):
        self.arm()
        row, issue, _ = self._run_one(self._args(), "R103")
        issue.assert_not_called()
        self.assertEqual(row["pregrant_reason"], "STOP")
        self.assertTrue(self.stop.is_file())

    def test_retire_helper_never_raises(self):
        for exc in (campaign._GuardExceeded("record_conflict"),
                    OSError("disk"), ValueError("bad")):
            with self.subTest(exc=exc):
                with patch.object(campaign.stop_terminal, "consume_all",
                                  side_effect=exc), \
                        redirect_stderr(io.StringIO()) as err:
                    rows = campaign.retire_finished_stop(self.root)
                self.assertEqual(rows[0]["status"], "refused")
                self.assertIn("PREGRANT_STOP_CONSUME", err.getvalue())

    def test_calibration_wait_loop_consumes_before_hint(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "failure", reason="helper_copy")
        calls = []

        def worker(a, case, contract, attempt=0):
            calls.append(attempt)
            return {"case": case, "status": "controller_terminal",
                    "returncode": 0}
        a = SimpleNamespace(admission_wait_seconds=5, armed=True,
                            lease_root=self.root)
        clock = iter(range(1000))
        with redirect_stderr(io.StringIO()):
            row = campaign.run_calibration_with_retry(
                a, "R104", {}, worker=worker,
                hint=lambda r: not (Path(r) / "STOP").exists(),
                sleep=lambda s: None, monotonic=lambda: next(clock),
                maintenance=lambda r: False)
        self.assertEqual(row["status"], "controller_terminal")
        self.assertEqual(calls, [0])
        self.assertFalse(self.stop.exists())

    def test_pregrant_wait_consumes_before_hint(self):
        record, nonce = self.arm()
        terminal.terminal(self.root, nonce, "success")
        with redirect_stderr(io.StringIO()):
            reason = campaign.wait_pregrant_capacity(
                self.root, 0, hint=lambda r: not (Path(r) / "STOP").exists())
        self.assertIsNone(reason)
        self.assertFalse(self.stop.exists())


if __name__ == "__main__":
    unittest.main()
