"""Exact P1-only pre-spawn reservations bound to a prospective claim.

No directory sweep, inferred owner, CID deletion or historical retrofit.
The pinned marker is retained as a non-reusable tombstone; exact bytes of
both auxiliary reservations are archived with the pre-spawn claim proof.
"""
import base64
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import time

from .errors import GuardExceeded

SCHEMA = "ivanka.parallel.p1-reservation.v1"
UNBOUND_STOP_SCHEMA = "ivanka.parallel.pre-spawn-stop-retirement.v1"
UNREADABLE_STOP_SCHEMA = "ivanka.parallel.pre-spawn-stop-quarantine.v1"
STOP_TOKEN = re.compile(r"[0-9a-f]{24}\Z")
CLAIM_TOKEN = re.compile(r"[0-9a-f]{32}\Z")


def require(ok):
    if not ok:
        raise GuardExceeded("parallel_p1_reservation_unavailable")


def paths(root, claim):
    bound = claim["spawn_permit"].get("p1_reservation")
    if bound is None:
        require("p1_reservation" not in claim["spawn_permit"])
        return None
    require(isinstance(bound, dict) and set(bound) == {"schema", "stop_token", "claim_token"}
            and bound["schema"] == SCHEMA
            and isinstance(bound["stop_token"], str) and STOP_TOKEN.fullmatch(bound["stop_token"])
            and isinstance(bound["claim_token"], str) and CLAIM_TOKEN.fullmatch(bound["claim_token"])
            and bound["claim_token"] == claim["token"]
            and claim["lease_id"] == "p1-"+claim["lease_owner"]+"-"+bound["stop_token"])
    root = Path(root)
    base = root/"cidfiles"
    require(root.is_absolute() and root.resolve() == root
            and not base.is_symlink() and (not base.exists() or base.is_dir()))
    return {"stop": root/("STOP."+bound["stop_token"]),
            "pinned": base/(bound["claim_token"]+".pinned"),
            "cidfile": base/(bound["claim_token"]+".cid")}


def read_exact(path):
    """Bounded exact bytes; no symlink, special file, or inode substitution."""
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise GuardExceeded("parallel_p1_reservation_unavailable") from exc
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode))
        raw = stream.read(4097)
        named = path.lstat()
        require(len(raw) <= 4096 and len(raw) == info.st_size
                and stat.S_ISREG(named.st_mode)
                and (named.st_dev, named.st_ino, named.st_size) ==
                    (info.st_dev, info.st_ino, info.st_size))
    return raw, info.st_dev, info.st_ino


def evidence(path, observed):
    if observed is None:
        return None
    raw, device, inode = observed
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
            "size": len(raw), "bytes_base64": base64.b64encode(raw).decode("ascii"),
            "device": device, "inode": inode}


def observe(root, claim, active=None, *, require_stop=False):
    """Verify the exact claim-derived paths, including actual CID absence."""
    from .parallel_spawn_permit import absent
    names = paths(root, claim)
    if names is None:
        return None
    require(absent(names["cidfile"]))
    stop, marker = read_exact(names["stop"]), read_exact(names["pinned"])
    if stop is not None:
        require(stop[0] == (claim["lease_owner"]+"\n").encode())
    if require_stop:
        require(stop is not None)
    if marker is not None:
        try:
            row = json.loads(marker[0])
        except (ValueError, UnicodeDecodeError) as exc:
            raise GuardExceeded("parallel_p1_reservation_unavailable") from exc
        require(isinstance(row, dict)
                and set(row) == {"schema", "lease", "owner", "claim_token", "at_utc"}
                and row["schema"] == SCHEMA and row["lease"] == claim["lease_id"]
                and row["owner"] == claim["lease_owner"] and row["claim_token"] == claim["token"]
                and type(row["at_utc"]) in (float, int) and math.isfinite(row["at_utc"]))
    if active is not None:
        require(marker is not None and active["cidfile"] == str(names["cidfile"]))
    return {"stop": evidence(names["stop"], stop), "pinned": evidence(names["pinned"], marker),
            "cidfile": str(names["cidfile"]), "cidfile_absent": True}


def reserve(root, claim):
    """Publish exact deterministic marker before initial lease acquisition."""
    from . import parallel_spawn_permit as permit, resource_pool
    authority, history = permit.check(root, claim)
    require(permit.absent(authority) and not history)
    names = paths(root, claim)
    require(names is not None)
    prior = observe(root, claim, require_stop=True)
    require(prior["pinned"] is None)
    names["pinned"].parent.mkdir(mode=0o700, exist_ok=True)
    require(not names["pinned"].parent.is_symlink())
    resource_pool._sync(Path(root))
    resource_pool._create(names["pinned"], {"schema": SCHEMA, "lease": claim["lease_id"],
        "owner": claim["lease_owner"], "claim_token": claim["token"], "at_utc": time.time()})
    require(observe(root, claim, require_stop=True)["pinned"] is not None)
    return str(names["cidfile"])


def retained_match(root, claim, active, recorded):
    """A previous archived close may have moved STOP, never its CID marker."""
    current = observe(root, claim, active)
    if current is None:
        return recorded is None
    return (isinstance(recorded, dict) and set(recorded) == set(current)
            and recorded["pinned"] == current["pinned"]
            and recorded["cidfile"] == current["cidfile"]
            and recorded["cidfile_absent"] is True
            and (current["stop"] is None or recorded["stop"] == current["stop"]))


def archive_stop(root, claim, active, observed, archive):
    """Retire only the exact arm's sentinel, after its close is proven."""
    if observed is None or observed["stop"] is None:
        return
    require(observe(root, claim, active) == observed)
    source = paths(root, claim)["stop"]
    target = archive/source.name
    require(not target.exists() and not target.is_symlink())
    os.rename(source, target)
    from . import resource_pool
    resource_pool._sync(Path(root))
    resource_pool._sync(archive)


def retire_unbound_stop(root, claim):
    """Archive this arm's sentinel after its never-acquired claim retires.

    The caller holds the exact claim lock and has already proven that no
    spawn authority exists, so the sentinel cannot still guard a live arm.
    The lease journal must contain no event at all for the claim identity;
    a closed lease keeps its own identity-based stale-stop path. Only exact
    owner bytes at the claim-derived path move, and the bytes are re-read
    immediately before the rename. Anything foreign, replaced or unreadable
    stays in place.
    """
    from . import lease, resource_pool
    root = Path(root)
    names = paths(root, claim)
    if names is None:
        return None
    ident = claim["lease_id"]
    require(not any(event.get("lease") == ident
                    for event in lease.events(root)))
    observed = read_exact(names["stop"])
    if observed is None:
        return None
    raw, device, inode = observed
    require(raw == (claim["lease_owner"] + "\n").encode())
    base = root/"state"/"parallel-pre-spawn-stop-retirement"
    require(not (root/"state").is_symlink() and not base.is_symlink()
            and (not base.exists() or base.is_dir()))
    base.mkdir(mode=0o700, exist_ok=True)
    sha = hashlib.sha256(raw).hexdigest()
    archive = base/(sha+"-"+secrets.token_hex(8))
    archive.mkdir(mode=0o700)
    record = {
        "schema": UNBOUND_STOP_SCHEMA, "at_utc": time.time(),
        "claim": claim, "lease_absent": True,
        "stop": {"path": str(names["stop"]), "sha256": sha,
                 "size": len(raw), "device": device, "inode": inode,
                 "bytes_base64": base64.b64encode(raw).decode("ascii"),
                 "disposition": "archive_unbound_stop"}}
    resource_pool._create(archive/"retirement.json", record)
    current = read_exact(names["stop"])
    require(current is not None and current[0] == raw
            and current[2] == inode)
    os.rename(names["stop"], archive/names["stop"].name)
    resource_pool._sync(archive)
    resource_pool._sync(root)
    resource_pool._sync(base)
    return archive


def _present_regular(path):
    """lstat identity of a present STOP; None when absent, "foreign" if not regular.

    The owner-bound sentinel is always a regular file. A symlink or special
    file is not interpreted as one: it is foreign and is never followed.
    """
    try:
        info = path.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(info.st_mode):
        return "foreign"
    return info


def quarantine_unreadable_stop(root, claim):
    """Preserve an unreadable regular STOP instead of orphaning it.

    The caller holds the exact claim lock and has proven spawn authority
    absent, so this sentinel cannot still guard a live arm. Its bytes are
    never interpreted: the exact lstat identity is recorded and the file is
    moved into evidence for later inspection. That keeps the sentinel out of
    the pool without dropping the only handle that could ever retire it.
    Symlinks and special files stay untouched. Returns True when the exact
    path no longer holds a regular file.
    """
    from . import resource_pool
    root = Path(root)
    names = paths(root, claim)
    if names is None:
        return True
    info = _present_regular(names["stop"])
    if info is None or info == "foreign":
        return True
    base = root/"state"/"parallel-pre-spawn-stop-retirement"
    require(not (root/"state").is_symlink() and not base.is_symlink()
            and (not base.exists() or base.is_dir()))
    base.mkdir(mode=0o700, exist_ok=True)
    archive = base/("unreadable-%d-%d-%s" % (
        info.st_dev, info.st_ino, secrets.token_hex(8)))
    archive.mkdir(mode=0o700)
    record = {
        "schema": UNREADABLE_STOP_SCHEMA, "at_utc": time.time(),
        "claim": claim, "lease_absent": True,
        "stop": {"path": str(names["stop"]),
                 "disposition": "quarantine_unreadable_stop",
                 "content": "unreadable", "device": info.st_dev,
                 "inode": info.st_ino, "size": info.st_size,
                 "mode": info.st_mode, "uid": info.st_uid,
                 "gid": info.st_gid, "mtime_ns": info.st_mtime_ns,
                 "ctime_ns": info.st_ctime_ns}}
    resource_pool._create(archive/"retirement.json", record)
    current = _present_regular(names["stop"])
    require(current not in (None, "foreign")
            and (current.st_dev, current.st_ino, current.st_size,
                 current.st_mtime_ns)
            == (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns))
    os.rename(names["stop"], archive/names["stop"].name)
    moved = (archive/names["stop"].name).lstat()
    require((moved.st_dev, moved.st_ino) == (info.st_dev, info.st_ino))
    resource_pool._sync(archive)
    resource_pool._sync(root)
    resource_pool._sync(base)
    return True


def observe_recovery(root, claim, active=None):
    """Observe reservations for exact crash recovery under the claim lock.

    The caller has already proven spawn authority absent, so an unreadable
    regular sentinel cannot still guard a live arm: quarantine it with its
    exact identity first, exactly as clean claim retirement does, instead of
    letting the dead claim block admission forever. A readable sentinel is
    never moved here (an owner mismatch still refuses), and a symlink or
    special file stays foreign so observation still refuses it.
    """
    names = paths(root, claim)
    if names is not None:
        try:
            read_exact(names["stop"])
        except GuardExceeded:
            quarantine_unreadable_stop(root, claim)
    return observe(root, claim, active)


def retire_unbound_stop_or_keep(root, claim):
    """Retire the owned pre-spawn sentinel; False keeps the claim for retry.

    A failed archive after the claim was unlinked would leave a sentinel with
    no lease identity and no claim for any later exact sweep, which is the
    unrecoverable orphan this path exists to prevent. An unreadable regular
    sentinel is quarantined with its exact identity before the claim moves;
    only a symlink or special file is foreign and may stay behind.
    """
    names = paths(root, claim)
    if names is None:
        return True
    try:
        observed = read_exact(names["stop"])
    except GuardExceeded:
        try:
            return quarantine_unreadable_stop(root, claim)
        except (GuardExceeded, OSError, ValueError, KeyError, TypeError):
            return False
    if observed is None or observed[0] != (claim["lease_owner"] + "\n").encode():
        return True
    try:
        retire_unbound_stop(root, claim)
    except (GuardExceeded, OSError, ValueError, KeyError, TypeError):
        try:
            after = read_exact(names["stop"])
        except GuardExceeded:
            try:
                return quarantine_unreadable_stop(root, claim)
            except (GuardExceeded, OSError, ValueError, KeyError, TypeError):
                return False
        return after is None or after[0] != observed[0]
    return True
