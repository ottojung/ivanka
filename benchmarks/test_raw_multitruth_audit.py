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
        for name, item in self.p["per_truth"].items():
            self.row["truth_reference"][name]["sequence_sha256"] = item["truth_sha256"]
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

    def test_same_length_foreign_truth_or_missing_digest_refused(self):
        for wrong in ("9"*64, None):
            with self.subTest(wrong=wrong):
                refs = self.row["truth_reference"]["truth_0"]
                refs["sequence_sha256"] = wrong
                with self.assertRaisesRegex(ValueError, "truth digest"):
                    audit.arm(self.row, "ivanka", self.registry, self.view)
                refs.pop("sequence_sha256")
                with self.assertRaisesRegex(ValueError, "truth digest"):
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
        version = {"identity": "f"*64, "source_commit": "a"*40}
        case = {"canonical_alias": "H001", "cohort": "synthetic",
                "family": "equal_strains", "outcome": "success",
                "input_sha256": "a"*64, "evidence_sha256": "1"*64,
                "source_commit": "b"*40}
        p = {**proof(), "identity": version["identity"]}
        registry = {"versions": {"1"*64: p}}
        view = {"values": {"ivanka--"+"f"*64: [10000, 10000]}}
        a = audit.version_arm(self.row, case, version, registry, view, base)
        self.assertEqual((a["score"], a["unmatched"]), (10000, 0))
        self.assertEqual(a["source_commit"], "b"*40)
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

    def version_fixture(self):
        rows = {alias: {**self.row, "alias": alias} for alias in ("H001", "H002")}
        base = audit.arm(self.row, "ivanka", self.registry, self.view)
        bases = {alias: {tool: base for tool in audit.ROSTER} for alias in rows}
        registry = {"versions": {}}
        view = {"tools": [], "rows": {alias: {"values": {}} for alias in rows}}

        def add(identity, alias, *, visible=True, extra=()):
            key = "ivanka--" + identity
            pin = identity
            case = {"canonical_alias": alias, "cohort": "synthetic",
                    "family": self.row["family"], "outcome": "success",
                    "input_sha256": "a"*64, "evidence_sha256": pin}
            registry["versions"][pin] = {**proof(), "alias": alias, "identity": identity}
            if visible:
                view["tools"].append(key)
                view["rows"][alias]["values"][key] = [10000, 10000]
            return {"identity": identity, "tool": "ivanka", "kind": "artifact",
                    "image_sha256": "b"*64, "cases": [case, *extra]}

        return rows, bases, registry, view, add

    def test_versions_preserve_exact_identity_and_isolate_overlays(self):
        rows, bases, registry, view, add = self.version_fixture()
        a, b, legacy, other = ("1"*64, "2"*64, "3"*64, "4"*64)
        variant = {"canonical_alias": "H002", "cohort": "synthetic",
                   "family": self.row["family"], "input_variant": "calibrated"}
        nonoriginal = {**variant, "canonical_alias": "H999", "input_variant": None}
        evidence = {"image_versions": [add(a, "H001", extra=(variant, nonoriginal)),
                                       add(b, "H001"), add(legacy, "H001", visible=False),
                                       add(other, "H002")]}
        versions, pairs = audit.versions(evidence, registry, rows, view, bases)
        self.assertEqual(set(versions), {a, b, other})
        self.assertEqual(versions[a]["excluded_variant_or_nonoriginal_cases"], 2)
        self.assertEqual(versions[a]["all"]["ivanka"]["measured"], 1)
        self.assertEqual([(p["a"], p["b"]) for p in pairs], [(a, b)])
        self.assertEqual(pairs[0]["all"]["compatible_pairs"], 1)

    def test_versions_reject_duplicate_case_and_identity(self):
        rows, bases, registry, view, add = self.version_fixture()
        v = add("1"*64, "H001")
        with self.assertRaisesRegex(ValueError, "duplicate version identity"):
            audit.versions({"image_versions": [v, v]}, registry, rows, view, bases)
        v["cases"].append(v["cases"][0])
        with self.assertRaisesRegex(ValueError, "duplicate original version case"):
            audit.versions({"image_versions": [v]}, registry, rows, view, bases)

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
