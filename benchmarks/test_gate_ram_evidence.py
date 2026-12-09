"""Provenance-bound RAM join between process-tree receipts and gate rows."""
import json
from pathlib import Path
import tempfile
import unittest

from benchmarks.assembler_bench.resource_peak import SCHEMA, load, peak_mib, snapshot
from benchmarks.expanded.gate_metrics import (
    RAM_ORIGIN,
    complete_ram,
    ram,
    ram_bounds,
)
from benchmarks.expanded.gate_ram_evidence import attach_resources

TOOLS = ("iva", "abyss", "haploflow", "megahit", "spades", "velvet")


def receipt(name, peak, samples=64, ended=True):
    return {name: {"container_name": name, "samples": samples,
                   "observation_ended": ended,
                   "peak_tree_rss_bytes_sampled": peak}}


def arm(name=None, score=9000, peak=None, origin=None):
    record = {"status": "success", "score": score,
              "argv": ["podman", "--name", name or "ivanka-bench-synth-x-y"]}
    if peak is not None:
        record["peak_sampled_rss_bytes"] = peak
    if origin is not None:
        record["ram_origin"] = origin
    return record


def row(names, peak=400000000):
    results = {"ivanka": arm("ivanka-bench-synth-x-ivanka")}
    for tool in TOOLS:
        results[tool] = arm(names[tool])
    return {"id": "case-s000", "results": results}


def resources(names, peak=400000000):
    merged = {}
    for name in ["ivanka-bench-synth-x-ivanka", *names.values()]:
        merged.update(receipt(name, peak))
    return merged


def attached(peak=1000):
    names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
    results = attach_resources([row(names)], resources(names, peak))[0]["results"]
    return {"ivanka": results["ivanka"], **{tool: results[tool] for tool in TOOLS}}


class GateRamEvidenceTests(unittest.TestCase):
    def test_argv_name_join_labels_ram_origin(self):
        names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
        attached = attach_resources([row(names)], resources(names))[0]
        for tool, record in attached["results"].items():
            self.assertEqual(record["peak_sampled_rss_bytes"], 400000000)
            self.assertEqual(record["ram_origin"], RAM_ORIGIN)
            self.assertEqual(ram(record), 400000000)

    def test_container_name_join_for_physical_style_rows(self):
        record = {"status": "success", "score": 100,
                  "container_name": "ivanka-bench-ivanka-phys-abc12345"}
        rows = attach_resources(
            [{"id": "s", "results": {"ivanka": record}}],
            receipt("ivanka-bench-ivanka-phys-abc12345", 1000))
        self.assertEqual(rows[0]["results"]["ivanka"]["ram_origin"], RAM_ORIGIN)

    def test_unended_or_single_sample_never_attaches(self):
        names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
        pending = resources(names)
        pending[names["iva"]]["observation_ended"] = False
        pending[names["abyss"]]["samples"] = 1
        attached = attach_resources([row(names)], pending)[0]["results"]
        self.assertNotIn("ram_origin", attached["iva"])
        self.assertNotIn("ram_origin", attached["abyss"])
        self.assertIsNone(ram(attached["iva"]))
        self.assertIsNone(peak_mib(pending, names["iva"]))
        self.assertIsNone(peak_mib(pending, names["abyss"]))

    def test_preexisting_differing_peak_never_relabeled(self):
        names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
        current = row(names)
        current["results"]["iva"]["peak_sampled_rss_bytes"] = 1
        attached = attach_resources([current], resources(names))[0]["results"]
        self.assertEqual(attached["iva"]["peak_sampled_rss_bytes"], 1)
        self.assertNotIn("ram_origin", attached["iva"])
        self.assertIsNone(ram(attached["iva"]))

    def test_incomplete_rows_cannot_fail_ram(self):
        names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
        attached = attach_resources([row(names)], resources(names))[0]["results"]
        candidate = dict(attached["ivanka"], peak_sampled_rss_bytes=10 ** 12,
                         ram_origin=RAM_ORIGIN)
        rivals = {tool: attached[tool] for tool in TOOLS}
        self.assertTrue(complete_ram(candidate, rivals, TOOLS))
        short = {tool: rivals[tool] for tool in TOOLS if tool != "velvet"}
        self.assertFalse(complete_ram(candidate, short, TOOLS))
        self.assertEqual(ram_bounds("case-s000", candidate, short, TOOLS), [])

    def test_efficiency_boundary_is_exact_70_percent(self):
        arms = attached()
        rivals = {tool: arms[tool] for tool in TOOLS}
        # A 2000-byte worst rival keeps the 105% bound clear of this boundary.
        rivals["abyss"] = dict(rivals["abyss"], peak_sampled_rss_bytes=2000)
        at_bound = dict(arms["ivanka"], peak_sampled_rss_bytes=1428,
                        ram_origin=RAM_ORIGIN)
        over_bound = dict(arms["ivanka"], peak_sampled_rss_bytes=1429,
                          ram_origin=RAM_ORIGIN)
        self.assertEqual(ram_bounds("case-s000", at_bound, rivals, TOOLS), [])
        self.assertEqual(ram_bounds("case-s000", over_bound, rivals, TOOLS),
                         ["case-s000:ivanka_below_70pct_best_ram_efficiency"])

    def test_worst_ram_boundary_is_exact_105_percent(self):
        arms = attached()
        rivals = {tool: arms[tool] for tool in TOOLS}
        at_bound = dict(arms["ivanka"], peak_sampled_rss_bytes=1050,
                        ram_origin=RAM_ORIGIN)
        over_bound = dict(arms["ivanka"], peak_sampled_rss_bytes=1051,
                          ram_origin=RAM_ORIGIN)
        self.assertEqual(ram_bounds("case-s000", at_bound, rivals, TOOLS), [])
        self.assertEqual(ram_bounds("case-s000", over_bound, rivals, TOOLS),
                         ["case-s000:ivanka_above_worst_competitor_ram"])

    def test_complete_row_enforces_efficiency_and_worst(self):
        names = {tool: f"ivanka-bench-synth-x-{tool}" for tool in TOOLS}
        attached = attach_resources([row(names, peak=1000)], resources(names, peak=1000))[0]["results"]
        rivals = {tool: attached[tool] for tool in TOOLS}
        heavy = dict(attached["ivanka"], peak_sampled_rss_bytes=3000,
                     ram_origin=RAM_ORIGIN)
        self.assertIn("case-s000:ivanka_below_70pct_best_ram_efficiency",
                      ram_bounds("case-s000", heavy, rivals, TOOLS))
        worst = dict(attached["ivanka"], peak_sampled_rss_bytes=1060,
                     ram_origin=RAM_ORIGIN)
        self.assertIn("case-s000:ivanka_above_worst_competitor_ram",
                      ram_bounds("case-s000", worst, rivals, TOOLS))
        light = dict(attached["ivanka"], peak_sampled_rss_bytes=900,
                     ram_origin=RAM_ORIGIN)
        self.assertEqual(ram_bounds("case-s000", light, rivals, TOOLS), [])


class ResourcePeakLoadTests(unittest.TestCase):
    @staticmethod
    def record(**changes):
        value = {"schema": SCHEMA, "container_id": "run-1",
                 "container_name": "ivanka-bench-synth-x-iva",
                 "samples": 2, "observation_ended": True,
                 "peak_tree_rss_bytes_sampled": 100}
        value.update(changes)
        return value

    @staticmethod
    def write(root, record, stem="run-1"):
        (root / f"{stem}.json").write_text(json.dumps(record))

    def test_load_accepts_verified_receipt_and_absent_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.write(Path(tmp), self.record())
            self.assertEqual(list(load(tmp)), ["ivanka-bench-synth-x-iva"])
            self.assertEqual(load(Path(tmp) / "absent"), {})
            # A non-directory path is refused before it is globbed.
            self.assertEqual(load(Path(tmp) / "run-1.json"), {})
        self.assertEqual(load(None), {})

    def test_snapshot_commits_to_exact_bytes_and_rejects_links(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            self.write(root, self.record())
            records, proof = snapshot(root)
            self.assertEqual(records, load(root))
            self.assertEqual(proof["receipt_count"], 1)
            self.assertEqual(len(proof["manifest_sha256"]), 64)
            original = root / "run-1.json"
            original.write_text(original.read_text() + "\n")
            self.assertNotEqual(snapshot(root)[1]["manifest_sha256"], proof["manifest_sha256"])
            target = root / "elsewhere"
            original.rename(target)
            original.symlink_to(target)
            with self.assertRaisesRegex(ValueError, "unsafe RAM"):
                snapshot(root)

    def test_load_rejects_unverified_receipts(self):
        cases = {
            "schema": self.record(schema="other"),
            "container id": self.record(container_id="elsewhere"),
            "name type": self.record(container_name=7),
            "name prefix": self.record(container_name="other-container"),
            "samples type": self.record(samples=True),
            "samples negative": self.record(samples=-1),
            "peak type": self.record(peak_tree_rss_bytes_sampled=1.5),
            "peak negative": self.record(peak_tree_rss_bytes_sampled=-1),
        }
        for label, record in cases.items():
            with self.subTest(label), tempfile.TemporaryDirectory() as tmp:
                self.write(Path(tmp), record)
                with self.assertRaises(ValueError):
                    load(tmp)

    def test_load_rejects_conflicting_duplicate_names(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.write(root, self.record(container_id="run-1"), "run-1")
            self.write(root, self.record(container_id="run-2"), "run-2")
            with self.assertRaises(ValueError):
                load(root)


if __name__ == "__main__":
    raise SystemExit(unittest.main())
