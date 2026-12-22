"""The Ray source-only recipe must require and verify zlib support."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import px_experimental_recipes as recipes


RAY = "ray-rayplatform-c8d9fe2.json"


class RayRecipeTest(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(prefix="ray-recipe-test-")
        self.addCleanup(scratch.cleanup)
        self.tmp_path = Path(scratch.name)

    def _rewrite(self, change):
        """Write a tampered copy of the Ray recipe and serve it as RECIPES."""
        document = json.loads((recipes.RECIPES / RAY).read_text())
        change(document)
        (self.tmp_path / RAY).write_text(json.dumps(document))
        return mock.patch.object(recipes, "RECIPES", self.tmp_path)

    def test_ray_recipe_requires_zlib_build_and_read_probe(self):
        document = recipes.checked("ray")
        verification = document["build_verification"]
        self.assertIs(verification["require_zlib"], True)
        self.assertEqual(verification["make_variables"], {"HAVE_LIBZ": "y"})
        self.assertTrue(any("HAVE_LIBZ=y" in step
                            for step in document["donor_steps"]))
        self.assertIn("gzip", verification["gzip_read_probe"].lower())

    def test_ray_recipe_without_zlib_evidence_is_rejected(self):
        for change, message in [
                (_drop_make_variable, "HAVE_LIBZ"),
                (_drop_requirement, "require zlib"),
                (_disable_make_variable, "HAVE_LIBZ"),
                (_drop_probe, "gzipped-read probe"),
                (_claim_linkage_is_proof, "linkage")]:
            with self.subTest(change=change.__name__):
                with self._rewrite(change):
                    with self.assertRaisesRegex(ValueError, message):
                        recipes.checked("ray")

    def test_other_recipes_are_unaffected(self):
        self.assertEqual(recipes.checked("tadpole")["tool"], "tadpole")
        self.assertEqual(recipes.checked("ray-disk-admission-design")["schema"],
                         recipes.SCHEMA)


def _drop_make_variable(document):
    document["donor_steps"] = [
        step for step in document["donor_steps"]
        if "HAVE_LIBZ=y" not in step]


def _drop_requirement(document):
    document["build_verification"].pop("require_zlib")


def _disable_make_variable(document):
    document["build_verification"]["make_variables"]["HAVE_LIBZ"] = "n"


def _drop_probe(document):
    document["build_verification"].pop("gzip_read_probe")


def _claim_linkage_is_proof(document):
    document["build_verification"][
        "zlib_linkage_is_supporting_evidence_only"] = False
