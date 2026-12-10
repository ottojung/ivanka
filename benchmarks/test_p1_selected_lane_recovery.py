import tempfile
import unittest
from pathlib import Path
from scripts import p1_selected_lane_recovery as r


class RecoveryTests(unittest.TestCase):
    def test_no_spawn_must_have_no_attempt_directory(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"case"
            row={"status":"not_launched_after_local_drain"}
            self.assertTrue(r.safe_unlaunched(row,p))
            p.mkdir()
            self.assertFalse(r.safe_unlaunched(row,p))

    def test_known_global_preflight_only(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            reason="exact frozen comparator image absent from shared store"
            row={"status":"global_preflight_refused","global_preflight_reason":reason}
            (p/"controller.log").write_text("runner: error: gate failed closed: "+reason+"\n")
            self.assertTrue(r.safe_unlaunched(row,p))
            (p/"request.json").write_text("{}")
            self.assertFalse(r.safe_unlaunched(row,p))

    def test_named_capability_mismatch_is_not_auto_recovered(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)
            reason=("watchdog_source_mismatch: watchdog.py "
                    "(observer aaaaaaaaaaaaaaaa != controller bbbbbbbbbbbbbbbb)")
            row={"status":"global_preflight_refused","global_preflight_reason":reason}
            (p/"controller.log").write_text("runner: error: gate failed closed: "+reason+"\n")
            self.assertFalse(r.safe_unlaunched(row,p))

    def test_ambiguous_or_deferred_evidence_not_silently_retried(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"case"
            self.assertFalse(r.safe_unlaunched({"status":"controller_unsealed"},p))
            self.assertFalse(r.safe_unlaunched({"status":"admission_wait_expired",
                                               "deferred_attempts":[{"proof":"x"}]},p))
