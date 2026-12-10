"""Frozen PX build lineages stay regenerable, pinned and nonqualifying."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from assembler_bench import adapter_branch_refs
from exploratory_builds import plan


CLINICAL_MASTER = "8458f9e5d34c39a6694b1fb6a40e055d7ce89553"
# Every frozen comparison lineage is the exact adapter pinned by the live
# pilot registry, not the eeca0381 fork lineage still recorded for the other
# explorers. ``parent`` is the adapter commit's immediate parent.
EXPECTED = {
    "unicycler": {
        "branch": "bench/minimal-8458f9e5-unicycler-20261123",
        "commit": "5ad7874fe193043fa378063efc123018bff546da",
        "parent": CLINICAL_MASTER,
    },
    "tadpole": {
        "branch": "bench/minimal-8458f9e5-tadpole-headers-20261124",
        "commit": "3fd7f695c378875fd7b3b80ca263601a66476c2f",
        "parent": "3bada6131be34aa4305940ebced6e7f97e68868f",
    },
    "soapdenovo2": {
        "branch": "bench/minimal-8458f9e5-soapdenovo2-readlen-20261124",
        "commit": "39cfa22fad92157680382d1ea124b70b2e8515b3",
        "parent": "02aff63992d68ba4a9c98e6917ad27bb402a58f1",
    },
    "fermi-lite": {
        "branch": "bench/frozen-8458f9e5-fermi-lite-20261123",
        "commit": "7947c2a201cf942ca11e76faf0f3a23a900c0d5c",
        "parent": CLINICAL_MASTER,
    },
}


class TestFrozenBuildLineages(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(plan.PLANS.read_text())
        self.rows = {row["id"]: row for row in self.document["builds"]}

    def check_mutant(self, change):
        mutated = copy.deepcopy(self.document)
        change(mutated)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "build_plans.json"
            target.write_text(plan.dumps(mutated))
            with self.assertRaises(ValueError):
                plan.validate_document(target, plan.REGISTRY)

    def test_committed_plan_is_byte_identical_to_regeneration(self):
        self.assertEqual(plan.dumps(plan.generate()), plan.PLANS.read_text())

    def test_frozen_tool_set_matches_verified_lineages(self):
        self.assertEqual(plan.FROZEN_TOOLS, set(EXPECTED))
        self.assertEqual(set(plan.RECIPES), set(EXPECTED))
        self.assertEqual(set(plan.BASELINES), set(EXPECTED))
        self.assertEqual(set(plan.FROZEN_LINEAGE), set(EXPECTED))

    def test_frozen_tools_bind_donor_containerfile_on_clinical_master(self):
        for tool, expected in EXPECTED.items():
            with self.subTest(tool=tool):
                row = self.rows[tool]
                joined = " ".join(row["command_template"])
                self.assertEqual(row["adapter_branch"], expected["branch"])
                self.assertEqual(row["adapter_branch"],
                                 plan.ADAPTER_BRANCHES[tool])
                self.assertEqual(row["adapter_commit"], expected["commit"])
                self.assertEqual(row["common_baseline_commit"],
                                 CLINICAL_MASTER)
                self.assertEqual(row["recipe"], "Containerfile.assembler-bench")
                self.assertIn("MICALL_BASE_COMMIT=" + CLINICAL_MASTER, joined)
                self.assertIn("MICALL_SOURCE_COMMIT=" + expected["commit"],
                              joined)
                self.assertIn("ASSEMBLER_TOOL_IMAGE={ASSEMBLER_TOOL_IMAGE}",
                              joined)
                self.assertNotIn("MICALL_FORK_SOURCE_COMMIT", joined)
                self.assertFalse(row["build_ready"])
                self.assertTrue(row["blockers"])

    def test_frozen_lineage_records_match_staged_fixtures(self):
        for tool, expected in EXPECTED.items():
            with self.subTest(tool=tool):
                lineage = json.loads(plan.FROZEN_LINEAGE[tool].read_text())
                self.assertEqual(lineage["clinical_master"], CLINICAL_MASTER)
                self.assertEqual(lineage["adapter_branch"], expected["branch"])
                self.assertEqual(lineage["adapter_commit"], expected["commit"])
                self.assertEqual(lineage["adapter_parent"], expected["parent"])
                self.assertNotEqual(lineage["superseded_lineage"]["commit"],
                                    lineage["adapter_commit"])
                self.assertEqual(lineage["adapter_repo"],
                                 "https://github.com/ottojung/MiCall.git")
                self.assertEqual(lineage["recipe"],
                                 "Containerfile.assembler-bench")
                self.assertEqual(
                    adapter_branch_refs.branch_for(tool, expected["commit"]),
                    expected["branch"])
                fixtures = (plan.FROZEN_LINEAGE[tool].parent
                            / "fixtures" / ("frozen-" + tool))
                for name, digest in lineage["staged_file_sha256"].items():
                    with self.subTest(file=name):
                        blob = (fixtures / name).read_bytes()
                        self.assertEqual(hashlib.sha256(blob).hexdigest(),
                                         digest)
                staged = lineage["staged_file_sha256"]
                args = self.rows[tool]["recipe_args"]
                self.assertEqual(args["BENCHMARK_ASSEMBLER_SHA256"],
                                 staged["benchmark_assembler.py"])
                self.assertEqual(args["BENCHMARK_TEST_SHA256"],
                                 staged["test_benchmark_assembler.py"])
                self.assertEqual(args["CONTAINERFILE_SHA256"],
                                 staged["Containerfile.assembler-bench"])
                self.assertEqual(args["DEPENDENCY_DONORS_SHA256"],
                                 staged["DEPENDENCY-DONORS.md"])
                self.assertIsNone(lineage["donor_image_id"])
                self.assertIsNone(lineage["final_image_sha256"])
                self.assertEqual(lineage["tool_source_repo"],
                                 self.rows[tool]["tool_source_repo"])
                self.assertEqual(lineage["tool_source_commit"],
                                 self.rows[tool]["tool_source_commit"])

    def test_frozen_pin_baseline_and_recipe_args_drift_is_rejected(self):
        def pin(document, tool):
            next(r for r in document["builds"]
                 if r["id"] == tool)["adapter_commit"] = "0" * 40

        def baseline(document, tool):
            next(r for r in document["builds"]
                 if r["id"] == tool)["common_baseline_commit"] = "2" * 40

        def recipe_arg(document, tool):
            next(r for r in document["builds"]
                 if r["id"] == tool)["recipe_args"][
                     "DEPENDENCY_DONORS_SHA256"] = "f" * 64

        for tool in EXPECTED:
            for change in (pin, baseline, recipe_arg):
                with self.subTest(tool=tool, change=change.__name__):
                    self.check_mutant(lambda d, t=tool, c=change: c(d, t))

    def test_nonfrozen_tools_keep_the_fork_recipe(self):
        row = self.rows["skesa"]
        self.assertEqual(row["recipe"], "Dockerfile.assembler-bench")
        self.assertEqual(row["common_baseline_commit"],
                         "eeca0381808a6e9ba5ef791c80238a0e2940abb0")
        joined = " ".join(row["command_template"])
        self.assertIn("FORK_BASE_IMAGE={BASE_IMAGE_DIGEST}", joined)
        self.assertIn("MICALL_FORK_SOURCE_COMMIT=" + row["adapter_commit"],
                      joined)
        self.assertNotIn("ASSEMBLER_TOOL_IMAGE", joined)


if __name__ == "__main__":
    unittest.main()
