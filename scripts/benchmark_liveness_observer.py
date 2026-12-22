#!/usr/bin/env python3
"""Read-only operational progress observer; never qualifies data or controls workers."""
import argparse
from copy import deepcopy
import hashlib
import json
import math
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

TAIL_BYTES = 1024 * 1024
PX_STALE = 60 * 60
PUBLICATION_STALE = 45 * 60
METRICS_STALE = 15 * 60
COLLECTOR_STALE = 15 * 60
PUBLISHER_CYCLE_SCHEMA = "ivanka.publisher-cycle-status.v1"
# The PX supervisor's bounded cycle account. A cycle runs every few seconds,
# so a document older than a few minutes cannot explain the current backlog.
PX_SUPERVISOR_SCHEMA = "ivanka.px.supervisor-status.v1"
PX_SUPERVISOR_STALE = 15 * 60
PX_SUPERVISOR_STATUSES = ("advanced", "idle", "deferred", "stopped", "replan", "error")
PX_SUPERVISOR_MODES = ("parallel", "serial")
PX_SUPERVISOR_ROWS = 256
PX_SUPERVISOR_TEXT = 160
# One cycle document is a few kilobytes. Refuse a corrupt or unrelated file
# before parsing it, and allow only ordinary clock skew in its timestamp.
PX_SUPERVISOR_BYTES = 4 * 1024 * 1024
PX_SUPERVISOR_SKEW = 5 * 60
# The publisher keeps this bounded history itself; the observer re-bounds it
# so a corrupt or foreign document cannot grow the status without limit.
PUBLISHER_CYCLE_HISTORY = 20
CYCLE_OUTCOMES = ("success", "killed", "failure")
CYCLE_MARKER_CHARS = 200
# Keep enough completed-gap history to reconstruct a long unattended outage
# without letting the status document grow without bound.
GAP_HISTORY = 8
LIKELIHOOD_STATUSES = {
    "fixed": ("missing", "measured", "budget_exceeded", "no_reads"),
    "fitted": ("missing", "measured", "budget_exceeded", "matrix_exceeded",
               "uncertified", "no_reads"),
}
RECOVERY_COUNTS = ("cross_fitted_missing", "cross_fitted_not_applicable",
                   "recoverable_older_fit", "recoverable_older_crossfit",
                   "fit_completion_proofs", "crossfit_completion_proofs")


def prior_mapping(value):
    """Durable JSON state is usable only when it is an object."""
    return value if isinstance(value, dict) else {}


def prior_epoch(prior, now, name="last_change_epoch"):
    """A clock is usable only when it is an integer epoch."""
    value = prior.get(name)
    return value if type(value) is int else now


def prior_int(prior, name, default):
    value = prior.get(name)
    return value if type(value) is int else default


def prior_progress(prior, name):
    """Carry forward only object-valued family progress records."""
    return {family: state for family, state in prior_mapping(prior.get(name)).items()
            if isinstance(state, dict)}


def likelihood_counts(raw, sha):
    """Validate the publisher's coverage marker, not the underlying proofs."""
    report = json.loads(raw)
    if (not isinstance(report, dict) or report.get("snapshot_commit") != sha
            or report.get("denominator") != "source-bound prior read-metric stages"):
        raise ValueError("likelihood coverage identity mismatch")
    signed = report.get("signed")
    if not isinstance(signed, dict) or set(signed) != {"real", "synthetic"}:
        raise ValueError("invalid likelihood coverage cohorts")
    recovery_presence = set()
    for stages in signed.values():
        if not isinstance(stages, dict) or set(stages) != {"covered", "uncovered"}:
            raise ValueError("invalid likelihood coverage stages")
        for row in stages.values():
            if not isinstance(row, dict):
                raise TypeError("invalid likelihood coverage row")
            for name in ("eligible", "fixed_retry_proofs", "cross_fitted_measured"):
                if type(row.get(name)) is not int or row[name] < 0:
                    raise ValueError("invalid likelihood coverage count")
            for family, statuses in LIKELIHOOD_STATUSES.items():
                counts = row.get(family)
                if (not isinstance(counts, dict) or set(counts) != set(statuses)
                        or any(type(v) is not int or v < 0 for v in counts.values())
                        or sum(counts.values()) != row["eligible"]):
                    raise ValueError("invalid likelihood coverage partition")
            if (row["cross_fitted_measured"] > row["fitted"]["measured"]
                    or row["fixed_retry_proofs"] >
                    row["fixed"]["measured"] + row["fixed"]["budget_exceeded"]):
                raise ValueError("invalid likelihood coverage subset")
            present = set(RECOVERY_COUNTS) & row.keys()
            recovery_presence.add(bool(present))
            if present:
                if (present != set(RECOVERY_COUNTS)
                        or any(type(row[k]) is not int or row[k] < 0 for k in RECOVERY_COUNTS)):
                    raise ValueError("invalid likelihood recovery counts")
                measured = row["fitted"]["measured"]
                if (row["cross_fitted_measured"] + row["cross_fitted_missing"]
                        + row["cross_fitted_not_applicable"] != measured
                        or row["recoverable_older_fit"] > row["fitted"]["uncertified"]
                        or row["recoverable_older_crossfit"] > row["cross_fitted_missing"]
                        or row["crossfit_completion_proofs"] > row["cross_fitted_measured"]
                        or row["fit_completion_proofs"] + row["crossfit_completion_proofs"] > measured):
                    raise ValueError("invalid likelihood recovery partition")
    if len(recovery_presence) != 1:
        raise ValueError("partial likelihood recovery telemetry")
    return signed


def likelihood_progress(coverage, prior, now):
    """Independent family clocks; growing eligibility alone is not progress."""
    out = {}
    rows = [row for stages in coverage.values() for row in stages.values()]
    for family, statuses in LIKELIHOOD_STATUSES.items():
        counts = {status: sum(row[family][status] for row in rows)
                  for status in statuses}
        progress = {"measured": counts["measured"],
                    "resolved": sum(v for k, v in counts.items() if k != "missing")}
        secondary = ("retry_proofs" if family == "fixed" else "cross_fitted_measured")
        source = "fixed_retry_proofs" if family == "fixed" else "cross_fitted_measured"
        secondary_count = sum(row[source] for row in rows)
        old = prior_mapping(prior.get(family))
        water = {k: v for k, v in prior_mapping(old.get("high_water")).items()
                 if type(v) is int}
        advanced = any(v > water.get(k, -1) for k, v in progress.items())
        out[family] = {
            "counts": counts,
            **progress,
            "high_water": {k: max(v, water.get(k, 0)) for k, v in progress.items()},
            "last_change_epoch": now if advanced else prior_epoch(old, now),
            secondary: secondary_count,
            "secondary_high_water": max(secondary_count, prior_int(old, "secondary_high_water", 0)),
            "secondary_last_change_epoch": (
                now if secondary_count > prior_int(old, "secondary_high_water", -1)
                else prior_epoch(old, now, "secondary_last_change_epoch")),
        }
    if all(k in rows[0] for k in RECOVERY_COUNTS):
        out["fitted"]["recovery"] = {k: sum(row[k] for row in rows) for k in RECOVERY_COUNTS}
    return out


def support_counts(raw, sha):
    """Validate signed support telemetry partitions, not measurement proofs."""
    from benchmarks.assembler_bench.read_support_coverage import FAMILIES, STATUSES
    report = json.loads(raw)
    if (not isinstance(report, dict) or report.get("snapshot_commit") != sha
            or report.get("denominator") != "source-bound prior read-metric stages"):
        raise ValueError("support coverage identity mismatch")
    signed = report.get("signed")
    if not isinstance(signed, dict) or set(signed) != {"real", "synthetic"}:
        raise ValueError("invalid support coverage cohorts")
    for stages in signed.values():
        if not isinstance(stages, dict) or set(stages) != {"covered", "uncovered"}:
            raise ValueError("invalid support coverage stages")
        for row in stages.values():
            if (not isinstance(row, dict) or set(row) != {"eligible", *FAMILIES}
                    or type(row["eligible"]) is not int or row["eligible"] < 0):
                raise ValueError("invalid support coverage row")
            for name, module in FAMILIES.items():
                family = row[name]
                if not isinstance(family, dict) or set(family) != {"statuses", "defined"}:
                    raise ValueError("invalid support coverage family")
                counts, defined = family["statuses"], family["defined"]
                if (not isinstance(counts, dict) or set(counts) != set(STATUSES)
                        or any(type(v) is not int or v < 0 for v in counts.values())
                        or sum(counts.values()) != row["eligible"]):
                    raise ValueError("invalid support coverage partition")
                if (not isinstance(defined, dict) or set(defined) != set(module.evaluator.VALUES)
                        or any(type(v) is not int or not 0 <= v <= counts["measured"]
                               for v in defined.values())):
                    raise ValueError("invalid support defined-value counts")
    return signed


def support_progress(coverage, prior, now):
    """Independent high-water marks; eligibility growth cannot mask a stall."""
    from benchmarks.assembler_bench.read_support_coverage import FAMILIES, STATUSES
    rows = [row for stages in coverage.values() for row in stages.values()]
    out = {}
    for name, module in FAMILIES.items():
        counts = {s: sum(row[name]["statuses"][s] for row in rows) for s in STATUSES}
        defined = {k: sum(row[name]["defined"][k] for row in rows)
                   for k in module.evaluator.VALUES}
        progress = {"measured": counts["measured"],
                    "resolved": sum(v for k, v in counts.items() if k != "missing")}
        old = prior_mapping(prior.get(name))
        water = {k: v for k, v in prior_mapping(old.get("high_water")).items()
                 if type(v) is int}
        advanced = any(v > water.get(k, -1) for k, v in progress.items())
        out[name] = {"counts": counts, "defined": defined, **progress,
                     "high_water": {k: max(v, water.get(k, 0)) for k, v in progress.items()},
                     "last_change_epoch": now if advanced else prior_epoch(old, now)}
    return out


def backlog_attention_needed(metrics, errors=()):
    """Pure backlog visibility: queued/cached backlog or collection failure.

    Additive observability only; never changes stall warnings, recovery,
    qualification, or free-space behavior. Mirrors Rust
    `attention_needed(queued, cached, has_error)`.
    Fail-visible: unavailable metrics, unexpected input shapes, or any
    collection error request attention rather than reporting clear.
    """
    if not isinstance(metrics, dict):
        return True
    queued = metrics.get("queued", 0)
    cached = metrics.get("cached_awaiting_publication", 0)
    if type(queued) is not int or type(cached) is not int:
        return True
    return bool(queued > 0 or cached > 0 or errors)


def tail(path):
    with path.open("rb") as stream:
        stream.seek(0, 2)
        stream.seek(max(0, stream.tell() - TAIL_BYTES))
        return stream.read().decode("utf-8", errors="replace").splitlines()


def latest(lines, prefix):
    return next((line[len(prefix):].strip() for line in reversed(lines)
                 if line.startswith(prefix)), None)


def px_cohort_progress(document, prior, now):
    """Track ordinary PX terminal-index coverage separately by cohort.

    The index is a scheduling observation, not independent receipt
    verification or a signed publication. A changed digest may mean a retry;
    only a new high-water count advances the distinct-arm clock.
    Remap has its own receipt registry and is not counted here.
    """
    from benchmarks.assembler_bench import exploratory_policy, px_cohort_scheduler as sched

    if document.get("schema") != sched.INDEX_SCHEMA:
        return None  # older generic observer inputs have no canonical roster
    grouped = {cohort: {} for cohort in sched.COHORTS}
    for key, digest in document["entries"].items():
        match = (re.fullmatch(r"(.+)-(physical|synthetic)-PX-([RH])([0-9]{3})", key)
                 if isinstance(key, str) else None)
        if not match or not isinstance(digest, str) or not sched.SHA256.fullmatch(digest):
            raise ValueError("invalid canonical PX index entry")
        tool, cohort, prefix, number = match.groups()
        if (tool not in exploratory_policy.EXPERIMENTAL
                or prefix != ("R" if cohort == "physical" else "H")
                or not 1 <= int(number) <= sched.EXPECTED_COUNTS[cohort]):
            raise ValueError("PX index entry outside ordinary roster")
        grouped[cohort][key] = digest
    result = {}
    for cohort, entries in grouped.items():
        old = prior_mapping(prior.get(cohort))
        count = len(entries)
        expected = len(exploratory_policy.EXPERIMENTAL) * sched.EXPECTED_COUNTS[cohort]
        high = prior_int(old, "high_water", -1)
        if not -1 <= high <= expected:
            high = -1
        digest = hashlib.sha256(json.dumps(entries, sort_keys=True,
                                            separators=(",", ":")).encode()).hexdigest()
        result[cohort] = {
            "indexed_arms": count, "expected_arms": expected,
            "high_water": max(count, high),
            "index_sha256": digest,
            "last_new_arm_epoch": now if count > high else prior_epoch(
                old, now, "last_new_arm_epoch"),
            "last_receipt_change_epoch": now if digest != old.get("index_sha256")
            else prior_epoch(old, now, "last_receipt_change_epoch"),
        }
    return result


def px_supervisor_observation(path, now):
    """Validate the PX supervisor's bounded cycle account as durable input.

    The document explains why the receipt index may not move; it never proves
    an arm's terminal state. A malformed document is reported as unavailable
    rather than repaired or trusted, and every list is re-bounded here.
    """
    path = Path(path)
    if path.stat().st_size > PX_SUPERVISOR_BYTES:
        raise ValueError("PX supervisor status document is too large")
    document = json.loads(path.read_text())
    if (not isinstance(document, dict)
            or document.get("schema") != PX_SUPERVISOR_SCHEMA):
        raise ValueError("invalid PX supervisor status schema")
    if document.get("cycle_status") not in PX_SUPERVISOR_STATUSES:
        raise ValueError("invalid PX supervisor cycle status")
    if document.get("mode") not in PX_SUPERVISOR_MODES:
        raise ValueError("invalid PX supervisor mode")
    epoch, remaining = document.get("observed_epoch"), document.get("remaining")
    if (type(epoch) is not int or epoch < 0
            or type(remaining) is not int or remaining < 0):
        raise ValueError("invalid PX supervisor clock or remaining count")
    if epoch > now + PX_SUPERVISOR_SKEW:
        raise ValueError("PX supervisor clock is in the future")
    fields = {"deferred": ("arm", "reason"),
              "blocked": ("arm", "reason", "missing_attempt"),
              "safety_gates": ("gate", "state", "stop", "reason")}
    def rows(name):
        value = document.get(name)
        if not isinstance(value, list) or len(value) > PX_SUPERVISOR_ROWS:
            raise ValueError("invalid PX supervisor " + name)
        kept = []
        for row in value:
            if not isinstance(row, dict):
                raise ValueError("invalid PX supervisor " + name + " row")
            clean = {}
            for key in fields[name]:
                item = row.get(key)
                if isinstance(item, str):
                    clean[key] = item[:PX_SUPERVISOR_TEXT]
                elif key == "missing_attempt" and type(item) is int:
                    clean[key] = item
            if clean:
                kept.append(clean)
        return kept
    deferred, blocked = rows("deferred"), rows("blocked")
    gates = rows("safety_gates")
    return {
        "status": "observed", "observed_epoch": epoch,
        "age_seconds": max(0, now - epoch),
        "cycle_status": document["cycle_status"], "mode": document["mode"],
        "remaining": remaining, "deferred": deferred, "blocked": blocked,
        "safety_gates": gates,
        "deferred_reasons": sorted({row["reason"] for row in deferred
                                    if "reason" in row}),
        "blocked_reasons": sorted({row["reason"] for row in blocked
                                   if "reason" in row}),
        "safety_gate_reasons": sorted({row["reason"] for row in gates
                                       if "reason" in row}),
    }


def px_progress_classification(supervisor, px):
    """Explain an unchanged PX index from fresh supervisor status, or None.

    A safety-deferred retry, a blocked arm and an idle complete roster all
    leave the receipt index unchanged. The first two need attention, the
    third is healthy idleness, and an unexplained stall keeps its generic
    no-progress warning.
    """
    if not isinstance(supervisor, dict) or supervisor.get("status") != "observed":
        return None
    if supervisor.get("age_seconds", PX_SUPERVISOR_STALE) >= PX_SUPERVISOR_STALE:
        return None
    if supervisor.get("deferred") or supervisor.get("blocked"):
        return "px_safety_deferred_backlog"
    cohorts = prior_mapping(px.get("cohorts"))
    complete = bool(cohorts) and all(
        isinstance(state, dict)
        and type(state.get("indexed_arms")) is int
        and type(state.get("expected_arms")) is int
        and state["expected_arms"] > 0
        and state["indexed_arms"] >= state["expected_arms"]
        for state in cohorts.values())
    if supervisor.get("cycle_status") == "idle" and complete:
        return "px_complete_roster_idle"
    return None


def publication_observation(lines):
    """Pair markers in order; never attach old counts to a newer snapshot."""
    pending = None
    complete = None
    raw_report = None
    pending_likelihood = None
    complete_likelihood = None
    pending_support = None
    complete_support = None
    attach_report = False
    for line in lines:
        if line.startswith(("NEUTRAL_PUBLICATION_BEGIN ",
                            "NEUTRAL_PUBLICATION_RETRY rc=")):
            # Discard only the incomplete cycle's pending association.
            # A signed verification that already finished remains observable
            # even if subsequent housekeeping failed.
            pending = pending_likelihood = pending_support = None
            attach_report = False
        elif line.startswith("VERIFIED_BENCHMARK_DATA_BRANCH "):
            pending = line.split(" ", 1)[1].strip()
            pending_likelihood = None
            pending_support = None
            attach_report = False
        elif line.startswith("VERIFIED_LIKELIHOOD_COVERAGE ") and pending:
            # Duplicate markers are ambiguous, even if one is valid.
            pending_likelihood = (line.split(" ", 1)[1]
                                  if pending_likelihood is None else "")
        elif line.startswith("VERIFIED_READ_SUPPORT_COVERAGE ") and pending:
            pending_support = (line.split(" ", 1)[1] if pending_support is None else "")
        elif line.startswith("NEUTRAL_DATA_BRANCH_VERIFIED "):
            if pending and re.fullmatch(r"[0-9a-f]{40}", pending):
                complete = {
                    "reported_verified_sha": pending,
                    "reported_verified_utc": line.split(" ", 1)[1].strip(),
                }
                raw_report = None
                complete_likelihood = pending_likelihood
                complete_support = pending_support
                attach_report = True
            else:
                attach_report = False
            pending = None
        elif line.startswith("READ_METRICS_PUBLICATION_PROGRESS ") and attach_report:
            raw_report = line.split(" ", 1)[1]
    if not complete or not complete["reported_verified_utc"]:
        raise ValueError("publication marker unavailable")
    if complete_likelihood is not None:
        try:
            complete["reported_likelihood_coverage"] = likelihood_counts(
                complete_likelihood, complete["reported_verified_sha"])
        except (ValueError, TypeError, KeyError, AttributeError):
            complete["likelihood_coverage_invalid"] = True
    if complete_support is not None:
        try:
            complete["reported_support_coverage"] = support_counts(
                complete_support, complete["reported_verified_sha"])
        except (ValueError, TypeError, KeyError, AttributeError):
            complete["support_coverage_invalid"] = True
    if raw_report is not None:
        report = json.loads(raw_report)
        counts = {}
        for kind in ("archive", "px"):
            row = report[kind]
            names = ("successful", "covered_measured", "uncovered_measured", "unbound")
            if any(type(row.get(name)) is not int or row[name] < 0 for name in names):
                raise ValueError("invalid published metric counts")
            if any(row[name] > row["successful"] for name in names[1:]):
                raise ValueError("published metric counts exceed successful arms")
            counts[kind] = {name: row[name] for name in names}
        if any("defined_values" in report[k] for k in ("archive", "px")):
            from benchmarks.assembler_bench.metric_catalog_read import catalog
            for kind, row in counts.items():
                values = report[kind]["defined_values"]
                if set(values) != set(catalog()) or any(
                        type(v) is not int or not 0 <= v <= row[key.split("_",1)[0]+"_measured"]
                        for key, v in values.items()):
                    raise ValueError("invalid published defined-value counts")
                row["defined_values"] = values
        complete["reported_metric_coverage"] = counts
    return complete


def progress_gaps(prior, now, changed, threshold, before_key, before, after_key, after):
    """Completed progress gaps, bounded and recorded exactly once.

    The live stall warning disappears when progress resumes; this history
    keeps the outage reconstructible from the durable status document.
    Identities before/after name the observed progress, not an inferred cause.
    """
    old = prior.get("progress_gaps")
    gaps = [dict(row) for row in old if isinstance(row, dict)] if isinstance(old, list) else []
    gaps = gaps[-GAP_HISTORY:]
    since = prior.get("last_change_epoch")
    if changed and type(since) is int and now - since >= threshold:
        gaps.append({"started_epoch": since, "ended_epoch": now,
                     "seconds": now - since, before_key: before, after_key: after})
        gaps = gaps[-GAP_HISTORY:]
    return gaps


def storage_observation(path, prior, now):
    """Optional capacity telemetry, never an execution or admission predicate."""
    before = os.stat(path)
    fs = os.statvfs(path)
    after = os.stat(path)
    if before.st_dev != after.st_dev:
        raise ValueError("storage filesystem changed during observation")
    unit = fs.f_frsize
    if not (type(unit) is int and unit > 0
            and 0 <= fs.f_bavail <= fs.f_bfree <= fs.f_blocks):
        raise ValueError("invalid filesystem block counts")
    total = fs.f_blocks * unit
    available = fs.f_bavail * unit
    free = fs.f_bfree * unit
    out = {
        "status": "observed", "filesystem_device": before.st_dev,
        "observed_epoch": now, "fragment_bytes": unit,
        "total_bytes": total, "allocated_bytes": total-free,
        "free_bytes": free, "available_bytes": available,
        "free_not_available_bytes": free-available,
        "available_change_bytes": None, "elapsed_seconds": None,
    }
    if fs.f_files:
        if not 0 <= fs.f_favail <= fs.f_ffree <= fs.f_files:
            raise ValueError("invalid filesystem inode counts")
        out.update(total_inodes=fs.f_files, available_inodes=fs.f_favail,
                   free_inodes=fs.f_ffree)
    else:
        out.update(total_inodes=None, available_inodes=None, free_inodes=None)
    # Do not compare after a filesystem change, resize, unavailable
    # observation or nonmonotonic wall clock.
    if (isinstance(prior, dict) and prior.get("status")=="observed"
            and all(prior.get(k)==out[k] for k in
                    ("filesystem_device","fragment_bytes","total_bytes"))
            and type(prior.get("observed_epoch")) is int
            and prior["observed_epoch"] < now
            and type(prior.get("available_bytes")) is int
            and 0 <= prior["available_bytes"] <= total):
        out["available_change_bytes"] = available-prior["available_bytes"]
        out["elapsed_seconds"] = now-prior["observed_epoch"]
    return out


MEMORY_EVENTS = ("low", "high", "max", "oom", "oom_kill")


def mount_view_observation(path, pidfile, now, *, proc_root=Path("/proc")):
    """Compare an operator-selected path with a peer process's mount view.

    No namespace entry, mount modification, signals, or admission decisions.
    A missing or changing peer is an unavailable observation, not a mismatch.
    """
    path, pidfile, proc_root = Path(path), Path(pidfile), Path(proc_root)
    if not path.is_absolute() or path.resolve() != path:
        raise ValueError("mount view needs an absolute canonical path")

    def pid_record():
        def pin(st):
            return (st.st_dev, st.st_ino, st.st_ctime_ns, st.st_mtime_ns, st.st_size)

        fd = os.open(pidfile, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            before = os.fstat(stream.fileno())
            if not stat.S_ISREG(before.st_mode) or before.st_size > 32:
                raise ValueError("invalid peer PID file")
            raw = stream.read(33)
            after = os.fstat(stream.fileno())
        if pin(before) != pin(after) or pin(before) != pin(pidfile.lstat()):
            raise ValueError("peer PID file changed")
        if not re.fullmatch(rb"[1-9][0-9]{0,9}\n?", raw):
            raise ValueError("invalid peer PID")
        pid = int(raw)
        if pid <= 1:
            raise ValueError("invalid peer PID")
        return pid, pin(before)

    def identity(target):
        st = target.stat()
        return st.st_dev, st.st_ino

    record = pid_record()
    peer = proc_root / str(record[0])
    namespace = identity(peer / "ns/mnt")
    process = identity(peer)
    host = identity(path)
    other = identity(peer / "root" / path.relative_to("/"))
    if (record != pid_record() or process != identity(peer)
            or namespace != identity(peer / "ns/mnt") or host != identity(path)
            or other != identity(peer / "root" / path.relative_to("/"))):
        raise ValueError("peer mount view changed during observation")
    return {
        "status": "match" if host == other else "mismatch",
        "observed_epoch": now, "pid": record[0],
        "host_identity": list(host), "peer_identity": list(other),
        "peer_mount_namespace": list(namespace),
    }


def memory_observation(path, prior, now):
    """Read cgroup v2 memory counters; never control a workload."""
    before = path.stat()

    def counter(value):
        if not re.fullmatch(r"[0-9]+", value):
            raise ValueError("invalid memory counter")
        return int(value)

    current = counter((path / "memory.current").read_text().strip())
    limit = (path / "memory.max").read_text().strip()
    limit = None if limit == "max" else counter(limit)
    events = {}
    for line in (path / "memory.events").read_text().splitlines():
        key, value = line.split()
        if key in events:
            raise ValueError("duplicate memory event")
        events[key] = counter(value)
    if not set(MEMORY_EVENTS) <= events.keys():
        raise ValueError("incomplete memory event counters")
    after = path.stat()
    identity = (before.st_dev, before.st_ino)
    if identity != (after.st_dev, after.st_ino):
        raise ValueError("memory cgroup changed during observation")
    out = {"status": "observed", "observed_epoch": now,
           "device": identity[0], "inode": identity[1],
           "current_bytes": current, "limit_bytes": limit,
           "events": events, "event_deltas": None, "elapsed_seconds": None}
    old = prior_mapping(prior.get("events")) if isinstance(prior, dict) else {}
    if (isinstance(prior, dict) and prior.get("status") == "observed"
            and all(prior.get(k) == out[k] for k in ("device", "inode"))
            and type(prior.get("observed_epoch")) is int
            and prior["observed_epoch"] < now
            and all(type(old.get(k)) is int and 0 <= old[k] <= events[k]
                    for k in MEMORY_EVENTS)):
        out["event_deltas"] = {k: events[k] - old[k] for k in MEMORY_EVENTS}
        out["elapsed_seconds"] = now - prior["observed_epoch"]
    return out


def version_collection_observation(path, now, prior=None):
    """Observe the last completed collection cycle, not individual proof validity."""
    identity = path.parent.stat()
    with path.open("rb") as stream:
        doc = json.load(stream)
        updated = int(os.fstat(stream.fileno()).st_mtime)
    fields = ("requests", "verified", "error_total", "blocked")
    if (not isinstance(doc, dict)
            or doc.get("schema") != "ivanka.assembler-bench.version-collection-status.v1"
            or any(type(doc.get(key)) is not int or doc[key] < 0 for key in fields)
            or doc["requests"] != doc["verified"] + doc["error_total"]
            or doc["blocked"] > doc["error_total"]):
        raise ValueError("invalid version collection counts")
    # A fresh cycle timestamp alone is not progress. Previously ready
    # records with a revalidation error still exist; do not count them
    # as blocked, or interpret their presence as verified evidence.
    if not os.path.samestat(identity, path.parent.stat()):
        raise ValueError("collection registry changed during observation")
    registry_identity = [identity.st_dev, identity.st_ino]
    prior = prior_mapping(prior)
    if prior.get("registry_identity") != registry_identity:
        prior = {}
    ready = doc["requests"] - doc["blocked"]
    high = prior_int(prior, "ready_high_water", -1)
    if high < -1:
        high = -1
    epoch = (now if ready > high else
             prior_epoch(prior, now, "last_new_ready_epoch"))
    # A blocked request is a permanent-looking failure with no ready output.
    # The documented historical block keeps the ordinary warning permanently
    # present, so a new block is invisible without an independent high-water
    # mark. Establish the baseline silently on first observation (or after a
    # registry replacement) and alert only on growth.
    blocked_high = prior_int(prior, "blocked_high_water", doc["blocked"])
    if blocked_high < 0:
        # A corrupt durable prior must not fabricate growth on the next read.
        blocked_high = doc["blocked"]
    blocked_grew = doc["blocked"] > blocked_high
    blocked_epoch = (now if blocked_grew else
                     prior_epoch(prior, now, "last_blocked_growth_epoch"))
    # Older collectors lack this optional breakdown. Never copy the
    # private per-request reasons or identifiers into the observer status.
    breakdown = {}
    if "error_stages" in doc:
        stages = doc["error_stages"]
        names = {"request", "source_manifest", "adapter", "validation",
                 "ready_read", "merge", "ready_write"}
        valid = (isinstance(stages, dict) and set(stages) == names
                 and all(isinstance(row, dict)
                         and set(row) == {"blocked", "retained_ready"}
                         and all(type(n) is int and n >= 0 for n in row.values())
                         for row in stages.values()))
        if valid:
            valid = (sum(row["blocked"] for row in stages.values()) == doc["blocked"]
                     and sum(row["retained_ready"] for row in stages.values())
                     == doc["error_total"] - doc["blocked"])
        if valid:
            breakdown = {"error_stage_status": "observed", "error_stages": stages}
        else:
            breakdown = {"error_stage_status": "invalid"}
    return {"status": "observed", "updated_epoch": updated,
            "age_seconds": max(0, now - updated),
            **{key: doc[key] for key in fields}, **breakdown,
            "retained_ready_errors": doc["error_total"] - doc["blocked"],
            "ready_requests": ready, "ready_high_water": max(ready, high),
            "registry_identity": registry_identity,
            "last_new_ready_epoch": epoch,
            "no_new_ready_seconds": max(0, now - epoch),
            "blocked_high_water": max(doc["blocked"], blocked_high),
            "last_blocked_growth_epoch": blocked_epoch,
            "blocked_grew": blocked_grew}


def publisher_cycles(path, now):
    """Observe durable publication-cycle outcomes and their OOM attribution.

    A supervisor process can stay alive while every cycle it launches is
    killed, so process presence is not progress. The publisher atomically
    records after each cycle the terminating signal, the cgroup oom_kill
    delta and the stage named by its log. A positive cgroup delta and
    publisher SIGKILL are coincident observations, not proof of the
    kernel's selected victim. Read it as telemetry only:
    it never admits, retries or stops a workload.
    """
    with path.open("rb") as stream:
        document = json.load(stream)
        updated = int(os.fstat(stream.fileno()).st_mtime)
    if (not isinstance(document, dict)
            or document.get("schema") != PUBLISHER_CYCLE_SCHEMA
            or not isinstance(document.get("cycles"), list)
            or not document["cycles"]):
        raise ValueError("invalid publisher cycle status")
    records = []
    for cycle in document["cycles"][-PUBLISHER_CYCLE_HISTORY:]:
        if not isinstance(cycle, dict):
            raise ValueError("invalid publisher cycle record")
        returncode, number = cycle.get("returncode"), cycle.get("signal")
        name, outcome = cycle.get("signal_name"), cycle.get("outcome")
        elapsed, oom = cycle.get("elapsed_seconds"), cycle.get("oom_kill_delta")
        marker = cycle.get("last_log_marker")
        if (type(returncode) is not int
                or (number is not None and type(number) is not int)
                or (name is not None and not isinstance(name, str))
                or outcome not in CYCLE_OUTCOMES
                or type(elapsed) not in (int, float)
                or not math.isfinite(elapsed) or elapsed < 0
                or (oom is not None and (type(oom) is not int or oom < 0))
                or (marker is not None and not isinstance(marker, str))):
            raise ValueError("invalid publisher cycle record")
        finished = cycle.get("finished_at_utc")
        records.append({
            "finished_at_utc": finished if isinstance(finished, str) else None,
            "returncode": returncode, "signal": number, "signal_name": name,
            "outcome": outcome, "elapsed_seconds": elapsed, "oom_kill_delta": oom,
            "last_log_marker": marker[:CYCLE_MARKER_CHARS] if marker else None,
        })
    last = records[-1]
    failures = kills = 0
    for record in reversed(records):
        if record["outcome"] == "success":
            break
        failures += 1
    for record in reversed(records):
        if record["signal"] == 9 or record["signal_name"] == "SIGKILL":
            kills += 1
        else:
            break
    return {"status": "observed", "updated_epoch": updated,
            "age_seconds": max(0, now - updated),
            "cycles_recorded": len(records), "last": last,
            "consecutive_failures": failures, "consecutive_kills": kills,
            "oom_kills_in_history": sum(r["oom_kill_delta"] or 0 for r in records)}


def cycle_attention_needed(cycles):
    """A stale, failed or unreadable publication cycle needs attention."""
    if not isinstance(cycles, dict):
        return False
    if cycles.get("status") != "observed":
        return True
    age, last = cycles.get("age_seconds"), cycles.get("last")
    return (type(age) is not int or age >= PUBLICATION_STALE
            or not isinstance(last, dict) or last.get("outcome") != "success")


def carried_section(previous, name):
    """Last validated section across a transient collection error.

    A torn read must not erase the stall clock: carrying the prior section
    (marked unavailable, never presented as current) keeps its age and
    progress-gap history reconstructible when collection succeeds again.
    A section without a usable integer clock carries nothing.
    """
    section = prior_section(previous, name)
    if type(section.get("last_change_epoch")) is not int:
        return None
    carried = deepcopy(section)
    gaps = carried.get("progress_gaps")
    if isinstance(gaps, list):
        # A gap row without an integer duration would break the next
        # successful cycle's last_gap_seconds derivation; drop it here.
        carried["progress_gaps"] = [row for row in gaps
                                    if isinstance(row, dict)
                                    and type(row.get("seconds")) is int]
    if type(carried.get("unavailable")) is int:
        # The metrics section counts backing-off jobs under this name; keep
        # the count and mark the carry separately instead of overwriting it.
        carried["carried"] = True
    else:
        carried["unavailable"] = True
    return carried


def recorded_index_high_water(prior):
    """The largest PX index count this durable status has ever recorded.

    ``index_high_water`` is the primary memory, but a status written before
    that field existed still preserves historical counts in its progress-gap
    rows (the count before a loss and the count after a recovery). Seed from
    both so deploying the observer, or losing the status once, cannot forget
    a regression that is still unrestored. Malformed values are ignored, not
    coerced.
    """
    high = prior.get("index_high_water")
    if type(high) is not int:
        entries = prior.get("observed_index_entries")
        high = entries if type(entries) is int else None
    gaps = prior.get("progress_gaps")
    if isinstance(gaps, list):
        for gap in gaps:
            if not isinstance(gap, dict):
                continue
            for key in ("entries_before", "entries_after"):
                value = gap.get(key)
                if type(value) is int and (high is None or value > high):
                    high = value
    return high


def collect(index, publisher, worker, previous, now, *, boundary_root=None, boundary_probe=None,
            require_likelihood_coverage=False, require_support_coverage=False,
            storage_path=None, storage_probe=None, version_collection_path=None,
            memory_cgroup=None, publisher_cycle_status_path=None,
            mount_view_pidfile=None, px_supervisor_status_path=None):
    observations = {}
    errors = []
    previous = prior_mapping(previous)
    try:
        raw = index.read_bytes()
        document = json.loads(raw)
        if not isinstance(document, dict) or not isinstance(document.get("entries"), dict):
            raise ValueError("invalid receipt index entries")
        entries = document["entries"]
        digest = hashlib.sha256(raw).hexdigest()
        prior = prior_section(previous, "px")
        prior_entries = prior.get("observed_index_entries")
        prior_high = recorded_index_high_water(prior)
        # The PX receipt index only grows by design (one entry per terminal
        # arm). A removal is a failure, not progress: it must not close a
        # stall gap or refresh the progress clock. Compare against the durable
        # high-water so a partially restored index stays visibly regressed
        # until it is fully restored, not just until the next successful read.
        regressed_from = (prior_high if prior_high is not None
                          and len(entries) < prior_high else None)
        changed = prior.get("index_sha256") != digest and regressed_from is None
        gaps = progress_gaps(prior, now, changed, PX_STALE, "entries_before",
                             prior_entries, "entries_after", len(entries))
        cohorts = px_cohort_progress(document, prior_mapping(prior.get("cohorts")), now)
        observations["px"] = {
            "observed_index_entries": len(entries), "index_sha256": digest,
            "index_high_water": (max(len(entries), prior_high)
                                 if prior_high is not None else len(entries)),
            "last_change_epoch": now if changed else prior_epoch(prior, now),
            "progress_gaps": gaps,
            "last_gap_seconds": gaps[-1]["seconds"] if gaps else 0,
        }
        if regressed_from is not None:
            observations["px"]["receipt_index_regressed_from"] = regressed_from
        if cohorts is not None:
            observations["px"]["cohorts"] = cohorts
    except (OSError, ValueError, KeyError) as exc:
        errors.append(f"receipt_index: {type(exc).__name__}")
        carried = carried_section(previous, "px")
        if carried is not None:
            observations["px"] = carried
    try:
        current = publication_observation(tail(publisher))
        prior = prior_section(previous, "publication")
        sha = current["reported_verified_sha"]
        changed = prior.get("reported_verified_sha") != sha
        current["last_change_epoch"] = now if changed else prior_epoch(prior, now)
        current["progress_gaps"] = progress_gaps(
            prior, now, changed, PUBLICATION_STALE, "snapshot_before",
            prior.get("reported_verified_sha"), "snapshot_after", sha)
        coverage = current.get("reported_metric_coverage")
        if coverage is not None:
            measured = tuple(coverage[k][stage] for k in ("archive", "px")
                             for stage in ("covered_measured", "uncovered_measured"))
            prior_coverage = prior_mapping(prior.get("reported_metric_coverage"))
            old_measured = tuple(prior_mapping(prior_coverage.get(k)).get(stage)
                                 for k in ("archive", "px")
                                 for stage in ("covered_measured", "uncovered_measured"))
            # Compare individual value counts too when the publisher reports
            # them; a proof stage alone does not imply all five values exist.
            value_counts = tuple(coverage[k].get("defined_values") for k in ("archive", "px"))
            old_value_counts = tuple(prior_mapping(prior_coverage.get(k)).get("defined_values")
                                     for k in ("archive", "px"))
            current["metric_coverage_last_change_epoch"] = (
                prior_epoch(prior, now, "metric_coverage_last_change_epoch")
                if measured == old_measured and value_counts == old_value_counts else now
            )
        elif "metric_coverage_last_change_epoch" in prior:
            current["metric_coverage_last_change_epoch"] = prior_epoch(
                prior, now, "metric_coverage_last_change_epoch")
            current["metric_coverage_unavailable"] = True
        likelihood = current.get("reported_likelihood_coverage")
        prior_likelihood = prior_progress(prior, "likelihood_progress")
        if likelihood is not None:
            current["likelihood_progress"] = likelihood_progress(likelihood, prior_likelihood, now)
        else:
            if prior_likelihood:
                current["likelihood_progress"] = deepcopy(prior_likelihood)
            if (prior_likelihood or require_likelihood_coverage) and not current.get("likelihood_coverage_invalid"):
                current["likelihood_coverage_unavailable"] = True
        support = current.get("reported_support_coverage")
        prior_support = prior_progress(prior, "support_progress")
        if support is not None:
            current["support_progress"] = support_progress(support, prior_support, now)
        else:
            if prior_support:
                current["support_progress"] = deepcopy(prior_support)
            if ((prior_support or require_support_coverage)
                    and not current.get("support_coverage_invalid")):
                current["support_coverage_unavailable"] = True
        observations["publication"] = current
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        errors.append(f"publisher_log: {type(exc).__name__}")
        carried = carried_section(previous, "publication")
        if carried is not None:
            observations["publication"] = carried
    try:
        report = latest(tail(worker), "READ_METRICS_QUEUE_PROGRESS ")
        if report is None:
            raise ValueError("worker progress marker unavailable")
        counts = json.loads(report)
        if not isinstance(counts, dict):
            raise ValueError("invalid queue counts")
        names = ("queued", "pending_compute", "cached_awaiting_publication")
        if any(type(counts.get(name)) is not int or counts[name] < 0 for name in names):
            raise ValueError("invalid queue counts")
        if counts["pending_compute"] + counts["cached_awaiting_publication"] != counts["queued"]:
            raise ValueError("inconsistent queue counts")
        if "queue_state_sha256" in counts:
            digest = counts["queue_state_sha256"]
            if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
                raise ValueError("invalid queue state digest")
            names += ("queue_state_sha256",)
        retry = {}
        if "unavailable" in counts:
            value = counts["unavailable"]
            if type(value) is not int or value < 0:
                raise ValueError("invalid unavailable count")
            retry["unavailable"] = value
        if "unavailable_reasons" in counts:
            reasons = counts["unavailable_reasons"]
            if (not isinstance(reasons, dict)
                    or any(not isinstance(name, str) or type(count) is not int
                           or count < 1 for name, count in reasons.items())):
                raise ValueError("invalid unavailable reasons")
            retry["unavailable_reasons"] = dict(sorted(reasons.items()))
        if ("unavailable" in retry and "unavailable_reasons" in retry
                and sum(retry["unavailable_reasons"].values()) != retry["unavailable"]):
            raise ValueError("inconsistent unavailable backlog")
        if "next_retry_seconds" in counts:
            value = counts["next_retry_seconds"]
            if type(value) is not int or value < 0:
                raise ValueError("invalid next retry")
            retry["next_retry_seconds"] = value
        prior = prior_section(previous, "metrics")
        key = tuple(counts[name] for name in names)
        unchanged = all(prior.get(name) == value for name, value in zip(names, key))
        observations["metrics"] = {
            **{name: counts[name] for name in names},
            **retry,
            "last_change_epoch": prior_epoch(prior, now) if unchanged else now,
        }
    except (OSError, ValueError, TypeError) as exc:
        errors.append(f"worker_log: {type(exc).__name__}")
        carried = carried_section(previous, "metrics")
        if carried is not None:
            observations["metrics"] = carried
    warnings = []
    for kind, limit in (("px", PX_STALE), ("publication", PUBLICATION_STALE),
                        ("metrics", METRICS_STALE)):
        observation = observations.get(kind)
        if not observation:
            continue
        age = max(0, now - observation["last_change_epoch"])
        observation["unchanged_seconds"] = age
        if kind == "metrics" and observation.get("pending_compute") == 0:
            continue
        if age >= limit:
            warnings.append(kind + "_no_observed_progress")
    px = observations.get("px", {})
    if px.get("receipt_index_regressed_from") is not None:
        warnings.append("px_receipt_index_regressed")
    if px_supervisor_status_path is not None:
        try:
            supervisor = px_supervisor_observation(px_supervisor_status_path, now)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            supervisor = {"status": "unavailable", "observed_epoch": now,
                          "error_type": type(exc).__name__}
            warnings.append("px_supervisor_status_unavailable")
        else:
            if supervisor["age_seconds"] >= PX_SUPERVISOR_STALE:
                warnings.append("px_supervisor_status_stale")
        observations["px_supervisor"] = supervisor
        if "px_no_observed_progress" in warnings:
            classification = px_progress_classification(supervisor, px)
            if classification is not None:
                warnings.remove("px_no_observed_progress")
                warnings.append(classification)
    for cohort, state in prior_mapping(px.get("cohorts")).items():
        if not isinstance(state, dict):
            continue
        age = max(0, now - prior_epoch(state, now, "last_new_arm_epoch"))
        state["no_new_arm_seconds"] = age
        state["receipt_unchanged_seconds"] = max(
            0, now - prior_epoch(state, now, "last_receipt_change_epoch"))
        if (not px.get("unavailable") and state.get("indexed_arms", 0) < state.get("expected_arms", 0)
                and age >= PX_STALE):
            warnings.append(f"px_{cohort}_no_new_indexed_arm")
    publication = observations.get("publication", {})
    metrics = observations.get("metrics", {})
    if "metric_coverage_last_change_epoch" in publication:
        age = max(0, now - prior_epoch(publication, now,
                                       "metric_coverage_last_change_epoch"))
        publication["metric_coverage_unchanged_seconds"] = age
        if publication.get("metric_coverage_unavailable"):
            warnings.append("metric_coverage_unavailable")
        if metrics.get("cached_awaiting_publication", 0) and age >= PUBLICATION_STALE:
            warnings.append("metric_coverage_no_observed_progress")
    if publication.get("likelihood_coverage_invalid"):
        warnings.append("likelihood_coverage_invalid")
    if publication.get("likelihood_coverage_unavailable"):
        warnings.append("likelihood_coverage_unavailable")
    for family, state in prior_mapping(publication.get("likelihood_progress")).items():
        if not isinstance(state, dict):
            continue
        age = max(0, now - prior_epoch(state, now))
        state["unchanged_seconds"] = age
        state["secondary_unchanged_seconds"] = max(
            0, now - prior_epoch(state, now, "secondary_last_change_epoch"))
        counts = state.get("counts")
        if isinstance(counts, dict) and counts.get("missing") and age >= PUBLICATION_STALE:
            warnings.append(f"{family}_likelihood_no_observed_progress")
    if publication.get("support_coverage_invalid"):
        warnings.append("support_coverage_invalid")
    if publication.get("support_coverage_unavailable"):
        warnings.append("support_coverage_unavailable")
    for family, state in prior_mapping(publication.get("support_progress")).items():
        if not isinstance(state, dict):
            continue
        age = max(0, now - prior_epoch(state, now))
        state["unchanged_seconds"] = age
        counts = state.get("counts")
        if isinstance(counts, dict) and counts.get("missing") and age >= PUBLICATION_STALE:
            warnings.append(f"{family}_support_no_observed_progress")
    if boundary_root is not None:
        from benchmarks.assembler_bench.build_drain_claim import observe
        boundary = (boundary_probe or observe)(boundary_root, now)
        observations["maintenance"] = boundary
        if boundary["status"] == "unverified_claim":
            warnings.append("maintenance_claim_unverified")
        elif boundary["status"] == "expired_claim":
            warnings.append("maintenance_claim_expired")
        if boundary.get("controller_state") not in (None, "live"):
            warnings.append("maintenance_claim_owner_unavailable")
    backlog = backlog_attention_needed(observations.get("metrics"), errors)
    if storage_path is not None:
        try:
            observations["storage"] = (storage_probe or storage_observation)(
                storage_path, previous.get("storage", {}), now)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            observations["storage"] = {"status": "unavailable", "observed_epoch": now,
                                       "error_type": type(exc).__name__}
            warnings.append("storage_observation_unavailable")
    if mount_view_pidfile is not None:
        try:
            view = mount_view_observation(storage_path, mount_view_pidfile, now)
        except (OSError, ValueError, TypeError, RuntimeError) as exc:
            view = {"status": "unavailable", "observed_epoch": now,
                    "error_type": type(exc).__name__}
            warnings.append("peer_mount_view_unavailable")
        else:
            if view["status"] == "mismatch":
                warnings.append("peer_mount_view_mismatch")
        observations["mount_view"] = view
    if memory_cgroup is not None:
        try:
            memory = memory_observation(memory_cgroup, previous.get("memory", {}), now)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            memory = {"status": "unavailable", "observed_epoch": now,
                      "error_type": type(exc).__name__}
            warnings.append("memory_observation_unavailable")
        else:
            if (memory["event_deltas"] or {}).get("oom_kill", 0):
                warnings.append("cgroup_oom_kills_observed")
        observations["memory"] = memory
    if version_collection_path is not None:
        try:
            collection = version_collection_observation(
                version_collection_path, now, prior_mapping(previous.get("version_collection")))
        except (OSError, ValueError, TypeError) as exc:
            collection = {"status": "unavailable", "error_type": type(exc).__name__}
            old = prior_mapping(previous.get("version_collection"))
            # Carry only the comparison baseline, not an asserted current count.
            for key in ("registry_identity", "ready_high_water", "last_new_ready_epoch",
                        "blocked_high_water", "last_blocked_growth_epoch"):
                if key in old:
                    collection[key] = old[key]
            warnings.append("version_collection_unavailable")
        else:
            if collection["age_seconds"] >= COLLECTOR_STALE:
                warnings.append("version_collection_stale")
            if collection.get("error_stage_status") == "invalid":
                warnings.append("version_collection_error_stages_invalid")
            if collection["blocked"]:
                warnings.append("version_collection_blocked")
                if collection.get("blocked_grew"):
                    warnings.append("version_collection_blocked_grew")
                if collection["no_new_ready_seconds"] >= COLLECTOR_STALE:
                    warnings.append("version_collection_no_new_ready_request")
        observations["version_collection"] = collection
    if publisher_cycle_status_path is not None:
        try:
            cycles = publisher_cycles(publisher_cycle_status_path, now)
        except (OSError, ValueError, TypeError, AttributeError) as exc:
            cycles = {"status": "unavailable", "observed_epoch": now,
                      "error_type": type(exc).__name__}
            warnings.append("publisher_cycle_status_unavailable")
        else:
            if cycles["age_seconds"] >= PUBLICATION_STALE:
                warnings.append("publisher_cycle_status_stale")
            last = cycles["last"]
            if last["signal"] == 9 or last["signal_name"] == "SIGKILL":
                warnings.append("publisher_cycle_oom_killed"
                                if last["oom_kill_delta"] else "publisher_cycle_killed")
            elif last["outcome"] != "success":
                warnings.append("publisher_cycle_failed")
        observations["publisher_cycles"] = cycles
        backlog = backlog or cycle_attention_needed(cycles)
    return {"observed_epoch": now, **observations, "warnings": warnings, "errors": errors,
            "qualification_claim": False, "backlog_attention_needed": backlog}


def read_previous(path):
    try:
        value = json.loads(path.read_text())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def prior_section(previous, name):
    """A prior observation is usable only when it is a JSON object.

    The status file is durable input, not trusted code: an older schema,
    partial edit or corrupted section must not terminate observation.
    """
    value = previous.get(name)
    return value if isinstance(value, dict) else {}


def write_status(path, data):
    """Atomic complete status replacement; never reuse a partial .new file."""
    payload = json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n"
    try:
        info = path.lstat()
    except FileNotFoundError:
        mode = 0o600
    else:
        if not stat.S_ISREG(info.st_mode):
            raise ValueError("status target is not a regular file")
        mode = stat.S_IMODE(info.st_mode)
    fd, name = tempfile.mkstemp(prefix="."+path.name+".", suffix=".pending", dir=path.parent)
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w") as stream:
            os.fchmod(stream.fileno(), mode)
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY|os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        temporary.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("index", "publisher", "worker", "status"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--boundary-root", type=Path, default=None)
    parser.add_argument("--storage-path", type=Path, default=None,
                        help="optional read-only capacity telemetry; never controls workers")
    parser.add_argument("--mount-view-pidfile", type=Path, default=None,
                        help="optional peer PID file; compare --storage-path from /proc")
    parser.add_argument("--memory-cgroup", type=Path, default=None,
                        help="optional cgroup v2 memory observation; never controls workers")
    parser.add_argument("--version-collection-path", type=Path, default=None,
                        help="optional completed version-collection status document")
    parser.add_argument("--publisher-cycle-status", type=Path, default=None,
                        help="optional publisher supervisor cycle status document")
    parser.add_argument("--px-supervisor-status", type=Path, default=None,
                        help="optional PX supervisor cycle status document")
    parser.add_argument("--require-likelihood-coverage", action="store_true",
                        help="warn even on first observation without a likelihood marker")
    parser.add_argument("--require-support-coverage", action="store_true",
                        help="warn even on first observation without a support marker")
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    if args.mount_view_pidfile is not None and args.storage_path is None:
        parser.error("--mount-view-pidfile requires --storage-path")
    while True:
        prior = read_previous(args.status)
        report = collect(args.index, args.publisher, args.worker, prior, int(time.time()),
                         boundary_root=args.boundary_root,
                         require_likelihood_coverage=args.require_likelihood_coverage,
                         require_support_coverage=args.require_support_coverage,
                         storage_path=args.storage_path,
                         version_collection_path=args.version_collection_path,
                         memory_cgroup=args.memory_cgroup,
                         publisher_cycle_status_path=args.publisher_cycle_status,
                         mount_view_pidfile=args.mount_view_pidfile,
                         px_supervisor_status_path=args.px_supervisor_status)
        try:
            write_status(args.status, report)
        except (OSError, ValueError) as exc:
            # The status file can itself become unwritable. Do not report
            # this observation as durable, and retain the previous complete
            # status if replacement was never reached.
            print("OBSERVER_STATUS_WRITE_FAILED", json.dumps({
                "observed_epoch": report["observed_epoch"],
                "error_type": type(exc).__name__,
                "errno": exc.errno if isinstance(exc, OSError) else None,
            }, sort_keys=True), flush=True)
            if args.once:
                raise
            time.sleep(60)
            continue
        if args.once or prior.get("warnings") != report["warnings"] or prior.get("errors") != report["errors"]:
            print(json.dumps(report, sort_keys=True), flush=True)
        if args.once:
            return
        time.sleep(60)


if __name__ == "__main__":
    main()
