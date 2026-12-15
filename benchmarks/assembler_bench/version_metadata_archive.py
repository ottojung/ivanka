"""Opt-in private archive of explicitly pinned small JSON metadata.

Copies are preservation-only. No reader fallback, source relocation, replay,
deletion or qualification authorization is introduced. Raw data, executables
and directory trees are outside this operation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from . import version_publication as v
from . import version_publication_reconciliation as reconciliation
from . import version_source_dependencies as dependencies

DIRECTORY = "metadata-dependencies"
DEFAULT_MAX_NEW_BYTES = 64 * 1024 * 1024
ROLES = frozenset({
    "overlay_plan", "calibration_plan", "selected_inventory",
    "selected_lane_plan", "lane_receipt", "calibration_campaign",
    "core_campaign",
})


class MetadataChecks(dependencies.Checks):
    """Inspect metadata only, never hash large executable or data files."""

    def pinned(self, role, path, pin, *, document=False):
        if role not in ROLES:
            return None
        try:
            if Path(path).suffix.lower() != ".json":
                return None
        except TypeError:
            return None
        return super().pinned(role, path, pin, document=True)

    def directory(self, role, path):
        return None


def archive_registry(registry, *, apply=False, max_new_bytes=DEFAULT_MAX_NEW_BYTES):
    registry = reconciliation.safe_directory(registry)
    requests = reconciliation.safe_directory(registry / "requests")
    v.require(type(max_new_bytes) is int and max_new_bytes >= 0,
              "invalid metadata archive budget")
    counts = Counter()
    seen = set()
    unavailable_pins = set()
    new_bytes = 0
    for path in sorted(requests.glob("*.json")):
        counts["requests"] += 1
        try:
            req = v.pinned(path, path.stem)
            v.require(req.get("schema") == v.REQUEST, "invalid request schema")
            doc, _ = reconciliation.source_document(registry, req)
            checks, bad = dependencies.inspect(req, doc, checks=MetadataChecks())
        except (OSError, ValueError, KeyError, TypeError, RuntimeError):
            counts["source_errors"] += 1
            continue
        if bad:
            counts["metadata_structure_errors"] += 1
        for (_role, source, pin, _document), status in checks.rows.items():
            if status != "verified":
                counts["unavailable_metadata_references"] += 1
                if v.HEX.fullmatch(pin):
                    unavailable_pins.add(pin)
                continue
            if pin in seen:
                continue
            try:
                raw = v._pinned_bytes(source, pin, max_bytes=dependencies.MAX_METADATA_BYTES)
                v.require(isinstance(json.loads(raw), dict), "expected metadata object")
                target = v._archive_path(registry, pin, directory=DIRECTORY)
                if target.exists() or target.is_symlink():
                    v.require(v._pinned_bytes(target, pin,
                              max_bytes=dependencies.MAX_METADATA_BYTES) == raw,
                              "archived metadata differs")
                    counts["existing_files"] += 1
                elif new_bytes + len(raw) > max_new_bytes:
                    counts["budget_deferred"] += 1
                else:
                    if apply:
                        v._archive_source(registry, pin, raw, directory=DIRECTORY)
                    new_bytes += len(raw)
                    counts["new_files"] += 1
                seen.add(pin)
            except (OSError, ValueError, TypeError, RuntimeError):
                counts["archive_errors"] += 1
    # Verify preservation separately even when the source path has gone.
    # This is not an alternative input for the evidence reader.
    for pin in sorted(unavailable_pins):
        try:
            target = v._archive_path(registry, pin, directory=DIRECTORY)
            if not target.exists() and not target.is_symlink():
                counts["unavailable_source_archive_missing_digests"] += 1
            else:
                raw = v._pinned_bytes(target, pin, max_bytes=dependencies.MAX_METADATA_BYTES)
                v.require(isinstance(json.loads(raw), dict), "expected metadata object")
                counts["unavailable_source_archive_verified_digests"] += 1
        except (OSError, ValueError, TypeError, RuntimeError):
            counts["unavailable_source_archive_invalid_digests"] += 1
    return {"schema": "ivanka.version-metadata-archive.v1",
            "applied": apply, "new_bytes": new_bytes,
            "counts": dict(sorted(counts.items())),
            "replay_authorized": False, "deletion_authorized": False,
            "qualification_claim": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--registry", required=True, type=Path)
    parser.add_argument("--max-new-bytes", type=int, default=DEFAULT_MAX_NEW_BYTES)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    print(json.dumps(archive_registry(args.registry, apply=args.apply,
                                    max_new_bytes=args.max_new_bytes), sort_keys=True))


if __name__ == "__main__":
    main()
