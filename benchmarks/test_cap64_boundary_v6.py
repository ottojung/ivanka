"""Focused tests for the bounded v6 cap-64 dense-jackpot decision."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded.cap64_boundary_v6 import decide, trace_summary


def arm(score, truth, contigs, sha):
    return {"score": score, "truth31_union_recovery": truth,
            "contig_count": contigs, "sha256": sha}


def base_summary():
    return {
        "determinism_ok": True,
        "noumi_identity_ok": True,
        "trace_wiring_ok": True,
        "arms_ok": True,
        "copydist_count": 1,
        "baseline_non_degenerate": True,
        "dense": {
            "off": arm(9900.0, 0.99, 1, "off"),
            "on64": arm(0.0, 0.0, 0, "empty"),
            "on64r": arm(0.0, 0.0, 0, "empty"),
            "on128": arm(9900.0, 0.99, 1, "relief"),
        },
        "trace": {"copydist": [{"entries": 100, "cap": 64,
                                "maxcopies": 100, "over": 90}],
                  "cap_rejection_lines": 5},
    }


class DecideTests(unittest.TestCase):
    def test_invalid_on_determinism(self):
        summary = base_summary()
        summary["determinism_ok"] = False
        self.assertEqual(decide(summary)[0], "INVALID")

    def test_expected_nonbinding(self):
        summary = base_summary()
        summary["trace"]["copydist"] = [{"entries": 100, "cap": 64,
                                         "maxcopies": 60, "over": 0}]
        summary["trace"]["cap_rejection_lines"] = 0
        summary["dense"]["on128"] = arm(0.0, 0.0, 0, "empty")
        self.assertEqual(decide(summary)[0], "EXPECTED-NONBINDING")

    def test_defect_admissible_but_empty(self):
        summary = base_summary()
        self.assertEqual(decide(summary), ("DEFECT",
                                           ["D1-admissible-but-empty"]))

    def test_defect_catastrophic(self):
        summary = base_summary()
        summary["trace"]["copydist"][0].update(entries=100, over=100)
        summary["dense"]["on128"] = arm(5000.0, 0.95, 1, "relief")
        self.assertEqual(decide(summary), ("DEFECT",
                                           ["D2-catastrophic-truncation"]))

    def test_expected_noncausal(self):
        summary = base_summary()
        summary["trace"]["copydist"][0].update(entries=100, over=99)
        summary["dense"]["on64"] = arm(9000.0, 0.98, 1, "same")
        summary["dense"]["on128"] = arm(9000.0, 0.98, 1, "same")
        self.assertEqual(decide(summary)[0], "EXPECTED-NONCAUSAL")

    def test_expected_truncation(self):
        summary = base_summary()
        summary["trace"]["copydist"][0].update(entries=100, over=99)
        summary["dense"]["on64"] = arm(8000.0, 0.80, 1, "on64")
        summary["dense"]["on128"] = arm(9000.0, 0.90, 1, "on128")
        self.assertEqual(decide(summary)[0], "EXPECTED-TRUNCATION")

    def test_unresolved_cap128_binds(self):
        summary = base_summary()
        summary["trace"]["copydist"][0].update(entries=100, over=99,
                                               maxcopies=200)
        summary["dense"]["on64"] = arm(8000.0, 0.80, 1, "on64")
        summary["dense"]["on128"] = arm(9000.0, 0.90, 1, "on128")
        self.assertEqual(decide(summary)[0], "UNRESOLVED-CAP128-BINDS")


class TraceTests(unittest.TestCase):
    def test_parses_one_copydist_and_cap_reasons(self):
        text = (
            "COPYDIST entries=10 cap=64 maxcopies=70 over=3 groups=1\n"
            "SEEDDEC k=1 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=70 over=1 reason=cap groups=1:0:70\n"
            "EXTDEC k=2 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=68 over=1 reason=cap groups=2:0:68\n"
            "SEEDDEC k=3 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=2 over=0 reason=none groups=3:0:2\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.log"
            path.write_text(text)
            result = trace_summary(path)
        self.assertEqual(result["copydist_count"], 1)
        self.assertEqual(result["copydist"][0]["maxcopies"], 70)
        self.assertEqual(result["seed_cap"], 1)
        self.assertEqual(result["ext_cap"], 1)


if __name__ == "__main__":
    unittest.main()
