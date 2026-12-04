"""Reviewed scratch loss never broadens automatic P0 retry eligibility."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.expanded import p0_scratch_loss as s
from benchmarks.expanded.p0_physical_evidence import failure_retry_plan
from benchmarks.expanded.p1_full464_controller import sha256
from benchmarks.test_p0_physical_evidence import case, IMAGE, COMMIT, HASHES

START = "2026-12-03T22:22:00Z"
END = "2026-12-03T22:23:00Z"
LOG = ("2026-12-03 22:22:33,143[INFO] Running merge_for_entropy\n"
       "2026-12-03 22:22:40,008[INFO] Running fastq_g2p\n"
       "FileNotFoundError: [Errno 2] No such file or directory: '/results/scratch/trimmed1.fastq'\n")


def write_batch(root, row, *, log=None):
    folder = root / row["case_id"]
    folder.mkdir(parents=True, exist_ok=True)
    if log is not None:
        (folder / "podman.log").write_text(log)
        (folder / "timing.json").write_text(json.dumps({"exit_code": 1, "seconds": 15.0,
            "timing_origin": "micall_in_container_monotonic_v1"}))
        row["result"]["source_hashes"] = {**HASHES,
            **{n: sha256(folder / n) for n in ("podman.log", "timing.json")}}
    (folder / "case.json").write_text(json.dumps(row))
    (root / "results.jsonl").write_text(json.dumps(row)+"\n")
    ids = [row["case_id"]]
    (root / "prepared_manifest.json").write_text(json.dumps({"candidate_image": IMAGE,
        "candidate_source_commit": COMMIT, "explicit_case_list": ids}))
    (root / "summary.json").write_text(json.dumps({"spawned": True,
        "prepared_manifest_sha256": sha256(root / "prepared_manifest.json"),
        "cases_selected": ids, "cases_completed": ids}))
    return folder


def failed_case():
    row = case()
    row["result"].update(status="failed", error="ValueError: invalid in-container timing",
        exit_code=1, returncode=1, score=None)
    row["guard"]["teardown"].update(method="exact_cid_inspect",
        absence_proof={"checked_at_utc": "2026-12-03T22:22:40Z", "observed_absent": True})
    return row


class ScratchLossTests(unittest.TestCase):
    def test_exact_scratch_loss_proposes_only(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve(); row = failed_case()
            write_batch(root, row, log=LOG)
            proposal = s.proposal(root, IMAGE, COMMIT, START, END)
            self.assertEqual(proposal["failure"]["missing_intermediate"], "trimmed1.fastq")
            self.assertFalse(proposal["failure"]["deletion_observed_directly"])
            self.assertFalse(proposal["failure"]["launch_authorized"])
            self.assertEqual(failure_retry_plan([root], IMAGE, COMMIT, include_missing_inputs=True), [])

    def test_refuse_unrelated_failure_or_unpinned_evidence(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            for log in (LOG.replace("trimmed1.fastq", "R1.fastq.gz"),
                        LOG.replace("Running merge_for_entropy", "other stage"),
                        LOG.replace("22:22:33", "22:21:33")):
                write_batch(root, failed_case(), log=log)
                with self.assertRaises(ValueError):
                    s.proposal(root, IMAGE, COMMIT, START, END)
            folder = write_batch(root, failed_case(), log=LOG)
            with self.assertRaises(ValueError):
                s.proposal(root, IMAGE, COMMIT, START, "2026-12-03T23:23:00Z")
            (folder / "podman.log").write_text(LOG+"changed")
            with self.assertRaisesRegex(ValueError, "raw receipt differs"):
                s.proposal(root, IMAGE, COMMIT, START, END)

    def test_recovery_requires_review_and_fresh_success(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve(); old = failed_case(); first = root/"first"; retry = root/"retry"
            write_batch(first, old, log=LOG)
            new = case(); new["guard"]["teardown"]["cid"] = "1"*64
            write_batch(retry, new)
            incident = root/"incident.json"
            incident.write_text(json.dumps(s.proposal(first, IMAGE, COMMIT, START, END)))
            rows = [{"id":"R001", "input_sha256":old["input_sha256"], "results":{"ivanka":old["result"]}}]
            kwargs = dict(incident=incident, incident_sha=sha256(incident), reviewer="operator",
                retry=(retry, sha256(retry/"results.jsonl")), scorer=lambda _: (21,"e"*64))
            out, audit = s.recover_reviewed(rows, [first], IMAGE, COMMIT, **kwargs)
            self.assertEqual(out[0]["results"]["ivanka"], new["result"])
            self.assertEqual(rows[0]["results"]["ivanka"], old["result"])
            self.assertFalse(audit[0]["deletion_observed_directly"])
            for change in ({"reviewer":" "},{"incident_sha":"0"*64},{"retry":(retry,"0"*64)}):
                with self.assertRaises(ValueError):
                    s.recover_reviewed(rows, [first], IMAGE, COMMIT, **{**kwargs, **change})
            new["guard"]["teardown"]["cid"] = old["guard"]["teardown"]["cid"]
            write_batch(retry, new)
            with self.assertRaisesRegex(ValueError, "reused original container"):
                s.recover_reviewed(rows, [first], IMAGE, COMMIT,
                    **{**kwargs,"retry":(retry,sha256(retry/"results.jsonl"))})
