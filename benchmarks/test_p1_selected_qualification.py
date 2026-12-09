import unittest
from pathlib import Path
import tempfile
import json
from types import SimpleNamespace
from unittest.mock import patch

from benchmarks.expanded import p1_selected_qualification as q
from benchmarks.expanded import p1_selected_execution as selected
from benchmarks.expanded import p1_selected_readback as readback
from benchmarks.expanded.calibration_execution import PARENT, TRUTH
from benchmarks.expanded.p1_full464_controller import input_fingerprint

SELECTION = "a" * 64


def all_parents():
    return [f"case-{i:03d}" for i in range(464)]


def parent_hashes(index):
    return {TRUTH: f"{index:064x}",
            "reads/R1.fastq.gz": f"{index + 1:064x}",
            "reads/R2.fastq.gz": f"{index + 2:064x}"}


def selection_fixture(originals=400):
    parents = all_parents()
    original = parents[:originals]
    replaced = parents[originals:]
    rows = ([{"parent": p, "status": "original_witness"} for p in original]
            + [{"parent": p, "status": "replacement_witness",
                "replacement": {"case": p + "-bg180"}} for p in replaced])
    choices = [{"parent": p, "plan_sha256": "p" * 64,
                "case": p + "-bg180"} for p in replaced]
    doc = {"rows": rows, "parent_cohort_sha256": PARENT,
           "original_admission_sha256": "o" * 64}
    inv = {"schema": selected.SCHEMA, "selection_sha256": SELECTION,
           "parent_cohort_sha256": PARENT, "all_witnessed": True,
           "cohort_adopted": False, "qualification_claim": False,
           "original_rival_reuse_only_for_original_inputs": True,
           "original_candidate_cases": original,
           "replacement_candidate_cases": choices,
           "unresolved_parents": []}
    return doc, inv


class InventoryIdentity(unittest.TestCase):
    def test_valid_complete_selection(self):
        doc, inv = selection_fixture()
        roster = q.inventory_identity(doc, inv, SELECTION)
        self.assertEqual(len(roster["original"]) + len(roster["replacement"]), 464)
        self.assertEqual(roster["outstanding"], [])

    def test_incomplete_or_drifting_selection_refused(self):
        doc, inv = selection_fixture()
        bad = [{**inv, "all_witnessed": False},
               {**inv, "unresolved_parents": ["case-000"]},
               {**inv, "cohort_adopted": True},
               {**inv, "qualification_claim": True},
               {**inv, "selection_sha256": "b" * 64},
               {**inv, "original_candidate_cases": inv["original_candidate_cases"][:-1]},
               {**inv, "replacement_candidate_cases": inv["replacement_candidate_cases"] + [inv["replacement_candidate_cases"][0]]}]
        for bad_inv in bad:
            with self.subTest(inv=bad_inv), self.assertRaises(ValueError):
                q.inventory_identity(doc, bad_inv, SELECTION)

    def test_rebuild_drift_refused(self):
        doc, inv = selection_fixture()
        plans = {"p" * 64: "/plan"}
        with patch.object(q.selected, "selection", return_value=doc), \
                patch.object(q.queue, "pinned", return_value=inv), \
                patch.object(q.selected, "build", return_value={**inv, "counts": {"original": 0}}):
            with self.assertRaisesRegex(ValueError, "independent rebuild"):
                q.verified_inventory("/selection", SELECTION, "/inventory", "i" * 64,
                                     "/original", plans)
        with patch.object(q.selected, "selection", return_value=doc), \
                patch.object(q.queue, "pinned", return_value=inv), \
                patch.object(q.selected, "build", return_value=inv) as build:
            self.assertEqual(q.verified_inventory("/selection", SELECTION, "/inventory",
                                                  "i" * 64, "/original", plans)[1], inv)
            build.assert_called_once()


class CandidateMatrix(unittest.TestCase):
    def spec(self):
        return {"schema": readback.SCHEMA, "qualification_claim": False,
                "candidate_source": "c" * 40, "candidate_image": "d" * 64}

    def progress(self, **changes):
        base = {"unsealed_batch_snapshots": [], "missing_existing_evidence": [],
                "candidate_observed": 464, "original_candidate_observed": 400,
                "replacement_candidate_observed": 64, "pending": []}
        return {**base, **changes}

    def run_matrix(self, rows, progress, inv, spec=None):
        expected = {f"case-{i:03d}" for i in range(464)}
        with patch.object(q.queue, "pinned", return_value=spec or self.spec()), \
                patch.object(q.readback, "collect", return_value=(rows, progress)):
            return q.candidate_matrix("/spec", "s" * 64, inv, expected)

    def rows(self):
        return [{"id": f"case-{i:03d}", "results": {"ivanka": {"sha256": "d" * 64, "status": "success"}}} for i in range(464)]

    def test_valid_sealed_matrix(self):
        doc, inv = selection_fixture()
        _, rows, progress, contract = self.run_matrix(self.rows(), self.progress(), inv)
        self.assertEqual(len(rows), 464)
        self.assertEqual(contract["source"], "c" * 40)

    def test_missing_duplicate_or_unsealed_attempts_refused(self):
        doc, inv = selection_fixture()
        rows = self.rows()
        cases = [(rows[:-1], self.progress()),
                 (rows[:-1] + [rows[0]], self.progress()),
                 (rows, self.progress(unsealed_batch_snapshots=[{"path": "/lane"}])),
                 (rows, self.progress(candidate_observed=463)),
                 (rows, self.progress(pending=[{"parent": "case-000", "tool": "ivanka"}]))]
        for bad_rows, progress in cases:
            with self.subTest(progress=progress), self.assertRaises(ValueError):
                self.run_matrix(bad_rows, progress, inv)

    def test_candidate_arm_requires_exact_image_and_terminal_status(self):
        _, inv = selection_fixture()
        for changes in ({"sha256": "e" * 64}, {"status": "pending"}, {"status": None}):
            rows = self.rows()
            rows[0]["results"]["ivanka"].update(changes)
            with self.assertRaises(ValueError):
                self.run_matrix(rows, self.progress(), inv)

    def test_frozen_or_malformed_candidate_identity_refused(self):
        doc, inv = selection_fixture()
        from benchmarks.expanded.p1_full464_controller import ORIGINAL_IVANKA_IMAGE
        for spec in ({**self.spec(), "candidate_image": ORIGINAL_IVANKA_IMAGE},
                     {**self.spec(), "candidate_source": "short"},
                     {**self.spec(), "candidate_image": "not-a-digest"}):
            with self.subTest(spec=spec), self.assertRaises(ValueError):
                self.run_matrix(self.rows(), self.progress(), inv, spec=spec)


class TruthBinding(unittest.TestCase):
    def setup_rows(self):
        parents = {name: parent_hashes(i) for i, name in enumerate(all_parents())}
        frozen = {name: {"truth_validation": {
            "schema": "ivanka.mixed_viral_truth_validation.v4",
            "cohort_sha256": PARENT, "valid": True}} for name in parents}
        registry = SimpleNamespace(cohort=PARENT, cases={
            name: {"input_sha256": input_fingerprint(parents[name]),
                   "truth_file_sha256": parents[name][TRUTH],
                   "truth_panel": [{"length": 100,
                                    "truth_sha256": parents[name][TRUTH]}]}
            for name in parents})
        doc, inv = selection_fixture()
        by_parent = {r["parent"]: r for r in doc["rows"]}
        rows = []
        for name in all_parents():
            if by_parent[name]["status"] == "original_witness":
                rows.append({"id": name, "input_sha256": registry.cases[name]["input_sha256"],
                             "truth_validation": frozen[name]["truth_validation"],
                             "results": {}})
            else:
                hashes = {TRUTH: parents[name][TRUTH],
                          "reads/R1.fastq.gz": "b" * 64,
                          "reads/R2.fastq.gz": "c" * 64}
                rows.append({"id": name, "selected_input": name + "-bg180",
                             "input_sha256": input_fingerprint(hashes),
                             "results": {"ivanka": {"status": "success", "per_truth": {
                                 "truth_0": {"length": 100,
                                             "truth_sha256": hashes[TRUTH]}}}}})
        choices = {r["parent"]: {**r, "candidate_sha256": {
            TRUTH: parents[r["parent"]][TRUTH],
            "reads/R1.fastq.gz": "b" * 64,
            "reads/R2.fastq.gz": "c" * 64},
            "input_sha256": input_fingerprint({TRUTH: parents[r["parent"]][TRUTH],
                "reads/R1.fastq.gz": "b" * 64,
                "reads/R2.fastq.gz": "c" * 64})}
            for r in inv["replacement_candidate_cases"]}
        inv = {**inv, "replacement_candidate_cases": list(choices.values())}
        return rows, inv, frozen, registry, parents

    def test_valid_binding_uses_unchanged_parent_proof(self):
        rows, inv, frozen, registry, parents = self.setup_rows()
        bound, bindings = q.bind_rows(rows, inv, frozen, registry, parents)
        self.assertEqual(len(bound), 464)
        self.assertTrue(all(b["parent_truth_sha256"] == b["selected_truth_sha256"]
                            and b["parent_proof_sha256"] == b["bound_proof_sha256"]
                            for b in bindings.values()))
        self.assertTrue(all(row["truth_validation"] for row in bound))

    def test_wrong_truth_or_admission_panel_refused(self):
        rows, inv, frozen, registry, parents = self.setup_rows()
        choice = inv["replacement_candidate_cases"][0]
        bad_inv = {**inv, "replacement_candidate_cases": [
            {**choice, "candidate_sha256": {**choice["candidate_sha256"],
                                           TRUTH: "f" * 64}}]}
        with self.assertRaisesRegex(ValueError, "unchanged parent truth"):
            q.bind_rows(rows, bad_inv, frozen, registry, parents)
        bad_registry = SimpleNamespace(cohort=PARENT, cases={
            **registry.cases,
            choice["parent"]: {**registry.cases[choice["parent"]],
                "truth_panel": [{"length": 100, "truth_sha256": "e" * 64}]}})
        with self.assertRaisesRegex(ValueError, "parent admission panel"):
            q.bind_rows(rows, inv, frozen, bad_registry, parents)
        bad_frozen = {**frozen, choice["parent"]: {"truth_validation": {
            **frozen[choice["parent"]]["truth_validation"], "cohort_sha256": "0" * 64}}}
        with self.assertRaisesRegex(ValueError, "pinned admission cohort"):
            q.bind_rows(rows, inv, bad_frozen, registry, parents)


class ReuseIdentity(unittest.TestCase):
    def fixture(self):
        frozen_hash = "f" * 64
        frozen = {"o": {"results": {"iva": {"score": 1, "sha256": "i" * 64}}}}
        inv = {"original_candidate_cases": ["o"],
               "replacement_candidate_cases": [{"parent": "r"}]}
        rows = [{"id": "o", "results": {
                    "ivanka": {"status": "success"},
                    "iva": {"score": 1, "sha256": "i" * 64,
                            "reused_from": {"case_id": "o",
                                            "results_sha256": frozen_hash,
                                            "image_sha256": "i" * 64}}}},
                {"id": "r", "provenance": {"parent_rival_reuse": False},
                 "results": {"ivanka": {"status": "success"}, "iva": {"score": 2}}}]
        return rows, frozen, frozen_hash, inv

    def test_exact_original_reuse_only(self):
        rows, frozen, frozen_hash, inv = self.fixture()
        counts = q.reuse_identity(rows, frozen, frozen_hash, inv)
        self.assertEqual(counts, {"original_reused_arms": 1,
                                  "original_cases": 1, "replacement_cases": 1})

    def test_replacement_parent_reuse_refused(self):
        rows, frozen, frozen_hash, inv = self.fixture()
        rows[1]["results"]["iva"]["reused_from"] = {
            "case_id": "r", "results_sha256": frozen_hash,
            "image_sha256": "i" * 64}
        with self.assertRaisesRegex(ValueError, "replacement arm"):
            q.reuse_identity(rows, frozen, frozen_hash, inv)
        rows, frozen, frozen_hash, inv = self.fixture()
        rows[0]["results"]["iva"]["reused_from"]["results_sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unproven original"):
            q.reuse_identity(rows, frozen, frozen_hash, inv)


class QualificationResources(unittest.TestCase):
    def test_only_original_rivals_receive_frozen_resource_observation(self):
        from benchmarks.assembler_bench.resource_peak import SCHEMA
        from benchmarks.expanded.gate_metrics import RAM_ORIGIN
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            name = "ivanka-bench-synth-x-iva"
            (root / "run-1.json").write_text(json.dumps({
                "schema": SCHEMA, "container_id": "run-1", "container_name": name,
                "samples": 2, "observation_ended": True, "peak_tree_rss_bytes_sampled": 100}))
            arm = {"status": "success", "container_name": name}
            rows = [{"id": "original", "results": {"ivanka": arm, "iva": arm}},
                    {"id": "replacement", "results": {"ivanka": arm, "iva": arm}}]
            inv = {"original_candidate_cases": ["original"]}
            with patch.object(readback.original, "DEFAULT_RESOURCES", str(root)):
                bound, proof = q.attach_original_resources(rows, inv, None)
                self.assertEqual(proof["receipt_count"], 1)
                self.assertEqual(bound[0]["results"]["iva"]["ram_origin"], RAM_ORIGIN)
                self.assertEqual(bound[0]["results"]["ivanka"], arm)
                self.assertEqual(bound[1], rows[1])
                with self.assertRaisesRegex(ValueError, "canonical frozen RAM"):
                    q.attach_original_resources(rows, inv, root / "other")

    def test_admission_keeps_actual_witness_tool(self):
        registry = SimpleNamespace(witness=lambda row: ["abyss"])
        selected = q.SelectedAdmission(registry, ["replacement"], {
            "replacement_witnesses": {"replacement": {"status": "verified", "tool": "iva"}}})
        self.assertEqual(selected.witness({"id": "original"}), ["abyss"])
        self.assertEqual(selected.witness({"id": "replacement"}), ["iva"])


class EvaluateAssembly(unittest.TestCase):
    def gate_report(self, passed=True):
        return {"pass": passed, "errors": [] if passed else ["rival:score:psi"],
                "comparisons": {"synthetic": {"iva": {"pass": None}}},
                "completeness": {"synthetic": {"complete": False, "deferred_to_p3": [
                    {"rival": "iva", "metric": "score", "reason": "no_pairs"}]}},
                "score_origins": {"synthetic": "origin"}, "alignment_revisions":
                {"synthetic": "revision"}, "psi_minimum_exponent": 1,
                "candidate_images_by_cohort": {"synthetic": ["d" * 64]},
                "benchmark_complete": False}

    def run_evaluate(self, passed=True):
        doc, inv = selection_fixture()
        roster = {"original": [], "replacement": [], "outstanding": []}
        registry = SimpleNamespace()
        witness = {"replacement_witness_counts": {"verified": 64},
                   "existing_rival_counts": {}, "replacement_witnesses": {}}
        parents = {name: {} for name in all_parents()}
        frozen = ({name: {} for name in parents}, "f" * 64)
        contract = {"source": "c" * 40, "image": "d" * 64}
        with patch.object(q, "verified_inventory", return_value=(doc, inv, roster)), \
                patch.object(q, "witness_identity", return_value=(registry, witness)), \
                patch.object(q, "parent_rows", return_value=parents), \
                patch.object(q.controller, "load_frozen", return_value=frozen), \
                patch.object(q, "candidate_matrix", return_value=(
                    {"inventory_path": "/inventory", "inventory_sha256": "i" * 64},
                    [], {"candidate_observed": 464, "unsealed_batch_snapshots": [],
                         "missing_existing_evidence": [], "pending": []}, contract)), \
                patch.object(q, "bind_rows", return_value=([], {
                    "x": {"replacement": True, "parent_truth_sha256": "t",
                          "registry_truth_sha256": "t", "selected_truth_sha256": "t",
                          "parent_proof_sha256": "p", "bound_proof_sha256": "p"}})), \
                patch.object(q, "reuse_identity", return_value={
                    "original_reused_arms": 0, "original_cases": 0,
                    "replacement_cases": 64}), \
                patch.object(q, "attach_original_resources", return_value=([], {"receipt_count": 0})), \
                patch.object(q.gate, "summarize_gate", return_value=self.gate_report(passed)):
            return q.evaluate("/selection", SELECTION, "/inventory", "i" * 64,
                              "/original", "/spec", "s" * 64, {"p" * 64: "/plan"})

    def test_numerical_result_is_reported_without_adoption(self):
        report = self.run_evaluate()
        self.assertTrue(report["p1_numerical_pass"])
        self.assertFalse(report["cohort_adopted"])
        self.assertFalse(report["qualification_claim"])
        self.assertFalse(report["tag_authorized"])
        self.assertEqual(report["completeness"]["p3_deferred_count"], 1)
        self.assertEqual(report["schema"], q.SCHEMA)

    def test_numerical_failure_stays_failed(self):
        self.assertFalse(self.run_evaluate(False)["p1_numerical_pass"])


if __name__ == "__main__":
    unittest.main()
