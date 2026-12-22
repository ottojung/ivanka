#!/usr/bin/env python3
"""Blind benchmark entrypoint (Intent 027, milestone 2): metrics only, never sequences.

Runs inside the blind image, in a sandbox with no network:

    python3 /opt/ivanka-blind/run.py /input /output

Each folder under /input is one sample: exactly one *R1*.fastq.gz, exactly
one *R2*.fastq.gz and, optionally, project_code.txt with the MiCall project
code. For every sample the frozen MiCall de novo pipeline runs twice, once
with IVA and once with Ivanka at the same assembler boundary. The only output
is /output/metrics.jsonl: per sample and arm, the exit code, wall seconds,
sampled process-tree peak RSS, and the best final MAX consensus local
alignment score against the fixed 33-reference panel, with the consensus
count and the aligned consensus length. No sequence, file name, folder name,
reference name or log text is written. Work folders are deleted after scoring.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

SCHEMA = "ivanka.blind.metrics.v1"
ARMS = ("iva", "ivanka")
TIMEOUT_SECONDS = 2400  # The benchmark's per-arm safety timeout.
PANEL_SHA256 = "018f6ab2e28a6abbbc2ba9dbaa522a42c8c45531276530a8956489f8e21cc4a8"
STATUSES = ("success", "failed", "timeout", "no_consensus")
HERE = Path(__file__).resolve().parent


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def samples(root):
    """Sorted (folder, R1, R2, project code or None); refuses ambiguous folders."""
    found = []
    for folder in sorted(p for p in Path(root).iterdir() if p.is_dir()):
        r1 = sorted(folder.glob("*R1*.fastq.gz"))
        r2 = sorted(folder.glob("*R2*.fastq.gz"))
        if len(r1) != 1 or len(r2) != 1:
            raise ValueError("each sample folder needs exactly one R1 and one R2 FASTQ.gz")
        code = folder / "project_code.txt"
        project = code.read_text().strip() if code.is_file() else None
        found.append((folder, r1[0], r2[0], project or None))
    return found


def tree_rss(root_pid):
    """Resident bytes of a process and all its descendants, from /proc."""
    parent, rss = {}, {}
    page = os.sysconf("SC_PAGE_SIZE")
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            stat = Path(f"/proc/{entry}/stat").read_text()
            fields = stat[stat.rindex(")") + 2:].split()
            parent[int(entry)] = int(fields[1])
            rss[int(entry)] = int(Path(f"/proc/{entry}/statm").read_text().split()[1]) * page
        except (OSError, ValueError, IndexError):
            continue
    total, stack = 0, [root_pid]
    while stack:
        pid = stack.pop()
        total += rss.get(pid, 0)
        stack.extend(child for child, up in parent.items() if up == pid)
    return total


def run_arm(arm, r1, r2, project, work, timeout=TIMEOUT_SECONDS):
    # The open benchmark's options (p1_bounded_pilot_runner.build_command):
    # --all_projects keeps the HLA-B seed, which frozen MiCall otherwise skips.
    bad_cycles = Path(work) / "bad_cycles.csv"
    bad_cycles.write_text("tile,cycle\n")
    command = ["micall", "analyze", "sample", str(r1), str(r2), str(work),
               "--denovo", "--keep_scratch", "--bad_cycles_csv", str(bad_cycles),
               "--all_projects"]
    if project:
        command += ["--project_code", project]
    env = {**os.environ, "IVANKA_BLIND_ARM": arm}
    start = time.monotonic()
    with open(os.devnull, "wb") as quiet:
        process = subprocess.Popen(command, stdout=quiet, stderr=quiet, env=env)
        peak, status = 0, None
        while process.poll() is None:
            peak = max(peak, tree_rss(process.pid))
            if time.monotonic() - start > timeout:
                process.kill()
                process.wait()
                status = "timeout"
                break
            time.sleep(0.5)
    seconds = time.monotonic() - start
    code = process.returncode
    return {"exit_code": code, "seconds": round(seconds, 3), "peak_rss_bytes": peak,
            "status": status or ("success" if code == 0 else "failed")}


def score(work, panel):
    sys.path.insert(0, str(HERE))
    from project_references import final_max_sequences
    from reference_panel import best_panel_alignment
    sequences = final_max_sequences(work)
    if not sequences:
        return {"status": "no_consensus", "score": None, "consensus_count": 0,
                "aligned_consensus_length": None}
    best = best_panel_alignment(sequences, panel)
    return {"score": best["score"], "consensus_count": best["contig_count"],
            "aligned_consensus_length": best["contig_length"]}


def panel():
    import importlib.resources
    sys.path.insert(0, str(HERE))
    from reference_panel import build_reference_panel, panel_sha256
    projects = json.loads(importlib.resources.files("micall").joinpath("projects.json").read_bytes())
    # The benchmark's hxb2.fasta is this MiCall seed reference.
    hxb2 = "".join(projects["regions"]["HIV1-B-FR-K03455-seed"]["reference"])
    references = build_reference_panel(projects, hxb2)
    if panel_sha256(references) != PANEL_SHA256:
        raise RuntimeError("the reference panel differs from the frozen 33-reference panel")
    return references


def metrics_only(record):
    """Reject any value that could carry sequence, names or free text."""
    def check(value):
        if isinstance(value, dict):
            for key, item in value.items():
                if not isinstance(key, str) or not key.replace("_", "").isalnum():
                    raise ValueError("unexpected metrics key")
                check(item)
        elif isinstance(value, str):
            hexdigest = len(value) == 64 and set(value) <= set("0123456789abcdef")
            if value not in (SCHEMA, *STATUSES, *ARMS) and not hexdigest:
                raise ValueError("metrics may hold only numbers, digests and status words")
        elif value is not None and not isinstance(value, (bool, int, float)):
            raise ValueError("unexpected metrics value")
    check(record)
    return record


def keep_consensus(work, out, index, arm):
    """Open cohorts only: copy MiCall's final consensus table out for truth scoring."""
    sys.path.insert(0, str(HERE))
    from compressed_tables import find_table
    table = find_table(work / "conseq.csv", work / "scratch" / "conseq.csv")
    if table is not None and Path(table).is_file():
        target = out / "consensus" / f"{index}-{arm}.conseq.csv"
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(table, target)


def main(argv):
    # --keep-consensus also writes each final consensus table. It exists for
    # open synthetic cohorts and must never be used on blind samples.
    keep = "--keep-consensus" in argv
    argv = [a for a in argv if a != "--keep-consensus"]
    source, out = Path(argv[1]), Path(argv[2])
    references = panel()
    scratch = Path(os.environ.get("TMPDIR", "/tmp")) / "ivanka-blind-work"
    with (out / "metrics.jsonl").open("a") as metrics:
        for index, (_, r1, r2, project) in enumerate(samples(source)):
            record = {"schema": SCHEMA, "sample": index,
                      "r1_sha256": sha256(r1), "r2_sha256": sha256(r2)}
            for arm in ARMS:
                work = scratch / f"{index}-{arm}"
                shutil.rmtree(work, ignore_errors=True)
                work.mkdir(parents=True)
                result = run_arm(arm, r1, r2, project, work)
                if result["status"] == "success":
                    result.update(score(work, references))
                    if keep:
                        keep_consensus(work, out, index, arm)
                shutil.rmtree(work, ignore_errors=True)
                record[arm] = result
            metrics.write(json.dumps(metrics_only(record), sort_keys=True) + "\n")
            metrics.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
