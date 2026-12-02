import json
from pathlib import Path
import tempfile
import threading
import unittest
from types import SimpleNamespace

from scripts import core_parallel_campaign as campaign


class CampaignTests(unittest.TestCase):
    def test_explicit_unique_case_roster(self):
        self.assertEqual(campaign.validated_cases("case_a,case-b"), ["case_a", "case-b"])
        for bad in ("", "a,a", "../x", "a/b", "a,"):
            with self.assertRaises(ValueError):
                campaign.validated_cases(bad)

    def test_manifest_must_bind_exact_case_and_priority(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "manifest.json"
            grant = Path(tmp) / "grant.json"
            contract = {"priority": 1, "profile": {"threads": 10}}
            doc = {"candidate_source_commit": "a"*40, "candidate_image": "b"*64,
                   "candidate_image_contract": {"image_digest": "b"*64},
                   "explicit_case_list": ["case"], "owner": "owner",
                   "parallel_contract": contract, "paths": {"slot_auth": str(grant)},
                   "spawned": False, "truth_used_at_assembly_time": False}
            p.write_text(json.dumps(doc))
            kwargs = dict(case="case", image="b"*64, commit="a"*40,
                          owner="owner", contract=contract, grant=grant)
            self.assertEqual(campaign.check_manifest(p, **kwargs), doc)
            with self.assertRaises(ValueError):
                campaign.check_manifest(p, **kwargs, calibration_sha="c"*64)
            doc["calibration"] = {"plan_sha256": "c"*64}
            p.write_text(json.dumps(doc))
            self.assertEqual(campaign.check_manifest(p, **kwargs, calibration_sha="c"*64), doc)
            rival = {"tool": "spades", "attestation_sha256": "d"*64}
            with self.assertRaises(ValueError):
                campaign.check_manifest(p, **kwargs, calibration_sha="c"*64, rival=rival)
            doc["calibration_rival"] = rival
            p.write_text(json.dumps(doc))
            self.assertEqual(campaign.check_manifest(p, **kwargs, calibration_sha="c"*64, rival=rival), doc)
            with self.assertRaises(ValueError):
                campaign.check_manifest(p, **kwargs, calibration_sha="c"*64)
            del doc["calibration_rival"]
            del doc["calibration"]
            p.write_text(json.dumps(doc))
            for change in ({"case": "another"}, {"contract": {"priority": 2}},
                           {"grant": Path(tmp) / "foreign"}):
                with self.assertRaises(ValueError):
                    campaign.check_manifest(p, **dict(kwargs, **change))


    def test_three_independent_core_controllers_start_concurrently(self):
        barrier = threading.Barrier(3, timeout=3)
        def worker(case):
            barrier.wait()
            if case == "b":
                raise ValueError("preflight refused")
            return {"case": case, "status": "controller_terminal", "returncode": 0}
        rows = list(campaign.run_many(["a", "b", "c"], 3, worker))
        self.assertEqual([r["case"] for r in rows], ["a", "b", "c"])
        self.assertEqual([r["status"] for r in rows],
                         ["controller_terminal", "controller_error", "controller_terminal"])

    def test_calibration_retries_only_proven_capacity_refusals(self):
        a = SimpleNamespace(admission_wait_seconds=30, lease_root=Path("/unused"), armed=True)
        now = [0]
        attempts = []
        def sleep(seconds):
            now[0] += seconds
        def worker(a, case, contract, *, attempt):
            attempts.append(attempt)
            return {"case": case, "returncode": 2 if attempt == 0 else 0}
        result = campaign.run_calibration_with_retry(
            a, "a", {}, worker=worker, hint=lambda root: now[0] > 0,
            refusal=lambda *args: {"proof": "no spawn"},
            sleep=sleep, monotonic=lambda: now[0])
        self.assertEqual(attempts, [0, 1])
        self.assertEqual(result["deferred_attempts"], [{"proof": "no spawn"}])
        attempts.clear()
        result = campaign.run_calibration_with_retry(
            a, "a", {}, worker=worker, hint=lambda root: True,
            refusal=lambda *args: None, sleep=sleep, monotonic=lambda: now[0])
        self.assertEqual(attempts, [0])
        self.assertEqual(result["returncode"], 2)

    def test_calibration_wait_expiration_never_spawns(self):
        a = SimpleNamespace(admission_wait_seconds=2, lease_root=Path("/unused"), armed=True)
        now = [0]
        def sleep(seconds):
            now[0] += seconds
        def worker(*args, **kwargs):
            self.fail("must not spawn without capacity hint")
        result = campaign.run_calibration_with_retry(
            a, "a", {}, worker=worker, hint=lambda root: False,
            sleep=sleep, monotonic=lambda: now[0])
        self.assertEqual(result["status"], "admission_wait_expired")

    def test_wait_expiration_at_capacity_boundary(self):
        a = SimpleNamespace(admission_wait_seconds=1, lease_root=Path("/unused"), armed=True)
        now = [0]
        def sleep(seconds):
            now[0] += seconds
        result = campaign.run_calibration_with_retry(
            a, "a", {}, worker=lambda *a, **k: self.fail("expired"),
            hint=lambda root: now[0] >= 1, sleep=sleep, monotonic=lambda: now[0])
        self.assertEqual(result["status"], "admission_wait_expired")

    def test_waiting_producer_stops_after_ambiguous_failure(self):
        launched = []
        def worker(case):
            launched.append(case)
            return {"case": case, "returncode": 1}
        rows = list(campaign.run_many(["a", "b", "c"], 1, worker, stop_on_failure=True))
        self.assertEqual(launched, ["a"])
        self.assertEqual([row["status"] for row in rows[1:]],
                         ["not_launched_after_failure", "not_launched_after_failure"])
