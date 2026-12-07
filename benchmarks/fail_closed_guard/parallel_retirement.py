"""Archive a legacy claim whose lease was released before any CID bind.

A never-bound release has no CID for exact recovery to inspect and no live
owner, so it can neither be recovered by the bound-CID transaction nor keep
blocking admission forever. This transaction acts only on the complete,
owner-authorized release record plus fresh independent absence: dead
controller identity, absent cidfile, no process reference to the claim
identity, no live arm for its owner, an unchanged pinned store namespace and
an empty container inventory. It archives the claim bytes and every
observation; it appends no lease event and touches no container or STOP.

Historical CID absence alone is not spawn proof, so the release proof is
required as the owner's recorded observation and the archive keeps the
residual uncertainty explicit. Any drift leaves the claim in place.
"""
import json
import math
import os
import re
import secrets
import stat
import time
from pathlib import Path

from . import binding, heartbeat, lease, proc, resource_pool, store
from .errors import GuardExceeded
from .parallel_recovery import SHA, dead_task, digest, pid_absent, require

SCHEMA = "ivanka.parallel.released-claim-retirement.v1"
TOKEN = re.compile(r"[0-9a-f]{16,64}\Z")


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
    require(final is not None and final.get("state") == "released"
            and lease._owner_of(final) == row["lease_owner"]
            and final.get("cid") is None,
            "parallel_retirement_lease_not_released")
    proof = final.get("proof")
    checked = proof.get("checked") if isinstance(proof, dict) else None
    require(isinstance(checked, dict)
            and checked.get("cidfile_exists") is False
            and checked.get("ps_lease_match") is False
            and checked.get("podman_graphroot_match") is False
            and checked.get("cid") is None and checked.get("pid") is None,
            "parallel_retirement_release_proof_missing")
    return active, final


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


def process_references(needles, root="/proc", exclude=None):
    """PIDs whose command line or open file names one of the identities.

    The invoking operator's own ancestry is excluded because its command line
    may name the claim it is inspecting. Any other process is a reference. A
    process that cannot be inspected is not assumed innocent: the scan fails
    closed instead of returning a partial result.
    """
    ignored = _caller_ancestry(root) if exclude is None else set(exclude)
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
            if entry.exists():
                raise GuardExceeded("parallel_retirement_scan_unavailable")
            continue
        except OSError as exc:
            raise GuardExceeded("parallel_retirement_scan_unavailable") from exc
        for descriptor in descriptors:
            try:
                target = os.readlink(descriptor)
            except FileNotFoundError:
                continue
            except OSError as exc:
                raise GuardExceeded("parallel_retirement_scan_unavailable") from exc
            if any(value in target for value in needles):
                found.add(pid)
    return sorted(found)


def inventory(env):
    """Every container ID visible in the pinned store, never a partial list."""
    out = binding.command(["podman", "ps", "-a", "--no-trunc",
                           "--format", "{{.ID}}"], env)
    return [line for line in out.splitlines() if line.strip()]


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
                    references=process_references, wall=time.time):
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
        for sentinel in root.glob("STOP.*"):
            # A sentinel that is not a readable regular file cannot prove
            # which owner it protects; a symlink may name the owner through
            # its target. Open without following links so the check and the
            # bytes come from the same object.
            try:
                fd = os.open(sentinel,
                             os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            except OSError as exc:
                raise GuardExceeded(
                    "parallel_retirement_stop_unreadable") from exc
            try:
                with os.fdopen(fd, "r") as stream:
                    fd = -1
                    require(stat.S_ISREG(os.fstat(stream.fileno()).st_mode),
                            "parallel_retirement_stop_unreadable")
                    armed = stream.read().strip()
            except (OSError, UnicodeDecodeError) as exc:
                raise GuardExceeded(
                    "parallel_retirement_stop_unreadable") from exc
            finally:
                if fd >= 0:
                    os.close(fd)
            require(armed != str(row["lease_owner"]),
                    "parallel_retirement_stop_armed")
        recorded_cidfiles = cidfiles(events)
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
        require(_observed(lambda: list_containers(pinned),
                          "parallel_retirement_inventory_unavailable") == [],
                "parallel_retirement_container_present")
        needles = sorted({str(ident), str(row["lease_owner"]),
                          str(row["token"]), path.name,
                          *[str(cidfile) for cidfile in recorded_cidfiles]})
        require(_observed(lambda: references(needles),
                          "parallel_retirement_scan_unavailable") == [],
                "parallel_retirement_process_reference")

        def prove_dead():
            dead_task(owner["pid"], owner["fingerprint"], snapshot(), probe)

        prove_dead()
        require(namespace(pinned, graphroot) == str(graphroot)
                and digest(conf) == storage_sha and digest(path) == claim_sha
                and (beat is None or digest(beat_path) == beat_sha),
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
                  "process_references": [], "container_inventory": [],
                  "storage_sha256": storage_sha,
                  "graphroot": str(graphroot),
                  "residual_risk": "historical_spawn_not_provable_from_journal"}
        resource_pool._create(archive / "retirement.json", record)
        os.rename(path, archive / path.name)
        resource_pool._sync(archive)
        resource_pool._sync(directory)
        resource_pool._sync(archive_base)
        return archive
