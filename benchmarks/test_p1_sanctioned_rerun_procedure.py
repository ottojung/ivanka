"""Further grants under intent 025, the written attempt/rerun/counting procedure."""
import json
import unittest

from benchmarks.expanded import p1_sanctioned_retry as retry
from benchmarks import test_p1_sanctioned_rerun_purged as purged
from scripts import core_parallel_campaign as core


class ProcedureRerunTests(unittest.TestCase):
    def setUp(self):
        self.fx = purged.PurgedRerunTests("test_normal_novelty_is_unchanged")
        self.fx.setUp()
        self.addCleanup(self.fx.doCleanups)
        self.ready = self.fx.publication/"ready"
        self.ready.mkdir()
        self.publish([])

    def publish(self, items):
        version = {"tool": "abyss", "identity": self.fx.image, "cases": items}
        (self.ready/"readback.json").write_text(json.dumps([version]))

    def item(self, outcome):
        return {"canonical_alias": self.fx.alias, "input_sha256": self.fx.input,
                "evidence_sha256": self.fx.evidence, "outcome": outcome}

    def unsealed(self, root, error="heartbeat_stale", guard="fail_closed"):
        (root/self.fx.case).mkdir(parents=True)
        row = {"result": {"status": "failed", "error": error, "score": None, "per_truth": {}},
               "guard": {"status": guard}}
        (root/"results.jsonl").write_text(json.dumps(row)+"\n")
        return retry.file_sha256(root/"results.jsonl")

    def sealed(self, root, record):
        (root/self.fx.case).mkdir(parents=True)
        seal = root/self.fx.case/"terminal_evidence.json"
        seal.write_text(json.dumps(record))
        return retry.file_sha256(seal)

    def authorization(self, grants=None, **change):
        base = {"schema": retry.PROCEDURE_SCHEMA, "decision": dict(retry.PROCEDURE_DECISION),
                "arm": {"identity": self.fx.image, "canonical_alias": self.fx.alias,
                        "input_sha256": self.fx.input}}
        base.update(change)
        doc = self.fx.authorization(grants, **base)
        for key in ("published", "published_grant_id"):
            if key not in change:
                doc.pop(key)
        doc["authorization_sha256"] = retry.digest(
            {k: v for k, v in doc.items() if k != "authorization_sha256"})
        return doc

    # -- reissue paths -------------------------------------------------------
    def test_never_measured_gone_root_is_reissued(self):
        proof = self.fx.issue(self.authorization())
        self.assertEqual(proof["schema"], retry.PROCEDURE_PROOF_SCHEMA)
        self.assertEqual(proof["reason"], "never_measured")
        self.assertEqual(proof["decision"]["intent"], "025")

    def test_published_failure_with_gone_root_is_a_harness_fault(self):
        self.publish([self.item("failure")])
        self.assertEqual(self.fx.issue(self.authorization())["reason"],
                         "counted_failure_harness_fault")

    def test_kept_unsealed_harness_fault_is_reissued(self):
        self.publish([self.item("failure")])
        root = self.fx.root/"burned"/"result"
        pin = self.unsealed(root)
        second = self.fx.write_grant("burned", root)
        proof = self.fx.issue(self.authorization([self.fx.first, second], kept_roots={str(root): pin}))
        self.assertEqual([c["class"] for c in proof["prior_classes"]], ["gone", "harness_fault"])
        self.assertEqual(proof["prior_classes"][1]["error"], "heartbeat_stale")

    def test_kept_sealed_harness_failure_is_reissued(self):
        root = self.fx.root/"sealed"/"result"
        pin = self.sealed(root, {"sealed": True, "failure": {"error": "watchdog_failed"}})
        second = self.fx.write_grant("sealed", root)
        self.fx.issue(self.authorization([self.fx.first, second], kept_roots={str(root): pin}))

    def test_evidence_lost_success_runs_once(self):
        self.publish([self.item("success")])
        self.assertEqual(self.fx.issue(self.authorization())["reason"], "evidence_lost")
        # A later grant that ended in a harness fault does not use up the rerun.
        stopped = self.fx.root/"stopped"/"result"
        pin = self.unsealed(stopped)
        third = self.fx.write_grant("stopped", stopped)
        self.fx.issue(self.authorization([self.fx.first, third], kept_roots={str(stopped): pin}))
        # A second gone root means a rerun already ran to an outcome that was lost.
        second = self.fx.write_grant("second", self.fx.root/"gone-2"/"result")
        with self.assertRaisesRegex(ValueError, "one unanswered evidence loss"):
            self.fx.issue(self.authorization([self.fx.first, third, second],
                                             kept_roots={str(stopped): pin}))

    def proof(self, prior, **fields):
        base = {"case": self.fx.case, "rival": self.fx.rival["tool"],
                "prior_grants": [{"id": p.stem, "sha256": retry.file_sha256(p)} for p in prior]}
        base.update(fields)
        return base

    def test_success_after_a_never_measured_reissue_runs_once(self):
        # The first grant's root is gone and it never measured; a reissue said so
        # in its own sealed proof and then measured the counted success, whose
        # root is gone too. That is one lost outcome, so one more run is allowed.
        self.publish([self.item("success")])
        never = self.proof([self.fx.first], schema=retry.NEVER_PROOF_SCHEMA,
                           unpublished={"identity": self.fx.image}, interrupted=[])
        second = self.fx.write_grant("reissued", self.fx.root/"gone-2"/"result",
                                     sanctioned_retry=never)
        proof = self.fx.issue(self.authorization([self.fx.first, second]))
        self.assertEqual(proof["reason"], "evidence_lost")
        # That rerun's outcome was lost too: each loss gets one rerun
        # (2026-12-29), so the arm runs once more.
        lost = self.proof([self.fx.first, second], schema=retry.PROCEDURE_PROOF_SCHEMA,
                          reason="evidence_lost")
        third = self.fx.write_grant("lost-again", self.fx.root/"gone-3"/"result",
                                    sanctioned_retry=lost)
        proof = self.fx.issue(self.authorization([self.fx.first, second, third]))
        self.assertEqual(proof["reason"], "evidence_lost")
        # A later record that claims the earlier grants never measured cannot
        # erase their losses: it covers a rerun of a success, so it is ignored,
        # and its own gone root is a loss no rerun answered.
        forged = self.proof([self.fx.first, second, third], schema=retry.NEVER_PROOF_SCHEMA,
                            unpublished={"identity": self.fx.image})
        fourth = self.fx.write_grant("forged", self.fx.root/"gone-4"/"result",
                                     sanctioned_retry=forged)
        with self.assertRaisesRegex(ValueError, "one unanswered evidence loss"):
            self.fx.issue(self.authorization([self.fx.first, second, third, fourth]))

    def test_a_rule_4_rerun_that_ended_in_a_harness_fault_is_reissued(self):
        # As above, but the rule-4 rerun itself lost its slot after the grant:
        # its kept root shows a harness fault, so it counts for nothing (rule 3)
        # and the arm is issued again on the same terms.
        self.publish([self.item("success")])
        never = self.proof([self.fx.first], schema=retry.NEVER_PROOF_SCHEMA,
                           unpublished={"identity": self.fx.image}, interrupted=[])
        second = self.fx.write_grant("reissued", self.fx.root/"gone-2"/"result",
                                     sanctioned_retry=never)
        lost = self.proof([self.fx.first, second], schema=retry.PROCEDURE_PROOF_SCHEMA,
                          reason="evidence_lost")
        faulted = self.fx.root/"faulted"/"result"
        pin = self.unsealed(faulted, error="parallel_capacity_unavailable")
        third = self.fx.write_grant("faulted", faulted, sanctioned_retry=lost)
        proof = self.fx.issue(self.authorization([self.fx.first, second, third],
                                                 kept_roots={str(faulted): pin}))
        self.assertEqual(proof["reason"], "evidence_lost")
        self.assertEqual([c["class"] for c in proof["prior_classes"]],
                         ["gone", "gone", "harness_fault"])

    def test_a_rule_4_rerun_whose_outcome_was_lost_too_runs_once_more(self):
        # Haploflow H181 (2026-12-29): the first success's root was purged, its
        # rule-4 rerun counted a new success whose root was then purged too,
        # and two later grants ended in harness faults. Each loss gets one
        # rerun, so the arm is issued once more, within the five-grant bound.
        self.publish([self.item("success")])
        lost = self.proof([self.fx.first], schema=retry.PROCEDURE_PROOF_SCHEMA,
                          reason="evidence_lost")
        second = self.fx.write_grant("rerun", self.fx.root/"gone-2"/"result",
                                     sanctioned_retry=lost)
        kept = {}
        grants = [self.fx.first, second]
        for name in ("fault-a", "fault-b"):
            root = self.fx.root/name/"result"
            kept[str(root)] = self.unsealed(root)
            grants.append(self.fx.write_grant(name, root))
        proof = self.fx.issue(self.authorization(grants, kept_roots=kept))
        self.assertEqual(proof["reason"], "evidence_lost")
        self.assertEqual([c["class"] for c in proof["prior_classes"]],
                         ["gone", "gone", "harness_fault", "harness_fault"])

    def test_never_measured_proof_must_bind_this_arm_and_its_grants(self):
        self.publish([self.item("success")])
        wrong = [self.proof([self.fx.first], schema=retry.NEVER_PROOF_SCHEMA,
                            unpublished={}, case="other-case"),
                 self.proof([self.fx.first], schema="loose", unpublished={}),
                 dict(self.proof([self.fx.first], schema=retry.NEVER_PROOF_SCHEMA, unpublished={}),
                      prior_grants=[{"id": self.fx.first.stem, "sha256": "0" * 64}])]
        for i, never in enumerate(wrong):
            with self.subTest(i=i):
                second = self.fx.write_grant("w%d" % i, self.fx.root/("w-%d" % i)/"result",
                                             sanctioned_retry=never)
                with self.assertRaisesRegex(ValueError, "one unanswered evidence loss"):
                    self.fx.issue(self.authorization([self.fx.first, second]))
                second.unlink()

    # -- standing outcomes and bounds ----------------------------------------
    def test_assembler_failure_and_measured_outcome_stand(self):
        cases = [({"sealed": True, "failure": {"error": "observed_rss_limit"}}, "not a harness fault"),
                 ({"sealed": True, "metrics": {"outputs": {}}}, "measured outcome")]
        for i, (record, message) in enumerate(cases):
            with self.subTest(message=message):
                root = self.fx.root/("kept-%d" % i)/"result"
                pin = self.sealed(root, record)
                grant = self.fx.write_grant("kept-%d" % i, root)
                with self.assertRaisesRegex(ValueError, message):
                    self.fx.issue(self.authorization([self.fx.first, grant],
                                                     kept_roots={str(root): pin}))
                grant.unlink()

    def test_unsealed_non_harness_error_stands(self):
        root = self.fx.root/"odd"/"result"
        pin = self.unsealed(root, error="wall_limit")
        second = self.fx.write_grant("odd", root)
        with self.assertRaisesRegex(ValueError, "not a harness fault"):
            self.fx.issue(self.authorization([self.fx.first, second], kept_roots={str(root): pin}))

    def test_root_stopped_before_its_ledger_is_a_harness_fault(self):
        root = self.fx.root/"stopped"/"result"
        root.mkdir(parents=True)
        (root/"prepared_manifest.json").write_text("{}")
        second = self.fx.write_grant("stopped", root)
        proof = self.fx.issue(self.authorization(
            [self.fx.first, second],
            kept_roots={str(root): retry.file_sha256(root/"prepared_manifest.json")}))
        self.assertEqual(proof["prior_classes"][1]["error"], "stopped_before_ledger")

    def test_controller_error_before_its_root_is_a_harness_fault(self):
        # The launcher's controller raised before it created the grant's root:
        # the case home holds only its preflight, and the campaign summary
        # records a controller error. No outcome exists, so rule 3 applies.
        out = self.fx.root/"arm"
        home = out/self.fx.case
        (home/"check").mkdir(parents=True)
        (home/"check"/"prepared_manifest.json").write_text("{}")
        summary = out/"controller-summary.json"
        summary.write_text(json.dumps({"controllers": [
            {"case": self.fx.case, "status": "controller_error", "error": "ValueError",
             "returncode": 1}]}))
        root = home/"result"
        second = self.fx.write_grant("raised", root)
        kept = {str(root): retry.file_sha256(summary)}
        proof = self.fx.issue(self.authorization([self.fx.first, second], kept_roots=kept))
        self.assertEqual(proof["prior_classes"][1],
                         {"evidence_root": str(root), "class": "harness_fault",
                          "error": "controller_error",
                          "controller_summary_sha256": kept[str(root)]})

    def test_a_missing_root_needs_a_controller_fault_and_no_outcome(self):
        out = self.fx.root/"arm"
        home = out/self.fx.case
        home.mkdir(parents=True)
        summary = out/"controller-summary.json"
        root = home/"result"
        second = self.fx.write_grant("raised", root)
        for row, extra in (({"status": "controller_terminal"}, None),
                           ({"status": "controller_error"}, "terminal_evidence.json")):
            with self.subTest(row=row, extra=extra):
                summary.write_text(json.dumps({"controllers": [dict(row, case=self.fx.case)]}))
                if extra:
                    (home/extra).write_text("{}")
                kept = {str(root): retry.file_sha256(summary)}
                with self.assertRaisesRegex(ValueError, "not a harness fault|terminal outcome"):
                    self.fx.issue(self.authorization([self.fx.first, second], kept_roots=kept))
        with self.assertRaisesRegex(ValueError, "summary differs"):
            self.fx.issue(self.authorization([self.fx.first, second],
                                             kept_roots={str(root): "0"*64}))

    def test_nonzero_assembler_exit_stands(self):
        root = self.fx.root/"exit"/"result"
        pin = self.sealed(root, {"sealed": True, "failure": {"error": "child_failed", "exit_code": 137}})
        second = self.fx.write_grant("exit", root)
        with self.assertRaisesRegex(ValueError, "not a harness fault"):
            self.fx.issue(self.authorization([self.fx.first, second], kept_roots={str(root): pin}))

    def test_sigkill_without_oom_kill_is_a_harness_fault(self):
        def record(events, status="complete"):
            return {"sealed": True,
                    "failure": {"error": "FileNotFoundError: timing.json", "exit_code": 137},
                    "candidate": {"kernel_accounting": {"status": status, "cgroup": {
                        "memory.events": events}}}}
        clean = "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0"
        # An out-of-memory kill, or accounting that is not complete, still stands.
        for i, rec in enumerate((record(clean.replace("oom_kill 0", "oom_kill 1")),
                                 record(clean, status="partial"))):
            root = self.fx.root/("oom-%d" % i)/"result"
            pin = self.sealed(root, rec)
            grant = self.fx.write_grant("oom-%d" % i, root)
            with self.assertRaisesRegex(ValueError, "not a harness fault"):
                self.fx.issue(self.authorization([self.fx.first, grant],
                                                 kept_roots={str(root): pin}))
            grant.unlink()
        root = self.fx.root/"killed"/"result"
        pin = self.sealed(root, record(clean))
        second = self.fx.write_grant("killed", root)
        proof = self.fx.issue(self.authorization([self.fx.first, second],
                                                 kept_roots={str(root): pin}))
        self.assertEqual(proof["prior_classes"][1]["class"], "harness_fault")

    def test_counted_outcome_ignores_a_harness_fault_pinned_away(self):
        # A rerun publishes itself as a case in its own readback. When that
        # rerun was a harness fault (velvet H051, starved), a pin naming the
        # primary on both sides keeps the primary as the one counted outcome.
        from benchmarks import purged_reruns
        arm = {"canonical_alias": self.fx.alias, "input_sha256": self.fx.input}
        bindings = {"calibration_rival": {"tool": "abyss"}, "image": self.fx.image}
        self.publish([self.item("success")])
        fault = dict(self.item("failure"), evidence_sha256="9"*64)
        (self.ready/"rerun.json").write_text(json.dumps(
            [{"tool": "abyss", "identity": self.fx.image, "cases": [fault]}]))
        with self.assertRaisesRegex(ValueError, "counted outcome is ambiguous"):
            retry._counted_outcome(arm, bindings, self.fx.publication)
        key = (self.fx.image, "synthetic", self.fx.alias)
        pin = {"replaced_evidence_sha256": self.fx.evidence, "replaced_outcome": "success",
               "counted_evidence_sha256": self.fx.evidence, "counted_outcome": "success",
               "input_sha256": self.fx.input}
        original = dict(purged_reruns.COUNTED_PURGED_RERUNS)
        self.addCleanup(lambda: (purged_reruns.COUNTED_PURGED_RERUNS.clear(),
                                 purged_reruns.COUNTED_PURGED_RERUNS.update(original)))
        purged_reruns.COUNTED_PURGED_RERUNS[key] = pin
        self.assertEqual(retry._counted_outcome(arm, bindings, self.fx.publication),
                         (self.fx.evidence, "success"))

    def test_wall_limit_starved_by_the_machine_is_a_harness_fault(self):
        clean = "low 0\nhigh 0\nmax 0\noom 0\noom_kill 0\noom_group_kill 0"

        def record(cpu_s, stall_s, status="complete", timeout="2398", events=clean):
            argv = ["podman", "run", "--cpus=10"] + (["--timeout", timeout] if timeout else [])
            return {"sealed": True, "failure": {"error": "wall_limit", "exit_code": None},
                    "candidate": {"argv": argv, "error": "wall_limit", "kernel_accounting": {
                        "status": status, "cgroup": {
                            "memory.events": events,
                            "cpu.stat": "usage_usec %d\nuser_usec 1\nsystem_usec 1" % (cpu_s * 1e6),
                            "io.pressure": ("some avg10=36.96 avg60=41.29 avg300=37.79 total=%d\n"
                                            "full avg10=36.96 avg60=41.29 avg300=37.79 total=%d"
                                            % (stall_s * 1e6, stall_s * 1e6))}}}}
        # The run used the time (processor time at a tenth of the limit or more),
        # the disk held it up a quarter of the limit or less, the accounting is not
        # complete, the limit is not recorded, or it was out of memory: it stands.
        stands = (record(240, 817), record(113, 599), record(113, 817, status="partial"),
                  record(113, 817, timeout=None),
                  record(113, 817, events=clean.replace("oom_kill 0", "oom_kill 1")))
        for i, rec in enumerate(stands):
            root = self.fx.root/("busy-%d" % i)/"result"
            pin = self.sealed(root, rec)
            grant = self.fx.write_grant("busy-%d" % i, root)
            with self.subTest(i=i), self.assertRaisesRegex(ValueError, "not a harness fault"):
                self.fx.issue(self.authorization([self.fx.first, grant],
                                                 kept_roots={str(root): pin}))
            grant.unlink()
        # Velvet H051's own figures: 113 s of processor time and 817 s held up by
        # the disk under a 2398 s limit.
        self.publish([self.item("failure")])
        root = self.fx.root/"starved"/"result"
        pin = self.sealed(root, record(113, 817))
        second = self.fx.write_grant("starved", root)
        proof = self.fx.issue(self.authorization([self.fx.first, second],
                                                 kept_roots={str(root): pin}))
        self.assertEqual(proof["prior_classes"][1],
                         {"evidence_root": str(root), "class": "harness_fault",
                          "error": "wall_limit", "terminal_evidence_sha256": pin})
        self.assertEqual(proof["reason"], "counted_failure_harness_fault")

    def test_present_root_must_be_pinned(self):
        (self.fx.root/"gone-1"/"result").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "still exists"):
            self.fx.issue(self.authorization())

    def test_fifth_grant_is_the_last(self):
        grants = [self.fx.first] + [self.fx.write_grant("g%d" % i, self.fx.root/("g%d" % i)/"result")
                                    for i in range(3)]
        self.fx.issue(self.authorization(grants))
        grants.append(self.fx.write_grant("g3", self.fx.root/"g3"/"result"))
        with self.assertRaisesRegex(ValueError, "bound reached"):
            self.fx.issue(self.authorization(grants))

    def test_decision_and_arm_are_bound(self):
        with self.assertRaisesRegex(ValueError, "founder decision"):
            self.fx.issue(self.authorization(decision=dict(retry.NEVER_DECISION)))
        with self.assertRaisesRegex(ValueError, "arm differs"):
            self.fx.issue(self.authorization(arm={"identity": "0"*64, "canonical_alias": "x",
                                                  "input_sha256": self.fx.input}))

    def test_a_rerun_already_taken_stays_refused(self):
        doc = self.authorization()
        self.fx.write_grant("rerun", self.fx.new_root)
        with self.assertRaises(core.PriorCalibrationGrant):
            self.fx.issue(doc)


if __name__ == "__main__":
    unittest.main()
