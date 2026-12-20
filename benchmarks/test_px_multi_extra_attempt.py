"""Intent 025 v2 multi-extra-attempt authorization chain.

Attempt 3 keeps the v1 authorization. Attempts 4 and 5 use separate v2
documents that bind the prior consumed authorization, its dispatch marker, its
terminal receipt and every preserved attempt. A newer grant supersedes an
older one for dispatch but never rewrites history. Five grants are the bound.

Every test works on a sandbox PX root; none reads or writes a live pool.
"""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from assembler_bench import px_cohort_ingest as ingest
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_retry_authorization as auth
from assembler_bench import px_supervisor as sup

GUARD = {"benchmarks/assembler_bench/exploratory_space.py": "1" * 64}
ARM = {"tool_id": "minia", "cohort": "physical", "alias": "PX-R001",
       "input_sha256": {"R1": "a" * 64, "R2": "b" * 64},
       "source_commit": "c" * 40, "adapter_commit": "d" * 40,
       "image_sha256": "e" * 64}


def _plan(root):
    registry = root / "registry.json"
    registry.write_text("{}")
    tool = {"id": ARM["tool_id"], "source_commit": ARM["source_commit"],
            "adapter_commit": ARM["adapter_commit"],
            "image_sha256": ARM["image_sha256"]}
    from types import SimpleNamespace
    source = SimpleNamespace(
        validate=lambda **_: {("physical", ARM["alias"]): ARM["input_sha256"]},
        cases=lambda cohort: ([SimpleNamespace(alias=ARM["alias"])]
                              if cohort == "physical" else []))
    with patch.object(sched, "_tool_rows", return_value=(
            {"policy": {"frozen_seven_manifest_sha256": "f" * 64}}, [tool])), \
            patch.object(sched, "remap_candidates", return_value=([], None)):
        return sched.build_plan(registry, source, root)


class ChainFixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        guard = patch.object(auth.guard_source, "verify", return_value=GUARD)
        guard.start()
        self.addCleanup(guard.stop)

    def fail(self, attempt, reason="identity_lost"):
        sched.record_outcome(self.root, ARM, None, "failure",
                             failure_reason=reason,
                             runner_receipt_sha256=f"{attempt:064x}")

    def succeed(self, attempt):
        output = self.root / "outputs" / "minia-PX-R001"
        output.mkdir(parents=True, exist_ok=True)
        final = output / sched.MAX_ARTIFACT
        final.write_text("MAX,seed,region,count\n")
        sched.record_outcome(self.root, ARM, final, "success", seconds=1.5)

    def three_grants(self, *, third="failure"):
        self.fail(1)
        self.fail(2)
        auth.authorize(self.root, ARM)
        auth.claim(self.root, ARM)
        if third == "failure":
            self.fail(3)
        elif third == "success":
            self.succeed(3)
        else:
            self.fail(3, reason="observed_rss_limit")

    def mint_four(self):
        path, digest = auth.authorize_next(self.root, ARM)
        self.assertEqual(path.name, "minia-physical-PX-R001.attempt-004.json")
        return path, digest

    def record_four(self):
        path, digest = self.mint_four()
        auth.claim_attempt(self.root, ARM, 4)
        self.fail(4)
        return path, digest


class ChainMintTests(ChainFixture):
    def test_attempt4_mint_does_not_consume_the_grant(self):
        self.three_grants()
        before = sched.verify_receipt(self.root, ARM)
        path, digest = self.mint_four()
        self.assertEqual(before, sched.verify_receipt(self.root, ARM))
        self.assertFalse(auth.dispatch_path_for(self.root, ARM, 4).exists())
        self.assertEqual(json.loads(path.read_bytes())["attempt"], 4)
        self.assertEqual(json.loads(path.read_bytes())["authorization_sha256"],
                         digest)
        self.assertEqual(auth.verify_for_attempt(self.root, ARM, 4)[
            "authorization_sha256"], digest)

    def test_attempt4_mint_is_idempotent(self):
        self.three_grants()
        path, digest = self.mint_four()
        first = path.read_bytes()
        self.assertEqual(auth.authorize_next(self.root, ARM), (path, digest))
        self.assertEqual(path.read_bytes(), first)

    def test_attempt4_binds_prior_consumed_v1_grant(self):
        self.three_grants()
        record = json.loads(self.mint_four()[0].read_bytes())
        self.assertEqual(record["schema"], auth.SCHEMA_V2)
        self.assertEqual(record["procedure"], {"intent": "025", "max_grants": 5})
        self.assertEqual(record["prior_receipt_sha256"],
                         sched.sha256_file(sched.receipt_path(self.root, ARM)))
        self.assertEqual(sorted(record["preserved_attempt_sha256"]),
                         ["1", "2", "3"])
        chain = record["prior_extra_grants"]
        self.assertEqual([entry["attempt"] for entry in chain], [3])
        self.assertEqual(chain[0]["authorization_sha256"],
                         auth.verify_spent(self.root, ARM)["authorization_sha256"])
        self.assertEqual(chain[0]["dispatch_file_sha256"],
                         sched.sha256_file(auth.dispatch_path(self.root, ARM)))

    def test_attempt4_refuses_without_a_consumed_v1_pair(self):
        self.three_grants()
        auth.dispatch_path(self.root, ARM).unlink()
        with self.assertRaises(ValueError):
            self.mint_four()
        self.assertFalse(auth.authorization_path_for(self.root, ARM, 4).exists())

    def test_attempt4_refuses_changed_v1_marker_bytes(self):
        self.three_grants()
        marker = auth.dispatch_path(self.root, ARM)
        marker.write_bytes(marker.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "marker does not bind"):
            self.mint_four()

    def test_attempt4_refuses_a_measured_attempt3(self):
        self.three_grants(third="success")
        with self.assertRaisesRegex(ValueError, "only a harness fault"):
            self.mint_four()

    def test_attempt4_refuses_an_assembler_failure(self):
        self.three_grants(third="assembler")
        with self.assertRaisesRegex(ValueError, "only a harness fault"):
            self.mint_four()

    def test_attempt4_refuses_missing_preserved_attempt(self):
        self.three_grants()
        sched.attempt_path(self.root, ARM, 2).unlink()
        with self.assertRaises(ValueError):
            self.mint_four()

    def test_attempt5_requires_the_attempt4_pair(self):
        self.three_grants()
        self.record_four()
        marker = auth.dispatch_path_for(self.root, ARM, 4)
        original = marker.read_bytes()
        marker.unlink()
        with self.assertRaises(ValueError):
            auth.authorize_next(self.root, ARM)
        self.assertFalse(auth.authorization_path_for(self.root, ARM, 5).exists())
        marker.write_bytes(original)
        path, _ = auth.authorize_next(self.root, ARM)
        self.assertEqual(path.name, "minia-physical-PX-R001.attempt-005.json")
        record = json.loads(path.read_bytes())
        self.assertEqual([entry["attempt"] for entry in record["prior_extra_grants"]],
                         [3, 4])
        self.assertEqual(sorted(record["preserved_attempt_sha256"]),
                         ["1", "2", "3", "4"])

    def test_sixth_grant_is_unrepresentable(self):
        self.three_grants()
        self.record_four()
        auth.authorize_next(self.root, ARM)
        auth.claim_attempt(self.root, ARM, 5)
        self.fail(5)
        with self.assertRaisesRegex(ValueError, "procedure grant bound reached"):
            auth.authorize_next(self.root, ARM)
        with self.assertRaises(ValueError):
            auth.authorization_path_for(self.root, ARM, 6)
        self.assertTrue(sched._receipt_accepted(
            sched.verify_receipt(self.root, ARM)))

    def test_attempt4_history_survives_attempt5(self):
        self.three_grants()
        self.record_four()
        auth.authorize_next(self.root, ARM)
        auth.claim_attempt(self.root, ARM, 5)
        self.fail(5)
        self.assertEqual(auth.verify_spent_attempt(
            self.root, ARM, 4)["attempt"], 4)
        self.assertEqual(auth.verify_spent_attempt(
            self.root, ARM, 5)["attempt"], 5)
        # Recorded guard fields are historical; no live guard is consulted.
        with patch.object(auth.guard_source, "verify",
                          side_effect=AssertionError("live guard accessed")):
            self.assertTrue(auth.verify_spent_attempt(self.root, ARM, 4))

    def test_changed_attempt4_marker_invalidates_attempt5(self):
        self.three_grants()
        self.record_four()
        auth.authorize_next(self.root, ARM)
        marker = auth.dispatch_path_for(self.root, ARM, 4)
        marker.write_bytes(marker.read_bytes() + b" ")
        with self.assertRaises(ValueError):
            auth.verify_spent_attempt(self.root, ARM, 5)

    def test_existing_v1_bytes_remain_byte_identical(self):
        self.three_grants()
        v1 = auth.authorization_path(self.root, ARM)
        marker = auth.dispatch_path(self.root, ARM)
        before = (v1.read_bytes(), marker.read_bytes())
        self.mint_four()
        auth.claim_attempt(self.root, ARM, 4)
        self.assertEqual((v1.read_bytes(), marker.read_bytes()), before)


class ChainDispatchTests(ChainFixture):
    def test_attempt4_claim_writes_v2_marker_and_second_claim_refuses(self):
        self.three_grants()
        path, digest = self.mint_four()
        marker = auth.claim_attempt(self.root, ARM, 4)
        data = json.loads(marker.read_bytes())
        self.assertEqual(data["schema"], auth.DISPATCH_SCHEMA_V2)
        self.assertEqual(data["attempt"], 4)
        self.assertEqual(data["authorization_sha256"], digest)
        self.assertEqual(data["authorization_file_sha256"],
                         sched.sha256_file(path))
        self.assertEqual(data["prior_dispatch_file_sha256"],
                         sched.sha256_file(auth.dispatch_path(self.root, ARM)))
        self.assertIsNone(auth.verify_for_attempt(self.root, ARM, 4))
        with self.assertRaisesRegex(ValueError, "already consumed"):
            auth.claim_attempt(self.root, ARM, 4)
        self.assertEqual(auth.verify_spent_attempt(self.root, ARM, 4)[
            "authorization_sha256"], digest)

    def test_attempt4_receipt_without_consumed_marker_is_rejected(self):
        self.three_grants()
        self.mint_four()
        with self.assertRaisesRegex(ValueError, "consumed authorization"):
            self.fail(4)

    def test_attempt3_verify_is_superseded_but_spent_readback_passes(self):
        self.three_grants()
        spent = auth.verify_spent(self.root, ARM)
        self.mint_four()
        self.assertIsNone(auth.verify(self.root, ARM))
        self.assertEqual(auth.verify_spent(self.root, ARM), spent)
        with self.assertRaisesRegex(ValueError, "already consumed"):
            auth.claim(self.root, ARM)

    def test_attempt4_marker_tamper_is_refused(self):
        self.three_grants()
        self.mint_four()
        marker = auth.claim_attempt(self.root, ARM, 4)
        data = json.loads(marker.read_bytes())
        marker.write_text(json.dumps({**data, "attempt": 5}))
        with self.assertRaisesRegex(ValueError, "does not bind"):
            auth.verify_spent_attempt(self.root, ARM, 4)

    def test_attempt3_archive_is_pinned_across_attempt4(self):
        self.three_grants()
        archive = (self.root / "outputs" / "attempts" / "minia-PX-R001.attempt-003")
        archive.mkdir(parents=True)
        (archive / "kept.txt").write_text("history\n")
        before = (archive / "kept.txt").read_bytes()
        self.assertFalse(auth.pinned_by_chain(self.root, ARM, 3))
        self.mint_four()
        self.assertTrue(auth.pinned_by_chain(self.root, ARM, 3))
        self.assertEqual((archive / "kept.txt").read_bytes(), before)


class ChainCliTests(ChainFixture):
    def run_cli(self, *argv):
        import io
        from contextlib import redirect_stdout
        from assembler_bench import px_retry_cli as cli
        stream = io.StringIO()
        with redirect_stdout(stream):
            code = cli.main(list(argv))
        return code, json.loads(stream.getvalue())

    def test_cli_mints_and_verifies_without_consuming(self):
        self.three_grants()
        base = ("--root", str(self.root),
                "--receipt-id", "minia-physical-PX-R001")
        code, report = self.run_cli("authorize-next", *base)
        self.assertEqual(code, 0)
        self.assertEqual(report["authorization"],
                         str(auth.authorization_path_for(self.root, ARM, 4)))
        code, report = self.run_cli("verify-next", *base)
        self.assertEqual(code, 0)
        self.assertEqual(report["authorization_sha256"],
                         json.loads(auth.authorization_path_for(
                             self.root, ARM, 4).read_bytes())["authorization_sha256"])
        self.assertFalse(auth.dispatch_path_for(self.root, ARM, 4).exists())

    def test_cli_verify_spent_refuses_before_claim(self):
        self.three_grants()
        self.mint_four()
        base = ("--root", str(self.root),
                "--receipt-id", "minia-physical-PX-R001", "--attempt", "4")
        code, _ = self.run_cli("verify-spent", *base)
        self.assertEqual(code, 2)
        auth.claim_attempt(self.root, ARM, 4)
        code, report = self.run_cli("verify-spent", *base)
        self.assertEqual(code, 0)
        self.assertTrue(report["authorization_sha256"])


class ChainPlanTests(ChainFixture):
    def test_attempt3_harness_fault_without_grant_is_blocked_not_completed(self):
        self.three_grants()
        plan = _plan(self.root)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"]), (0, 0))
        self.assertEqual(plan["blocked"][0]["reason"], "retry_grant_missing")
        self.assertEqual(plan["blocked"][0]["attempt"], 3)

    def test_attempt3_harness_fault_with_grant_is_pending(self):
        self.three_grants()
        self.mint_four()
        plan = _plan(self.root)
        self.assertEqual((plan["accepted_arms"], plan["pending_arms"],
                          plan["blocked_arms"]), (0, 1, 0))

    def test_attempt5_harness_fault_reaches_p5(self):
        self.three_grants()
        self.record_four()
        auth.authorize_next(self.root, ARM)
        auth.claim_attempt(self.root, ARM, 5)
        self.fail(5)
        plan = _plan(self.root)
        self.assertEqual((plan["accepted_arms"], plan["blocked_arms"]), (1, 0))


class ChainSupervisorTests(ChainFixture):
    def _supervisor(self):
        (self.root / "registry.json").write_text("{}")
        (self.root / "baseline.json").write_text("{}")
        source = MagicMock()
        source.case.return_value = object()
        runner = MagicMock(return_value={"outcome": "success"})
        return sup.BackgroundSupervisor(
            self.root / "registry.json", self.root / "baseline.json",
            source, self.root, runner), runner

    def test_attempt3_without_grant_defers_and_never_completes(self):
        self.three_grants()
        supervisor, runner = self._supervisor()
        completed = []
        self.assertEqual(supervisor._run_arm(ARM, {}, completed), "deferred")
        self.assertEqual(completed, [])
        runner.assert_not_called()

    def test_attempt4_dispatch_claims_before_spawn(self):
        self.three_grants()
        self.mint_four()
        supervisor, runner = self._supervisor()
        marker = auth.dispatch_path_for(self.root, ARM, 4)
        order = []

        def spawn(*_args, **_kwargs):
            order.append("runner")
            self.assertTrue(marker.is_file())
            return {"outcome": "success"}

        runner.side_effect = spawn
        completed = []
        with patch.object(sched, "admit_arm"), \
                patch.object(sched, "write_resource"), \
                patch.object(sched, "write_checkpoint"), \
                patch.object(supervisor, "_record",
                           return_value={"outcome": "success", "attempt": 4}), \
                patch.object(supervisor, "_posthoc"), \
                patch.object(supervisor, "_retire_terminal"):
            self.assertIsNone(supervisor._run_arm(
                ARM, {}, completed, retry_prepared=True))
        self.assertEqual(order, ["runner"])
        self.assertEqual(completed, [sched.receipt_id(ARM)])
        self.assertTrue(marker.is_file())


class ChainIngestTests(ChainFixture):
    def test_success_at_attempt4_supersedes_attempt3_failure_with_history(self):
        self.three_grants()
        self.mint_four()
        auth.claim_attempt(self.root, ARM, 4)
        self.succeed(4)
        receipt = sched.verify_receipt(self.root, ARM)
        record = auth.verify_spent_for_receipt(self.root, ARM, receipt)
        existing = {"outcome": "failure", "failure_reason": "identity_lost",
                    "source_commit": ARM["source_commit"],
                    "adapter_commit": ARM["adapter_commit"],
                    "image_sha256": ARM["image_sha256"],
                    "input_sha256": ARM["input_sha256"]}
        case = {"outcome": "success", "attempt": 4,
                "retry_authorization_sha256": record["authorization_sha256"],
                "source_commit": ARM["source_commit"],
                "adapter_commit": ARM["adapter_commit"],
                "image_sha256": ARM["image_sha256"],
                "input_sha256": ARM["input_sha256"]}
        self.assertTrue(ingest._authorized_supersession(
            self.root, receipt, existing, case))
        wrong = dict(case, retry_authorization_sha256="0" * 64)
        self.assertFalse(ingest._authorized_supersession(
            self.root, receipt, existing, wrong))
        scientific = dict(existing, failure_reason="observed_rss_limit")
        self.assertFalse(ingest._authorized_supersession(
            self.root, receipt, scientific, case))


if __name__ == "__main__":
    unittest.main()
