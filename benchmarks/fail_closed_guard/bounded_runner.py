"""Bounded host runner for one grant-bound pilot subprocess.

The frozen MiCall stitcher cannot be modified, so bounding it means
bounding its execution environment: an inherited ``RLIMIT_AS``, a sampled
process-tree RSS soft guard, a wall deadline and process-group teardown.
This is the Stage-0 measurement runner for a pilot profile (see
``pilot_profile``); it starts no container, writes no PX state and never
touches the registry or receipts. On a host only the address-space rlimit
and the sampled soft guard are enforceable here; the profile hard limit is
recorded policy evidence for the cgroup the pilot launcher must program.
"""
import hashlib
import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from . import pilot_profile


@dataclass(frozen=True)
class Profile:
    """Resource bounds for one bounded run. All values are bytes/seconds."""

    hard_limit: int
    soft_limit: int
    address_space: int
    wall_seconds: int

    def __post_init__(self):
        if self.hard_limit <= 0 or self.soft_limit <= 0:
            raise ValueError("memory bounds must be positive")
        if self.soft_limit >= self.hard_limit:
            raise ValueError("soft_limit must be below hard_limit")
        if self.address_space < 0:
            raise ValueError("address_space must be non-negative (0 = no limit)")
        if self.wall_seconds <= 0:
            raise ValueError("wall_seconds must be positive")

    @classmethod
    def from_pilot_profile(cls, profile):
        """Runner bounds from a validated grant-bound pilot profile."""
        validated = pilot_profile.validate_profile(profile)
        return cls(validated["hard_limit_bytes"], validated["soft_limit_bytes"],
                   validated["address_space_bytes"], validated["wall_seconds"])

    def as_dict(self):
        return {
            "hard_limit": self.hard_limit,
            "soft_limit": self.soft_limit,
            "address_space": self.address_space,
            "wall_seconds": self.wall_seconds,
        }


def _proc_status(pid):
    """Return (ppid, vm_rss_bytes, vm_size_bytes) or None if gone."""
    try:
        text = Path(f"/proc/{pid}/status").read_text()
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return None
    ppid = rss = vsz = None
    for line in text.splitlines():
        if line.startswith("PPid:"):
            ppid = int(line.split()[1])
        elif line.startswith("VmRSS:"):
            rss = int(line.split()[1]) * 1024
        elif line.startswith("VmSize:"):
            vsz = int(line.split()[1]) * 1024
    if ppid is None:
        return None
    return ppid, rss or 0, vsz or 0


def _child_pids(pid):
    """Direct child processes from procfs (cheap: no whole-/proc scan)."""
    try:
        text = Path(f"/proc/{pid}/task/{pid}/children").read_text()
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return []
    return [int(x) for x in text.split()]


def process_tree(root_pid):
    """Map pid -> (rss, vsz) for root_pid and all live descendants."""
    result = {}
    stack = [root_pid]
    while stack:
        pid = stack.pop()
        if pid in result:
            continue
        parsed = _proc_status(pid)
        if parsed is None:
            continue
        _ppid, rss, vsz = parsed
        result[pid] = (rss, vsz)
        stack.extend(_child_pids(pid))
    return result


def tree_totals(root_pid):
    tree = process_tree(root_pid)
    return (sum(r for r, _v in tree.values()),
            sum(v for _r, v in tree.values()), len(tree))


def _child_setup(address_space):
    def setup():
        import resource

        os.setsid()
        if address_space:
            resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    return setup


def _terminate_group(pid, grace=2.0, child=None):
    """Terminate the child's process group, never a bare unrelated pid.

    ``child.poll()`` reaps the leader; without it the leader's zombie keeps
    the group visible for the whole grace even after every member died.
    Once the leader is reaped, SIGKILL reaches any orphaned descendants.
    """
    try:
        os.killpg(pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + grace
    while time.monotonic() < deadline:
        if child is not None and child.poll() is not None:
            break
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.02)
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 0.5
    while time.monotonic() < deadline:
        try:
            os.killpg(pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.02)


def run_bounded(argv, profile, out_dir, *, sampler_interval=0.02, cwd=None,
                env=None, idle_check=None):
    """Run one command under the profile; never retries.

    ``idle_check``, when supplied, must return ``(idle, reason)`` and the
    run refuses to start next to active benchmark work. Returns the
    measure record written to ``out_dir/measure.json``.
    """
    if idle_check is not None:
        idle, reason = idle_check()
        if not idle:
            raise RuntimeError(f"refusing to run next to active work: {reason}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    status_path = out_dir / "status.jsonl"
    started = time.monotonic()
    argv = [str(a) for a in argv]
    stdout_file = (out_dir / "stdout.log").open("wb")
    try:
        child = subprocess.Popen(
            argv, cwd=cwd, env=dict(env) if env is not None else None,
            preexec_fn=_child_setup(profile.address_space),  # noqa: PLW1509
            stdout=stdout_file, stderr=subprocess.STDOUT)
    except BaseException:
        stdout_file.close()
        raise
    peak_rss = peak_vsz = 0
    peak_tree = 0
    samples = 0
    trip = None
    try:
        with status_path.open("w") as status:
            while True:
                rss, vsz, count = tree_totals(child.pid)
                peak_rss = max(peak_rss, rss)
                peak_vsz = max(peak_vsz, vsz)
                peak_tree = max(peak_tree, count)
                samples += 1
                status.write(json.dumps({
                    "t": round(time.monotonic() - started, 4),
                    "tree_rss": rss,
                    "tree_vsz": vsz,
                    "tree_processes": count,
                }) + "\n")
                status.flush()
                if rss > profile.soft_limit:
                    trip = "soft_limit"
                    break
                if time.monotonic() - started > profile.wall_seconds:
                    trip = "wall_limit"
                    break
                if child.poll() is not None:
                    break
                time.sleep(sampler_interval)
    finally:
        # On a trip or any interrupted caller, never leave the tree running.
        if child.poll() is None:
            _terminate_group(child.pid, child=child)
        exit_code = child.wait()
        stdout_file.close()
    elapsed = time.monotonic() - started
    if trip == "soft_limit":
        classification = "soft_limit"
    elif trip == "wall_limit":
        classification = "wall_limit"
    elif exit_code == 0:
        classification = "success"
    elif exit_code == -signal.SIGABRT and profile.address_space:
        classification = "address_space_abort"
    else:
        classification = "child_error"
    import resource

    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    record = {
        "argv_sha256": hashlib.sha256("\0".join(argv).encode()).hexdigest(),
        "profile": profile.as_dict(),
        "classification": classification,
        "exit_code": exit_code,
        "elapsed_seconds": round(elapsed, 3),
        "samples": samples,
        "sampler_interval_seconds": sampler_interval,
        "sampled_tree_peak_rss_bytes": peak_rss,
        "sampled_tree_peak_vsz_bytes": peak_vsz,
        "max_tree_processes": peak_tree,
        "child_ru_maxrss_bytes": usage.ru_maxrss * 1024,
    }
    (out_dir / "measure.json").write_text(json.dumps(record, indent=2) + "\n")
    return record
