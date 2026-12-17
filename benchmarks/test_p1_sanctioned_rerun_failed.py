"""Fail-closed rerun of a frozen-rival arm whose published outcome is a failure."""
import json
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks import test_p1_sanctioned_rerun_purged as purged
from scripts import core_parallel_campaign as core


class FailedArmRerunTests(unittest.TestCase):
    """Reuse the purged-rerun fixtures with a published failure."""

    def setUp(self):
        self.fx = purged.PurgedRerunTests("test_normal_novelty_is_unchanged")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.ready = self.fx.publication/"ready"
        self.ready.mkdir()
        self.write_ready()

    def write_ready(self, **change):
        item = {"canonical_alias": self.fx.alias, "cohort": "synthetic",
                "input_sha256": self.fx.input, "input_variant": self.fx.input,
                "evidence_sha256": self.fx.evidence, "outcome": "failure"}
        item.update(change)
        versions = [{"tool": "ivanka", "identity": "9"*64, "cases": []},
                    {"tool": self.fx.rival["tool"], "identity": self.fx.image,
                     "cases": [item]}]
        (self.ready/("1"*64+".json")).write_text(json.dumps(versions))

    def write_seal(self, root, *, sealed=True, failure=None):
        seal = root/self.fx.case/"terminal_evidence.json"
        seal.parent.mkdir(parents=True, exist_ok=True)
        failure = {"error": "watchdog_failed", "exit_code": None} if failure is None else failure
        seal.write_text(json.dumps({"sealed": sealed, "failure": failure}))
        return retry.file_sha256(seal)

    def authorization(self, grants=None, **change):
        base = {"schema": retry.FAILED_SCHEMA,
                "decision": dict(retry.FAILED_DECISION),
                "published": {"identity": self.fx.image, "canonical_alias": self.fx.alias,
                              "input_sha256": self.fx.input,
                              "evidence_sha256": self.fx.evidence, "outcome": "failure"},
                "reason": "rerun of a published failure of the measuring harness"}
        base.update(change)
        return self.fx.authorization(grants, **base)

    def issue(self, doc, **kwargs):
        return self.fx.issue(doc, **kwargs)

    def test_gone_root_failure_is_reissued_once(self):
        proof = self.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.FAILED_PROOF_SCHEMA)
        self.assertEqual(proof["decision"]["words"], "Rerun them")
        self.assertEqual(proof["published"]["outcome"], "failure")
        self.assertEqual(proof["kept_failures"], [])

    def test_kept_root_needs_its_pinned_sealed_failure(self):
        kept = self.fx.root/"gone-1"/"result"
        pin = self.write_seal(kept)
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.issue(self.authorization())
        proof = self.issue(self.authorization(kept_roots={str(kept): pin}))
        self.assertEqual(proof["kept_failures"], [{
            "evidence_root": str(kept), "terminal_evidence_sha256": pin,
            "error": "watchdog_failed"}])

    def test_kept_root_seal_drift_refuses(self):
        kept = self.fx.root/"gone-1"/"result"
        pin = self.write_seal(kept)
        doc = self.authorization(kept_roots={str(kept): pin})
        self.write_seal(kept, failure={"error": "identity_lost"})
        with self.assertRaisesRegex(ValueError, "kept terminal seal differs"):
            self.issue(doc)

    def test_kept_success_or_unsealed_attempt_refuses(self):
        kept = self.fx.root/"gone-1"/"result"
        for kwargs in ({"sealed": False}, {"failure": {}}):
            with self.subTest(kwargs=kwargs):
                pin = self.write_seal(kept, **kwargs)
                with self.assertRaisesRegex(ValueError, "not a sealed failure"):
                    self.issue(self.authorization(kept_roots={str(kept): pin}))

    def test_kept_root_must_be_a_prior_root(self):
        other = self.fx.root/"other"/"result"
        pin = self.write_seal(other)
        with self.assertRaisesRegex(ValueError, "kept evidence root differs"):
            self.issue(self.authorization(kept_roots={str(other): pin}))

    def test_other_kinds_take_no_kept_roots(self):
        with self.assertRaisesRegex(ValueError, "kept evidence root differs"):
            self.issue(self.fx.authorization(kept_roots={}))

    def test_a_rerun_already_taken_stays_refused(self):
        doc = self.authorization()
        self.fx.write_grant("rerun", self.fx.new_root)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.issue(doc)

    def test_published_failure_must_match(self):
        for change in ({"outcome": "success"}, {"evidence_sha256": "8"*64},
                       {"input_sha256": "7"*64}, {"canonical_alias": "H024"}):
            with self.subTest(change=change):
                self.write_ready(**change)
                with self.assertRaisesRegex(ValueError, "published failure differs"):
                    self.issue(self.authorization())
        self.write_ready()
        with self.assertRaisesRegex(ValueError, "publication differs"):
            self.issue(self.authorization(published={
                "identity": self.fx.image, "canonical_alias": self.fx.alias,
                "input_sha256": self.fx.input, "evidence_sha256": self.fx.evidence,
                "outcome": "success"}))

    def test_published_failure_of_another_rival_refuses(self):
        versions = json.loads((self.ready/("1"*64+".json")).read_text())
        versions[1]["tool"] = "velvet"
        (self.ready/("1"*64+".json")).write_text(json.dumps(versions))
        with self.assertRaisesRegex(ValueError, "published failure differs"):
            self.issue(self.authorization())

    def test_decisions_do_not_cross(self):
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.issue(self.authorization(decision=dict(retry.PURGED_DECISION)))
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.issue(self.authorization(decision=dict(retry.UNSEALED_DECISION)))


if __name__ == "__main__":
    unittest.main()
