import copy
import unittest

from benchmarks import raw_multitruth_alignment as raw
from benchmarks.assembler_bench import raw_multitruth_audit as audit
from benchmarks.assembler_bench import mixture_canonical as c
from benchmarks.assembler_bench.mixture_publication import base_key


def proof(tool="ivanka", *, input_pin="a"*64, contigs=True):
    item = raw.score_panel((("truth_0", "AACCGGTT"), ("truth_1", "AACCGCTT")),
                           ["AACCGGTT", "AACCGCTT"] if contigs else ["AACCGGTT"])
    return {**item, "alias": "H001", "tool": tool, "image_sha256": "b"*64,
            "covered_sha256": "c"*64, "input_sha256": input_pin,
            "truth_sha256": "d"*64, "raw_sources": {
                "unstitched_contigs.fasta": {"sha256": "e"*64, "provenance": "pinned"}}}


class RawAuditTests(unittest.TestCase):
    def setUp(self):
        self.row = {"alias": "H001", "family": "equal_strains",
                    "truth_reference": {"truth_0": {"length": 8}, "truth_1": {"length": 8}},
                    "measurement_evidence": {"ivanka": {"image_sha256": "b"*64,
                                                        "output_sha256": "c"*64}},
                    "score": {"ivanka": 9000}, "diagnostics": {"ivanka": {c.COVERED: 8000}}}
        self.p = proof(contigs=False)
        self.registry = {"base": {base_key("H001", "ivanka", "b"*64, "c"*64): self.p}}
        self.view = {"values": {"ivanka": [5000, 5000]}}

    def test_measured_missing_truth_and_final_difference(self):
        a = audit.arm(self.row, "ivanka", self.registry, self.view)
        self.assertEqual((a["score"], a["weak_truth"], a["unmatched"]), (5000, 0, 1))
        self.assertEqual(a["state"], "native_fasta")
        s = audit.tool_summary([a])
        self.assertEqual(s["raw_minus_historical_final"]["covered"]["mean"], -3000)
        self.assertEqual(s["unmatched_truths"], {"0": 0, "1": 1, "2": 0})

    def test_missing_and_failure_not_zero(self):
        empty = {"base": {}}
        a = audit.arm(self.row, "ivanka", empty, {"values": {}})
        self.assertEqual(a, {"state": "raw_unavailable"})
        self.row["failures"] = ["ivanka"]
        b = audit.arm(self.row, "ivanka", self.registry, {"values": {}})
        self.assertEqual(b, {"state": "execution_failure"})
        self.assertEqual(audit.tool_summary([a, b])["raw_score"]["n"], 0)
        with self.assertRaisesRegex(ValueError, "failed arm"):
            audit.arm(self.row, "ivanka", self.registry, self.view)

    def test_reject_final_fallback_and_truth_mismatch(self):
        with self.assertRaisesRegex(ValueError, "canonical raw axes"):
            audit.arm(self.row, "ivanka", self.registry, {"values": {"ivanka": [9000, 8000]}})
        with self.assertRaisesRegex(ValueError, "unbound canonical"):
            audit.arm(self.row, "ivanka", {"base": {}}, self.view)
        self.row["truth_reference"]["truth_0"]["length"] = 7
        with self.assertRaisesRegex(ValueError, "truth roster"):
            audit.arm(self.row, "ivanka", self.registry, self.view)

    def test_matched_input_pairs_only(self):
        a = audit.arm(self.row, "ivanka", self.registry, self.view)
        b = {**a, "score": 4000}
        foreign = {**b, "input_identity": ("different",)}
        s = audit.compare([{"ivanka": a, "iva": b}, {"ivanka": a, "iva": foreign},
                           {"ivanka": a, "iva": {"state": "raw_unavailable"}}], "iva")
        self.assertEqual((s["compatible_pairs"], s["incompatible_pairs"],
                          s["missing_pairs"], s["wins"]), (1, 1, 1, 1))

    def test_version_exact_binding_and_original_input(self):
        base = audit.arm(self.row, "ivanka", self.registry, self.view)
        version = {"identity": "f"*64}
        case = {"canonical_alias": "H001", "cohort": "synthetic",
                "family": "equal_strains", "outcome": "success",
                "input_sha256": "a"*64, "evidence_sha256": "1"*64}
        p = {**proof(), "identity": version["identity"]}
        registry = {"versions": {"1"*64: p}}
        view = {"values": {"ivanka--"+"f"*64: [10000, 10000]}}
        a = audit.version_arm(self.row, case, version, registry, view, base)
        self.assertEqual((a["score"], a["unmatched"]), (10000, 0))
        p["input_sha256"] = case["input_sha256"] = "2"*64
        a = audit.version_arm(self.row, case, version, registry, view, base)
        self.assertEqual(a, {"state": "raw_unavailable", "original_input_unverified": True})
        p["identity"] = "3"*64
        with self.assertRaisesRegex(ValueError, "version raw binding"):
            audit.version_arm(self.row, case, version, registry, view, base)

    def test_version_not_observed_and_variant_exclusion(self):
        base = audit.arm(self.row, "ivanka", self.registry, self.view)
        version = {"identity": "f"*64}
        empty = {"values": {}}
        self.assertEqual(audit.version_arm(self.row, None, version, {}, empty, base),
                         {"state": "not_observed"})
        with self.assertRaisesRegex(ValueError, "unbound version raw"):
            audit.version_arm(self.row, None, version, {},
                              {"values": {"ivanka--"+"f"*64: [1, 1]}}, base)
        case = {"input_variant": "calibrated", "cohort": "synthetic",
                "canonical_alias": "H001", "family": "equal_strains"}
        with self.assertRaisesRegex(ValueError, "not an original"):
            audit.version_arm(self.row, case, version, {}, empty, base)

    def test_version_missing_raw_and_failed_do_not_score(self):
        base = audit.arm(self.row, "ivanka", self.registry, self.view)
        version = {"identity": "f"*64}
        case = {"canonical_alias": "H001", "cohort": "synthetic",
                "family": "equal_strains", "outcome": "success",
                "input_sha256": "a"*64, "evidence_sha256": "1"*64}
        empty = {"values": {}}
        registry = {"versions": {}}
        self.assertEqual(audit.version_arm(self.row, case, version, registry, empty, base),
                         {"state": "raw_unavailable"})
        case["outcome"] = "failure"
        self.assertEqual(audit.version_arm(self.row, case, version, registry, empty, base),
                         {"state": "execution_failure"})
        with self.assertRaisesRegex(ValueError, "failed version"):
            audit.version_arm(self.row, case, version, registry,
                              {"values": {"ivanka--"+"f"*64: [1, 1]}}, base)

    def test_version_pair_intersection_and_direction(self):
        base = audit.arm(self.row, "ivanka", self.registry, self.view)
        other = {**base, "score": 10000, "unmatched": 0, "weak_truth": 1.0}
        missing = {"state": "not_observed"}
        rows = {"H001": self.row, "H002": self.row}
        a = {"H001": other, "H002": missing}
        b = {"H001": base, "H002": base}
        result = audit.compare_versions(a, b, rows)["all"]
        self.assertEqual((result["compatible_pairs"], result["missing_pairs"],
                          result["wins"], result["both_assigned_a"],
                          result["both_assigned_b"]), (1, 1, 1, 1, 0))
        self.assertEqual(result["weaker_truth_difference"]["mean"], 1.0)
        reverse = audit.compare_versions(b, a, rows)["all"]
        self.assertEqual(reverse["losses"], 1)
        self.assertEqual(reverse["weaker_truth_difference"]["mean"], -1.0)

    def test_provenance_weakest_csv(self):
        p = copy.deepcopy(self.p)
        p["raw_sources"] = {"a": {"provenance": "historical_csv_native_prefix"},
                            "b": {"provenance": "historical_csv_proxy"}}
        self.assertEqual(audit.provenance(p), "historical_csv_proxy")
        p["raw_sources"]["c"] = {"provenance": "pinned"}
        with self.assertRaisesRegex(ValueError, "mixed raw provenance"):
            audit.provenance(p)


if __name__ == "__main__":
    unittest.main()
