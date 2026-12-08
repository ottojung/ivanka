"""Work-only planning checks the old refusal and the exact retry bound."""
from contextlib import nullcontext
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.assembler_bench import exact_likelihood as e
from benchmarks.assembler_bench import exact_likelihood_retry_plan as p
from benchmarks.test_exact_likelihood_publication import base, proof, report


class RetryPlanTests(unittest.TestCase):
    def setUp(self):
        self.b = base(uncovered=False)
        self.sequences = ["ACGT" * 250]
        self.pairs = [(("ACGT" * 25, "I" * 100), ("TGCA" * 25, "I" * 100))] * 2
        _, lengths = p.budget.pair_lengths(self.pairs, p.worker.CFG)
        _, self.charge, refused = p.budget.plan(self.sequences, lengths, p.worker.CFG, 1)
        self.assertTrue(refused)
        self.enterContext(patch.object(e, "CELL_BUDGET", 1))
        self.enterContext(patch.object(e, "RETRY_CELL_BUDGET", self.charge * 2))
        self.prior = {**proof(self.b), "cell_budget": 1, "charged_cells": self.charge,
                      "status": "budget_exceeded", "value": None}
        self.job = {"base": self.b, "stages": ["covered"],
                    "prior_refusals": {"covered": self.prior}}

    def auth(self, sources, group):
        return nullcontext((self.pairs, [(None, {"covered": self.sequences}) for _ in group]))

    def test_work_planning_without_likelihood(self):
        with patch.object(p.worker, "authenticated_group", self.auth), \
                patch.object(p.budget, "evaluate_many", side_effect=AssertionError("computed")):
            row, = p.group_plan(None, [self.job])
            self.assertEqual(row["status"], "within_retry_budget")
            self.assertEqual(row["retry_charged_cells"], self.charge * 2)
            self.assertEqual(row["prior_charged_cells"], self.charge)
            self.assertNotIn("value", row)
            with patch.object(e, "RETRY_CELL_BUDGET", self.charge * 2 - 1):
                row, = p.group_plan(None, [self.job])
                self.assertEqual(row["status"], "retry_budget_exceeded")
                self.assertEqual(row["retry_charged_cells"], self.charge * 2)

    def test_prior_and_arithmetic_disagreement_rejected(self):
        wrong = deepcopy(self.job)
        wrong["prior_refusals"]["covered"]["charged_cells"] += 1
        with patch.object(p.worker, "authenticated_group", self.auth):
            with self.assertRaisesRegex(ValueError, "original budget refusal work changed"):
                p.group_plan(None, [wrong])
            with patch.object(p.budget, "plan", side_effect=[(1, 5, True), (1, 6, True)]):
                with self.assertRaisesRegex(ValueError, "routes disagree"):
                    p.group_plan(None, [self.job])

    def test_readonly_plan_preserves_prior_and_requires_signed_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = e.Cache(Path(tmp) / "cache")
            store.put(self.b, "covered", self.prior)
            r = report(self.b)
            e.apply(r, store)
            before = {f.name: f.read_bytes() for f in store.root.glob("*.json")}
            with patch.object(p.worker, "jobs", return_value=[[self.job]]), \
                    patch.object(p.worker, "authenticated_group", self.auth):
                result = p.plan(r, None, e.Cache(store.root, readonly=True), limit=1)
                self.assertEqual(result["groups_examined"], 1)
                self.assertEqual(result["rows"][0]["status"], "within_retry_budget")
                self.assertFalse(result["qualification_claim"])
                mismatch = deepcopy(self.job)
                mismatch["prior_refusals"]["covered"]["charged_cells"] += 1
                with patch.object(p.worker, "jobs", return_value=[[mismatch]]):
                    with self.assertRaisesRegex(ValueError, "signed primary differs"):
                        p.plan(r, None, store, limit=1)
            self.assertEqual(before, {f.name: f.read_bytes() for f in store.root.glob("*.json")})
            self.assertEqual(list(store.upgrades.iterdir()), [])
