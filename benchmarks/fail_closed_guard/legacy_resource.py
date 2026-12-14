"""Read-only attribution of the original host memory guard's exact evidence.

The legacy observable guard (source-pinned a731b560) SIGTERMs an actual MiCall
worker tree above its soft trip and appends a durable event carrying the
space-joined command, observed UTC and resident bytes. A future receipt may
carry the real sampled-resource stop reason only when that event binds to the
same case command and the same durable lease interval. Nothing here changes
the guard, the resource policy, or any retry decision.

The host process-tree sum counts a shared page once per process, so it can be
several times the container's real memory. A legacy event is therefore only
attribution evidence when the live, per-attempt cgroup accounting confirms the
same limit was actually reached; an old journal alone never classifies an arm.
"""
import hashlib
import json
import os
import re
from pathlib import Path

from . import lease
from .errors import GuardExceeded

SCHEMA = "ivanka.observable-memory-guard.v1"
DEFAULT_LOG = Path("/workspace/micall-frozen-seven-20261117/cap-4gb-memory-violations.jsonl")
LIMIT = 4_000_000_000
TRIP = 3_700_000_000
# The guard replaces every NUL, including the final one, with a space.
PREFIXES = (
    "/opt/venv/bin/python /opt/venv/bin/micall analyze sample ",
    "python /opt/venv/bin/micall analyze sample ",
    "/opt/venv/bin/micall analyze sample ",
)
SUFFIX = " /results --denovo --keep_scratch --all_projects "
READ_1 = re.compile(r"'/reads/([^']*_R1_[^']*\.fastq\.gz)'")


def evidence_path():
    """Project-independent journal, overridable in deterministic tests."""
    return Path(os.environ.get("IVANKA_GUARD_LOG", str(DEFAULT_LOG)))


def read_events(path=None):
    """Return validated legacy guard events; never trust a foreign schema."""
    source = Path(path) if path is not None else evidence_path()
    if source.is_symlink() or not source.is_file():
        return []
    table = []
    for line in source.read_text(errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("schema") == SCHEMA:
            table.append(event)
    return table


def command_hashes(log_text):
    """Reconstruct the guard's three exact command digests from the bound log."""
    match = READ_1.search(log_text)
    if match is None:
        return set()
    read_1 = "/reads/" + match.group(1)
    read_2 = read_1.replace("_R1_", "_R2_")
    return {hashlib.sha256((prefix + read_1 + " " + read_2 + SUFFIX).encode()).hexdigest()
            for prefix in PREFIXES}


def command_hashes_from_argv(argv):
    """Derive exact hashes from the actual foreground MiCall invocation.

    A normally terminated MiCall process may never log its read paths.
    Only the exact pinned denovo argument suffix is accepted; do not guess
    paths from an alias, output directory, or other invocation.
    """
    if not isinstance(argv, (list, tuple)) or len(argv) < 9:
        return set()
    tail = argv[-9:]
    if (list(tail[:3]) != ["micall", "analyze", "sample"]
            or list(tail[5:]) != ["/results", "--denovo", "--keep_scratch",
                                  "--all_projects"]):
        return set()
    read_1, read_2 = tail[3:5]
    if not all(isinstance(x, str) and re.fullmatch(
            r"/reads/[^/\s]+\.fastq\.gz", x) for x in (read_1, read_2)):
        return set()
    mate = ("/reads/R2.fastq.gz" if read_1 == "/reads/R1.fastq.gz"
            else read_1.replace("_R1_", "_R2_"))
    if mate == read_1 or mate != read_2:
        return set()
    return {hashlib.sha256((prefix + read_1 + " " + read_2 + SUFFIX).encode()).hexdigest()
            for prefix in PREFIXES}


def kernel_limit_evidence(accounting):
    """Exact kernel memory high-water evidence for one measured attempt.

    The dedicated cgroup charges a shared page once, unlike the host
    process-tree RSS sum. Return its high-water mark and the kernel's own
    ``max``/``oom_kill`` counters only when all three are actually present;
    an unavailable or malformed record is no evidence, never a zero.
    """
    if not isinstance(accounting, dict):
        return None
    cgroup = accounting.get("cgroup")
    if not isinstance(cgroup, dict):
        return None
    peak = cgroup.get("memory.peak")
    if isinstance(peak, str) and peak.isdecimal():
        peak = int(peak)
    if type(peak) is not int or peak < 0:
        return None
    events = {}
    for line in (cgroup.get("memory.events") or "").splitlines():
        fields = line.split()
        if len(fields) == 2 and fields[1].isdecimal():
            events[fields[0]] = int(fields[1])
    if "max" not in events or "oom_kill" not in events:
        return None
    return {"source": "cgroup_v2", "memory_peak_bytes": peak,
            "max_events": events["max"], "oom_kill": events["oom_kill"]}


def kernel_confirms_limit(evidence, *, soft_trip=TRIP):
    """Whether the exact cgroup record proves the guard's trip was real."""
    return (evidence is not None
            and (evidence["memory_peak_bytes"] >= soft_trip
                 or evidence["max_events"] > 0
                 or evidence["oom_kill"] > 0))


def attributed_resource_event(root, ident, log_path, *, path=None, argv=None,
                               kernel_accounting=None):
    """Return the actual guard observation only on exact command/lease proof.

    The command digest must come from this arm's actual invocation (or
    the historical hash-bound log), the violation
    time must fall inside this arm's durable lease interval, the journal must
    have been written during that interval, and the live per-attempt cgroup
    accounting must independently confirm that the memory limit was reached.
    An absent, foreign, stale or unconfirmed match returns None and leaves the
    receipt reason untouched.
    """
    hashes = (command_hashes_from_argv(argv) if argv is not None
              else command_hashes(Path(log_path).read_text(errors="replace")))
    if not hashes:
        return None
    try:
        journal = lease.events(root)
    except (OSError, ValueError, GuardExceeded):
        return None
    mine = [event for event in journal if event.get("lease") == str(ident)]
    starts = [event["at_utc"] for event in mine
              if event.get("state") == "active"
              and isinstance(event.get("at_utc"), (int, float))]
    closes = [event["at_utc"] for event in mine
              if event.get("state") in lease.CLOSED
              and isinstance(event.get("at_utc"), (int, float))]
    if not starts or (argv is not None and not closes):
        return None
    lower, upper = min(starts), max(closes) if closes else float("inf")
    # For a known actual invocation use the exact closed lease interval.
    if argv is None:
        lower, upper = lower - 1, upper + 5
    source = Path(path) if path is not None else evidence_path()
    try:
        # An append-only journal written for this arm cannot predate its lease.
        if source.is_symlink() or source.stat().st_mtime < lower:
            return None
    except OSError:
        return None
    if not kernel_confirms_limit(kernel_limit_evidence(kernel_accounting)):
        return None
    for event in read_events(path):
        at, resident = event.get("observed_utc"), event.get("rss_tree_bytes")
        if (event.get("command_sha256") in hashes
                and event.get("action") in ("SIGTERM", "SIGKILL")
                and isinstance(at, (int, float))
                and isinstance(resident, (int, float)) and resident >= TRIP
                and lower <= at <= upper):
            return event
    return None


def resource_stop_proof(event):
    """Export the exact source observation, not a new peak-RAM sample."""
    if (not event or event.get("memory_max_bytes") != LIMIT
            or event.get("soft_trip_bytes") != TRIP
            or type(event.get("rss_tree_bytes")) is not int):
        return None
    # No command, paths or PID are exported; existing classification is
    # unchanged even for legacy records without explicit limit fields.
    return {"method": "host_micall_tree_sampled_rss_v1",
            "rss_bytes": event["rss_tree_bytes"],
            "limit_bytes": LIMIT, "soft_trip_bytes": TRIP,
            "event_sha256": hashlib.sha256(json.dumps(
                event, sort_keys=True, separators=(",", ":")).encode()).hexdigest()}


def attributed_resource_stop(root, ident, log_path, *, path=None, argv=None,
                              kernel_accounting=None):
    """Compatibility classification for callers that need only the reason."""
    if attributed_resource_event(root, ident, log_path, path=path, argv=argv,
                                 kernel_accounting=kernel_accounting):
        return "observed_rss_limit"
    return None
