"""PX service log lines carry UTC time, a reason code and bounded repeats."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "px_service_log.sh"


class ServiceLogTests(unittest.TestCase):
    def run_shell(self, body, *, now=1000, repeat=300):
        script = (
            f'. "{SCRIPT}"\n'
            'px_log_epoch() { echo "$NOW"; }\n'
            'px_log_utc() { echo "UTC-$NOW"; }\n'
            f'NOW={now}\n'
            f'PX_LOG_REPEAT_SECONDS={repeat}\n'
            + body
        )
        done = subprocess.run(["sh", "-c", script], capture_output=True,
                              text=True, check=True)
        return done.stdout.splitlines(), done.stderr.splitlines()

    def test_repeats_are_summarized_not_printed_every_poll(self):
        _, lines = self.run_shell(
            "px_log_state reason_a detail\n"
            "px_log_state reason_a detail\n"
            "px_log_state reason_a detail\n"
            "NOW=1300\n"
            "px_log_state reason_a detail\n"
            "px_log_state reason_b other\n")
        self.assertEqual(lines, [
            "UTC-1000 px_service reason_a detail",
            "UTC-1300 px_service reason_a detail repeats=2",
            "UTC-1300 px_service reason_b other",
        ])

    def test_reason_change_is_immediate_and_resets_suppression(self):
        _, lines = self.run_shell(
            "px_log_state reason_a detail\n"
            "NOW=1100\n"
            "px_log_state reason_b other\n"
            "NOW=1101\n"
            "px_log_state reason_b other\n"
            "NOW=1401\n"
            "px_log_state reason_b other\n")
        self.assertEqual(lines, [
            "UTC-1000 px_service reason_a detail",
            "UTC-1100 px_service reason_b other",
            "UTC-1401 px_service reason_b other repeats=1",
        ])

    def test_claim_age_and_mtime_come_from_the_file(self):
        with tempfile.TemporaryDirectory() as directory:
            claim = Path(directory) / "claim"
            claim.write_text("{}")
            os.utime(claim, (900, 900))
            out, _ = self.run_shell(
                f'px_age_seconds "{claim}"\n'
                f'px_mtime_utc "{claim}"\n'
                'px_age_seconds /nonexistent\n')
        self.assertEqual(out[0], "100")
        self.assertRegex(out[1], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        self.assertEqual(out[2], "unknown")


if __name__ == "__main__":
    unittest.main()
