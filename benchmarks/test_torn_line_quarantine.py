import json
import tempfile
import unittest
from pathlib import Path

from scripts import core_parallel_campaign as campaign
from scripts import quarantine_torn_watchdog_lines as quarantine


def _record(action, cid):
    return {"action": action, "at_utc": 1796484158.5, "cid": cid,
            "cid_source": "journal" if cid else None,
            "enforcement": "userspace_observed", "kernel_enforcement": False,
            "lease_state": "bound" if cid else "absent", "observations": {},
            "process_group": None, "reason": "heartbeat_stale",
            "result": "fail_closed", "rss_limit_bytes": 4000000000,
            "rss_upper_bound_bytes": 4294967296,
            "schema": "ivanka.watchdog-evidence.v1", "teardown": None,
            "teardown_error": None, "worker": "minia-1"}


def _canonical(record):
    return json.dumps(record, sort_keys=True, default=str)


class PreflightHintTests(unittest.TestCase):
    def _hint(self, text):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "controller.log"
            log.write_bytes(text.encode())
            return campaign.preflight_hint(log)

    def test_module_not_found_is_runner_runtime(self):
        text = ("Traceback (most recent call last):\n"
                '  File "fullmax_run.py", line 7, in <module>\n'
                "    from benchmarks.expanded import p1_bounded_pilot_runner as r\n"
                "ModuleNotFoundError: No module named 'benchmarks'\n")
        hint = self._hint(text)
        self.assertTrue(hint.startswith("runner_runtime_unavailable: "))
        self.assertIn("ModuleNotFoundError", hint)

    def test_journal_unreadable_stays_per_case(self):
        text = ("fullmax_run.py: error: gate failed closed: "
                "copy_overlay journal unavailable: journal_unreadable\n")
        self.assertEqual(self._hint(text), "journal_unreadable")

    def test_clean_and_global_logs_have_no_hint(self):
        self.assertIsNone(self._hint("all good\n"))
        self.assertIsNone(self._hint(
            "fullmax_run.py: error: gate failed closed: "
            "copy-overlay admission pin mismatch: abc\n"))


class SplitTornLineTests(unittest.TestCase):
    SCHEMA = "ivanka.watchdog-evidence.v1"

    def test_clean_line_returns_none(self):
        line = _canonical(_record("none", None))
        self.assertIsNone(quarantine.split_torn_line(line, self.SCHEMA))

    def test_glued_prefix_plus_suffix_splits(self):
        prefix_record = _record("teardown", "f" * 64)
        prefix_text = _canonical(prefix_record)
        truncated = prefix_text[: len(prefix_text) // 2]
        suffix_record = _record("teardown", "e" * 64)
        suffix_text = _canonical(suffix_record)
        prefix, suffix, obj = quarantine.split_torn_line(
            truncated + suffix_text, self.SCHEMA)
        self.assertEqual(prefix, truncated)
        self.assertEqual(suffix, suffix_text)
        self.assertEqual(obj["cid"], "e" * 64)

    def test_none_prefix_glued_suffix_splits(self):
        prefix_record = _record("none", None)
        truncated = _canonical(prefix_record)[:200]
        suffix_text = _canonical(_record("teardown", "9" * 64))
        _, suffix, obj = quarantine.split_torn_line(
            truncated + suffix_text, self.SCHEMA)
        self.assertEqual(suffix, suffix_text)
        self.assertEqual(obj["action"], "teardown")

    def test_triple_glue_refused(self):
        a = _canonical(_record("teardown", "a" * 64))
        b = _canonical(_record("teardown", "b" * 64))
        c = _canonical(_record("teardown", "c" * 64))
        with self.assertRaises(ValueError):
            quarantine.split_torn_line(a[:100] + b + c, self.SCHEMA)

    def test_noncanonical_suffix_refused(self):
        record = _record("teardown", "d" * 64)
        shuffled = {k: record[k] for k in reversed(list(record))}
        suffix = json.dumps(shuffled)  # insertion order, not canonical
        self.assertNotEqual(suffix, _canonical(record))
        with self.assertRaises(ValueError):
            quarantine.split_torn_line('{"action": "teardown", "cut' + suffix,
                                       self.SCHEMA)


if __name__ == "__main__":
    unittest.main()
