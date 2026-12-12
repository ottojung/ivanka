"""Intent 024 adopted synthetic cohort in the work graph.

A replaced parent row holds only measurements of its adopted replacement
input; an unmeasured arm stays absent and is never borrowed from the
original input. The cohort record binds one complete admission selection.
"""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.work_evidence import (
    COHORT, COHORT_SCHEMA, SELECTION_SCHEMA, panel_from_snapshot, read_cohort,
)

FAMILY = "clonal"
RULE = "docs/intents/024-reconstructable-synthetic-cohort.md"
VARIANT = "7" * 64
IMAGE = "4" * 64
VERSION = {"tool": "ivanka", "kind": "image", "identity": IMAGE,
           "container_image_id": IMAGE, "source_commit": "3" * 40}


def run(cohort, prefix, count):
    return {"cohort": cohort, "expected_sample_count": count,
            "source_manifest_sha256": ("1" if cohort == "real" else "2") * 64,
            "alignment_revision": "uncovered_whole_seed_max_v1",
            "tools": ["ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet"],
            "samples": [{"alias": f"{prefix}{i:03d}", "family": FAMILY,
                         "score": {"iva": 999},
                         "diagnostics": {"iva": {"covered_alignment_score": 900}}}
                        for i in range(1, count + 1)]}


REPORT = {"runs": [run("real", "R", 198), run("synthetic", "H", 464)]}


def selection(replaced=(1,), outstanding=()):
    rows = []
    for i in range(1, 465):
        name = f"{FAMILY}-s{i - 1:03d}"
        if i in outstanding:
            rows.append({"parent": name, "status": "outstanding", "original_witnesses": [],
                         "replacement": None})
        elif i in replaced:
            rows.append({"parent": name, "status": "replacement_witness",
                         "original_witnesses": [],
                         "replacement": {"input_sha256": VARIANT, "tool": "iva"}})
        else:
            rows.append({"parent": name, "status": "original_witness",
                         "original_witnesses": ["iva"], "replacement": None})
    return {"schema": SELECTION_SCHEMA, "all_witnessed": not outstanding, "rows": rows}


def variant_case(score=None, outcome="success", evidence="9", diagnostics=None):
    return {"cohort": "synthetic", "canonical_alias": "H001-" + VARIANT[:16],
            "input_variant": VARIANT, "input_sha256": VARIANT, "family": FAMILY,
            "outcome": outcome, "covered_score": score, "evidence_sha256": evidence * 64,
            "diagnostics": diagnostics or {}}


class SyntheticCohort(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)

    def write(self, doc, **override):
        sel = self.root / "selection.json"
        sel.write_text(json.dumps(doc))
        pin = {"schema": COHORT_SCHEMA, "rule": RULE, "manifest": "2" * 64,
               "selection": str(sel),
               "selection_sha256": hashlib.sha256(sel.read_bytes()).hexdigest(), **override}
        (self.root / COHORT).write_text(json.dumps(pin))

    def test_absent_record_is_not_adopted(self):
        self.assertIsNone(read_cohort(self.root, REPORT))

    def test_complete_selection_maps_replaced_aliases(self):
        self.write(selection(replaced=(1, 17)))
        self.assertEqual(read_cohort(self.root, REPORT), {"H001": VARIANT, "H017": VARIANT})

    def test_refuses_incomplete_unbound_or_drifted_selection(self):
        self.write(selection(outstanding=(5,)))
        with self.assertRaisesRegex(ValueError, "not completely witnessed"):
            read_cohort(self.root, REPORT)
        for bad in ({"manifest": "1" * 64}, {"rule": "other"}, {"selection": "relative.json"},
                    {"selection_sha256": "0" * 64}):
            self.write(selection(), **bad)
            with self.assertRaises((ValueError, OSError), msg=json.dumps(bad)):
                read_cohort(self.root, REPORT)
        doc = selection()
        doc["rows"][0]["replacement"]["tool"] = "ivanka"
        self.write(doc)
        with self.assertRaisesRegex(ValueError, "invalid replacement witness"):
            read_cohort(self.root, REPORT)
        doc = selection()
        doc["rows"][3]["parent"] = "other-s003"
        self.write(doc)
        with self.assertRaises(ValueError):
            read_cohort(self.root, REPORT)

    def test_replaced_row_uses_only_replacement_measurements(self):
        candidate = {**VERSION, "cases": [
            {"cohort": "synthetic", "canonical_alias": "H001", "outcome": "success",
             "covered_score": 1, "input_sha256": "8" * 64, "evidence_sha256": "a" * 64},
            variant_case(score=950, evidence="b",
                         diagnostics={"unmapped_to_covered_fraction": "0.01"}),
            {"cohort": "synthetic", "canonical_alias": "H002", "outcome": "success",
             "covered_score": 5, "input_sha256": "8" * 64, "evidence_sha256": "c" * 64},
        ]}
        rival = {"tool": "iva", "identity": "5" * 64, "cases": [variant_case(score=800)]}
        failed = {"tool": "spades", "identity": "6" * 64,
                  "cases": [variant_case(outcome="failure", evidence="d")]}
        evidence = {"image_versions": [rival, failed]}
        panel = panel_from_snapshot(REPORT, evidence, candidate, cohort={"H001": VARIANT})
        rows = {r.id: r for r in panel.rows}
        h1 = rows["H001"]
        self.assertEqual(h1.value("hybrid_alignment", "ivanka"), 950)
        self.assertEqual(h1.value("hybrid_alignment", "iva"), 800)
        self.assertFalse(h1.success("spades"))
        self.assertIn("spades", h1.arms)
        self.assertNotIn("abyss", h1.arms)  # unmeasured replacement: absent, not borrowed
        self.assertEqual(rows["H002"].value("hybrid_alignment", "ivanka"), 5)
        self.assertEqual(rows["H002"].value("hybrid_alignment", "iva"), 900)
        original = panel_from_snapshot(REPORT, evidence, candidate)
        self.assertEqual({r.id: r for r in original.rows}["H001"].value(
            "hybrid_alignment", "ivanka"), 1)

    def test_replacement_without_candidate_measurement_is_absent(self):
        rival = {"tool": "iva", "identity": "5" * 64, "cases": [variant_case(score=800)]}
        panel = panel_from_snapshot(REPORT, {"image_versions": [rival]},
                                    {**VERSION, "cases": []}, cohort={"H001": VARIANT})
        h1 = {r.id: r for r in panel.rows}["H001"]
        self.assertNotIn("ivanka", h1.arms)

    def test_conflicting_replacement_measurements_fail_closed(self):
        a = {"tool": "iva", "identity": "5" * 64, "cases": [variant_case(score=800)]}
        b = {"tool": "iva", "identity": "6" * 64, "cases": [variant_case(score=700, evidence="e")]}
        with self.assertRaisesRegex(ValueError, "ambiguous replacement"):
            panel_from_snapshot(REPORT, {"image_versions": [a, b]}, {**VERSION, "cases": []},
                                cohort={"H001": VARIANT})
        bad = {"tool": "iva", "identity": "5" * 64,
               "cases": [{**variant_case(score=800), "canonical_alias": "H001-" + "0" * 16}]}
        with self.assertRaisesRegex(ValueError, "binding differs"):
            panel_from_snapshot(REPORT, {"image_versions": [bad]}, {**VERSION, "cases": []},
                                cohort={"H001": VARIANT})


if __name__ == "__main__":
    unittest.main()
