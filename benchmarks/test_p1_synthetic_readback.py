"""Resumption uses exact source/image receipts, never a cross-version union."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import p1_synthetic_readback as r
from benchmarks.expanded.p1_full464_controller import input_fingerprint

SOURCE = "a"*40
IMAGE = "b"*64
FROZEN = "c"*64
CASE = "clonal-s000"


def write(path, value):
    path.write_text(json.dumps(value) + "\n")


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ReadbackTests(unittest.TestCase):
    def test_exact_prefix_mixed_image_and_summary_drift(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            manifest = {"candidate_source_commit": SOURCE, "candidate_image": IMAGE,
                        "candidate_image_contract": {"image_digest": IMAGE},
                        "truth_used_at_assembly_time": False,
                        "shared_px_boundary": {"shared": True},
                        "explicit_case_list": [CASE, "clonal-s001"]}
            write(root / "prepared_manifest.json", manifest)
            row = {"case_id": CASE}
            write(root / "results.jsonl", row)
            self.assertEqual(r.validate_batch(root, SOURCE, IMAGE,
                             manifest["explicit_case_list"], FROZEN), [row])
            with self.assertRaises(ValueError):
                r.validate_batch(root, SOURCE, "d"*64,
                                 manifest["explicit_case_list"], FROZEN)
            write(root / "summary.json", {
                "prepared_manifest_sha256": hash_file(root / "prepared_manifest.json"),
                "frozen_results_sha256": FROZEN, "cases_completed": [CASE]})
            self.assertEqual(len(r.validate_batch(root, SOURCE, IMAGE,
                             manifest["explicit_case_list"], FROZEN)), 1)
            write(root / "results.jsonl", {"case_id": "clonal-s001"})
            with self.assertRaises(ValueError):
                r.validate_batch(root, SOURCE, IMAGE,
                                 manifest["explicit_case_list"], FROZEN)

    def test_terminal_score_and_ram_bound_to_actual_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = root / "data"
            folder = root / CASE
            folder.mkdir()
            case = data / CASE
            (case / "reads").mkdir(parents=True)
            for n in ("R1", "R2"):
                (case / "reads" / (n+".fastq.gz")).write_bytes(n.encode())
            (case / "hidden-truth").mkdir()
            (case / "hidden-truth/haplotypes.fasta").write_text(">t\nACGT\n")
            hashes = {p: hash_file(case / p) for p in
                      ("reads/R1.fastq.gz", "reads/R2.fastq.gz",
                       "hidden-truth/haplotypes.fasta")}
            write(case / "manifest.json", {"sha256": hashes,
                  "hidden_truth_file": "hidden-truth/haplotypes.fasta"})
            argv = ["podman", "-v", "/in:/reads:ro", "-v", "/out:/results:rw",
                    "-v", "/timer:/ivanka-timer.py:ro", IMAGE,
                    "/reads/R1.fastq.gz", "/reads/R2.fastq.gz"]
            write(folder / "argv.json", argv)
            (folder / "podman.log").write_text("fixture")
            measurement = {"score": 10000, "source": {"per_truth": {"truth_0": {}},
                           "conseq_csv_sha256": "d"*64}}
            result = {"sha256": IMAGE, "truth_used_at_assembly_time": False,
                      "source_hashes": {**hashes, "image_id": IMAGE,
                          "argv.json": hash_file(folder / "argv.json"),
                          "podman.log": hash_file(folder / "podman.log")},
                      "argv": argv, "status": "success", "score": 10000,
                      "score_origin": r.MULTITRUTH_SCORE_ORIGIN, "container_dead": True,
                      "per_truth": measurement["source"]["per_truth"],
                      "final_dominant": measurement["source"],
                      "peak_sampled_rss_bytes": 100,
                      "rss_sample_scope": "whole_container_process_tree"}
            row = {"case_id": CASE, "candidate_source_commit": SOURCE,
                   "candidate_image": IMAGE, "case_hashes": hashes,
                   "input_sha256": input_fingerprint(hashes), "result": result,
                   "guard": {"status": "completed", "peak_rss": 100,
                             "rss_sample_scope": "whole_container_process_tree",
                             "teardown": {"cid": "e"*64, "fresh_absence_check": True,
                                          "container_removed": True}}}
            write(folder / "case.json", row)
            with patch.object(r, "evaluate_final_alignment", return_value=measurement):
                self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
                                 ["ram_origin"], r.RAM_ORIGIN)
                result["ram_origin"] = r.RAM_ORIGIN
                row["guard"]["peak_rss"] = 99
                write(folder / "case.json", row)
                with self.assertRaises(ValueError):
                    r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
                row["guard"]["peak_rss"] = 100
                result["score"] = 9999
                write(folder / "case.json", row)
                with self.assertRaises(ValueError):
                    r.verify_row(root, row, SOURCE, IMAGE, data, hashes)
            result.update(status="failed", score=None, error="no assembly")
            write(folder / "case.json", row)
            self.assertEqual(r.verify_row(root, row, SOURCE, IMAGE, data, hashes)["status"], "failed")
