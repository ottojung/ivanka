"""Focused tests for the bounded v7 cap-semantics decision."""
import tempfile
import unittest
from pathlib import Path

from benchmarks.expanded.cap_semantics_v7 import decide, trace_summary


def arm(score, truth, contigs, sha):
    return {"score": score, "truth31_union_recovery": truth,
            "contig_count": contigs, "sha256": sha}


def trace(maxcopies=100, over=90, cap=5):
    return {"copydist": [{"entries": 100, "cap": 64,
                          "maxcopies": maxcopies, "over": over}],
            "copydist_count": 1,
            "reason_counts": {"cap": cap},
            "ext_maxcopies": 100,
            "decision_lines": cap}


def base_summary():
    return {
        "determinism_ok": True,
        "noumi_identity_ok": True,
        "trace_wiring_ok": True,
        "arms_ok": True,
        "baseline_non_degenerate": True,
        "cap128_equivalence_applicable": True,
        "cap128_equivalence_ok": True,
        "trace": trace(),
        "traceclamp": trace(cap=0),
        "dense": {
            "off": arm(9900.0, 0.99, 1, "off"),
            "on64": arm(0.0, 0.0, 0, "empty"),
            "on64clamp": arm(9900.0, 0.99, 1, "clamp"),
            "on64clamp-r": arm(9900.0, 0.99, 1, "clamp"),
            "on128": arm(9900.0, 0.99, 1, "clamp"),
            "trace": arm(0.0, 0.0, 0, "empty"),
            "traceclamp": arm(9900.0, 0.99, 1, "clamp"),
        },
    }


class DecideTests(unittest.TestCase):
    def test_invalid_on_determinism(self):
        summary = base_summary()
        summary["determinism_ok"] = False
        self.assertEqual(decide(summary)[0], "INVALID")

    def test_invalid_on_cap128_equivalence(self):
        summary = base_summary()
        summary["cap128_equivalence_ok"] = False
        self.assertEqual(decide(summary), ("INVALID",
                                           ["E5-cap128-equivalence"]))

    def test_expected_nonbinding(self):
        summary = base_summary()
        summary["trace"] = trace(maxcopies=60, over=0, cap=0)
        summary["dense"]["on128"] = arm(0.0, 0.0, 0, "empty")
        self.assertEqual(decide(summary)[0], "EXPECTED-NONBINDING")

    def test_semantics_inert(self):
        summary = base_summary()
        summary["dense"]["on64clamp"] = arm(0.0, 0.0, 0, "empty")
        self.assertEqual(decide(summary)[0], "SEMANTICS-INERT")

    def test_v6_defect_not_reproduced(self):
        summary = base_summary()
        summary["dense"]["on64"] = arm(9000.0, 0.98, 1, "on64")
        self.assertEqual(decide(summary)[0], "V6-DEFECT-NOT-REPRODUCED")

    def test_rejection_causes_starvation(self):
        self.assertEqual(decide(base_summary())[0],
                         "REJECTION-CAUSES-STARVATION")

    def test_partial_recovery(self):
        summary = base_summary()
        summary["dense"]["on64clamp"] = arm(5000.0, 0.6, 1, "partial")
        self.assertEqual(decide(summary)[0], "PARTIAL-RECOVERY")

    def test_clamp_does_not_recover(self):
        summary = base_summary()
        summary["dense"]["on64clamp"] = arm(300.0, 0.03, 1, "weak")
        self.assertEqual(decide(summary)[0], "CLAMP-DOES-NOT-RECOVER")


class TraceTests(unittest.TestCase):
    def test_parses_copydist_reasons_and_extension_max(self):
        text = (
            "COPYDIST entries=10 cap=64 maxcopies=70 over=3 groups=1\n"
            "SEEDDEC k=1 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=70 over=1 reason=cap groups=1:0:70\n"
            "EXTDEC k=2 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=68 over=1 reason=cap groups=2:0:68\n"
            "EXTDEC k=3 reads=1 cap=64 entries=1 molecules=1 coordinates=1 "
            "maxcopies=12 over=0 reason=single-molecule groups=3:0:12\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "trace.log"
            path.write_text(text)
            result = trace_summary(path)
        self.assertEqual(result["copydist_count"], 1)
        self.assertEqual(result["copydist"][0]["maxcopies"], 70)
        self.assertEqual(result["reason_counts"],
                         {"cap": 2, "single-molecule": 1})
        self.assertEqual(result["ext_maxcopies"], 68)
        self.assertEqual(result["decision_lines"], 3)


if __name__ == "__main__":
    unittest.main()
