"""reap.py stops the whole command when it is stopped."""
import os
import signal
import subprocess
import sys
import time
import unittest
from pathlib import Path

REAP = Path(__file__).parent / "durable" / "reap.py"


class ReapTests(unittest.TestCase):
    def test_exit_status_passes_through(self):
        code = subprocess.call([sys.executable, str(REAP), sys.executable, "-c",
                                "raise SystemExit(7)"])
        self.assertEqual(code, 7)

    def test_term_stops_grandchildren(self):
        script = ("import subprocess,sys,time;"
                  "p=subprocess.Popen([sys.executable,'-c','import time;time.sleep(60)']);"
                  "print(p.pid,flush=True);time.sleep(60)")
        runner = subprocess.Popen([sys.executable, str(REAP), sys.executable, "-c", script],
                                  stdout=subprocess.PIPE, text=True)
        grandchild = int(runner.stdout.readline())
        runner.send_signal(signal.SIGTERM)
        self.assertEqual(runner.wait(timeout=10), 128 + signal.SIGTERM)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            try:
                os.kill(grandchild, 0)
            except ProcessLookupError:
                return
            time.sleep(0.1)
        self.fail("grandchild survived")


if __name__ == "__main__":
    unittest.main()
