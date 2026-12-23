"""A receipt measured under an unactivated binding is held, not fatal."""
import unittest

from benchmarks.assembler_bench import px_cohort_ingest as ingest

PINS = {"source_commit": "a" * 40, "adapter_commit": "b" * 40,
        "image_sha256": "c" * 64}


class HoldUnboundTests(unittest.TestCase):
    def test_matching_receipt_is_not_held(self):
        assemblers = {"idba-ud": dict(PINS, id="idba-ud")}
        receipts = {"r": dict(PINS, tool_id="idba-ud")}
        self.assertEqual(ingest._hold_unbound(receipts, assemblers), set())

    def test_new_adapter_is_held(self):
        assemblers = {"idba-ud": dict(PINS, id="idba-ud")}
        receipts = {"new": dict(PINS, tool_id="idba-ud", adapter_commit="d" * 40),
                    "old": dict(PINS, tool_id="idba-ud")}
        with self.assertLogs(level="WARNING"):
            held = ingest._hold_unbound(receipts, assemblers)
        self.assertEqual(held, {"new"})

    def test_nested_provenance_is_used(self):
        item = {"id": "x", "provenance": dict(PINS)}
        self.assertTrue(ingest.provenance_matches(dict(PINS), item))
        self.assertFalse(ingest.provenance_matches(dict(PINS, image_sha256="e" * 64), item))

    def test_unknown_tool_is_ignored(self):
        self.assertEqual(ingest._hold_unbound({"r": {"tool_id": "z"}}, {}), set())

    def test_case_still_refuses_mismatch(self):
        with self.assertRaisesRegex(ValueError, "provenance differs"):
            ingest._case(None, "r", dict(PINS, tool_id="x", image_sha256="e" * 64),
                         dict(PINS, id="x"), None)


if __name__ == "__main__":
    unittest.main()
