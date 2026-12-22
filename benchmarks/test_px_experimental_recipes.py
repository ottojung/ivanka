"""The Ray source-only recipe must require and verify zlib support."""
import json

import pytest

import px_experimental_recipes as recipes


RAY = "ray-rayplatform-c8d9fe2.json"


def _rewrite(tmp_path, monkeypatch, change):
    document = json.loads((recipes.RECIPES / RAY).read_text())
    change(document)
    (tmp_path / RAY).write_text(json.dumps(document))
    monkeypatch.setattr(recipes, "RECIPES", tmp_path)


def test_ray_recipe_requires_zlib_build_and_read_probe():
    document = recipes.checked("ray")
    verification = document["build_verification"]
    assert verification["require_zlib"] is True
    assert verification["make_variables"] == {"HAVE_LIBZ": "y"}
    assert any("HAVE_LIBZ=y" in step for step in document["donor_steps"])
    assert "gzip" in verification["gzip_read_probe"].lower()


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


@pytest.mark.parametrize("change, message", [
    (_drop_make_variable, "HAVE_LIBZ"),
    (_drop_requirement, "require zlib"),
    (_disable_make_variable, "HAVE_LIBZ"),
    (_drop_probe, "gzipped-read probe"),
    (_claim_linkage_is_proof, "linkage"),
])
def test_ray_recipe_without_zlib_evidence_is_rejected(
        tmp_path, monkeypatch, change, message):
    _rewrite(tmp_path, monkeypatch, change)
    with pytest.raises(ValueError, match=message):
        recipes.checked("ray")


def test_other_recipes_are_unaffected():
    assert recipes.checked("tadpole")["tool"] == "tadpole"
    assert recipes.checked("ray-disk-admission-design")["schema"] == \
        recipes.SCHEMA
