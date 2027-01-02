"""Where every benchmark takes its images from: one public GitHub Packages repository.

Every arm is pinned by its image ID (the digest of its config). Each image is
published once, unchanged, to ``REPOSITORY`` under the tag ``<tool>-<id12>``
by .github/workflows/publish-benchmark-images.yml, and every host, marceline-dev
and the hidden-sample host alike, fills its image store by pulling that tag
and checking the ID. A registry keeps the config bytes, so the ID survives.
"""
import json
import re
import urllib.request

from benchmarks.assembler_bench.frozen_contract import IMAGES as FROZEN

REPOSITORY = "ghcr.io/ottojung/ivanka-benchmark-images"
IMAGE_ID = re.compile(r"[0-9a-f]{64}")
# Not an arm: the small pinned files every run checks (the synthetic cohort
# and its frozen results, the frozen rivals' attestation, MiCall's
# projects.json), at their places under the storage root. A host without
# marceline-dev's storage takes them from here (benchmarks/durable/host.py).
INPUTS = "fed0010af83487b913e5bed57d6cdfe1fc4125a767ffb4d47f4e2fe4ddfc4bda"


def tool_of(image):
    """The frozen arm an image is, "inputs" for the pinned inputs, else "ivanka" (a measured candidate)."""
    if image == INPUTS:
        return "inputs"
    for tool, frozen in FROZEN.items():
        if frozen == image:
            return tool
    return "ivanka"


def tag(image):
    if not IMAGE_ID.fullmatch(image or ""):
        raise ValueError("an image is named by its full 64-hex ID")
    return "%s-%s" % (tool_of(image), image[:12])


def reference(image):
    return REPOSITORY + ":" + tag(image)


def published(image, *, timeout=30):
    """True when the tag is public and its config digest is exactly the image ID."""
    host, name = REPOSITORY.split("/", 1)
    with urllib.request.urlopen("https://%s/token?scope=repository:%s:pull" % (host, name),
                                timeout=timeout) as answer:
        token = json.load(answer)["token"]
    request = urllib.request.Request(
        "https://%s/v2/%s/manifests/%s" % (host, name, tag(image)),
        headers={"Authorization": "Bearer " + token,
                 "Accept": "application/vnd.docker.distribution.manifest.v2+json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            manifest = json.load(answer)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return False
        raise
    return manifest.get("config", {}).get("digest") == "sha256:" + image
