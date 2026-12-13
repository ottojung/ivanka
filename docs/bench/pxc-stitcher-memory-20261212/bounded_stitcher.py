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
measured peak above the 8 GB stop is always rejected.  ``verify_input_identity``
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

from cgroup_scope import CgroupError, CgroupScope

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
# The benchmark watchdog clamps every requested wall to its operator-owned
# ceiling (benchmarks/fail_closed_guard/watchdog.py, MAX_WALL_SECONDS).  A
# grant above the configured ceiling is not realizable, so a profile must
# report its effective wall, not only the requested one.  The ordinary
# ceiling stays the 2,400 s arm budget; a named pilot grant may raise it up to
# the reviewed maximum.
WATCHDOG_WALL_CLAMP_SECONDS = 2400
WATCHDOG_WALL_MAX_SECONDS = 5400
# Stage-0 measured the 544-contig PX-H292 combined stitcher input; the
# pilot's combined contigs must hash to the same value (REVISED_PARAMETER_RULES
# section 2 grant precondition).
PX_H292_COMBINED_CONTIGS_SHA256 = (
    "088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61"
)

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
        if (isinstance(watchdog_clamp, bool)
                or not isinstance(watchdog_clamp, int)
                or watchdog_clamp <= 0
                or watchdog_clamp > WATCHDOG_WALL_MAX_SECONDS):
            raise ValueError("watchdog_clamp must be within (0, reviewed maximum]")
        return min(self.wall_seconds, watchdog_clamp)

    def wall_realizable(
        self, watchdog_clamp: int = WATCHDOG_WALL_CLAMP_SECONDS
    ) -> bool:
        """True only when the watchdog would enforce the full requested wall."""
        return self.wall_seconds <= self.realizable_wall_seconds(watchdog_clamp)


# Conservative defaults used when Stage 0 was not run, did not complete, or is
# missing any of P/V/S0 (REVISED_PARAMETER_RULES.md section 2).  A censored
# measurement must never produce a partial profile.
DEFAULT_PROFILE = Profile(8 * GB, 72 * 100_000_000, 16 * GIB, 3600)


def _ceil_mul(value: int, numerator: int, denominator: int) -> int:
    return -(-value * numerator // denominator)


def _ceil_1_1_seconds(seconds: float) -> int:
    """ceil(1.1 * seconds), evaluated exactly at millisecond precision.

    Stage-0 wall times are fractional; truncating them before multiplying
    under-predicts the pilot wall by up to one second.
    """
    millis = int(round(seconds * 1000))
    if millis < 0:
        raise ValueError("stage0_seconds must be non-negative")
    return -(-millis * 11 // 10000)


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
    if peak_vsz is not None and peak_vsz <= 0:
        raise ValueError("peak_vsz must be positive when measured")
    if rule == "orig":
        hard = min(10 * GB, max(6 * GB, _ceil_mul(peak_rss, 5, 4)))
        wall = 3600
    elif rule == "corrected":
        if stage0_seconds is None:
            raise ValueError("corrected rule needs the Stage-0 wall time")
        hard = min(10 * GB, max(8 * GB, _ceil_mul(peak_rss, 5, 4)))
        wall = max(3600, _ceil_1_1_seconds(stage0_seconds) + DOWNSTREAM_RESERVE_SECONDS)
    else:
        raise ValueError(f"unknown rule {rule!r}")
    soft = hard * 9 // 10
    address = max(12 * GIB, _ceil_mul(peak_vsz, 6, 5) if peak_vsz is not None else 0)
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
    measurement yields no profile at all: every missing input, including a
    non-positive address space, falls back to ``DEFAULT_PROFILE`` rather than
    mixing measured and default values.
    """
    if peak_rss is not None and peak_rss > 8 * GB:
        # The stop rule is independent of completion: an over-limit peak is
        # never turned into a profile.
        raise ValueError("Stage-0 peak above 8 GB: no pilot may be requested")
    if (not completed or peak_rss is None or not peak_vsz
            or stage0_seconds is None):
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


@dataclass(frozen=True)
class PilotGrant:
    """One named memory-pilot grant: profile, exact input and wall ceiling.

    A grant is only executable when the watchdog's operator-owned ceiling
    actually covers its requested wall.  Without that ceiling the watchdog
    tears the arm down at the ordinary budget, so the grant would promise a
    wall it can never enforce.
    """

    profile: Profile
    input_sha256: str
    watchdog_wall_ceiling: int = WATCHDOG_WALL_CLAMP_SECONDS

    def validate(self) -> dict:
        expected = str(self.input_sha256).strip().lower()
        if len(expected) != 64 or any(c not in "0123456789abcdef" for c in expected):
            raise ValueError(f"grant input is not 64 hex characters: {self.input_sha256!r}")
        effective = self.profile.realizable_wall_seconds(self.watchdog_wall_ceiling)
        if effective != self.profile.wall_seconds:
            raise ValueError(
                "grant wall is not realizable: requested "
                f"{self.profile.wall_seconds}s, watchdog ceiling "
                f"{self.watchdog_wall_ceiling}s"
            )
        return {
            "requested_wall_seconds": self.profile.wall_seconds,
            "watchdog_wall_ceiling_seconds": self.watchdog_wall_ceiling,
            "effective_wall_seconds": effective,
            "input_sha256": expected,
            "profile": self.profile.as_dict(),
        }

    def bind(self, path: str | Path) -> dict:
        """Validate the grant and bind it to one exact input file."""
        plan = self.validate()
        actual = verify_input_identity(path, plan["input_sha256"])
        return {**plan, "input_path": str(path), "input_verified": True,
                "input_actual_sha256": actual}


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

def _child_setup(address_space: int,
                 cgroup_path: Path | None = None) -> Callable[[], None]:
    def setup() -> None:
        import resource

        os.setsid()
        if cgroup_path is not None:
            # Charge this child (and only this child) before it execs, so no
            # allocation of the measured command escapes the kernel limit.
            (cgroup_path / "cgroup.procs").write_text(str(os.getpid()) + "\n")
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
    cgroup: CgroupScope | None = None,
) -> dict:
    """Run one command under the profile; never retries.

    On a host only two guards are enforceable: the inherited ``RLIMIT_AS``
    and the sampled process-tree RSS soft limit.  When ``cgroup`` is given
    the caller has already created one fresh, empty scope; the child is
    charged to it before exec, so ``hard_limit`` is also enforced by the
    kernel and ``memory.peak``/``memory.events`` are recorded.  The scope is
    removed after the child exits.
    """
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
            preexec_fn=_child_setup(profile.address_space,
                                    cgroup.path if cgroup is not None else None),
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
                if child.poll() is not None:
                    break
                time.sleep(sampler_interval)
    finally:
        # On a trip or any interrupted caller, never leave the tree running.
        if child.poll() is None:
            _terminate_group(child.pid)
        exit_code = child.wait()
        stdout_file.close()
    elapsed = time.monotonic() - started
    cgroup_record = None
    cgroup_cleanup_error = None
    if cgroup is not None:
        events = cgroup.events()
        cgroup_record = {
            "path": str(cgroup.path),
            "memory_max": cgroup.memory_max,
            "memory_swap_max": cgroup.memory_swap_max,
            "memory_peak_bytes": cgroup.peak(),
            "memory_events": events,
            "parent_at_start": cgroup.parent,
        }
        try:
            cgroup.close()
        except CgroupError as exc:
            # Keep the measurement even when the empty scope cannot be removed;
            # the populated path is reported after measure.json is durable.
            cgroup_cleanup_error = str(exc)
            cgroup_record["cleanup_error"] = cgroup_cleanup_error
    if trip == "soft_limit":
        classification = "soft_limit"
    elif trip == "wall_limit":
        classification = "wall_limit"
    elif cgroup_record is not None and cgroup_record["memory_events"].get(
            "oom_kill", 0) > 0:
        classification = "cgroup_oom"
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
    if input_identity is not None:
        record["input_identity"] = dict(input_identity)
    if cgroup_record is not None:
        sampled = record["sampled_tree_peak_rss_bytes"]
        peak = cgroup_record["memory_peak_bytes"]
        record["cgroup"] = {
            **cgroup_record,
            "sampled_over_cgroup": (
                round(sampled / peak, 6) if peak else None),
        }
    (out_dir / "measure.json").write_text(json.dumps(record, indent=2) + "\n")
    if cgroup_cleanup_error is not None:
        raise CgroupError(cgroup_cleanup_error)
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
    derive.add_argument("--watchdog-wall-ceiling", type=int,
                        default=WATCHDOG_WALL_CLAMP_SECONDS,
                        help="operator-owned watchdog ceiling (ordinary 2400)")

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
        run.add_argument("--watchdog-wall-ceiling", type=int, default=None,
                         help="refuse to start when the requested wall exceeds "
                              "this operator-owned ceiling")
        run.add_argument("--cgroup", type=Path,
                         help="exact fresh child cgroup path to create and remove")
        run.add_argument("--cgroup-memory-max", type=int,
                         help="kernel memory.max (default: the hard limit)")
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
            "watchdog_wall_clamp_seconds": args.watchdog_wall_ceiling,
            "effective_watchdog_wall_seconds": profile.realizable_wall_seconds(
                args.watchdog_wall_ceiling),
            "wall_realizable": profile.wall_realizable(
                args.watchdog_wall_ceiling),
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
    if args.watchdog_wall_ceiling is not None:
        try:
            realizable = profile.wall_realizable(args.watchdog_wall_ceiling)
        except ValueError as exc:
            parser.error(str(exc))
        if not realizable:
            parser.error(
                f"requested wall {profile.wall_seconds}s exceeds the watchdog "
                f"ceiling {args.watchdog_wall_ceiling}s")
    scope = None
    if args.cgroup is not None:
        try:
            scope = CgroupScope(args.cgroup).create(
                args.cgroup_memory_max or args.hard_limit)
        except CgroupError as exc:
            parser.error(str(exc))
    try:
        record = run_bounded(
            command, profile, args.out,
            sampler_interval=args.sampler_interval,
            idle_check=None if args.no_idle_gate else px_idle,
            input_identity=identity,
            cgroup=scope,
        )
    finally:
        # run_bounded removes the scope on every completed path; this covers
        # a refusal or an exception before the child was launched.
        if scope is not None and scope.created:
            try:
                scope.close(force_empty=False)
            except CgroupError:
                pass
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
