"""Publish only ended, named, sampled process-tree RSS, never shared cgroup RAM."""
import hashlib
import json
import math
from pathlib import Path


SCHEMA = "ivanka.memory.process-tree-sampling.v1"


def _add_record(result, source, record):
    name = record.get("container_name")
    count = record.get("samples")
    bytes_seen = record.get("peak_tree_rss_bytes_sampled")
    if (record.get("schema") != SCHEMA
            or source.stem != record.get("container_id")
            or not isinstance(name, str)
            or not name.startswith(("ivanka-bench-ivanka-",
                                    "ivanka-bench-iva-",
                                    "ivanka-bench-synth-"))
            or type(count) is not int or count < 0
            or type(bytes_seen) is not int or bytes_seen < 0):
        raise ValueError("unverified process-tree RAM observation")
    if name in result:
        raise ValueError("same container name has conflicting memory runs")
    result[name] = record


def load(directory):
    if directory is None or not Path(directory).is_dir():
        return {}
    result = {}
    for source in sorted(Path(directory).glob("*.json")):
        _add_record(result, source, json.loads(source.read_text()))
    return result


def snapshot(directory):
    """Read a canonical receipt directory with an explicit byte digest.

    The digest commits to the exact filenames and bytes consumed, not just
    the derived RAM values. No missing/symlinked source is silently dropped.
    """
    directory = Path(directory)
    if not directory.is_absolute() or directory.resolve() != directory or not directory.is_dir():
        raise ValueError("RAM evidence directory is not canonical")
    result, entries = {}, {}
    sources = sorted(directory.glob("*.json"))
    for source in sources:
        if source.is_symlink() or not source.is_file():
            raise ValueError("unsafe RAM receipt path")
        raw = source.read_bytes()
        _add_record(result, source, json.loads(raw))
        entries[source.name] = hashlib.sha256(raw).hexdigest()
    if sources != sorted(directory.glob("*.json")):
        raise ValueError("RAM receipt roster changed during snapshot")
    digest = hashlib.sha256(json.dumps(entries, sort_keys=True,
                                      separators=(",", ":")).encode()).hexdigest()
    return result, {"path": str(directory), "receipt_count": len(entries),
                    "manifest_sha256": digest}


def peak_mib(records, name):
    record = records.get(name)
    if not record or record["samples"] < 2 or not record["observation_ended"]:
        return None
    value = record["peak_tree_rss_bytes_sampled"] / 1048576
    return value if math.isfinite(value) and value > 0 else None


def physical_name(arm, tool, sample, sha_bytes):
    root = arm.get("artifact_dir")
    if not isinstance(root, str):
        return None
    identifier = Path(root).parents[1].name
    subcommand = "iva" if tool == "iva" else "ivanka"
    return f"ivanka-bench-{subcommand}-{identifier}-{sha_bytes(sample.encode())[:8]}"


def synthetic_name(record):
    args = record.get("argv", [])
    if not isinstance(args, list) or args.count("--name") != 1:
        return None
    return args[args.index("--name") + 1]
