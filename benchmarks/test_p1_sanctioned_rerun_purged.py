"""Fail-closed rerun of a published frozen-rival success whose evidence was purged."""
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from scripts import core_parallel_campaign as core


class PurgedRerunTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.case = "amplicon_hotspots-s006-bg180"
        self.image, self.commit, self.plan = "b"*64, "a"*40, "c"*64
        self.rival = {"tool": "abyss", "attestation_sha256": "d"*64}
        self.now = time.time()
        self.grants = self.root/"parallel-grants"
        self.grants.mkdir()
        self.publication = self.root/"publication"
        (self.publication/"raw-multitruth").mkdir(parents=True)
        self.new_root = self.root/"rerun"/"result"
        self.evidence = "e"*64
        self.alias, self.input = "H023-c47fffaa9c83af1b", "f"*64
        self.write_published()
        self.first = self.write_grant("first", self.root/"gone-1"/"result")

    # -- fixtures ------------------------------------------------------------
    def write_grant(self, slot, root, **change):
        record = {
            "schema": "ivanka.p1.operator-slot.v1", "slot": slot,
            "expires_utc": self.now-3600, "source_commit": self.commit,
            "image": self.image,
            "cases_sha256": hashlib.sha256(
                json.dumps([self.case], sort_keys=True).encode()).hexdigest(),
            "evidence_root": str(root), "calibration_rival": dict(self.rival),
            "calibration_plan_sha256": self.plan,
        }
        record.update(change)
        path = self.grants/(hashlib.sha256(slot.encode()).hexdigest()+".json")
        path.write_text(json.dumps(record))
        return path

    def write_published(self, **change):
        record = {"alias": self.alias, "evidence_sha256": self.evidence,
                  "identity": self.image, "input_sha256": self.input,
                  "tool": self.rival["tool"], "score": 422.7,
                  "per_truth": {"truth_0": {"score": 408}}}
        record.update(change)
        (self.publication/"raw-multitruth"/(self.evidence+".json")).write_text(
            json.dumps(record))

    def pinned(self, path):
        record = json.loads(path.read_text())
        return {"id": path.stem, "sha256": retry.file_sha256(path),
                "evidence_root": record["evidence_root"]}

    def authorization(self, grants=None, **change):
        grants = grants or [self.first]
        doc = {
            "schema": retry.PURGED_SCHEMA, "case": self.case,
            "rival": dict(self.rival), "decision": dict(retry.PURGED_DECISION),
            "prior_grants": [self.pinned(p) for p in grants],
            "published_grant_id": grants[0].stem,
            "published": {"identity": self.image, "canonical_alias": self.alias,
                          "input_sha256": self.input,
                          "evidence_sha256": self.evidence, "outcome": "success"},
            "expires_utc": self.now+3600, "authorized_by": "operator-test",
            "reason": "rerun of a published success purged on 2026-12-14",
        }
        doc.update(change)
        doc["authorization_sha256"] = retry.digest(
            {k: v for k, v in doc.items() if k != "authorization_sha256"})
        return doc

    def bindings(self, **change):
        result = {"cases_sha256": hashlib.sha256(
                      json.dumps([self.case], sort_keys=True).encode()).hexdigest(),
                  "calibration_rival": dict(self.rival), "image": self.image,
                  "source_commit": self.commit,
                  "calibration_plan_sha256": self.plan,
                  "evidence_root": str(self.new_root)}
        result.update(change)
        return result

    def sanctioned(self, doc, *, pin=None):
        path = self.root/"authorization.json"
        path.write_text(json.dumps(doc, sort_keys=True)+"\n")
        return retry.SanctionedRetry(path, pin or retry.file_sha256(path),
                                     case=self.case, now=lambda: self.now,
                                     publication=self.publication)

    def issue(self, doc, *, bindings=None, pin=None):
        return core.require_new_frozen_rival(
            self.grants, bindings or self.bindings(),
            sanctioned_retry=self.sanctioned(doc, pin=pin))

    # -- positive paths ------------------------------------------------------
    def test_single_purged_grant_is_reissued_once(self):
        proof = self.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.PURGED_PROOF_SCHEMA)
        self.assertEqual(proof["prior_grants"],
                         [{"id": self.first.stem,
                           "sha256": retry.file_sha256(self.first)}])
        self.assertEqual(proof["published"]["evidence_sha256"], self.evidence)
        self.assertEqual(proof["decision"]["words"], "Rerun them")

    def test_every_matching_grant_must_be_pinned(self):
        second = self.write_grant("second", self.root/"gone-2"/"result")
        with self.assertRaises(core.PriorCalibrationGrant):
            self.issue(self.authorization())
        proof = self.issue(self.authorization([self.first, second]))
        self.assertEqual(len(proof["prior_grants"]), 2)

    def test_a_rerun_already_taken_stays_refused(self):
        doc = self.authorization()
        self.write_grant("rerun", self.new_root)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.issue(doc)

    def test_normal_novelty_is_unchanged(self):
        with self.assertRaises(core.PriorCalibrationGrant):
            core.require_new_frozen_rival(self.grants, self.bindings())

    # -- fail-closed paths ---------------------------------------------------
    def test_existing_prior_root_refuses(self):
        (self.root/"gone-1"/"result").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.issue(self.authorization())

    def test_prior_root_symlink_refuses(self):
        (self.root/"gone-1").mkdir()
        (self.root/"gone-1"/"result").symlink_to(self.root/"nowhere")
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.issue(self.authorization())

    def test_decision_author_expiry_and_case_are_binding(self):
        for change, message in (
                ({"decision": {**retry.PURGED_DECISION, "words": "yes"}}, "founder decision"),
                ({"authorized_by": " "}, "explicit author"),
                ({"expires_utc": self.now-1}, "expired"),
                ({"case": "other-s001"}, "case differs"),
                ({"rival": {"tool": "spades"}}, "rival differs"),
                ({"published_grant_id": "0"*64}, "published grant"),
                ({"prior_grants": []}, "malformed")):
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, message):
                    self.issue(self.authorization(**change))

    def test_new_grant_binding_must_match_published_grant(self):
        for change in ({"calibration_plan_sha256": "9"*64},
                       {"source_commit": "9"*40}):
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "published grant binding"):
                    self.issue(self.authorization(), bindings=self.bindings(**change))

    def test_fresh_root_is_required(self):
        with self.assertRaisesRegex(ValueError, "fresh evidence root"):
            self.issue(self.authorization(), bindings=self.bindings(
                evidence_root=str(self.root/"gone-1"/"result")))

    def test_published_success_must_still_exist_and_match(self):
        for change in ({"alias": "H024-0000000000000000"}, {"tool": "velvet"},
                       {"identity": "9"*64}, {"input_sha256": "9"*64},
                       {"score": None}, {"per_truth": {}},
                       {"evidence_sha256": "9"*64}):
            with self.subTest(change=change):
                self.write_published(**change)
                with self.assertRaisesRegex(ValueError, "published success differs"):
                    self.issue(self.authorization())
        (self.publication/"raw-multitruth"/(self.evidence+".json")).unlink()
        with self.assertRaisesRegex(ValueError, "published evidence is missing"):
            self.issue(self.authorization())

    def test_authorization_pin_and_digest(self):
        with self.assertRaisesRegex(ValueError, "pin differs"):
            self.issue(self.authorization(), pin="0"*64)
        doc = self.authorization()
        doc["reason"] = "edited"
        with self.assertRaisesRegex(ValueError, "digest differs"):
            self.issue(doc)

    def test_kinds_do_not_cross(self):
        doc = self.authorization()
        sanctioned = self.sanctioned(doc)
        record = json.loads(self.first.read_text())
        match = (self.first.stem, retry.file_sha256(self.first), record)
        with self.assertRaisesRegex(ValueError, "kind differs"):
            sanctioned.verify(match, self.bindings())


if __name__ == "__main__":
    unittest.main()
