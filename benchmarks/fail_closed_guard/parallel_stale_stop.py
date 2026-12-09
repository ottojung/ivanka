"""Archive one orphaned per-arm STOP sentinel after its lease already closed.

The P1 harness arms ``STOP.<token>`` (``token_hex(12)``) for the exact lease
``p1-<owner>-<token>``. If that lease is closed by startup reconciliation
while the arm is proven absent, ``stop.retire_stop`` can no longer retire
the sentinel (it requires a still-active lease) and claim recovery cannot
either (it requires a present claim). The sentinel then outlives every
queue and makes every later "zero active STOPs" boundary check fail.

This transaction retires only that orphaned sentinel, and only on
verifiable identity plus absence: the exact token's lease is the single
lease ending in ``-<token>``, every journal event of that lease names the
owner bytes in the sentinel, its latest journal state is a legitimate
owner/CID-matched close, no parallel claim for the lease is present,
every recorded cidfile is absent, and no bound process fingerprint is
present in the process table. It appends no lease event, signals nothing
and touches no container; the exact sentinel bytes are archived as
immutable evidence under the shared worker barrier and pool lock.
Anything ambiguous leaves the sentinel exactly in place.
"""
import hashlib
import json
import os
import re
import secrets
import stat
import time
from pathlib import Path

from . import binding, lease, proc, resource_pool
from .errors import GuardExceeded

SCHEMA = "ivanka.parallel.stale-stop-retirement.v1"
STOP_TOKEN = re.compile(r"[0-9a-f]{24}\Z")


def require(condition, reason):
    if not condition:
        raise GuardExceeded(reason)


def tokens(root):
    """Sorted token suffixes of per-arm ``STOP.<token_hex(12)>`` sentinels."""
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        return []
    found = []
    for path in sorted(root.glob("STOP.*")):
        suffix = path.name[len("STOP."):]
        if STOP_TOKEN.fullmatch(suffix):
            found.append(suffix)
    return found


def _read_stop(path):
    """Bounded exact sentinel bytes; no symlink, special file or swap."""
    require(not path.is_symlink(), "stale_stop_invalid")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError as exc:
        raise GuardExceeded("stale_stop_absent") from exc
    except OSError as exc:
        raise GuardExceeded("stale_stop_unreadable") from exc
    try:
        with os.fdopen(fd, "rb") as stream:
            fd = -1
            info = os.fstat(stream.fileno())
            require(stat.S_ISREG(info.st_mode), "stale_stop_invalid")
            raw = stream.read(4097)
            named = path.lstat()
            require(len(raw) <= 4096 and len(raw) == info.st_size
                    and stat.S_ISREG(named.st_mode)
                    and (named.st_dev, named.st_ino, named.st_size)
                    == (info.st_dev, info.st_ino, info.st_size),
                    "stale_stop_invalid")
    except GuardExceeded:
        raise
    except OSError as exc:
        raise GuardExceeded("stale_stop_unreadable") from exc
    finally:
        if fd >= 0:
            os.close(fd)
    return raw


def _claim_present(root, ident):
    """True only when absence is proven; an unreadable claim refuses."""
    directory = resource_pool._directory(root)
    if directory.is_symlink():
        raise GuardExceeded("stale_stop_claim_unreadable")
    if not directory.exists():
        return False
    require(directory.is_dir(), "stale_stop_claim_unreadable")
    for path in sorted(directory.iterdir()):
        if path.is_symlink() or not path.is_file():
            raise GuardExceeded("stale_stop_claim_unreadable")
        try:
            row = json.loads(path.read_bytes())
        except (OSError, ValueError) as exc:
            raise GuardExceeded("stale_stop_claim_unreadable") from exc
        require(isinstance(row, dict), "stale_stop_claim_unreadable")
        if row.get("lease_id") == ident:
            return True
    return False


def _fingerprints(history):
    """Distinct bound ``[starttime, pid_ns]`` identities of one lease."""
    found = set()
    for event in history:
        finger = event.get("fingerprint")
        if finger is None:
            continue
        require(isinstance(finger, (list, tuple)) and len(finger) >= 2
                and all(type(value) is int and value > 0
                        for value in finger[:2]),
                "stale_stop_invalid_identity")
        found.add((finger[0], finger[1]))
    return sorted(found)


def _observe(root, token, snapshot):
    """Prove the orphan identity twice-checked by the caller; read-only."""
    path = Path(root) / ("STOP." + token)
    raw = _read_stop(path)
    try:
        owner = raw.decode().strip()
    except UnicodeDecodeError as exc:
        raise GuardExceeded("stale_stop_unreadable") from exc
    require(owner and raw == (owner + "\n").encode()
            and not any(char.isspace() for char in owner),
            "stale_stop_owner_mismatch")

    events = lease.events(root)
    matched = sorted({str(event.get("lease")) for event in events
                      if isinstance(event.get("lease"), str)
                      and event["lease"].endswith("-" + token)})
    require(len(matched) == 1, "stale_stop_lease_ambiguous")
    ident = matched[0]
    history = [event for event in events if event.get("lease") == ident]
    require(any(event.get("state") == "active" for event in history),
            "stale_stop_lease_ambiguous")
    # lease.latest ignores foreign-owner/CID closes, so a closed latest
    # here is the owner's own matched close, never a foreign release.
    closed = lease.latest(events).get(ident)
    require(closed is not None, "stale_stop_lease_ambiguous")
    require(closed.get("state") in lease.CLOSED, "stale_stop_lease_active")
    require(all(lease._owner_of(event) == owner for event in history),
            "stale_stop_lease_owner_mismatch")
    require(_claim_present(root, ident) is False,
            "stale_stop_claim_present")

    cidfiles = sorted({str(event["cidfile"]) for event in history
                       if event.get("cidfile") is not None})
    for cidfile in cidfiles:
        require(Path(cidfile).is_absolute()
                and binding.cidfile_absent(cidfile),
                "stale_stop_cidfile_present")

    fingerprints = _fingerprints(history)
    if fingerprints:
        try:
            table = snapshot()
        except Exception as exc:
            raise GuardExceeded("stale_stop_snapshot_unavailable") from exc
        require(isinstance(table, dict), "stale_stop_snapshot_unavailable")
        present = {(record.get("starttime"), record.get("pid_ns"))
                   for record in table.values()
                   if isinstance(record, dict)}
        require(not any(finger in present for finger in fingerprints),
                "stale_stop_identity_present")
    return {"path": path, "raw": raw, "owner": owner, "lease": ident,
            "history": history, "closed": closed,
            "cidfiles": cidfiles, "fingerprints": fingerprints}


def retire_stale_stop(root, *, token, snapshot=proc.snapshot,
                      wall=time.time):
    """Archive one claim-less ``STOP.<token>`` whose lease already closed.

    Returns the archive directory. Raises :class:`GuardExceeded` without
    any mutation when identity or absence is not proven exactly.
    """
    root = Path(root)
    require(isinstance(token, str) and STOP_TOKEN.fullmatch(token),
            "stale_stop_invalid_token")
    require(root.is_absolute() and root.resolve() == root and root.is_dir(),
            "stale_stop_invalid_root")
    with resource_pool.locked(root / ".global-worker.lock", shared=True,
                              blocking=False), \
            resource_pool.locked(root / ".resource-pool.lock"):
        first = _observe(root, token, snapshot)
        second = _observe(root, token, snapshot)
        require({key: second[key] for key in
                 ("raw", "owner", "lease", "history", "closed",
                  "cidfiles", "fingerprints")}
                == {key: first[key] for key in
                    ("raw", "owner", "lease", "history", "closed",
                     "cidfiles", "fingerprints")},
                "stale_stop_identity_drift")
        archive_base = root / "state" / "parallel-stale-stop-retirement"
        require(not (root / "state").is_symlink()
                and not archive_base.is_symlink()
                and (not archive_base.exists() or archive_base.is_dir()),
                "stale_stop_archive_invalid")
        archive_base.mkdir(mode=0o700, exist_ok=True)
        stop_sha = hashlib.sha256(first["raw"]).hexdigest()
        archive = archive_base / (stop_sha + "-" + secrets.token_hex(8))
        archive.mkdir(mode=0o700)
        record = {"schema": SCHEMA, "at_utc": wall(), "token": token,
                  "lease": first["lease"], "owner": first["owner"],
                  "lease_history": first["history"],
                  "closed_lease": first["closed"],
                  "claim_absent": True, "cidfiles_absent": True,
                  "cidfiles": first["cidfiles"],
                  "fingerprints_absent": True,
                  "fingerprints": [list(item)
                                   for item in first["fingerprints"]],
                  "stop": {"path": str(first["path"]), "sha256": stop_sha,
                           "size": len(first["raw"]),
                           "disposition": "archive_stale_stop"},
                  "kernel_enforcement": False}
        resource_pool._create(archive / "retirement.json", record)
        # Re-read the exact bytes under the same held locks before the
        # move; a replaced sentinel is drift, never something to archive.
        require(hashlib.sha256(_read_stop(first["path"])).hexdigest()
                == stop_sha, "stale_stop_identity_drift")
        os.rename(first["path"], archive / first["path"].name)
        resource_pool._sync(archive)
        resource_pool._sync(root)
        resource_pool._sync(archive_base)
        return archive
