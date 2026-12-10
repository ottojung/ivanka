"""Frozen PX build lineages stay regenerable, pinned and nonqualifying."""
import copy
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from exploratory_builds import plan


# Exact adapter parent of each frozen lineage: Unicycler is the direct child of
# clinical master, Tadpole is three reviewed commits ahead of it.
FROZEN_PARENTS = {
    "unicycler": "8458f9e5d34c39a6694b1fb6a40e055d7ce89553",
    "tadpole": "3bada6131be34aa4305940ebced6e7f97e68868f",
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

    def test_frozen_tools_bind_donor_containerfile_on_clinical_master(self):
        self.assertEqual(plan.FROZEN_TOOLS, {"unicycler", "tadpole"})
        self.assertEqual(self.rows["unicycler"]["adapter_commit"],
                         "5ad7874fe193043fa378063efc123018bff546da")
        self.assertEqual(self.rows["tadpole"]["adapter_commit"],
                         "3fd7f695c378875fd7b3b80ca263601a66476c2f")
        for tool in plan.FROZEN_TOOLS:
            row = self.rows[tool]
            joined = " ".join(row["command_template"])
            self.assertEqual(row["adapter_branch"], plan.ADAPTER_BRANCHES[tool])
            self.assertEqual(row["common_baseline_commit"],
                             "8458f9e5d34c39a6694b1fb6a40e055d7ce89553")
            self.assertEqual(row["recipe"], "Containerfile.assembler-bench")
            self.assertIn("MICALL_BASE_COMMIT=8458f9e5", joined)
            self.assertIn("MICALL_SOURCE_COMMIT=" + row["adapter_commit"], joined)
            self.assertIn("ASSEMBLER_TOOL_IMAGE={ASSEMBLER_TOOL_IMAGE}", joined)
            self.assertNotIn("MICALL_FORK_SOURCE_COMMIT", joined)
            self.assertFalse(row["build_ready"])
            self.assertTrue(row["blockers"])

    def test_frozen_lineage_bytes_match_staged_fixtures(self):
        for tool in sorted(plan.FROZEN_TOOLS):
            with self.subTest(tool=tool):
                lineage_path = plan.FROZEN_LINEAGE[tool]
                lineage = json.loads(lineage_path.read_text())
                self.assertEqual(lineage["clinical_master"],
                                 plan.BASELINES[tool])
                self.assertEqual(lineage["adapter_parent"],
                                 FROZEN_PARENTS[tool])
                self.assertEqual(lineage["adapter_commit"],
                                 self.rows[tool]["adapter_commit"])
                self.assertNotEqual(lineage["superseded_lineage"]["commit"],
                                    lineage["adapter_commit"])
                fixtures = lineage_path.parent / "fixtures" / ("frozen-" + tool)
                for name, expected in lineage["staged_file_sha256"].items():
                    with self.subTest(file=name):
                        blob = (fixtures / name).read_bytes()
                        self.assertEqual(hashlib.sha256(blob).hexdigest(),
                                         expected)
                args = self.rows[tool]["recipe_args"]
                staged = lineage["staged_file_sha256"]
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

    def test_frozen_pin_baseline_and_recipe_args_drift_is_rejected(self):
        def row(document, tool):
            return next(r for r in document["builds"] if r["id"] == tool)

        def pin(document, tool):
            row(document, tool)["adapter_commit"] = "0" * 40

        def baseline(document, tool):
            row(document, tool)["common_baseline_commit"] = "2" * 40

        def recipe_arg(document, tool):
            row(document, tool)["recipe_args"]["DEPENDENCY_DONORS_SHA256"] = (
                "f" * 64)

        for change in (pin, baseline, recipe_arg):
            for tool in sorted(plan.FROZEN_TOOLS):
                with self.subTest(change=change.__name__, tool=tool):
                    self.check_mutant(
                        lambda document, change=change, tool=tool:
                        change(document, tool))

    def test_nonfrozen_tools_keep_the_fork_recipe(self):
        row = self.rows["skesa"]
        self.assertEqual(row["recipe"], "Dockerfile.assembler-bench")
        self.assertEqual(row["common_baseline_commit"],
                         "eeca0381808a6e9ba5ef791c80238a0e2940abb0")
        joined = " ".join(row["command_template"])
        self.assertIn("FORK_BASE_IMAGE={BASE_IMAGE_DIGEST}", joined)
        self.assertIn("MICALL_FORK_SOURCE_COMMIT=" + row["adapter_commit"], joined)
        self.assertNotIn("ASSEMBLER_TOOL_IMAGE", joined)


if __name__ == "__main__":
    unittest.main()
