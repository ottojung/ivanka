"""Over-budget rival likelihood is resolved only for signed retry refusals."""
import copy
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as exact
from benchmarks import work_likelihood_budget_resolution as lb
from benchmarks.work_retained_rival_refresh import revalidate_records


def refusal(binding="a"*64, retry=80_000_000_001, prior=20_000_000_001):
    return {"schema": exact.RETRY_SCHEMA, "status": "budget_exceeded", "value": None,
            "binding_sha256": binding, "cell_budget": exact.RETRY_CELL_BUDGET,
            "charged_cells": retry,
            "prior_refusal": {"schema": exact.SCHEMA, "status": "budget_exceeded",
                              "value": None, "cell_budget": exact.CELL_BUDGET,
                              "charged_cells": prior, "binding_sha256": binding}}


def public(proof=None, tool="megahit", published=None, cohort="real"):
    row = {"alias": "R001", exact.KEY: {tool: {"uncovered": proof or refusal()}},
           "diagnostics": {tool: {} if published is None else {lb.PUBLISHED: published}}}
    other = {"alias": "R002", exact.KEY: {"spades": {"uncovered": refusal("b"*64)}},
             "diagnostics": {"spades": {}}}
    return {"runs": [{"cohort": cohort, "tools": [tool, "spades"], "samples": [row, other]}]}


class LikelihoodBudgetResolution(unittest.TestCase):
    def setUp(self):
        patches = [patch.object(exact, "base_proof", lambda row, tool: {"tool": tool}),
                   patch.object(exact, "validate", lambda proof, base, stage: None)]
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_reviewed_roster_becomes_one_batch(self):
        pub = public()
        report = lb.audit(pub, "s"*40, [("R001", "megahit"), ("R002", "spades")])
        self.assertEqual(report["decision"]["words"], "Mark unavailable")
        records = lb.records(pub, report, "/abs/report.json")
        self.assertEqual(records, [{
            "kind": "resolution_batch", "metric": "likelihood", "reason": "not_applicable",
            "evidence": "/abs/report.json",
            "members": [{"sample": "R001", "tool": "megahit"},
                        {"sample": "R002", "tool": "spades"}]}])

    def test_roster_may_cover_only_part_of_the_refusals(self):
        pub = public()
        report = lb.audit(pub, "s"*40, [("R002", "spades")])
        self.assertEqual(lb.records(pub, report, "/r")[0]["members"],
                         [{"sample": "R002", "tool": "spades"}])

    def test_measured_retry_is_not_unavailable(self):
        measured = {**refusal(), "status": "measured", "value": 1.0,
                    "charged_cells": 30_000_000_000}
        with self.assertRaises(ValueError):
            lb.audit(public(measured), "s"*40, [("R001", "megahit")])
        report = lb.audit(public(), "s"*40, [("R001", "megahit")])
        with self.assertRaises(ValueError):
            lb.records(public(measured), report, "/r")

    def test_primary_refusal_alone_is_not_enough(self):
        primary = refusal()["prior_refusal"]
        with self.assertRaises(ValueError):
            lb.audit(public(primary), "s"*40, [("R001", "megahit")])

    def test_published_value_is_refused(self):
        with self.assertRaises(ValueError):
            lb.audit(public(published=1.5), "s"*40, [("R001", "megahit")])

    def test_candidate_is_never_a_member(self):
        with self.assertRaises(ValueError):
            lb.audit(public(tool="ivanka"), "s"*40, [("R001", "ivanka")])

    def test_changed_binding_or_decision_is_refused(self):
        report = lb.audit(public(), "s"*40, [("R001", "megahit")])
        with self.assertRaises(ValueError):
            lb.records(public(refusal("c"*64)), report, "/r")
        changed = copy.deepcopy(report)
        changed["decision"]["words"] = "Raise the limit"
        with self.assertRaises(ValueError):
            lb.records(public(), changed, "/r")
        changed = copy.deepcopy(report)
        changed["retry_cell_budget"] = 400_000_000_000
        with self.assertRaises(ValueError):
            lb.records(public(), changed, "/r")

    def test_archive_runs_are_ignored(self):
        pub = public()
        pub["runs"][0]["archive"] = True
        with self.assertRaises(ValueError):
            lb.audit(pub, "s"*40, [("R001", "megahit")])

    def test_retained_refresh_revalidates_the_batch(self):
        pub = public()
        report = lb.audit(pub, "s"*40, [("R001", "megahit")])
        record = lb.records(pub, report, "/abs/report.json")[0]
        counts = revalidate_records(pub, [record], aligner_sha="x", aligner_version="y",
                                    reader=lambda ref: report)
        self.assertEqual(counts, {"likelihood": 1})
        stale = {**record, "members": record["members"] + [{"sample": "R002", "tool": "spades"}]}
        with self.assertRaises(ValueError):
            revalidate_records(pub, [stale], aligner_sha="x", aligner_version="y",
                               reader=lambda ref: report)


if __name__ == "__main__":
    unittest.main()
