"""Prospective, immutable permission to cross the parallel spawn boundary.

A claim may exist before a lease, and a lease before any process. Only new
callers that explicitly opt into this protocol can be recovered on absence
of a permit. The permit is fsynced before the spawn callback, is never
removed by claim retirement, and is bound to both the claim and the lease
journal. Old claims have no such negative evidence and remain fail-closed.
"""
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import stat
import time

from . import heartbeat, lease, watchdog_frontier
from .errors import GuardExceeded

BINDING = "ivanka.parallel.spawn-permit-binding.v1"
NAMESPACE = "ivanka.parallel.spawn-permit-namespace.v1"
SCHEMA = "ivanka.parallel.spawn-permit.v1"
HEX = re.compile(r"[0-9a-f]{64}\Z")
TOKEN = re.compile(r"[0-9a-f]{32}\Z")
# Namespace, capability and heartbeat records are tiny. A bounded read keeps
# a foreign or damaged file from turning admission into an unbounded
# allocation. Replacement is rare; a bounded retry fails closed instead of
# spinning when the path never stabilizes.
RECORD_LIMIT = 1 << 20
REPLACE_RETRIES = 8


def require(ok):
    if not ok:
        raise GuardExceeded("parallel_spawn_authority_unavailable")


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _read_record(path):
    """Read one bounded durable record from the inode currently at ``path``.

    The namespace, observer capability and controller heartbeat are read on
    the authoritative admission path and are republished by an atomic
    replace (the capability on every advertise). A reader that opened a
    superseded inode must not report its stale bytes afterwards, and a
    foreign special file or oversized record must not block or allocate
    without bound. Bracket the read with the path identity and retry on the
    current inode; every damaged shape becomes one guard refusal.
    """
    path = Path(path)
    for attempt in range(REPLACE_RETRIES + 1):
        try:
            fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC |
                         getattr(os, "O_NONBLOCK", 0))
        except OSError as exc:
            raise GuardExceeded("parallel_spawn_authority_unavailable") from exc
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > RECORD_LIMIT:
                raise GuardExceeded("parallel_spawn_authority_unavailable")
            raw = os.pread(fd, RECORD_LIMIT + 1, 0)
            named = path.lstat()
        except OSError as exc:
            raise GuardExceeded("parallel_spawn_authority_unavailable") from exc
        finally:
            os.close(fd)
        if (stat.S_ISREG(named.st_mode) and len(raw) == info.st_size
                and (named.st_dev, named.st_ino, named.st_size)
                == (info.st_dev, info.st_ino, info.st_size)):
            return raw
        if attempt == REPLACE_RETRIES:
            raise GuardExceeded("parallel_spawn_authority_unavailable")
    raise GuardExceeded("parallel_spawn_authority_unavailable")


def _parse_record(raw):
    """One JSON object, with foreign bytes/depth classified as a refusal."""
    try:
        # Decode explicitly: json.loads(bytes) auto-detects UTF-16/32 and
        # UTF-8-sig BOMs, so it could accept a record the journal readers
        # refuse as damage. These records are UTF-8 by contract.
        row = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError, AttributeError) as exc:
        raise GuardExceeded("parallel_spawn_authority_unavailable") from exc
    require(isinstance(row, dict))
    return row


def directory(root):
    return Path(root) / "state" / "parallel-spawn-permits"


def _namespace_staging(entry):
    """True for one never-published ``_create`` temporary of namespace.json.

    ``_create`` writes and fsyncs a temporary, then publishes it only with the
    no-replace hard link. A crash before that link therefore leaves a
    ``.pending`` regular file with no authority. The namespace emptiness proof
    must not mistake it for an existing claim or permit, while any other entry
    (including a symlink with the same name) still refuses.
    """
    return (entry.name.startswith(".namespace.json.")
            and entry.name.endswith(".pending")
            and entry.is_file() and not entry.is_symlink())


def _namespace(root, *, create=False):
    from . import resource_pool
    root = Path(root)
    base = directory(root)
    require(base.parent.is_dir() and not base.parent.is_symlink())
    if create:
        base.mkdir(mode=0o700, exist_ok=True)
    require(base.is_dir() and not base.is_symlink()
            and base.resolve() == base and base.stat().st_mode & 0o077 == 0)
    target = base / "namespace.json"
    if create and not target.exists() and not target.is_symlink():
        # A missing namespace identity cannot be silently reconstructed for
        # an existing claim; any prior claim will bind a different nonce.
        # Dead staging temporaries were never published, so they carry no
        # claim identity and must not block the retry forever.
        require(all(_namespace_staging(entry) for entry in base.iterdir()))
        resource_pool._create(target, {"schema": NAMESPACE, "nonce": secrets.token_hex(16)})
    raw = _read_record(target)
    doc = _parse_record(raw)
    require(set(doc) == {"schema", "nonce"} and doc.get("schema") == NAMESPACE
            and isinstance(doc.get("nonce"), str) and TOKEN.fullmatch(doc["nonce"]))
    info = base.stat()
    if create:
        resource_pool._sync(base)
        resource_pool._sync(base.parent)
    return {"device": info.st_dev, "inode": info.st_ino, "identity_sha256": digest(raw)}


def _journal(root, *, create=False):
    """Read one complete strict journal snapshot from its exact regular inode."""
    from . import resource_pool
    path = lease.path(root)
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    if create:
        flags = os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path, flags, 0o600)
    with os.fdopen(fd, "rb") as stream:
        fcntl.flock(stream, fcntl.LOCK_SH)
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode))
        raw = stream.read()
        try:
            after = path.lstat()
        except OSError as exc:
            raise GuardExceeded("journal_unavailable") from exc
        require((after.st_dev, after.st_ino) == (info.st_dev, info.st_ino)
                and stat.S_ISREG(after.st_mode) and (not raw or raw.endswith(b"\n")))
        if create:
            os.fsync(stream.fileno())
    if create:
        resource_pool._sync(Path(root))
    try:
        # Decode explicitly: json.loads(bytes) auto-detects UTF-16/32 from a
        # BOM, so it could accept a row the lease reader refuses as damage.
        lines = raw.decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise GuardExceeded("journal_unreadable") from exc
    rows = []
    for line in lines:
        if line.strip():
            try:
                row = json.loads(line)
            except (ValueError, RecursionError) as exc:
                # The journal is UTF-8 JSON. Foreign bytes or a nested record
                # are journal damage, not an unclassified decoder crash.
                raise GuardExceeded("journal_unreadable") from exc
            require(isinstance(row, dict) and row.get("schema") == lease.SCHEMA)
            rows.append(row)
    return {"device": info.st_dev, "inode": info.st_ino, "bytes": len(raw),
            "sha256": digest(raw)}, raw, rows


def scoped(rows, ident):
    # Include audit rows as well as active/closed lease events; an unexpected
    # spawn-related audit is not evidence that the callback never ran.
    return [r for r in rows if r.get("lease") == ident or r.get("lease_id") == ident]


def permit_key(ident, token):
    require(isinstance(ident, str) and ident and isinstance(token, str)
            and TOKEN.fullmatch(token))
    return digest(json.dumps([ident, token], separators=(",", ":")).encode())


def prepare(root, ident, token, *, p1_stop_token=None):
    """Called under the pool lock before publishing the new claim."""
    namespace = _namespace(root, create=True)
    frontier, _, rows = _journal(root, create=True)
    require(not scoped(rows, ident))
    key = permit_key(ident, token)
    path = directory(root) / (key + ".json")
    require(not path.exists() and not path.is_symlink())
    bound = {"schema": BINDING, "namespace": namespace,
             "lease_journal_frontier": frontier, "permit_key": key}
    if p1_stop_token is not None:
        from .parallel_p1_reservation import SCHEMA as RESERVATION_SCHEMA
        bound["p1_reservation"] = {"schema": RESERVATION_SCHEMA,
                                   "stop_token": p1_stop_token, "claim_token": token}
    return bound


def check(root, claim):
    """Rebind namespace, exact append-only journal prefix, and unique permit key."""
    bound = claim.get("spawn_permit")
    require(isinstance(bound, dict) and set(bound)-{"p1_reservation"} == {
        "schema", "namespace", "lease_journal_frontier", "permit_key"}
        and bound["schema"] == BINDING
        and bound["permit_key"] == permit_key(claim["lease_id"], claim["token"])
        and bound["namespace"] == _namespace(root))
    from . import parallel_p1_reservation
    parallel_p1_reservation.paths(root, claim)
    current, raw, rows = _journal(root)
    frontier = bound["lease_journal_frontier"]
    require(isinstance(frontier, dict) and set(frontier) == {
        "device", "inode", "bytes", "sha256"}
        and all(type(frontier[k]) is int and frontier[k] >= 0
                for k in ("device", "inode", "bytes"))
        and isinstance(frontier["sha256"], str) and HEX.fullmatch(frontier["sha256"])
        and all(current[k] == frontier[k] for k in ("device", "inode"))
        and frontier["bytes"] <= len(raw)
        and (not frontier["bytes"] or raw[frontier["bytes"]-1:frontier["bytes"]] == b"\n")
        and digest(raw[:frontier["bytes"]]) == frontier["sha256"])
    path = directory(root) / (bound["permit_key"] + ".json")
    return path, scoped(rows, claim["lease_id"])


def absent(path):
    """Only a missing exact directory entry proves permit absence."""
    try:
        path.lstat()
    except FileNotFoundError:
        return True
    return False


def initial_active(root, claim, events):
    """Validate one exact initial CID-null pilot lease, without a spawned CID."""
    require(len(events) == 1)
    row = events[0]
    require(set(row) == {"schema", "lease", "owner", "state", "mode", "cid",
                         "cidfile", "pid", "fingerprint", "at_utc",
                         "watchdog_acquisition_frontier"}
            and row["schema"] == lease.SCHEMA
            and row["lease"] == claim["lease_id"]
            and row["owner"] == claim["lease_owner"]
            and type(row["at_utc"]) in (float, int) and math.isfinite(row["at_utc"])
            and row.get("state") == "active" and row.get("mode") == "pilot"
            and row.get("cid") is None and row.get("pid") is None
            and row.get("fingerprint") is None
            and isinstance(row.get("cidfile"), str))
    frontier = row["watchdog_acquisition_frontier"]
    require(isinstance(frontier, dict)
            and frontier.get("schema") == watchdog_frontier.SCHEMA
            and set(frontier) == {"schema", "bytes", "sha256",
                                  "normalized_bytes", "normalized_sha256"}
            and type(frontier["bytes"]) is int and frontier["bytes"] >= 0
            and type(frontier["normalized_bytes"]) is int
            and frontier["normalized_bytes"] >= 0
            and isinstance(frontier["sha256"], str) and HEX.fullmatch(frontier["sha256"])
            and isinstance(frontier["normalized_sha256"], str)
            and HEX.fullmatch(frontier["normalized_sha256"]))
    cidfile = Path(row["cidfile"])
    require(cidfile.is_absolute() and cidfile.resolve() == cidfile
            and cidfile.is_relative_to(Path(root)) and cidfile.parent.is_dir()
            and absent(cidfile))
    return row


def unbound_heartbeat(root, claim, *, required):
    target = heartbeat.path(root, claim["lease_id"])
    if absent(target):
        require(not required)
        return None
    raw = _read_record(target)
    beat = _parse_record(raw)
    controller = claim["controller"]
    require(beat.get("schema") == heartbeat.SCHEMA
            and beat.get("lease") == claim["lease_id"] and beat.get("cid") is None
            and all(beat.get(k) == controller[k] for k in ("pid", "fingerprint", "cmdline_sha")))
    return digest(raw)


def authorize(root, claim, claim_sha):
    """Publish one immutable permit before calling any spawn callback."""
    from . import resource_pool
    path, events = check(root, claim)
    require(absent(path))
    active = initial_active(root, claim, events)
    beat = unbound_heartbeat(root, claim, required=True)
    from . import parallel_p1_reservation
    reservations = parallel_p1_reservation.observe(root, claim, active, require_stop=True)
    record = {"schema": SCHEMA, "claim_sha256": claim_sha,
              "lease_id": claim["lease_id"], "lease_owner": claim["lease_owner"],
              "token": claim["token"], "controller": claim["controller"],
              "initial_lease_sha256": digest(resource_pool.canonical(active)),
              "heartbeat_sha256": beat, "namespace": claim["spawn_permit"]["namespace"]}
    if reservations is not None:
        record["p1_reservations"] = reservations
    # The permit is durable spawn authority bound to this frontier. Prove the
    # bound prefix and keep the journal locked until the permit is durable:
    # a replacement (offline quarantine or repair) in between must not
    # authorize an arm whose evidence can never be read back.
    with watchdog_frontier.held_bound(
            root, active["watchdog_acquisition_frontier"]):
        resource_pool._create(path, record)
    # Independent append-only evidence makes an accidentally removed permit
    # insufficient to claim that spawn authority was never issued. Neither
    # record is a lease state transition or a scientific result.
    lease.append(root, {"schema": lease.SCHEMA, "event": "parallel_spawn_authorized",
                        "lease_id": claim["lease_id"], "owner": claim["lease_owner"],
                        "permit_sha256": digest(resource_pool.canonical(record)),
                        "claim_sha256": claim_sha, "at_utc": time.time()})
    return path


CAPABILITY = "ivanka.parallel.spawn-watchdog-capability.v1"


def capability_path(root):
    return Path(root)/".parallel-spawn-watchdog.json"


def _source_identity():
    """The observer and recovery must agree on these exact module bytes."""
    here = Path(__file__).resolve().parent
    return {name: digest((here/name).read_bytes()) for name in (
        "parallel_spawn_permit.py", "parallel_p1_reservation.py", "watchdog.py", "watchdog_cli.py")}


def advertise_capability(root, *, storage_conf, graphroot, env):
    """Called by the actual new watchdog entry point, not a readiness grant."""
    from . import store
    pinned = store.pin_env(env, storage_conf=storage_conf)
    require(store.verify_namespace(pinned, graphroot) == str(graphroot))
    record = {"schema": CAPABILITY, "controller": heartbeat.identity(os.getpid()),
              "graphroot": str(graphroot), "storage_sha256": digest(Path(storage_conf).read_bytes()),
              "sources": _source_identity()}
    heartbeat._write(capability_path(root), record)
    return record


def require_capability(root, storage_sha, graphroot, *, snapshot, controller_pid_ns=None):
    """Old, dead, different-store, or different-source watchdogs refuse recovery."""
    path = capability_path(root)
    raw = _read_record(path)
    row = _parse_record(raw)
    require(row.get("schema") == CAPABILITY and row.get("storage_sha256") == storage_sha
            and row.get("graphroot") == str(graphroot) and row.get("sources") == _source_identity())
    owner = row.get("controller")
    require(isinstance(owner, dict)
            and set(owner) == {"pid", "fingerprint", "cmdline_sha"}
            and type(owner.get("pid")) is int and owner["pid"] > 0
            and isinstance(owner.get("fingerprint"), list)
            and len(owner["fingerprint"]) == 2
            and all(type(value) is int for value in owner["fingerprint"])
            and isinstance(owner.get("cmdline_sha"), str) and owner["cmdline_sha"])
    if controller_pid_ns is not None:
        require(type(controller_pid_ns) is int and controller_pid_ns > 0
                and owner["fingerprint"][1] == controller_pid_ns
                and Path("/proc/self/ns/pid").stat().st_ino == controller_pid_ns)
    require(heartbeat.identity(owner["pid"], snapshot()) == owner
            and _read_record(path) == raw)
    return digest(raw)


def require_live_capability(root, *, snapshot, controller_pid_ns):
    """Admission must bind the capability to the SAME live ALIVE observer.

    A capability record from an older observer, or from a different PID
    namespace, is not readiness for this admission even when its own recorded
    process is still alive. Readiness has already validated the ALIVE record's
    freshness and live fingerprint; this adds the exact source/store identity
    and proves both records name one process before any claim or spawn
    authority is created.
    """
    alive = heartbeat.read_alive(root, snapshot=snapshot)
    conf = Path(root) / "storage.conf"
    require(conf.is_file() and not conf.is_symlink())
    graphroot = alive.get("graphroot")
    require(isinstance(graphroot, str) and graphroot)
    storage_sha = digest(conf.read_bytes())
    result = require_capability(root, storage_sha, graphroot,
                                snapshot=snapshot, controller_pid_ns=controller_pid_ns)
    path = capability_path(root)
    raw = _read_record(path)
    # Do not authenticate a second observer using the first observer's digest.
    require(digest(raw) == result)
    owner = _parse_record(raw).get("controller")
    require(isinstance(owner, dict))
    keys = ("pid", "fingerprint", "cmdline_sha")
    require(all(owner.get(k) == alive.get(k) for k in keys))
    # A normal ALIVE refresh by the same observer is fine. Withdrawal,
    # replacement, or a changed store while checking capability is not.
    current = heartbeat.read_alive(root, snapshot=snapshot)
    require(current.get("graphroot") == graphroot
            and all(owner.get(k) == current.get(k) for k in keys)
            and _read_record(path) == raw
            and conf.is_file() and not conf.is_symlink()
            and digest(conf.read_bytes()) == storage_sha)
    return result


def released_proof(root, ident, *, storage_sha, graphroot):
    """Read-only recognition of a previously archived exact pre-spawn close."""
    from . import resource_pool
    try:
        events = scoped(lease.events(root), ident)
        if len(events) != 2:
            return False
        initial, closed = events
        proof = closed.get("proof")
        if (closed.get("state") != "reconciled" or closed.get("reason") != "pre_spawn_authority_absent"
                or closed.get("cid") is not None or not isinstance(proof, dict)
                or proof.get("method") != "parallel_spawn_authority_absent"):
            return False
        claim_sha, archive_name = proof["claim_sha256"], proof["archive"]
        require(isinstance(claim_sha, str) and HEX.fullmatch(claim_sha)
                and isinstance(archive_name, str)
                and re.fullmatch(claim_sha+r"-[0-9a-f]{16}", archive_name))
        path = Path(root)/"state"/"parallel-claim-recovery"/archive_name/"recovery.json"
        require(path.resolve() == path and path.is_file() and not path.is_symlink())
        raw = path.read_bytes()
        require(digest(raw) == proof["recovery_sha256"])
        record = json.loads(raw)
        claim = record["claim"]
        require(record["schema"] == "ivanka.parallel.claim-recovery-pre-spawn.v1"
                and record["scientific_attempt"] is False and record["claim_sha256"] == claim_sha
                and digest(resource_pool.canonical(claim)) == claim_sha
                and record["lease_history"] == [initial]
                and record["storage_sha256"] == storage_sha and record["graphroot"] == str(graphroot)
                and record["proof"] == {k:v for k,v in proof.items() if k != "recovery_sha256"}
                and claim["lease_id"] == ident and closed.get("owner") == claim["lease_owner"]
                and proof["controller_absent"] is True and proof["permit_absent"] is True
                and proof["spawn_audit_absent"] is True and proof["kernel_enforcement"] is False)
        marker, current = check(root, claim)
        require(current == events and absent(marker))
        initial_active(root, claim, [initial])
        from . import parallel_p1_reservation
        require(parallel_p1_reservation.retained_match(
            root, claim, initial, record.get("p1_reservations")))
        return scoped(lease.events(root), ident) == events
    except (GuardExceeded, OSError, KeyError, TypeError, ValueError):
        return False
