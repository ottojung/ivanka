"""Narrow registration and collection for one ordinary core campaign.

An ordinary campaign covers original canonical physical or synthetic arms of
a single exact previously measured Ivanka integrated image. Registration
happens before launch; only sealed terminal receipts reach the existing
version publication. No score is invented and no grant is consumed here.
"""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks.assembler_bench import version_publication as v
from benchmarks.expanded import p0_release_readback as p0rb
from benchmarks.expanded import p1_full464_controller as controller

SOURCE = "a" * 40
IMAGE = "b" * 64


def campaign_doc(cases, **override):
    doc = {"schema": "ivanka.core.parallel-campaign.v1", "owner": "tester",
           "candidate_source_commit": SOURCE, "candidate_image": IMAGE,
           "explicit_case_list": list(cases),
           "parallel_contract": {"priority": 0,
                                 "profile": {"threads": 2, "background": False}},
           "runner_sha256": "e" * 64, "receipt_sha256": "f" * 64,
           "armed": True, "calibration_plan_sha256": None,
           "calibration_rival": None, "admission_wait_seconds": 0,
           "producer_slots": None, "risk_order_sha256": None,
           "pregrant_wait_seconds": 0,
           "original_admission_wait_seconds": 0}
    doc.update(override)
    return doc


def seed_measured_image(registry):
    """Publish one prior measurement so the candidate counts as measured."""
    doc = v.version("ivanka", SOURCE, IMAGE)
    arm = {"status": "success", "score": 1.5}
    doc["cases"].append(v.case("R001", None, "real", "c" * 64, arm, "d" * 64))
    v.validate([doc])
    ready = Path(registry) / "ready"
    ready.mkdir(parents=True, exist_ok=True)
    (ready / "seed.json").write_bytes(v.encode([doc]))


def write_campaign(root, cases, **override):
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "campaign.json").write_text(json.dumps(campaign_doc(cases, **override)))
    return root


def fake_cohort(tmp):
    """Stand in for the pinned canonical cohort without private data."""
    cohort = Path(tmp) / "data" / "cohort.json"
    cohort.parent.mkdir(parents=True, exist_ok=True)
    cases = [{"id": f"clonal-s{i:03d}",
              "sha256": {"reads/R1.fastq.gz": f"{i:064x}",
                         "reads/R2.fastq.gz": f"{i + 1:064x}"}}
             for i in range(464)]
    cohort.write_text(json.dumps({"cases": cases}))
    return str(cohort.parent), {"cohort.json": controller.sha256(cohort)}


def pinned_data(testcase, tmp):
    """Redirect pinned canonical reads to scratch data and stub rivals."""
    data, pins = fake_cohort(tmp)
    data_patch = patch.object(controller, "DEFAULT_DATA", data)
    pins_patch = patch.dict(controller.PINS, pins)
    frozen_patch = patch.object(controller, "load_frozen",
                                return_value=({}, "f" * 64))
    rivals_patch = patch.object(p0rb, "canonical_inputs", return_value=({}, {}, None))
    for entered in (data_patch, pins_patch, frozen_patch, rivals_patch):
        testcase.addCleanup(entered.stop)
        entered.start()


class CoreCampaignTests(unittest.TestCase):
    def test_registration_rejects_non_ordinary_campaign(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            for bad in ({"armed": False},
                        {"calibration_plan_sha256": "c" * 64},
                        {"calibration_rival": "spades"},
                        {"explicit_case_list": []},
                        {"explicit_case_list": ["physical-canary-R001",
                                                "physical-canary-R001"]},
                        {"explicit_case_list": ["../escape"]},
                        {"explicit_case_list": ["not-a-canonical-case"]},
                        {"candidate_image": "c" * 64}):
                root = Path(tmp) / "campaign"
                write_campaign(root, ["physical-canary-R001"], **bad)
                with self.assertRaises(ValueError, msg=json.dumps(bad, sort_keys=True)):
                    v.register_core_campaign(root, registry=registry)

    def test_registration_requires_published_measurement(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            with self.assertRaises(ValueError):
                v.register_core_campaign(root, registry=registry)
            (registry / "ready").mkdir()
            (registry / "ready" / "corrupt.json").write_text("not json")
            seed_measured_image(registry)
            first = v.register_core_campaign(root, registry=registry)
            second = v.register_core_campaign(root, registry=registry)
            self.assertEqual(first, second)
            spec = json.loads((root / "version-source.json").read_bytes())
            self.assertEqual(spec["schema"], v.CORE_CAMPAIGN)

    def test_registration_accepts_verified_new_image_without_prior_measurement(self):
        from benchmarks.expanded import p1_bounded_pilot_runner as runner
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            root = write_campaign(Path(tmp) / "campaign", ["clonal-s000"])
            receipt = Path(tmp) / "receipt.json"
            with patch.object(runner, "require_portable_image_identity_verified") as verify:
                stem = v.register_core_campaign(root, registry=registry, portable_receipt=receipt)
                verify.assert_called_once_with(SOURCE, IMAGE, postbuild_receipt=receipt,
                                               postbuild_receipt_sha256="f" * 64)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            self.assertEqual(v.core_campaign_versions(req, doc), [])
            self.assertFalse((registry / "ready").exists())

    def test_new_image_registration_rejects_invalid_build_receipt(self):
        from benchmarks.expanded import p1_bounded_pilot_runner as runner
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            with patch.object(runner, "require_portable_image_identity_verified",
                              side_effect=ValueError("wrong build receipt")):
                with self.assertRaisesRegex(ValueError, "wrong build receipt"):
                    v.register_core_campaign(root, registry=registry,
                                             portable_receipt=Path(tmp) / "wrong.json")
            self.assertFalse((root / "version-source.json").exists())

    def test_registration_accepts_synthetic_roster(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["clonal-s000"])
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            self.assertEqual(req["kind"], "core-campaign")

    def test_collect_keeps_pending_case_unpublished(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = v.pinned(root / "version-source.json", req["sha256"])
            self.assertEqual(v.core_campaign_versions(req, doc), [])

    def test_collect_rejects_tampered_or_calibrated_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with self.assertRaises(ValueError):
                v.core_campaign_versions(req, {**doc, "campaign_sha256": "0" * 64})
            with self.assertRaises(ValueError):
                v.core_campaign_versions({**req, "preferred": True}, doc)
            calibrated = write_campaign(Path(tmp) / "calibrated",
                                        ["physical-canary-R001"],
                                        calibration_plan_sha256="c" * 64)
            (calibrated / "version-source.json").write_bytes(v.encode(
                {"schema": v.CORE_CAMPAIGN,
                 "campaign_path": str(calibrated / "campaign.json"),
                 "campaign_sha256": v.digest((calibrated / "campaign.json").read_bytes())}))
            pin = v.digest((calibrated / "version-source.json").read_bytes())
            cal_req = {"schema": v.REQUEST, "kind": "core-campaign",
                       "path": str(calibrated / "version-source.json"),
                       "sha256": pin, "preferred": False}
            cal_doc = json.loads((calibrated / "version-source.json").read_bytes())
            with self.assertRaises(ValueError):
                v.core_campaign_versions(cal_req, cal_doc)

    def test_physical_sealed_terminal_publishes_verified_score(self):
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            batch = root / "physical-canary-R001" / "result"
            batch.mkdir(parents=True)
            (batch / "summary.json").write_text("{}")
            fingerprint = "c" * 64
            hashes = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            arm = {"status": "success", "score": 2.5}
            row = {"case_id": "physical-canary-R001", "case_hashes": hashes,
                   "result": arm}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R001": {"input_sha256": fingerprint}},
                                            {"R001": hashes}, None)), \
                    patch.object(physical, "read_rows", return_value=[row]), \
                    patch.object(physical, "batch_rows",
                                 return_value=iter([("R001", fingerprint, arm)])), \
                    patch.object(p0rb, "verify_seal",
                                 return_value="e" * 64) as seal:
                versions = v.core_campaign_versions(req, doc)
            seal.assert_called_once_with(batch, row, hashes, IMAGE)
            v.validate(versions)
            published = versions[0]["cases"]
            self.assertEqual(len(published), 1)
            self.assertEqual(published[0]["canonical_alias"], "R001")
            self.assertEqual(published[0]["input_sha256"], fingerprint)
            self.assertEqual(published[0]["covered_score"], 2.5)
            self.assertEqual(published[0]["outcome"], "success")
            self.assertEqual(published[0]["evidence_sha256"],
                             v.digest(v.encode(arm)))

    def test_physical_uncovered_rescore_matches_sealed_outputs(self):
        from benchmarks import uncovered_scoring
        from benchmarks.expanded import p0_physical_evidence as physical
        for recorded in (True, False):
            with self.subTest(recorded=recorded), tempfile.TemporaryDirectory() as tmp:
                pinned_data(self, tmp)
                registry = Path(tmp) / "registry"
                registry.mkdir()
                seed_measured_image(registry)
                root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
                batch = root / "physical-canary-R001" / "result"
                (batch / "physical-canary-R001").mkdir(parents=True)
                (batch / "summary.json").write_text("{}")
                fingerprint = "c" * 64
                hashes = {"reads/R1.fastq.gz": "1" * 64,
                          "reads/R2.fastq.gz": "2" * 64}
                rescore = {"covered": {"score": 2.5, "output_sha256": "a" * 64},
                           "uncovered": {"score": 1.5, "output_sha256": "b" * 64},
                           "low_coverage": {}}
                arm = {"status": "success", "score": 2.5,
                       "output_sha256": {"conseq.csv": "a" * 64}}
                if recorded:
                    arm["uncovered_alignment"] = rescore
                    arm["output_sha256"]["conseq_all.csv"] = "b" * 64
                row = {"case_id": "physical-canary-R001", "case_hashes": hashes,
                       "result": arm}
                stem = v.register_core_campaign(root, registry=registry)
                req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
                doc = json.loads((root / "version-source.json").read_bytes())
                with patch.object(p0rb, "canonical_inputs",
                                  return_value=({"R001": {"input_sha256": fingerprint}},
                                                {"R001": hashes}, None)), \
                        patch.object(physical, "read_rows", return_value=[row]), \
                        patch.object(physical, "batch_rows",
                                     return_value=iter([("R001", fingerprint, arm)])), \
                        patch.object(p0rb, "verify_seal", return_value="e" * 64), \
                        patch.object(uncovered_scoring, "physical_panel",
                                     return_value="panel") as panel, \
                        patch.object(uncovered_scoring, "evaluate",
                                     return_value=rescore) as evaluate:
                    versions = v.core_campaign_versions(req, doc)
                published = versions[0]["cases"][0]
                self.assertEqual(published["covered_score"], 2.5)
                if recorded:
                    panel.assert_called_once()
                    evaluate.assert_called_once_with(batch / "physical-canary-R001",
                                                     panel="panel")
                    self.assertEqual(published["uncovered_score"], 1.5)
                else:
                    panel.assert_not_called()
                    evaluate.assert_not_called()
                    self.assertIsNone(published["uncovered_score"])

    def test_physical_uncovered_mismatch_is_rejected(self):
        from benchmarks import uncovered_scoring
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            batch = root / "physical-canary-R001" / "result"
            (batch / "physical-canary-R001").mkdir(parents=True)
            (batch / "summary.json").write_text("{}")
            fingerprint = "c" * 64
            hashes = {"reads/R1.fastq.gz": "1" * 64,
                      "reads/R2.fastq.gz": "2" * 64}
            recorded = {"covered": {"score": 2.5, "output_sha256": "a" * 64},
                        "uncovered": {"score": 1.5, "output_sha256": "b" * 64},
                        "low_coverage": {}}
            arm = {"status": "success", "score": 2.5, "uncovered_alignment": recorded,
                   "output_sha256": {"conseq.csv": "a" * 64,
                                     "conseq_all.csv": "b" * 64}}
            row = {"case_id": "physical-canary-R001", "case_hashes": hashes,
                   "result": arm}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            for measured in (recorded, {**recorded, "uncovered": {
                    "score": 1.5, "output_sha256": "0" * 64}}):
                with patch.object(p0rb, "canonical_inputs",
                                  return_value=({"R001": {"input_sha256": fingerprint}},
                                                {"R001": hashes}, None)), \
                        patch.object(physical, "read_rows", return_value=[row]), \
                        patch.object(physical, "batch_rows",
                                     return_value=iter([("R001", fingerprint, arm)])), \
                        patch.object(p0rb, "verify_seal", return_value="e" * 64), \
                        patch.object(uncovered_scoring, "physical_panel",
                                     return_value="panel"), \
                        patch.object(uncovered_scoring, "evaluate",
                                     return_value=measured):
                    if measured is recorded:
                        v.core_campaign_versions(req, doc)
                    else:
                        with self.assertRaises(ValueError):
                            v.core_campaign_versions(req, doc)

    def test_synthetic_refusal_does_not_block_other_sealed_arm(self):
        from benchmarks.expanded import p1_synthetic_readback as p1rb
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign",
                                  ["clonal-s000", "clonal-s001"])
            for case_id in ("clonal-s000", "clonal-s001"):
                batch = root / case_id / "result"
                batch.mkdir(parents=True)
                (batch / "summary.json").write_text("{}")
                (batch / "results.jsonl").write_text(
                    json.dumps({"case_id": case_id}) + "\n")
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            cohort = json.loads((Path(controller.DEFAULT_DATA) / "cohort.json").read_text())
            hashes = {row["id"]: row["sha256"] for row in cohort["cases"]}
            matrix = {"input_sha256": controller.input_fingerprint(hashes["clonal-s000"]),
                      "results": {"ivanka": {"status": "success", "score": 1.0}}}
            control = {"clonal-s000": {"truth_validation": {}, "family": "clonal"}}

            def refusal(root, row, source, image, data, case_hashes):
                return ({"case": row["case_id"]} if row["case_id"] == "clonal-s001"
                        else None)

            with patch.object(p1rb, "prelaunch_refusal", side_effect=refusal), \
                    patch.object(p1rb, "validate_batch",
                                 return_value=[{"case_id": "clonal-s000"}]) as validate, \
                    patch.object(p1rb, "verify_row",
                                 return_value={"status": "success", "score": 1.0}), \
                    patch.object(controller, "load_frozen",
                                 return_value=(control, "f" * 64)), \
                    patch.object(controller, "assemble_row", return_value=matrix), \
                    patch.object(v, "synthetic_rescore", return_value=None):
                versions = v.core_campaign_versions(req, doc)
            validate.assert_called_once()
            self.assertEqual(len(versions[0]["cases"]), 1)
            self.assertEqual(versions[0]["cases"][0]["canonical_alias"],
                             v.canonical()["clonal-s000"][0])

    def test_physical_prelaunch_refusal_skipped_and_does_not_block(self):
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            cases = ["physical-canary-R008", "physical-canary-R001"]
            root = write_campaign(Path(tmp) / "campaign", cases)
            hashes8 = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            hashes1 = {"reads/R1.fastq.gz": "3" * 64, "reads/R2.fastq.gz": "4" * 64}
            # Observed R008 structure: only case.json and bad_cycles.csv in case dir;
            # batch has prepared_manifest.json/results.jsonl/summary.json. No argv/CID/lease/teardown.
            bad_batch = root / "physical-canary-R008" / "result"
            case_dir = bad_batch / "physical-canary-R008"
            case_dir.mkdir(parents=True)
            (bad_batch / "summary.json").write_text("{}")
            (bad_batch / "prepared_manifest.json").write_text("{}")
            (case_dir / "bad_cycles.csv").write_text("fixture\n")
            bad_cycles = controller.sha256(case_dir / "bad_cycles.csv")
            refusal_row = {
                "case_id": "physical-canary-R008",
                "candidate_source_commit": SOURCE,
                "candidate_image": IMAGE,
                "case_hashes": hashes8,
                "input_sha256": controller.input_fingerprint(hashes8),
                "guard": {
                    "deadline_utc": None,
                    "heartbeat": "guard_owned_real_emitter",
                    "kernel_enforcement": None,
                    "lease": None,
                    "peak_rss": None,
                    "rss_sample_scope": None,
                    "status": "fail_closed",
                    "stop_retired_by": None,
                    "teardown": None,
                },
                "result": {
                    "argv": [],
                    "container_name": "ivanka-p1-pilot-acd2904c51a7c04661",
                    "diagnostics": {"physical_canary": True},
                    "error": "parallel_spawn_authority_unavailable",
                    "exit_code": None,
                    "guard_error": "parallel_spawn_authority_unavailable",
                    "guard_result": None,
                    "guard_teardown_error": None,
                    "per_truth": {},
                    "role": "physical_canary",
                    "score": None,
                    "score_origin": None,
                    "sha256": IMAGE,
                    "source_hashes": {**hashes8, "image_id": IMAGE,
                                      "bad_cycles.csv": bad_cycles},
                    "status": "failed",
                    "timing_origin": "micall_in_container_monotonic_v1",
                    "truth_used_at_assembly_time": False,
                },
                "role": "physical_canary",
                "schema": "ivanka.p1.bounded-pilot-case.v2",
                "status": "ATTEMPTED_NOT_QUALIFIED",
            }
            (case_dir / "case.json").write_text(json.dumps(refusal_row))
            (bad_batch / "results.jsonl").write_text(json.dumps(refusal_row) + "\n")

            good_batch = root / "physical-canary-R001" / "result"
            good_batch.mkdir(parents=True)
            (good_batch / "summary.json").write_text("{}")
            fingerprint1 = "c" * 64
            arm = {"status": "success", "score": 2.5}
            good_row = {"case_id": "physical-canary-R001", "case_hashes": hashes1,
                        "result": arm}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R008": {"input_sha256": controller.input_fingerprint(hashes8)},
                                             "R001": {"input_sha256": fingerprint1}},
                                            {"R008": hashes8, "R001": hashes1}, None)), \
                    patch.object(physical, "read_rows",
                                 side_effect=[[refusal_row], [good_row]]), \
                    patch.object(physical, "batch_rows",
                                 return_value=iter([("R001", fingerprint1, arm)])) as batch_rows, \
                    patch.object(p0rb, "verify_seal", return_value="e" * 64):
                versions = v.core_campaign_versions(req, doc)
            batch_rows.assert_called_once()
            self.assertEqual(len(versions[0]["cases"]), 1)
            self.assertEqual(versions[0]["cases"][0]["canonical_alias"], "R001")
            self.assertEqual(versions[0]["cases"][0]["covered_score"], 2.5)

    def test_physical_binding_unavailable_refusal_skipped_and_does_not_block(self):
        # Observed bridge R179 shape: pre-spawn watchdog binding failure with
        # no command, CID, lease or teardown. A verified no-spawn refusal is
        # skipped and must not poison the sealed sibling arm in the campaign.
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            cases = ["physical-canary-R179", "physical-canary-R001"]
            root = write_campaign(Path(tmp) / "campaign", cases)
            hashes9 = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            hashes1 = {"reads/R1.fastq.gz": "3" * 64, "reads/R2.fastq.gz": "4" * 64}
            bad_batch = root / "physical-canary-R179" / "result"
            case_dir = bad_batch / "physical-canary-R179"
            case_dir.mkdir(parents=True)
            (bad_batch / "summary.json").write_text("{}")
            (bad_batch / "prepared_manifest.json").write_text("{}")
            (case_dir / "bad_cycles.csv").write_text("fixture\n")
            bad_cycles = controller.sha256(case_dir / "bad_cycles.csv")
            refusal_row = {
                "case_id": "physical-canary-R179",
                "candidate_source_commit": SOURCE,
                "candidate_image": IMAGE,
                "case_hashes": hashes9,
                "input_sha256": controller.input_fingerprint(hashes9),
                "guard": {
                    "deadline_utc": None,
                    "heartbeat": "guard_owned_real_emitter",
                    "kernel_enforcement": None,
                    "lease": None,
                    "peak_rss": None,
                    "rss_sample_scope": None,
                    "status": "fail_closed",
                    "stop_retired_by": None,
                    "teardown": None,
                },
                "result": {
                    "argv": [],
                    "container_name": "ivanka-p1-pilot-8e8d4b8d6ecbaba015",
                    "diagnostics": {"physical_canary": True},
                    "error": "binding_unavailable",
                    "exit_code": None,
                    "guard_error": "binding_unavailable",
                    "guard_result": None,
                    "guard_teardown_error": None,
                    "per_truth": {},
                    "role": "physical_canary",
                    "score": None,
                    "score_origin": None,
                    "sha256": IMAGE,
                    "source_hashes": {**hashes9, "image_id": IMAGE,
                                      "bad_cycles.csv": bad_cycles},
                    "status": "failed",
                    "timing_origin": "micall_in_container_monotonic_v1",
                    "truth_used_at_assembly_time": False,
                },
                "role": "physical_canary",
                "schema": "ivanka.p1.bounded-pilot-case.v2",
                "status": "ATTEMPTED_NOT_QUALIFIED",
            }
            (case_dir / "case.json").write_text(json.dumps(refusal_row))
            (bad_batch / "results.jsonl").write_text(json.dumps(refusal_row) + "\n")

            good_batch = root / "physical-canary-R001" / "result"
            good_batch.mkdir(parents=True)
            (good_batch / "summary.json").write_text("{}")
            fingerprint1 = "c" * 64
            arm = {"status": "success", "score": 2.5}
            good_row = {"case_id": "physical-canary-R001", "case_hashes": hashes1,
                        "result": arm}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R179": {"input_sha256": controller.input_fingerprint(hashes9)},
                                             "R001": {"input_sha256": fingerprint1}},
                                            {"R179": hashes9, "R001": hashes1}, None)), \
                    patch.object(physical, "read_rows",
                                 side_effect=[[refusal_row], [good_row]]), \
                    patch.object(physical, "batch_rows",
                                 return_value=iter([("R001", fingerprint1, arm)])) as batch_rows, \
                    patch.object(p0rb, "verify_seal", return_value="e" * 64):
                versions = v.core_campaign_versions(req, doc)
            batch_rows.assert_called_once()
            self.assertEqual(len(versions[0]["cases"]), 1)
            self.assertEqual(versions[0]["cases"][0]["canonical_alias"], "R001")
            self.assertEqual(versions[0]["cases"][0]["covered_score"], 2.5)

    def test_physical_watchdog_interruption_left_pending_not_published_as_failure(self):
        # Observed bridge R120 shape: the container started and MiCall was
        # interrupted by a watchdog withdrawal after spawn, with exact CID
        # teardown proof but no score. Sealed interrupted infrastructure must
        # stay pending: never published as a scientific failure, never scored.
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            cases = ["physical-canary-R120", "physical-canary-R001"]
            root = write_campaign(Path(tmp) / "campaign", cases)
            hashes0 = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            hashes1 = {"reads/R1.fastq.gz": "3" * 64, "reads/R2.fastq.gz": "4" * 64}
            for case_id, hashes in (("physical-canary-R120", hashes0),
                                     ("physical-canary-R001", hashes1)):
                batch = root / case_id / "result"
                batch.mkdir(parents=True)
                (batch / "summary.json").write_text("{}")
            fingerprint1 = "c" * 64
            failed_arm = {"status": "failed", "error": "watchdog_failed",
                          "score": None}
            good_arm = {"status": "success", "score": 2.5}
            bad_row = {"case_id": "physical-canary-R120", "case_hashes": hashes0,
                       "result": failed_arm}
            good_row = {"case_id": "physical-canary-R001", "case_hashes": hashes1,
                        "result": good_arm}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R120": {"input_sha256": controller.input_fingerprint(hashes0)},
                                             "R001": {"input_sha256": fingerprint1}},
                                            {"R120": hashes0, "R001": hashes1}, None)), \
                    patch.object(physical, "read_rows",
                                 side_effect=[[bad_row], [good_row]]), \
                    patch.object(physical, "batch_rows",
                                 side_effect=[iter([("R120", controller.input_fingerprint(hashes0),
                                                     failed_arm)]),
                                              iter([("R001", fingerprint1, good_arm)])]), \
                    patch.object(p0rb, "verify_seal", return_value="e" * 64):
                versions = v.core_campaign_versions(req, doc)
            self.assertEqual(len(versions), 1)
            self.assertEqual(len(versions[0]["cases"]), 1)
            self.assertEqual(versions[0]["cases"][0]["canonical_alias"], "R001")
            self.assertEqual(versions[0]["cases"][0]["covered_score"], 2.5)

    def test_infrastructure_interruption_is_only_a_guard_teardown(self):
        closed = {"status": "fail_closed"}
        for reason in v.INFRASTRUCTURE_INTERRUPTIONS:
            arm = {"status": "failed", "error": reason, "score": None, "exit_code": None}
            self.assertTrue(v.infrastructure_interruption(arm, closed), reason)
        base = {"status": "failed", "error": "watchdog_unavailable", "score": None,
                "exit_code": None}
        for arm, guard in (({**base, "error": "wall_limit"}, closed),
                           ({**base, "error": "oom_kill"}, closed),
                           ({**base, "error": "rss"}, closed),
                           ({**base, "exit_code": 137}, closed),
                           ({**base, "score": 1.0}, closed),
                           ({**base, "status": "success"}, closed),
                           (base, {"status": "completed"}),
                           (base, None)):
            self.assertFalse(v.infrastructure_interruption(arm, guard), (arm, guard))

    def test_physical_identity_lost_teardown_left_pending(self):
        # Observed 0b532fe R060 shape: the guard lost the container's identity
        # after spawn and tore it down, fail_closed with no exit and no score.
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            cases = ["physical-canary-R060", "physical-canary-R001"]
            root = write_campaign(Path(tmp) / "campaign", cases)
            hashes0 = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            hashes1 = {"reads/R1.fastq.gz": "3" * 64, "reads/R2.fastq.gz": "4" * 64}
            for case_id in cases:
                batch = root / case_id / "result"
                batch.mkdir(parents=True)
                (batch / "summary.json").write_text("{}")
            fingerprint1 = "c" * 64
            lost = {"status": "failed", "error": "identity_lost", "score": None,
                    "exit_code": None}
            good_arm = {"status": "success", "score": 2.5}
            bad_row = {"case_id": "physical-canary-R060", "case_hashes": hashes0,
                       "result": lost, "guard": {"status": "fail_closed"}}
            good_row = {"case_id": "physical-canary-R001", "case_hashes": hashes1,
                        "result": good_arm, "guard": {"status": "completed"}}
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R060": {"input_sha256": controller.input_fingerprint(hashes0)},
                                             "R001": {"input_sha256": fingerprint1}},
                                            {"R060": hashes0, "R001": hashes1}, None)), \
                    patch.object(physical, "read_rows",
                                 side_effect=[[bad_row], [good_row]]), \
                    patch.object(physical, "batch_rows",
                                 side_effect=[iter([("R060", controller.input_fingerprint(hashes0),
                                                     lost)]),
                                              iter([("R001", fingerprint1, good_arm)])]), \
                    patch.object(p0rb, "verify_seal", return_value="e" * 64):
                versions = v.core_campaign_versions(req, doc)
            self.assertEqual([c["canonical_alias"] for c in versions[0]["cases"]], ["R001"])

    def test_synthetic_watchdog_teardown_left_pending(self):
        # Observed 0b532fe clonal-s002 shape: sealed, started, then torn down
        # because the watchdog withdrew readiness. Not a candidate failure.
        from benchmarks.expanded import p1_synthetic_readback as p1rb
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign",
                                  ["clonal-s000", "clonal-s001"])
            for case_id in ("clonal-s000", "clonal-s001"):
                batch = root / case_id / "result"
                batch.mkdir(parents=True)
                (batch / "summary.json").write_text("{}")
                (batch / "results.jsonl").write_text(
                    json.dumps({"case_id": case_id}) + "\n")
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            cohort = json.loads((Path(controller.DEFAULT_DATA) / "cohort.json").read_text())
            hashes = {row["id"]: row["sha256"] for row in cohort["cases"]}
            matrix = {"input_sha256": controller.input_fingerprint(hashes["clonal-s000"]),
                      "results": {"ivanka": {"status": "success", "score": 1.0}}}
            control = {"clonal-s000": {"truth_validation": {}, "family": "clonal"}}
            torn = {"case_id": "clonal-s001", "guard": {"status": "fail_closed"},
                    "result": {"status": "failed", "error": "watchdog_unavailable",
                               "score": None, "exit_code": None}}
            with patch.object(p1rb, "prelaunch_refusal", return_value=None), \
                    patch.object(p1rb, "validate_batch",
                                 side_effect=[[{"case_id": "clonal-s000"}], [torn]]), \
                    patch.object(p1rb, "verify_row",
                                 return_value={"status": "success", "score": 1.0}), \
                    patch.object(controller, "load_frozen",
                                 return_value=(control, "f" * 64)), \
                    patch.object(controller, "assemble_row", return_value=matrix) as assemble, \
                    patch.object(v, "synthetic_rescore", return_value=None):
                versions = v.core_campaign_versions(req, doc)
            assemble.assert_called_once()
            self.assertEqual([c["canonical_alias"] for c in versions[0]["cases"]],
                             [v.canonical()["clonal-s000"][0]])

    def test_physical_prelaunch_refusal_rejects_spawn_evidence(self):
        from benchmarks.expanded import p0_physical_evidence as physical
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R008"])
            hashes = {"reads/R1.fastq.gz": "1" * 64, "reads/R2.fastq.gz": "2" * 64}
            batch = root / "physical-canary-R008" / "result"
            case_dir = batch / "physical-canary-R008"
            case_dir.mkdir(parents=True)
            (batch / "summary.json").write_text("{}")
            (case_dir / "bad_cycles.csv").write_text("fixture\n")
            bad_cycles = controller.sha256(case_dir / "bad_cycles.csv")
            row = {
                "case_id": "physical-canary-R008",
                "candidate_source_commit": SOURCE,
                "candidate_image": IMAGE,
                "case_hashes": hashes,
                "input_sha256": controller.input_fingerprint(hashes),
                "result": {
                    "sha256": IMAGE, "truth_used_at_assembly_time": False,
                    "source_hashes": {**hashes, "image_id": IMAGE, "bad_cycles.csv": bad_cycles},
                    "status": "failed", "error": "parallel_spawn_authority_unavailable",
                    "guard_error": "parallel_spawn_authority_unavailable",
                    "argv": ["podman", "run"], "score": None, "per_truth": {},
                    "exit_code": None, "returncode": None, "guard_result": None,
                    "guard_teardown_error": None, "container_dead": None,
                    "teardown": None, "peak_sampled_rss_bytes": None,
                    "kernel_accounting": None, "final_dominant": None,
                },
                "guard": {"status": "fail_closed", "heartbeat": "guard_owned_real_emitter",
                          "lease": None, "deadline_utc": None, "teardown": None,
                          "peak_rss": None, "rss_sample_scope": None,
                          "kernel_enforcement": None, "stop_retired_by": None},
            }
            (case_dir / "case.json").write_text(json.dumps(row))
            (batch / "results.jsonl").write_text(json.dumps(row) + "\n")
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            with patch.object(p0rb, "canonical_inputs",
                              return_value=({"R008": {"input_sha256": controller.input_fingerprint(hashes)}},
                                            {"R008": hashes}, None)), \
                    patch.object(physical, "read_rows", return_value=[row]):
                with self.assertRaises(ValueError):
                    v.core_campaign_versions(req, doc)

    def test_synthetic_sealed_retry_after_refusal_is_published(self):
        from benchmarks.expanded import p1_synthetic_readback as p1rb
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["clonal-s000"])
            base = root / "clonal-s000" / "result"
            base.mkdir(parents=True)
            (base / "results.jsonl").write_text(
                json.dumps({"case_id": "clonal-s000"}) + "\n")
            retry = root / "clonal-s000" / "retry-0001" / "result"
            retry.mkdir(parents=True)
            (retry / "summary.json").write_text("{}")
            (retry / "results.jsonl").write_text(
                json.dumps({"case_id": "clonal-s000"}) + "\n")
            stem = v.register_core_campaign(root, registry=registry)
            req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
            doc = json.loads((root / "version-source.json").read_bytes())
            cohort = json.loads((Path(controller.DEFAULT_DATA) / "cohort.json").read_text())
            hashes = {row["id"]: row["sha256"] for row in cohort["cases"]}
            matrix = {"input_sha256": controller.input_fingerprint(hashes["clonal-s000"]),
                      "results": {"ivanka": {"status": "success", "score": 1.0}}}
            control = {"clonal-s000": {"truth_validation": {}, "family": "clonal"}}
            seen = []

            def refusal(batch, row, source, image, data, case_hashes):
                if Path(batch).parent.name == "clonal-s000":
                    return {"case": row["case_id"]}
                return None

            def validate(batch, *args, **kwargs):
                seen.append(Path(batch))
                return [{"case_id": "clonal-s000"}]

            with patch.object(p1rb, "prelaunch_refusal", side_effect=refusal), \
                    patch.object(p1rb, "validate_batch", side_effect=validate), \
                    patch.object(p1rb, "verify_row",
                                 return_value={"status": "success", "score": 1.0}), \
                    patch.object(controller, "load_frozen",
                                 return_value=(control, "f" * 64)), \
                    patch.object(controller, "assemble_row", return_value=matrix), \
                    patch.object(v, "synthetic_rescore", return_value=None):
                versions = v.core_campaign_versions(req, doc)
            self.assertEqual(seen, [retry])
            self.assertEqual(len(versions[0]["cases"]), 1)

    def test_synthetic_retry_requires_one_verified_base_refusal(self):
        from benchmarks.expanded import p1_synthetic_readback as p1rb
        for sealed in (1, 2):
            with self.subTest(sealed=sealed), tempfile.TemporaryDirectory() as tmp:
                pinned_data(self, tmp)
                registry = Path(tmp) / "registry"
                registry.mkdir()
                seed_measured_image(registry)
                root = write_campaign(Path(tmp) / "campaign", ["clonal-s000"])
                base = root / "clonal-s000" / "result"
                base.mkdir(parents=True)
                (base / "results.jsonl").write_text(
                    json.dumps({"case_id": "clonal-s000"}) + "\n")
                for attempt in range(1, sealed + 1):
                    retry = root / "clonal-s000" / f"retry-{attempt:04d}" / "result"
                    retry.mkdir(parents=True)
                    (retry / "summary.json").write_text("{}")
                stem = v.register_core_campaign(root, registry=registry)
                req = json.loads((registry / "requests" / (stem + ".json")).read_bytes())
                doc = json.loads((root / "version-source.json").read_bytes())
                with patch.object(p1rb, "prelaunch_refusal", return_value=None):
                    self.assertEqual(v.core_campaign_versions(req, doc), [])
                if sealed == 2:
                    with patch.object(p1rb, "prelaunch_refusal",
                                      return_value={"case": "clonal-s000"}):
                        with self.assertRaisesRegex(ValueError, "multiple sealed retries"):
                            v.core_campaign_versions(req, doc)

    def test_collect_wires_through_existing_publication(self):
        with tempfile.TemporaryDirectory() as tmp:
            pinned_data(self, tmp)
            registry = Path(tmp) / "registry"
            registry.mkdir()
            seed_measured_image(registry)
            root = write_campaign(Path(tmp) / "campaign", ["physical-canary-R001"])
            stem = v.register_core_campaign(root, registry=registry)
            with contextlib.redirect_stdout(io.StringIO()):
                v._collect(registry, request=stem)
            ready = json.loads((registry / "ready" / (stem + ".json")).read_bytes())
            self.assertEqual(ready, [])
