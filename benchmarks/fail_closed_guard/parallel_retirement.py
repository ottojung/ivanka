"""Archive a legacy claim whose lease was released before any CID bind.

A never-bound release has no CID for exact recovery to inspect and no live
owner, so it can neither be recovered by the bound-CID transaction nor keep
blocking admission forever. This transaction acts only on the complete,
owner-authorized release record plus fresh independent absence: dead
controller identity, absent cidfile, no process reference to the claim
identity, no live arm for its owner, an unchanged pinned store namespace and
no container in the shared pinned store attributable to the lease (see
``foreign_inventory``). It archives the claim bytes and every
observation; it appends no lease event and touches no container. The only
STOP it moves is the dead arm's own ``STOP.<token>`` sentinel, archived with
the claim after the same proof (see ``stop_scan``).

Historical CID absence alone is not spawn proof, so the release proof is
required as the owner's recorded observation and the archive keeps the
residual uncertainty explicit. Any drift leaves the claim in place.
"""
import hashlib
import json
import math
import os
import re
import secrets
import stat
import time
from pathlib import Path

from . import binding, heartbeat, lease, proc, resource_pool, store, teardown
from .errors import GuardExceeded
from .parallel_recovery import SHA, dead_task, digest, pid_absent, require

SCHEMA = "ivanka.parallel.released-claim-retirement.v1"
TOKEN = re.compile(r"[0-9a-f]{16,64}\Z")
STOP_TOKEN = re.compile(r"[0-9a-f]{24}\Z")
# A live arm sentinel is STOP.<hex token>. Archived evidence keeps a renamed
# suffix (STOP.retired-...bak, STOP.resolved-..., STOP.bak.<pid>) and is never
# an armed request, so it must not pin the pool.
ARM_STOP = re.compile(r"[0-9a-f]+\Z")


def own_stop(root, ident):
    """The arm-scoped ``STOP.<token>`` the P1 harness arms for ``p1-<owner>-<token>``."""
    token = str(ident).rsplit("-", 1)[-1]
    return Path(root) / ("STOP." + token) if STOP_TOKEN.fullmatch(token) else None


def stop_scan(root, ident, owner):
    """Refuse every STOP armed for owner except this lease's own arm sentinel.

    The P1 harness arms ``STOP.<token>`` for exactly its lease before spawn and
    retires it only after its own teardown. An arm that died, or aborted at
    startup with a proven teardown, before that retirement leaves the sentinel
    behind. That exact sentinel is evidence of the dead arm, not a stop request
    for a live one, and refusing on it deadlocks the pool: retirement refused
    the armed STOP, stale-STOP retirement refused the still-present claim, and
    the watchdog failed closed on the lease's stale heartbeat (Dec 12 2026).
    Any other sentinel naming the owner, any unreadable or non-regular
    sentinel, and a second match still refuse. Only a hexadecimal token
    suffix is an armed sentinel: archived evidence keeps a renamed suffix
    (``STOP.retired-...bak``, ``STOP.resolved-...``, ``STOP.bak.<pid>``)
    and names historical work, not a live request, so it must not pin the
    pool forever. Returns (path, bytes) of the own sentinel or None, so the
    caller can verify and archive the same bytes.
    """
    own = own_stop(root, ident)
    found = None
    for sentinel in Path(root).glob("STOP.*"):
        if not ARM_STOP.fullmatch(sentinel.name[len("STOP."):]):
            continue
        # A sentinel that is not a readable regular file cannot prove
        # which owner it protects; a symlink may name the owner through
        # its target. Open without following links so the check and the
        # bytes come from the same object.
        try:
            fd = os.open(sentinel, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        except OSError as exc:
            raise GuardExceeded("parallel_retirement_stop_unreadable") from exc
        try:
            with os.fdopen(fd, "rb") as stream:
                fd = -1
                require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode),
                        "parallel_retirement_stop_unreadable")
                raw = stream.read()
                armed = raw.decode().strip()
        except (OSError, UnicodeDecodeError) as exc:
            raise GuardExceeded("parallel_retirement_stop_unreadable") from exc
        finally:
            if fd >= 0:
                os.close(fd)
        if armed != str(owner):
            continue
        require(own is not None and sentinel == own and found is None,
                "parallel_retirement_stop_armed")
        found = (sentinel, raw)
    return found


def stop_unchanged(found):
    """The own sentinel is still the same regular file with the same bytes."""
    if found is None:
        return True
    path, raw = found
    try:
        return (path.is_file() and not path.is_symlink()
                and path.read_bytes() == raw)
    except OSError:
        return False


def stop_record(found):
    if found is None:
        return None
    path, raw = found
    return {"path": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
            "size": len(raw), "disposition": "archive_with_claim"}


def history(events, ident):
    """Every journal event of one lease, in append order."""
    return [event for event in events if event.get("lease") == str(ident)]


def require_release(events, latest, ident, row):
    """Require a never-bound lease closed by its owner's recorded release."""
    active = [event for event in events if event.get("state") == "active"]
    require(bool(active) and all(
        event.get("mode") == "pilot" and event.get("cid") is None
        for event in active), "parallel_retirement_bound_or_invalid_lease")
    final = latest.get(str(ident))
    require(final is not None
            and (final.get("state") == "released"
                 or (final.get("state") == "reconciled"
                     and final.get("reason") == DEAD_REASON))
            and lease._owner_of(final) == row["lease_owner"]
            and final.get("cid") is None,
            "parallel_retirement_lease_not_released")
    proof = final.get("proof")
    require(recorded_absence(proof), "parallel_retirement_release_proof_missing")
    return active, final


def recorded_absence(proof):
    """A closing record that observed no spawn, in any accepted shape.

    Retirement never relies on this alone: it repeats its own fresh absence
    proof. These are the owner's or a recovery's recorded observations.
    """
    if not isinstance(proof, dict):
        return False
    checked = proof.get("checked")
    if isinstance(checked, dict):
        return (checked.get("cidfile_exists") is False
                and checked.get("ps_lease_match") is False
                and checked.get("podman_graphroot_match") is False
                and checked.get("cid") is None and checked.get("pid") is None)
    if proof.get("method") == "pre_spawn_abort":
        # The launcher's own release after a failed permit or spawn call.
        return (isinstance(proof.get("reason"), str) and proof["reason"]
                and proof.get("stopped") is True
                and proof.get("kernel_enforcement") is False)
    if proof.get("schema") == "ivanka.unbound-pilot-no-container-proof.v1":
        # A recorded operator release under the exclusive worker lock.
        return (proof.get("cidfile_absent") is True
                and proof.get("process_refs") == []
                and proof.get("container_inventory_regular") == []
                and proof.get("active_cid") is None
                and proof.get("active_pid") is None)
    if proof.get("method") == DEAD_METHOD:
        listed = proof.get("container_inventory")
        foreign = proof.get("foreign_containers")
        return (proof.get("controller_absent") is True
                and proof.get("cidfile_absent") is True
                and proof.get("process_references") == []
                and (listed == []
                     or (isinstance(listed, list)
                         and proof.get("attributable_containers") == []
                         and isinstance(foreign, list)
                         and sorted(row.get("id") for row in foreign
                                    if isinstance(row, dict)) == sorted(listed)))
                and proof.get("cid") is None)
    return False


DEAD_METHOD = "dead_controller_unbound_absent"
DEAD_REASON = "pre_spawn_controller_dead"


def aborted_cids(events, ident):
    """The CIDs a startup abort of this lease tore down with an exact proof.

    The launcher journals a post-spawn failure as ``startup_abort`` under
    ``lease_id``. When that abort removed its exact CID with a fresh-absence
    proof, the container is gone by the abort's own evidence, but the lease
    stays active (the launcher never releases on a failed start). Returns the
    proven CIDs, or None when any event of the lease carries a CID that is not
    such a proven abort: a bound lease or an unproven teardown may still own a
    container, and only exact-CID recovery may touch that.
    """
    found = []
    for event in events:
        if str(ident) not in (event.get("lease"), event.get("lease_id")):
            continue
        cid = event.get("cid")
        if cid is None:
            continue
        if not (event.get("event") == "startup_abort"
                and event.get("lease_id") == str(ident) and event.get("lease") is None
                and isinstance(cid, str) and binding.CID.fullmatch(cid)
                and event.get("teardown_result") == "proven"
                and teardown.valid_proof(event.get("teardown"), cid)):
            return None
        found.append(cid)
    return found


def require_aborted_absent(pinned, events, ident, inspect, owner, recorded_cidfiles):
    """Each proven-aborted CID of this lease is absent now, by exact inspect.

    The abort must name this claim's owner, and any cidfile it names must be
    one the lease recorded, so the process and inventory checks above cover
    the same spawn identity."""
    cids = aborted_cids(events, ident)
    require(cids is not None, "parallel_retirement_bound_cid")
    allowed = {str(path) for path in recorded_cidfiles}
    for event in events:
        if event.get("event") == "startup_abort" and event.get("lease_id") == str(ident) \
                and event.get("cid") is not None:
            require(event.get("owner") == owner
                    and (event.get("cidfile") is None or event.get("cidfile") in allowed),
                    "parallel_retirement_abort_identity")
    for cid in cids:
        require(_observed(lambda cid=cid: inspect(pinned, cid),
                          "parallel_retirement_scan_unavailable") is False,
                "parallel_retirement_container_present")
    return cids


def cidfiles(events):
    """Absolute cidfile paths recorded anywhere in the lease history."""
    paths = []
    for event in events:
        value = event.get("cidfile")
        if value is not None:
            path = Path(value)
            require(path.is_absolute(),
                    "parallel_retirement_cidfile_ambiguous")
            paths.append(path)
    return paths


def _caller_ancestry(root="/proc"):
    """The caller and its parents, which may legitimately name the claim."""
    pids, pid = set(), os.getpid()
    while pid and pid not in pids:
        pids.add(pid)
        try:
            fields = ((Path(root) / str(pid) / "stat").read_text()
                      .rsplit(")", 1)[1].split())
            pid = int(fields[1])
        except (OSError, ValueError, IndexError):
            break
    return pids


def _zombie(entry):
    """True only when a fresh stat read shows a zombie (Z) or dead (X) task.

    A zombie has already released its memory and every open file, so the
    kernel refuses its fd roster (EACCES) although it can reference nothing.
    Unrelated agents on a shared host routinely leave such unreaped children;
    an unreadable roster of any other task still fails closed.
    """
    try:
        state = (entry / "stat").read_text().rsplit(")", 1)[1].split()[0]
    except (OSError, ValueError, IndexError):
        return False
    return state in ("Z", "X")


# /proc/<pid>/uid_map of a task in the initial user namespace, as a task in a
# child user namespace reads it (the whole range, unmapped here).
INITIAL_USERNS_FROM_CHILD = ("0", "4294967295", "4294967295")
INITIAL_USERNS = ("0", "0", "4294967295")


def _uid_map(path):
    try:
        return tuple(Path(path).read_text().split())
    except (OSError, UnicodeDecodeError):
        return None


def _in_parent_user_namespace(entry, own):
    """True only when the scanner runs in a child user namespace and this task
    is in the initial one.

    Inside the storage runner (``podman unshare``) the kernel refuses the fd
    roster of every host task (a ptrace check across user namespaces), though
    the same tasks are readable from the host; observed 2026-12-24 on
    marceline-dev, where 222 host tasks made every retirement scan fail. Every
    arm the runner launches (its controller, podman, conmon, the container)
    lives in the runner's own namespace, where the roster stays readable and
    is still scanned. A host task is still matched by its command line, which
    stays readable. Anything else that refuses its roster still fails closed.
    """
    if own is None or own == INITIAL_USERNS or len(own) % 3:
        return False
    return _uid_map(entry / "uid_map") == INITIAL_USERNS_FROM_CHILD


def process_references(needles, root="/proc", exclude=None):
    """PIDs whose command line or open file names one of the identities.

    The invoking operator's own ancestry is excluded because its command line
    may name the claim it is inspecting. Any other process is a reference. A
    process that cannot be inspected is not assumed innocent: the scan fails
    closed instead of returning a partial result.
    """
    ignored = _caller_ancestry(root) if exclude is None else set(exclude)
    own = _uid_map(Path(root) / "self" / "uid_map")
    found = set()
    for entry in Path(root).iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid in ignored:
            continue
        try:
            command = (entry / "cmdline").read_bytes()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise GuardExceeded("parallel_retirement_scan_unavailable") from exc
        if any(value.encode() in command for value in needles):
            found.add(pid)
        try:
            descriptors = list((entry / "fd").iterdir())
        except FileNotFoundError:
            # The entry can vanish between the cmdline read and this scan; a
            # still-present process with no readable fd roster is an error.
            if entry.exists() and not _zombie(entry):
                raise GuardExceeded("parallel_retirement_scan_unavailable")
            continue
        except OSError as exc:
            if _zombie(entry) or _in_parent_user_namespace(entry, own):
                continue
            raise GuardExceeded("parallel_retirement_scan_unavailable") from exc
        for descriptor in descriptors:
            try:
                target = os.readlink(descriptor)
            except FileNotFoundError:
                continue
            except OSError as exc:
                if _in_parent_user_namespace(entry, own):
                    break
                raise GuardExceeded("parallel_retirement_scan_unavailable") from exc
            if any(value in target for value in needles):
                found.add(pid)
    return sorted(found)


def inventory(env):
    """Every container ID visible in the pinned store, never a partial list."""
    out = binding.command(["podman", "ps", "-a", "--no-trunc",
                           "--format", "{{.ID}}"], env)
    return [line for line in out.splitlines() if line.strip()]


INSPECT = ("{{json .ID}}\t{{json .HostConfig.ContainerIDFile}}\t"
           "{{json .Name}}\t{{json .Config.CreateCommand}}")


def describe_containers(env, ids):
    """Exact spawn identity of each listed container, or an error.

    The guarded P1 harness journals a unique cidfile before any spawn and
    passes it as ``--cidfile``; Podman keeps it as ``ContainerIDFile``.
    """
    rows = []
    for cid in ids:
        out = binding.command(["podman", "inspect", "--type", "container",
                               "--format", INSPECT, cid], env)
        fields = out.split("\t")
        require(len(fields) == 4, "parallel_retirement_inventory_unavailable")
        try:
            full, cidfile, name, argv = (json.loads(field) for field in fields)
        except ValueError as exc:
            raise GuardExceeded(
                "parallel_retirement_inventory_unavailable") from exc
        require(full == cid and isinstance(cidfile, str)
                and isinstance(name, str) and isinstance(argv, list)
                and all(isinstance(arg, str) for arg in argv),
                "parallel_retirement_inventory_unavailable")
        rows.append({"id": full, "cidfile": cidfile, "name": name,
                     "argv": argv})
    return rows


def foreign_inventory(pinned, needles, recorded_cidfiles, list_containers,
                      describe):
    """Prove no container in the pinned store can belong to this lease.

    The pinned store is shared: other projects' workers, and unleased operator
    runs, keep containers in it for tens of minutes at a time. Requiring it to
    be empty let one dead arm's stale heartbeat withdraw the watchdog for
    every worker indefinitely (Dec 12 2026). A container is attributable when
    its cidfile is one this lease journaled, or its name or create command
    names the lease, owner, token, claim or a recorded cidfile. Any
    attributable container, or any container that cannot be fully inspected,
    refuses. Returns (ids, foreign rows) for the record.
    """
    ids = _observed(lambda: list_containers(pinned),
                    "parallel_retirement_inventory_unavailable")
    require(isinstance(ids, list), "parallel_retirement_inventory_unavailable")
    if not ids:
        return [], []
    rows = _observed(lambda: describe(pinned, ids),
                     "parallel_retirement_inventory_unavailable")
    require(isinstance(rows, list)
            and sorted(row.get("id") for row in rows) == sorted(ids),
            "parallel_retirement_inventory_unavailable")
    recorded = {str(path) for path in recorded_cidfiles}
    for row in rows:
        text = "\0".join([row["cidfile"], row["name"], *row["argv"]])
        require(row["cidfile"] not in recorded
                and not any(value in text for value in needles),
                "parallel_retirement_container_present")
    return list(ids), [{"id": row["id"], "cidfile": row["cidfile"],
                        "name": row["name"]} for row in rows]


def _observed(call, reason):
    try:
        return call()
    except GuardExceeded:
        raise
    except Exception as exc:
        raise GuardExceeded(reason) from exc


def retire_released(root, *, ident, claim_sha, storage_sha, graphroot,
                    env=None, snapshot=proc.snapshot, probe=pid_absent,
                    namespace=store.verify_namespace, list_containers=inventory,
                    describe=describe_containers,
                    references=process_references, wall=time.time,
                    inspect=teardown._inspected):
    """Archive one released, never-bound claim after independent absence proof.

    No container mutation, no signal, no lease append and no scientific result
    mutation. The caller must still treat the retired request as unfinished.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir()
            and SHA.fullmatch(claim_sha) and SHA.fullmatch(storage_sha),
            "parallel_retirement_invalid_config")
    conf = root / "storage.conf"
    require(digest(conf) == storage_sha, "parallel_retirement_storage_drift")
    pinned = store.pin_env({key: value for key, value in
                            (env if env is not None else os.environ).items()
                            if not key.startswith("CONTAINERS_")},
                           storage_conf=conf)
    with resource_pool.locked(root / ".global-worker.lock", shared=True,
                              blocking=False), \
            resource_pool.locked(root / ".resource-pool.lock"):
        require(not (root / "STOP").exists()
                and not (root / "STOP").is_symlink()
                and not (root / "P1_BOUNDARY_CLAIM").exists()
                and not (root / "P1_BOUNDARY_CLAIM").is_symlink(),
                "parallel_retirement_global_stop")
        require(namespace(pinned, graphroot) == str(graphroot),
                "parallel_retirement_namespace_mismatch")
        _, budget_sha = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(),
                "parallel_retirement_unreadable")
        claims = [(path, resource_pool._parse(path, budget_sha)[0])
                  for path in sorted(directory.iterdir())]
        matches = [(path, row) for path, row in claims
                   if row["lease_id"] == ident]
        require(len(matches) == 1, "parallel_retirement_claim_ambiguous")
        path, row = matches[0]
        require(digest(path) == claim_sha, "parallel_retirement_claim_drift")
        require(isinstance(row.get("lease_owner"), str) and row["lease_owner"]
                and isinstance(row.get("token"), str)
                and TOKEN.fullmatch(row["token"]),
                "parallel_retirement_invalid_identity")
        require(len({claim["lease_id"] for _, claim in claims}) == len(claims),
                "parallel_retirement_duplicate_lease")
        require(sum(1 for _, claim in claims
                    if claim["lease_owner"] == row["lease_owner"]) == 1,
                "parallel_retirement_owner_ambiguous")
        owner = row["controller"]
        require(isinstance(owner.get("cmdline_sha"), str)
                and SHA.fullmatch(owner["cmdline_sha"]),
                "parallel_retirement_invalid_identity")
        events = lease.events(root)
        latest = lease.latest(events)
        mine = history(events, ident)
        active, release = require_release(mine, latest, ident, row)
        require(not any(
            event.get("state") not in lease.CLOSED
            and (event.get("lease") == ident
                 or lease._owner_of(event) == row["lease_owner"])
            for event in latest.values()), "parallel_retirement_arm_live")
        own = stop_scan(root, ident, row["lease_owner"])
        # Only this lease's own spawn identity can belong to the claim being
        # retired. The journal is shared by every arm: a still-present cidfile
        # of an unrelated historical or live lease must not pin this claim
        # forever (observed 2026-12-21: 17 unrelated cidfiles existed while a
        # dead never-bound lease could not be retired).
        recorded_cidfiles = cidfiles(mine)
        for cidfile in recorded_cidfiles:
            require(binding.cidfile_absent(cidfile),
                    "parallel_retirement_cidfile_present")
        beat_path = heartbeat.path(root, ident)
        beat, beat_sha = None, None
        if beat_path.exists() or beat_path.is_symlink():
            beat_sha = digest(beat_path)
            try:
                beat = json.loads(beat_path.read_bytes())
            except ValueError as exc:
                raise GuardExceeded(
                    "parallel_retirement_heartbeat_unreadable") from exc
            require(isinstance(beat, dict),
                    "parallel_retirement_heartbeat_mismatch")
            observed = beat.get("at_utc")
            require(isinstance(observed, (int, float))
                    and not isinstance(observed, bool),
                    "parallel_retirement_heartbeat_mismatch")
            age = wall() - observed
            require(beat.get("schema") == heartbeat.SCHEMA
                    and beat.get("lease") == ident
                    and beat.get("pid") == owner["pid"]
                    and beat.get("fingerprint") == owner["fingerprint"]
                    and beat.get("cmdline_sha") == owner["cmdline_sha"]
                    and beat.get("cid") is None
                    and math.isfinite(age) and age >= 30,
                    "parallel_retirement_heartbeat_mismatch")
        needles = sorted({str(ident), str(row["lease_owner"]),
                          str(row["token"]), path.name,
                          *[str(cidfile) for cidfile in recorded_cidfiles]})
        listed, foreign = foreign_inventory(pinned, needles, recorded_cidfiles,
                                            list_containers, describe)
        require(_observed(lambda: references(needles),
                          "parallel_retirement_scan_unavailable") == [],
                "parallel_retirement_process_reference")

        def prove_dead():
            dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)
            require_aborted_absent(pinned, events, ident, inspect,
                                   row["lease_owner"], recorded_cidfiles)

        prove_dead()
        require(namespace(pinned, graphroot) == str(graphroot)
                and digest(conf) == storage_sha and digest(path) == claim_sha
                and (beat is None or digest(beat_path) == beat_sha)
                and stop_unchanged(own),
                "parallel_retirement_identity_drift")
        prove_dead()
        archive_base = root / "state" / "parallel-claim-retirement"
        require(not (root / "state").is_symlink()
                and not archive_base.is_symlink(),
                "parallel_retirement_archive_invalid")
        archive_base.mkdir(mode=0o700, exist_ok=True)
        archive = archive_base / (claim_sha + "-" + secrets.token_hex(8))
        archive.mkdir(mode=0o700)
        record = {"schema": SCHEMA, "at_utc": wall(),
                  "claim_sha256": claim_sha, "claim": row,
                  "lease_history": mine,
                  "active_events": active, "release": release,
                  "release_proof": release.get("proof"),
                  "heartbeat": beat, "heartbeat_sha256": beat_sha,
                  "controller_absent": True, "cidfile_absent": True,
                  "process_references": [], "container_inventory": listed,
                  "attributable_containers": [],
                  "foreign_containers": foreign,
                  "storage_sha256": storage_sha,
                  "graphroot": str(graphroot),
                  "residual_risk": "historical_spawn_not_provable_from_journal",
                  "stop": stop_record(own)}
        resource_pool._create(archive / "retirement.json", record)
        os.rename(path, archive / path.name)
        if own is not None:
            # Same exact bytes as proven above; a drifted sentinel stays in
            # place for the stale-STOP retirement (its lease is now closed
            # and its claim archived, so that proof can run).
            require(stop_unchanged(own), "parallel_retirement_stop_drift")
            os.rename(own[0], archive / own[0].name)
            resource_pool._sync(root)
        resource_pool._sync(archive)
        resource_pool._sync(directory)
        resource_pool._sync(archive_base)
        return archive


def close_dead_unbound(root, *, ident, claim_sha, storage_sha, graphroot,
                       env=None, snapshot=proc.snapshot, probe=pid_absent,
                       namespace=store.verify_namespace, list_containers=inventory,
                    describe=describe_containers,
                       references=process_references, wall=time.time,
                       inspect=teardown._inspected):
    """Close one active, never-bound pilot lease whose controller is dead.

    A controller can die (or fail an ENOSPC journal append) after durable
    acquisition and spawn permission but before any container exists. Its
    CID-null lease then stays active forever: the watchdog fails closed on the
    stale heartbeat and every later slot admission in the shared pool refuses
    the dead claim. This transaction closes only that exact lease, after the
    same fresh absence proof as retirement: dead controller identity, stale
    unbound heartbeat, every recorded cidfile absent, no process naming the
    claim, no armed STOP for its owner, an unchanged pinned namespace and no
    container attributable to the lease. It appends one reconciled close and
    touches no container, signal or scientific result. Retirement then runs
    separately.
    """
    root = Path(root)
    require(root.is_absolute() and root.resolve() == root and root.is_dir()
            and SHA.fullmatch(claim_sha) and SHA.fullmatch(storage_sha),
            "parallel_retirement_invalid_config")
    conf = root / "storage.conf"
    require(digest(conf) == storage_sha, "parallel_retirement_storage_drift")
    pinned = store.pin_env({key: value for key, value in
                            (env if env is not None else os.environ).items()
                            if not key.startswith("CONTAINERS_")},
                           storage_conf=conf)
    with resource_pool.locked(root / ".global-worker.lock", shared=True,
                              blocking=False), \
            resource_pool.locked(root / ".resource-pool.lock"):
        require(not (root / "STOP").exists()
                and not (root / "STOP").is_symlink()
                and not (root / "P1_BOUNDARY_CLAIM").exists()
                and not (root / "P1_BOUNDARY_CLAIM").is_symlink(),
                "parallel_retirement_global_stop")
        require(namespace(pinned, graphroot) == str(graphroot),
                "parallel_retirement_namespace_mismatch")
        _, budget_sha = resource_pool.read_budget(root)
        directory = resource_pool._directory(root)
        require(directory.is_dir() and not directory.is_symlink(),
                "parallel_retirement_unreadable")
        claims = [(path, resource_pool._parse(path, budget_sha)[0])
                  for path in sorted(directory.iterdir())]
        matches = [(path, row) for path, row in claims
                   if row["lease_id"] == ident]
        require(len(matches) == 1, "parallel_retirement_claim_ambiguous")
        path, row = matches[0]
        require(digest(path) == claim_sha, "parallel_retirement_claim_drift")
        require(isinstance(row.get("lease_owner"), str) and row["lease_owner"]
                and isinstance(row.get("token"), str)
                and TOKEN.fullmatch(row["token"]),
                "parallel_retirement_invalid_identity")
        owner = row["controller"]
        require(isinstance(owner.get("cmdline_sha"), str)
                and SHA.fullmatch(owner["cmdline_sha"]),
                "parallel_retirement_invalid_identity")
        events = lease.events(root)
        latest = lease.latest(events)
        mine = history(events, ident)
        current = latest.get(str(ident))
        require(current is not None and current.get("state") == "active"
                and current.get("mode") == "pilot"
                and current.get("cid") is None and current.get("pid") is None
                and lease._owner_of(current) == row["lease_owner"]
                and all(event.get("cid") is None for event in mine),
                "parallel_retirement_lease_not_unbound_active")
        require(not any(
            key != str(ident) and event.get("state") not in lease.CLOSED
            and lease._owner_of(event) == row["lease_owner"]
            for key, event in latest.items()), "parallel_retirement_arm_live")
        own = stop_scan(root, ident, row["lease_owner"])
        recorded_cidfiles = cidfiles(mine)
        require(bool(recorded_cidfiles), "parallel_retirement_cidfile_ambiguous")
        for cidfile in recorded_cidfiles:
            require(binding.cidfile_absent(cidfile),
                    "parallel_retirement_cidfile_present")
        beat_path = heartbeat.path(root, ident)
        beat_sha = digest(beat_path)
        try:
            beat = json.loads(beat_path.read_bytes())
        except ValueError as exc:
            raise GuardExceeded("parallel_retirement_heartbeat_unreadable") from exc
        require(isinstance(beat, dict), "parallel_retirement_heartbeat_mismatch")
        observed = beat.get("at_utc")
        require(isinstance(observed, (int, float))
                and not isinstance(observed, bool)
                and math.isfinite(wall() - observed) and wall() - observed >= 30
                and beat.get("schema") == heartbeat.SCHEMA
                and beat.get("lease") == ident
                and beat.get("pid") == owner["pid"]
                and beat.get("fingerprint") == owner["fingerprint"]
                and beat.get("cmdline_sha") == owner["cmdline_sha"]
                and beat.get("cid") is None,
                "parallel_retirement_heartbeat_mismatch")
        needles = sorted({str(ident), str(row["lease_owner"]),
                          str(row["token"]), path.name,
                          *[str(cidfile) for cidfile in recorded_cidfiles]})

        def prove():
            dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)
            # A startup abort that tore its exact CID down with a proof
            # leaves a CID in the journal: that exact container must be
            # absent now, by a fresh inspect, not only by the abort's word.
            require_aborted_absent(pinned, events, ident, inspect,
                                   row["lease_owner"], recorded_cidfiles)
            listed, foreign = foreign_inventory(
                pinned, needles, recorded_cidfiles, list_containers, describe)
            require(_observed(lambda: references(needles),
                              "parallel_retirement_scan_unavailable") == [],
                    "parallel_retirement_process_reference")
            for cidfile in recorded_cidfiles:
                require(binding.cidfile_absent(cidfile),
                        "parallel_retirement_cidfile_present")
            require(namespace(pinned, graphroot) == str(graphroot)
                    and digest(conf) == storage_sha and digest(path) == claim_sha
                    and digest(beat_path) == beat_sha and stop_unchanged(own)
                    and lease.latest(lease.events(root)).get(str(ident)) == current,
                    "parallel_retirement_identity_drift")
            return listed, foreign

        prove()
        listed, foreign = prove()
        now = wall()
        proof = {"method": DEAD_METHOD, "claim_sha256": claim_sha,
                 "controller_absent": True, "cidfile_absent": True,
                 "cidfiles": [str(cidfile) for cidfile in recorded_cidfiles],
                 "process_references": [], "container_inventory": listed,
                 "attributable_containers": [], "foreign_containers": foreign,
                 "heartbeat_sha256": beat_sha, "heartbeat_at_utc": observed,
                 "storage_sha256": storage_sha, "graphroot": str(graphroot),
                 "cid": None, "kernel_enforcement": False,
                 "residual_risk": "historical_spawn_not_provable_from_journal",
                 "stop": stop_record(own),
                 "startup_aborts": [event for event in events
                                    if event.get("event") == "startup_abort"
                                    and event.get("lease_id") == str(ident)],
                 "checked_at_utc": now}
        closed = {"schema": lease.SCHEMA, "lease": str(ident),
                  "owner": row["lease_owner"], "state": "reconciled",
                  "reason": DEAD_REASON, "cid": None, "proof": proof,
                  "at_utc": now}
        lease.append(root, closed)
        require(lease.latest(lease.events(root)).get(str(ident)) == closed,
                "parallel_retirement_close_not_proven")
        return closed


def retire_unbound(root, *, ident, claim_sha, storage_sha, graphroot, **kwargs):
    """Close a dead never-bound active lease if needed, then retire its claim."""
    current = lease.latest(lease.events(Path(root))).get(str(ident))
    if (isinstance(current, dict) and current.get("state") == "active"
            and current.get("cid") is None):
        close_dead_unbound(root, ident=ident, claim_sha=claim_sha,
                           storage_sha=storage_sha, graphroot=graphroot, **kwargs)
    return retire_released(root, ident=ident, claim_sha=claim_sha,
                           storage_sha=storage_sha, graphroot=graphroot, **kwargs)
