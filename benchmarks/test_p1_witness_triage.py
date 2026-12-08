"""Triage never treats an absent observation as permission to execute."""
from collections import Counter
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from benchmarks.assembler_bench import branch_data, version_publication as v
from benchmarks.expanded import p1_witness_triage as t
from benchmarks.expanded.p1_full464_controller import input_fingerprint


def candidate(parent="hcv_hiv_15pct-s002", token="a"):
    return {"case_id": parent+"-bg180", "parent_id": parent,
            "background_target_x": 180, "candidate_manifest_sha256": "d"*64,
            "candidate_sha256": {"reads/R1.fastq.gz": token*64,
                                 "reads/R2.fastq.gz": "b"*64,
                                 "hidden-truth/haplotypes.fasta": "c"*64},
            "parent_sha256": {"reads/R1.fastq.gz": "1"*64,
                              "reads/R2.fastq.gz": "2"*64,
                              "hidden-truth/haplotypes.fasta": "c"*64}}


def version(tool, fp, *, outcome="success", evidence="e"*64, image="f"*64):
    arm = {"status": "success", "score": 123} if outcome == "success" else {"status": "failed"}
    row = v.case("H001", "hcv_hiv_15pct", "synthetic", fp, arm, evidence, variant=True)
    return {**v.version(tool, "9"*40, image), "cases": [row]}


class TriageTests(unittest.TestCase):
    def setUp(self):
        self.c = candidate()
        self.fp = input_fingerprint(self.c["candidate_sha256"])
        self.o = t.Observations({self.fp: self.c})

    def test_duplicate_public_ready_observation_not_a_second_attempt(self):
        rows = [version("spades", self.fp)]
        self.o.ingest_versions(rows, "signed")
        self.o.ingest_versions(rows, "ready")
        self.o.ingest_versions([version("iva", self.fp, outcome="failure")], "signed")
        self.o.ingest_versions([version("haploflow", "0"*64)], "signed")
        report, passes, stats = self.o.triage(["spades", "iva", "haploflow"])
        row = report[0]
        self.assertEqual(row["candidate_tools_for_further_review"], ["haploflow"])
        self.assertFalse(row["execution_authority"])
        self.assertEqual(row["known_observations"]["spades"][0]["origins"], ["signed", "ready"])
        self.assertEqual(stats["spades"], {"success": 1})
        self.assertEqual(stats["iva"], {"failure": 1})
        self.assertEqual(passes["haploflow"], 0)

    def test_conflicting_evidence_is_rejected(self):
        self.o.ingest_versions([version("spades", self.fp)], "signed")
        with self.assertRaisesRegex(ValueError, "conflicting observation"):
            self.o.ingest_versions([version("spades", self.fp, outcome="failure")], "ready")

    def test_retained_readback_exclusion_and_unique_parent_ranking(self):
        old = candidate("hcv_hiv_15pct-s001", "2")
        record = {"parent": old["parent_id"], "case": old["case_id"],
                  "candidate_sha256": old["candidate_sha256"], "image": "a"*64,
                  "terminal_sha256": "1"*64, "status": "verified",
                  "meets_admission": True, "admission": {"pass": True},
                  "tool": "haploflow", "plan_sha256": "2"*64}
        report = {"schema": t.readback.SCHEMA, "tool": "haploflow",
                  "plan_sha256": "2"*64, "records": [record, record]}
        self.o.ingest_readback(report, "retained")
        self.o.ingest_readback(report, "retained-repeat")
        rows, passes, _ = self.o.triage(["abyss", "haploflow"])
        self.assertEqual(rows[0]["first_review_option"], "haploflow")
        self.assertEqual(passes["haploflow"], 1)
        failed = {**record, "parent": self.c["parent_id"], "case": self.c["case_id"],
                  "candidate_sha256": self.c["candidate_sha256"], "status": "failed",
                  "meets_admission": False, "terminal_sha256": "3"*64}
        self.o.ingest_readback({**report, "records": [failed]}, "retained-failed")
        rows, _, _ = self.o.triage(["abyss", "haploflow"])
        self.assertEqual(rows[0]["first_review_option"], "abyss")
        self.assertEqual(rows[0]["known_observations"]["haploflow"][0]["outcome"], "failure")
        corrupt = {**failed, "candidate_sha256": {**failed["candidate_sha256"],
                    "hidden-truth/haplotypes.fasta": "0"*64}}
        with self.assertRaisesRegex(ValueError, "truth differs"):
            self.o.ingest_readback({**report, "records": [corrupt]}, "corrupt")

    def test_family_local_ranking_does_not_pool_other_mixtures(self):
        other = candidate("hcv_hiv_30pct-s002", "4")
        other_fp = input_fingerprint(other["candidate_sha256"])
        o = t.Observations({self.fp: self.c, other_fp: other})
        # The pooled majority favours haploflow, but IVA is the only tool
        # with a retained passing witness on the 30% family.
        for i in range(3):
            o.passes["haploflow"].add((f"hcv_hiv_15pct-s{i+10:03}", str(i)*64))
        o.passes["iva"].add(("hcv_hiv_30pct-s010", "7"*64))
        rows, pooled, _ = o.triage(["haploflow", "iva"])
        self.assertEqual(pooled, {"haploflow": 3, "iva": 1})
        self.assertEqual([r["first_review_option"] for r in rows], ["haploflow", "iva"])
        self.assertEqual(rows[1]["family_retained_pass_counts"], {"haploflow": 0, "iva": 1})
        self.assertTrue(all(not r["execution_authority"] for r in rows))

    def test_execution_outcomes_do_not_cross_family_boundary(self):
        other = candidate("hcv_hiv_30pct-s002", "4")
        other_fp = input_fingerprint(other["candidate_sha256"])
        o = t.Observations({self.fp: self.c, other_fp: other})
        o.ingest_versions([version("haploflow", self.fp)], "signed")
        rows, _, pooled = o.triage(["abyss", "haploflow"])
        self.assertEqual(pooled["haploflow"], {"success": 1})
        self.assertEqual(rows[1]["family_known_execution_outcomes"]["haploflow"], {})
        self.assertEqual(rows[1]["first_review_option"], "abyss")

    def test_selection_inventory_and_actual_plan_binding(self):
        doc = {"schema": t.admission.SCHEMA, "cohort_adopted": False, "p1_pass": False,
               "all_witnessed": False, "parent_cohort_sha256": "1"*64,
               "rows": [{"parent": self.c["parent_id"], "status": "outstanding",
                         "parent_sha256": self.c["parent_sha256"]}] +
                       [{"parent": f"other-s{i:03}", "status": "original_witness"}
                        for i in range(463)]}
        inv = {"schema": t.selected.SCHEMA, "selection_sha256": "2"*64,
               "parent_cohort_sha256": "1"*64, "all_witnessed": False,
               "cohort_adopted": False, "qualification_claim": False,
               "unresolved_parents": [self.c["parent_id"]]}
        args = dict(selection_pin="2"*64, plan_path=Path("/fixture/plan"),
                    plan_pin="3"*64, parent=Path("/fixture/parent"), depth=180)
        with patch.object(t.calibration, "load_plan", return_value={
                "cases": {self.c["case_id"]: self.c}}) as load:
            self.assertEqual(t.outstanding_inputs(doc, inv, **args), {self.fp: self.c})
            self.assertEqual(load.call_args.args[-1], [self.c["case_id"]])
            from benchmarks.expanded.p1_overlay_admission_selection import SCHEMA
            self.assertEqual(t.outstanding_inputs({**doc, "schema": SCHEMA}, inv, **args),
                             {self.fp: self.c})
            with self.assertRaisesRegex(ValueError, "inventory differs"):
                t.outstanding_inputs(doc, {**inv, "selection_sha256": "0"*64}, **args)
            with self.assertRaisesRegex(ValueError, "roster differs"):
                t.outstanding_inputs(doc, {**inv, "unresolved_parents": ["wrong"]}, **args)
            load.return_value = {"cases": {self.c["case_id"]: {
                **self.c, "parent_sha256": {}}}}
            with self.assertRaisesRegex(ValueError, "unresolved parent"):
                t.outstanding_inputs(doc, inv, **args)

    def test_ready_request_and_exact_ready_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            (root/"ready").mkdir()
            (root/"requests").mkdir()
            request = v.encode({"schema": v.REQUEST})
            ident = v.digest(request)
            (root/"requests"/(ident+".json")).write_bytes(request)
            raw = v.encode([version("spades", self.fp)])
            target = root/"ready"/(ident+".json")
            target.write_bytes(raw)
            pins = t.ingest_ready(self.o, root)
            self.assertEqual(pins, {ident: v.digest(raw)})
            self.assertEqual(self.o.triage(["spades"])[0][0]["first_review_option"], None)
            target.unlink()
            target.symlink_to(root/"requests"/(ident+".json"))
            with self.assertRaisesRegex(ValueError, "unsafe ready"):
                t.ingest_ready(self.o, root)

    def test_live_image_identity_contract_and_errors(self):
        from benchmarks.expanded import p1_bounded_pilot_runner as runner
        path, pin = Path("/fixture/attestation"), "a"*64
        images = {"abyss": {"image_sha256": "b"*64, "source_commit": "c"*40},
                  "iva": {"image_sha256": "d"*64, "source_commit": "e"*40}}
        contract = {"image_digest": "b"*64, "source_commit": "c"*40,
                    "attestation_sha256": pin}
        with patch.object(t.rivals, "RIVALS", ("abyss", "iva")), \
                patch.object(t.rivals, "attestation_identity", return_value=(path, pin)), \
                patch.object(t.rivals, "pinned", return_value={"images": images}), \
                patch.object(runner, "pinned_inspect_env", return_value={}), \
                patch.object(t.rivals, "verify_rival", side_effect=[
                    contract, subprocess.TimeoutExpired("podman", 60)]) as verify:
            inspect = Mock()
            valid, errors, store = t.verify_images(inspect=inspect)
            self.assertEqual(valid, {"abyss": contract})
            self.assertIn("TimeoutExpired", errors["iva"])
            self.assertEqual(store, runner.PINS_V2["storage_conf"])
            self.assertEqual(verify.call_args_list[0].kwargs["inspect"], inspect)

    def test_build_has_no_execution_or_qualification_authority(self):
        selection = {"original_admission_sha256": "1"*64, "calibration_readback_sha256": {}}
        with patch.object(t, "pinned", return_value={}), \
                patch.object(t.selected, "selection", return_value=selection), \
                patch.object(t, "outstanding_inputs", return_value={self.fp: self.c}), \
                patch.object(t, "verified_snapshot", return_value=([], {"commit": "c"*40})), \
                patch.object(t, "ingest_ready", return_value={}), \
                patch.object(t, "verify_images", return_value=({"iva": {}}, {}, "3"*64)):
            report = t.build(selection_path=Path("/selection"), selection_pin="4"*64,
                inventory_path=Path("/inventory"), inventory_pin="5"*64,
                original=Path("/original"), plan_path=Path("/plan"), plan_pin="6"*64,
                parent=Path("/parent"), depth=180, registry=Path("/registry"),
                snapshot_commit="c"*40)
        self.assertFalse(report["launch_authorized"])
        self.assertFalse(report["qualification_claim"])
        self.assertTrue(all(not row["execution_authority"] for row in report["rows"]))
        self.assertEqual(Counter(row["first_review_option"] for row in report["rows"]), {"iva": 1})
        self.assertIn("does not establish never-issued", report["limitations"][0])
        self.assertEqual(set(report["ranking_scope"]["eligible_tools_outside_comparator_scope"]),
                         {"ivanka", "savage-denovo"})
        self.assertEqual(len(report["ranking_scope"]["admission_eligible_tools"]), 17)
        self.assertIn("does not exhaust", report["limitations"][-1])


class LocalSnapshotTests(unittest.TestCase):
    def test_same_signature_root_tree_verifier_for_local_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            commit = "a"*40
            signature = b"[GNUPG:] VALIDSIG "+branch_data.SIGNER.encode()+b" rest\n"
            tree = b"100644 blob "+b"b"*40+b"\tsnapshot.gz\0"
            def result(stdout=b"", stderr=b""):
                return subprocess.CompletedProcess([], 0, stdout, stderr)
            with patch.object(branch_data.subprocess, "run", side_effect=[
                result(stderr=signature), result(b"tree "+b"c"*40+b"\n\nmessage"),
                result(tree), result(b"fixture")]) as run:
                self.assertEqual(branch_data.read_local_commit(root, commit), b"fixture")
                self.assertEqual([call.args[0][3] for call in run.call_args_list],
                                 ["verify-commit", "cat-file", "ls-tree", "show"])
            with patch.object(branch_data.subprocess, "run", return_value=result(stderr=b"wrong")):
                with self.assertRaisesRegex(ValueError, "signer"):
                    branch_data.read_local_commit(root, commit)
            with patch.object(branch_data.subprocess, "run", side_effect=[
                    result(stderr=signature), result(b"parent "+b"c"*40+b"\n\nmessage")]):
                with self.assertRaisesRegex(ValueError, "root commit"):
                    branch_data.read_local_commit(root, commit)


if __name__ == "__main__":
    unittest.main()
