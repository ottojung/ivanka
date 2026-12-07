"""Provenance-bound RAM join between process-tree receipts and gate rows."""
import unittest

from benchmarks.assembler_bench.resource_peak import peak_mib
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


if __name__ == "__main__":
    raise SystemExit(unittest.main())
