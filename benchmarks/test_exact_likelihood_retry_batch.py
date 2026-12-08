"""The pinned batch executor only writes independently validated isolated retries."""
import hashlib
import json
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

    def test_refused_limit_is_independent_of_measured_cell_limit(self):
        rows = [{**self.row, "binding_sha256": c*64,
                 "retry_charged_cells": e.RETRY_CELL_BUDGET+n,
                 "status": "retry_budget_exceeded"}
                for c, n in (("d", 3), ("c", 1), ("b", 1))]
        plan = {**self.plan, "rows": rows + [self.row]}
        chosen, cells = b.select(plan, SNAPSHOT, max_measured=0,
                                 max_cells=0, max_refused=2)
        self.assertEqual(list(chosen), ["b"*64, "c"*64])
        self.assertEqual(cells, 0)
        chosen, cells = b.select(plan, SNAPSHOT, max_measured=1,
                                 max_cells=e.RETRY_CELL_BUDGET, max_refused=0)
        self.assertEqual(list(chosen), [self.pin])
        self.assertEqual(cells, self.row["retry_charged_cells"])

    def test_cli_rejects_wrong_plan_pin_and_overlapping_paths_before_writes(self):
        plan = self.root / "plan.json"
        raw = json.dumps(self.plan).encode()
        plan.write_bytes(raw)
        pin = hashlib.sha256(raw).hexdigest()
        sources = self.root / "sources"
        sources.mkdir()
        repo = self.root / "signed-repo"
        repo.mkdir()
        argv = ["retry-batch"]
        for name in ("real-root", "real-data", "real-runner", "synthetic-root",
                     "synthetic-data", "synthetic-runner", "images", "attestation",
                     "physical-witness", "physical-attestation", "px-root"):
            argv.extend(["--" + name, str(sources)])
        argv.extend(["--primary-cache", str(self.primary.root),
                     "--snapshot-repository", str(repo), "--snapshot", SNAPSHOT,
                     "--plan", str(plan), "--max-measured", "1",
                     "--max-cells", "100", "--max-refused", "1"])
        target = self.root / "new-isolated"
        before = self.primary.path(self.pin).read_bytes()
        with patch.object(b.branch_data, "read_local_commit") as read, \
                patch.object(b, "run") as execute:
            for dest, digest, error in (
                    (target, "0"*64, "plan digest differs"),
                    (self.primary.root, pin, "overlaps source evidence"),
                    (self.primary.root / "child", pin, "overlaps source evidence"),
                    (sources / "child", pin, "overlaps source evidence"),
                    (repo / "child", pin, "overlaps source evidence"),
                    (self.root, pin, "overlaps source evidence")):
                with self.subTest(dest=dest, digest=digest), \
                        patch("sys.argv", argv + ["--isolated-cache", str(dest),
                                                 "--plan-sha256", digest]), \
                        self.assertRaisesRegex(ValueError, error):
                    b.main()
            read.assert_not_called()
            execute.assert_not_called()
        self.assertFalse(target.exists())
        self.assertFalse((self.primary.root / "child").exists())
        self.assertFalse((sources / "child").exists())
        self.assertFalse((repo / "child").exists())
        self.assertEqual(self.primary.path(self.pin).read_bytes(), before)
