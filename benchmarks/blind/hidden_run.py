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

Grants follow Intent 025 and are classified as p1_sanctioned_retry does: a
measured outcome or an assembler failure stands; a harness fault counts for
nothing, stops the whole run (rule 7) and is reissued when the same command
runs again; an arm with five harness faults is infrastructure_unavailable.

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
from benchmarks.expanded.p1_full464_controller import PINS
from benchmarks.expanded.p1_physical_score import completed_ram_origin
from benchmarks.expanded.p1_sanctioned_retry import ASSEMBLER_FAILURES, SIGKILL_EXITS
from benchmarks.fail_closed_guard import lease as guard_lease
from benchmarks.fail_closed_guard import p1_harness
from benchmarks.fail_closed_guard import stop as guard_stop
from benchmarks.fail_closed_guard import teardown as guard_teardown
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
    if all((reads / n).is_file() for n in ("R1.fastq.gz", "R2.fastq.gz")):
        if [sha256(reads / "R1.fastq.gz"), sha256(reads / "R2.fastq.gz")] != [sha256(r1), sha256(r2)]:
            raise ValueError("a staged sample differs from its input")
        return  # resuming a stopped run
    reads.mkdir(parents=True)
    for source, name in ((r1, "R1.fastq.gz"), (r2, "R2.fastq.gz")):
        source = Path(source).resolve()  # the container sees no host symlink target
        try:
            os.link(source, reads / name)
        except OSError:
            (reads / name).write_bytes(Path(source).read_bytes())


def _accounting(record):
    accounting = record.get("kernel_accounting") or {}
    events = (accounting.get("cgroup") or {}).get("memory.events")
    counts = (dict(line.split() for line in events.splitlines() if len(line.split()) == 2)
              if isinstance(events, str) else None)
    return accounting.get("status"), counts


PODMAN_EXITS = (125, 126, 127)  # podman's own errors, not the assembler's


def outcome_class(record):
    """Intent 025 outcome class of one grant, as p1_sanctioned_retry derives it.

    An assembler failure needs the assembler's own cause: the 4 GB limit or
    the wall limit (seen by the guard), a kernel OOM kill, or a non-zero exit
    of an arm the guard watched to its end. Anything else is a harness fault.
    """
    if record.get("status") == "success":
        return "measured"
    error, guard_error, exit_code = record.get("error"), record.get("guard_error"), record.get("exit_code")
    status, counts = _accounting(record)
    if error in ASSEMBLER_FAILURES or (counts or {}).get("oom_kill", "0") != "0":
        return "assembler_failure"
    if guard_error is not None or exit_code in PODMAN_EXITS:
        return "harness_fault"  # the guard or podman failed; no assembler cause is shown
    if exit_code in SIGKILL_EXITS:
        # _external_kill: only complete accounting showing no OOM proves an outside kill.
        if status == "complete" and counts is not None and counts.get("oom_kill") == "0" \
                and counts.get("oom") == "0":
            return "harness_fault"
        return "assembler_failure"
    if type(exit_code) is int and exit_code != 0:
        return "assembler_failure"
    return "harness_fault"


class HarnessFault(Exception):
    """Intent 025 rule 7: a fail-closed fault stops the run until its cause is found."""


class Guard:
    """A private guard root with its own independent watchdog process."""

    def __init__(self, root, env):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.env = env
        self.graphroot = subprocess.check_output(
            ["podman", "info", "--format", "{{.Store.GraphRoot}}"], env=env, text=True).strip()
        self.lock = self.root / "guard.lock"
        self.leases = self.root  # the watchdog supervises the leases in its own root
        self.alive = self.root / ".watchdog-alive.json"
        self.controller = None
        self.process = None

    def recover(self):
        """Close the leases a stopped earlier run of this root left open.

        The root is private and one run holds controller.lock for its whole
        life, so a lease still active here belongs to a run that is gone (a
        machine restart kills it mid-grant). Its grant is already counted as
        interrupted (a harness fault). The same holds for a grant whose run
        stopped on its own at a startup abort (for example identity_lost when
        the container exited before the guard bound it): the guard records the
        abort and leaves the lease active, unreleased, for its owner.

        Each such lease is closed only with an exact-CID teardown proof: its
        container is removed if it is still there and then proven absent by
        inspect, and its owner STOP is retired through the guard's own audited
        path. The CID comes from the lease itself or its pinned cidfile, or,
        when the teardown already removed that file, from the guard's own
        startup-abort record for this lease, owner and cidfile. A lease with
        no CID from any of these stays open, and the watchdog then keeps the
        run fail-closed.
        """
        table = guard_lease.events(self.root)
        active = {key: event for key, event in guard_lease.latest(table).items()
                  if event.get("state") not in guard_lease.CLOSED}
        closed = []
        for key, event in sorted(active.items()):
            if event.get("mode") != "pilot":
                continue
            ident, owner = event.get("lease", key), guard_lease._owner_of(event)
            cid = guard_lease._cid_for(event) or _aborted_cid(table, ident, owner, event)
            if cid is None:
                continue
            proof = guard_teardown.stop_verified_cid(self.env, cid)
            stop_path = self.root / (owner.removeprefix("hidden-") + ".STOP")
            if guard_stop.is_armed(stop_path):
                # An unbound lease (no CID in its journal entry) is matched by owner.
                guard_stop.retire_stop(stop_path, proof, owner=owner, lease_root=self.root,
                                       cid=cid, lease_id=ident if event.get("cid") else None)
            else:
                guard_lease.release(self.root, ident, owner=owner, cid=cid, proof=proof)
            closed.append(ident)
        return closed

    def __enter__(self):
        self.controller = p1_harness.ExclusiveLock(self.root / "controller.lock")
        try:
            self.controller.__enter__()
        except GuardExceeded as exc:
            raise GuardExceeded("guard_root_in_use") from exc
        try:
            closed = self.recover()
        except BaseException:
            self.controller.__exit__()
            raise
        if closed:
            print(json.dumps({"recovered_leases": closed}), flush=True)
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
        if self.controller is not None:
            self.controller.__exit__()
            self.controller = None


def _aborted_cid(table, ident, owner, event):
    """The CID of the guard's own last startup-abort record for this lease, if proven."""
    found = None
    for record in table:
        if (record.get("event") == "startup_abort" and record.get("lease_id") == ident
                and record.get("owner") == owner and record.get("cidfile") == event.get("cidfile")):
            found = record
    if found is None or found.get("teardown_result") != "proven":
        return None
    cid = found.get("cid")
    if event.get("cid") is not None and cid != event.get("cid"):
        return None
    return cid if isinstance(cid, str) and guard_teardown.CID.fullmatch(cid) else None


def run_grant(case_dir, dest, arm, image, timer, env, guard, hashes):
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
    if record["status"] == "success":
        reads = Path(case_dir) / "reads"
        if [sha256(reads / "R1.fastq.gz"), sha256(reads / "R2.fastq.gz")] != hashes:
            record.update(status="failed", score=None, error="post_score_input_drift")
    record["outcome"] = outcome_class(record)
    atomic_json(dest / "grant.json", record)
    return record


def run_arm(case_dir, arm_dir, arm, image, timer, env, guard, hashes, grant=run_grant):
    """Issue grants under Intent 025; resumes after a stopped run.

    A measured outcome or an assembler failure counts. A harness fault counts
    for nothing: it is recorded and the whole run stops (rule 7), and running
    again resumes with the arm's next grant. After five harness faults the arm
    is infrastructure_unavailable (rule 5).
    """
    arm_dir = Path(arm_dir)
    grants, record = [], None
    for n in range(1, GRANTS + 1):
        folder = arm_dir / f"grant-{n}"
        if (folder / "grant.json").is_file():
            record = json.loads((folder / "grant.json").read_text())
        elif folder.exists():  # stopped before it sealed an outcome
            record = {"outcome": "harness_fault", "error": "interrupted_grant"}
        else:
            record = grant(case_dir, folder, arm, image, timer, env, guard, hashes)
            grants.append({"grant": n, "outcome": record["outcome"], "error": record.get("error")})
            if record["outcome"] == "harness_fault":
                if n == GRANTS:
                    _write(arm_dir, {"arm": arm, "image": image, "status": "missing", "score": None,
                                     "outcome": "infrastructure_unavailable", "counted_grant": None,
                                     "grants": _history(arm_dir)})
                    raise HarnessFault(f"{arm}: grant {n} ended in a harness fault; arm unavailable")
                _write(arm_dir, {"arm": arm, "image": image, "status": "missing", "score": None,
                                 "outcome": "harness_fault", "counted_grant": None,
                                 "grants": _history(arm_dir)})
                raise HarnessFault(f"{arm}: grant {n} ended in a harness fault")
            break
        if record["outcome"] != "harness_fault":
            break
    if record is not None and record["outcome"] != "harness_fault":
        case = {**record, "counted_grant": _history(arm_dir)[-1]["grant"]}
    else:
        case = {"arm": arm, "image": image, "status": "missing", "score": None,
                "outcome": "infrastructure_unavailable", "counted_grant": None}
    case["grants"] = _history(arm_dir)
    _write(arm_dir, case)
    return case


def _history(arm_dir):
    out = []
    for n in range(1, GRANTS + 1):
        folder = Path(arm_dir) / f"grant-{n}"
        if not folder.exists():
            break
        if (folder / "grant.json").is_file():
            r = json.loads((folder / "grant.json").read_text())
            out.append({"grant": n, "outcome": r["outcome"], "error": r.get("error")})
        else:
            out.append({"grant": n, "outcome": "harness_fault", "error": "interrupted_grant"})
    return out


def atomic_json(path, doc):
    """Write a seal whole or not at all, so a resume never reads half a record."""
    path = Path(path)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text(json.dumps(doc, indent=1, sort_keys=True, default=str))
    os.replace(temporary, path)


def _write(arm_dir, case):
    atomic_json(Path(arm_dir) / "case.json", case)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("samples", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--arm", action="append", required=True,
                        help="ARM=IMAGE_ID; arms: " + ", ".join(ARMS))
    parser.add_argument("--timer", type=Path, required=True,
                        help="the open in-container timer (its pinned bytes)")
    parser.add_argument("--storage-conf", type=Path,
                        help="podman storage.conf holding the images (default: the pinned benchmark store)")
    parser.add_argument("--engine-conf", type=Path,
                        help="containers.conf override (CONTAINERS_CONF_OVERRIDE), e.g. the cgroupfs "
                             "manager on a sandbox host whose delegated cgroup is a systemd scope")
    args = parser.parse_args()
    args.samples, args.out, args.timer = (p.resolve() for p in (args.samples, args.out, args.timer))
    if sha256(args.timer) != PINS["inside_container_timing.py"]:
        parser.error("the timer differs from the open benchmark's pinned timer")
    arms = dict(item.split("=", 1) for item in args.arm)
    if not set(arms) <= set(ARMS):
        parser.error("unknown arm")
    if args.storage_conf is None:
        env = runner.pinned_podman_env()
    else:
        env = {k: v for k, v in os.environ.items() if not k.startswith("CONTAINERS_")}
        env["CONTAINERS_STORAGE_CONF"] = str(args.storage_conf.resolve())
    if args.engine_conf is not None:
        env["CONTAINERS_CONF_OVERRIDE"] = str(args.engine_conf.resolve())
    args.out.mkdir(parents=True, exist_ok=True)
    try:
        with Guard(args.out / ".guard", env) as guard:
            for index, r1, r2 in samples(args.samples):
                case_dir = args.out / f"{index:04d}" / "case"
                stage(case_dir, r1, r2)
                hashes = [sha256(r1), sha256(r2)]
                (args.out / f"{index:04d}" / "input.json").write_text(json.dumps(
                    {"sample": index, "r1_sha256": hashes[0], "r2_sha256": hashes[1]}))
                for arm, image in arms.items():
                    case = run_arm(case_dir, args.out / f"{index:04d}" / arm, arm, image,
                                   args.timer, env, guard, hashes)
                    print(json.dumps({"sample": index, "arm": arm, "outcome": case["outcome"],
                                      "grants": len(case["grants"]), "score": case.get("score")}),
                          flush=True)
    except HarnessFault as exc:
        print(json.dumps({"stopped": str(exc), "resume": "fix the cause, then run the same command again"}),
              flush=True)
        raise SystemExit(3)

if __name__ == "__main__":
    main()
