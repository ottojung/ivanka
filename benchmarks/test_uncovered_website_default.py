"""Website uncovered default and low-coverage proxy labeling.

Founder decision Dec 1 2026: default Final MiCall alignment is uncovered
(score from conseq_all.csv MAX, ignore_coverage=True). Covered and weighted
covered remain optional diagnostics. Low-coverage diagnostics are an explicit
masking-based proxy from paired whole-seed MAX reports, never mislabeled as
exact-read depth. No gate, runner, MiCall, image, receipt, P0 or RAM change.
"""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class WebsiteDefaultTests(unittest.TestCase):
    def test_default_metric_is_uncovered_score(self):
        text = (ROOT / "site" / "bench" / "app.js").read_text()
        self.assertIn('metric:"score"', text)
        self.assertNotIn('metric:"weighted_covered_alignment_score"',
                         text.split("const state")[1].split("firstTool")[0])
        self.assertIn("Dec 1 2026", text)

    def test_alignment_param_prefers_uncovered_revision(self):
        text = (ROOT / "site" / "bench" / "app.js").read_text()
        self.assertIn('alignment_revision==="uncovered_whole_seed_max_v1"?"score"',
                      text.replace(" ", ""))

    def test_overview_summary_prefers_uncovered(self):
        text = (ROOT / "site" / "bench" / "overview.js").read_text()
        compact = text.replace(" ", "")
        self.assertIn('alignment_revision==="uncovered_whole_seed_max_v1"?"score"',
                      compact)

    def test_rankings_core_labels_uncovered(self):
        text = (ROOT / "site" / "bench" / "rankings.js").read_text()
        self.assertIn("Uncovered alignment (MiCall)", text)

    def test_low_coverage_labeled_proxy_not_exact_reads(self):
        text = (ROOT / "site" / "bench" / "metric_descriptions.js").read_text()
        self.assertIn("masking-based proxy", text)
        self.assertIn("not an exact count of individual reads", text)
        self.assertIn("Denominator for the fraction", text)
        self.assertIn("undefined when no definite calls exist", text)

    def test_covered_preserved_as_diagnostic(self):
        text = (ROOT / "site" / "bench" / "metric_descriptions.js").read_text()
        self.assertIn("Preserved as a diagnostic", text)
        self.assertIn("default Final MiCall alignment is the uncovered score",
                      text)


if __name__ == "__main__":
    unittest.main()
