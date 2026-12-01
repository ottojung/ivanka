import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from p2_physical_pareto import (METHOD, MODULE_COMMIT, MODULE_SHA, TRACKS, compare, metrics,
                                observation, read_fingerprint,
                                read_tracks, sha, verify_sidecar)


class PhysicalParetoTests(unittest.TestCase):
    def test_shortening_is_not_automatically_better(self):
        left = {"status": "verified", "score": 6, "tracks": {TRACKS[0]: metrics([1] * 6)}}
        right = {"status": "verified", "score": 8,
                 "tracks": {TRACKS[0]: metrics([1] * 8 + [0, 0])}}
        result = compare(left, right, TRACKS[0])
        self.assertEqual(result["breadth_pareto"], "tradeoff")
        self.assertEqual(result["difference"]["supported_bases"], -2)
        self.assertEqual(result["difference"]["zero_count"], -2)
        self.assertIsNone(compare(left, {"status": "original_failed"}, TRACKS[0]))

    def test_read_tracks_recomputes_counts_and_rejects_invalid_interior(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "exact_coverage.csv"
            def write(interior):
                with path.open("w", newline="") as stream:
                    writer = csv.writer(stream)
                    writer.writerow(("contig", "position", *TRACKS))
                    writer.writerow(("s", 1, 3, interior))
                    writer.writerow(("s", 2, 0, 0))
            write(1)
            result = read_tracks(path, "s", 2)
            self.assertEqual(result[TRACKS[0]]["supported_bases"], 1)
            self.assertEqual(result[TRACKS[1]]["zero_count"], 1)
            write(4)
            with self.assertRaises(ValueError):
                read_tracks(path, "s", 2)

    def test_sidecar_binding_and_summary_recompute(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            consensus = root / "conseq.csv"
            consensus.write_text("region,consensus-percent-cutoff,sequence\ns,MAX,AC\n")
            table = root / "exact_coverage.csv"
            table.write_text("contig,position,exact_coverage,exact_coverage_overlapped\ns,1,3,1\ns,2,0,0\n")
            witness = [{"sha256": "1" * 64}, {"sha256": "2" * 64}]
            record = {"image_id": "image", "measurement": {"score": 2},
                      "input_sha256": read_fingerprint(witness),
                      "arm": {"image_id": "image", "artifact_dir": str(root),
                              "metrics": {"outputs": {"conseq.csv": {"sha256": sha(consensus)}}}}}
            doc = {"source_image_sha256": "image", "source_conseq_sha256": sha(consensus),
                   "source_fastq_sha256": ["1" * 64, "2" * 64], "method": METHOD,
                   "overlap_size": 70, "micall_exact_coverage_module_sha256": MODULE_SHA,
                   "micall_fork_source_commit": MODULE_COMMIT,
                   "contig": "s", "bases": 2,
                   "selected_sequence_sha256": hashlib.sha256(b"AC").hexdigest(),
                   "exact_coverage_sha256": sha(table), "uncovered": 1,
                   "tracks": read_tracks(table, "s", 2)}
            path = root / "provenance.json"
            path.write_text(json.dumps(doc))
            self.assertEqual(verify_sidecar(record, witness, path)["status"], "verified")
            doc["source_fastq_sha256"].reverse()
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "source binding"):
                verify_sidecar(record, witness, path)
            doc["source_fastq_sha256"].reverse()
            doc["tracks"][TRACKS[0]]["zero_count"] = 0
            path.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "track summary"):
                verify_sidecar(record, witness, path)

    def test_missing_sidecar_distinguishes_no_target_from_missing_data(self):
        with tempfile.TemporaryDirectory() as root:
            root = Path(root)
            consensus = root / "conseq.csv"
            consensus.write_text("region,consensus-percent-cutoff,sequence\n")
            witness = [{"sha256": "1" * 64}, {"sha256": "2" * 64}]
            row = {"sample": "private", "status": "finished", "failed": False,
                   "image_id": "image", "input_sha256": read_fingerprint(witness),
                   "arm": {"image_id": "image", "artifact_dir": str(root),
                           "metrics": {"outputs": {"conseq.csv": {"sha256": sha(consensus)}}}}}
            self.assertEqual(observation(row, witness, root, "ivanka")["status"], "no_final_MAX")
            consensus.write_text("region,consensus-percent-cutoff,sequence\ns,MAX,AC\n")
            self.assertEqual(observation(row, witness, root, "ivanka")["status"], "unverified_bound_source")
            row["arm"]["metrics"]["outputs"]["conseq.csv"]["sha256"] = sha(consensus)
            self.assertEqual(observation(row, witness, root, "ivanka")["status"], "missing_sidecar")
            row["input_sha256"] = "bad"
            self.assertEqual(observation(row, witness, root, "ivanka")["status"], "unverified_bound_source")
