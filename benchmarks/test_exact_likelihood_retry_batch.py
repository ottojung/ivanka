"""The pinned batch executor only writes independently validated isolated retries."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_retry_batch as b
from benchmarks.test_exact_likelihood_publication import base, proof, report

SNAPSHOT = "a" * 40


class BatchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = base(uncovered=False)
        self.pin = e.digest(e.stage_binding(self.base, "covered"))
        self.prior = {**proof(self.base), "status": "budget_exceeded",
                      "charged_cells": e.CELL_BUDGET+1, "value": None}
        self.retry = {**self.prior, "schema": e.RETRY_SCHEMA,
                      "cell_budget": e.RETRY_CELL_BUDGET,
                      "charged_cells": e.CELL_BUDGET+5, "status": "measured",
                      "value": 1.25, "prior_refusal": self.prior}
        self.job = {"base": self.base, "stages": ["covered"],
                    "prior_refusals": {"covered": self.prior}}
        identity = self.base["source"]
        self.row = {k: identity[k] for k in ("alias", "cohort", "tool")}
        self.row.update(stage="covered", binding_sha256=self.pin,
                        prior_charged_cells=self.prior["charged_cells"],
                        retry_charged_cells=self.retry["charged_cells"],
                        status="within_retry_budget")
        self.plan = {"schema": b.SCHEMA, "snapshot_commit": SNAPSHOT,
                     "qualification_claim": False,
                     "retry_cell_budget": e.RETRY_CELL_BUDGET,
                     "rows": [self.row]}
        primary = e.Cache(self.root / "primary")
        primary.put(self.base, "covered", self.prior)
        self.primary = e.Cache(primary.root, readonly=True)
        self.isolated = e.Cache(self.root / "isolated")
        self.report = report(self.base)
        e.apply(self.report, primary)

    def run_batch(self, **kwargs):
        opts = {"max_measured": 1, "max_cells": e.RETRY_CELL_BUDGET,
                "max_refused": 0, **kwargs}
        return b.run(self.report, None, self.primary, self.isolated,
                     self.plan, SNAPSHOT, **opts)

    def test_explicit_bounds_order_and_duplicate_rejection(self):
        refused = {**self.row, "binding_sha256": "b"*64,
                   "retry_charged_cells": e.RETRY_CELL_BUDGET+1,
                   "status": "retry_budget_exceeded"}
        expensive = {**self.row, "binding_sha256": "c"*64,
                     "retry_charged_cells": self.row["retry_charged_cells"]+1}
        plan = {**self.plan, "rows": [expensive, refused, self.row]}
        chosen, cells = b.select(plan, SNAPSHOT, max_measured=1,
                                 max_cells=e.RETRY_CELL_BUDGET, max_refused=1)
        self.assertEqual(list(chosen), ["b"*64, self.pin])
        self.assertEqual(cells, self.row["retry_charged_cells"])
        self.assertEqual(b.select(plan, SNAPSHOT, max_measured=1,
                                  max_cells=1, max_refused=0), ({}, 0))
        for bad in ({**plan, "snapshot_commit": "z"},
                    {**plan, "rows": [self.row, self.row]},
                    {**plan, "rows": [{**refused, "retry_charged_cells": 1}]}):
            with self.assertRaises(ValueError):
                b.select(bad, SNAPSHOT, max_measured=1, max_cells=1, max_refused=1)

    def test_execute_and_resume_preserve_primary(self):
        before = self.primary.path(self.pin).read_bytes()
        with patch.object(b.worker, "jobs", return_value=[[self.job]]), \
                patch.object(b.planner, "group_plan", return_value=[self.row]), \
                patch.object(b.worker, "measure_once",
                             return_value=[{"covered": self.retry}]) as measure:
            first = self.run_batch()
            second = self.run_batch()
        self.assertEqual(measure.call_count, 2)
        self.assertTrue(measure.call_args_list[0].kwargs["grouped"])
        self.assertFalse(first["rows"][0]["reused"])
        self.assertTrue(second["rows"][0]["reused"])
        self.assertEqual(first["rows"][0]["proof_sha256"], second["rows"][0]["proof_sha256"])
        self.assertEqual(self.primary.path(self.pin).read_bytes(), before)
        self.assertEqual(self.primary.get(self.base, "covered"), self.prior)
        self.assertEqual(self.isolated.get(self.base, "covered"), self.retry)

    def test_drift_and_disagreement_fail_closed(self):
        with patch.object(b.worker, "jobs", return_value=[[self.job]]), \
                patch.object(b.planner, "group_plan",
                             return_value=[{**self.row, "retry_charged_cells": 0}]), \
                patch.object(b.worker, "measure_once") as measure:
            with self.assertRaisesRegex(ValueError, "plan changed"):
                self.run_batch()
            measure.assert_not_called()
        self.assertIsNone(self.isolated.get(self.base, "covered"))
        with patch.object(b.worker, "jobs", return_value=[[self.job]]), \
                patch.object(b.planner, "group_plan", return_value=[self.row]), \
                patch.object(b.worker, "measure_once", side_effect=[
                    [{"covered": self.retry}], [{"covered": {**self.retry, "value": 2.}}]]):
            with self.assertRaisesRegex(ValueError, "recomputation differs"):
                self.run_batch()
        self.assertEqual(self.isolated.get(self.base, "covered"), self.prior)

    def test_wrong_retry_charge_and_stale_primary_never_append(self):
        wrong = {**self.retry, "charged_cells": self.retry["charged_cells"]+1}
        with patch.object(b.worker, "jobs", return_value=[[self.job]]), \
                patch.object(b.planner, "group_plan", return_value=[self.row]), \
                patch.object(b.worker, "measure_once", return_value=[{"covered": wrong}]):
            with self.assertRaisesRegex(ValueError, "differs from selected"):
                self.run_batch()
        self.assertFalse(self.isolated.path(self.pin, retry=True).exists())
        with patch.object(b.worker, "jobs", return_value=[]):
            with self.assertRaisesRegex(ValueError, "no longer matches"):
                self.run_batch()

    def test_primary_must_be_readonly_and_distinct(self):
        with self.assertRaisesRegex(ValueError, "distinct and nonnested"):
            b.run(self.report, None, self.primary, e.Cache(self.primary.root),
                  self.plan, SNAPSHOT, max_measured=1, max_cells=1, max_refused=0)
