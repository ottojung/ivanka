"""Validate the public /bench/ actual container image ID inventory.

``image_sha256`` stays the receipt identity; the displayed value is the actual
image ID. Lookups are keyed by exact identity, not tool name: cohorts can reuse
one image ID and one tool can carry different identities across runs. Nothing
here queries a live store, service or registry, and no free-space condition is
introduced.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "ivanka.assembler-bench.container-image-ids.v1"
SOURCE_SCHEMA = "ivanka.container-image-id.inventory.v1"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SECRET = re.compile(r"/workspace/|/home/|\.fastq|patient[-_]?id", re.I)
RECEIPT_SCHEMA = "ivanka.exploratory.image.receipt.v1"
SOURCE = "https://github.com/ottojung/MiCall"
LOCAL_ID, REPO_DIGEST, ATTESTED = "local-id", "repo-digest", "attested-id"
METHODS = (LOCAL_ID, REPO_DIGEST, ATTESTED)
VERIFIED, BUILD_ONLY = "verified", "build-only"
MEASUREMENT_FIELDS = ("score", "seconds", "runtime", "outcome", "cohort",
                      "canonical_alias", "sample_count")


def is_hex(value, pattern=HEX64):
    return isinstance(value, str) and bool(pattern.fullmatch(value))


def resolve(identity, inventory):
    """Bind one exact identity in entries of ``(local_id, repo_digests)``."""
    if not is_hex(identity):
        return None
    manifest = "sha256:" + identity
    ids = {image_id for image_id, digests in inventory if is_hex(image_id)
           and (image_id == identity or
                any(value == manifest or value.endswith("@" + manifest)
                    for value in digests))}
    if len(ids) == 1:
        found = ids.pop()
        return (LOCAL_ID if found == identity else REPO_DIGEST, found)
    return None  # absent, ambiguous or unverified: never guess an ID


def run_identities(runs):
    """Yield (exact identity, tool) for every non-null published receipt."""
    for run in runs:
        proof = run.get("micall_fork_provenance", {}).get("images", {})
        roster = {item["id"]: item.get("provenance", {})
                  for item in run.get("roster", [])}
        for tool in run.get("tools", []):
            identity = (run.get("images", {}).get(tool)
                        or proof.get(tool, {}).get("image_sha256")
                        or roster.get(tool, {}).get("image_sha256"))
            if identity:
                yield identity, tool


def verify_image_receipt(path, *, evidence_sha256, tool, identity,
                         source_commit, adapter_commit):
    """Verify one standalone OCI build receipt without touching live state."""
    try:
        blob = Path(path).read_bytes()
    except OSError:
        return False
    if hashlib.sha256(blob).hexdigest() != evidence_sha256:
        return False
    try:
        data = json.loads(blob)
    except (ValueError, TypeError):
        return False
    return (data.get("schema") == RECEIPT_SCHEMA
            and data.get("tool_id") == tool
            and data.get("image_sha256") == identity
            and data.get("source_commit") == source_commit
            and data.get("adapter_commit") == adapter_commit
            and data.get("pilot") is False
            and data.get("benchmark") is False
            and is_hex(data.get("native_binary_sha256")))


def check(document, runs):
    """Fail closed unless every published receipt has one verified actual ID."""
    if document.get("schema") != SCHEMA:
        raise ValueError("unsupported container image identity schema")
    if SECRET.search(json.dumps(document)):
        raise ValueError("private path in public image identities")
    source = document.get("source")
    if (not isinstance(source, dict) or source.get("schema") != SOURCE_SCHEMA
            or source.get("kind") != "pinned-podman-store-inventory"
            or not is_hex(source.get("inventory_sha256"))
            or not isinstance(source.get("images"), dict)
            or not source["images"]):
        raise ValueError("invalid pinned store inventory")
    pairs = []
    by_bound = {}
    for tool, item in source["images"].items():
        if (not isinstance(item, dict) or not is_hex(item.get("bound"))
                or not is_hex(item.get("container_image_id"))):
            raise ValueError("unverified pinned inventory entry: " + str(tool))
        bound, image_id = item["bound"], item["container_image_id"]
        if bound in by_bound and by_bound[bound] != image_id:
            raise ValueError("ambiguous pinned digest binding: " + bound)
        by_bound[bound] = image_id
        pairs.append((image_id, {"sha256:" + bound}))

    identities = document.get("identities")
    if not isinstance(identities, dict) or not identities:
        raise ValueError("missing public image identities")
    for key, record in identities.items():
        if (not is_hex(key) or not isinstance(record, dict)
                or record.get("status") != VERIFIED
                or not is_hex(record.get("container_image_id"))
                or record.get("method") not in METHODS
                or not isinstance(record.get("evidence"), str)):
            raise ValueError("invalid published identity: " + str(key))
        method, image_id = record["method"], record["container_image_id"]
        if method == ATTESTED:
            if image_id != key:
                raise ValueError("attested ID is not the receipt itself: " + key)
        elif (by_bound.get(key) != image_id
              or resolve(key, pairs) != (method, image_id)):
            raise ValueError("actual ID differs from source-bound lookup: " + key)
    for identity, tool in run_identities(runs):
        if identity not in identities:
            raise ValueError("no verified actual ID for receipt of " + tool)

    builds = document.get("builds")
    if not isinstance(builds, dict):
        raise ValueError("missing build inventory")
    for tool, item in builds.items():
        if (not isinstance(item, dict) or item.get("status") != BUILD_ONLY
                or any(key in item for key in MEASUREMENT_FIELDS)
                or not is_hex(item.get("evidence_sha256"))
                or not is_hex(item.get("source_commit"), HEX40)
                or not is_hex(item.get("adapter_commit"), HEX40)
                or item.get("source_url") != SOURCE + "/tree/" + item[
                    "adapter_commit"]):
            raise ValueError("invalid standalone build entry: " + str(tool))
        identity = item.get("image_sha256")
        bound = identities.get(identity)
        if (not is_hex(identity) or not bound
                or bound["container_image_id"] != item.get("container_image_id")):
            raise ValueError("build-only record needs a real OCI receipt: " + tool)
    return len(identities)


def validate(site):
    site = Path(site)
    document = json.loads((site / "data/container-image-ids.json").read_text())
    runs = json.loads((site / "data/runs.json").read_text())["runs"]
    runs += json.loads((site / "data/history.json").read_text())["runs"]
    return check(document, runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    args = parser.parse_args()
    print("CONTAINER_IMAGE_IDS_VERIFIED", validate(args.site))


if __name__ == "__main__":
    main()
