"""No biological runs: exact pilot command, receipts, inputs and teardown proof."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assembler_bench import px_candidate_admission as admission
from assembler_bench import px_candidate_pilots as pilots
from assembler_bench import px_candidate_proof as proof
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_execution as ex
from assembler_bench import px_timing_semantics as timing
from assembler_bench.exploratory_runtime.pilot import guarded_argv
from fail_closed_guard import lease

TOOL = "savage-denovo"
OLD, NEW = "a"*64, "b"*64
SOURCE, ADAPTER = "c"*40, "d"*40
CID = "e"*64
NAME = "px-savage-denovo-" + "f"*16
SOURCE_ROOT = Path(__file__).resolve().parents[1]


class PilotEvidenceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="px-pilot-proof-")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.stage = self.root / "stage"
        self.stage.mkdir()
        self.tool = dict(id=TOOL, image_sha256=NEW, source_commit=SOURCE)
        image = self.stage / "image.json"
        sched._atomic_json(image, dict(parent_image_sha256=OLD,
                                     source_commit=SOURCE, adapter_commit=ADAPTER))
        self.tool["image_evidence"] = dict(path=str(image), sha256=sched.sha256_file(image))
        self.case = sched.CasePair("fixture", "PX-H001", "synthetic",
                                   self.root / "R1.fastq.gz", self.root / "R2.fastq.gz")
        self.case.r1.write_bytes(b"mate one")
        self.case.r2.write_bytes(b"mate two")
        self.hashes = self.case.input_hashes()
        manifest = self.root / "synthetic.json"
        sched._atomic_json(manifest, {"cases": [{"id": "fixture", "sha256": {
            f"reads/{mate}.fastq.gz": sha for mate, sha in self.hashes.items()}}]})
        for p in (patch.object(ex, "load_synthetic", return_value=[self.case]),
                  patch.object(sched, "SYNTHETIC_COHORT", str(manifest))):
            p.start()
            self.addCleanup(p.stop)
        self.output = self.stage / "pilot-outputs" / NEW / "synthetic"
        self.output.mkdir(parents=True)
        self.final = self.output / sched.MAX_ARTIFACT
        self.final.write_bytes(b"fixture final MAX bytes")
        clock = self.output / "timing.json"
        sched._atomic_json(clock, {"timing_origin": timing.ORIGIN, "seconds": 1.25,
                                  "exit_code": 0})
        seconds, fields = timing.parse_clock(clock.read_bytes())
        self.ident = TOOL + "-123"
        self.run = self.root / ("run-" + self.ident + ".json")
        log = self.run.with_suffix(".log")
        log.write_bytes(b"fixture log")
        argv = ex.micall_argv(TOOL, NEW, self.case, self.output)
        argv[argv.index("--name")+1] = NAME
        bound = guarded_argv(argv, self.root / f"pilot-{self.ident}.cid")
        digest = hashlib.sha256(repr(bound).encode()).hexdigest()
        cleanup = dict(pilot_container_id=CID, fresh_absence_check=True,
                       container_removed=True)
        self.state = dict(tool=TOOL, mode="pilot", status="finished", exit_code=0,
                          bound_cid=CID, pilot_cleanup=cleanup, peak_rss_bytes=123,
                          log_sha256=sched.sha256_file(log), argv_sha256=digest,
                          kernel_accounting={"status": "unavailable"})
        sched._atomic_json(self.run, self.state)
        lease.acquire(self.root, self.ident, "pilot", cid=CID)
        lease.release(self.root, self.ident, cid=CID, proof=cleanup)
        self.record = dict(alias=self.case.alias, status="success", image_sha256=NEW,
                           recorded_status="finished", recorded_exit_code=0,
                           failure_reason=None, bound_cid=CID, container_removed=True,
                           fresh_absence_check=True, peak_rss_bytes=123,
                           selection="first_untouched_synthetic",
                           read_sha256=self.hashes, source_input_sha256=hashlib.sha256(
                               json.dumps(self.hashes, sort_keys=True).encode()).hexdigest(),
                           original_failed_receipt_sha256=None, original_image_sha256=None,
                           run_receipt_sha256=sched.sha256_file(self.run),
                           run_log_sha256=self.state["log_sha256"],
                           kernel_accounting=self.state["kernel_accounting"],
                           output_sha256=sched.sha256_file(self.final),
                           seconds=seconds, timing=fields)
        self.path = self.stage / f"pilot-{NEW[:16]}-synthetic.json"
        sched._atomic_json(self.path, self.record)
        self.events = self.root / "events.log"
        self.events.write_text(json.dumps({"ID": CID, "Type": "container",
                                           "Status": "create", "Name": NAME})+"\n")

    def verify(self, **kwargs):
        return pilots.verify(self.root, self.stage, self.tool, "synthetic", SOURCE_ROOT,
                             events_log=self.events, **kwargs)

    def test_exact_receipt_and_command_verified(self):
        original = self.path.read_bytes()
        result = self.verify()
        self.assertEqual(result["argv_sha256"], self.state["argv_sha256"])
        self.assertEqual(result["conseq_sha256"], self.record["output_sha256"])
        self.assertEqual(result["container_name"], NAME)
        self.assertEqual(self.path.read_bytes(), original)
        self.assertEqual(self.verify(name=NAME), result)

    def test_durable_name_survives_event_rotation(self):
        self.state["container_name"] = NAME
        sched._atomic_json(self.run, self.state)
        self.record["run_receipt_sha256"] = sched.sha256_file(self.run)
        sched._atomic_json(self.path, self.record)
        self.events.unlink()
        result = self.verify()
        self.assertEqual(result["container_name"], NAME)
        self.assertEqual(result["argv_sha256"], self.state["argv_sha256"])
        with self.assertRaisesRegex(ValueError, "explicit name differs"):
            self.verify(name="px-savage-denovo-" + "0"*16)

    def test_durable_name_still_requires_exact_command_digest(self):
        self.state["container_name"] = "px-savage-denovo-" + "0"*16
        sched._atomic_json(self.run, self.state)
        self.record["run_receipt_sha256"] = sched.sha256_file(self.run)
        sched._atomic_json(self.path, self.record)
        with self.assertRaisesRegex(ValueError, "guarded argv"):
            self.verify()

    def test_wrong_command_or_input_or_output_refused(self):
        with self.assertRaisesRegex(ValueError, "guarded argv"):
            self.verify(name="px-savage-denovo-"+"0"*16)
        self.case.r1.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "read-pair"):
            self.verify()
        self.case.r1.write_bytes(b"mate one")
        self.final.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "final MAX"):
            self.verify()

    def test_tampered_accounting_and_log_refused(self):
        changed = dict(self.record, kernel_accounting={"status": "complete"})
        sched._atomic_json(self.path, changed)
        with self.assertRaisesRegex(ValueError, "guarded pilot receipt"):
            self.verify()
        sched._atomic_json(self.path, self.record)
        self.run.with_suffix(".log").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "guarded pilot receipt"):
            self.verify()

    def test_unreleased_lease_refused(self):
        with patch.object(lease, "latest", return_value={self.ident: {"state": "active"}}):
            with self.assertRaisesRegex(ValueError, "lease not proven released"):
                self.verify()

    def test_physical_predecessor_must_be_exact_old_image(self):
        case = sched.CasePair("physical", "PX-R004", "physical", self.case.r1, self.case.r2)
        arm = dict(tool_id=TOOL, cohort="physical", alias=case.alias,
                   image_sha256=OLD, source_commit=SOURCE, adapter_commit=ADAPTER,
                   input_sha256=self.hashes)
        sched.record_outcome(self.root, arm, None, "failure", failure_reason="error")
        record = dict(self.record, alias=case.alias, selection="prior_failed_physical",
                      original_image_sha256=OLD,
                      original_failed_receipt_sha256=sched.sha256_file(sched.receipt_path(self.root, arm)))
        with patch.object(ex, "load_physical", return_value=[case]):
            self.assertEqual(pilots.bind_case(self.root, self.tool, "physical", record), case)
            with self.assertRaisesRegex(ValueError, "original failed"):
                pilots.bind_case(self.root, self.tool, "physical",
                                 dict(record, original_image_sha256=NEW))

    def test_prepare_both_or_nothing(self):
        before = {"candidates": [{"id": TOOL, "image_sha256": OLD},
                                 {"id": "skesa", "image_sha256": "1"*64}],
                  "adapter_branch_commits": {TOOL: ADAPTER}}
        active = self.root / "active.json"
        staged = self.stage / "staged.json"
        sched._atomic_json(active, before)
        item = dict(self.tool, status="image-pinned")
        original = active.read_bytes()
        (self.root / "STOP").write_text("owner")
        with patch.object(admission, "candidate", return_value=(copy.deepcopy(before), item)):
            with self.assertRaisesRegex(ValueError, "exact coordinator"):
                admission.prepare(self.root, active, staged, TOOL, SOURCE_ROOT,
                                  self.events, owner="foreign")
            with self.assertRaisesRegex(ValueError, "pilot receipt missing"):
                admission.prepare(self.root, active, staged, TOOL, SOURCE_ROOT,
                                  self.events, owner="owner")
        self.assertEqual(active.read_bytes(), original)
        self.assertFalse((self.stage/"replacement-registry.json").exists())
        self.assertFalse(list((self.root/"receipts").glob("pilot-*.json")))

    def test_complete_pair_prepares_only_new_registry_and_receipt(self):
        before = {"candidates": [{"id": TOOL, "image_sha256": OLD},
                                 {"id": "skesa", "image_sha256": "1"*64}],
                  "adapter_branch_commits": {TOOL: ADAPTER}}
        active = self.root / "active.json"
        staged = self.stage / "image-pinned-registry.json"
        sched._atomic_json(active, before)
        original = active.read_bytes()
        (self.root / "STOP").write_text("owner")
        item = dict(self.tool, status="image-pinned")
        with patch.object(admission, "candidate", return_value=(copy.deepcopy(before), item)), \
             patch.object(admission.policy, "checked", side_effect=proof.read), \
             patch.object(pilots, "verify", side_effect=[
                 {"status": "success", "canonical_alias": "PX-R004"},
                 {"status": "success", "canonical_alias": "PX-H001"}]):
            out = admission.prepare(self.root, active, staged, TOOL, SOURCE_ROOT,
                                    self.events, owner="owner")
        self.assertEqual(active.read_bytes(), original)
        replacement = proof.read(out)
        self.assertEqual(replacement["candidates"][1], before["candidates"][1])
        updated = replacement["candidates"][0]
        self.assertEqual(updated["status"], "pilot")
        receipt = proof.read(updated["pilot_evidence"]["path"])
        self.assertEqual(receipt["image_sha256"], NEW)
        self.assertEqual(receipt["physical"]["canonical_alias"], "PX-R004")
        self.assertEqual(receipt["synthetic"]["canonical_alias"], "PX-H001")
        self.assertEqual(sched.sha256_file(updated["pilot_evidence"]["path"]),
                         updated["pilot_evidence"]["sha256"])

    def test_independent_pilot_stages_keep_original_execution_paths(self):
        before = {"candidates": [{"id": TOOL, "image_sha256": OLD}],
                  "adapter_branch_commits": {TOOL: ADAPTER}}
        active = self.root / "active.json"
        staged = self.stage / "image-pinned-registry.json"
        sched._atomic_json(active, before)
        original = active.read_bytes()
        (self.root / "STOP").write_text("owner")
        item = dict(self.tool, status="image-pinned")
        other = self.root / "independent-synthetic-stage"
        other_source = self.root / "later-reviewed-launch-source"
        with patch.object(admission, "candidate", return_value=(copy.deepcopy(before), item)), \
             patch.object(admission.policy, "checked", side_effect=proof.read), \
             patch.object(pilots, "verify", side_effect=[
                 {"status": "success", "canonical_alias": "PX-R004"},
                 {"status": "success", "canonical_alias": "PX-H002"}]) as verify:
            out = admission.prepare(self.root, active, staged, TOOL, SOURCE_ROOT,
                                    self.events, owner="owner",
                                    pilot_stages={"synthetic": other},
                                    launch_sources={"synthetic": other_source})
        physical, synthetic = verify.call_args_list
        self.assertEqual(physical.args, (self.root, self.stage, item,
                                        "physical", SOURCE_ROOT))
        self.assertEqual(synthetic.args, (self.root, other, item,
                                         "synthetic", other_source))
        self.assertEqual(active.read_bytes(), original)
        self.assertEqual(out.parent, self.stage)

    def test_event_recovery_not_image_tag_authority(self):
        self.assertEqual(proof.name_from_events(self.events, CID, TOOL), NAME)
        self.events.write_text(json.dumps({"ID": CID, "Type": "container",
                                           "Status": "create", "Name": "other"})+"\n")
        with self.assertRaisesRegex(ValueError, "invalid pilot name"):
            proof.name_from_events(self.events, CID, TOOL)
