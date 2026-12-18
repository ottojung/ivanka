"""Reruns under the 2026-12-18T20:24:32Z decision "Rerun them" for never-measured arms."""
import json
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks import test_p1_sanctioned_rerun_purged as purged
from scripts import core_parallel_campaign as core


class NeverMeasuredRerunTests(unittest.TestCase):
    """A granted arm with no published outcome at all runs once more."""

    def setUp(self):
        self.fx = purged.PurgedRerunTests("test_normal_novelty_is_unchanged")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.ready = self.fx.publication/"ready"
        self.ready.mkdir()
        self.write_ready([])

    def write_ready(self, cases, *, tool="abyss", key="cases"):
        version = {"tool": tool, "identity": self.fx.image, key: cases}
        (self.ready/"readback.json").write_text(json.dumps([version]))

    def authorization(self, grants=None, **change):
        base = {"schema": retry.NEVER_SCHEMA, "decision": dict(retry.NEVER_DECISION),
                "unpublished": {"identity": self.fx.image,
                                "canonical_alias": self.fx.alias,
                                "input_sha256": self.fx.input}}
        base.update(change)
        doc = self.fx.authorization(grants, **base)
        for key in ("published", "published_grant_id"):
            if key not in change:
                doc.pop(key)
        doc["authorization_sha256"] = retry.digest(
            {k: v for k, v in doc.items() if k != "authorization_sha256"})
        return doc

    def test_never_measured_arm_is_reissued_once(self):
        proof = self.fx.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.NEVER_PROOF_SCHEMA)
        self.assertEqual(proof["decision"]["words"], "Rerun them")
        self.assertEqual(proof["unpublished"]["canonical_alias"], self.fx.alias)
        self.assertEqual(proof["interrupted"], [])

    def test_a_rerun_already_taken_stays_refused(self):
        doc = self.authorization()
        self.fx.write_grant("rerun", self.fx.new_root)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.fx.issue(doc)

    def test_every_matching_grant_must_be_pinned(self):
        second = self.fx.write_grant("second", self.fx.root/"gone-2"/"result",
                                     calibration_plan_sha256="9"*64)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.fx.issue(self.authorization())
        proof = self.fx.issue(self.authorization([self.fx.first, second]))
        self.assertEqual(len(proof["prior_grants"]), 2)

    def test_a_published_outcome_refuses(self):
        for key in ("cases", "other_attempts"):
            with self.subTest(key=key):
                self.write_ready([{"canonical_alias": self.fx.alias,
                                   "input_sha256": self.fx.input, "outcome": "failure"}], key=key)
                with self.assertRaisesRegex(ValueError, "already has a published outcome"):
                    self.fx.issue(self.authorization())
        # Another rival's outcome on the same input does not count.
        self.write_ready([{"canonical_alias": self.fx.alias, "input_sha256": self.fx.input}],
                         tool="spades")
        self.fx.issue(self.authorization())

    def test_missing_readbacks_refuse(self):
        (self.ready/"readback.json").unlink()
        self.ready.rmdir()
        with self.assertRaisesRegex(ValueError, "readbacks are missing"):
            self.fx.issue(self.authorization())

    def test_existing_root_must_be_listed_and_outcome_free(self):
        kept = self.fx.root/"gone-1"/"result"
        (kept/self.fx.case).mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.fx.issue(self.authorization())
        proof = self.fx.issue(self.authorization(interrupted_roots=[str(kept)]))
        self.assertEqual(proof["interrupted"], [{"evidence_root": str(kept), "case": self.fx.case}])
        (kept/self.fx.case/"terminal_evidence.json").write_text("{}")
        with self.assertRaisesRegex(ValueError, "holds a terminal outcome"):
            self.fx.issue(self.authorization(interrupted_roots=[str(kept)]))

    def test_shape_and_decision_are_bound(self):
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.fx.issue(self.authorization(decision=dict(retry.CAP_DECISION)))
        with self.assertRaisesRegex(ValueError, "published grant differs"):
            self.fx.issue(self.authorization(published_grant_id=self.fx.first.stem))
        with self.assertRaisesRegex(ValueError, "publication differs"):
            self.fx.issue(self.authorization(unpublished={"identity": "0"*64,
                                                          "canonical_alias": self.fx.alias,
                                                          "input_sha256": self.fx.input}))
        with self.assertRaisesRegex(ValueError, "rival differs"):
            self.fx.issue(self.authorization(rival={"tool": "spades",
                                                    "attestation_sha256": "d"*64}))

    def test_other_kinds_take_no_unpublished_block(self):
        doc = self.fx.authorization(unpublished={"identity": self.fx.image})
        with self.assertRaisesRegex(ValueError, "publication differs"):
            self.fx.issue(doc)


if __name__ == "__main__":
    unittest.main()
