"""Read-only actual-ID inventory for PX images from verified receipts.

No build, worker, lease, shared slot or capacity decision is made here. Only
the pinned registry, its verified image receipts and the pinned Podman store
are read, and each bound digest is resolved to one local image ID.
"""
import argparse
import configparser
import json
import os
from pathlib import Path
import tempfile

from . import px_execution
from .exploratory_policy import verified_receipt

SCHEMA = "ivanka.px.image-cutover-preflight.v1"
STATUSES = ("image-pinned", "pilot", "benchmarked")


def storage_fields(conf_path):
    """Read the pinned storage configuration without changing any live setup."""
    conf = configparser.ConfigParser()
    if not conf.read(conf_path):
        raise ValueError("pinned Podman storage config unreadable")
    section = {key: value.strip("\"'") for key, value in conf["storage"].items()}
    if any(not section.get(key) for key in ("driver", "graphroot", "runroot")):
        raise ValueError("pinned Podman storage config incomplete")
    return section


def build(registry_path, storage_conf, receipts_dir):
    registry = json.loads(Path(registry_path).read_bytes())
    if registry.get("schema") != "ivanka.exploratory.assemblers.v1":
        raise ValueError("unsupported PX registry schema")
    storage = storage_fields(storage_conf)
    inventory = px_execution._pinned_image_inventory(storage_conf)
    adapters = registry.get("adapter_branch_commits") or {}
    images = {}
    for item in registry.get("candidates", []):
        if item.get("status") not in STATUSES:
            continue  # source-pinned tools have no image to attest
        tool = item["id"]
        adapter = adapters.get(tool) or item.get("adapter_commit")
        evidence = item.get("image_evidence") or {}
        if not verified_receipt(dict(item, adapter_commit=adapter), evidence,
                                "image", provenance_root=receipts_dir):
            raise ValueError("unverified image receipt: " + tool)
        bound = item["image_sha256"]
        local_id = px_execution.resolve_image_id(bound, inventory=inventory)
        images[tool] = {"bound": bound, "local_id": local_id}
    if not images:
        raise ValueError("no verified image identities in pinned registry")
    return {"schema": SCHEMA, "ok": True,
            "storage": {key: storage[key]
                        for key in ("driver", "graphroot", "runroot")},
            "images": images}


def write_atomic(path, document):
    """Publish one complete inventory by rename; readers never see a partial file."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + ".tmp")
    temporary.write_text(json.dumps(document, sort_keys=True, indent=2) + "\n")
    os.replace(temporary, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--storage-conf", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    document = build(args.registry, args.storage_conf, args.receipts)
    write_atomic(args.output, document)
    print("PX_IDENTITY_INVENTORY", len(document["images"]))


if __name__ == "__main__":
    main()
