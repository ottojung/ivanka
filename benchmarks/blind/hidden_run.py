"""Run hidden samples through the open benchmark's own images and command.

Blind test (Intent 027, milestone 2; founder decisions of 2026-12-21: hidden
samples meet the open requirements, on exactly the same podman images). Each
sample runs once per arm with the open campaign's exact MiCall command
(`p1_bounded_pilot_runner.build_command`), its peak RAM sampled from the
bound container tree with the open guard's own sampler, and its retired
instructions counted on the host by `benchmarks.kernel_accounting`. The final
MAX consensus is scored as an open physical row (`_physical_result`).

The open runner's leases, operator slots and watchdog schedule a shared host
and are not measurements; this runner runs one arm at a time instead.

    python -m benchmarks.blind.hidden_run SAMPLES OUT --arm iva=IMAGE_ID ...

SAMPLES holds one folder per sample with one *R1*.fastq.gz and one
*R2*.fastq.gz. OUT/<index>/<arm>/ keeps each arm's MiCall folder and
`case.json`; these stay on the sandbox host. Sample folders are numbered in
name order, so no name reaches the results.
"""
import argparse
import hashlib
import json
import os
import subprocess
import time
from pathlib import Path

from benchmarks.expanded import p1_bounded_pilot_runner as runner
from benchmarks.fail_closed_guard import binding, proc, tree
from benchmarks.fail_closed_guard.errors import GuardExceeded
from benchmarks.kernel_accounting import finish_spawn, measured_spawn
from benchmarks.kernel_accounting.public import values as kernel_values

ARMS = ("ivanka", "iva", "abyss", "haploflow", "megahit", "spades", "velvet")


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


def sample_peak(cid, env, child, interval=0.5):
    """Peak whole-container tree RSS until the launcher exits (guard sampler)."""
    peak, errors = None, 0
    while child.poll() is None:
        try:
            pid = binding.inspect_pid_if_live(cid, env)
            if pid is not None:
                table = proc.snapshot()
                members = tree.members(table, pid)
                rss = tree.rss_bytes(table, members, anchor_pid=pid)
                peak = rss if peak is None else max(peak, rss)
        except GuardExceeded:
            errors += 1
        time.sleep(interval)
    return peak, errors


def run_arm(case_dir, dest, arm, image, timer, env, spawn_timeout=60):
    """One arm on one staged sample; returns the arm record."""
    dest = Path(dest)
    dest.mkdir(parents=True)
    (dest / "bad_cycles.csv").write_text("tile,cycle\n")
    name = "ivanka-hidden-" + hashlib.sha256(f"{dest}:{image}:{time.time_ns()}".encode()).hexdigest()[:18]
    cidfile = dest.parent / f"{arm}.cid"
    command = runner.build_command(case_dir, dest, image, timer, name, cidfile)
    runner.assert_reference_blind(command)
    record = {"arm": arm, "image": image, "status": "failed", "score": None}
    with (dest.parent / f"{arm}.podman.log").open("wb") as log:
        child = measured_spawn(command, env=env, stdout=log, stderr=log)
        try:
            runner.wait_for_cidfile(cidfile, child, timeout=spawn_timeout)
            cid = cidfile.read_text().strip()
            record["peak_rss_bytes"], record["rss_sample_errors"] = sample_peak(cid, env, child)
        finally:
            child.wait()
            accounting = finish_spawn(child)
            # The open command has no --rm; the open runner removes the
            # container in its teardown, and so does this one.
            subprocess.run(["podman", "rm", "--ignore", name], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    record["exit_code"] = child.returncode
    if accounting is not None:
        record["kernel"] = kernel_values(accounting)
    try:
        runner._physical_result(dest, record, image)
    except Exception as exc:  # a failed arm is a result, as in the open runner
        record["error"] = f"{type(exc).__name__}: {exc}"
    (dest / "case.json").write_text(json.dumps(record, indent=1, sort_keys=True, default=str))
    return record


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
    for index, r1, r2 in samples(args.samples):
        case_dir = args.out / f"{index:04d}" / "case"
        stage(case_dir, r1, r2)
        (args.out / f"{index:04d}" / "input.json").write_text(json.dumps(
            {"sample": index, "r1_sha256": sha256(r1), "r2_sha256": sha256(r2)}))
        for arm, image in arms.items():
            record = run_arm(case_dir, args.out / f"{index:04d}" / arm, arm, image, args.timer, env)
            print(json.dumps({"sample": index, "arm": arm, "status": record["status"],
                              "score": record.get("score")}), flush=True)


if __name__ == "__main__":
    main()
