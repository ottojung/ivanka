import json
from pathlib import Path
import os
import tempfile
import time
import threading
import unittest
from types import SimpleNamespace

from scripts import core_parallel_campaign as campaign


class CampaignTests(unittest.TestCase):
    def test_ordinary_case_reservations_cover_whole_campaign(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            args = SimpleNamespace(lease_root=root, image="a"*64, armed=True,
                                   calibration_plan=None, calibration_rival=None)
            with campaign.ordinary_campaign_cases(args, ["H275", "H276"]):
                # An overlap on the second sorted case rolls back the first.
                with self.assertRaises(campaign.CampaignCaseUnavailable) as err:
                    with campaign.ordinary_campaign_cases(args, ["H274", "H275"]):
                        self.fail("overlapping campaign was admitted")
                self.assertEqual(err.exception.case, "H275")
                with campaign.ordinary_campaign_cases(args, ["H274", "H277"]):
                    pass
                other = SimpleNamespace(**{**vars(args), "image": "b"*64})
                with campaign.ordinary_campaign_cases(other, ["H275"]):
                    pass
                # Check-only preparation and calibration don't reserve the
                # ordinary canonical input identity.
                for changes in ({"armed": False}, {"calibration_plan": root/"plan"}):
                    other = SimpleNamespace(**{**vars(args), **changes})
                    with campaign.ordinary_campaign_cases(other, ["H275"]):
                        pass
            # When the entire owner has exited, a different operator may
            # inspect its terminal evidence and decide whether work remains.
            with campaign.ordinary_campaign_cases(args, ["H275", "H276"]):
                pass

    def test_campaign_overlap_refuses_before_registration_and_output(self):
        from unittest.mock import patch
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runner = root/"runner.py"
            runner.write_text("pass")
            receipt = root/"receipt.json"
            receipt.write_text("{}")
            args = SimpleNamespace(lease_root=root, image="a"*64, armed=True,
                                   calibration_plan=None, calibration_rival=None)
            out = root/"overlap"
            argv = ["--runner", str(runner), "--runner-sha256", campaign.sha(runner),
                    "--image", args.image, "--commit", "b"*40,
                    "--receipt", str(receipt), "--receipt-sha256", campaign.sha(receipt),
                    "--cases", "H275,H276", "--owner", "other", "--out", str(out),
                    "--lease-root", str(root), "--priority", "1", "--armed",
                    "--register-core-version"]
            with campaign.ordinary_campaign_cases(args, ["H275"]):
                with (patch.object(campaign.runner, "parallel_contract", return_value={}),
                      patch.object(campaign.resource_pool, "read_budget",
                                   return_value=(SimpleNamespace(core_slots=3), "pin")),
                      patch.object(campaign, "register_core_version") as register,
                      patch.object(campaign, "issue_grant") as issue,
                      contextlib.redirect_stderr(io.StringIO()) as errors):
                    self.assertEqual(campaign.main(argv), 2)
                self.assertIn("CAMPAIGN_CASE_UNAVAILABLE", errors.getvalue())
                self.assertIn("H275", errors.getvalue())
                self.assertFalse(out.exists())
                register.assert_not_called()
                issue.assert_not_called()

    def test_relative_output_refused_before_registration_or_grant(self):
        import contextlib
        import io
        from unittest.mock import patch
        argv = ["--runner", "runner.py", "--runner-sha256", "a"*64,
                "--image", "b"*64, "--commit", "c"*40,
                "--receipt", "receipt.json", "--receipt-sha256", "d"*64,
                "--cases", "case", "--owner", "test", "--out", "relative-output",
                "--priority", "0", "--armed", "--register-core-version"]
        with (patch.object(campaign, "register_core_version") as register,
              patch.object(campaign, "issue_grant") as issue,
              contextlib.redirect_stderr(io.StringIO()) as errors,
              self.assertRaises(SystemExit) as raised):
            campaign.main(argv)
        self.assertEqual(raised.exception.code, 2)
        self.assertIn("--out must be an absolute path", errors.getvalue())
        register.assert_not_called()
        issue.assert_not_called()

    def test_missing_observer_does_not_issue_any_parallel_slot(self):
        from unittest.mock import patch
        from benchmarks.fail_closed_guard.errors import GuardExceeded
        from benchmarks.fail_closed_guard import parallel_spawn_permit
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            launcher = root / "runner.py"
            receipt = root / "receipt.json"
            launcher.write_text("pass")
            receipt.write_text("{}")
            args = SimpleNamespace(
                out=root, owner="test", runner=launcher,
                runner_sha256=campaign.sha(launcher), receipt=receipt,
                receipt_sha256=campaign.sha(receipt), python="python3",
                image="a"*64, commit="b"*40, priority=0, lease_root=root,
                calibration_rival=None, calibration_plan=None,
                calibration_plan_sha256=None, retained_image=True, armed=True)
            with patch.object(campaign.runner, "parallel_slot_path", return_value=root/"grant"), \
                    patch.object(campaign, "check_manifest", return_value={}), \
                    patch.object(campaign.subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
                    patch.object(parallel_spawn_permit, "require_live_capability",
                                 side_effect=GuardExceeded("parallel_spawn_authority_unavailable")), \
                    patch.object(campaign, "issue_grant") as issue:
                result = campaign.run_one(args, "R001", {})
                self.assertEqual(result["status"], "global_preflight_refused")
                self.assertEqual(result["global_preflight_reason"], "parallel_spawn_authority_unavailable")
                issue.assert_not_called()
                self.assertFalse((root/"R001"/"request.json").exists())
                args.retained_image = False
                result = campaign.run_one(args, "R002", {})
                self.assertEqual(result["status"], "global_preflight_refused")
                self.assertEqual(result["global_preflight_reason"], "parallel_spawn_authority_unavailable")
                issue.assert_not_called()
                self.assertFalse((root/"R002"/"request.json").exists())
                args.armed = False
                self.assertEqual(campaign.run_one(args, "R003", {})["status"], "prepared")
                issue.assert_not_called()

    def test_registered_ordinary_boundary_defers_before_grant(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            launcher = root / "runner.py"
            receipt = root / "receipt.json"
            launcher.write_text("pass")
            receipt.write_text("{}")
            args = SimpleNamespace(
                out=root, owner="test", runner=launcher,
                runner_sha256=campaign.sha(launcher), receipt=receipt,
                receipt_sha256=campaign.sha(receipt), python="python3",
                image="a"*64, commit="b"*40, priority=0, lease_root=root,
                calibration_rival=None, calibration_plan=None,
                calibration_plan_sha256=None, retained_image=False,
                register_core_version=True, armed=True)
            with patch.object(campaign.runner, "parallel_slot_path", return_value=root/"grant"), \
                    patch.object(campaign, "check_manifest", return_value={}), \
                    patch.object(campaign.subprocess, "run", return_value=SimpleNamespace(returncode=0)) as run, \
                    patch.object(campaign, "retained_watchdog_refusal", return_value=None), \
                    patch.object(campaign, "capacity_hint", return_value=True), \
                    patch.object(campaign, "issue_grant") as issue:
                for i, marker in enumerate(("STOP", "P1_BOUNDARY_CLAIM")):
                    p = root / marker
                    p.write_text("existing owner")
                    args.retained_image = bool(i)
                    args.register_core_version = not bool(i)
                    rows = list(campaign.run_many(
                        [f"R00{i}a", f"R00{i}b"], 1,
                        lambda case: campaign.run_one(args, case, {})))
                    self.assertEqual(rows[0]["status"], "pregrant_capacity_deferred")
                    self.assertEqual(rows[0]["pregrant_reason"], marker)
                    self.assertEqual(rows[1]["status"], "not_launched_after_pregrant_deferral")
                    self.assertFalse((root/rows[0]["case"]/"request.json").exists())
                    self.assertFalse((root/rows[1]["case"]).exists())
                    self.assertEqual(p.read_text(), "existing owner")
                    p.unlink()
                issue.assert_not_called()
                self.assertEqual(run.call_count, 2)
                self.assertTrue(all("--check" in call.args[0] and "--armed" not in call.args[0]
                                    for call in run.call_args_list))
                # An absent marker must still reach the unchanged grant path.
                issue.side_effect = RuntimeError("ordinary grant path")
                with self.assertRaisesRegex(RuntimeError, "ordinary grant path"):
                    campaign.run_one(args, "R003", {})
                issue.assert_called_once()

    def test_preflight_row_names_exact_capability_mismatch(self):
        from unittest.mock import patch
        from benchmarks.fail_closed_guard.errors import GuardExceeded
        from benchmarks.fail_closed_guard import parallel_spawn_permit
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            launcher = root / "runner.py"
            receipt = root / "receipt.json"
            launcher.write_text("pass")
            receipt.write_text("{}")
            row = {"sources": parallel_spawn_permit._source_identity()}
            row["sources"]["watchdog.py"] = "0"*64
            parallel_spawn_permit.capability_path(root).write_text(json.dumps(row))
            args = SimpleNamespace(
                out=root, owner="test", runner=launcher,
                runner_sha256=campaign.sha(launcher), receipt=receipt,
                receipt_sha256=campaign.sha(receipt), python="python3",
                image="a"*64, commit="b"*40, priority=0, lease_root=root,
                calibration_rival=None, calibration_plan=None,
                calibration_plan_sha256=None, retained_image=True, armed=True)
            with patch.object(campaign.runner, "parallel_slot_path", return_value=root/"grant"), \
                    patch.object(campaign, "check_manifest", return_value={}), \
                    patch.object(campaign.subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
                    patch.object(parallel_spawn_permit, "require_live_capability",
                                 side_effect=GuardExceeded("parallel_spawn_authority_unavailable")), \
                    patch.object(campaign, "issue_grant") as issue:
                result = campaign.run_one(args, "R010", {})
            self.assertEqual(result["status"], "global_preflight_refused")
            reason = result["global_preflight_reason"]
            self.assertTrue(reason.startswith("watchdog_source_mismatch: "), reason)
            self.assertIn("watchdog.py", reason)
            self.assertNotIn("parallel_spawn_permit.py", reason)
            issue.assert_not_called()
            self.assertFalse((root/"R010"/"request.json").exists())

    def test_retained_observer_ready_is_advisory(self):
        from unittest.mock import patch
        from benchmarks.fail_closed_guard import parallel_spawn_permit
        with patch.object(parallel_spawn_permit, "require_live_capability", return_value="digest") as check:
            self.assertIsNone(campaign.retained_watchdog_refusal(Path("/unused")))
            check.assert_called_once()
        with patch.object(parallel_spawn_permit, "require_live_capability", side_effect=OSError("absent")):
            self.assertEqual(campaign.retained_watchdog_refusal(Path("/unused")),
                             "parallel_spawn_authority_unavailable")

    def test_capability_refusal_names_exact_mismatched_source(self):
        from unittest.mock import patch
        from benchmarks.fail_closed_guard import parallel_spawn_permit
        from benchmarks.fail_closed_guard.errors import GuardExceeded
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            row = {"sources": parallel_spawn_permit._source_identity()}
            row["sources"]["watchdog.py"] = "0"*64
            parallel_spawn_permit.capability_path(root).write_text(json.dumps(row))
            with patch.object(parallel_spawn_permit, "require_live_capability",
                              side_effect=GuardExceeded("parallel_spawn_authority_unavailable")):
                reason = campaign.retained_watchdog_refusal(root)
            self.assertTrue(reason.startswith("watchdog_source_mismatch: "), reason)
            self.assertIn("watchdog.py", reason)
            self.assertNotIn("parallel_spawn_permit.py", reason)
            # A matching record adds no detail and preserves the generic reason.
            row["sources"] = parallel_spawn_permit._source_identity()
            parallel_spawn_permit.capability_path(root).write_text(json.dumps(row))
            with patch.object(parallel_spawn_permit, "require_live_capability",
                              side_effect=GuardExceeded("parallel_spawn_authority_unavailable")):
                self.assertEqual(campaign.retained_watchdog_refusal(root),
                                 "parallel_spawn_authority_unavailable")

    def test_capability_refusal_detail_is_read_only_and_bounded(self):
        from benchmarks.fail_closed_guard import parallel_spawn_permit
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertIsNone(campaign.capability_refusal_detail(root))
            path = parallel_spawn_permit.capability_path(root)
            path.write_text("{not json")
            self.assertIsNone(campaign.capability_refusal_detail(root))
            path.unlink()
            path.symlink_to("/nonexistent")
            self.assertIsNone(campaign.capability_refusal_detail(root))

    def test_explicit_unique_case_roster(self):
        self.assertEqual(campaign.validated_cases("case_a,case-b"), ["case_a", "case-b"])
        for bad in ("", "a,a", "../x", "a/b", "a,"):
            with self.assertRaises(ValueError):
                campaign.validated_cases(bad)

    def test_sanctioned_retry_requires_exact_single_registered_request(self):
        base = dict(sanctioned_retry_authorization=Path("/auth"),
                    sanctioned_retry_authorization_sha256="a"*64, armed=True,
                    register_calibration_version=True, calibration_rival="megahit",
                    calibration_plan=Path("/plan"), lease_root=Path("/root"))
        self.assertEqual(campaign.retry_authorization(
            SimpleNamespace(**base), ["case"]).case, "case")
        self.assertIsNone(campaign.retry_authorization(
            SimpleNamespace(**{**base, "sanctioned_retry_authorization": None,
                               "sanctioned_retry_authorization_sha256": None}),
            ["case"]))
        for change in ({"sanctioned_retry_authorization": None},
                       {"sanctioned_retry_authorization_sha256": None},
                       {"armed": False}, {"register_calibration_version": False},
                       {"calibration_rival": None}, {"calibration_plan": None}):
            with self.subTest(change=change):
                with self.assertRaises(ValueError):
                    campaign.retry_authorization(
                        SimpleNamespace(**{**base, **change}), ["case"])
        with self.assertRaises(ValueError):
            campaign.retry_authorization(SimpleNamespace(**base), ["case", "other"])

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
        self.assertEqual(rows[1]["message"], "preflight refused")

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

    def test_maintenance_credit_is_separate_and_bounded(self):
        from unittest.mock import patch
        a = SimpleNamespace(admission_wait_seconds=2, lease_root=Path("/unused"), armed=True)
        now = [0]
        def sleep(seconds):
            now[0] += seconds
        def worker(*args, **kwargs):
            return {"case": "a", "returncode": 0}
        with patch.object(campaign.build_drain_claim, "MAX_DRAIN", 3):
            result = campaign.run_calibration_with_retry(
                a, "a", {}, worker=worker, hint=lambda root: now[0] >= 4,
                maintenance=lambda root: now[0] < 3,
                sleep=sleep, monotonic=lambda: now[0])
            self.assertEqual(result["returncode"], 0)
            now[0] = 0
            result = campaign.run_calibration_with_retry(
                a, "a", {}, worker=lambda *a, **k: self.fail("expired"),
                hint=lambda root: False, maintenance=lambda root: True,
                sleep=sleep, monotonic=lambda: now[0])
            self.assertEqual(result["status"], "admission_wait_expired")
            self.assertEqual(now[0], 5)

    def test_waiting_case_honors_local_drain_before_any_spawn(self):
        a = SimpleNamespace(admission_wait_seconds=20, lease_root=Path("/unused"), armed=True)
        now = [0]
        def sleep(seconds):
            now[0] += seconds
        result = campaign.run_calibration_with_retry(
            a, "a", {}, worker=lambda *a, **k: self.fail("drained"),
            hint=lambda root: False, maintenance=lambda root: True,
            drain=lambda: now[0] >= 1, sleep=sleep, monotonic=lambda: now[0])
        self.assertEqual(result["status"], "not_launched_after_local_drain")
        self.assertEqual(result["deferred_attempts"], [])
        self.assertEqual(now[0], 1)

    def test_only_verified_live_maintenance_gets_credit(self):
        from unittest.mock import patch
        from time import time
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / campaign.build_drain_claim.CLAIM).touch()
            state = {"status": "bounded_drain", "controller_state": "live",
                     "stop_present": False, "created": time() - 1}
            with patch.object(campaign.build_drain_claim, "observe", return_value=state):
                self.assertTrue(campaign.verified_maintenance(root))
                for bad in ({"status": "expired_claim"}, {"controller_state": "absent"},
                            {"stop_present": True}, {"created": time() + 100}):
                    with patch.object(campaign.build_drain_claim, "observe", return_value={**state, **bad}):
                        self.assertFalse(campaign.verified_maintenance(root))

    def test_local_drain_preserves_submitted_workers(self):
        for stop_on_failure, slots in ((False, 2), (True, 1)):
            with self.subTest(slots=slots):
                launched = []
                draining = threading.Event()
                barrier = threading.Barrier(slots, timeout=3)
                def worker(case, launched=launched, barrier=barrier, draining=draining):
                    launched.append(case)
                    barrier.wait()
                    draining.set()
                    return {"case": case, "status": "controller_terminal", "returncode": 0}
                rows = list(campaign.run_many(["a", "b", "c"], slots, worker,
                            stop_on_failure=stop_on_failure, drain=draining.is_set))
                self.assertEqual(set(launched), set(["a", "b", "c"][:slots]))
                self.assertTrue(all(r["returncode"] == 0 for r in rows[:slots]))
                self.assertTrue(all(r["status"] == "not_launched_after_local_drain"
                                    for r in rows[slots:]))

    def test_local_drain_before_first_submission(self):
        for stop_on_failure, slots in ((False, 2), (True, 1)):
            rows = list(campaign.run_many(["a", "b"], slots,
                        lambda case: self.fail("must not launch"),
                        stop_on_failure=stop_on_failure, drain=lambda: True))
            self.assertEqual([row["status"] for row in rows],
                             ["not_launched_after_local_drain"] * 2)

    def test_retained_image_registers_only_when_armed(self):
        from unittest.mock import patch
        from benchmarks.assembler_bench import version_publication
        args = SimpleNamespace(retained_image=True, armed=False, register_core_version=False,
                               out=Path("/campaign"))
        with patch.object(version_publication, "register_core_campaign") as register:
            self.assertIsNone(campaign.register_core_version(args))
            register.assert_not_called()
            args.armed = True
            campaign.register_core_version(args)
            register.assert_called_once_with(Path("/campaign"))
        args.retained_image = False
        with patch.object(version_publication, "register_core_campaign") as register:
            self.assertIsNone(campaign.register_core_version(args))
            register.assert_not_called()

    def test_fresh_image_registration_opt_in(self):
        from unittest.mock import patch
        from benchmarks.assembler_bench import version_publication
        args = SimpleNamespace(retained_image=False, armed=False,
                               register_core_version=True, out=Path("/campaign"),
                               receipt=Path("/build/receipt.json"))
        with patch.object(version_publication, "register_core_campaign") as register:
            self.assertIsNone(campaign.register_core_version(args))
            register.assert_not_called()
            args.armed = True
            campaign.register_core_version(args)
            register.assert_called_once_with(args.out, portable_receipt=args.receipt)

    def test_candidate_calibration_registration_opt_in(self):
        from unittest.mock import patch
        from benchmarks.assembler_bench import version_publication
        args = SimpleNamespace(retained_image=False, armed=False,
                               register_core_version=True, out=Path("/campaign"),
                               receipt=Path("/build/receipt.json"),
                               calibration_plan=Path("/plan.json"),
                               calibration_plan_sha256="c" * 64, calibration_rival=None)
        with patch.object(version_publication, "register_core_calibration") as register, \
                patch.object(version_publication, "register_core_campaign") as ordinary:
            self.assertIsNone(campaign.register_core_version(args))
            args.armed = True
            campaign.register_core_version(args)
            register.assert_called_once_with(args.out, args.calibration_plan, "c" * 64,
                                             portable_receipt=args.receipt)
            ordinary.assert_not_called()

    def test_retained_calibration_registers_without_a_build_receipt(self):
        from unittest.mock import patch
        from benchmarks.assembler_bench import version_publication
        args = SimpleNamespace(retained_image=True, armed=True,
                               register_core_version=False, out=Path("/campaign"),
                               receipt=Path("/retained.json"),
                               calibration_plan=Path("/plan.json"),
                               calibration_plan_sha256="c" * 64, calibration_rival=None)
        with patch.object(version_publication, "register_core_calibration") as register:
            campaign.register_core_version(args)
            register.assert_called_once_with(args.out, args.calibration_plan, "c" * 64,
                                             portable_receipt=None)

    def test_waiting_producer_stops_after_ambiguous_failure(self):
        launched = []
        def worker(case):
            launched.append(case)
            return {"case": case, "returncode": 1}
        rows = list(campaign.run_many(["a", "b", "c"], 1, worker, stop_on_failure=True))
        self.assertEqual(launched, ["a"])
        self.assertEqual([row["status"] for row in rows[1:]],
                         ["not_launched_after_failure", "not_launched_after_failure"])


    def test_only_campaign_wide_preflight_refusals_stop_new_submissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "controller.log"
            for reason in campaign.GLOBAL_PREFLIGHT_ERRORS:
                log.write_text("runner.py: error: gate failed closed: " + reason
                               + (" copy_overlay" if reason.endswith(":") else "") + "\n")
                self.assertEqual(campaign.global_preflight_refusal(log), reason)
            log.write_text("runner.py: error: gate failed closed: missing read file\n")
            self.assertIsNone(campaign.global_preflight_refusal(log))
        launched = []
        def worker(case):
            launched.append(case)
            status = "preflight_refused" if case == "a" else "global_preflight_refused"
            return {"case":case, "status":status, "returncode":2}
        rows = list(campaign.run_many(["a","b","c"], 1, worker))
        self.assertEqual(launched, ["a","b"])
        self.assertEqual(rows[-1]["status"], "not_launched_after_infrastructure_error")

    def test_exact_watchdog_preflight_refusal_stops_new_submissions(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / "controller.log"
            prefix = "runner.py: error: gate failed closed: live watchdog readiness failed: "
            for reason in campaign.WATCHDOG_PREFLIGHT_REASONS:
                log.write_text(prefix + reason + "\n")
                self.assertEqual(campaign.preflight_hint(log), reason)
                self.assertIsNone(campaign.global_preflight_refusal(log))
            for content in (prefix + "unknown\n", prefix + "watchdog_failed extra\n",
                            prefix + "watchdog_failed\nmissing read file\n"):
                log.write_text(content)
                self.assertIsNone(campaign.preflight_hint(log))
        launched = []
        def worker(case):
            launched.append(case)
            return {"case": case, "status": "preflight_refused", "returncode": 2,
                    "preflight_reason": "watchdog_failed"}
        rows = list(campaign.run_many(["a", "b"], 1, worker))
        self.assertEqual(launched, ["a"])
        self.assertEqual(rows[0]["status"], "preflight_refused")
        self.assertEqual(rows[1]["status"], "not_launched_after_infrastructure_error")

    def test_watchdog_preflight_refusal_preserves_dispatched_peer(self):
        barrier = threading.Barrier(2, timeout=3)
        released = threading.Event()
        def worker(case):
            barrier.wait()
            if case == "a":
                return {"case": case, "status": "preflight_refused", "returncode": 2,
                        "preflight_reason": "watchdog_unavailable"}
            if not released.wait(3):
                raise RuntimeError("peer was not allowed to complete")
            return {"case": case, "status": "controller_terminal", "returncode": 0}
        rows = campaign.run_many(["a", "b", "c"], 2, worker)
        self.assertEqual(next(rows)["status"], "preflight_refused")
        released.set()
        self.assertEqual([row["status"] for row in rows],
                         ["controller_terminal", "not_launched_after_infrastructure_error"])

    def test_global_preflight_refusal_does_not_cancel_peer(self):
        barrier = threading.Barrier(2, timeout=3)
        released = threading.Event()
        def worker(case):
            barrier.wait()
            if case == "a":
                return {"case":case,"status":"global_preflight_refused","returncode":2}
            if not released.wait(3):
                raise RuntimeError("peer was not allowed to complete")
            return {"case":case,"status":"controller_terminal","returncode":0}
        rows = campaign.run_many(["a","b","c"],2,worker)
        self.assertEqual(next(rows)["status"],"global_preflight_refused")
        released.set()
        tail = list(rows)
        self.assertEqual(tail[0]["status"],"controller_terminal")
        self.assertEqual(tail[1]["status"],"not_launched_after_infrastructure_error")

    def test_actual_storage_failure_does_not_launch_remaining_cohort(self):
        import errno
        # Single-slot deterministic check that no subsequent work is launched.
        launched = []
        def storage_error(case):
            launched.append(case)
            raise OSError(errno.ENOSPC, "actual write failed")
        rows = list(campaign.run_many(["a","b","c"], 1, storage_error))
        self.assertEqual(launched,["a"])
        self.assertEqual(rows[0]["errno"],errno.ENOSPC)
        self.assertEqual([r["status"] for r in rows],
            ["controller_storage_error","not_launched_after_infrastructure_error",
             "not_launched_after_infrastructure_error"])

    def test_unsealed_child_halts_but_completed_failure_does_not(self):
        seen = []
        def worker(case):
            seen.append(case)
            return {"case":case,"status":("controller_terminal" if case=="a"
                     else "controller_unsealed"),"returncode":1}
        rows = list(campaign.run_many(["a","b","c"],1,worker))
        self.assertEqual(seen,["a","b"])
        self.assertEqual(rows[-1]["status"],"not_launched_after_infrastructure_error")


    def test_storage_failure_finishes_other_admitted_arm(self):
        import errno
        started = threading.Barrier(2, timeout=3)
        release = threading.Event()
        entered = []
        def worker(case):
            entered.append(case)
            started.wait()
            if case == "a":
                raise OSError(errno.ENOSPC, "write failed")
            if not release.wait(3):
                raise RuntimeError("other worker did not finish naturally")
            return {"case":case,"status":"controller_terminal","returncode":0}
        rows = campaign.run_many(["a","b","c"],2,worker)
        first = next(rows)
        self.assertEqual(first["status"],"controller_storage_error")
        release.set()
        tail = list(rows)
        self.assertEqual(set(entered),{"a","b"})
        self.assertEqual(tail[0]["returncode"],0)
        self.assertEqual(tail[1]["status"],"not_launched_after_infrastructure_error")

    def test_terminal_summary_is_not_just_file_existence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = root/"prepared_manifest.json"
            manifest.write_text("{}")
            ledger = root/"results.jsonl"
            ledger.write_text('{"case_id":"case"}\n')
            summary = root/"summary.json"
            summary.write_text("")
            self.assertFalse(campaign.terminal_summary_valid(root,"case"))
            summary.write_text(json.dumps({"schema":campaign.runner.SCHEMA,
                "spawned":True,"cases_selected":["case"],"cases_completed":["case"],
                "prepared_manifest_sha256":campaign.sha(manifest)}))
            self.assertTrue(campaign.terminal_summary_valid(root,"case"))
            ledger.write_text("")
            self.assertFalse(campaign.terminal_summary_valid(root,"case"))

    def test_unsealed_capacity_refusal_uses_real_child_exit(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            entry = {"candidate_sha256": {"reads/R1.fastq.gz": "a"*64}}
            receipt = {"case_id": "x", "result": {"error": "parallel_capacity_unavailable"},
                       "calibration": {"plan_sha256": "b"*64, **entry}}
            (root/"results.jsonl").write_text(json.dumps(receipt)+"\n")
            args = SimpleNamespace(calibration_plan=Path("/plan"), calibration_plan_sha256="b"*64,
                                   calibration_rival=None, commit="c"*40, image="d"*64)
            row = {"status": "controller_unsealed", "returncode": 1, "child_returncode": 2,
                   "evidence_root": str(root)}
            with patch("benchmarks.expanded.calibration_execution.load_plan", return_value={
                    "cases": {"x": entry}, "candidate_root": str(root)}), patch(
                    "benchmarks.expanded.p1_synthetic_readback.prelaunch_refusal", return_value={"proof": True}) as verify:
                self.assertEqual(campaign.verified_capacity_refusal(args,"x",row), {"proof": True})
                verify.assert_called_once()
                self.assertIsNone(campaign.verified_capacity_refusal(args,"x",dict(row,child_returncode=1)))
                self.assertIsNone(campaign.verified_capacity_refusal(args,"x",dict(row,status="controller_terminal")))
                (root/"summary.json").write_text("{}")
                self.assertIsNone(campaign.verified_capacity_refusal(args,"x",row))

    def test_original_retry_validates_frozen_canonical_identity(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            receipt = {"case_id":"x","result":{"error":"parallel_capacity_unavailable"}}
            (root/"results.jsonl").write_text(json.dumps(receipt)+"\n")
            args = SimpleNamespace(calibration_plan=None,original_admission_wait_seconds=30,
                                   commit="c"*40,image="d"*64)
            row = {"status":"controller_unsealed","child_returncode":2,"evidence_root":str(root)}
            with patch.object(campaign.runner,"verify_pins") as pins, \
                 patch.object(campaign.runner,"load_case_hashes",return_value=({"x":{"read":"a"*64}},{},"frozen")), \
                 patch("benchmarks.expanded.p1_synthetic_readback.validate_batch",return_value=[receipt]), \
                 patch("benchmarks.expanded.p1_synthetic_readback.prelaunch_refusal",return_value={"proof":"original"}) as verify:
                self.assertEqual(campaign.verified_capacity_refusal(args,"x",row),{"proof":"original"})
                pins.assert_called_once()
                verify.assert_called_once()
                self.assertIsNone(campaign.verified_capacity_refusal(args,"x",dict(row,child_returncode=1)))
                args.original_admission_wait_seconds=0
                with self.assertRaisesRegex(ValueError,"noncanonical"):
                    campaign.verified_capacity_refusal(args,"x",row)

    def test_parallel_waiting_producers_stop_after_failure_without_cancelling_peer(self):
        started=threading.Barrier(2,timeout=3)
        released=threading.Event()
        def worker(case):
            started.wait()
            if case=="a":
                return {"case":case,"status":"admission_wait_expired","returncode":2}
            if not released.wait(3):
                raise RuntimeError("peer cancelled")
            return {"case":case,"status":"controller_terminal","returncode":0}
        rows=campaign.run_many(["a","b","c"],2,worker,stop_on_failure=True)
        self.assertEqual(next(rows)["status"],"admission_wait_expired")
        released.set()
        self.assertEqual([r["status"] for r in rows],["controller_terminal","not_launched_after_failure"])

    def test_original_wait_respects_maintenance_barrier(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"P1_BOUNDARY_CLAIM").write_text("hold")
            self.assertFalse(campaign.capacity_hint(root))

    def test_controller_summary_write_failure_is_observational_only(self):
        import contextlib
        import errno
        import io
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            rows=[{"case":"a","status":"controller_unsealed","returncode":1}]
            for number in (errno.ENOSPC,errno.EDQUOT,errno.EIO):
                err=io.StringIO()
                with patch.object(campaign.resource_pool,"_create",
                                  side_effect=OSError(number,"failure")) as create, \
                        contextlib.redirect_stderr(err):
                    self.assertEqual(campaign.finalize_controller_summary(root,rows),1)
                create.assert_called_once_with(root/"controller-summary.json",{"controllers":rows})
                prefix,raw=err.getvalue().split(" ",1)
                self.assertEqual(prefix,"CONTROLLER_SUMMARY_WRITE_FAILED")
                self.assertEqual(json.loads(raw),{"error_type":"OSError","errno":number,
                    "observed_controller_rows":1,"qualification_claim":False})
                self.assertEqual(list(root.iterdir()),[])

    def test_controller_summary_never_overwrites_existing_evidence(self):
        import contextlib
        import io
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            good=[{"case":"a","status":"controller_terminal","returncode":0}]
            self.assertEqual(campaign.finalize_controller_summary(root,good),0)
            path=root/"controller-summary.json"
            before=path.read_bytes()
            with contextlib.redirect_stderr(io.StringIO()) as log:
                self.assertEqual(campaign.finalize_controller_summary(root,[]),1)
            self.assertIn("CONTROLLER_SUMMARY_WRITE_FAILED",log.getvalue())
            self.assertEqual(path.read_bytes(),before)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            bad=[{"case":"a","status":"controller_unsealed","returncode":1}]
            self.assertEqual(campaign.finalize_controller_summary(root,bad),1)
            self.assertEqual(json.loads((root/"controller-summary.json").read_bytes()),
                             {"controllers":bad})

class PregrantHoldTests(unittest.TestCase):
    def _hold(self, root, owner, *, pid=None, start=None, created=None):
        d = root / campaign.HOLDS
        d.mkdir(exist_ok=True)
        pid = os.getpid() if pid is None else pid
        row = {"owner": owner, "pid": pid,
               "start": campaign._process_start(pid) if start is None else start,
               "created": time.time() if created is None else created}
        (d / (owner + ".json")).write_text(json.dumps(row))

    def test_live_unmatched_hold_counts(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertEqual(campaign.live_holds(root, []), 0)
            self._hold(root, "a-R001")
            self.assertEqual(campaign.live_holds(root, []), 1)
            # Once the child's admitted claim names the owner, it is not double counted.
            self.assertEqual(campaign.live_holds(root, ["a-R001-lease"]), 0)

    def test_dead_reused_or_expired_holder_counts_for_nothing(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self._hold(root, "reused", start="0")
            self._hold(root, "expired", created=time.time() - campaign.HOLD_TTL - 5)
            self._hold(root, "dead", pid=2**22 + 12345, start="1")
            (root / campaign.HOLDS / "junk.json").write_text("{")
            self.assertEqual(campaign.live_holds(root, []), 0)

    def test_take_hold_is_conditional_and_dropped(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            self.assertIsNone(campaign.take_hold(root, "x-R001", hint=lambda r: False))
            self.assertEqual(list((root / campaign.HOLDS).iterdir()), [])
            path = campaign.take_hold(root, "x-R001", hint=lambda r: True)
            self.assertEqual(campaign.live_holds(root, []), 1)
            campaign.drop_hold(path)
            campaign.drop_hold(path)
            self.assertEqual(campaign.live_holds(root, []), 0)

    def _args(self, root, **extra):
        launcher = root / "runner.py"
        receipt = root / "receipt.json"
        launcher.write_text("pass")
        receipt.write_text("{}")
        base = dict(
            out=root, owner="test", runner=launcher,
            runner_sha256=campaign.sha(launcher), receipt=receipt,
            receipt_sha256=campaign.sha(receipt), python="python3",
            image="a"*64, commit="b"*40, priority=1, lease_root=root,
            calibration_rival=None, calibration_plan=None,
            calibration_plan_sha256=None, retained_image=False,
            register_core_version=True, armed=True)
        base.update(extra)
        return SimpleNamespace(**base)

    def test_held_slot_defers_before_any_grant(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for extra in ({}, {"register_core_version": False, "register_calibration_version": True,
                               "pregrant_wait_seconds": 0}):
                args = self._args(root, **extra)
                with patch.object(campaign.runner, "parallel_slot_path", return_value=root/"grant"), \
                        patch.object(campaign, "check_manifest", return_value={}), \
                        patch.object(campaign.subprocess, "run", return_value=SimpleNamespace(returncode=0)), \
                        patch.object(campaign, "retained_watchdog_refusal", return_value=None), \
                        patch.object(campaign, "wait_pregrant_capacity", return_value=None), \
                        patch.object(campaign, "take_hold", return_value=None), \
                        patch.object(campaign, "issue_grant") as issue:
                    case = "R%03d" % len(extra)
                    row = campaign.run_one(args, case, {})
                self.assertEqual(row["status"], "pregrant_capacity_deferred")
                self.assertEqual(row["pregrant_reason"], campaign.HOLD_REASON)
                issue.assert_not_called()
                self.assertFalse((root/case/"request.json").exists())

    def test_hold_spans_grant_and_child_then_drops(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            args = self._args(root)
            seen = []
            def child(argv, **kw):
                if "--armed" in argv:
                    seen.append(campaign.live_holds(root, []))
                return SimpleNamespace(returncode=0)
            with patch.object(campaign.runner, "parallel_slot_path", return_value=root/"grant"), \
                    patch.object(campaign, "check_manifest", return_value={}), \
                    patch.object(campaign.subprocess, "run", side_effect=child), \
                    patch.object(campaign, "retained_watchdog_refusal", return_value=None), \
                    patch.object(campaign, "capacity_hint", return_value=True), \
                    patch.object(campaign, "terminal_summary_valid", return_value=True), \
                    patch.object(campaign.resource_pool, "_create"), \
                    patch.object(campaign, "sha", side_effect=lambda p: (
                        args.runner_sha256 if Path(p) == args.runner else
                        args.receipt_sha256 if Path(p) == args.receipt else "0"*64)), \
                    patch.object(campaign, "issue_grant") as issue:
                row = campaign.run_one(args, "R009", {})
            issue.assert_called_once()
            self.assertEqual(seen, [1])
            self.assertEqual(row["status"], "controller_terminal")
            self.assertEqual(campaign.live_holds(root, []), 0)

    def test_retry_loop_waits_through_cooperative_hold(self):
        rows = [{"case": "R1", "status": "pregrant_capacity_deferred", "returncode": 2,
                 "pregrant_reason": campaign.HOLD_REASON},
                {"case": "R1", "status": "controller_terminal", "returncode": 0}]
        attempts = []
        def worker(a, case, contract, attempt=0):
            attempts.append(attempt)
            return rows[len(attempts) - 1]
        a = SimpleNamespace(admission_wait_seconds=60, armed=True, lease_root=Path("/nonexistent"))
        row = campaign.run_calibration_with_retry(
            a, "R1", {}, worker=worker, hint=lambda r: True, sleep=lambda s: None,
            maintenance=lambda r: False)
        self.assertEqual(row["status"], "controller_terminal")
        self.assertEqual(attempts, [0, 1])


class DeadClaimSweepTests(unittest.TestCase):
    def setUp(self):
        campaign._last_dead_claim_sweep[0] = None

    def conf(self, tmp):
        root = Path(tmp)
        (root / "storage.conf").write_text(
            '[storage]\ndriver = "overlay"\ngraphroot = "/x/store"\n')
        return root

    def test_sweeps_with_configured_graphroot_and_logs_recoveries(self):
        import io
        with tempfile.TemporaryDirectory() as tmp:
            root = self.conf(tmp)
            calls = []

            def sweep(r, *, graphroot, storage_sha):
                calls.append((r, graphroot, len(storage_sha)))
                return [{"state": "recovered", "lease": "L"},
                        {"state": "refused", "claim": "c", "reason": "x"}]
            log = io.StringIO()
            rows = campaign.recover_dead_claims(root, log, sweep=sweep)
            self.assertEqual(calls, [(root, "/x/store", 64)])
            self.assertEqual(len(rows), 2)
            self.assertIn("DEAD_CLAIM_SWEEP", log.getvalue())
            self.assertIn('"recovered"', log.getvalue())

    def test_never_raises(self):
        with tempfile.TemporaryDirectory() as tmp:
            def boom(*args, **kwargs):
                raise campaign._GuardExceeded("parallel_claim_unreadable")
            rows = campaign.recover_dead_claims(self.conf(tmp), sweep=boom)
            self.assertEqual(rows, [{"state": "refused",
                                     "reason": "parallel_claim_unreadable"}])
            rows = campaign.recover_dead_claims(Path(tmp) / "missing", sweep=boom)
            self.assertEqual(rows[0]["state"], "refused")

    def test_polling_callers_are_throttled(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = self.conf(tmp)
            calls = []
            sweep = lambda r, **kw: calls.append(r) or []
            clock = [100.0]
            tick = lambda: clock[0]
            campaign.recover_dead_claims(root, force=False, sweep=sweep, monotonic=tick)
            clock[0] += 10
            campaign.recover_dead_claims(root, force=False, sweep=sweep, monotonic=tick)
            self.assertEqual(len(calls), 1)
            clock[0] += campaign.DEAD_CLAIM_SWEEP_SECONDS
            campaign.recover_dead_claims(root, force=False, sweep=sweep, monotonic=tick)
            campaign.recover_dead_claims(root, sweep=sweep, monotonic=tick)
            self.assertEqual(len(calls), 3)
