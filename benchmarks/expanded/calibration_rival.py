"""Frozen, attested comparator images for synthetic calibration only.

This is not an alternative admission path for Ivanka candidate images.
The exact historical comparator image is used without rebuilding MiCall.
"""
from pathlib import Path
import hashlib
import json
import re

from benchmarks.reconstruction_regret import ROSTER

ATTESTATION_SHA256 = "7a996476751594d2878e31412c8590d0c27193fd543f2de687b36cda9163a8a5"
IMAGE_MANIFEST_SHA256 = "9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f"
BASELINE = "8458f9e5d34c39a6694b1fb6a40e055d7ce89553"
ATTESTATION = Path("/workspace/micall-frozen-seven-20261117/minimal-images-attestation-v2.json")
IMAGES = ATTESTATION.with_name("minimal-images.json")
RIVALS = tuple(t for t in ROSTER if t != "ivanka")


def pinned(path, expected):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError("frozen comparator pin absent or symlink")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("frozen comparator pin drift")
    return json.loads(data)


def verify_rival(tool, image, commit, *, attestation, digest, inspect, images=IMAGES):
    if tool not in RIVALS or digest != ATTESTATION_SHA256:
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
