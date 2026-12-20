"""Cooperative, snapshot-only adoption of an already revalidated work bundle.

The preparation command owns evidence validation. This command only prevents
a lost update and silent record changes while adopting that exact proposal.
It is not a qualification evaluator, and never adds or drops records.
"""
import argparse
from contextlib import contextmanager, nullcontext
from decimal import Decimal
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile

from benchmarks.work_evidence import SCHEMA, branch_data

SHA256 = re.compile(r"[0-9a-f]{64}")
SHA40 = re.compile(r"[0-9a-f]{40}")
LOCK = ".current-adoption.lock"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_regular(path):
    """Read ordinary file bytes, detecting a concurrent replace or rewrite."""
    def pin(st):
        return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)

    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        require(stat.S_ISREG(before.st_mode), "expected ordinary evidence file")
        raw = stream.read()
        after = os.fstat(stream.fileno())
    require(pin(before) == pin(after) == pin(path.lstat())
            and len(raw) == before.st_size, "evidence file changed during read")
    return raw, stat.S_IMODE(before.st_mode)


@contextmanager
def adoption_lock(root):
    path = root / LOCK
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode), "invalid adoption lock")
        fcntl.flock(fd, fcntl.LOCK_EX)
        require(os.path.samestat(os.fstat(fd), path.lstat()), "adoption lock replaced")
        yield path, fd
    finally:
        os.close(fd)


def exact_equal(a, b):
    """Preserve JSON scalar types, not Python's bool/int or float coercions."""
    if type(a) is not type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(exact_equal(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(exact_equal(x, y) for x, y in zip(a, b))
    return a == b


def no_superseded(readback):
    """No record was superseded, in the legacy or the current readback shape.

    The refresh readback carries the resolution counter as well as the metric
    and batch-member counters; an older readback has only the latter two. Both
    shapes are accepted, every counter must be exactly integer zero, and an
    unknown counter is refused rather than ignored.
    """
    superseded = readback.get("superseded_records")
    shapes = ({"metric_records", "batch_members"},
              {"metric_records", "batch_members", "resolution_records"})
    return (isinstance(superseded, dict) and set(superseded) in shapes
            and all(type(value) is int and value == 0
                    for value in superseded.values()))


def document(raw):
    def bad_constant(value):
        raise ValueError("nonfinite JSON constant: " + value)

    def unique_keys(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, "duplicate JSON key")
            result[key] = value
        return result

    obj = json.loads(raw, parse_float=Decimal, parse_constant=bad_constant,
                     object_pairs_hook=unique_keys)
    require(isinstance(obj, dict), "expected JSON object")
    return obj


def sync_directory(root):
    fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def backup_old(root, raw, sha):
    path = root / ("current.pre-" + sha + ".json")
    fd, name = tempfile.mkstemp(prefix=".current.backup.", dir=root)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        try:
            os.link(temp, path, follow_symlinks=False)
        except FileExistsError:
            require(read_regular(path)[0] == raw, "existing backup differs")
    finally:
        temp.unlink()
    sync_directory(root)
    return path


def adopt_snapshot(root, proposal, *, expected_old, expected_new,
                   live_snapshot, adopt=False):
    """Check and optionally adopt a strict snapshot-only canonical refresh.

    The lock serializes cooperating writers. A legacy writer that does not
    use it is not covered, so current bytes are also rechecked just before
    replacement. No network call occurs after the final current-byte check.
    """
    root, proposal = Path(root), Path(proposal)
    require(root.is_absolute() and root.resolve() == root and root.is_dir(),
            "existing root must be a canonical directory")
    require(proposal.is_absolute() and proposal.resolve() == proposal
            and proposal.is_dir() and proposal != root,
            "proposal must be a separate canonical directory")
    require(all(isinstance(x, str) and SHA256.fullmatch(x)
                for x in (expected_old, expected_new)), "exact proposal digests required")
    new_raw, _ = read_regular(proposal / "current.json")
    readback = document(read_regular(proposal / "readback.json")[0])
    require(digest(new_raw) == expected_new == readback.get("proposed_sha256")
            and expected_old == readback.get("old_sha256"),
            "proposal digest differs from canonical readback")
    new = document(new_raw)
    snapshot = new.get("snapshot")
    require(isinstance(snapshot, str) and SHA40.fullmatch(snapshot)
            and snapshot == readback.get("snapshot")
            and new.get("schema") == SCHEMA
            and isinstance(new.get("records"), list)
            and type(readback.get("record_count")) is int
            and readback["record_count"] == len(new["records"])
            and readback.get("qualification_claim") is False
            and readback.get("omitted_candidate_records") == []
            and no_superseded(readback),
            "not a complete snapshot-only refresh")
    with (adoption_lock(root) if adopt else nullcontext()) as lock:
        current = root / "current.json"
        old_raw, mode = read_regular(current)
        require(digest(old_raw) == expected_old, "current bundle advanced")
        old = document(old_raw)
        require(old.get("schema") == SCHEMA
                and isinstance(old.get("snapshot"), str)
                and SHA40.fullmatch(old["snapshot"])
                and old["snapshot"] == readback.get("old_snapshot")
                and exact_equal({**old, "snapshot": snapshot}, new),
                "refresh changes records or non-snapshot bindings")
        require(live_snapshot() == snapshot, "signed publication advanced")
        result = {"adopted": False, "snapshot": snapshot,
                  "old_sha256": expected_old, "proposed_sha256": expected_new,
                  "record_count": len(new["records"]), "qualification_claim": False}
        if not adopt:
            return result
        backup = backup_old(root, old_raw, expected_old)
        fd, name = tempfile.mkstemp(prefix=".current.json.", dir=root)
        temp = Path(name)
        try:
            with os.fdopen(fd, "wb") as stream:
                os.fchmod(stream.fileno(), mode)
                stream.write(new_raw)
                stream.flush()
                os.fsync(stream.fileno())
            require(live_snapshot() == snapshot, "signed publication advanced")
            require(read_regular(current)[0] == old_raw, "current bundle advanced")
            require(os.path.samestat(os.fstat(lock[1]), lock[0].lstat()),
                    "adoption lock replaced")
            os.replace(temp, current)
            # If this fails after replacement, propagate the error; do not
            # claim durable adoption or roll back a possible concurrent writer.
            sync_directory(root)
        finally:
            if temp.exists():
                temp.unlink()
        require(read_regular(current)[0] == new_raw, "adopted bundle changed")
        return {**result, "adopted": True, "backup": str(backup),
                "final_sha256": expected_new}


def current_signed_ref():
    """Bounded ref lookup; the preparation command verified its signature."""
    text = subprocess.check_output(
        ["git", "ls-remote", branch_data.REMOTE, branch_data.REF],
        text=True, timeout=20)
    fields = text.split()
    require(len(fields) == 2 and fields[1] == branch_data.REF
            and SHA40.fullmatch(fields[0]), "canonical publication ref unavailable")
    return fields[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--existing-root", required=True, type=Path)
    parser.add_argument("--proposal", required=True, type=Path)
    parser.add_argument("--expected-old-sha256", required=True)
    parser.add_argument("--expected-proposed-sha256", required=True)
    parser.add_argument("--adopt", action="store_true")
    args = parser.parse_args()
    result = adopt_snapshot(args.existing_root, args.proposal,
                            expected_old=args.expected_old_sha256,
                            expected_new=args.expected_proposed_sha256,
                            live_snapshot=current_signed_ref,
                            adopt=args.adopt)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
