"""Reuse a previously measured integrated image without recreating its build.

The signed public measurement inventory identifies the actual source/image.
Read the same local immutable image's source labels and added binary layer.
The retained-image record is ordinary reproducibility metadata, not a new
build receipt or a substitute for live execution guard admission.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

from benchmarks.assembler_bench import branch_data
from benchmarks.work_evidence import integrated_versions, read_json

SCHEMA = "ivanka.p1.retained-integrated-image.v1"
SHA64 = re.compile(r"[0-9a-f]{64}")
SHA40 = re.compile(r"[0-9a-f]{40}")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def measured_version(repository, snapshot, source, image):
    require(isinstance(source, str) and SHA40.fullmatch(source)
            and isinstance(image, str) and SHA64.fullmatch(image),
            "exact integrated source/image required")
    assets = branch_data.unpack(branch_data.read_local_commit(Path(repository), snapshot))
    versions = [v for v in integrated_versions(read_json(assets["assembler-evidence.json"]))
                if v["source_commit"] == source and v["identity"] == image]
    require(len(versions) == 1, "source/image not in signed integrated inventory")
    observations = [c for c in versions[0]["cases"]
                    if c.get("outcome") == "success" and not c.get("input_variant")]
    require(observations, "no successful original-input observation for integrated image")
    return len(observations)


def image_row(source, binary, role):
    require(isinstance(binary, str) and SHA64.fullmatch(binary)
            and isinstance(role, str) and bool(role),
            "retained binary hash/role missing")
    return {"source_commit": source, "portable_binary_sha256": binary, "role": role}


def observe(repository, snapshot, source, image):
    from . import p1_bounded_pilot_runner as runner

    measured = measured_version(repository, snapshot, source, image)
    env = runner.pinned_inspect_env()
    rc, raw = runner._default_inspect(image, "{{json .Config.Labels}}", env=env)
    require(rc == 0, "retained image unavailable in pinned store")
    labels = json.loads(raw)
    row = image_row(source, labels.get("org.ottojung.ivanka.binary-sha256"),
                    labels.get("org.ottojung.ivanka.pilot-role"))
    runner.verify_image_contract(image, source, env=env,
                                 image_manifest=runner.portable_image_contract(row))
    layer = runner.verify_image_layer_contract(image, env=env,
                expected_sha=row["portable_binary_sha256"])
    return {"schema": SCHEMA, "snapshot_repository": str(Path(repository)),
            "snapshot": snapshot, "source_commit": source, "image": image,
            "previous_successful_original_observations": measured,
            "binary_sha256": row["portable_binary_sha256"], "role": row["role"],
            "added_layer_digest": layer["added_digest"],
            "build_executed": False, "qualification_claim": False}


def load(path, expected_sha, source, image):
    """Read reuse metadata, recheck its actual measured identity, not a build."""
    path = Path(path)
    raw = path.read_bytes()
    require(expected_sha == hashlib.sha256(raw).hexdigest(),
            "retained image record digest differs")
    doc = json.loads(raw)
    require(doc["schema"] == SCHEMA and doc["source_commit"] == source
            and doc["image"] == image and doc["build_executed"] is False
            and doc["qualification_claim"] is False
            and isinstance(doc["added_layer_digest"], str),
            "retained integrated image identity differs")
    count = measured_version(doc["snapshot_repository"], doc["snapshot"], source, image)
    require(count == doc["previous_successful_original_observations"],
            "retained integrated measurement count differs")
    row = image_row(source, doc["binary_sha256"], doc["role"])
    return doc, row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot-repository", required=True, type=Path)
    for name in ("snapshot", "source", "image"):
        parser.add_argument("--"+name, required=True)
    parser.add_argument("--out", required=True, type=Path)
    a = parser.parse_args()
    doc = observe(a.snapshot_repository, a.snapshot, a.source, a.image)
    with a.out.open("x") as f:
        json.dump(doc, f, sort_keys=True, indent=2)
        f.write("\n")
    print(json.dumps({"path": str(a.out), "sha256": hashlib.sha256(a.out.read_bytes()).hexdigest(),
                      **doc}, sort_keys=True))


if __name__ == "__main__":
    main()
