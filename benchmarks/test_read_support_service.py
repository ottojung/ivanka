"""Test scheduling independently of biological evidence."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, MagicMock

from benchmarks.assembler_bench import read_support_service as service
from benchmarks.test_exact_likelihood_service import job


class ServiceTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.stores = {n: m.Cache(self.root / n) for n, (m, _) in service.FAMILIES.items()}
        self.schedulers = {n: service.scheduler.Scheduler(s.root / "scheduler")
                           for n, s in self.stores.items()}
        self.groups = {n: [[job("R001")], [job("H001", cohort="synthetic")]]
                       for n in self.stores}
        self.docs = {n: s.read(10) for n, s in self.schedulers.items()}

    def test_rotation_and_work_conservation(self):
        cursor = 0
        seen = []
        for _ in range(6):
            n, group, cursor = service.choose(self.groups, self.stores, self.docs, cursor, 10)
            seen.append(n)
            self.assertEqual(group[0]["base"]["source"]["alias"], "R001")
        self.assertEqual(seen, list(service.FAMILIES) * 2)
        self.groups["kmer"] = []
        self.assertEqual(service.choose(self.groups, self.stores, self.docs, 0, 10)[0],
                         "continuity")

    def test_missing_stage_cooldown_does_not_starve_other_family(self):
        n = "kmer"
        group = self.groups[n][0]
        service.scheduler.record_completion(group, self.stores[n], self.docs[n], 10,
                                            token_for=service.token_for(n))
        self.schedulers[n].write(self.docs[n])
        self.docs[n] = self.schedulers[n].read(11)
        self.groups[n] = [group]
        self.assertEqual(service.choose(self.groups, self.stores, self.docs, 0, 11)[0],
                         "continuity")
        self.assertIsNone(self.stores[n].get(group[0]["base"], "covered"))
        self.docs[n] = self.schedulers[n].read(3611)
        self.assertEqual(service.choose(self.groups, self.stores, self.docs, 0, 3611)[0], n)

    def test_scope_and_signed_readback(self):
        with patch.object(service.branch_data, "Branch") as branch, \
                patch.object(service.branch_data, "unpack_report", return_value={}):
            branch.return_value.tip.return_value = "a" * 40
            mocks = {n: (MagicMock(), MagicMock()) for n in self.stores}
            with patch.object(service, "FAMILIES", mocks):
                tip, groups = service.signed_groups(self.stores, cohort="real",
                                                    aliases=["R001"], tools=["ivanka"])
                self.assertEqual(tip, "a" * 40)
                self.assertEqual(set(groups), set(mocks))
                for n, (module, worker) in mocks.items():
                    module.validate_report.assert_called_once_with({})
                    worker.jobs.assert_called_once_with({}, self.stores[n], cohort="real",
                                                       aliases=["R001"], tools=["ivanka"])
                mocks["paired"][0].validate_report.side_effect = ValueError("invalid evidence")
                for _, worker in mocks.values():
                    worker.jobs.reset_mock()
                with self.assertRaisesRegex(ValueError, "invalid evidence"):
                    service.signed_groups(self.stores)
                for _, worker in mocks.values():
                    worker.jobs.assert_not_called()

    def test_refresh_retains_all_family_groups_across_snapshot_skew(self):
        import contextlib
        import io
        output = io.StringIO()
        skew = service.branch_data.UnsupportedSnapshot("unsupported snapshot schema")
        with patch.object(service, "signed_groups", side_effect=skew), \
                contextlib.redirect_stdout(output):
            tip, groups, error = service.refresh_groups(self.stores, self.groups)
        self.assertIsNone(tip)
        self.assertIs(groups, self.groups)
        self.assertEqual(set(groups), set(service.FAMILIES))
        self.assertIsInstance(error, service.branch_data.UnsupportedSnapshot)
        self.assertIn("READ_SUPPORT_BACKFILL_SNAPSHOT_UNSUPPORTED", output.getvalue())
        with patch.object(service, "signed_groups", side_effect=ValueError("asset digest mismatch")):
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                service.refresh_groups(self.stores, self.groups)

    def test_choose_is_idle_without_a_refreshed_snapshot(self):
        self.assertIsNone(service.choose({}, self.stores, self.docs, 0, 10))

    def test_paired_revision_selects_matching_token(self):
        from benchmarks.assembler_bench import paired_consistency as paired
        from benchmarks.test_paired_consistency_publication import base
        job = {"base": base()}
        old = service.token_for("paired")(job, "covered")
        new = service.token_for("paired", "v3")(job, "covered")
        self.assertEqual(old, paired.digest(paired.stage_binding(job["base"], "covered")))
        self.assertEqual(new, paired.digest(paired.v3_stage_binding(job["base"], "covered")))
        self.assertNotEqual(old, new)
        with self.assertRaises(ValueError):
            service.token_for("paired", "v4")

    def test_unknown_paired_revision_is_refused(self):
        with self.assertRaises(ValueError):
            service.run({}, None, None, None, None, self.root / "next",
                        paired_revision="v4")

    def test_refuses_overlapping_source_or_likelihood_root(self):
        with self.assertRaisesRegex(ValueError, "overlaps source"):
            service.run({"data": self.root}, self.root, None, None, None,
                        self.root / "child", limit=1)
        bad = self.root / "bad"
        bad.mkdir(mode=0o700)
        (bad / "prior.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "layout"):
            service.run({}, None, None, None, None, bad, limit=1)
