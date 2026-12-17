"""Fail-closed rerun of a kept frozen-rival success whose seal lacks the weight table."""
import json
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks import test_p1_sanctioned_rerun_purged as purged
from scripts import core_parallel_campaign as core


class UnsealedRerunTests(unittest.TestCase):
    """Reuse the purged-rerun fixtures with a kept, sealed prior root."""

    def setUp(self):
        self.fx = purged.PurgedRerunTests("test_normal_novelty_is_unchanged")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.fx.first.unlink()  # the fixture's purged grant is not this arm's
        self.kept = self.fx.root/"kept"/"result"
        self.fx.first = self.fx.write_grant("kept", self.kept)
        self.seal = self.kept/self.fx.case/"terminal_evidence.json"
        self.seal.parent.mkdir(parents=True)
        self.write_seal()

    def write_seal(self, *, sealed=True, outputs=None):
        outputs = {"conseq.csv": {"sha256": "1"*64},
                   "conseq_all.csv": {"sha256": "2"*64}} if outputs is None else outputs
        self.seal.write_text(json.dumps({"schema": "ivanka.retention.terminal.v1",
                                         "sealed": sealed,
                                         "metrics": {"outputs": outputs}}))

    def authorization(self, grants=None, **change):
        base = {"schema": retry.UNSEALED_SCHEMA,
                "decision": dict(retry.UNSEALED_DECISION),
                "published_root": {"evidence_root": str(self.kept),
                                   "terminal_evidence_sha256": retry.file_sha256(self.seal)},
                "reason": "rerun of a kept success whose seal lacks nuc.csv"}
        base.update(change)
        return self.fx.authorization(grants, **base)

    def issue(self, doc, **kwargs):
        return self.fx.issue(doc, **kwargs)

    def test_kept_unsealed_success_is_reissued_once(self):
        proof = self.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.UNSEALED_PROOF_SCHEMA)
        self.assertEqual(proof["decision"]["words"], "Rerun the 12")
        self.assertEqual(proof["kept"], {
            "evidence_root": str(self.kept),
            "terminal_evidence_sha256": retry.file_sha256(self.seal)})

    def test_a_rerun_already_taken_stays_refused(self):
        doc = self.authorization()
        self.fx.write_grant("rerun", self.fx.new_root)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.issue(doc)

    def test_seal_that_pins_the_table_refuses(self):
        self.write_seal(outputs={"conseq.csv": {"sha256": "1"*64},
                                 "nuc.csv": {"sha256": "3"*64}})
        with self.assertRaisesRegex(ValueError, "already pins the weight table"):
            self.issue(self.authorization())

    def test_unsealed_or_failed_attempt_refuses(self):
        for kwargs in ({"sealed": False}, {"outputs": {}}):
            with self.subTest(kwargs=kwargs):
                self.write_seal(**kwargs)
                with self.assertRaisesRegex(ValueError, "not a sealed success"):
                    self.issue(self.authorization())

    def test_changed_seal_refuses(self):
        doc = self.authorization()
        self.write_seal(outputs={"conseq.csv": {"sha256": "4"*64}})
        with self.assertRaisesRegex(ValueError, "kept terminal seal differs"):
            self.issue(doc)

    def test_missing_kept_root_refuses(self):
        doc = self.authorization()
        self.seal.unlink()
        self.seal.parent.rmdir()
        self.kept.rmdir()
        with self.assertRaisesRegex(ValueError, "kept evidence root differs"):
            self.issue(doc)

    def test_other_prior_roots_must_still_be_gone(self):
        second = self.fx.write_grant("second", self.fx.root/"other"/"result")
        (self.fx.root/"other"/"result").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.issue(self.authorization([self.fx.first, second]))

    def test_decisions_do_not_cross(self):
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.issue(self.authorization(decision=dict(retry.PURGED_DECISION)))
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.issue(self.fx.authorization())

    def test_published_success_must_match(self):
        self.fx.write_published(tool="velvet")
        with self.assertRaisesRegex(ValueError, "published success differs"):
            self.issue(self.authorization())


if __name__ == "__main__":
    unittest.main()
