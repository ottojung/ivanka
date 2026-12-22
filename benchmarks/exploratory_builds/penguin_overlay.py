"""Reviewed attestation-overlay build path for the active PenguiN pilot.

plass embeds its build path in ``kerasify``, so a native rebuild cannot
reproduce the attested penguin digest.  The active pilot image is therefore the
only source of the tool: this module binds one attestation overlay to that
exact parent image, its exact receipt, the pinned adapter and the pinned tool
source, and it validates the source-bound image receipt that
``px_candidate_admission`` consumes.

Nothing here builds, pulls, runs, tags or writes live state.  The parent
identity is an expectation re-verified at the eventual admitted boundary, never
evidence that a build happened.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
BENCHMARKS = HERE.parent
REPO = BENCHMARKS.parent
CANDIDATES = BENCHMARKS / "assembler_bench" / "exploratory_candidates.json"
LINEAGE = HERE / "frozen_penguin_lineage.json"
AUDIT = HERE / "recipe_audit.json"
CONTAINERFILE = (REPO / "docs" / "bench" / "px-penguin-overlay-20261222"
                 / "Containerfile.penguin-overlay")
COMMITTED_PLAN = HERE / "penguin_overlay_plan.json"

SCHEMA = "ivanka.exploratory.penguin-overlay-plan.v1"
OBSERVATION_SCHEMA = "ivanka.exploratory.penguin-overlay-observation.v1"
RECEIPT_SCHEMA = "ivanka.exploratory.image.receipt.v1"
TOOL = "penguin"
LAUNCHER = "assembler_bench.exploratory_runtime.cli"
BASELINE = "/workspace/ivanka-exploratory-ten-20261121/budget-baseline.json"
ADAPTER_RECIPE = "Containerfile.assembler-bench"

# Read from the live PX registry, receipt and Podman store on 2026-12-22.
# The parent image ID is the OCI config digest; the manifest digest names the
# same local image for FROM.  A build boundary must re-prove every value.
PARENT_IMAGE_SHA256 = "458ff3d095ecf7db1b3622b56dafb9eec0947f2c3e567fcc3da3ea69f7dba924"
PARENT_MANIFEST_DIGEST = ("sha256:17e26881dbdd37d962b5b9d69aa223b7"
                          "16e7d4f473588b60fc5a8ee82154375c")
PARENT_IMAGE_RECEIPT_SHA256 = ("5ab7651c768aa29da9346cd5fa51a89d5d14ff"
                               "757fbdff23e16eefbf6e7af7c1")
PARENT_REGISTRY_SHA256 = ("b585f4487de4021157d3ac5482ae5ee22a29b26d"
                          "5a533bf58e60eecad99ab3e4")
PARENT_IMAGE_TAG = "localhost/ivanka-exploratory-penguin:frozen-8458f9e5-8e7c55a3"

FROZEN_MANIFEST_SHA256 = ("9db6e1b569b17aed8b7e96abea495b09374e609478"
                          "834371e2943b16df36884f")
FROZEN_PARENT_IMAGE = ("da795bbdbfbdd3c735c59d0ee008dae1781c6826"
                       "8b24298235e6b2cfe50a23ad")
FROZEN_UPSTREAM_MASTER = "8458f9e5d34c39a6694b1fb6a40e055d7ce89553"
SOURCE_REPO = "https://github.com/soedinglab/plass"
SOURCE_LICENSE = "GPL-3.0"
LICENSE_PATH = "LICENCE.md"
LICENSE_SHA256 = ("589ed823e9a84c56feb95ac58e7cf384626b9cbf4"
                  "fda2a907bc36e103de1bad2")
IN_IMAGE_SUFFIXES = {
    "adapter_commands": "/micall/core/benchmark_assembler.py",
    "adapter_denovo": "/micall/core/denovo.py",
}

HEX64 = re.compile(r"[a-f0-9]{64}\Z")
DIGEST = re.compile(r"sha256:[a-f0-9]{64}\Z")
COMMIT = re.compile(r"[a-f0-9]{40}\Z")
UTC = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ\Z")
FORBIDDEN = re.compile(
    r"(?i)(?:\bhxb2\b|reference[_-]?(?:panel|genome|fasta|catalog|truth)"
    r"|benchmark[_-]?panel|alignment[_-]?score|iva[_-]?score"
    r"|--(?:reference|ref|panel)(?:\b|=))")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def _json(path):
    return json.loads(Path(path).read_bytes())


def _hex(value, message):
    require(isinstance(value, str) and HEX64.fullmatch(value), message)
    return value


def load_pins(*, candidates=CANDIDATES, lineage=LINEAGE, audit=AUDIT):
    """Cross-check the three committed pin records and return one identity."""
    registry = _json(candidates)
    record = _json(lineage)
    recipe = _json(audit)["recipes"][TOOL]
    item = next(row for row in registry["candidates"] if row["id"] == TOOL)
    adapter = registry["adapter_branch_commits"][TOOL]
    baseline = registry["adapter_baseline_commit"]
    staged = record["staged_file_sha256"]
    existing = record["existing_image_evidence"]

    require(item["source_repo"] == record["tool_source_repo"] == SOURCE_REPO,
            "PenguiN source repository drifted")
    require(item["source_commit"] == record["tool_source_commit"],
            "PenguiN source commit differs between registry and lineage")
    require(adapter == record["adapter_commit"],
            "PenguiN adapter commit differs between registry and lineage")
    require(baseline == record["clinical_master"] == FROZEN_UPSTREAM_MASTER,
            "frozen upstream master drifted")
    require(record["recipe"] == ADAPTER_RECIPE,
            "PenguiN adapter recipe drifted")
    require(isinstance(record["adapter_branch"], str)
            and record["adapter_branch"].startswith("bench/"),
            "PenguiN adapter branch is not a MiCall bench branch")
    require(record["native_binary_sha256"]
            == recipe["attested_binary_sha256"],
            "PenguiN attested binary differs between lineage and audit")
    require(staged["benchmark_assembler.py"]
            == recipe["adapter_commands_sha256"],
            "PenguiN adapter command hash drifted")
    require(staged["denovo.py"] == recipe["adapter_denovo_sha256"],
            "PenguiN de novo bridge hash drifted")
    require(existing["image_sha256"] == PARENT_IMAGE_SHA256
            and existing["receipt_sha256"] == PARENT_IMAGE_RECEIPT_SHA256,
            "PenguiN parent image evidence drifted")
    require(existing["native_binary_sha256"]
            == record["native_binary_sha256"],
            "PenguiN parent binary differs from the lineage attestation")
    require(recipe["extra_build_args"] == {}
            and recipe["extra_placeholders"] == [],
            "PenguiN overlay recipe would need unreviewed build arguments")
    for value in (item["source_commit"], adapter, baseline):
        require(isinstance(value, str) and COMMIT.fullmatch(value),
                "invalid PenguiN source pin")
    return {
        "adapter_branch": record["adapter_branch"],
        "adapter_commit": adapter,
        "adapter_commands_sha256": staged["benchmark_assembler.py"],
        "adapter_denovo_sha256": staged["denovo.py"],
        "adapter_recipe_sha256": staged[ADAPTER_RECIPE],
        "common_baseline_commit": baseline,
        "native_binary_sha256": record["native_binary_sha256"],
        "source_commit": item["source_commit"],
        "source_repo": item["source_repo"],
        "source_license": SOURCE_LICENSE,
        "license_path": LICENSE_PATH,
        "license_sha256": LICENSE_SHA256,
    }


def expected_labels(pins):
    return {
        "org.opencontainers.image.source": "https://github.com/ottojung/MiCall",
        "org.opencontainers.image.revision": pins["adapter_commit"],
        "org.ottojung.micall.frozen-upstream-master":
            pins["common_baseline_commit"],
        "org.ottojung.micall.assembler": TOOL,
        "org.ottojung.micall.integration-mode":
            "single-assembler-frozen-clinical",
        "org.ottojung.exploratory.parent-image": PARENT_IMAGE_SHA256,
        "org.ottojung.exploratory.parent-image-receipt-sha256":
            PARENT_IMAGE_RECEIPT_SHA256,
        "org.ottojung.exploratory.tool-source-commit": pins["source_commit"],
        "org.ottojung.exploratory.tool-binary-sha256":
            pins["native_binary_sha256"],
    }


def _command_template(pins):
    arg = "--build-arg"
    return [
        "python", "-m", LAUNCHER,
        "--registry", "{REGISTRY_PATH}",
        "--baseline", BASELINE,
        "--tool", TOOL,
        "--mode", "build",
        "--",
        "podman", "build", "--pull=never", "--network=none",
        "--file", "{OVERLAY_CONTAINERFILE}",
        "--tag", "{IMAGE_TAG}",
        arg, "PARENT_IMAGE={PARENT_IMAGE_REF}",
        arg, "MICALL_BASE_COMMIT=" + pins["common_baseline_commit"],
        arg, "MICALL_SOURCE_COMMIT=" + pins["adapter_commit"],
        arg, "TOOL_SOURCE_COMMIT=" + pins["source_commit"],
        arg, "TOOL_BINARY_SHA256=" + pins["native_binary_sha256"],
        arg, "ADAPTER_COMMANDS_SHA256=" + pins["adapter_commands_sha256"],
        arg, "ADAPTER_DENOVO_SHA256=" + pins["adapter_denovo_sha256"],
        arg, "PARENT_IMAGE_SHA256=" + PARENT_IMAGE_SHA256,
        arg, "PARENT_IMAGE_RECEIPT_SHA256=" + PARENT_IMAGE_RECEIPT_SHA256,
        "{BUILD_CONTEXT}",
    ]


def generate(*, candidates=CANDIDATES, lineage=LINEAGE, audit=AUDIT,
             containerfile=CONTAINERFILE):
    """Derive the reviewed overlay plan from committed pin records."""
    pins = load_pins(candidates=candidates, lineage=lineage, audit=audit)
    containerfile = Path(containerfile)
    document = {
        "schema": SCHEMA,
        "tool": TOOL,
        "qualifying": False,
        "nonqualifying": True,
        "reference_blind": True,
        "parent": {
            "image_sha256": PARENT_IMAGE_SHA256,
            "manifest_digest": PARENT_MANIFEST_DIGEST,
            "image_tag": PARENT_IMAGE_TAG,
            "image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
            "registry_sha256": PARENT_REGISTRY_SHA256,
        },
        "adapter": {
            "branch": pins["adapter_branch"],
            "commit": pins["adapter_commit"],
            "recipe": ADAPTER_RECIPE,
            "recipe_sha256": pins["adapter_recipe_sha256"],
            "commands_sha256": pins["adapter_commands_sha256"],
            "denovo_sha256": pins["adapter_denovo_sha256"],
        },
        "source": {
            "repo": pins["source_repo"],
            "commit": pins["source_commit"],
            "license": pins["source_license"],
            "license_path": pins["license_path"],
            "license_sha256": pins["license_sha256"],
        },
        "native_binary_sha256": pins["native_binary_sha256"],
        "frozen": {
            "parent_image": FROZEN_PARENT_IMAGE,
            "seven_manifest_sha256": FROZEN_MANIFEST_SHA256,
            "upstream_master": FROZEN_UPSTREAM_MASTER,
        },
        "containerfile": {
            "path": str(containerfile.relative_to(REPO)),
            "sha256": sha256_file(containerfile),
        },
        "build": {
            "launcher": LAUNCHER,
            "mode": "build",
            "image_tag": "localhost/ivanka-exploratory-penguin:overlay-"
                         + PARENT_IMAGE_SHA256[:12] + "-"
                         + pins["adapter_commit"][:8],
            "command_template": _command_template(pins),
            "required_placeholders": [
                "BUILD_CONTEXT", "IMAGE_TAG", "OVERLAY_CONTAINERFILE",
                "PARENT_IMAGE_REF", "REGISTRY_PATH"],
        },
        "receipt": {
            "schema": RECEIPT_SCHEMA,
            "required_parent_fields": {
                "parent_image_sha256": PARENT_IMAGE_SHA256,
                "parent_image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
            },
            "required_labels": expected_labels(pins),
            "in_image_suffixes": dict(IN_IMAGE_SUFFIXES),
            "promotion": "image-pinned only; nonqualifying",
        },
        "rollback": rollback_document(),
    }
    validate(document, pins=pins)
    return document


def dumps(document):
    """Canonical serialization so regeneration is byte-for-byte identical."""
    return json.dumps(document, indent=2, sort_keys=True) + "\n"


def validate(document, *, pins=None):
    """Reject a plan that drifts from the reviewed pins or widens admission."""
    pins = pins or load_pins()
    require(document.get("schema") == SCHEMA, "unsupported overlay plan schema")
    require(document.get("tool") == TOOL
            and document.get("qualifying") is False
            and document.get("nonqualifying") is True
            and document.get("reference_blind") is True,
            "overlay plan must stay nonqualifying and reference blind")
    require(document.get("parent") == {
        "image_sha256": PARENT_IMAGE_SHA256,
        "manifest_digest": PARENT_MANIFEST_DIGEST,
        "image_tag": PARENT_IMAGE_TAG,
        "image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
        "registry_sha256": PARENT_REGISTRY_SHA256,
    }, "overlay parent identity drifted")
    require(document.get("adapter") == {
        "branch": pins["adapter_branch"],
        "commit": pins["adapter_commit"],
        "recipe": ADAPTER_RECIPE,
        "recipe_sha256": pins["adapter_recipe_sha256"],
        "commands_sha256": pins["adapter_commands_sha256"],
        "denovo_sha256": pins["adapter_denovo_sha256"],
    }, "overlay adapter identity drifted")
    require(document.get("source") == {
        "repo": pins["source_repo"],
        "commit": pins["source_commit"],
        "license": pins["source_license"],
        "license_path": pins["license_path"],
        "license_sha256": pins["license_sha256"],
    }, "overlay source identity drifted")
    require(document.get("native_binary_sha256")
            == pins["native_binary_sha256"], "overlay binary identity drifted")
    require(document.get("frozen") == {
        "parent_image": FROZEN_PARENT_IMAGE,
        "seven_manifest_sha256": FROZEN_MANIFEST_SHA256,
        "upstream_master": FROZEN_UPSTREAM_MASTER,
    }, "overlay frozen lineage drifted")
    recipe = document.get("containerfile") or {}
    require(recipe.get("path") == str(CONTAINERFILE.relative_to(REPO))
            and recipe.get("sha256") == sha256_file(CONTAINERFILE),
            "overlay Containerfile drifted")
    _validate_build(document.get("build") or {}, pins)
    _validate_receipt_contract(document.get("receipt") or {}, pins)
    require(document.get("rollback") == rollback_document(),
            "overlay rollback story drifted")
    found = FORBIDDEN.search(dumps(document))
    require(found is None, "overlay plan exposes reference material: "
            + (found.group() if found else ""))


def _validate_build(build, pins):
    command = build.get("command_template")
    require(isinstance(command, list) and command, "missing overlay command")
    joined = " ".join(command)
    require(command[:6] == ["python", "-m", LAUNCHER, "--registry",
                            "{REGISTRY_PATH}", "--baseline"],
            "overlay must run the one-worker launcher")
    require("--mode" in command and "build" in command
            and "podman" in command and "--pull=never" in command
            and "--network=none" in command
            and "--reserve-bytes" not in command
            and "--detach" not in command,
            "overlay build must be foreground, offline and unpulled")
    require("{OVERLAY_CONTAINERFILE}" in joined
            and "{BUILD_CONTEXT}" in joined
            and "{REGISTRY_PATH}" in joined
            and "{PARENT_IMAGE_REF}" in joined
            and "{IMAGE_TAG}" in joined,
            "overlay command lost a required placeholder")
    require(pins["adapter_commit"] in joined
            and pins["source_commit"] in joined
            and pins["native_binary_sha256"] in joined
            and PARENT_IMAGE_SHA256 in joined
            and PARENT_IMAGE_RECEIPT_SHA256 in joined,
            "overlay command lost a source pin")
    placeholders = set(re.findall(r"\{([A-Z0-9_]+)\}", joined))
    require(placeholders == set(build.get("required_placeholders") or []),
            "overlay command placeholders drifted")
    require(build.get("image_tag", "").startswith(
        "localhost/ivanka-exploratory-penguin:overlay-"),
        "overlay tag is not the reviewed local tag")


def _validate_receipt_contract(contract, pins):
    require(contract.get("schema") == RECEIPT_SCHEMA,
            "overlay receipt schema drifted")
    require(contract.get("required_parent_fields") == {
        "parent_image_sha256": PARENT_IMAGE_SHA256,
        "parent_image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
    }, "overlay receipt parent contract drifted")
    require(contract.get("required_labels") == expected_labels(pins),
            "overlay receipt label contract drifted")
    require(contract.get("in_image_suffixes") == IN_IMAGE_SUFFIXES,
            "overlay receipt in-image contract drifted")
    require(contract.get("promotion")
            == "image-pinned only; nonqualifying",
            "overlay receipt must never promote")


def rollback_document():
    """How an abandoned overlay is removed without touching the parent."""
    return {
        "active_registry": "unchanged: this path never activates a registry",
        "parent_image": "read-only; never remove, retag or rewrite "
                        + PARENT_IMAGE_SHA256,
        "parent_receipt": "immutable; never rewrite "
                          + PARENT_IMAGE_RECEIPT_SHA256,
        "new_image": "on failure or abandonment remove only {IMAGE_TAG} after "
                     "proving no container, lease or registry row references "
                     "it; keep the parent and its layers",
        "receipts": "keep the build log and any verified observation under the "
                    "agent evidence directory; never write a receipt for an "
                    "unverified image",
        "grant": "the eventual PX-ADMIT and STOP belong to the grant owner; "
                 "this path neither arms nor retires them",
    }


def parent_reference(document=None):
    """The exact local FROM reference: tag plus immutable manifest digest."""
    parent = (document or generate())["parent"]
    return parent["image_tag"] + "@" + parent["manifest_digest"]


def render(document, *, registry_path, overlay_containerfile, build_context,
           parent_image_ref=None, image_tag=None):
    """Materialize the exact build argv; never executes it."""
    validate(document)
    for name, value in (("registry", registry_path),
                        ("overlay Containerfile", overlay_containerfile),
                        ("build context", build_context)):
        require(value and Path(value).is_absolute(),
                name + " must be an absolute path")
    require(Path(registry_path).name == "exploratory_candidates.json",
            "registry path must name the source registry")
    values = {
        "REGISTRY_PATH": str(registry_path),
        "OVERLAY_CONTAINERFILE": str(overlay_containerfile),
        "BUILD_CONTEXT": str(build_context),
        "PARENT_IMAGE_REF": parent_image_ref or parent_reference(document),
        "IMAGE_TAG": image_tag or document["build"]["image_tag"],
    }
    command = []
    for token in document["build"]["command_template"]:
        for name, value in values.items():
            token = token.replace("{" + name + "}", value)
        require("{" not in token and "}" not in token,
                "unresolved overlay placeholder: " + token)
        command.append(token)
    return command


def verify_parent(registry_path, receipt_path, *,
                  registry_sha256=PARENT_REGISTRY_SHA256,
                  receipt_sha256=PARENT_IMAGE_RECEIPT_SHA256,
                  pins=None):
    """Prove the active parent row and receipt are exactly the reviewed ones."""
    pins = pins or load_pins()
    registry_blob = Path(registry_path).read_bytes()
    receipt_blob = Path(receipt_path).read_bytes()
    require(hashlib.sha256(registry_blob).hexdigest() == registry_sha256,
            "active registry is not the reviewed parent registry")
    require(hashlib.sha256(receipt_blob).hexdigest() == receipt_sha256,
            "active image receipt is not the reviewed parent receipt")
    registry = json.loads(registry_blob)
    receipt = json.loads(receipt_blob)
    item = next((row for row in registry.get("candidates", [])
                 if row.get("id") == TOOL), None)
    require(item is not None and item.get("status") == "pilot",
            "PenguiN is not the active pilot")
    require(item.get("image_sha256") == PARENT_IMAGE_SHA256,
            "active PenguiN image drifted")
    require(item.get("source_commit") == pins["source_commit"],
            "active PenguiN source drifted")
    require((item.get("image_evidence") or {}).get("sha256")
            == receipt_sha256,
            "active PenguiN image receipt drifted")
    require(registry.get("adapter_branch_commits", {}).get(TOOL)
            == pins["adapter_commit"],
            "active PenguiN adapter drifted")
    require(registry.get("adapter_baseline_commit")
            == FROZEN_UPSTREAM_MASTER,
            "active PenguiN baseline drifted")
    require(receipt.get("schema") == RECEIPT_SCHEMA
            and receipt.get("tool_id") == TOOL
            and receipt.get("image_sha256") == PARENT_IMAGE_SHA256
            and receipt.get("source_commit") == pins["source_commit"]
            and receipt.get("source_repo") == pins["source_repo"]
            and receipt.get("source_license") == pins["source_license"]
            and receipt.get("adapter_commit") == pins["adapter_commit"]
            and receipt.get("adapter_commands_sha256")
            == pins["adapter_commands_sha256"]
            and receipt.get("denovo_bridge_sha256")
            == pins["adapter_denovo_sha256"]
            and receipt.get("native_binary_sha256")
            == pins["native_binary_sha256"]
            and receipt.get("frozen_parent_image") == FROZEN_PARENT_IMAGE
            and receipt.get("frozen_seven_manifest_sha256")
            == FROZEN_MANIFEST_SHA256
            and receipt.get("frozen_upstream_master")
            == FROZEN_UPSTREAM_MASTER
            and receipt.get("qualifying") is False,
            "active PenguiN receipt content drifted")
    return {
        "parent_image_sha256": PARENT_IMAGE_SHA256,
        "parent_manifest_digest": PARENT_MANIFEST_DIGEST,
        "parent_image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
        "parent_registry_sha256": registry_sha256,
        "adapter_commit": pins["adapter_commit"],
        "source_commit": pins["source_commit"],
        "native_binary_sha256": pins["native_binary_sha256"],
    }


def verify_observation(document, plan):
    """Check the post-build readback a receipt is allowed to summarize."""
    validate(plan)
    pins = load_pins()
    require(document.get("schema") == OBSERVATION_SCHEMA,
            "unsupported overlay observation schema")
    require(set(document) == {
        "schema", "image_sha256", "manifest_digest", "parent_image_sha256",
        "parent_manifest_digest", "labels", "in_image",
        "elf_embeds_source_commit", "launcher", "at_utc"},
            "overlay observation has unexpected fields")
    _hex(document.get("image_sha256"), "invalid overlay image ID")
    require(document["image_sha256"] != PARENT_IMAGE_SHA256,
            "overlay image must be a new identity")
    require(isinstance(document.get("manifest_digest"), str)
            and DIGEST.fullmatch(document["manifest_digest"])
            and document["manifest_digest"] != PARENT_MANIFEST_DIGEST,
            "invalid overlay manifest digest")
    require(document.get("parent_image_sha256") == PARENT_IMAGE_SHA256,
            "overlay observation parent image differs")
    require(document.get("parent_manifest_digest")
            == PARENT_MANIFEST_DIGEST,
            "overlay observation parent manifest differs")
    labels = document.get("labels")
    require(isinstance(labels, dict), "missing overlay labels")
    for name, value in expected_labels(pins).items():
        require(labels.get(name) == value,
                "overlay label differs: " + name)
    in_image = document.get("in_image")
    require(isinstance(in_image, dict)
            and set(in_image) == {"penguin", *IN_IMAGE_SUFFIXES},
            "overlay in-image inventory is incomplete")
    require(in_image["penguin"] == {
        "path": "/usr/local/bin/penguin",
        "sha256": pins["native_binary_sha256"],
    }, "overlay penguin binary differs")
    for key, suffix in IN_IMAGE_SUFFIXES.items():
        entry = in_image[key]
        require(isinstance(entry, dict)
                and set(entry) == {"path", "sha256"}
                and isinstance(entry["path"], str)
                and entry["path"].startswith("/")
                and entry["path"].endswith(suffix),
                "invalid overlay adapter path: " + key)
        require(entry["sha256"]
                == pins["adapter_commands_sha256" if key == "adapter_commands"
                   else "adapter_denovo_sha256"],
                "overlay adapter hash differs: " + key)
    require(document.get("elf_embeds_source_commit") is True,
            "source commit not proven in the inherited ELF")
    launcher = document.get("launcher")
    require(isinstance(launcher, dict)
            and set(launcher) == {"run_receipt_sha256", "argv_sha256",
                                  "status", "exit_code"}
            and launcher.get("status") == "finished"
            and launcher.get("exit_code") == 0,
            "overlay build launcher did not finish successfully")
    _hex(launcher.get("run_receipt_sha256"), "invalid launcher receipt digest")
    _hex(launcher.get("argv_sha256"), "invalid launcher argv digest")
    require(isinstance(document.get("at_utc"), str)
            and UTC.fullmatch(document["at_utc"]),
            "invalid overlay observation time")
    found = FORBIDDEN.search(json.dumps(document))
    require(found is None, "overlay observation exposes reference material")
    return document


def build_receipt(observation, plan):
    """Turn one verified observation into the admission-facing receipt."""
    verify_observation(observation, plan)
    pins = load_pins()
    receipt = {
        "schema": RECEIPT_SCHEMA,
        "tool_id": TOOL,
        "image_sha256": observation["image_sha256"],
        "manifest_digest": observation["manifest_digest"],
        "parent_image_sha256": PARENT_IMAGE_SHA256,
        "parent_image_receipt_sha256": PARENT_IMAGE_RECEIPT_SHA256,
        "source_commit": pins["source_commit"],
        "source_repo": pins["source_repo"],
        "source_license": pins["source_license"],
        "license_path": pins["license_path"],
        "license_sha256": pins["license_sha256"],
        "adapter_branch": pins["adapter_branch"],
        "adapter_commit": pins["adapter_commit"],
        "adapter_commands_sha256": pins["adapter_commands_sha256"],
        "denovo_bridge_sha256": pins["adapter_denovo_sha256"],
        "native_binary_sha256": pins["native_binary_sha256"],
        "frozen_parent_image": FROZEN_PARENT_IMAGE,
        "frozen_seven_manifest_sha256": FROZEN_MANIFEST_SHA256,
        "frozen_upstream_master": FROZEN_UPSTREAM_MASTER,
        "in_image_penguin_sha256":
            observation["in_image"]["penguin"]["sha256"],
        "in_image_adapter_commands_sha256":
            observation["in_image"]["adapter_commands"]["sha256"],
        "in_image_adapter_denovo_sha256":
            observation["in_image"]["adapter_denovo"]["sha256"],
        "build_launcher_run_sha256":
            observation["launcher"]["run_receipt_sha256"],
        "build_argv_sha256": observation["launcher"]["argv_sha256"],
        "qualifying": False,
        "pilot": False,
        "benchmark": False,
        "promotion": "image-pinned only; nonqualifying",
        "seven_way_psi_release_inclusion": False,
        "at_utc": observation["at_utc"],
    }
    validate_receipt(receipt, plan)
    return receipt


def validate_receipt(document, plan):
    """Fail closed unless the receipt is parented at the reviewed pilot."""
    validate(plan)
    pins = load_pins()
    require(document.get("schema") == RECEIPT_SCHEMA
            and document.get("tool_id") == TOOL,
            "unsupported overlay receipt")
    _hex(document.get("image_sha256"), "invalid overlay receipt image ID")
    require(document["image_sha256"] != PARENT_IMAGE_SHA256,
            "overlay receipt must name a new image")
    require(isinstance(document.get("manifest_digest"), str)
            and DIGEST.fullmatch(document["manifest_digest"])
            and document["manifest_digest"] != PARENT_MANIFEST_DIGEST,
            "invalid overlay receipt manifest digest")
    require(document.get("parent_image_sha256") == PARENT_IMAGE_SHA256,
            "overlay receipt is not parented at the active pilot image")
    require(document.get("parent_image_receipt_sha256")
            == PARENT_IMAGE_RECEIPT_SHA256,
            "overlay receipt does not name the active image receipt")
    require(document.get("source_commit") == pins["source_commit"]
            and document.get("source_repo") == pins["source_repo"]
            and document.get("source_license") == pins["source_license"]
            and document.get("license_path") == pins["license_path"]
            and document.get("license_sha256") == pins["license_sha256"],
            "overlay receipt source drifted")
    require(document.get("adapter_branch") == pins["adapter_branch"]
            and document.get("adapter_commit") == pins["adapter_commit"]
            and document.get("adapter_commands_sha256")
            == pins["adapter_commands_sha256"]
            and document.get("denovo_bridge_sha256")
            == pins["adapter_denovo_sha256"],
            "overlay receipt adapter drifted")
    require(document.get("native_binary_sha256")
            == pins["native_binary_sha256"]
            and document.get("in_image_penguin_sha256")
            == pins["native_binary_sha256"],
            "overlay receipt binary drifted")
    require(document.get("in_image_adapter_commands_sha256")
            == pins["adapter_commands_sha256"]
            and document.get("in_image_adapter_denovo_sha256")
            == pins["adapter_denovo_sha256"],
            "overlay receipt in-image adapter drifted")
    require(document.get("frozen_parent_image") == FROZEN_PARENT_IMAGE
            and document.get("frozen_seven_manifest_sha256")
            == FROZEN_MANIFEST_SHA256
            and document.get("frozen_upstream_master")
            == FROZEN_UPSTREAM_MASTER,
            "overlay receipt frozen lineage drifted")
    require(document.get("qualifying") is False
            and document.get("pilot") is False
            and document.get("benchmark") is False
            and document.get("seven_way_psi_release_inclusion") is False
            and document.get("promotion")
            == "image-pinned only; nonqualifying",
            "overlay receipt must never promote")
    _hex(document.get("build_launcher_run_sha256"),
         "invalid build launcher receipt digest")
    _hex(document.get("build_argv_sha256"), "invalid build argv digest")
    require(isinstance(document.get("at_utc"), str)
            and UTC.fullmatch(document["at_utc"]),
            "invalid overlay receipt time")
    found = FORBIDDEN.search(json.dumps(document))
    require(found is None, "overlay receipt exposes reference material")
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    generate_cmd = commands.add_parser("generate")
    generate_cmd.add_argument("--output", type=Path, default=COMMITTED_PLAN)
    validate_cmd = commands.add_parser("validate")
    validate_cmd.add_argument("--plan", type=Path, default=COMMITTED_PLAN)
    render_cmd = commands.add_parser("render")
    render_cmd.add_argument("--plan", type=Path, default=COMMITTED_PLAN)
    render_cmd.add_argument("--registry-path", type=Path, required=True)
    render_cmd.add_argument("--overlay-containerfile", type=Path,
                            default=CONTAINERFILE)
    render_cmd.add_argument("--build-context", type=Path, required=True)
    render_cmd.add_argument("--parent-image-ref")
    render_cmd.add_argument("--image-tag")
    parent_cmd = commands.add_parser("verify-parent")
    parent_cmd.add_argument("--registry", type=Path, required=True)
    parent_cmd.add_argument("--receipt", type=Path, required=True)
    receipt_cmd = commands.add_parser("receipt")
    receipt_cmd.add_argument("--plan", type=Path, default=COMMITTED_PLAN)
    receipt_cmd.add_argument("--observation", type=Path, required=True)
    receipt_cmd.add_argument("--output", type=Path, required=True)
    rollback_cmd = commands.add_parser("rollback")
    rollback_cmd.add_argument("--plan", type=Path, default=COMMITTED_PLAN)
    args = parser.parse_args(argv)

    if args.command == "generate":
        args.output.write_text(dumps(generate()))
        print("wrote %s" % args.output)
    elif args.command == "validate":
        validate(_json(args.plan))
        print("validation PASS: reviewed PenguiN overlay plan")
    elif args.command == "render":
        print("\n".join(render(
            _json(args.plan), registry_path=args.registry_path,
            overlay_containerfile=args.overlay_containerfile,
            build_context=args.build_context,
            parent_image_ref=args.parent_image_ref,
            image_tag=args.image_tag)))
    elif args.command == "verify-parent":
        print(json.dumps(verify_parent(args.registry, args.receipt),
                         sort_keys=True))
    elif args.command == "receipt":
        plan = _json(args.plan)
        receipt = build_receipt(_json(args.observation), plan)
        if args.output.exists():
            raise SystemExit("refusing to overwrite " + str(args.output))
        args.output.write_text(json.dumps(receipt, indent=2,
                                         sort_keys=True) + "\n")
        print("wrote %s" % args.output)
    else:
        print(json.dumps(rollback_document(), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
