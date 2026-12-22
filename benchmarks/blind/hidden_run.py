"""Run hidden samples through the open benchmark's own images, command and guard.

Blind test (Intent 027, milestone 2; founder decisions of 2026-12-21: hidden
samples meet the open requirements, on exactly the same podman images). Each
arm runs with the open campaign's exact MiCall command
(`p1_bounded_pilot_runner.build_command`) under the open fail-closed guard
(`p1_harness.run_prospective` with its own independent watchdog, the 4 GB
whole-tree RSS limit and the contract wall limit), with retired instructions
counted on the host by `benchmarks.kernel_accounting`. The final MAX
consensus is scored as an open physical row (`_physical_result`), and peak
RAM counts only when the guard completed with a whole-tree sample
(`completed_ram_origin`), as in the open runner.

Grants follow Intent 025: a measured outcome or an assembler failure stands;
a harness fault counts for nothing and the arm is issued again on the same
terms, at most five grants, after which the arm is infrastructure_unavailable.

The open runner's operator slots and shared-host leases schedule a shared
host; here the guard's lock, lease and STOP files live in a private guard
root (OUT/.guard) and one arm runs at a time.

    python -m benchmarks.blind.hidden_run SAMPLES OUT --arm iva=IMAGE_ID ... \\
        [--storage-conf storage.conf]

SAMPLES holds one folder per sample with one *R1*.fastq.gz and one
*R2*.fastq.gz. OUT/<index>/<arm>/grant-<n>/ keeps each grant's MiCall folder
and OUT/<index>/<arm>/case.json the arm's counted outcome; these stay on the
sandbox host. Sample folders are numbered in name order, so no name reaches
the results.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from benchmarks.expanded.p1_physical_score import completed_ram_origin
from benchmarks.expanded.p1_sanctioned_retry import ASSEMBLER_FAILURES, SIGKILL_EXITS
from benchmarks.fail_closed_guard import p1_harness
from benchmarks.fail_closed_guard import stop as guard_stop
from benchmarks.fail_closed_guard.errors import GuardExceeded
from benchmarks.kernel_accounting import finish_spawn
from benchmarks.kernel_accounting.public import values as kernel_values

ARMS = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")
GRANTS = 5  # Intent 025 rule 5


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def samples(root):
    """(index, R1, R2) for each sample folder, in name order."""
    out = []
    for index, folder in enumerate(sorted(p for p in Path(root).iterdir() if p.is_dir())):
        r1 = sorted(folder.glob("*R1*.fastq.gz"))
        r2 = sorted(folder.glob("*R2*.fastq.gz"))
        if len(r1) != 1 or len(r2) != 1:
            raise ValueError(f"sample {index}: need exactly one R1 and one R2 FASTQ")
        out.append((index, r1[0], r2[0]))
    return out


def stage(case_dir, r1, r2):
    """The open runner's layout: reads/R1.fastq.gz and reads/R2.fastq.gz."""
    reads = Path(case_dir) / "reads"
    reads.mkdir(parents=True)
    for source, name in ((r1, "R1.fastq.gz"), (r2, "R2.fastq.gz")):
        source = Path(source).resolve()  # the container sees no host symlink target
        try:
            os.link(source, reads / name)
        except OSError:
            (reads / name).write_bytes(Path(source).read_bytes())


def _memory_events(record):
    events = ((record.get("kernel_accounting") or {}).get("cgroup") or {}).get("memory.events")
    if not isinstance(events, str):
        return None
    return dict(line.split() for line in events.splitlines() if len(line.split()) == 2)


def outcome_class(record):
    """Intent 025 outcome class of one grant, from its own record."""
    if record.get("status") == "success":
        return "measured"
    error, exit_code = record.get("error"), record.get("exit_code")
    events = _memory_events(record) or {}
    if error in ASSEMBLER_FAILURES or events.get("oom_kill", "0") != "0":
        return "assembler_failure"
    if exit_code in SIGKILL_EXITS:
        return "harness_fault"  # killed from outside; its own accounting shows no OOM kill
    if record.get("guard_error") is None and type(exit_code) is int and exit_code != 0:
        return "assembler_failure"
    return "harness_fault"


class Guard:
    """A private guard root with its own independent watchdog process."""

    def __init__(self, root, env):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.env = env
        self.graphroot = subprocess.check_output(
            ["podman", "info", "--format", "{{.Store.GraphRoot}}"], env=env, text=True).strip()
        self.lock = self.root / "guard.lock"
        self.leases = self.root / "leases"
        self.leases.mkdir(exist_ok=True)
        self.alive = self.root / ".watchdog-alive.json"
        self.process = None

    def __enter__(self):
        log = (self.root / "watchdog.log").open("ab")
        self.process = subprocess.Popen(
            [sys.executable, "-m", "benchmarks.fail_closed_guard.watchdog_cli",
             "--root", str(self.root), "--storage-conf", self.env["CONTAINERS_STORAGE_CONF"],
             "--graphroot", self.graphroot, "--stop", str(self.root / "WATCHDOG.STOP")],
            env={**os.environ, **self.env}, stdout=log, stderr=log)
        deadline = time.monotonic() + 120
        while True:
            try:
                p1_harness.require_watchdog_ready(path=self.alive, graphroot=self.graphroot)
                return self
            except GuardExceeded:
                if self.process.poll() is not None or time.monotonic() > deadline:
                    self.__exit__()
                    raise
                time.sleep(1)

    def __exit__(self, *exc):
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=30)


def run_grant(case_dir, dest, arm, image, timer, env, guard):
    """One grant of one arm under the open guard; returns its record."""
    dest = Path(dest)
    dest.mkdir(parents=True)
    (dest / "bad_cycles.csv").write_text("tile,cycle\n")
    name = "ivanka-hidden-" + hashlib.sha256(f"{dest}:{image}:{time.time_ns()}".encode()).hexdigest()[:18]
    owner = "hidden-" + name
    execution = runner.CaseExecution([], env, dest / "podman.log")

    def spawn(cidfile, spawn_env, *, resource_profile=None):
        command = runner.build_command(case_dir, dest, image, timer, name, cidfile)
        runner.assert_reference_blind(command)
        execution.command, execution.env = command, dict(spawn_env)
        return execution.spawn(cidfile, spawn_env, resource_profile=resource_profile)

    stop_path = guard.root / f"{name}.STOP"
    guard_stop.arm(stop_path, owner)
    record = {"arm": arm, "image": image, "status": "failed", "score": None, "exit_code": None}
    try:
        result = p1_harness.run_prospective(
            owner=owner, lease_root=str(guard.leases), stop_path=str(stop_path),
            disk_path=str(dest), spawn=spawn, env=env, lock_path=str(guard.lock),
            watchdog_path=str(guard.alive), watchdog_graphroot=guard.graphroot,
            limit=runner.MEMORY_BYTES, wall_seconds=runner.WALL_CAP_SECONDS,
            running=execution.running, measure=execution.measure)
        record["exit_code"] = execution.process.returncode
        info = result.get("result") or {}
        record["peak_sampled_rss_bytes"] = info.get("peak_rss")
        record["rss_sample_scope"] = info.get("rss_sample_scope")
        origin = completed_ram_origin(result)
        if origin is not None:
            record["ram_origin"] = origin
        runner._physical_result(dest, record, image)
    except GuardExceeded as exc:
        record["error"] = record["guard_error"] = exc.reason
    except Exception as exc:  # a scoring error after teardown keeps the arm failed
        record["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        execution.close()
        if execution.process is not None:
            record["exit_code"] = execution.process.returncode
        accounting = finish_spawn(execution.process)
        if accounting is not None:
            record["kernel_accounting"] = accounting
            record["kernel"] = kernel_values(accounting)
        # The open command has no --rm; remove the stopped container.
        subprocess.run(["podman", "rm", "--ignore", name], env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    record["outcome"] = outcome_class(record)
    (dest / "grant.json").write_text(json.dumps(record, indent=1, sort_keys=True, default=str))
    return record


def run_arm(case_dir, arm_dir, arm, image, timer, env, guard, grant=run_grant):
    """Issue grants under Intent 025 until one counts or the bound is reached."""
    arm_dir = Path(arm_dir)
    grants = []
    for n in range(1, GRANTS + 1):
        record = grant(case_dir, arm_dir / f"grant-{n}", arm, image, timer, env, guard)
        grants.append({"grant": n, "outcome": record["outcome"], "error": record.get("error")})
        if record["outcome"] != "harness_fault":
            case = {**record, "counted_grant": n}
            break
    else:
        case = {"arm": arm, "image": image, "status": "missing", "score": None,
                "outcome": "infrastructure_unavailable", "counted_grant": None}
    case["grants"] = grants
    (arm_dir / "case.json").write_text(json.dumps(case, indent=1, sort_keys=True, default=str))
    return case


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("samples", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--arm", action="append", required=True,
                        help="ARM=IMAGE_ID; arms: " + ", ".join(ARMS))
    parser.add_argument("--timer", type=Path, default=Path(runner.DEFAULT_TIMER))
    parser.add_argument("--storage-conf", type=Path,
                        help="podman storage.conf holding the images (default: the pinned benchmark store)")
    args = parser.parse_args()
    arms = dict(item.split("=", 1) for item in args.arm)
    if not set(arms) <= set(ARMS):
        parser.error("unknown arm")
    if args.storage_conf is None:
        env = runner.pinned_podman_env()
    else:
        env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
        env["CONTAINERS_STORAGE_CONF"] = str(args.storage_conf.resolve())
    args.out.mkdir(parents=True, exist_ok=True)
    with Guard(args.out / ".guard", env) as guard:
        for index, r1, r2 in samples(args.samples):
            case_dir = args.out / f"{index:04d}" / "case"
            stage(case_dir, r1, r2)
            (args.out / f"{index:04d}" / "input.json").write_text(json.dumps(
                {"sample": index, "r1_sha256": sha256(r1), "r2_sha256": sha256(r2)}))
            for arm, image in arms.items():
                case = run_arm(case_dir, args.out / f"{index:04d}" / arm, arm, image,
                               args.timer, env, guard)
                print(json.dumps({"sample": index, "arm": arm, "outcome": case["outcome"],
                                  "grants": len(case["grants"]), "score": case.get("score")}),
                      flush=True)


if __name__ == "__main__":
    main()
