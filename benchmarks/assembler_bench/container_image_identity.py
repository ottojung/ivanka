"""Tool-neutral container image identity for the public benchmark site.

``image_sha256`` stays the receipt identity: it may be a local image ID or an
OCI manifest digest. The actual container image ID is resolved per exact
receipt identity, from a pinned store inventory or attested actual-ID evidence.
Identities, not tool names, are the lookup key: cohorts can reuse an image ID
across tools and one tool can carry different identities across runs.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

SCHEMA = "ivanka.assembler-bench.container-image-ids.v1"
SOURCE_SCHEMA = "ivanka.container-image-id.inventory.v1"
PREFLIGHT_SCHEMA = "ivanka.px.image-cutover-preflight.v1"
SOURCE_KIND = "pinned-podman-store-inventory"
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
SECRET = re.compile(r"/workspace/|/home/|\.fastq|patient[-_]?id", re.I)
RECEIPT_SCHEMA = "ivanka.exploratory.image.receipt.v1"
RECEIPT_SOURCE = "https://github.com/ottojung/MiCall"

VERIFIED, ABSENT, AMBIGUOUS, UNVERIFIED = (
    "verified", "absent", "ambiguous", "unverified")
LOCAL_ID, REPO_DIGEST, ATTESTED_ID = (
    "local-id", "repo-digest", "attested-id")
BUILD_ONLY = "build-only"
METHODS = (LOCAL_ID, REPO_DIGEST, ATTESTED_ID)
MEASUREMENT_FIELDS = ("score", "seconds", "runtime", "outcome", "cohort",
                      "canonical_alias", "sample_count")


def is_hex(value, pattern=HEX64):
    return isinstance(value, str) and bool(pattern.fullmatch(value))


def resolve(identity, inventory):
    """Resolve one identity in a source-bound inventory of image/digest pairs.

    Each entry is ``(local_id, repo_digests)``. Several tags may name one image,
    but a digest bound to two distinct IDs is ambiguous. One image ID can serve
    several tools; that is not an ambiguity of the identity.
    """
    if not is_hex(identity):
        return UNVERIFIED, None, None
    manifest = "sha256:" + identity
    by_id, by_digest = [], []
    for image_id, digests in inventory:
        if not is_hex(image_id):
            continue
        if image_id == identity:
            by_id.append(image_id)
        if any(value == manifest or value.endswith("@" + manifest)
               for value in digests):
            by_digest.append(image_id)
    local_ids = list(dict.fromkeys(by_id))
    digest_ids = list(dict.fromkeys(by_digest))
    if not local_ids and not digest_ids:
        return UNVERIFIED, None, None
    if local_ids and (len(local_ids) != 1 or
                      (digest_ids and set(local_ids) != set(digest_ids))):
        return AMBIGUOUS, None, None
    if len(digest_ids) > 1:
        return AMBIGUOUS, None, None
    if local_ids:
        return VERIFIED, LOCAL_ID, local_ids[0]
    return VERIFIED, REPO_DIGEST, digest_ids[0]


def source_entries(document):
    """Normalise the embedded, public-safe source inventory; fail closed."""
    if (not isinstance(document, dict)
            or document.get("schema") != SOURCE_SCHEMA
            or document.get("kind") != SOURCE_KIND
            or not is_hex(document.get("inventory_sha256"))
            or not isinstance(document.get("images"), dict)
            or not document["images"]):
        raise ValueError("invalid source-bound image inventory")
    entries, by_bound = {}, {}
    for tool, item in document["images"].items():
        if (not isinstance(item, dict) or not is_hex(item.get("bound"))
                or not is_hex(item.get("container_image_id"))):
            raise ValueError("unverified source inventory entry: " + str(tool))
        bound = item["bound"]
        image_id = item["container_image_id"]
        if bound in by_bound and by_bound[bound] != image_id:
            raise ValueError("ambiguous source digest binding: " + bound)
        by_bound[bound] = image_id
        entries[tool] = {"bound": bound, "container_image_id": image_id}
    return entries


def inventory_pairs(source):
    return [(item["container_image_id"], {"sha256:" + item["bound"]})
            for item in source.values()]


def run_identities(runs):
    """Yield (exact identity, tool) for every non-null receipt in published runs."""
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


def from_preflight(preflight, *, inventory_sha256, runs, attested):
    """Derive identity-keyed public evidence from verified source documents."""
    if (preflight.get("schema") != PREFLIGHT_SCHEMA
            or preflight.get("ok") is not True
            or not isinstance(preflight.get("images"), dict)
            or not preflight["images"]):
        raise ValueError("read-only image preflight is not verified")
    images = {}
    for tool, item in preflight["images"].items():
        if (not isinstance(item, dict) or not is_hex(item.get("bound"))
                or not is_hex(item.get("local_id"))):
            raise ValueError("unverified preflight image: " + str(tool))
        images[tool] = {"bound": item["bound"],
                        "container_image_id": item["local_id"]}
    source = {"schema": SOURCE_SCHEMA, "kind": SOURCE_KIND,
              "inventory_sha256": inventory_sha256, "images": images}
    source_entries(source)
    pairs = inventory_pairs(images)
    identities = {}
    for tool, item in images.items():
        status, method, image_id = resolve(item["bound"], pairs)
        if status != VERIFIED:
            raise ValueError("preflight identity did not resolve: " + tool)
        identities[item["bound"]] = {
            "container_image_id": image_id, "status": status,
            "method": method, "tools": [tool]}
    for identity, tool in run_identities(runs):
        if identity in identities:
            identities[identity]["tools"].append(tool)
            continue
        if identity not in attested or not is_hex(identity):
            raise ValueError("no source-bound evidence for run identity: " + tool)
        record = identities.setdefault(identity, {
            "container_image_id": identity, "status": VERIFIED,
            "method": ATTESTED_ID, "evidence": attested[identity],
            "tools": []})
        if tool not in record["tools"]:
            record["tools"].append(tool)
    for record in identities.values():
        record["tools"] = sorted(set(record["tools"]))
    return {"schema": SCHEMA, "source": source,
            "attested": dict(attested), "identities": identities,
            "builds": {}}


def check_identities(document, runs):
    """Cross-check published identities against their source and every run."""
    if document.get("schema") != SCHEMA:
        raise ValueError("unsupported container image identity schema")
    if SECRET.search(json.dumps(document)):
        raise ValueError("private path in public image identities")
    source = source_entries(document.get("source"))
    pairs = inventory_pairs(source)
    identities = document.get("identities")
    if not isinstance(identities, dict) or not identities:
        raise ValueError("missing public image identities")
    by_bound = {item["bound"]: item["container_image_id"]
                for item in source.values()}
    for key, record in identities.items():
        if (not is_hex(key) or not isinstance(record, dict)
                or record.get("status") != VERIFIED
                or not is_hex(record.get("container_image_id"))
                or record.get("method") not in METHODS
                or not isinstance(record.get("tools"), list)
                or any(not isinstance(tool, str) for tool in record["tools"])):
            raise ValueError("invalid published image identity: " + str(key))
        image_id = record["container_image_id"]
        if record["method"] == ATTESTED_ID:
            if image_id != key or not isinstance(record.get("evidence"), str):
                raise ValueError("attested identity lacks actual-ID evidence: " + key)
            continue
        if by_bound.get(key) != image_id:
            raise ValueError("published ID is not source-bound: " + key)
        if resolve(key, pairs) != (VERIFIED, record["method"], image_id):
            raise ValueError("published ID differs from exact lookup: " + key)
    for identity, tool in run_identities(runs):
        if identity not in identities:
            raise ValueError("no verified ID for receipt identity of " + tool)
    return identities


def verify_image_receipt(path, *, receipt_sha256, tool, image_sha256,
                         source_commit, adapter_commit):
    """Verify one standalone build receipt without consulting any live state."""
    try:
        blob = Path(path).read_bytes()
    except OSError:
        return False
    if hashlib.sha256(blob).hexdigest() != receipt_sha256:
        return False
    try:
        data = json.loads(blob)
    except (ValueError, TypeError):
        return False
    return (data.get("schema") == RECEIPT_SCHEMA
            and data.get("tool_id") == tool
            and data.get("image_sha256") == image_sha256
            and data.get("source_commit") == source_commit
            and data.get("adapter_commit") == adapter_commit
            and data.get("benchmark") is False
            and data.get("pilot") is False
            and is_hex(data.get("native_binary_sha256")))


def check_builds(document, identities, *, receipts=None):
    """Build-only provenance carries no measurement or cohort outcome."""
    builds = document.get("builds")
    if not isinstance(builds, dict):
        raise ValueError("missing standalone build inventory")
    for tool, item in builds.items():
        if not isinstance(item, dict) or item.get("status") != BUILD_ONLY:
            raise ValueError("invalid standalone build entry: " + str(tool))
        if any(key in item for key in MEASUREMENT_FIELDS):
            raise ValueError("build-only entry carries a measurement: " + tool)
        if (not is_hex(item.get("evidence_sha256"))
                or not is_hex(item.get("source_commit"), HEX40)
                or not is_hex(item.get("adapter_commit"), HEX40)
                or not isinstance(item.get("source_branch"), str)
                or not item["source_branch"].startswith("bench/")
                or item.get("source_url") != (RECEIPT_SOURCE + "/tree/" +
                                              item["adapter_commit"])):
            raise ValueError("standalone build provenance unverified: " + tool)
        digest = item.get("image_sha256")
        image_id = item.get("container_image_id")
        if digest is None and image_id is None:
            continue  # staged source context, no image identity recorded
        bound = identities.get(digest)
        if (not is_hex(digest) or not bound
                or bound["container_image_id"] != image_id
                or bound["status"] != VERIFIED):
            raise ValueError("standalone build identity unverified: " + tool)
        if receipts is not None and not verify_image_receipt(
                Path(receipts) / item.get("receipt_name", ""),
                receipt_sha256=item["evidence_sha256"], tool=tool,
                image_sha256=digest, source_commit=item["source_commit"],
                adapter_commit=item["adapter_commit"]):
            raise ValueError("standalone build receipt differs: " + tool)
    return builds


def validate(site):
    """Validate the published identity file against all current and past runs."""
    site = Path(site)
    document = json.loads((site / "data/container-image-ids.json").read_text())
    current = json.loads((site / "data/runs.json").read_text())["runs"]
    past = json.loads((site / "data/history.json").read_text())["runs"]
    identities = check_identities(document, current + past)
    check_builds(document, identities)
    return len(identities)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    args = parser.parse_args()
    print("CONTAINER_IMAGE_IDS_VERIFIED", validate(args.site))


if __name__ == "__main__":
    main()
