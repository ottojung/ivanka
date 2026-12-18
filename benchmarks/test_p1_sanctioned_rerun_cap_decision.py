"""Reruns under the 2026-12-18 decision "Count caps, rerun rest"."""
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks import test_p1_sanctioned_rerun_failed as failed
from benchmarks import test_p1_sanctioned_rerun_purged as purged


class HarnessFailedRerunTests(unittest.TestCase):
    """A harness-failed arm reruns once more, its earlier roots pinned."""

    def setUp(self):
        self.fx = failed.FailedArmRerunTests("test_gone_root_failure_is_reissued_once")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)

    def authorization(self, **change):
        base = {"schema": retry.HARNESS_SCHEMA, "decision": dict(retry.CAP_DECISION)}
        base.update(change)
        return self.fx.authorization(**base)

    def test_kept_failure_reruns_under_the_new_decision(self):
        kept = self.fx.fx.root/"gone-1"/"result"
        pin = self.fx.write_seal(kept)
        proof = self.fx.issue(self.authorization(kept_roots={str(kept): pin}))
        self.assertEqual(proof["schema"], retry.HARNESS_PROOF_SCHEMA)
        self.assertEqual(proof["decision"]["words"], "Count caps, rerun rest")
        self.assertEqual(proof["published"]["outcome"], "failure")
        self.assertEqual(proof["kept_failures"][0]["error"], "watchdog_failed")

    def test_decisions_do_not_cross(self):
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.fx.issue(self.authorization(decision=dict(retry.FAILED_DECISION)))
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.fx.issue(self.fx.authorization(decision=dict(retry.CAP_DECISION)))

    def test_takes_no_interrupted_roots(self):
        with self.assertRaisesRegex(ValueError, "interrupted evidence root differs"):
            self.fx.issue(self.authorization(interrupted_roots=[]))


class InterruptedRerunTests(unittest.TestCase):
    """A purged-success rerun stopped before any outcome reruns once more."""

    def setUp(self):
        self.fx = purged.PurgedRerunTests("test_normal_novelty_is_unchanged")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.stopped = self.fx.root/"stopped"/"result"
        (self.stopped/self.fx.case/"scratch").mkdir(parents=True)
        self.second = self.fx.write_grant("stopped", self.stopped)

    def authorization(self, **change):
        base = {"schema": retry.INTERRUPTED_SCHEMA, "decision": dict(retry.CAP_DECISION),
                "interrupted_roots": [str(self.stopped)]}
        base.update(change)
        return self.fx.authorization([self.fx.first, self.second], **base)

    def test_stopped_rerun_is_reissued_once(self):
        proof = self.fx.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.INTERRUPTED_PROOF_SCHEMA)
        self.assertEqual(proof["interrupted"],
                         [{"evidence_root": str(self.stopped), "case": self.fx.case}])
        self.assertEqual(proof["published"]["evidence_sha256"], self.fx.evidence)
        self.assertEqual(len(proof["prior_grants"]), 2)

    def test_stopped_root_must_be_listed(self):
        with self.assertRaisesRegex(ValueError, "interrupted evidence root differs"):
            self.fx.issue(self.authorization(interrupted_roots=[]))
        # A gone root is not a stopped one.
        with self.assertRaisesRegex(ValueError, "interrupted evidence root differs"):
            self.fx.issue(self.authorization(
                interrupted_roots=[str(self.fx.root/"gone-1"/"result")]))

    def test_stopped_root_with_an_outcome_refuses(self):
        for name in ("terminal_evidence.json", "terminal_summary.json"):
            with self.subTest(name=name):
                seal = self.stopped/self.fx.case/name
                seal.write_text("{}")
                with self.assertRaisesRegex(ValueError, "holds a terminal outcome"):
                    self.fx.issue(self.authorization())
                seal.unlink()

    def test_unrelated_root_refuses(self):
        other = self.fx.root/"other"/"result"
        other.mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "kept evidence root differs"):
            self.fx.issue(self.authorization(
                interrupted_roots=[str(self.stopped), str(other)]))

    def test_other_kinds_take_no_interrupted_roots(self):
        doc = self.fx.authorization([self.fx.first, self.second],
                                    interrupted_roots=[str(self.stopped)])
        with self.assertRaisesRegex(ValueError, "interrupted evidence root differs"):
            self.fx.issue(doc)


if __name__ == "__main__":
    unittest.main()
