#!/usr/bin/env python3
"""Bounded runner for the frozen MiCall referenceless stitcher.

The MiCall stitcher is frozen (AGENTS.md: never fix or modify MiCall), so
"bounding" it can only mean bounding its *execution environment*: an
address-space rlimit, a sampled process-tree RSS soft guard, a wall deadline
and process-group teardown.  This module implements exactly that, plus the
profile derivation from a Stage-0 measurement.

Two profile rules are implemented:

* ``orig`` -- the rule in STITCHER_MEMORY_RESOURCE_DESIGN.md section 6:
  ``H=max(6GB,ceil(1.25P)); W=floor(0.9H); A=max(12GiB,ceil(1.2V)); T=3600``.
* ``corrected`` -- the smallest alternative argued in DESIGN_VALIDATION.md:
  a host-sampled peak is a lower bound, so it may not reduce the conservative
  default, and T is derived from the measured Stage-0 wall time:
  ``H=min(10GB,max(8GB,ceil(1.25P))); W=floor(0.9H);
  A=max(12GiB,ceil(1.2V)); T=max(3600,ceil(1.1*S0)+900)``.

``derive_or_fallback`` never builds a partial profile: an absent,
incomplete or censored Stage 0 yields exactly ``DEFAULT_PROFILE``, and a
measured peak above the 8 GB stop is always rejected.  A measured wall beyond
the Stage-0 allowance (``STAGE0_WALL_SECONDS``) is not a completed measurement
either: the runner classifies such a run as ``wall_limit``.  ``verify_input_identity``
enforces the grant's ``sha256(pilot combined contigs) == sha256(Stage-0 input)``
precondition before anything is launched.

This is a host measurement tool, not a benchmark arm: it starts no
container, writes no PX state and never touches the registry or receipts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path
from collections.abc import Callable, Mapping, Sequence

GIB = 1024 ** 3
GB = 1_000_000_000

DEFAULT_HARD_LIMIT = 8 * GB
DEFAULT_SOFT_LIMIT = 72 * 100_000_000  # 7.2 GB == 0.9 * 8 GB
DEFAULT_ADDRESS_SPACE = 16 * GIB
DEFAULT_WALL_SECONDS = 3600
STAGE0_RSS_GUARD = 8 * GIB
STAGE0_ADDRESS_SPACE = 0  # 0 = no RLIMIT_AS; the 8 GiB RSS guard is the safety
STAGE0_WALL_SECONDS = 5400
# Stage 0 measures only the stitcher; the pilot wall also covers trimming,
# assembly and downstream MiCall. Reserve 900 s (ordinary successful
# PenguiN arms: median 128 s, p90 698 s) on top of 1.1x the measured time.
DOWNSTREAM_RESERVE_SECONDS = 900
# The benchmark watchdog silently clamps every requested wall to this value
# (benchmarks/fail_closed_guard/watchdog.py:32,904 at ivanka main).  A grant
# above it is not realizable until that clamp is added to the reviewed
# change surface, so a profile must report its effective wall, not only the
# requested one.
WATCHDOG_WALL_CLAMP_SECONDS = 2400
# The watchdog clamps every requested RSS limit to this ceiling as well
# (benchmarks/fail_closed_guard/watchdog.py:31,913 at ivanka main).  The
# ordinary arm policy is the same decimal 4e9 bytes, and the comment there is
# explicit: a caller cannot relax the policy ceiling by injection.  A grant
# above it is not realizable until that ceiling joins the reviewed change
# surface, exactly like the wall clamp.
WATCHDOG_RSS_CLAMP_BYTES = 4_000_000_000

PX_GLOBAL_LOCK = Path("/workspace/ivanka-exploratory-ten-20261121/.global-worker.lock")


@dataclass(frozen=True)
class Profile:
    """Resource bounds for one bounded run. All values are bytes/seconds."""

    hard_limit: int
    soft_limit: int
    address_space: int
    wall_seconds: int

    def __post_init__(self) -> None:
        if self.hard_limit <= 0 or self.soft_limit <= 0:
            raise ValueError("memory bounds must be positive")
        if self.soft_limit >= self.hard_limit:
            raise ValueError("soft_limit must be below hard_limit")
        if self.address_space < 0:
            raise ValueError("address_space must be non-negative (0 = no limit)")
        if self.wall_seconds <= 0:
            raise ValueError("wall_seconds must be positive")

    def as_dict(self) -> dict:
        return {
            "hard_limit": self.hard_limit,
            "soft_limit": self.soft_limit,
            "address_space": self.address_space,
            "wall_seconds": self.wall_seconds,
        }

    def realizable_wall_seconds(
        self, watchdog_clamp: int = WATCHDOG_WALL_CLAMP_SECONDS
    ) -> int:
        """Wall the benchmark watchdog would actually enforce.

        The watchdog clamps to its own default, so a larger grant is policy
        intent, not an enforceable deadline.  This runner is not the
        watchdog; the method exists so derived profiles never overstate the
        wall that a pilot would really get.
        """
        if watchdog_clamp <= 0:
            raise ValueError("watchdog_clamp must be positive")
        return min(self.wall_seconds, watchdog_clamp)

    def realizable_rss_bytes(
        self, watchdog_clamp: int = WATCHDOG_RSS_CLAMP_BYTES
    ) -> int:
        """Hard RSS limit the benchmark watchdog would actually enforce.

        The watchdog clamps any requested limit to its own policy ceiling, so
        a profile above it is policy intent, not an enforceable bound.  The
        soft guard is checked against the same ceiling by callers because the
        watchdog has one limit, below both values of every derived profile.
        """
        if watchdog_clamp <= 0:
            raise ValueError("watchdog_clamp must be positive")
        return min(self.hard_limit, watchdog_clamp)


# Conservative defaults used when Stage 0 was not run, did not complete, or is
# missing any of P/V/S0 (REVISED_PARAMETER_RULES.md section 2).  A censored
# measurement must never produce a partial profile.
DEFAULT_PROFILE = Profile(8 * GB, 72 * 100_000_000, 16 * GIB, 3600)


def _ceil_mul(value: int, numerator: int, denominator: int) -> int:
    return -(-value * numerator // denominator)


def _ceil_1p1_seconds(stage0_seconds: float) -> int:
    """ceil(1.1 * S0) without truncating S0 first.

    The recorded wall time has at most millisecond precision, so convert it
    to integer milliseconds and do the arithmetic exactly; ``int(S0)`` would
    silently drop the fraction and under-set the wall by up to one second.
    """
    if stage0_seconds < 0:
        raise ValueError("stage0_seconds must be non-negative")
    millis = int(round(stage0_seconds * 1000))
    return _ceil_mul(millis, 11, 10_000)


def pilot_wall_seconds(stage0_seconds: float) -> int:
    """Pilot wall allowance from one measured Stage-0 wall time.

    Covers 1.1x the measured stitcher plus the downstream reserve, and never
    less than the ordinary one-hour default.  This is the single definition
    shared by the profile rule and the design-check evaluators, so a check
    cannot drift from the arithmetic it claims to validate.

    ``S0`` is bounded by the Stage-0 allowance: the runner trips ``wall_limit``
    once a run passes its own wall, so a larger number cannot come from a
    completed Stage 0 and must never inflate the pilot profile.
    """
    if stage0_seconds > STAGE0_WALL_SECONDS:
        raise ValueError(
            f"stage0_seconds {stage0_seconds} exceeds the Stage-0 allowance "
            f"{STAGE0_WALL_SECONDS} s; not a completed measurement"
        )
    return max(3600, _ceil_1p1_seconds(stage0_seconds) + DOWNSTREAM_RESERVE_SECONDS)


def derive_profile(
    peak_rss: int,
    peak_vsz: int | None = None,
    stage0_seconds: float | None = None,
    *,
    rule: str = "corrected",
) -> Profile:
    """Derive a pilot profile from a Stage-0 measurement.

    ``peak_rss``/``peak_vsz`` are sampled process-tree peaks from the exact
    stitcher input.  ``stage0_seconds`` is the measured wall time; it is
    required by the corrected rule and ignored by the original rule.
    """
    if peak_rss < 0:
        raise ValueError("peak_rss must be non-negative")
    if peak_rss > 8 * GB:
        raise ValueError("Stage-0 peak above 8 GB: no pilot may be requested")
    if rule == "orig":
        hard = min(10 * GB, max(6 * GB, _ceil_mul(peak_rss, 5, 4)))
        wall = 3600
    elif rule == "corrected":
        if stage0_seconds is None:
            raise ValueError("corrected rule needs the Stage-0 wall time")
        hard = min(10 * GB, max(8 * GB, _ceil_mul(peak_rss, 5, 4)))
        wall = pilot_wall_seconds(stage0_seconds)
    else:
        raise ValueError(f"unknown rule {rule!r}")
    soft = hard * 9 // 10
    address = max(12 * GIB, _ceil_mul(peak_vsz, 6, 5) if peak_vsz else 0)
    return Profile(hard, soft, address, wall)


def derive_or_fallback(
    peak_rss: int | None = None,
    peak_vsz: int | None = None,
    stage0_seconds: float | None = None,
    *,
    completed: bool = True,
    rule: str = "corrected",
) -> Profile:
    """Derive from one completed Stage 0, else return exactly the defaults.

    A lower-bound measurement may raise the conservative defaults but never
    lower them, and a censored (aborted, incomplete or partially recorded)
    measurement yields no profile at all: every missing input falls back to
    ``DEFAULT_PROFILE`` rather than mixing measured and default values.
    """
    if peak_rss is not None and peak_rss > 8 * GB:
        # The stop rule is independent of completion: an over-limit peak is
        # never turned into a profile.
        raise ValueError("Stage-0 peak above 8 GB: no pilot may be requested")
    if (not completed or peak_rss is None or peak_vsz is None
            or stage0_seconds is None or stage0_seconds > STAGE0_WALL_SECONDS):
        # A wall beyond the Stage-0 allowance is censored evidence: the runner
        # would have classified that run as ``wall_limit``, not success.
        return DEFAULT_PROFILE
    return derive_profile(peak_rss, peak_vsz, stage0_seconds, rule=rule)


def verify_input_identity(path: str | Path, expected_sha256: str | None = None) -> str:
    """Hash one input file and enforce the grant's exact-input precondition.

    Returns the actual sha256.  Raises ``ValueError`` for a missing file, a
    malformed expectation or a mismatch, so a caller can refuse to launch
    before creating any output or touching any arm.
    """
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"input is not a regular file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    actual = digest.hexdigest()
    if expected_sha256 is not None:
        expected = expected_sha256.strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            raise ValueError(f"expected sha256 is not 64 hex characters: {expected_sha256!r}")
        if actual != expected:
            raise ValueError(
                f"input identity mismatch: {path} is {actual}, expected {expected}"
            )
    return actual


# ---------------------------------------------------------------------------
# Process-tree sampling
# ---------------------------------------------------------------------------

def _proc_status(pid: int) -> tuple[int, int, int] | None:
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


def _child_pids(pid: int) -> list[int]:
    """Direct child processes from procfs (cheap: no whole-/proc scan)."""
    try:
        text = Path(f"/proc/{pid}/task/{pid}/children").read_text()
    except (FileNotFoundError, ProcessLookupError, PermissionError):
        return []
    return [int(x) for x in text.split()]


def process_tree(root_pid: int) -> dict[int, tuple[int, int]]:
    """Map pid -> (rss, vsz) for root_pid and all live descendants."""
    result: dict[int, tuple[int, int]] = {}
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


def tree_totals(root_pid: int) -> tuple[int, int, int]:
    tree = process_tree(root_pid)
    return sum(r for r, _v in tree.values()), sum(v for _r, v in tree.values()), len(tree)


# ---------------------------------------------------------------------------
# Idle gate: never disturb a running PX arm
# ---------------------------------------------------------------------------

def _podman_run_active() -> bool:
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            argv = Path(f"/proc/{entry}/cmdline").read_bytes().split(b"\0")
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
        joined = b" ".join(argv)
        if (b"podman" in joined and b" run " in joined + b" "
                and (b"ivanka-p1-pilot" in joined or b"px-" in joined)):
            return True
    return False


def _global_lock_held(path: Path = PX_GLOBAL_LOCK) -> bool | None:
    """Probe the shared worker lock without leaving it held; None if absent."""
    import fcntl

    if not path.exists():
        return None
    with path.open("rb") as handle:
        try:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return False


def px_idle(path: Path = PX_GLOBAL_LOCK) -> tuple[bool, str]:
    """True only when no PX arm or worker lock is active."""
    if _podman_run_active():
        return False, "a podman PX arm is running"
    held = _global_lock_held(path)
    if held:
        return False, f"global worker lock is held: {path}"
    if held is None:
        return True, f"no PX arm found (lock file absent: {path})"
    return True, "no PX arm and global worker lock free"


# ---------------------------------------------------------------------------
# Bounded run
# ---------------------------------------------------------------------------

def _child_setup(address_space: int) -> Callable[[], None]:
    def setup() -> None:
        import resource

        os.setsid()
        if address_space:
            resource.setrlimit(resource.RLIMIT_AS, (address_space, address_space))
    return setup


def _terminate_group(pid: int, grace: float = 2.0) -> None:
    """Terminate the child's process group, never a bare unrelated pid."""
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(pid, sig)
        except ProcessLookupError:
            return
        deadline = time.monotonic() + grace
        while time.monotonic() < deadline:
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return
            time.sleep(0.02)
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _reap_group(pid: int, grace: float = 2.0) -> None:
    """Terminate descendants left in the child's process group after it exits.

    A successful root exit does not imply that its descendants exited: a
    daemonizing grandchild would otherwise outlive the measurement.  This runs
    after the root has been reaped, so the ordinary empty group returns
    immediately and only a real survivor pays the termination grace.
    """
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return
    _terminate_group(pid, grace)


def run_bounded(
    argv: Sequence[str],
    profile: Profile,
    out_dir: Path,
    *,
    sampler_interval: float = 0.02,
    cwd: str | Path | None = None,
    env: Mapping[str, str] | None = None,
    idle_check: Callable[[], tuple[bool, str]] | None = None,
    input_identity: Mapping[str, object] | None = None,
    require_realizable_wall: bool = False,
    require_realizable_rss: bool = False,
) -> dict:
    """Run one command under the profile; never retries.

    On a host only two guards are enforceable: the inherited ``RLIMIT_AS``
    and the sampled process-tree RSS soft limit.  ``hard_limit`` is recorded
    policy evidence for the cgroup-enforced pilot; this runner starts no
    container and cannot program a cgroup.

    ``require_realizable_wall`` is for pilot profiles: it refuses a wall the
    benchmark watchdog would silently clamp (see ``realizable_wall_seconds``).
    ``require_realizable_rss`` is the same fail-closed check for the memory
    bounds: the watchdog clamps every requested RSS limit to its policy
    ceiling, so a profile whose hard *or* soft limit is above that ceiling
    would be silently narrowed (see ``realizable_rss_bytes``).  Stage-0 host
    measurements may legitimately exceed either clamp because the watchdog
    does not supervise them, so both checks are opt-in.

    Returns the measure record.  Raises RuntimeError if the idle gate
    refuses, so no measurement can start next to a running PX arm.
    """
    if require_realizable_wall and profile.wall_seconds > WATCHDOG_WALL_CLAMP_SECONDS:
        raise ValueError(
            f"requested wall {profile.wall_seconds} s exceeds the watchdog clamp "
            f"{WATCHDOG_WALL_CLAMP_SECONDS} s; the pilot would be cut short"
        )
    if require_realizable_rss and (
        profile.hard_limit > WATCHDOG_RSS_CLAMP_BYTES
        or profile.soft_limit > WATCHDOG_RSS_CLAMP_BYTES
    ):
        raise ValueError(
            f"requested RSS bounds H={profile.hard_limit} B / "
            f"soft={profile.soft_limit} B exceed the watchdog RSS ceiling "
            f"{WATCHDOG_RSS_CLAMP_BYTES} B; the pilot would be silently narrowed"
        )
    if idle_check is not None:
        idle, reason = idle_check()
        if not idle:
            raise RuntimeError(f"refusing to run next to an active PX arm: {reason}")
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    status_path = out_dir / "status.jsonl"
    started = time.monotonic()
    argv = [str(a) for a in argv]
    stdout_file = (out_dir / "stdout.log").open("wb")
    try:
        child = subprocess.Popen(
            argv,
            cwd=cwd,
            env=dict(env) if env is not None else None,
            preexec_fn=_child_setup(profile.address_space),
            stdout=stdout_file,
            stderr=subprocess.STDOUT,
        )
    except BaseException:
        stdout_file.close()
        raise
    peak_rss = peak_vsz = 0
    peak_tree = 0
    samples = 0
    trip: str | None = None
    child_rusage = None
    try:
        with status_path.open("w") as status:
            while True:
                rss, vsz, count = tree_totals(child.pid)
                peak_rss, peak_vsz, peak_tree = max(peak_rss, rss), max(peak_vsz, vsz), max(peak_tree, count)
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
                # Reap with wait4 so the rusage belongs to THIS child.
                # RUSAGE_CHILDREN.ru_maxrss is a high-water mark over every
                # child this process ever reaped, so a second bounded run in
                # the same interpreter would otherwise inherit the first
                # run's peak and overstate its own.
                waited, wait_status, wait_usage = os.wait4(child.pid, os.WNOHANG)
                if waited == child.pid:
                    child.returncode = os.waitstatus_to_exitcode(wait_status)
                    child_rusage = wait_usage
                    break
                time.sleep(sampler_interval)
    finally:
        try:
            # On a trip or any interrupted caller, never leave the tree running.
            if child.returncode is None:
                waited, wait_status, wait_usage = os.wait4(child.pid, os.WNOHANG)
                if waited == child.pid:
                    child.returncode = os.waitstatus_to_exitcode(wait_status)
                    child_rusage = wait_usage
            if child.returncode is None:
                _terminate_group(child.pid)
                _waited, wait_status, wait_usage = os.wait4(child.pid, 0)
                child.returncode = os.waitstatus_to_exitcode(wait_status)
                child_rusage = wait_usage
            # The root is reaped now: only a lingering descendant keeps the
            # process group alive, and it is still owned by this run.
            _reap_group(child.pid)
        finally:
            stdout_file.close()
    exit_code = child.returncode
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
        # Per-child rusage from wait4 (kilobytes -> bytes), not the
        # process-wide RUSAGE_CHILDREN high-water mark.
        "child_ru_maxrss_bytes": (
            child_rusage.ru_maxrss * 1024 if child_rusage is not None else 0
        ),
        # The runner enforces the requested wall, but a benchmark pilot is
        # additionally clamped by the watchdog.  Record both so a measure
        # record can never overstate the wall a pilot would really receive.
        "watchdog_wall_clamp_seconds": WATCHDOG_WALL_CLAMP_SECONDS,
        "effective_watchdog_wall_seconds": profile.realizable_wall_seconds(),
        "wall_clamped_by_watchdog": (
            profile.wall_seconds > WATCHDOG_WALL_CLAMP_SECONDS
        ),
        # The same policy ceiling applies to the RSS limit, so a measure
        # record can never overstate the memory bound a pilot would receive.
        "watchdog_rss_clamp_bytes": WATCHDOG_RSS_CLAMP_BYTES,
        "effective_watchdog_rss_bytes": profile.realizable_rss_bytes(),
        "rss_clamped_by_watchdog": (
            profile.hard_limit > WATCHDOG_RSS_CLAMP_BYTES
        ),
    }
    if input_identity is not None:
        record["input_identity"] = dict(input_identity)
    (out_dir / "measure.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def _human(value: int) -> str:
    return f"{value} ({value / GIB:.3f} GiB)"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)

    derive = sub.add_parser("derive", help="derive a pilot profile from Stage 0")
    derive.add_argument("--peak-rss", type=int, required=True)
    derive.add_argument("--peak-vsz", type=int)
    derive.add_argument("--stage0-seconds", type=float)
    derive.add_argument("--rule", choices=("orig", "corrected"), default="corrected")

    for name in ("run", "stage0"):
        run = sub.add_parser(name, help="run one command under bounds")
        stage0 = name == "stage0"
        run.add_argument("--out", type=Path, required=True)
        run.add_argument("--soft-limit", type=int,
                         default=STAGE0_RSS_GUARD if stage0 else DEFAULT_SOFT_LIMIT)
        run.add_argument("--hard-limit", type=int,
                         default=STAGE0_RSS_GUARD + 1 if stage0 else DEFAULT_HARD_LIMIT)
        run.add_argument("--address-space", type=int,
                         default=STAGE0_ADDRESS_SPACE if stage0 else DEFAULT_ADDRESS_SPACE)
        run.add_argument("--wall-seconds", type=int,
                         default=STAGE0_WALL_SECONDS if stage0 else DEFAULT_WALL_SECONDS)
        run.add_argument("--sampler-interval", type=float, default=0.02)
        run.add_argument("--no-idle-gate", action="store_true")
        run.add_argument("--require-realizable-wall", action="store_true",
                         help="refuse a wall the benchmark watchdog would clamp")
        run.add_argument("--require-realizable-rss", action="store_true",
                         help="refuse RSS bounds the benchmark watchdog would clamp")
        run.add_argument("--input", type=Path,
                         help="input file whose identity the grant binds")
        run.add_argument("--expected-input-sha256",
                         help="refuse to start unless --input has this sha256")
        run.add_argument("command", nargs=argparse.REMAINDER)

    args = parser.parse_args(argv)
    if args.command == "derive":
        profile = derive_profile(args.peak_rss, args.peak_vsz, args.stage0_seconds,
                                 rule=args.rule)
        print(json.dumps({
            "rule": args.rule,
            "profile": profile.as_dict(),
            "watchdog_wall_clamp_seconds": WATCHDOG_WALL_CLAMP_SECONDS,
            "effective_watchdog_wall_seconds": profile.realizable_wall_seconds(),
            "wall_clamped_by_watchdog": (
                profile.wall_seconds > WATCHDOG_WALL_CLAMP_SECONDS
            ),
            "watchdog_rss_clamp_bytes": WATCHDOG_RSS_CLAMP_BYTES,
            "effective_watchdog_rss_bytes": profile.realizable_rss_bytes(),
            "rss_clamped_by_watchdog": (
                profile.hard_limit > WATCHDOG_RSS_CLAMP_BYTES
            ),
        }, indent=2))
        return 0
    command = list(args.command)
    if command and command[0] == "--":
        command = command[1:]
    if not command:
        parser.error(f"{args.command} needs a command after --")
    identity = None
    if args.expected_input_sha256 is not None and args.input is None:
        parser.error("--expected-input-sha256 needs --input")
    if args.input is not None:
        try:
            actual = verify_input_identity(args.input, args.expected_input_sha256)
        except ValueError as exc:
            parser.error(str(exc))
        identity = {
            "path": str(args.input),
            "sha256": actual,
            "expected_sha256": args.expected_input_sha256,
            "verified": args.expected_input_sha256 is not None,
        }
    profile = Profile(args.hard_limit, args.soft_limit,
                      args.address_space, args.wall_seconds)
    try:
        record = run_bounded(
            command, profile, args.out,
            sampler_interval=args.sampler_interval,
            idle_check=None if args.no_idle_gate else px_idle,
            input_identity=identity,
            require_realizable_wall=args.require_realizable_wall,
            require_realizable_rss=args.require_realizable_rss,
        )
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
