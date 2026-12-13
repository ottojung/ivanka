#!/usr/bin/env python3
"""Focused tests for bounded_stitcher (no third-party dependencies)."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs

GB = 1_000_000_000
GIB = 1024 ** 3


class DeriveProfileTests(unittest.TestCase):
    def test_profile_allows_unlimited_address_space(self):
        self.assertEqual(bs.Profile(GB, GB - 1, 0, 60).address_space, 0)
        with self.assertRaises(ValueError):
            bs.Profile(GB, GB - 1, -1, 60)

    def test_profile_rejects_soft_above_hard(self):
        with self.assertRaises(ValueError):
            bs.Profile(GB, GB, GIB, 60)
        with self.assertRaises(ValueError):
            bs.Profile(GB, GB + 1, GIB, 60)

    def test_original_rule_is_floor_dominated(self):
        p = bs.derive_profile(2_900_000_000, rule="orig")
        self.assertEqual(p.hard_limit, 6 * GB)
        self.assertEqual(p.soft_limit, 5_400_000_000)
        self.assertEqual(p.address_space, 12 * GIB)
        self.assertEqual(p.wall_seconds, 3600)

    def test_original_rule_tracks_peak_above_floor(self):
        p = bs.derive_profile(5_000_000_000, rule="orig")
        self.assertEqual(p.hard_limit, 6_250_000_000)

    def test_corrected_rule_never_below_conservative_default(self):
        p = bs.derive_profile(2_613_616_640, stage0_seconds=1960.8, rule="corrected")
        self.assertEqual(p.hard_limit, 8 * GB)
        self.assertEqual(p.soft_limit, 7_200_000_000)
        self.assertEqual(p.wall_seconds, 3600)

    def test_corrected_rule_extends_wall_from_stage0(self):
        p = bs.derive_profile(2_613_616_640, stage0_seconds=4000, rule="corrected")
        self.assertEqual(p.wall_seconds, 5300)

    def test_corrected_rule_requires_stage0_time(self):
        with self.assertRaises(ValueError):
            bs.derive_profile(2_613_616_640, rule="corrected")

    def test_address_space_uses_measured_vsz(self):
        v = 10_282_639_360  # measured 100-contig VSZ
        p = bs.derive_profile(2_901_581_824, v, rule="orig")
        # ceil(1.2 V) = 12,339,167,232 < 12 GiB, so the 12 GiB floor wins.
        self.assertEqual(p.address_space, 12 * GIB)
        v2 = 11 * GIB
        p2 = bs.derive_profile(2_901_581_824, v2, rule="orig")
        self.assertEqual(p2.address_space, 14_173_392_077)  # ceil(1.2 * 11 GiB)
        p3 = bs.derive_profile(2_901_581_824, 5 * GIB, rule="orig")
        self.assertEqual(p3.address_space, 12 * GIB)

    def test_peak_above_eight_gb_requests_no_pilot(self):
        with self.assertRaises(ValueError):
            bs.derive_profile(8_000_000_001, rule="orig")


class WatchdogWallTests(unittest.TestCase):
    def test_requested_wall_above_clamp_is_not_realizable(self):
        profile = bs.Profile(8_000_000_000, 7_200_000_000, 12 * GIB, 3854)
        self.assertEqual(profile.realizable_wall_seconds(), 2400)

    def test_requested_wall_below_clamp_is_unchanged(self):
        profile = bs.Profile(8_000_000_000, 7_200_000_000, 12 * GIB, 2000)
        self.assertEqual(profile.realizable_wall_seconds(), 2000)

    def test_requested_wall_at_clamp_is_unchanged(self):
        profile = bs.Profile(8_000_000_000, 7_200_000_000, 12 * GIB, 2400)
        self.assertEqual(profile.realizable_wall_seconds(), 2400)

    def test_explicit_clamp_is_honoured(self):
        profile = bs.Profile(8_000_000_000, 7_200_000_000, 12 * GIB, 5000)
        self.assertEqual(profile.realizable_wall_seconds(6000), 5000)

    def test_nonpositive_clamp_is_rejected(self):
        profile = bs.Profile(8_000_000_000, 7_200_000_000, 12 * GIB, 1000)
        with self.assertRaises(ValueError):
            profile.realizable_wall_seconds(0)

    def test_exact_input_profile_reproduced(self):
        profile = bs.derive_profile(
            6_451_040_256, 22_914_629_632, 2685.2, rule="corrected"
        )
        self.assertEqual(profile.hard_limit, 8_063_800_320)
        self.assertEqual(profile.soft_limit, 7_257_420_288)
        self.assertEqual(profile.address_space, 27_497_555_559)
        self.assertEqual(profile.wall_seconds, 3854)
        self.assertEqual(profile.realizable_wall_seconds(), 2400)


class WallRealizabilityTests(unittest.TestCase):
    EXACT = dict(
        peak_rss=6_451_040_256,
        peak_vsz=22_914_629_632,
        stage0_seconds=2685.2,
    )

    def exact_profile(self) -> bs.Profile:
        return bs.derive_profile(rule="corrected", **self.EXACT)

    def test_exact_input_is_not_grantable_without_a_reviewed_ceiling(self):
        plan = self.exact_profile().wall_realizability(self.EXACT["stage0_seconds"])
        self.assertEqual(plan.requested_seconds, 3854)
        self.assertEqual(plan.watchdog_clamp_seconds, 2400)
        self.assertEqual(plan.effective_seconds, 2400)
        self.assertFalse(plan.realizable)
        self.assertFalse(plan.covers_stage0)
        self.assertAlmostEqual(plan.deficit_vs_stage0_seconds, 285.2)
        reason = plan.refusal_reason()
        self.assertIn("exceeds the enforceable 2400s", reason)
        self.assertIn("below the measured Stage-0 2685.200s", reason)

    def test_reviewed_ceiling_makes_the_exact_input_grantable(self):
        plan = self.exact_profile().wall_realizability(
            self.EXACT["stage0_seconds"], reviewed_ceiling=3854)
        self.assertTrue(plan.realizable)
        self.assertTrue(plan.covers_stage0)
        self.assertTrue(plan.covers_stage0_plus_reserve)
        self.assertIsNone(plan.refusal_reason())

    def test_ceiling_below_request_is_still_a_refusal(self):
        plan = self.exact_profile().wall_realizability(
            self.EXACT["stage0_seconds"], reviewed_ceiling=3000)
        self.assertEqual(plan.effective_seconds, 3000)
        self.assertFalse(plan.realizable)
        self.assertTrue(plan.covers_stage0)
        self.assertFalse(plan.covers_stage0_plus_reserve)
        reason = plan.refusal_reason()
        self.assertIn("exceeds the enforceable 3000s", reason)
        self.assertNotIn("below the measured Stage-0", reason)

    def test_ceiling_never_lowers_the_watchdog_clamp(self):
        plan = self.exact_profile().wall_realizability(
            reviewed_ceiling=1000)
        self.assertEqual(plan.effective_seconds, 2400)

    def test_wall_below_the_clamp_needs_no_ceiling(self):
        profile = bs.Profile(8 * GB, 7_200_000_000, 12 * GIB, 2000)
        plan = profile.wall_realizability()
        self.assertTrue(plan.realizable)
        self.assertIsNone(plan.covers_stage0)
        self.assertIsNone(plan.refusal_reason())

    def test_realizable_but_shorter_than_stage0_is_refused(self):
        profile = bs.Profile(8 * GB, 7_200_000_000, 12 * GIB, 2000)
        plan = profile.wall_realizability(2685.2)
        self.assertTrue(plan.realizable)
        self.assertFalse(plan.covers_stage0)
        self.assertIn("below the measured Stage-0", plan.refusal_reason())

    def test_require_realizable_wall_refuses_and_accepts(self):
        with self.assertRaises(ValueError):
            self.exact_profile().require_realizable_wall(self.EXACT["stage0_seconds"])
        plan = self.exact_profile().require_realizable_wall(
            self.EXACT["stage0_seconds"], reviewed_ceiling=3854)
        self.assertEqual(plan.effective_seconds, 3854)

    def test_inconsistent_effective_wall_is_rejected(self):
        with self.assertRaises(ValueError):
            bs.WallRealizability(3854, 2400, None, 3854)
        with self.assertRaises(ValueError):
            bs.WallRealizability(3854, 2400, 3854, 2400)

    def test_invalid_clamp_and_ceiling_are_rejected(self):
        profile = self.exact_profile()
        with self.assertRaises(ValueError):
            profile.wall_realizability(watchdog_clamp=0)
        with self.assertRaises(ValueError):
            profile.wall_realizability(reviewed_ceiling=0)
        with self.assertRaises(ValueError):
            profile.wall_realizability(stage0_seconds=-1)

    def test_default_realizable_wall_agrees_with_the_plan(self):
        profile = self.exact_profile()
        self.assertEqual(profile.realizable_wall_seconds(),
                         profile.wall_realizability().effective_seconds)

    def test_cli_derive_reports_the_refusal_and_exit_code(self):
        base = ["derive", "--peak-rss", str(self.EXACT["peak_rss"]),
                "--peak-vsz", str(self.EXACT["peak_vsz"]),
                "--stage0-seconds", str(self.EXACT["stage0_seconds"])]
        self.assertEqual(bs.main(base), 0)
        self.assertEqual(bs.main(base + ["--require-realizable-wall"]), 2)
        self.assertEqual(
            bs.main(base + ["--reviewed-wall-ceiling", "3854",
                            "--require-realizable-wall"]), 0)


REPO_ROOT = next(
    (parent for parent in Path(__file__).resolve().parents
     if (parent / "benchmarks" / "fail_closed_guard" / "watchdog.py").is_file()),
    None,
)


class WatchdogSourceDriftTests(unittest.TestCase):
    """The duplicated clamp constant must match the deployed guard source."""

    def setUp(self):
        if REPO_ROOT is None:
            self.skipTest("fail_closed_guard sources are not part of this checkout")

    def guard(self, name: str) -> str:
        return (REPO_ROOT / "benchmarks" / "fail_closed_guard" / name).read_text()

    def test_clamp_constant_matches_the_guard(self):
        match = re.search(r"^DEFAULT_WALL_SECONDS\s*=\s*(\d+)\s*$",
                          self.guard("watchdog.py"), re.MULTILINE)
        self.assertIsNotNone(match)
        self.assertEqual(int(match.group(1)),
                         bs.WATCHDOG_WALL_CLAMP_SECONDS)

    def test_every_clamp_site_uses_the_guard_constant(self):
        expected = {
            "watchdog.py": "min(wall_seconds, DEFAULT_WALL_SECONDS)",
            "watchdog_contract.py": "min(wall_seconds, watchdog.DEFAULT_WALL_SECONDS)",
            "copy_overlay.py": "min(wall_seconds, watchdog.DEFAULT_WALL_SECONDS)",
        }
        for name, clamp in expected.items():
            with self.subTest(source=name):
                self.assertIn(clamp, self.guard(name))


class DefaultProfileTests(unittest.TestCase):
    def test_default_profile_is_exactly_the_conservative_defaults(self):
        p = bs.DEFAULT_PROFILE
        self.assertEqual(
            (p.hard_limit, p.soft_limit, p.address_space, p.wall_seconds),
            (8 * GB, 7_200_000_000, 16 * GIB, 3600),
        )


class DeriveOrFallbackTests(unittest.TestCase):
    EXACT = dict(
        peak_rss=6_451_040_256,
        peak_vsz=22_914_629_632,
        stage0_seconds=2685.2,
    )

    def test_incomplete_never_yields_a_partial_profile(self):
        cases = [
            dict(completed=False, **self.EXACT),
            dict(peak_rss=self.EXACT["peak_rss"], stage0_seconds=2685.2),
            dict(peak_rss=self.EXACT["peak_rss"], peak_vsz=22_914_629_632),
            dict(peak_vsz=22_914_629_632, stage0_seconds=2685.2),
            dict(),
        ]
        for kwargs in cases:
            with self.subTest(kwargs=sorted(kwargs)):
                self.assertEqual(bs.derive_or_fallback(**kwargs), bs.DEFAULT_PROFILE)

    def test_completed_uses_the_corrected_rule(self):
        derived = bs.derive_or_fallback(**self.EXACT)
        self.assertEqual(
            derived,
            bs.derive_profile(
                self.EXACT["peak_rss"], self.EXACT["peak_vsz"],
                self.EXACT["stage0_seconds"], rule="corrected",
            ),
        )
        self.assertNotEqual(derived, bs.DEFAULT_PROFILE)

    def test_eight_gb_stop_is_preserved(self):
        for completed in (True, False):
            with self.subTest(completed=completed), self.assertRaises(ValueError):
                bs.derive_or_fallback(8_000_000_001, 1, 1, completed=completed)


class InputIdentityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_matching_hash_returns_the_actual_digest(self):
        path = self.dir / "input.fasta"
        path.write_bytes(b">a\nACGT\n")
        expected = hashlib.sha256(path.read_bytes()).hexdigest()
        self.assertEqual(bs.verify_input_identity(path, expected), expected)

    def test_mismatch_raises(self):
        path = self.dir / "input.fasta"
        path.write_bytes(b">a\nACGT\n")
        with self.assertRaises(ValueError):
            bs.verify_input_identity(path, "0" * 64)

    def test_missing_file_raises(self):
        with self.assertRaises(ValueError):
            bs.verify_input_identity(self.dir / "absent.fasta")

    def test_malformed_expected_hash_raises(self):
        path = self.dir / "input.fasta"
        path.write_bytes(b"x")
        for bad in ("abc", "g" * 64, "0" * 63):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bs.verify_input_identity(path, bad)

    def test_cli_refuses_before_creating_output(self):
        path = self.dir / "input.fasta"
        path.write_bytes(b">a\nACGT\n")
        out = self.dir / "out"
        with self.assertRaises(SystemExit) as raised:
            bs.main([
                "stage0", "--out", str(out), "--no-idle-gate",
                "--input", str(path), "--expected-input-sha256", "0" * 64,
                "--", sys.executable, "-c", "print(1)",
            ])
        self.assertNotEqual(raised.exception.code, 0)
        self.assertFalse((out / "status.jsonl").exists())

    def test_cli_records_verified_identity(self):
        path = self.dir / "input.fasta"
        path.write_bytes(b">a\nACGT\n")
        expected = hashlib.sha256(path.read_bytes()).hexdigest()
        out = self.dir / "out"
        rc = bs.main([
            "run", "--out", str(out), "--no-idle-gate",
            "--input", str(path), "--expected-input-sha256", expected,
            "--", sys.executable, "-c", "print(1)",
        ])
        self.assertEqual(rc, 0)
        record = json.loads((out / "measure.json").read_text())
        self.assertEqual(record["input_identity"]["sha256"], expected)
        self.assertTrue(record["input_identity"]["verified"])


class RunBoundedTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.idle = lambda: (True, "test idle")

    def tearDown(self):
        self.tmp.cleanup()

    def profile(self, *, soft=1 * GIB, address=1 * GIB, wall=20):
        return bs.Profile(soft + 1, soft, address, wall)

    def test_success_records_peak(self):
        code = ("x=bytearray(50*1024*1024)\n"
                "import time; time.sleep(0.3)\n"
                "print(len(x))\n")
        record = bs.run_bounded([sys.executable, "-c", code],
                                self.profile(), self.dir / "ok",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "success")
        self.assertEqual(record["exit_code"], 0)
        self.assertGreaterEqual(record["sampled_tree_peak_rss_bytes"], 50 * 1024 * 1024)
        self.assertTrue((self.dir / "ok" / "measure.json").is_file())
        self.assertTrue((self.dir / "ok" / "status.jsonl").is_file())

    def test_soft_limit_kills_tree(self):
        code = ("x=bytearray(300*1024*1024)\n"
                "import time; time.sleep(5)\n")
        start = time.monotonic()
        record = bs.run_bounded([sys.executable, "-c", code],
                                self.profile(soft=100 * 1024 * 1024),
                                self.dir / "soft",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "soft_limit")
        self.assertLess(time.monotonic() - start, 10)
        self.assertNotEqual(record["exit_code"], 0)

    def test_wall_limit(self):
        record = bs.run_bounded([sys.executable, "-c", "import time; time.sleep(30)"],
                                self.profile(wall=1), self.dir / "wall",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "wall_limit")
        self.assertLess(record["elapsed_seconds"], 10)

    def test_address_space_rlimit(self):
        code = "x=bytearray(1024*1024*1024)\nprint(len(x))\n"
        record = bs.run_bounded([sys.executable, "-c", code],
                                self.profile(address=256 * 1024 * 1024),
                                self.dir / "as",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertNotEqual(record["exit_code"], 0)
        self.assertIn(record["classification"], ("child_error", "address_space_abort"))
        self.assertLess(record["sampled_tree_peak_vsz_bytes"], 512 * 1024 * 1024)

    def test_soft_limit_tears_down_grandchild(self):
        pidfile = self.dir / "grandchild.pid"
        code = (
            "import subprocess, sys, time\n"
            "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            f"open({str(pidfile)!r}, 'w').write(str(g.pid))\n"
            "x = bytearray(300*1024*1024)\n"
            "time.sleep(5)\n"
        )
        record = bs.run_bounded([sys.executable, "-c", code],
                                self.profile(soft=100 * 1024 * 1024),
                                self.dir / "tree",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "soft_limit")
        grandchild = int(pidfile.read_text())
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                os.kill(grandchild, 0)
            except ProcessLookupError:
                break
            time.sleep(0.05)
        else:
            self.fail(f"grandchild {grandchild} survived process-group teardown")

    def test_tree_rss_includes_grandchild(self):
        # 60 MB in the child + 60 MB in the grandchild exceeds a 100 MB soft
        # cap only if the sampler aggregates the whole tree.
        code = (
            "import subprocess, sys, time\n"
            "g = subprocess.Popen([sys.executable, '-c', "
            "'import time; x=bytearray(60*1024*1024); time.sleep(10)'])\n"
            "x = bytearray(60*1024*1024)\n"
            "time.sleep(10)\n"
        )
        record = bs.run_bounded([sys.executable, "-c", code],
                                self.profile(soft=100 * 1024 * 1024),
                                self.dir / "aggregate",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["classification"], "soft_limit")
        self.assertGreaterEqual(record["max_tree_processes"], 2)

    def test_idle_gate_refuses_without_starting(self):
        with self.assertRaises(RuntimeError):
            bs.run_bounded([sys.executable, "-c", "print(1)"],
                           self.profile(), self.dir / "busy",
                           idle_check=lambda: (False, "PX arm active"))
        self.assertFalse((self.dir / "busy" / "status.jsonl").exists())

    def test_status_journal_is_json_lines(self):
        bs.run_bounded([sys.executable, "-c", "import time; time.sleep(0.2)"],
                       self.profile(), self.dir / "journal",
                       sampler_interval=0.01, idle_check=self.idle)
        lines = (self.dir / "journal" / "status.jsonl").read_text().splitlines()
        self.assertGreater(len(lines), 3)
        for line in lines:
            row = json.loads(line)
            self.assertEqual(set(row), {"t", "tree_rss", "tree_vsz", "tree_processes"})


if __name__ == "__main__":
    unittest.main(verbosity=2)
