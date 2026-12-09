"""Fail-closed verification of one sanctioned frozen-rival grant retry."""
import hashlib
import json
from pathlib import Path
import tempfile
import time
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks.fail_closed_guard.teardown import valid_proof


class SanctionedRetryTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.case = "hcv_hiv_15pct-s014-bg180"
        self.image, self.commit, self.plan = "b"*64, "a"*40, "c"*64
        self.rival = {"tool": "megahit", "attestation_sha256": "d"*64}
        self.cid = "e"*64
        self.now = time.time()
        self.prior_root = self.root/"prior"/"result"
        self.new_root = self.root/"retry"/"result"
        self.new_root.mkdir(parents=True)
        self.row = {
            "case_id": self.case, "candidate_image": self.image,
            "candidate_source_commit": self.commit,
            "calibration": {"plan_sha256": self.plan, "frozen_rival": dict(self.rival)},
            "guard": {"status": "fail_closed", "lease": None, "teardown": None},
            "result": {"status": "failed", "error": "watchdog_failed",
                       "guard_error": "watchdog_failed", "score": None,
                       "exit_code": None, "returncode": None,
                       "per_truth": {}, "argv": []},
        }
        self.write_attempt(self.row)
        self.grant_path = self.write_grant("prior-slot")

    # -- exact record fixtures ------------------------------------------------
    def write_attempt(self, row, *, root=None):
        root = root or self.prior_root
        root.mkdir(parents=True)
        (root/"prepared_manifest.json").write_text("{}\n")
        (root/"results.jsonl").write_text(json.dumps(row)+"\n")
        folder = root/self.case
        folder.mkdir()
        (folder/"case.json").write_text(json.dumps(row, indent=1)+"\n")

    def write_grant(self, slot, *, rival=None, case=None, image=None,
                    commit=None, plan=None, evidence_root=None):
        folder = self.root/"parallel-grants"
        folder.mkdir(exist_ok=True)
        record = {
            "schema": "ivanka.p1.operator-slot.v1", "slot": slot,
            "expires_utc": self.now+7200, "source_commit": commit or self.commit,
            "image": image or self.image,
            "cases_sha256": hashlib.sha256(
                json.dumps([case or self.case], sort_keys=True).encode()).hexdigest(),
            "owner": "owner", "evidence_root": str(evidence_root or self.prior_root),
            "parallel_contract": {},
            "calibration_plan_sha256": plan or self.plan,
            "calibration_rival": dict(rival or self.rival),
        }
        path = folder/(hashlib.sha256(slot.encode()).hexdigest()+".json")
        path.write_text(json.dumps(record, sort_keys=True)+"\n")
        return path

    def bindings(self, **change):
        result = {
            "cases_sha256": hashlib.sha256(
                json.dumps([self.case], sort_keys=True).encode()).hexdigest(),
            "image": self.image, "source_commit": self.commit,
            "calibration_plan_sha256": self.plan,
            "calibration_rival": dict(self.rival),
            "evidence_root": str(self.new_root),
        }
        result.update(change)
        return result

    def no_spawn(self, case, row, root):
        return {"case": case, "reason": "watchdog_failed_prelaunch",
                "case_sha256": retry.file_sha256(Path(root)/case/"case.json"),
                "batch": str(Path(root).resolve())}

    def authorization(self, grant_path=None, *, teardown=None, **change):
        grant_path = grant_path or self.grant_path
        case_pin = retry.file_sha256(self.prior_root/self.case/"case.json")
        proof = teardown or {
            "method": "verified_prelaunch_no_spawn",
            "reason": "watchdog_failed_prelaunch",
            "case_sha256": case_pin, "evidence_root": str(self.prior_root)}
        doc = {
            "schema": retry.SCHEMA, "prior_grant_id": grant_path.stem,
            "prior_grant_sha256": retry.file_sha256(grant_path),
            "case": self.case, "rival": dict(self.rival),
            "prior_evidence_root": str(self.prior_root),
            "prior_attempt_sha256": {
                "results_jsonl": retry.file_sha256(self.prior_root/"results.jsonl"),
                "prepared_manifest": retry.file_sha256(self.prior_root/"prepared_manifest.json"),
                "case": case_pin},
            "scratch_teardown": proof,
            "expires_utc": self.now+3600,
            "authorized_by": "operator-test",
            "reason": "one-time retry after an infrastructure interruption",
        }
        doc.update(change)
        doc["authorization_sha256"] = retry.digest(
            {key: value for key, value in doc.items() if key != "authorization_sha256"})
        return doc

    def run_verify(self, doc, *, pin=None, bindings=None, no_spawn="default",
                   inspect_absent=None):
        path = self.root/"authorization.json"
        path.write_text(json.dumps(doc, sort_keys=True)+"\n")
        pin = pin or retry.file_sha256(path)
        grant = json.loads(self.grant_path.read_text())
        match = (self.grant_path.stem, retry.file_sha256(self.grant_path), grant)
        authorization = retry.SanctionedRetry(
            path, pin, case=self.case,
            no_spawn=self.no_spawn if no_spawn == "default" else no_spawn,
            inspect_absent=inspect_absent, now=lambda: self.now)
        return authorization.verify(match, bindings or self.bindings())

    # -- positive paths ------------------------------------------------------
    def test_verified_no_spawn_authorization(self):
        proof = self.run_verify(self.authorization())
        self.assertEqual(proof["schema"], retry.PROOF_SCHEMA)
        self.assertEqual(proof["case"], self.case)
        self.assertEqual(proof["rival"], "megahit")
        self.assertEqual(proof["teardown"],
                         {"method": "verified_prelaunch_no_spawn",
                          "reason": "watchdog_failed_prelaunch"})

    def test_exact_cid_absence_authorization(self):
        teardown = {"cid": self.cid, "container_removed": True,
                    "fresh_absence_check": True}
        self.assertTrue(valid_proof(teardown, self.cid))
        self.row["guard"].update(lease="lease-1", teardown=teardown)
        # Rewrite the single attempt in place with the teardown-bearing row.
        (self.prior_root/"results.jsonl").write_text(json.dumps(self.row)+"\n")
        (self.prior_root/self.case/"case.json").write_text(json.dumps(self.row, indent=1))
        doc = self.authorization(teardown={"method": "exact_cid_absence",
                                          "cid": self.cid, "proof": teardown})
        seen = []
        proof = self.run_verify(doc, inspect_absent=lambda cid: seen.append(cid) or True)
        self.assertEqual(seen, [self.cid])
        self.assertEqual(proof["teardown"], {"method": "exact_cid_absence", "cid": self.cid})

    # -- authorization file integrity ----------------------------------------
    def test_authorization_pin_and_self_digest_fail_closed(self):
        doc = self.authorization()
        with self.assertRaisesRegex(ValueError, "pin differs"):
            self.run_verify(doc, pin="0"*64)
        doc["authorized_by"] = "rewritten"
        with self.assertRaisesRegex(ValueError, "digest differs"):
            self.run_verify(doc)
        doc = self.authorization()
        doc["schema"] = "ivanka.p1.unknown.v1"
        with self.assertRaisesRegex(ValueError, "unknown"):
            self.run_verify(doc)

    def test_expired_or_anonymous_authorization_refuses(self):
        with self.assertRaisesRegex(ValueError, "expired"):
            self.run_verify(self.authorization(expires_utc=self.now-1))
        with self.assertRaisesRegex(ValueError, "explicit author"):
            self.run_verify(self.authorization(authorized_by=" "))

    # -- exact grant and case/rival bindings ---------------------------------
    def test_grant_and_case_bindings_fail_closed(self):
        with self.assertRaisesRegex(ValueError, "prior grant binding"):
            self.run_verify(self.authorization(prior_grant_id="f"*64))
        with self.assertRaisesRegex(ValueError, "prior grant binding"):
            self.run_verify(self.authorization(prior_grant_sha256="f"*64))
        for change in ({"case": "hcv_hiv_30pct-s009-bg180"},
                       {"rival": {"tool": "haploflow", "attestation_sha256": "d"*64}},
                       {"prior_evidence_root": str(self.new_root)}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    self.run_verify(self.authorization(**change))

    def test_request_bindings_fail_closed(self):
        doc = self.authorization()
        for change in ({"cases_sha256": "0"*64}, {"image": "0"*64},
                       {"source_commit": "0"*40}, {"calibration_plan_sha256": "0"*64},
                       {"calibration_rival": {"tool": "spades",
                                              "attestation_sha256": "d"*64}},
                       {"evidence_root": str(self.prior_root)}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    self.run_verify(doc, bindings=self.bindings(**change))

    # -- prior attempt must be unsealed infrastructure interruption ----------
    def test_terminal_or_measured_attempt_refuses(self):
        summary = self.prior_root/"summary.json"
        summary.write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "sealed"):
            self.run_verify(self.authorization())
        summary.unlink()
        (self.prior_root/self.case/"terminal_evidence.json").write_text("{}\n")
        with self.assertRaisesRegex(ValueError, "terminal"):
            self.run_verify(self.authorization())
        (self.prior_root/self.case/"terminal_evidence.json").unlink()
        for change in ({"guard": {"status": "completed", "lease": None, "teardown": None}},
                       {"result": {**self.row["result"], "score": 9000}},
                       {"result": {**self.row["result"], "error": "timeout",
                                   "guard_error": "timeout"}},
                       {"result": {**self.row["result"], "guard_error": "identity_lost"}}):
            with self.subTest(change=change):
                row = {**self.row, **change}
                (self.prior_root/"results.jsonl").write_text(json.dumps(row)+"\n")
                (self.prior_root/self.case/"case.json").write_text(json.dumps(row, indent=1))
                doc = self.authorization()
                with self.assertRaises(ValueError):
                    self.run_verify(doc)

    def test_attempt_byte_pins_fail_closed(self):
        doc = self.authorization()
        with (self.prior_root/"prepared_manifest.json").open("a") as stream:
            stream.write("{\"changed\":true}\n")
        with self.assertRaisesRegex(ValueError, "attempt pin differs"):
            self.run_verify(doc)

    # -- terminal scratch teardown must be exact ------------------------------
    def test_no_spawn_proof_mismatch_refuses(self):
        doc = self.authorization()
        spec = doc["scratch_teardown"]
        for change in ({"case_sha256": "0"*64}, {"reason": "identity_lost_prelaunch"},
                       {"evidence_root": str(self.new_root)}):
            with self.subTest(change=change):
                retry_doc = self.authorization(
                    teardown={**spec, **change})
                with self.assertRaisesRegex(ValueError, "no-spawn proof"):
                    self.run_verify(retry_doc)

    def test_no_spawn_requires_absent_container_evidence(self):
        self.row["result"]["argv"] = ["podman", "run"]
        (self.prior_root/"results.jsonl").write_text(json.dumps(self.row)+"\n")
        (self.prior_root/self.case/"case.json").write_text(json.dumps(self.row, indent=1))
        with self.assertRaisesRegex(ValueError, "ambiguous"):
            self.run_verify(self.authorization())

    def test_never_reissue_consumed_megahit_s009_grant_refuses(self):
        # Exact historical single-issuance identity: ac64486b was consumed by
        # a terminal megahit hcv_hiv_30pct-s009-bg180 measurement.
        slot = "sAV0EMmeKQGjfM3nAjvYQG-pasteur-hcv_hiv_30pct-s009-bg180-0b7a326a5249b262"
        self.case = "hcv_hiv_30pct-s009-bg180"
        self.image = "905ef4d395ad14a2110792173a38e88deaa7f64b56b19368f9714f84f1e9cc46"
        self.commit = "1d60e1ee08010a9dab23917dd108618a09dfb921"
        self.plan = "15bd5745a49799ee3e23d63bbb02d77259305c543beb30d2060f2ae50f0f049c"
        self.rival = {"tool": "megahit",
                      "attestation_sha256": "7a996476751594d2878e31412c8590d0c27193fd543f2de687b36cda9163a8a5"}
        self.prior_root = self.root/"s009"/"result"
        self.prior_root.mkdir(parents=True)
        row = {**self.row, "case_id": self.case,
               "candidate_image": self.image,
               "candidate_source_commit": self.commit,
               "calibration": {"plan_sha256": self.plan,
                               "frozen_rival": dict(self.rival)},
               "guard": {"status": "completed", "lease": "lease",
                         "teardown": {"cid": self.cid, "container_removed": True,
                                      "fresh_absence_check": True}},
               "result": {**self.row["result"], "status": "success",
                          "error": None, "guard_error": None, "score": 9000,
                          "exit_code": 0}}
        (self.prior_root/"prepared_manifest.json").write_text("{}\n")
        (self.prior_root/"results.jsonl").write_text(json.dumps(row)+"\n")
        folder = self.prior_root/self.case
        folder.mkdir()
        (folder/"case.json").write_text(json.dumps(row))
        (self.prior_root/"summary.json").write_text("{}\n")
        self.grant_path = self.write_grant(slot)
        self.assertEqual(self.grant_path.stem,
                         "ac64486be576938b689206af6126367fe42b7426c3f419546c28b51d96329dc9")
        with self.assertRaisesRegex(ValueError, "sealed"):
            self.run_verify(self.authorization())

    def test_exact_cid_proof_must_be_recorded_complete_and_absent(self):
        teardown = {"cid": self.cid, "container_removed": True,
                    "fresh_absence_check": True}
        self.row["guard"]["teardown"] = teardown
        (self.prior_root/"results.jsonl").write_text(json.dumps(self.row)+"\n")
        (self.prior_root/self.case/"case.json").write_text(json.dumps(self.row, indent=1))
        doc = self.authorization(teardown={"method": "exact_cid_absence",
                                          "cid": self.cid, "proof": teardown})
        with self.assertRaisesRegex(ValueError, "absence not re-proven"):
            self.run_verify(doc, inspect_absent=lambda cid: False)
        for change in ({"cid": "f"*64},
                       {"proof": {**teardown, "fresh_absence_check": False}},
                       {"proof": {**teardown, "cid": "f"*64}}):
            with self.subTest(change=change):
                with self.assertRaisesRegex(ValueError, "exact-CID"):
                    self.run_verify(self.authorization(
                        teardown={**doc["scratch_teardown"], **change}),
                        inspect_absent=lambda cid: True)


if __name__ == "__main__":
    unittest.main()
