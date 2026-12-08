"""Explicit immutable retry imports, consumed only between fixed worker batches.

Registering a request does not import a proof. An opted-in service holds its
normal exclusive controller lock, verifies a fresh signed snapshot and the
entire exact isolated proof set, then appends through the ordinary importer.
No evaluator, budget, scheduler priority, or publication rule is changed.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile

from . import branch_data
from . import exact_likelihood as exact
from . import exact_likelihood_retry_import as imp
from . import read_metrics_cache as cache

SCHEMA = "ivanka.exact-likelihood-retry-import-request.v1"
COMPLETION = "ivanka.exact-likelihood-retry-import-completion.v1"
HEX = re.compile(r"[a-f0-9]{64}")
COMMIT = re.compile(r"[a-f0-9]{40}")
MAX_BYTES = 2 * 1024 * 1024


def read_private(path):
    path = Path(path)
    exact.require(path.resolve() == path, "unsafe retry import record")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        exact.require(stat.S_ISREG(before.st_mode) and before.st_uid == os.getuid()
                      and not before.st_mode & 0o077 and before.st_size <= MAX_BYTES,
                      "unsafe retry import record")
        raw = stream.read(MAX_BYTES+1)
        after = os.fstat(stream.fileno())
    def identity(info):
        return (info.st_dev,info.st_ino,info.st_size,info.st_ctime_ns,info.st_mtime_ns)
    exact.require(identity(before) == identity(after) == identity(path.lstat())
                  and len(raw) == before.st_size, "retry import record changed")
    return raw


def append_record(path, doc):
    """Never replace a request or completion, even after interruption."""
    raw = cache.encode(doc) + b"\n"
    exact.require(len(raw) <= MAX_BYTES, "retry import record too large")
    fd, name = tempfile.mkstemp(prefix=".retry-import-", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temporary, path)
        except FileExistsError:
            exact.require(read_private(path) == raw, "immutable retry import record differs")
        dfd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(dfd)
        finally:
            os.close(dfd)
    finally:
        temporary.unlink(missing_ok=True)


def directories(destination):
    scheduler = cache.private_directory(destination.root / "scheduler")
    root = cache.private_directory(scheduler / "retry-imports")
    return (cache.private_directory(root / "requests"),
            cache.private_directory(root / "completed"))


def proof_pins(source):
    pins = {}
    for path in sorted(source.upgrades.iterdir()):
        exact.require(path.suffix == ".json" and HEX.fullmatch(path.stem),
                      "unexpected isolated retry file")
        pins[path.stem] = hashlib.sha256(read_private(path)).hexdigest()
    exact.require(bool(pins), "empty retry import source")
    return pins


def validate_request(doc, destination, request):
    exact.require(isinstance(doc, dict) and set(doc) ==
                  {"schema", "destination", "source", "registration_snapshot", "proof_pins"}
                  and doc["schema"] == SCHEMA
                  and doc["destination"] == str(destination.root)
                  and isinstance(doc["source"], str) and Path(doc["source"]).is_absolute()
                  and isinstance(doc["registration_snapshot"], str)
                  and COMMIT.fullmatch(doc["registration_snapshot"])
                  and isinstance(doc["proof_pins"], dict) and doc["proof_pins"]
                  and all(HEX.fullmatch(k) and isinstance(v, str) and HEX.fullmatch(v)
                          for k, v in doc["proof_pins"].items())
                  and exact.digest(doc) == request,
                  "invalid retry import request identity")


def register(report, snapshot, source, destination):
    """Read-only scientific preflight; append only an explicit queue request."""
    exact.require(destination.readonly and source.readonly
                  and isinstance(snapshot, str) and COMMIT.fullmatch(snapshot),
                  "registration requires read-only caches and exact snapshot")
    imp.distinct_caches(source, destination)
    with exact.controller_lock(source.root):
        pins = proof_pins(source)
        plans = imp._validated_retries(report, source, destination)
        exact.require({p["binding_sha256"] for _, _, p in plans} == set(pins)
                      and proof_pins(source) == pins, "isolated retry proof set changed")
        doc = {"schema": SCHEMA, "destination": str(destination.root),
               "source": str(source.root), "registration_snapshot": snapshot,
               "proof_pins": pins}
        request = exact.digest(doc)
        validate_request(doc, destination, request)
        requests, _ = directories(destination)
        append_record(requests / (request + ".json"), doc)
        return request


def validate_completion(record, request_doc, request):
    """Validate completion record shape, not current proof or publication state."""
    exact.require(isinstance(record, dict)
                  and set(record) == {"schema", "request_sha256", "snapshot", "verified", "imported"}
                  and record["schema"] == COMPLETION and record["request_sha256"] == request
                  and isinstance(record["snapshot"], str) and COMMIT.fullmatch(record["snapshot"])
                  and type(record["verified"]) is int
                  and record["verified"] == len(request_doc["proof_pins"])
                  and type(record["imported"]) is int and 0 <= record["imported"] <= record["verified"],
                  "invalid retry import completion")


def consume_one(report, snapshot, destination, token, path, completed):
    """Called only by the owning fixed controller at a quiescent batch boundary."""
    exact.require_controller_lock(destination.root, token)
    exact.require(not destination.readonly and path.suffix == ".json"
                  and HEX.fullmatch(path.stem) and COMMIT.fullmatch(snapshot),
                  "invalid retry import consumption")
    requests, expected_completed = directories(destination)
    exact.require(path.parent == requests and completed == expected_completed,
                  "retry import queue path differs")
    doc = json.loads(read_private(path))
    request = path.stem
    validate_request(doc, destination, request)
    receipt = completed / path.name
    if receipt.exists() or receipt.is_symlink():
        old = json.loads(read_private(receipt))
        validate_completion(old, doc, request)
        return None
    source = exact.Cache(Path(doc["source"]), readonly=True)
    imp.distinct_caches(source, destination)
    # This is the same source lock used by the batch executor and standalone
    # importer. A running isolated batch or a modified roster cannot be imported.
    with exact.controller_lock(source.root):
        exact.require(proof_pins(source) == doc["proof_pins"], "isolated retry proof set changed")
        plans = imp._validated_retries(report, source, destination)
        exact.require({p["binding_sha256"] for _, _, p in plans} == set(doc["proof_pins"])
                      and proof_pins(source) == doc["proof_pins"], "isolated retry proof set changed")
        exact.require_controller_lock(destination.root, token)
        result = imp._append_validated(destination, plans)
        record = {"schema": COMPLETION, "request_sha256": request,
                  "snapshot": snapshot, **result}
        append_record(receipt, record)
        return record


def consume_pending(report, snapshot, destination, token):
    exact.require_controller_lock(destination.root, token)
    requests, completed = directories(destination)
    for path in sorted(requests.glob("*.json")):
        try:
            record = consume_one(report, snapshot, destination, token, path, completed)
            if record is not None:
                print("EXACT_RETRY_IMPORT_COMPLETED", json.dumps(record, sort_keys=True), flush=True)
        except (OSError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            # No completion marker on refusal. A later fresh snapshot can
            # retry; another request and ordinary backfill are not starved.
            request = path.stem if HEX.fullmatch(path.stem) else "invalid"
            print("EXACT_RETRY_IMPORT_REFUSED", request, type(exc).__name__, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--destination", type=Path, required=True)
    parser.add_argument("--snapshot-repository", type=Path, required=True)
    parser.add_argument("--snapshot", required=True)
    a = parser.parse_args()
    frame = branch_data.read_local_commit(a.snapshot_repository, a.snapshot)
    report = json.loads(branch_data.unpack(frame)["runs.json"])
    request = register(report, a.snapshot, exact.Cache(a.source, readonly=True),
                       exact.Cache(a.destination, readonly=True))
    print(json.dumps({"request_sha256": request, "registered": True,
                      "imported": False, "qualification_claim": False}, sort_keys=True))


if __name__ == "__main__":
    main()
