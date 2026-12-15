"""Durable shared-worker admission, independent of assembler identity.

All participants must use this protocol before enabling concurrent execution.
The former global worker lock remains a shared barrier throughout ordinary
arms, and exclusive for legacy workers, builds, and registry mutations.
The resource lock only serializes claim transactions. No available-space
threshold, assembler preference, or orphan auto-deletion exists here.
"""
from contextlib import contextmanager
from dataclasses import asdict
import fcntl
import hashlib
import json
import logging
import os
from pathlib import Path
import secrets
import stat
import tempfile

from . import heartbeat, lease, proc, watchdog, parallel_spawn_permit
from .errors import GuardExceeded
from .resource_budget import Budget, Request
from benchmarks.kernel_accounting.profile import ResourceProfile

SCHEMA = "ivanka.benchmark.parallel-claim.v1"
BUDGET_SCHEMA = "ivanka.benchmark.parallel-budget.v1"
# The budget and each claim are tiny immutable records. A bounded read keeps
# a foreign or damaged file from turning admission into an unbounded
# allocation.
BUDGET_LIMIT = 1 << 16
CLAIM_LIMIT = 1 << 16


def canonical(row):
    return (json.dumps(row, sort_keys=True, separators=(",", ":")) + "\n").encode()


def state_directory(root):
    """The state directory, refusing any link or foreign representation.

    Every archive, retirement and spawn-permit transaction already requires
    ``root/state`` to be the checked project-owned directory. Admission is
    authoritative for capacity, so it must use the same identity instead of
    reading a foreign budget or publishing claims through a symlink. A
    missing directory is returned for callers that create or classify it.
    """
    state = Path(root) / "state"
    if state.is_symlink():
        raise GuardExceeded("invalid_config")
    if state.exists() and (not state.is_dir()
                           or state.resolve() != state.absolute()):
        raise GuardExceeded("invalid_config")
    return state


def budget_path(root):
    return state_directory(root) / "parallel-budget.json"


def _directory(root):
    return state_directory(root) / "parallel-claims"


def _path(root, key):
    return _directory(root) / (hashlib.sha256(key.encode()).hexdigest() + ".json")


def boundary_present(path):
    """A sentinel exists in every representation, including broken links.

    Coordination markers are presence signals, not regular files: a dangling,
    cyclic or replaced symlink must stay fail-closed exactly like a live file.
    """
    path = Path(path)
    return path.exists() or path.is_symlink()


@contextmanager
def locked(path, shared=False, blocking=True):
    path = Path(path)
    if path.is_symlink():
        raise GuardExceeded("lock_unavailable")
    fd = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        kind = fcntl.LOCK_SH if shared else fcntl.LOCK_EX
        try:
            fcntl.flock(fd, kind | (0 if blocking else fcntl.LOCK_NB))
        except BlockingIOError as exc:
            raise GuardExceeded("lock_unavailable") from exc
        yield
    finally:
        os.close(fd)


def require_claim_inode(path, fd):
    """A locked descriptor must still name the authoritative claim inode."""
    if fd is None:
        raise GuardExceeded("parallel_claim_identity_lost")
    try:
        info, named = os.fstat(fd), Path(path).lstat()
    except OSError as exc:
        raise GuardExceeded("parallel_claim_identity_lost") from exc
    if (not stat.S_ISREG(info.st_mode) or not stat.S_ISREG(named.st_mode)
            or (info.st_dev, info.st_ino) != (named.st_dev, named.st_ino)):
        raise GuardExceeded("parallel_claim_identity_lost")


@contextmanager
def claim_lock(path):
    """Lock the existing exact claim inode, never create a missing claim."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC | os.O_NONBLOCK)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise GuardExceeded("parallel_claim_controller_locked") from exc
        require_claim_inode(path, fd)
        yield fd
    finally:
        os.close(fd)


def _sync(directory):
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _create(path, row):
    """Publish immutable JSON only after the complete file is durable."""
    path = Path(path)
    payload = canonical(row)
    staging = path.parent
    if path.parent.name == "parallel-claims":
        # A crash before the no-replace link has not published a claim.
        # Keep such files out of the authoritative claim roster, without
        # relaxing that roster's validation or ignoring unknown entries.
        staging = path.parent.parent / ".parallel-claim-staging"
        if staging.is_symlink():
            raise GuardExceeded("parallel_claim_unreadable")
        staging.mkdir(mode=0o700, exist_ok=True)
        if staging.is_symlink() or not staging.is_dir():
            raise GuardExceeded("parallel_claim_unreadable")
    fd, name = tempfile.mkstemp(prefix="." + path.name + ".",
                                suffix=".pending", dir=staging)
    temp = Path(name)
    try:
        with os.fdopen(fd, "wb") as out:
            out.write(payload)
            out.flush()
            os.fsync(out.fileno())
        os.link(temp, path, follow_symlinks=False)
    finally:
        temp.unlink(missing_ok=True)
    _sync(path.parent)


def initialize(root, budget):
    """One explicit provisioning step; refuse live claims or prior config."""
    root = Path(root)
    if not isinstance(budget, Budget):
        raise ValueError("invalid budget")
    with locked(root / ".global-worker.lock", blocking=False):
        if any(r.get("state") not in lease.CLOSED
               for r in lease.latest(lease.events(root)).values()):
            raise GuardExceeded("lease_unavailable")
        state = root / "state"
        if state.is_symlink() or (state.exists() and not state.is_dir()):
            raise GuardExceeded("invalid_config")
        state.mkdir(parents=True, exist_ok=True)
        if (state.is_symlink() or not state.is_dir()
                or state.resolve() != state.absolute()):
            raise GuardExceeded("invalid_config")
        path = budget_path(root)
        claims = _directory(root)
        if claims.is_symlink():
            raise GuardExceeded("invalid_config")
        claims.mkdir(exist_ok=True)
        if any(claims.iterdir()):
            raise GuardExceeded("lease_unavailable")
        _create(path, {"schema": BUDGET_SCHEMA, "budget": asdict(budget)})
    return path


def read_budget(root):
    """Read the exact durable budget, refusing every damaged shape once.

    Admission, recovery, retirement and the PX supervisor all bind capacity
    to this one record. A truncated, replaced or hand-edited file must become
    one guard refusal here, not a raw JSONDecodeError/KeyError/TypeError
    escaping from whichever caller happened to read it first. The returned
    digest is over exactly the bytes that were validated, so every claim
    published under it names the same record.
    """
    path = budget_path(root)
    if path.is_symlink() or not path.is_file():
        raise GuardExceeded("parallel_budget_unavailable")
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW |
                     getattr(os, "O_NONBLOCK", 0))
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > BUDGET_LIMIT:
                raise GuardExceeded("parallel_budget_unreadable")
            raw = stream.read(BUDGET_LIMIT + 1)
            named = path.lstat()
            if (not stat.S_ISREG(named.st_mode) or len(raw) != info.st_size
                    or (named.st_dev, named.st_ino, named.st_size)
                    != (info.st_dev, info.st_ino, info.st_size)):
                raise GuardExceeded("parallel_budget_unreadable")
    except GuardExceeded:
        raise
    except OSError as exc:
        raise GuardExceeded("parallel_budget_unavailable") from exc
    try:
        row = json.loads(raw)
        if not isinstance(row, dict):
            raise GuardExceeded("parallel_budget_unreadable")
        if row.get("schema") != BUDGET_SCHEMA:
            raise GuardExceeded("invalid_config")
        return Budget(**row["budget"]), hashlib.sha256(raw).hexdigest()
    except GuardExceeded:
        raise
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        raise GuardExceeded("parallel_budget_unreadable") from exc


def claim_identity(row):
    """The controller and owner every claim consumer must be able to trust.

    A claim that carries the right schema can still omit or mistype these
    fields. Without them no consumer can decide whether the arm is live, dead
    or foreign, so a raw KeyError/TypeError would escape as an unclassified
    crash. Refuse the exact record instead of guessing any part of it.
    """
    owner = row.get("controller")
    lease_owner = row.get("lease_owner")
    if (not isinstance(owner, dict)
            or type(owner.get("pid")) is not int or owner["pid"] <= 0
            or not isinstance(owner.get("fingerprint"), list)
            or len(owner["fingerprint"]) != 2
            or not all(type(value) is int for value in owner["fingerprint"])
            or not isinstance(owner.get("cmdline_sha"), str)
            or not owner["cmdline_sha"]
            or not isinstance(lease_owner, str) or not lease_owner):
        raise GuardExceeded("parallel_claim_unreadable")
    return owner, lease_owner


def _claim_bytes(path):
    """Read one claim from the exact regular inode named by ``path``.

    Every entry in the claim roster is authoritative, so a symlink, special
    file, oversized record or inode replacement must become one guard
    refusal instead of being followed, blocking or silently substituted.
    """
    path = Path(path)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW |
                     getattr(os, "O_NONBLOCK", 0))
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > CLAIM_LIMIT:
                raise GuardExceeded("parallel_claim_unreadable")
            raw = os.pread(fd, CLAIM_LIMIT + 1, 0)
            named = path.lstat()
            if (not stat.S_ISREG(named.st_mode) or len(raw) != info.st_size
                    or (named.st_dev, named.st_ino, named.st_size)
                    != (info.st_dev, info.st_ino, info.st_size)):
                raise GuardExceeded("parallel_claim_unreadable")
        finally:
            os.close(fd)
    except GuardExceeded:
        raise
    except OSError as exc:
        raise GuardExceeded("parallel_claim_unreadable") from exc
    return raw


def _parse(path, digest):
    try:
        row = json.loads(_claim_bytes(path))
        if (not isinstance(row, dict) or row.get("schema") != SCHEMA
                or row.get("budget_sha256") != digest):
            raise GuardExceeded("parallel_claim_unreadable")
        q = row["request"]
        request = Request(q["key"], q["priority"], ResourceProfile(**q["profile"]))
        if path.name != hashlib.sha256(request.key.encode()).hexdigest() + ".json":
            raise GuardExceeded("parallel_claim_unreadable")
        if not isinstance(row.get("lease_id"), str) or not row["lease_id"]:
            raise GuardExceeded("parallel_claim_unreadable")
        claim_identity(row)
    except GuardExceeded:
        raise
    except (ValueError, TypeError, KeyError, RecursionError) as exc:
        # A damaged claim is an ordinary guard refusal, not an arbitrary
        # exception that each caller would have to classify separately.
        raise GuardExceeded("parallel_claim_unreadable") from exc
    return row, request


def active_claims(root, digest, *, snapshot=None, new_ident=None):
    """Validate every peer before treating it as an admitted live resource."""
    directory = _directory(root)
    if directory.is_symlink() or not directory.is_dir():
        raise GuardExceeded("parallel_claim_unreadable")
    table = (snapshot or proc.snapshot)()
    current = lease.latest(lease.events(root))
    claims = []
    known = set()
    for path in sorted(directory.iterdir()):
        row, request = _parse(path, digest)
        ident = row["lease_id"]
        if ident in known or ident == new_ident:
            raise GuardExceeded("parallel_duplicate_lease")
        known.add(ident)
        # A claim is never inferred dead from PID alone. A dead controller
        # leaves its claim in place until an exact recovery transaction.
        owner, lease_owner = claim_identity(row)
        if heartbeat.identity(owner["pid"], table) != owner:
            raise GuardExceeded("parallel_peer_identity_lost")
        event = current.get(ident)
        if event is not None and event.get("state") not in lease.CLOSED:
            if (lease._owner_of(event) != lease_owner
                    or event.get("mode") != "pilot"):
                raise GuardExceeded("parallel_peer_identity_lost")
            beat = watchdog.read_heartbeat(
                heartbeat.path(root, ident), worker=ident)
            if (beat.get("pid") != owner["pid"]
                    or beat.get("fingerprint") != tuple(owner["fingerprint"])
                    or beat.get("cmdline_sha") != owner["cmdline_sha"]
                    or (event.get("cid") is not None
                        and beat.get("cid") not in (None, event["cid"]))):
                raise GuardExceeded("parallel_peer_identity_lost")
        claims.append(request)
    # Unknown old-style or orphan leases can never be ignored simply
    # because the shared lock was obtainable.
    if any(ident not in known and event.get("state") not in lease.CLOSED
           for ident, event in current.items()):
        raise GuardExceeded("parallel_unknown_active_lease")
    return claims


class Slot:
    """One exact arm's reservation, held until its exact lease closes.

    The caller MUST publish its controller heartbeat before acquisition,
    then acquire/bind the SAME lease and spawn with request.profile. A slot
    is not an alternative watchdog or permission to start an unguarded job.
    """

    def __init__(self, root, request, ident, owner, *, readiness, snapshot=None,
                 spawn_permit=False, p1_stop_token=None):
        self.root = Path(root)
        self.request, self.ident, self.owner = request, ident, owner
        if not callable(readiness) or not isinstance(request, Request):
            raise ValueError("explicit guarded readiness and request required")
        if not isinstance(ident, str) or not ident or not isinstance(owner, str) or not owner:
            raise ValueError("exact lease identity required")
        self.readiness, self.snapshot = readiness, snapshot or proc.snapshot
        self.target = _path(root, request.key)
        self.token = secrets.token_hex(16)
        self.record = None
        self.barrier = None
        self.claim_guard = None
        self.claim_fd = None
        self.pid_ns = None
        self.capability = None
        if type(spawn_permit) is not bool:
            raise ValueError("explicit spawn permit protocol required")
        self.spawn_permit = spawn_permit
        if p1_stop_token is not None and not spawn_permit:
            raise ValueError("P1 reservation requires spawn permit protocol")
        self.p1_stop_token = p1_stop_token

    def __enter__(self):
        self.barrier = locked(self.root / ".global-worker.lock",
                              shared=True, blocking=False)
        self.barrier.__enter__()
        try:
            with locked(self.root / ".resource-pool.lock"):
                if (boundary_present(self.root / "STOP")
                        or boundary_present(self.root / "P1_BOUNDARY_CLAIM")):
                    raise GuardExceeded("global_stop")
                # Exact independent-watchdog readiness supplied by the
                # production guard, not a heuristic process-count check.
                ready = self.readiness()
                if not isinstance(ready, dict) or ready.get("ready") is not True or ready.get("identity_bound") is not True:
                    raise GuardExceeded("watchdog_unavailable")
                if self.spawn_permit:
                    # Refuse an old or foreign observer BEFORE publishing a
                    # claim: the capability must name the same live ALIVE
                    # process in this exact PID namespace and source/store.
                    self.pid_ns = ready.get("pid_ns")
                    self.capability = parallel_spawn_permit.require_live_capability(
                        self.root, snapshot=self.snapshot,
                        controller_pid_ns=self.pid_ns)
                budget, digest = read_budget(self.root)
                peers = active_claims(self.root, digest, snapshot=self.snapshot,
                                      new_ident=self.ident)
                if self.ident in lease.latest(lease.events(self.root)):
                    raise GuardExceeded("parallel_duplicate_lease")
                if budget.decide(peers, [self.request]) != [self.request]:
                    raise GuardExceeded("parallel_capacity_unavailable")
                controller = heartbeat.identity(os.getpid(), self.snapshot())
                self.record = {"schema": SCHEMA, "budget_sha256": digest,
                               "request": asdict(self.request), "token": self.token,
                               "lease_id": self.ident, "lease_owner": self.owner,
                               "controller": controller}
                if self.spawn_permit:
                    self.record["spawn_permit"] = parallel_spawn_permit.prepare(
                        self.root, self.ident, self.token, p1_stop_token=self.p1_stop_token)
                    from . import parallel_p1_reservation
                    parallel_p1_reservation.paths(self.root, self.record)
                try:
                    _create(self.target, self.record)
                    if self.spawn_permit:
                        guard = claim_lock(self.target)
                        self.claim_fd = guard.__enter__()
                        self.claim_guard = guard
                except BaseException:
                    # A claim that became durable but never reached a usable
                    # lock has no lease identity, so no retirement transaction
                    # can ever name it. Withdraw exactly our own record while
                    # the pool lock still serializes the roster.
                    self._discard_claim()
                    raise
            return self
        except BaseException:
            if self.claim_guard is not None:
                self.claim_guard.__exit__(None, None, None)
                self.claim_guard = None
                self.claim_fd = None
            self.barrier.__exit__(None, None, None)
            raise

    def _discard_claim(self):
        """Withdraw the exact claim this admission published, if still ours.

        Called under the pool lock after a failure between claim publication
        and a usable claim lock. The entry is compared through the opened
        descriptor with the path's exact inode and with the canonical bytes of
        this admission's record; a different or damaged entry is never removed.
        A byte-identical replacement is indistinguishable from our record and
        is removed as the same claim. Best effort: the admission failure is
        what the caller must see.
        """
        try:
            fd = os.open(self.target, os.O_RDONLY | os.O_NOFOLLOW |
                         getattr(os, "O_NONBLOCK", 0))
        except OSError:
            return
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_size > CLAIM_LIMIT:
                return
            raw = os.pread(fd, CLAIM_LIMIT + 1, 0)
            try:
                named = self.target.lstat()
            except OSError:
                return
            if (not stat.S_ISREG(named.st_mode) or len(raw) != info.st_size
                    or (named.st_dev, named.st_ino, named.st_size)
                    != (info.st_dev, info.st_ino, info.st_size)
                    or raw != canonical(self.record)):
                return
        finally:
            os.close(fd)
        try:
            self.target.unlink()
            _sync(self.target.parent)
        except OSError:
            pass

    def authorize_spawn(self):
        """The opted-in caller must cross this durable boundary before spawn."""
        if not self.spawn_permit or self.record is None or self.claim_guard is None:
            raise GuardExceeded("parallel_spawn_authority_unavailable")
        with locked(self.root / ".resource-pool.lock"):
            require_claim_inode(self.target, self.claim_fd)
            if self.target.is_symlink() or not self.target.is_file():
                raise GuardExceeded("parallel_claim_identity_lost")
            raw = self.target.read_bytes()
            if json.loads(raw) != self.record or heartbeat.identity(
                    os.getpid(), self.snapshot()) != self.record["controller"]:
                raise GuardExceeded("parallel_claim_identity_lost")
            # Recheck immediately before durable authority: a capability may
            # have been replaced or withdrawn since admission. It must be the
            # exact same observer that admitted this claim, not merely another
            # currently valid one.
            if parallel_spawn_permit.require_live_capability(
                    self.root, snapshot=self.snapshot,
                    controller_pid_ns=self.pid_ns) != self.capability:
                raise GuardExceeded("parallel_spawn_authority_unavailable")
            marker = parallel_spawn_permit.authorize(
                self.root, self.record, hashlib.sha256(raw).hexdigest())
            # An authority record may survive a failed recheck, which is
            # intentionally fail-closed. The caller must not invoke spawn.
            require_claim_inode(self.target, self.claim_fd)
            return marker

    def __exit__(self, *_exc):
        try:
            with locked(self.root / ".resource-pool.lock"):
                if self.spawn_permit:
                    require_claim_inode(self.target, self.claim_fd)
                if self.target.is_symlink() or json.loads(self.target.read_bytes()) != self.record:
                    raise GuardExceeded("parallel_claim_identity_lost")
                event = lease.latest(lease.events(self.root)).get(self.ident)
                if self.spawn_permit and event is None:
                    permit, history = parallel_spawn_permit.check(self.root, self.record)
                    if history or not parallel_spawn_permit.absent(permit):
                        # An authorized spawn with lost lease evidence is not
                        # a never-acquired claim, even at ordinary context exit.
                        return False
                if event is not None:
                    if (event.get("state") not in lease.CLOSED
                            or lease._owner_of(event) != self.owner):
                        # Keep durable capacity reserved on ambiguous teardown.
                        return False
                # A lease which was never acquired cannot have spawned under
                # the required guard contract. Otherwise only exact closure
                # permits retirement of its own resource claim.
                if self.spawn_permit:
                    require_claim_inode(self.target, self.claim_fd)
                if self.p1_stop_token is not None and event is None:
                    # A never-acquired claim has no lease identity, so the
                    # ordinary stale-stop sweep could never retire its
                    # sentinel. The exact arm lock is still held here and
                    # spawn authority was just proven absent. Archive the
                    # sentinel BEFORE dropping the claim: if that fails, the
                    # kept claim lets a later exact sweep retry instead of
                    # orphaning the sentinel.
                    from . import parallel_p1_reservation
                    if not parallel_p1_reservation.retire_unbound_stop_or_keep(
                            self.root, self.record):
                        logging.warning(
                            "parallel pre-spawn STOP retirement deferred; "
                            "claim kept for exact retry")
                        return False
                self.target.unlink()
                _sync(self.target.parent)
        finally:
            if self.claim_guard is not None:
                self.claim_guard.__exit__(None, None, None)
                self.claim_guard = None
                self.claim_fd = None
            self.barrier.__exit__(None, None, None)
        return False
