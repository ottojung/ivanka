"""Hermetic tests for the PX cohort finalization boundary.

A completed tool must become exactly two publisher-shaped cohort files, one
nonqualifying benchmark receipt and a staged registry row - and only from
verified terminal receipts. Everything incomplete or corrupt refuses.
"""
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from assembler_bench import exploratory_policy, exploratory_publication
from assembler_bench import px_cohort_finalization as finalization
from assembler_bench import px_cohort_scheduler as sched
from assembler_bench import px_registry_migration as migration

TOOLS = ["skesa", "idba-ud", "minia", "ray", "unicycler", "tadpole",
         "soapdenovo2", "fermi-lite", "penguin", "savage-denovo"]
TARGET = "skesa"


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _source_commit(tool):
    return _sha("source:" + tool)[:40]


def _adapter(tool):
    return _sha("adapter:" + tool)[:40]


def _image(tool):
    return _sha("image:" + tool)


def _case_hashes():
    hashes = {}
    for cohort, count, prefix in (("physical", 198, "R"),
                                  ("synthetic", 464, "H")):
        for position in range(1, count + 1):
            alias = f"PX-{prefix}{position:03d}"
            hashes[cohort + "," + alias] = {
                "R1": _sha(f"{cohort}:{alias}:R1"),
                "R2": _sha(f"{cohort}:{alias}:R2")}
    return hashes


def _write(path, document):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, sort_keys=True) + "\n")
    return path


def _image_receipt(tool):
    return {
        "schema": "ivanka.exploratory.image.receipt.v1", "tool_id": tool,
        "source_commit": _source_commit(tool), "adapter_commit": _adapter(tool),
        "image_sha256": _image(tool), "qualifying": False,
        "native_binary_sha256": _sha("binary:" + tool)}


def _pilot_receipt(tool):
    return {
        "schema": "ivanka.exploratory.pilot.receipt.v1", "tool_id": tool,
        "source_commit": _source_commit(tool), "adapter_commit": _adapter(tool),
        "image_sha256": _image(tool), "qualifying": False,
        "physical": {"source_input_sha256": _sha("pilot:physical:" + tool),
                     "status": "success"},
        "synthetic": {"source_input_sha256": _sha("pilot:synthetic:" + tool),
                      "status": "success"}}


def _registry(root):
    receipts = Path(root) / "receipts"
    candidates = []
    for tool in TOOLS:
        image = _write(receipts / f"image-{tool}.json", _image_receipt(tool))
        pilot = _write(receipts / f"pilot-{tool}.json", _pilot_receipt(tool))
        item = {
            "id": tool, "name": tool, "source_repo":
            "https://github.com/ottojung/ivanka-test-" + tool,
            "source_commit": _source_commit(tool), "image_sha256": _image(tool),
            "status": "pilot", "qualifying": False,
            "rationale": "hermetic fixture",
            "image_evidence": {"path": str(image),
                               "sha256": sched.sha256_file(image)},
            "pilot_evidence": {"path": str(pilot),
                               "sha256": sched.sha256_file(pilot)},
        }
        if tool == "soapdenovo2":
            item.update(source_license="GPL-3.0", license_path="LICENSE",
                        replaces_blocked="vicuna")
        if tool == "fermi-lite":
            item.update(source_license="MIT", license_path="LICENSE.txt",
                        replaces_blocked="pehaplo")
        candidates.append(item)
    return {
        "schema": "ivanka.exploratory.assemblers.v1",
        "qualifying": False,
        "created_utc": "2026-11-21",
        "candidates": candidates,
        "baseline_assemblers": ["ivanka", "iva", "haploflow", "megahit",
                                "abyss", "spades", "velvet"],
        "adapter_baseline_commit": _sha("baseline")[:40],
        "adapter_branch_commits": {tool: _adapter(tool) for tool in TOOLS},
        "policy": {
            "dedicated_image_store_root":
                "/workspace/ivanka-exploratory-podman-20261121",
            "dedicated_podman_storage_conf":
                "/workspace/ivanka-exploratory-ten-20261121/storage.conf",
            "frozen_seven_manifest_sha256":
                "9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f",
            "max_concurrent_exploratory_workers": 1,
            "max_container_wall_seconds": 2400,
            "max_sampled_process_tree_rss_bytes": 4000000000,
            "min_workspace_free_bytes": 34359738368,
            "qualification_admission": "explicit_future_decision_only",
            "reference_blind_assembler_input": True,
            "retention": "hash minimal outputs and independently verified "
                         "metrics; remove only disposable scratch; never "
                         "touch frozen historical or shared project assets",
            "total_incremental_storage_bytes": 21474836480,
        },
        "blocked_original_candidates": [
            {"id": "vicuna", "name": "VICUNA", "qualifying": False,
             "not_qualifying": True, "image_sha256": None,
             "source_commit": "437843110f5e6b63087f57ded9b9c93654391451",
             "source_repo": "https://github.com/broadinstitute/mvicuna",
             "rationale": "diverse viral consensus assembly",
             "replacement": "soapdenovo2", "status": "source-only-infeasible",
             "blocked_reasons": ["no redistribution grant"]},
            {"id": "pehaplo", "name": "PEHaplo", "qualifying": False,
             "not_qualifying": True, "image_sha256": None,
             "source_commit": "eeb564329ed7f5b5b99d1b79a81d7962fc13eeca",
             "source_repo": "https://github.com/chjiao/PEHaplo",
             "rationale": "paired-end de novo viral haplotypes",
             "replacement": "fermi-lite", "status": "source-only-infeasible",
             "blocked_reasons": ["no auditable license text"]},
        ],
    }


def _write_target_arms(root, source, *, failures=None, omit=None,
                       corrupt=None, with_seconds=None):
    """Write the target tool's 662 receipts, results and one index."""
    receipts = Path(root) / "receipts"
    results = Path(root) / "results"
    failures = failures or {}
    with_seconds = with_seconds or set()
    entries = {}
    hashes = source.validate(collect_hashes=True)
    for cohort in sched.COHORTS:
        prefix = "R" if cohort == "physical" else "H"
        count = sched.EXPECTED_COUNTS[cohort]
        for position in range(1, count + 1):
            alias = f"PX-{prefix}{position:03d}"
            arm = {"tool_id": TARGET, "cohort": cohort, "alias": alias,
                   "source_commit": _source_commit(TARGET),
                   "adapter_commit": _adapter(TARGET),
                   "image_sha256": _image(TARGET),
                   "input_sha256": hashes[(cohort, alias)]}
            name = sched.receipt_id(arm)
            if name == omit:
                continue
            reason = failures.get(name)
            receipt = {
                "schema": sched.RECEIPT_SCHEMA, **arm,
                "qualifying": False, "terminal": True, "attempt": 1,
                "seconds": 100.0 + position,
                "outcome": "failure" if reason else "success",
                "failure_reason": reason,
                "output_sha256": None if reason else _sha("output:" + name),
            }
            path = _write(receipts / (name + ".json"), receipt)
            entries[name] = sched.sha256_file(path)
            if reason:
                continue
            row = {"alias": alias, "outcome": "success",
                   "score": float(position)}
            if name in with_seconds:
                row["seconds"] = 5.0
            if name == corrupt:
                row["score"] = "not-a-number"
            _write(results / (name + "-results.json"), {
                "schema": sched.RESULT_SCHEMA, "tool_id": TARGET,
                "source_commit": _source_commit(TARGET),
                "adapter_commit": _adapter(TARGET),
                "image_sha256": _image(TARGET), "cohort": cohort,
                "expected_sample_count": count, "samples": [row]})
    _write(receipts / "index.json",
           {"schema": sched.INDEX_SCHEMA, "entries": entries})
    return entries


class FinalizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.holder = tempfile.TemporaryDirectory()
        root = Path(cls.holder.name)
        cls.registry = root / "registry.json"
        _write(cls.registry, _registry(root))
        cls.source = migration.InjectedCaseSource(_case_hashes())
        cls.root = root

    @classmethod
    def tearDownClass(cls):
        cls.holder.cleanup()

    def setUp(self):
        self.holder = tempfile.TemporaryDirectory()
        self.work = Path(self.holder.name) / "runtime"
        shutil.copytree(self.root, self.work)
        self.registry = self.work / "registry.json"
        # Rebind every receipt path to this isolated copy of the runtime.
        _write(self.registry, _registry(self.work))

    def tearDown(self):
        self.holder.cleanup()

    def _finalize(self, **kwargs):
        return finalization.finalize_tool(
            self.work, self.registry, TARGET, source=self.source,
            provenance_root=self.work / "receipts",
            now="20261212T000000Z", **kwargs)

    def test_full_tool_becomes_publishable_benchmark(self):
        _write_target_arms(self.work, self.source)
        summary = self._finalize()
        receipt = json.loads(
            Path(summary["benchmark_receipt"]).read_bytes())
        self.assertTrue(receipt["completed_nonqualifying_cohort"])
        self.assertFalse(receipt["qualifying"])
        self.assertEqual(receipt["tool_id"], TARGET)
        self.assertEqual(set(receipt["per_sample_results_sha256"]),
                         set(sched.COHORTS))
        staged = summary["staged_registry"]
        data = exploratory_policy.checked(
            staged, provenance_root=self.work / "receipts")
        item = next(x for x in data["candidates"] if x["id"] == TARGET)
        self.assertEqual(item["status"], "benchmarked")
        self.assertEqual(item["benchmark_evidence"]["path"],
                         summary["benchmark_receipt"])
        # The active registry was never rewritten.
        active = exploratory_policy.checked(
            self.registry, provenance_root=self.work / "receipts")
        self.assertEqual(
            next(x for x in active["candidates"] if x["id"] == TARGET)["status"],
            "pilot")
        # The public publisher accepts both attested cohort files.
        with mock.patch.object(exploratory_policy, "PROVENANCE_ROOT",
                               self.work / "receipts"):
            snapshot = exploratory_publication.build(
                Path(staged), results={TARGET: [
                    receipt["cohorts"][cohort]["results_path"]
                    for cohort in sched.COHORTS]})
        exploratory_publication.validate(snapshot)
        entry = next(x for x in snapshot["candidates"] if x["id"] == TARGET)
        self.assertEqual(entry["results_status"], "verified-benchmark")
        self.assertEqual(len(entry["samples"]), 662)

    def test_missing_arm_refuses_before_writing(self):
        omit = f"{TARGET}-physical-PX-R001"
        _write_target_arms(self.work, self.source, omit=omit)
        with self.assertRaisesRegex(finalization.FinalizationError,
                                    "is not final"):
            self._finalize()
        self.assertFalse((self.work / "receipts" / "finalization").exists())

    def test_corrupt_result_refuses(self):
        corrupt = f"{TARGET}-physical-PX-R002"
        _write_target_arms(self.work, self.source, corrupt=corrupt)
        with self.assertRaisesRegex(finalization.FinalizationError,
                                    "no genuine score"):
            self._finalize()

    def test_terminal_failures_are_published_honestly(self):
        name = f"{TARGET}-synthetic-PX-H003"
        _write_target_arms(self.work, self.source,
                          failures={name: "wall_limit"})
        summary = self._finalize()
        cohort = json.loads(Path(
            summary["cohorts"]["synthetic"]["results_path"]).read_bytes())
        row = next(x for x in cohort["samples"] if x["alias"] == "PX-H003")
        self.assertEqual(row, {"alias": "PX-H003", "outcome": "failure",
                               "failure_reason": "wall_limit"})

    def test_receipt_seconds_backfill_is_counted(self):
        _write_target_arms(self.work, self.source,
                          with_seconds={f"{TARGET}-physical-PX-R004"})
        summary = self._finalize()
        self.assertEqual(summary["receipt_seconds_fallback_arms"], 661)
        cohort = json.loads(Path(
            summary["cohorts"]["physical"]["results_path"]).read_bytes())
        row = next(x for x in cohort["samples"] if x["alias"] == "PX-R004")
        self.assertEqual(row["seconds"], 5.0)
        other = next(x for x in cohort["samples"] if x["alias"] == "PX-R005")
        self.assertEqual(other["seconds"], 105.0)

    def _finalized_target(self):
        _write_target_arms(self.work, self.source)
        summary = self._finalize()
        staged = Path(summary["staged_registry"])
        data = exploratory_policy.checked(
            staged, provenance_root=self.work / "receipts")
        plan = {"active_registry": "registry.json", "tool_id": TARGET}
        return plan, staged, data

    def test_migration_refuses_a_benchmark_receipt_from_a_moved_index(self):
        plan, staged, data = self._finalized_target()
        # The exact finalization is current: it binds this registry and index.
        migration.verify_additive(self.work, plan, staged, data)
        index = self.work / "receipts" / "index.json"
        document = json.loads(index.read_text())
        # One later terminal receipt is enough: the published rows no longer
        # describe the cohort, even though the old benchmark receipt parses.
        document["entries"][f"{TARGET}-synthetic-PX-H001"] = "0" * 64
        _write(index, document)
        with self.assertRaisesRegex(migration.MigrationError,
                                    "receipt index"):
            migration.verify_additive(self.work, plan, staged, data)

    def test_migration_refuses_a_benchmark_receipt_from_another_registry(self):
        plan, staged, data = self._finalized_target()
        document = json.loads(self.registry.read_text())
        document["created_utc"] = "2026-11-22"
        _write(self.registry, document)
        with self.assertRaisesRegex(migration.MigrationError,
                                    "active registry"):
            migration.verify_additive(self.work, plan, staged, data)

    def test_publication_and_scheduler_failure_sets_agree(self):
        self.assertEqual(exploratory_publication.FAILURES,
                         sched.FAILURE_REASONS)


if __name__ == "__main__":
    unittest.main()
