"""Grant-bound stitcher pilot profile and bounded runner.

Ordinary leases keep the 4 GB / 2,400 s watchdog ceilings. These tests pin
the pilot-only exception: the corrected derivation from a Stage-0 peak, the
durable lease binding, and the three former hard clamps (watchdog,
durable deadline, COPY budget) honouring a validated profile.
"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fail_closed_guard import (
    bounded_runner,
    copy_overlay,
    lease,
    pilot_profile,
    watchdog,
    watchdog_contract,
)
from fail_closed_guard.errors import GuardExceeded

GB = 1_000_000_000
GIB = 1024 ** 3
CID = "a" * 64
GRANT = "PX-ADMIT-test-20261212-penguin-H292-memory-pilot"
# Exact-input Stage-0 attempt 3 on the retained 544-contig input.
PEAK_RSS = 6_451_040_256
PEAK_VSZ = 22_914_629_632
STAGE0_SECONDS = 2685.2
INPUT_SHA256 = "088a26ed" + "0" * 56


def pilot_dict(**overrides):
    profile = pilot_profile.derive_profile(
        PEAK_RSS, PEAK_VSZ, STAGE0_SECONDS,
        grant_id=GRANT, input_sha256=INPUT_SHA256)
    profile.update(overrides)
    return profile


class DeriveProfileTests(unittest.TestCase):
    def test_attempt3_numbers(self):
        profile = pilot_dict()
        self.assertEqual(profile["hard_limit_bytes"], 8_063_800_320)
        self.assertEqual(profile["soft_limit_bytes"], 7_257_420_288)
        self.assertEqual(profile["address_space_bytes"], 27_497_555_559)
        self.assertEqual(profile["wall_seconds"], 3854)

    def test_host_lower_bound_never_lowers_default(self):
        profile = pilot_profile.derive_profile(
            2_613_616_640, None, 1960.8, grant_id=GRANT)
        self.assertEqual(profile["hard_limit_bytes"], 8 * GB)
        self.assertEqual(profile["soft_limit_bytes"], 7_200_000_000)
        self.assertEqual(profile["address_space_bytes"], 12 * GIB)
        self.assertEqual(profile["wall_seconds"], 3600)

    def test_wall_derived_from_stage0(self):
        profile = pilot_profile.derive_profile(
            2_613_616_640, None, 4000, grant_id=GRANT)
        self.assertEqual(profile["wall_seconds"], 5300)

    def test_peak_above_eight_gb_requests_no_pilot(self):
        with self.assertRaises(ValueError):
            pilot_profile.derive_profile(8 * GB + 1, None, 100, grant_id=GRANT)

    def test_missing_stage0_time_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.derive_profile(1 * GB, None, None, grant_id=GRANT)

    def test_derived_wall_above_ceiling_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.derive_profile(1 * GB, None, 6000, grant_id=GRANT)


class ValidateProfileTests(unittest.TestCase):
    def test_soft_must_be_below_hard(self):
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(soft_limit_bytes=8_063_800_320))

    def test_hard_above_ceiling_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(hard_limit_bytes=10 * GB + 1))

    def test_wall_above_ceiling_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(wall_seconds=7201))

    def test_unknown_field_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(extra_field=1))

    def test_bad_grant_and_digest_refused(self):
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(grant_id="not-a-grant"))
        with self.assertRaises(ValueError):
            pilot_profile.validate_profile(pilot_dict(input_sha256="zz"))

    def test_digest_is_canonical(self):
        profile = pilot_dict()
        shuffled = dict(reversed(list(profile.items())))
        self.assertEqual(pilot_profile.profile_sha256(profile),
                         pilot_profile.profile_sha256(shuffled))
        self.assertEqual(len(pilot_profile.profile_sha256(profile)), 64)


class EffectiveLimitsTests(unittest.TestCase):
    def test_ordinary_clamp_unchanged(self):
        limits = pilot_profile.effective_limits(
            7_257_420_288, 3854, None,
            ordinary_rss=watchdog.RSS_LIMIT,
            ordinary_wall=watchdog.DEFAULT_WALL_SECONDS)
        self.assertEqual(limits, (watchdog.RSS_LIMIT, watchdog.DEFAULT_WALL_SECONDS))

    def test_pilot_profile_is_authoritative(self):
        limits = pilot_profile.effective_limits(
            watchdog.RSS_LIMIT, watchdog.DEFAULT_WALL_SECONDS, pilot_dict(),
            ordinary_rss=watchdog.RSS_LIMIT,
            ordinary_wall=watchdog.DEFAULT_WALL_SECONDS)
        self.assertEqual(limits, (7_257_420_288, 3854))


class LeaseProfileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_pilot_profile_survives_bind_and_release(self):
        event = lease.acquire(self.root, "pilot-x", "pilot", owner="owner",
                              cid=CID, pilot_profile=pilot_dict())
        self.assertEqual(event["pilot_profile"]["wall_seconds"], 3854)
        lease.bind_cid(self.root, "pilot-x", CID, owner="owner")
        bound = watchdog.bound_from_lease(self.root, "pilot-x", {})
        self.assertEqual(bound["pilot_profile"]["hard_limit_bytes"], 8_063_800_320)
        self.assertEqual(bound["pilot_profile_sha256"],
                         pilot_profile.profile_sha256(pilot_dict()))
        lease.release(self.root, "pilot-x", owner="owner", cid=CID, proof={})
        released = watchdog.bound_from_lease(self.root, "pilot-x", {})
        self.assertEqual(released["pilot_profile"]["wall_seconds"], 3854)

    def test_ordinary_bound_has_no_profile_keys(self):
        lease.acquire(self.root, "ordinary", "pilot", owner="owner", cid=CID)
        bound = watchdog.bound_from_lease(self.root, "ordinary", {})
        self.assertNotIn("pilot_profile", bound)
        self.assertNotIn("pilot_profile_sha256", bound)

    def test_build_mode_cannot_carry_profile(self):
        with self.assertRaises(GuardExceeded):
            lease.acquire(self.root, "build-x", "build", owner="owner",
                          pilot_profile=pilot_dict())

    def test_malformed_recorded_profile_fails_closed(self):
        lease.append(self.root, {
            "schema": lease.SCHEMA, "lease": "tampered", "owner": "owner",
            "state": "active", "mode": "pilot", "cid": CID, "cidfile": None,
            "pid": None, "fingerprint": None, "at_utc": 1000.0,
            "pilot_profile": pilot_dict(wall_seconds=99999)})
        with self.assertRaises(GuardExceeded):
            watchdog.bound_from_lease(self.root, "tampered", {})


class DurableDeadlineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_ordinary_deadline_still_clamped(self):
        lease.acquire(self.root, "ordinary", "pilot", owner="o", cid=CID)
        start = lease.acquisition_start(self.root, "ordinary")
        deadline = watchdog_contract.durable_deadline(self.root, "ordinary", 3854)
        self.assertEqual(deadline, start + watchdog.DEFAULT_WALL_SECONDS)

    def test_pilot_deadline_uses_profile_wall(self):
        lease.acquire(self.root, "pilot-x", "pilot", owner="o", cid=CID,
                      pilot_profile=pilot_dict())
        start = lease.acquisition_start(self.root, "pilot-x")
        deadline = watchdog_contract.durable_deadline(
            self.root, "pilot-x", watchdog.DEFAULT_WALL_SECONDS)
        self.assertEqual(deadline, start + 3854)


class CheckOnceWallTests(unittest.TestCase):
    """At lease age 2,500 s only a pilot profile passes the wall check."""

    def observe_at_2500(self, bound):
        action = {"action": "teardown", "cid": CID,
                  "teardown": {"cid": CID, "container_removed": True,
                               "fresh_absence_check": True,
                               "method": "exact_cid_inspect",
                               "absence_proof": {"observed_absent": True}}}
        with tempfile.TemporaryDirectory() as tmp, \
                patch.object(watchdog, "pin_env", return_value={}), \
                patch.object(watchdog, "verify_namespace", return_value=True), \
                patch.object(watchdog, "bound_from_lease", return_value=bound), \
                patch.object(watchdog, "read_heartbeat",
                             side_effect=GuardExceeded("heartbeat_missing")), \
                patch.object(watchdog, "teardown_if_owned", return_value=action), \
                patch.object(watchdog.heartbeat, "withdraw"), \
                patch.object(watchdog.heartbeat, "advertise"):
            root = Path(tmp)
            with self.assertRaises(GuardExceeded) as caught:
                watchdog.check_once(root, "worker", storage_conf="fixture",
                                    graphroot="fixture",
                                    wall_clock=lambda: 2500)
            return caught.exception.reason

    def test_ordinary_lease_still_wall_limited(self):
        bound = {"state": "bound", "cid": CID, "durable_start": 0}
        self.assertEqual(self.observe_at_2500(bound), "wall_limit")

    def test_pilot_lease_passes_profile_wall(self):
        bound = {"state": "bound", "cid": CID, "durable_start": 0,
                 "pilot_profile": pilot_dict(),
                 "pilot_profile_sha256": pilot_profile.profile_sha256(pilot_dict())}
        # The next observation fails for an unrelated reason, proving the
        # 2,400 s clamp no longer fires inside the granted 3,854 s.
        self.assertEqual(self.observe_at_2500(bound), "heartbeat_missing")


class CopyOverlayBudgetTests(unittest.TestCase):
    def test_ordinary_budget_unchanged(self):
        self.assertEqual(
            copy_overlay.budget_limits(3854, 7_257_420_288),
            (watchdog.RSS_LIMIT, watchdog.DEFAULT_WALL_SECONDS))

    def test_pilot_budget_uses_profile(self):
        self.assertEqual(
            copy_overlay.budget_limits(
                watchdog.DEFAULT_WALL_SECONDS, watchdog.RSS_LIMIT,
                pilot_profile=pilot_dict()),
            (7_257_420_288, 3854))


class BoundedRunnerTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.idle = lambda: (True, "test idle")

    def tearDown(self):
        self.tmp.cleanup()

    def profile(self, *, soft=1 * GIB, address=1 * GIB, wall=20):
        return bounded_runner.Profile(soft + 1, soft, address, wall)

    def test_from_pilot_profile(self):
        profile = bounded_runner.Profile.from_pilot_profile(pilot_dict())
        self.assertEqual(profile.hard_limit, 8_063_800_320)
        self.assertEqual(profile.soft_limit, 7_257_420_288)
        self.assertEqual(profile.wall_seconds, 3854)

    def test_success_records_peak(self):
        code = ("x=bytearray(50*1024*1024)\nimport time; time.sleep(0.3)\n"
                "print(len(x))\n")
        record = bounded_runner.run_bounded(
            [sys.executable, "-c", code], self.profile(), self.dir / "ok",
            sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "success")
        self.assertGreaterEqual(record["sampled_tree_peak_rss_bytes"],
                                50 * 1024 * 1024)

    def test_soft_limit_kills_tree(self):
        code = "x=bytearray(300*1024*1024)\nimport time; time.sleep(5)\n"
        record = bounded_runner.run_bounded(
            [sys.executable, "-c", code],
            self.profile(soft=100 * 1024 * 1024), self.dir / "soft",
            sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "soft_limit")

    def test_wall_limit(self):
        record = bounded_runner.run_bounded(
            [sys.executable, "-c", "import time; time.sleep(30)"],
            self.profile(wall=1), self.dir / "wall",
            sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "wall_limit")
        self.assertLess(record["elapsed_seconds"], 10)

    def test_grandchild_aggregated_and_torn_down(self):
        pidfile = self.dir / "grandchild.pid"
        code = (
            "import subprocess, sys, time\n"
            "g = subprocess.Popen([sys.executable, '-c', "
            "'import time; x=bytearray(60*1024*1024); time.sleep(10)'])\n"
            f"open({str(pidfile)!r}, 'w').write(str(g.pid))\n"
            "x = bytearray(60*1024*1024)\nimport time; time.sleep(10)\n")
        record = bounded_runner.run_bounded(
            [sys.executable, "-c", code],
            self.profile(soft=100 * 1024 * 1024), self.dir / "tree",
            sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "soft_limit")
        self.assertGreaterEqual(record["max_tree_processes"], 2)
        grandchild = int(pidfile.read_text())
        for _ in range(40):
            try:
                os.kill(grandchild, 0)
            except ProcessLookupError:
                break
            time.sleep(0.05)
        else:
            self.fail(f"grandchild {grandchild} survived process-group teardown")

    def test_idle_gate_refuses_without_starting(self):
        with self.assertRaises(RuntimeError):
            bounded_runner.run_bounded(
                [sys.executable, "-c", "print(1)"], self.profile(),
                self.dir / "busy", idle_check=lambda: (False, "arm active"))
        self.assertFalse((self.dir / "busy" / "status.jsonl").exists())

    def test_journal_is_json_lines(self):
        bounded_runner.run_bounded(
            [sys.executable, "-c", "import time; time.sleep(0.2)"],
            self.profile(), self.dir / "journal",
            sampler_interval=0.01, idle_check=self.idle)
        lines = (self.dir / "journal" / "status.jsonl").read_text().splitlines()
        self.assertGreater(len(lines), 3)
        for line in lines:
            self.assertEqual(set(json.loads(line)),
                             {"t", "tree_rss", "tree_vsz", "tree_processes"})


if __name__ == "__main__":
    unittest.main()
