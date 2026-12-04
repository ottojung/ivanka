"""Frozen, attested comparator images for synthetic calibration only.

This is not an alternative admission path for Ivanka candidate images.
The exact historical comparator image is used without rebuilding MiCall.
"""
from pathlib import Path
import hashlib
import json
import re

from benchmarks.weighted_alignment import ROSTER
from benchmarks.assembler_bench import exploratory_policy as px

ATTESTATION_SHA256 = "7a996476751594d2878e31412c8590d0c27193fd543f2de687b36cda9163a8a5"
IMAGE_MANIFEST_SHA256 = "9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f"
BASELINE = "8458f9e5d34c39a6694b1fb6a40e055d7ce89553"
ATTESTATION = Path("/workspace/micall-frozen-seven-20261117/minimal-images-attestation-v2.json")
IMAGES = ATTESTATION.with_name("minimal-images.json")
ORIGINAL_RIVALS = tuple(t for t in ROSTER if t != "ivanka")
PX_TOOLS = tuple(sorted(px.EXPERIMENTAL - {"savage-denovo"}))
RIVALS = ORIGINAL_RIVALS + PX_TOOLS
PX_ATTESTATION = Path("/workspace/ivanka-exploratory-ten-20261121/state/calibration-px-20261204T0333Z/attestation.json")
PX_ATTESTATION_SHA256 = "3d6fb4ad3b5bddc8badedc2a0c73cd0b826fc159e1c6f3b219cd3f3a2e8f7848"


def attestation_identity(tool):
    if tool in ORIGINAL_RIVALS:
        return ATTESTATION, ATTESTATION_SHA256
    if tool in PX_TOOLS:
        return PX_ATTESTATION, PX_ATTESTATION_SHA256
    raise ValueError("unknown or unattested calibration comparator")


def pinned(path, expected):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("frozen comparator pin absent or symlink")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("frozen comparator pin drift")
    return json.loads(data)


def original_identity(tool, image, commit, *, attestation, digest, images=IMAGES):
    if tool not in ORIGINAL_RIVALS or digest != ATTESTATION_SHA256:
        raise ValueError("unknown or unpinned calibration comparator")
    doc = pinned(attestation, ATTESTATION_SHA256)
    roster = pinned(images, IMAGE_MANIFEST_SHA256)
    if (doc["baseline_commit"] != BASELINE or set(doc["images"]) != set(ROSTER)
            or set(roster) != set(ROSTER)):
        raise ValueError("frozen comparator roster differs")
    row = doc["images"][tool]
    if (not re.fullmatch(r"[0-9a-f]{64}", image)
            or not re.fullmatch(r"[0-9a-f]{40}", commit)
            or row["image_sha256"] != image or roster[tool] != image
            or row["source_commit"] != commit or row["baseline_commit"] != BASELINE):
        raise ValueError("frozen comparator source or image differs")
    return doc, row


def px_contract(tool, image, commit, *, attestation, digest):
    """Rebind the exact archived registry, receipt and local image identity.

    Only the separately reviewed attestation permits this calibration-only
    route. It is not a new original-seven image or live PX publication.
    """
    if tool not in PX_TOOLS or digest != PX_ATTESTATION_SHA256:
        raise ValueError("unattested PX calibration comparator")
    doc = pinned(attestation, PX_ATTESTATION_SHA256)
    registry_path = Path(doc["registry_path"])
    if (doc["schema"] != "ivanka.p1.px-calibration-attestation.v1"
            or doc["qualification_claim"] is not False
            or doc["baseline_commit"] != BASELINE
            or doc["frozen_seven_manifest_sha256"] != IMAGE_MANIFEST_SHA256
            or set(doc["images"]) != set(PX_TOOLS)
            or set(doc["blocked"]) != set(px.EXPERIMENTAL)-set(PX_TOOLS)
            or registry_path != PX_ATTESTATION.with_name("registry.json")):
        raise ValueError("PX calibration attestation differs")
    registry = pinned(registry_path, doc["registry_sha256"])
    if (px.checked(registry_path) != registry
            or registry["adapter_baseline_commit"] != BASELINE
            or registry["policy"]["frozen_seven_manifest_sha256"] != IMAGE_MANIFEST_SHA256):
        raise ValueError("PX registry identity differs")
    inventory = pinned(PX_ATTESTATION.with_name("inventory.json"), doc["inventory_sha256"])
    if (inventory["schema"] != "ivanka.px.image-cutover-preflight.v1"
            or inventory["ok"] is not True
            or set(inventory["images"]) != px.EXPERIMENTAL
            or inventory["storage"]["graphroot"] != "/workspace/ivanka-exploratory-podman-20261121/store"):
        raise ValueError("PX inventory identity differs")
    row = doc["images"][tool]
    item = next(r for r in registry["candidates"] if r["id"] == tool)
    evidence = item["image_evidence"]
    receipt = pinned(evidence["path"], evidence["sha256"])
    labels = row["labels"]
    expected_labels = {
        "org.opencontainers.image.revision": registry["adapter_branch_commits"][tool],
        "org.opencontainers.image.source": "https://github.com/ottojung/MiCall",
        "org.ottojung.micall.assembler": tool,
        "org.ottojung.micall.frozen-upstream-master": BASELINE,
        "org.ottojung.micall.integration-mode": "single-assembler-frozen-clinical",
    }
    if (not px.cohort_eligible(registry, tool)
            or not re.fullmatch(r"[0-9a-f]{64}", image)
            or not re.fullmatch(r"[0-9a-f]{40}", commit)
            or row["source_commit"] != commit or item["source_commit"] != commit
            or row["adapter_commit"] != registry["adapter_branch_commits"][tool]
            or row["bound_image_sha256"] != item["image_sha256"]
            or row["local_image_id"] != image
            or inventory["images"][tool] != {"bound":item["image_sha256"],"local_id":image}
            or row["image_receipt_sha256"] != evidence["sha256"]
            or row["native_binary_sha256"] != receipt["native_binary_sha256"]
            or any(labels.get(k) != v for k,v in expected_labels.items())):
        raise ValueError("PX comparator source, adapter, image or labels differ")
    if pinned(registry_path, doc["registry_sha256"]) != registry:
        raise ValueError("PX registry changed during verification")
    return {"kind":"frozen_px_calibration_comparator", "tool":tool,
            "image_digest":image, "source_commit":commit, "adapter_commit":row["adapter_commit"],
            "bound_image_sha256":row["bound_image_sha256"], "labels":labels,
            "attestation_sha256":digest, "registry_sha256":doc["registry_sha256"],
            "inventory_sha256":doc["inventory_sha256"],
            "image_receipt_sha256":row["image_receipt_sha256"],
            "attested_assembler_sha256":row["native_binary_sha256"]}


def verify_attested_identity(tool, image, commit, *, digest):
    path, expected = attestation_identity(tool)
    if digest != expected:
        raise ValueError("unattested comparator campaign")
    if tool in PX_TOOLS:
        return px_contract(tool,image,commit,attestation=path,digest=digest)
    original_identity(tool,image,commit,attestation=path,digest=digest)
    return None


def px_witness_identity(contract):
    """Preserve both source-bound manifest digest and actual local image ID."""
    return {k:contract[k] for k in ("source_commit","adapter_commit",
        "bound_image_sha256","image_digest","attestation_sha256","image_receipt_sha256")}


def verify_rival(tool, image, commit, *, attestation, digest, inspect, images=IMAGES):
    if tool in PX_TOOLS:
        contract = px_contract(tool,image,commit,attestation=attestation,digest=digest)
        rc, actual = inspect(image, "{{.Id}}")
        if rc or actual.removeprefix("sha256:") != image:
            raise ValueError("exact PX local image absent from shared store")
        rc, raw = inspect(image, "{{json .Config.Labels}}")
        if rc or json.loads(raw) != contract["labels"]:
            raise ValueError("PX image labels differ from attestation")
        bound = contract["bound_image_sha256"]
        if bound != image:
            rc, raw = inspect(image, "{{json .RepoDigests}}")
            if rc or not any(x == "sha256:"+bound or x.endswith("@sha256:"+bound)
                             for x in json.loads(raw)):
                raise ValueError("PX manifest digest not bound to exact local image")
        return contract
    doc, row = original_identity(tool,image,commit,attestation=attestation,digest=digest,images=images)
    rc, actual = inspect(image, "{{.Id}}")
    if rc or actual.removeprefix("sha256:") != image:
        raise ValueError("exact frozen comparator image absent from shared store")
    rc, raw = inspect(image, "{{json .Config.Labels}}")
    if rc:
        raise ValueError("frozen comparator labels unavailable")
    labels = json.loads(raw)
    expected = {
        "org.opencontainers.image.revision": commit,
        "org.opencontainers.image.source": doc["source_repository"],
        "org.ottojung.micall.assembler": tool,
        "org.ottojung.micall.frozen-upstream-master": BASELINE,
    }
    if any(labels.get(k) != v for k, v in expected.items()):
        raise ValueError("frozen comparator image labels differ")
    return {"kind": "frozen_calibration_comparator", "tool": tool,
            "image_digest": image, "source_commit": commit, "labels": labels,
            "attestation_sha256": digest,
            "image_manifest_sha256": IMAGE_MANIFEST_SHA256,
            "attested_assembler_sha256": row["assembler_sha256"]}
