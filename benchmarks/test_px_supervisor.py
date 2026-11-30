"""Adversarial proofs that the PX supervisor stays inert until handoff."""
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import exploratory_policy
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_guard_source as guard_source
from assembler_bench import px_retry_authorization as authz
from assembler_bench import px_supervisor as sup

ROOT = Path(__file__).resolve().parents[1]
GUARD_FIXTURE = ROOT / "benchmarks" / "fixtures" / "px_guard_pins"
REGISTRY = ROOT / "benchmarks/assembler_bench/exploratory_candidates.json"
TOOLS = ("skesa", "minia")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    return path


def cases_for(cohort, r1, r2):
    ids = [f"P{i:03d}" if cohort == "physical" else f"S{i:03d}"
           for i in range(1, sched.EXPECTED_COUNTS[cohort] + 1)]
    canonical = sched.canonical_aliases(ids, cohort)
    return [sched.CasePair(sid, canonical[sid], cohort, r1, r2) for sid in ids]


class SupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.px = self.root / "px"
        self.px.mkdir()
        self.r1 = self.root / "secret-R1.fastq.gz"
        self.r2 = self.root / "secret-R2.fastq.gz"
        self.r1.write_bytes(b"@secret\nACGT\n+\n!!!!\n")
        self.r2.write_bytes(b"@secret\nTGCA\n+\n!!!!\n")
        self.out = self.root / "conseq.csv"
        self.out.write_bytes(b"consensus\n")
        self.policy = patch.object(exploratory_policy, "PROVENANCE_ROOT", self.root)
        self.policy.start()
        self.addCleanup(self.policy.stop)
        # Real admission behaviour is proved in test_px_cohort_scheduler; here
        # the supervisor is exercised with a deterministic admitted decision.
        self.admission = patch("assembler_bench.exploratory_space.admit_reserve",
                               return_value={"incremental_bytes": 0,
                                             "free_bytes": 100 * 1024**3,
                                             "admitted_reservation_bytes": 1024**3})
        self.admission.start()
        self.addCleanup(self.admission.stop)

    def source(self):
        return sched.CohortSource(cases_for("physical", self.r1, self.r2),
                                  cases_for("synthetic", self.r1, self.r2))

    def registry(self, tools=TOOLS):
        data = json.loads(REGISTRY.read_text())
        promotions = {}
        for tool in tools:
            item = next(x for x in data["candidates"] if x["id"] == tool)
            receipt = {
                "schema": "ivanka.exploratory.image.receipt.v1",
                "tool_id": tool, "source_commit": item["source_commit"],
                "adapter_commit": data["adapter_branch_commits"][tool],
                "image_sha256": "b" * 64, "qualifying": False,
                "native_binary_sha256": "a" * 64}
            path = write_json(self.root / "receipts" / (tool + ".json"), receipt)
            pilot_receipt = {
                "schema": "ivanka.exploratory.pilot.receipt.v1",
                "tool_id": tool, "source_commit": item["source_commit"],
                "adapter_commit": data["adapter_branch_commits"][tool],
                "image_sha256": "b" * 64, "qualifying": False,
                "physical": {"source_input_sha256": "c" * 64, "status": "success"},
                "synthetic": {"source_input_sha256": "d" * 64, "status": "success"}}
            pilot_path = write_json(
                self.root / "receipts" / (tool + "-pilot.json"), pilot_receipt)
            promotions[tool] = {
                "status": "pilot", "image_sha256": "b" * 64,
                "image_evidence": {"path": str(path), "sha256": sha(path)},
                "pilot_evidence": {"path": str(pilot_path),
                                   "sha256": sha(pilot_path)}}
        for tool, changes in promotions.items():
            item = next(x for x in data["candidates"] if x["id"] == tool)
            item.update(changes)
        return write_json(self.root / "registry.json", data)

    def baseline(self):
        return write_json(self.root / "baseline.json", {
            "schema": "ivanka.exploratory.storage-baseline.v1",
            "root": str(self.px), "image_store": str(self.px),
            "workspace": str(self.root), "base_store_bytes": 0,
            "frozen_manifest_sha256":
                "9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f",
            "active_job": None})

    def supervisor(self, runner, registry=None):
        def diagnostics(root, arm, case, receipt):
            sched.verify_receipt(root, arm)
            sched.write_resource(root, arm, receipt)
        return sup.BackgroundSupervisor(registry or self.registry(), self.baseline(),
                                        self.source(), self.px, runner,
                                        diagnostics=diagnostics)

    def fake_runner(self, calls, stop_after=None):
        seen = {"n": 0}

        def runner(arm, case, *, reserve_bytes):
            calls.append(sched.receipt_id(arm))
            seen["n"] += 1
            if stop_after is not None and seen["n"] >= stop_after:
                (self.px / sup.STOP_FILE).write_text("stop\n")
            return {"outcome": "success", "output_path": self.out,
                    "alias": arm["alias"], "cohort": arm["cohort"],
                    "input_sha256": arm["input_sha256"],
                    "seconds": 1.0, "peak_rss": 1_000_000,
                    "runner_receipt_sha256": "c" * 64}
        return runner

    def handoff_all(self, registry):
        for tool in TOOLS:
            sup.make_handoff(self.px, registry, tool)

    def test_supervisor_cannot_start_unarmed(self):
        calls = []
        with self.assertRaisesRegex(sup.HandoffRequired, "inert"):
            self.supervisor(self.fake_runner(calls)).start()
        self.assertEqual(calls, [])

    def test_supervisor_cannot_start_without_verified_handoff(self):
        calls = []
        with self.assertRaisesRegex(sup.HandoffRequired, "handoff"):
            self.supervisor(self.fake_runner(calls)).start(armed=True)
        self.assertEqual(calls, [])

    def test_unpinned_tool_cannot_be_handed_off(self):
        data = json.loads(REGISTRY.read_text())
        registry = write_json(self.root / "raw.json", data)
        with self.assertRaisesRegex(sup.HandoffRequired, "proof"):
            sup.make_handoff(self.px, registry, "skesa")

    def test_remap_only_start_when_no_ordinary_handoff(self):
        registry = self.registry(tools=TOOLS)
        calls = []
        supervisor = self.supervisor(self.fake_runner(calls), registry)
        plan = sched.build_plan(registry, self.source(), self.px)
        arm = dict(plan["pending"][0], tool_id=sched.REMAP_TOOL_ID, alias="R001")

        def remap_runner(arm, case, *, global_stop_path):
            return {"outcome": "success"}

        remap_runner.ready = lambda: True
        supervisor.remap_runner = remap_runner
        with patch.object(sched, "resume", return_value=[arm]):
            result = supervisor.start(armed=True)
        self.assertTrue(any(c.startswith("micall-remap-")
                            for c in result["completed"]))

    def test_image_receipt_alone_cannot_assert_tests_passed(self):
        registry = self.registry()
        data = json.loads(registry.read_text())
        item = next(x for x in data["candidates"] if x["id"] == "skesa")
        item.pop("pilot_evidence")
        item["status"] = "image-pinned"
        image_only = write_json(self.root / "image-only.json", data)
        with self.assertRaisesRegex(sup.HandoffRequired, "two-cohort pilot"):
            sup.make_handoff(self.px, image_only, "skesa")

    def test_tampered_handoff_never_enables_execution(self):
        calls = []
        registry = self.registry()
        self.handoff_all(registry)
        path = sup.handoff_path(self.px, "skesa")
        record = json.loads(path.read_text())
        record["agent"] = "someone-else"
        path.write_text(json.dumps(record))
        # A tampered tool is skipped; unrelated certified tools still run.
        result = self.supervisor(self.fake_runner(calls, stop_after=1),
                                 registry).start(armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertTrue(calls)
        self.assertTrue(all(not call.startswith("skesa-") for call in calls))

    def test_resume_skips_terminal_receipts_and_balances_tools(self):
        registry = self.registry()
        self.handoff_all(registry)
        calls = []
        first = self.supervisor(self.fake_runner(calls, stop_after=2),
                                registry).start(armed=True)
        self.assertEqual(first["completed"], [
            "skesa-physical-PX-R001", "minia-physical-PX-R001"])
        self.assertEqual(first["status"], "stopped")
        (self.px / sup.STOP_FILE).unlink()
        second = self.supervisor(self.fake_runner(calls, stop_after=2),
                                 registry).start(armed=True)
        self.assertEqual(second["completed"][:2], [
            "skesa-synthetic-PX-H001", "minia-synthetic-PX-H001"])
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[:4], [
            "skesa-physical-PX-R001", "minia-physical-PX-R001",
            "skesa-synthetic-PX-H001", "minia-synthetic-PX-H001"])

    def test_retry_resume_reuses_only_empty_canonical_output(self):
        registry = self.registry()
        self.handoff_all(registry)
        plan = sched.build_plan(registry, self.source(), self.px)
        arm = next(iter(sup.balanced_pending(plan, sched.resume(plan, self.px))))
        original = sched.record_outcome(
            self.px, arm, None, "failure", failure_reason="identity_lost",
            runner_receipt_sha256="b" * 64)
        output = self.px / "outputs" / (arm["tool_id"] + "-" + arm["alias"])
        archive = output.parent / "attempts" / (output.name + ".attempt-001")
        archive.mkdir(parents=True)
        (archive / "original.log").write_bytes(b"original failure evidence")
        output.mkdir()
        calls = []
        result = self.supervisor(self.fake_runner(calls, stop_after=1),
                                 registry).start(armed=True)
        self.assertEqual(calls, [sched.receipt_id(arm)])
        self.assertEqual(result["completed"], calls)
        self.assertEqual(sched.verify_receipt(self.px, arm)["attempt"], 2)
        self.assertEqual(json.loads(sched.attempt_path(
            self.px, arm, 1).read_bytes()), original)
        self.assertEqual((archive / "original.log").read_bytes(),
                         b"original failure evidence")

    def test_retry_resume_refuses_nonempty_or_symlink_conflict(self):
        arm = {"tool_id": "skesa", "alias": "PX-R001"}
        output = self.px / "outputs" / "skesa-PX-R001"
        archive = output.parent / "attempts" / (output.name + ".attempt-001")
        archive.mkdir(parents=True)
        (archive / "original.log").write_bytes(b"original")
        output.mkdir()
        (output / "partial.log").write_bytes(b"partial retry")
        supervisor = self.supervisor(self.fake_runner([]))
        with self.assertRaisesRegex(ValueError, "already preserved"):
            supervisor._preserve_attempt(arm, 1)
        self.assertEqual((output / "partial.log").read_bytes(), b"partial retry")
        self.assertEqual((archive / "original.log").read_bytes(), b"original")
        (output / "partial.log").unlink()
        output.rmdir()
        output.symlink_to(archive, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symbolic link"):
            supervisor._preserve_attempt(arm, 1)
        self.assertEqual((archive / "original.log").read_bytes(), b"original")

    def test_balanced_dispatch_catches_up_and_preserves_plan_digest(self):
        registry = self.registry()
        plan = sched.build_plan(registry, self.source(), self.px)
        # SKESA is 120 arms ahead of Minia, like the live PX campaign.
        for arm in plan["pending"][:120]:
            self.assertEqual(arm["tool_id"], "skesa")
            sched.record_outcome(self.px, arm, self.out, "success",
                                 seconds=1.0, peak_rss=100,
                                 runner_receipt_sha256="c" * 64)
        plan = sched.build_plan(registry, self.source(), self.px)
        digest = sched._plan_digest(plan)
        pending = sched.resume(plan, self.px)
        ordered = list(sup.balanced_pending(plan, pending))
        self.assertEqual([sched.receipt_id(a) for a in ordered[:4]], [
            "minia-physical-PX-R001", "minia-synthetic-PX-H001",
            "minia-synthetic-PX-H002", "minia-synthetic-PX-H003"])
        self.assertEqual(len(ordered), len(pending))
        self.assertEqual({sched.receipt_id(a) for a in ordered},
                         {sched.receipt_id(a) for a in pending})
        # Every selection minimizes aggregate completion across both cohorts
        # first, then the exact per-cohort fraction within that tool.
        from collections import Counter
        from fractions import Fraction
        counts = Counter((a["cohort"], a["tool_id"]) for a in pending)
        total = sum(plan["expected_counts"].values())
        for arm in ordered:
            key = (arm["cohort"], arm["tool_id"])
            tool = key[1]
            aggregate = lambda t: Fraction(sum(
                plan["expected_counts"][c] - counts[(c, t)]
                for c in sched.COHORTS), total)
            fraction = lambda k: Fraction(
                plan["expected_counts"][k[0]] - counts[k],
                plan["expected_counts"][k[0]])
            tools = {k[1] for k in counts if counts[k]}
            self.assertEqual(aggregate(tool), min(aggregate(t) for t in tools))
            cohorts = {k[0] for k in counts if counts[k] and k[1] == tool}
            self.assertEqual(fraction(key),
                             min(fraction((c, tool)) for c in cohorts))
            counts[key] -= 1
        self.assertEqual(sched._plan_digest(plan), digest)

    def test_catchup_first_priority_at_parity_and_no_starvation(self):
        tools = ["minia", "unicycler", "savage-denovo", "micall-remap", "skesa"]
        counts = {"minia": 2, "unicycler": 5, "savage-denovo": 5,
                  "micall-remap": 4, "skesa": 3}
        plan = {"tools": tools}
        pending = [{"tool_id": tool, "cohort": cohort, "alias": str(i)}
                   for cohort in sched.COHORTS for tool in tools
                   for i in range(counts[tool])]
        ordered = list(sup.balanced_pending(plan, pending))
        self.assertCountEqual(ordered, pending)
        self.assertEqual([a["tool_id"] for a in ordered[:5]],
                         ["unicycler", "savage-denovo", "unicycler",
                          "savage-denovo", "micall-remap"])
        self.assertEqual({a["cohort"] for a in ordered[:sum(counts.values())]},
                         {"physical", "synthetic"})
        for cohort in sched.COHORTS:
            remaining = counts.copy()
            for arm in (x for x in ordered if x["cohort"] == cohort):
                tool = arm["tool_id"]
                self.assertEqual(remaining[tool], max(remaining.values()))
                if any(remaining[t] == remaining[tool]
                       for t in sup.PRIORITY_PX_TOOLS):
                    self.assertIn(tool, sup.PRIORITY_PX_TOOLS)
                remaining[tool] -= 1
            self.assertTrue(all(n == 0 for n in remaining.values()))
            for tool in tools:
                self.assertEqual([x["alias"] for x in ordered
                                  if x["tool_id"] == tool and x["cohort"] == cohort],
                                 [str(i) for i in range(counts[tool])])

    def test_live_physical_backlog_cannot_starve_synthetic(self):
        tools = ["skesa", "minia", "unicycler", "savage-denovo", "micall-remap"]
        physical = {"skesa": 74, "minia": 91, "unicycler": 168,
                    "savage-denovo": 198, "micall-remap": 197}
        synthetic = {"skesa": 463, "minia": 464, "unicycler": 463,
                     "savage-denovo": 464, "micall-remap": 464}
        pending = [{"tool_id": t, "cohort": c, "alias": str(i)}
                   for c, counts in (("physical", physical),
                                     ("synthetic", synthetic))
                   for t in tools for i in range(counts[t])]
        order = list(sup.balanced_pending({"tools": tools}, pending))
        # Aggregate deficit dominates: SAVAGE (0) and remap (1 terminal) lead
        # in both cohorts, ahead of the ~107-125 complete ordinary tools.
        self.assertEqual({(a["tool_id"], a["cohort"]) for a in order[:9]},
                         {("savage-denovo", "physical"),
                          ("savage-denovo", "synthetic"),
                          ("micall-remap", "physical"),
                          ("micall-remap", "synthetic")})
        self.assertCountEqual(order, pending)

    def test_real_scale_catchup_then_fair_rounds(self):
        tools = ["minia", "unicycler", "savage-denovo", "micall-remap", "skesa"]
        remaining = {"minia": 94, "unicycler": 196, "savage-denovo": 198,
                     "micall-remap": 198, "skesa": 74}
        pending = [{"tool_id": tool, "cohort": "physical", "alias": str(i)}
                   for tool in tools for i in range(remaining[tool])]
        order = list(sup.balanced_pending({"tools": tools}, pending))
        self.assertEqual(len(order), len(pending))
        completed = {tool: 198 - n for tool, n in remaining.items()}
        ordinary_first = None
        for i, arm in enumerate(order):
            tool = arm["tool_id"]
            self.assertEqual(completed[tool], min(completed.values()))
            if tool not in sup.PRIORITY_PX_TOOLS and ordinary_first is None:
                ordinary_first = i
                self.assertEqual(completed["unicycler"], 105)
                self.assertEqual(completed["savage-denovo"], 105)
                self.assertEqual(completed["micall-remap"], 105)
            completed[tool] += 1
        self.assertIsNotNone(ordinary_first)
        self.assertEqual(set(completed.values()), {198})

    def test_missing_priority_arms_do_not_block_ordinary_px(self):
        plan = {"tools": ["minia", "savage-denovo", "unicycler", "micall-remap"]}
        ordinary = {"tool_id": "minia", "cohort": "physical", "alias": "R001"}
        ready = {"tool_id": "unicycler", "cohort": "physical", "alias": "R001"}
        self.assertEqual(list(sup.balanced_pending(plan, [ordinary, ready])),
                         [ready, ordinary])
        self.assertEqual(list(sup.balanced_pending(plan, [ordinary])), [ordinary])
        self.assertEqual(list(sup.balanced_pending(plan, [])), [])

    def test_live_deficit_ordering_unicycler_65_before_140_peers(self):
        """The 65/662 tool leads the ~140/662 peers; remap at 1 is ahead."""
        tools = ["minia", "skesa", "unicycler", "savage-denovo", "micall-remap"]
        # Immutable receipt-index terminals: (physical, synthetic) per tool.
        terminal = {"minia": (110, 34), "skesa": (106, 33),
                    "unicycler": (31, 34), "savage-denovo": (0, 0),
                    "micall-remap": (1, 0)}
        pending = [{"tool_id": t, "cohort": c, "alias": f"{t}-{c}-{i}"}
                   for t in tools for c in sched.COHORTS
                   for i in range(terminal[t][0 if c == "physical" else 1],
                                  sched.EXPECTED_COUNTS[c])]
        order = sup.balanced_pending({"tools": tools}, pending)
        self.assertIn(next(order)["tool_id"], ("savage-denovo", "micall-remap"))
        unicycler_seen = False
        for arm in order:
            if arm["tool_id"] == "unicycler":
                unicycler_seen = True
            if arm["tool_id"] in ("minia", "skesa"):
                self.assertTrue(
                    unicycler_seen,
                    "a 140-case peer must not overtake the 65-case Unicycler")
                break
        self.assertTrue(unicycler_seen)

    def test_remap_deferral_backfills_without_starving_others(self):
        """A deferred remap arm yields to real work, then is reconsidered once."""
        remap = {"tool_id": "micall-remap", "cohort": "physical", "alias": "R001"}
        ordinary = {"tool_id": "minia", "cohort": "physical", "alias": "R001"}
        pending = sup._Pending([remap, ordinary])
        pending.remap_state = {}
        order = sup.balanced_pending(
            {"tools": ["minia", "micall-remap"]}, pending)
        self.assertEqual(next(order), remap)
        pending.remap_state["feedback"] = (remap, "deferred")
        self.assertEqual(next(order), ordinary)
        pending.remap_state["feedback"] = (ordinary, "success")
        self.assertEqual(next(order), remap)
        pending.remap_state["feedback"] = (remap, "failed")
        with self.assertRaises(StopIteration):
            next(order)

    def test_eligibility_fingerprint_tracks_only_eligibility_inputs(self):
        registry = self.registry()
        before = sup.eligibility_fingerprint(self.px, registry)
        self.assertEqual(before, sup.eligibility_fingerprint(self.px, registry))
        # Per-arm receipts are arm evidence, not an eligibility input.
        write_json(self.px / "receipts" / "noise.json", {"n": 1})
        self.assertEqual(before, sup.eligibility_fingerprint(self.px, registry))
        sup.make_handoff(self.px, registry, "skesa")
        self.assertNotEqual(before, sup.eligibility_fingerprint(self.px, registry))

    def test_eligibility_fingerprint_survives_transient_read_race(self):
        registry = self.registry()
        before = sup.eligibility_fingerprint(self.px, registry)
        sup.make_handoff(self.px, registry, "skesa")
        with patch.object(Path, "read_bytes", side_effect=OSError("rename")):
            during = sup.eligibility_fingerprint(self.px, registry)
        self.assertIsInstance(during, str)
        after = sup.eligibility_fingerprint(self.px, registry)
        self.assertNotEqual(before, after)

    def test_eligibility_change_returns_replan_before_next_arm(self):
        registry = self.registry(tools=TOOLS)
        self.handoff_all(registry)
        calls = []
        inner = self.fake_runner(calls)

        def runner(arm, case, *, reserve_bytes):
            report = inner(arm, case, reserve_bytes=reserve_bytes)
            # A late handoff appears at the natural boundary after arm one.
            write_json(self.px / "handoff" / "savage-denovo.json", {})
            return report

        result = self.supervisor(runner, registry).start(armed=True)
        self.assertEqual(result["status"], "replan")
        self.assertEqual(len(calls), 1)

    def test_persisted_checkpoint_survives_registry_transition(self):
        registry = self.registry(tools=TOOLS)
        self.handoff_all(registry)
        calls = []
        self.supervisor(self.fake_runner(calls, stop_after=2),
                        registry).start(armed=True)
        self.assertEqual(len(calls), 2)
        self.assertTrue(sched.checkpoint_path(self.px).is_file())
        data = json.loads(registry.read_text())
        item = next(c for c in data["candidates"] if c["id"] == "minia")
        item.update(status="proposed", source_commit=None, image_sha256=None)
        item.pop("image_evidence", None)
        item.pop("pilot_evidence", None)
        revoked = write_json(self.root / "revoked.json", data)
        plan = sched.build_plan(revoked, self.source(), self.px)
        # A stale checkpoint is ignored; receipts remain the resume authority.
        pending = sched.resume(plan, self.px)
        self.assertTrue(all(a["tool_id"] != "minia" for a in pending))
        second = []
        result = self.supervisor(self.fake_runner(second, stop_after=2),
                                 revoked).start(armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertTrue(all("minia-" not in call for call in second))

    def test_changed_image_handoff_skips_tool_but_keeps_peers(self):
        registry = self.registry(tools=TOOLS)
        self.handoff_all(registry)
        handoff = json.loads((self.px / "handoff" / "skesa.json").read_text())
        handoff["image_sha256"] = "f" * 64
        write_json(self.px / "handoff" / "skesa.json", handoff)
        calls = []
        result = self.supervisor(self.fake_runner(calls, stop_after=2),
                                 registry).start(armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(calls, ["minia-physical-PX-R001",
                                 "minia-synthetic-PX-H001"])

    def test_admission_stop_prevents_any_dispatch(self):
        registry = self.registry()
        self.handoff_all(registry)
        calls = []
        with (patch.object(sched, "admit_arm",
                           side_effect=ValueError("disk budget exceeded")),
              self.assertRaisesRegex(ValueError, "disk budget")):
            self.supervisor(self.fake_runner(calls), registry).start(armed=True)
        self.assertEqual(calls, [])
        self.assertEqual(list((self.px / "receipts").glob("*.json")), [])

    def test_stop_file_halts_without_touching_an_arm(self):
        registry = self.registry()
        self.handoff_all(registry)
        (self.px / sup.STOP_FILE).write_text("stop\n")
        calls = []
        result = self.supervisor(self.fake_runner(calls), registry).start(armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(calls, [])

    def test_stop_armed_during_admission_prevents_dispatch_and_resumes(self):
        """A drain inside admission must not dispatch or complete an arm."""
        registry = self.registry()
        self.handoff_all(registry)
        calls = []
        real_admit = sched.admit_arm

        def admit_then_stop(*args, **kwargs):
            result = real_admit(*args, **kwargs)
            (self.px / sup.STOP_FILE).write_text("stop\n")
            return result

        with patch.object(sched, "admit_arm", side_effect=admit_then_stop):
            result = self.supervisor(self.fake_runner(calls), registry).start(
                armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["completed"], [])
        self.assertEqual(calls, [])
        self.assertEqual(list((self.px / "receipts").glob("*.json")), [])

        # Owner retires STOP; the untouched arm resumes and completes once.
        (self.px / sup.STOP_FILE).unlink()
        resumed = self.supervisor(self.fake_runner(calls, stop_after=1),
                                  registry).start(armed=True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(resumed["completed"], calls)

    def test_stop_during_authorized_retry_admission_consumes_nothing(self):
        """No claim, runner or completion when STOP arrives before attempt 3.

        The entire test stays hermetic: guard identity is injected from the
        pinned fixture for authorization, resume and receipt recording too, so
        no host deployment/control root is consulted.
        """
        registry = self.registry()
        self.handoff_all(registry)
        plan = sched.build_plan(registry, self.source(), self.px)
        arm = next(iter(sup.balanced_pending(plan, sched.resume(plan, self.px))))
        arm_id = sched.receipt_id(arm)
        for _ in range(sched.MAX_INFRA_ATTEMPTS):
            sched.record_outcome(self.px, arm, None, "failure",
                                 failure_reason="measurement_unavailable",
                                 runner_receipt_sha256="b" * 64)
        guard_modules = json.loads(
            (GUARD_FIXTURE / guard_source.IDENTITY_NAME).read_bytes())["sources"]
        calls, claims = [], []
        real_admit = sched.admit_arm

        def admit_then_stop(*args, **kwargs):
            result = real_admit(*args, **kwargs)
            (self.px / sup.STOP_FILE).write_text("stop\n")
            return result

        def spy_claim(root_arg, arm_arg):
            claims.append(sched.receipt_id(arm_arg))

        with patch.object(guard_source, "verify", return_value=guard_modules):
            authz.authorize(self.px, arm)
            self.assertIsNotNone(authz.verify(self.px, arm))
            with (patch.object(sched, "admit_arm", side_effect=admit_then_stop),
                  patch.object(authz, "claim", side_effect=spy_claim)):
                result = self.supervisor(self.fake_runner(calls), registry).start(
                    armed=True)
            self.assertEqual(result["status"], "stopped")
            self.assertEqual(result["completed"], [])
            self.assertEqual(calls, [])
            self.assertEqual(claims, [])
            self.assertIsNotNone(authz.verify(self.px, arm))
            self.assertEqual(sched.verify_receipt(self.px, arm)["attempt"],
                             sched.MAX_INFRA_ATTEMPTS)

            (self.px / sup.STOP_FILE).unlink()
            resumed = self.supervisor(self.fake_runner(calls, stop_after=1),
                                      registry).start(armed=True)
            self.assertEqual(calls, [arm_id])
            self.assertEqual(resumed["completed"], [arm_id])
            receipt = sched.verify_receipt(self.px, arm)
            self.assertEqual(receipt["attempt"], sched.AUTHORIZED_EXTRA_ATTEMPT)
            self.assertEqual(receipt["outcome"], "success")

    def test_inner_stop_is_remembered_if_owner_retires_sentinel(self):
        """No later arm runs when the owner removes STOP during the return."""
        registry = self.registry()
        self.handoff_all(registry)
        calls = []
        supervisor = self.supervisor(self.fake_runner(calls), registry)
        plan = sched.build_plan(registry, supervisor.source, self.px)
        expected_remaining = len(sched.resume(plan, self.px))
        stop_path = self.px / sup.STOP_FILE
        real_admit = sched.admit_arm

        def admit_then_stop(*args, **kwargs):
            result = real_admit(*args, **kwargs)
            stop_path.write_text("stop\n")
            return result

        seen = {"n": 0}

        def stopped_then_retired():
            seen["n"] += 1
            if seen["n"] == 2 and stop_path.is_file():
                stop_path.unlink()  # owner retires before start() sees return
                return True
            return stop_path.is_file()

        with (patch.object(sched, "admit_arm", side_effect=admit_then_stop),
              patch.object(supervisor, "_stopped",
                           side_effect=stopped_then_retired)):
            result = supervisor.start(armed=True)
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["completed"], [])
        self.assertEqual(result["remaining"], expected_remaining)
        self.assertEqual(calls, [])
        self.assertFalse(stop_path.exists())

    def test_runner_type_error_after_side_effect_is_never_replayed(self):
        calls = []

        def runner(arm, case, *, reserve_bytes=None):
            calls.append(reserve_bytes)
            raise TypeError("guarded runner internal failure")

        supervisor = self.supervisor(runner)
        with self.assertRaisesRegex(TypeError, "guarded runner internal failure"):
            supervisor._run_runner({}, None, 3 * 1024**3)
        self.assertEqual(calls, [3 * 1024**3])

    def test_runner_without_reservation_keyword_is_rejected_without_execution(self):
        calls = []

        def runner(arm, case):
            calls.append((arm, case))

        supervisor = self.supervisor(runner)
        with self.assertRaises(TypeError):
            supervisor._run_runner({}, None, 3 * 1024**3)
        self.assertEqual(calls, [])

    def test_unclassified_runner_failure_is_rejected(self):
        registry = self.registry()
        self.handoff_all(registry)
        calls = []

        def bad(arm, case, *, reserve_bytes):
            calls.append(1)
            return {"outcome": "failure", "failure_reason": "spurious",
                    "alias": arm["alias"], "cohort": arm["cohort"],
                    "input_sha256": arm["input_sha256"]}

        with self.assertRaisesRegex(ValueError, "not classified"):
            self.supervisor(bad, registry).start(armed=True)
        self.assertEqual(list((self.px / "receipts").glob("*.json")), [])

    def test_report_from_another_canonical_alias_is_rejected(self):
        registry = self.registry()
        self.handoff_all(registry)

        def wrong_alias(arm, case, *, reserve_bytes):
            return {"outcome": "success", "output_path": self.out,
                    "alias": "PX-R053", "cohort": arm["cohort"],
                    "input_sha256": arm["input_sha256"], "seconds": 1.0}

        with self.assertRaisesRegex(ValueError, "does not match dispatched case"):
            self.supervisor(wrong_alias, registry).start(armed=True)
        self.assertEqual(list((self.px / "receipts").glob("*.json")), [])

    def test_no_private_identity_reaches_receipts_or_checkpoint(self):
        registry = self.registry()
        self.handoff_all(registry)
        calls = []
        self.supervisor(self.fake_runner(calls, stop_after=1), registry).start(armed=True)
        for path in list((self.px / "receipts").glob("*.json")) + [
                sched.checkpoint_path(self.px)]:
            text = path.read_text()
            self.assertNotIn(".fastq", text)
            self.assertNotIn("secret", text)
            self.assertNotIn("/workspace", text)


if __name__ == "__main__":
    unittest.main()
