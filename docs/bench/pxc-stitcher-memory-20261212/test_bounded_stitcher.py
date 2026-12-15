#!/usr/bin/env python3
"""Focused tests for bounded_stitcher (no third-party dependencies)."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import os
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

    def test_corrected_wall_ceils_the_fraction_instead_of_truncating(self):
        # S0 = 2685.91 s: 1.1 * S0 = 2954.501 s, ceil = 2955, + 900 = 3855.
        # Truncating S0 first (int(2685.91) = 2685 -> 2954 -> 3854) would
        # under-set the wall by one second.
        p = bs.derive_profile(6_451_040_256, 22_914_629_632, 2685.91,
                              rule="corrected")
        self.assertEqual(p.wall_seconds, 3855)

    def test_corrected_wall_is_exact_on_millisecond_boundaries(self):
        # S0 = 2685.2 s exactly: 2953.72 s -> ceil 2954 -> 3854 (unchanged).
        self.assertEqual(
            bs.derive_profile(6_451_040_256, 22_914_629_632, 2685.2,
                              rule="corrected").wall_seconds,
            3854,
        )
        # S0 = 2454.5 s: exactly 2700 s -> 3600 after the max().
        self.assertEqual(
            bs.derive_profile(2_613_616_640, stage0_seconds=2454.5,
                              rule="corrected").wall_seconds,
            3600,
        )
        # S0 = 2454.6 s: 2700.06 s -> ceil 2701 -> 3601.
        self.assertEqual(
            bs.derive_profile(2_613_616_640, stage0_seconds=2454.6,
                              rule="corrected").wall_seconds,
            3601,
        )

    def test_corrected_wall_rejects_negative_stage0_time(self):
        with self.assertRaises(ValueError):
            bs.derive_profile(2_613_616_640, stage0_seconds=-1.0,
                              rule="corrected")

    def test_pilot_wall_helper_is_the_single_definition(self):
        # The design-check evaluator imports this helper, so it must be the
        # exact arithmetic derive_profile applies, not a truncated copy.
        for s0 in (0.0, 65.582, 1960.79, 2454.5, 2454.6, 2455.5, 2685.2, 5000.0):
            with self.subTest(stage0_seconds=s0):
                self.assertEqual(
                    bs.pilot_wall_seconds(s0),
                    max(3600, bs._ceil_1p1_seconds(s0)
                        + bs.DOWNSTREAM_RESERVE_SECONDS),
                )
                self.assertEqual(
                    bs.pilot_wall_seconds(s0),
                    bs.derive_profile(2_613_616_640, stage0_seconds=s0,
                                      rule="corrected").wall_seconds,
                )
        self.assertEqual(bs.pilot_wall_seconds(2454.6), 3601)
        self.assertEqual(bs.pilot_wall_seconds(2685.2), 3854)
        with self.assertRaises(ValueError):
            bs.pilot_wall_seconds(-0.001)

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

    def test_corrected_rule_without_vsz_keeps_conservative_address_space(self):
        # An absent VSZ must fall back to the conservative 16 GiB default,
        # never to a zero, partial or lower address-space bound.
        profile = bs.derive_profile(6_451_040_256, None, 2685.2, rule="corrected")
        self.assertEqual(profile.address_space, bs.DEFAULT_ADDRESS_SPACE)
        self.assertEqual(profile.address_space, 16 * GIB)

    def test_corrected_A_never_below_conservative_default(self):
        # A host VSZ sample is a lower bound: it may raise A above the
        # conservative default but never lower it (criterion 2 in
        # REVISED_PARAMETER_RULES.md), for any measured or absent VSZ.
        for vsz in (None, 1 * GIB, 10 * GIB, bs.DEFAULT_ADDRESS_SPACE * 5 // 6):
            with self.subTest(vsz=vsz):
                profile = bs.derive_profile(6_451_040_256, vsz, 2685.2,
                                            rule="corrected")
                self.assertGreaterEqual(profile.address_space,
                                        bs.DEFAULT_ADDRESS_SPACE)

    def test_corrected_A_tracks_1_2x_vsz_above_default(self):
        vsz = 22_914_629_632
        profile = bs.derive_profile(6_451_040_256, vsz, 2685.2, rule="corrected")
        self.assertEqual(profile.address_space, -(-vsz * 6 // 5))
        self.assertGreater(profile.address_space, bs.DEFAULT_ADDRESS_SPACE)

    def test_original_rule_keeps_verbatim_12GiB_floor(self):
        # The historical rule is evaluated as written; only the corrected rule
        # is charged with the never-lower criterion.
        profile = bs.derive_profile(2_901_581_824, 5 * GIB, rule="orig")
        self.assertEqual(profile.address_space, 12 * GIB)

    def test_soft_limit_is_exact_floor_of_90_percent(self):
        # Uncovered rule: W = floor(0.9 H) on an H that is not divisible by 10.
        peak = 6_451_040_257
        hard = -(-peak * 5 // 4)  # ceil(1.25 P) = 8,063,800,322
        self.assertEqual(hard, 8_063_800_322)
        profile = bs.derive_profile(peak, 22_914_629_632, 2685.2, rule="corrected")
        self.assertEqual(profile.hard_limit, hard)
        self.assertEqual(profile.soft_limit, hard * 9 // 10)  # 7,257,420,289
        self.assertLess(profile.soft_limit, hard * 9 / 10)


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

    def test_cli_derive_reports_effective_watchdog_wall(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = bs.main([
                "derive", "--peak-rss", "6451040256", "--peak-vsz", "22914629632",
                "--stage0-seconds", "2685.2",
            ])
        self.assertEqual(rc, 0)
        payload = json.loads(out.getvalue())
        self.assertEqual(payload["watchdog_wall_clamp_seconds"], 2400)
        self.assertEqual(payload["effective_watchdog_wall_seconds"], 2400)
        self.assertTrue(payload["wall_clamped_by_watchdog"])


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

    def test_measure_records_clamped_watchdog_wall(self):
        record = bs.run_bounded([sys.executable, "-c", "print(1)"],
                                self.profile(wall=3854), self.dir / "clamped",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["watchdog_wall_clamp_seconds"], 2400)
        self.assertEqual(record["effective_watchdog_wall_seconds"], 2400)
        self.assertTrue(record["wall_clamped_by_watchdog"])
        on_disk = json.loads((self.dir / "clamped" / "measure.json").read_text())
        self.assertEqual(on_disk["effective_watchdog_wall_seconds"], 2400)

    def test_measure_records_unclamped_watchdog_wall(self):
        record = bs.run_bounded([sys.executable, "-c", "print(1)"],
                                self.profile(wall=20), self.dir / "unclamped",
                                sampler_interval=0.01, idle_check=self.idle)
        self.assertEqual(record["effective_watchdog_wall_seconds"], 20)
        self.assertFalse(record["wall_clamped_by_watchdog"])

    def test_require_realizable_wall_refuses_before_start(self):
        out = self.dir / "refused"
        with self.assertRaises(ValueError):
            bs.run_bounded([sys.executable, "-c", "print(1)"],
                           self.profile(wall=3854), out,
                           idle_check=self.idle, require_realizable_wall=True)
        self.assertFalse(out.exists())

    def test_require_realizable_wall_allows_exact_clamp(self):
        record = bs.run_bounded([sys.executable, "-c", "print(1)"],
                                self.profile(wall=2400), self.dir / "at-clamp",
                                sampler_interval=0.01, idle_check=self.idle,
                                require_realizable_wall=True)
        self.assertEqual(record["classification"], "success")
        self.assertFalse(record["wall_clamped_by_watchdog"])

    def test_cli_require_realizable_wall_refuses_before_creating_output(self):
        out = self.dir / "cli-refused"
        with self.assertRaises(SystemExit) as raised:
            bs.main([
                "run", "--out", str(out), "--no-idle-gate",
                "--wall-seconds", "3854", "--require-realizable-wall",
                "--", sys.executable, "-c", "print(1)",
            ])
        self.assertNotEqual(raised.exception.code, 0)
        self.assertFalse(out.exists())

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
