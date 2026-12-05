import tempfile
import unittest
from pathlib import Path
from scripts import p1_interrupted_lane_suffix as s


class SuffixTests(unittest.TestCase):
    def test_interrupted_prefix_is_never_retried(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "first").mkdir()
            (p / "first" / "request.json").touch()
            self.assertEqual(s.classify(p, ["first", "next", "last"], None),
                             (["next", "last"], ["first"]))

    def test_nonprefix_attempt_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "second").mkdir()
            with self.assertRaisesRegex(ValueError, "attempt exists after"):
                s.classify(p, ["first", "second"], None)

    def test_absent_but_reported_terminal_refuses(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "not classified"):
                s.classify(Path(temp), ["first"], [{"case": "first", "status": "controller_terminal"}])

    def test_log_only_startup_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            home = p / "first"
            home.mkdir()
            (home / "controller.log").write_text(
                "fatal: cannot change to /fixture\nsubprocess.CalledProcessError: fixture")
            rows = [{"case": "first", "status": "preflight_refused", "returncode": 1},
                    {"case": "next", "status": "not_launched_after_failure"}]
            self.assertEqual(s.classify(p, ["first", "next"], rows), (["first", "next"], []))
            (home / "request.json").touch()
            self.assertEqual(s.classify(p, ["first", "next"], rows), (["next"], ["first"]))

    def test_symlink_is_not_absent(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "first").symlink_to(p / "missing")
            self.assertEqual(s.classify(p, ["first", "next"], None), (["next"], ["first"]))
