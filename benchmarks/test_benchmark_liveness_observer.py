"""Operational progress signals are not qualification or worker controls."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

PATH = Path(__file__).resolve().parents[1] / "scripts/benchmark_liveness_observer.py"
SPEC = importlib.util.spec_from_file_location("observer", PATH)
observer = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(observer)


class ObserverTests(unittest.TestCase):
    def test_progress_and_stalls(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index, publisher, worker = (root / name for name in ("index", "pub", "worker"))
            index.write_text(json.dumps({"entries": {"a": "digest"}}))
            publisher.write_text("VERIFIED_BENCHMARK_DATA_BRANCH " + "a" * 40
                                 + "\nNEUTRAL_DATA_BRANCH_VERIFIED 2026-12-04T00:00:00Z\n")
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 2, "pending_compute": 1, "cached_awaiting_publication": 1}\n')
            first = observer.collect(index, publisher, worker, {}, 0)
            self.assertEqual(first["warnings"], [])
            later = observer.collect(index, publisher, worker, first, 3601)
            self.assertEqual(set(later["warnings"]), {
                "px_no_observed_progress", "publication_no_observed_progress",
                "metrics_no_observed_progress"})
            index.write_text(json.dumps({"entries": {"a": "digest", "b": "other"}}))
            worker.write_text('READ_METRICS_QUEUE_PROGRESS {"queued": 2, "pending_compute": 0, "cached_awaiting_publication": 2}\n')
            final = observer.collect(index, publisher, worker, later, 3602)
            self.assertEqual(final["warnings"], ["publication_no_observed_progress"])
            self.assertEqual(final["px"]["observed_index_entries"], 2)
            self.assertFalse(final["qualification_claim"])

    def test_missing_sources_not_claimed_healthy(self):
        with tempfile.TemporaryDirectory() as directory:
            missing = Path(directory) / "missing"
            result = observer.collect(missing, missing, missing, {}, 0)
            self.assertEqual(len(result["errors"]), 3)
            self.assertNotIn("px", result)


if __name__ == "__main__":
    unittest.main()
