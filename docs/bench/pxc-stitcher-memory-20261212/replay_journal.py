#!/usr/bin/env python3
"""Evaluate a retained bounded-run journal against a derived profile.

A fresh bounded run needs the exact input bytes, which are no longer retained
on this host.  The completed Stage-0 run's 20 ms status journal is the exact
execution trace of that input, so it can be replayed against the corrected
profile: did any sample exceed the soft RSS guard, the address-space bound,
the runner wall, or the watchdog's clamped wall?  The stitched output is
verified independently for correctness (hash, FASTA shape, contig count).

Replay is evidence about the recorded run, not a new execution; the report
says so explicitly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import bounded_stitcher as bs


def read_fasta(path: Path) -> tuple[int, int, list[str]]:
    headers, bases = 0, 0
    problems: list[str] = []
    for line_no, line in enumerate(path.read_text().splitlines(), 1):
        if line.startswith(">"):
            headers += 1
            if not line[1:].strip():
                problems.append(f"empty header at line {line_no}")
        elif line.strip():
            bases += len(line.strip())
        elif headers == 0:
            problems.append(f"sequence before first header at line {line_no}")
    if headers == 0:
        problems.append("no FASTA records (legitimate zero-contig output is valid)")
    return headers, bases, problems


def replay(journal: Path, profile: bs.Profile) -> dict:
    peak_rss = peak_vsz = 0
    first_rss_over_w = first_vsz_over_a = first_over_runner_wall = None
    first_over_watchdog_wall = None
    samples = 0
    last_t = 0.0
    with journal.open() as handle:
        for line in handle:
            row = json.loads(line)
            t = float(row["t"])
            last_t = t
            samples += 1
            peak_rss = max(peak_rss, int(row["tree_rss"]))
            peak_vsz = max(peak_vsz, int(row["tree_vsz"]))
            if first_rss_over_w is None and peak_rss > profile.soft_limit:
                first_rss_over_w = t
            if first_vsz_over_a is None and peak_vsz > profile.address_space:
                first_vsz_over_a = t
            if first_over_runner_wall is None and t > profile.wall_seconds:
                first_over_runner_wall = t
            if first_over_watchdog_wall is None and t > profile.realizable_wall_seconds():
                first_over_watchdog_wall = t
    return {
        "journal": str(journal),
        "samples": samples,
        "last_t": last_t,
        "peak_tree_rss": peak_rss,
        "peak_tree_vsz": peak_vsz,
        "profile": profile.as_dict(),
        "runner_wall_seconds": profile.wall_seconds,
        "watchdog_effective_wall_seconds": profile.realizable_wall_seconds(),
        "first_rss_over_soft_limit_at": first_rss_over_w,
        "first_vsz_over_address_space_at": first_vsz_over_a,
        "first_t_over_runner_wall_at": first_over_runner_wall,
        "first_t_over_watchdog_wall_at": first_over_watchdog_wall,
        "would_trip_soft_limit": first_rss_over_w is not None,
        "would_trip_address_space": first_vsz_over_a is not None,
        "would_trip_runner_wall": first_over_runner_wall is not None,
        "would_trip_watchdog_wall": first_over_watchdog_wall is not None,
        "rss_margin_to_soft_limit": profile.soft_limit - peak_rss,
        "vsz_margin_to_address_space": profile.address_space - peak_vsz,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence", type=Path, required=True,
                    help="directory with status.jsonl and stitched.fasta")
    ap.add_argument("--peak-rss", type=int, required=True)
    ap.add_argument("--peak-vsz", type=int, required=True)
    ap.add_argument("--stage0-seconds", type=float, required=True)
    ap.add_argument("--expected-stitched-sha256")
    ap.add_argument("--json-out", type=Path)
    args = ap.parse_args()

    profile = bs.derive_profile(
        args.peak_rss, args.peak_vsz, args.stage0_seconds, rule="corrected"
    )
    result = replay(args.evidence / "status.jsonl", profile)

    fasta = args.evidence / "stitched.fasta"
    contigs, bases, problems = read_fasta(fasta)
    digest = hashlib.sha256(fasta.read_bytes()).hexdigest()
    result["output"] = {
        "path": str(fasta),
        "sha256": digest,
        "expected_sha256": args.expected_stitched_sha256,
        "sha256_matches": (
            None if args.expected_stitched_sha256 is None
            else digest == args.expected_stitched_sha256
        ),
        "contigs": contigs,
        "bases": bases,
        "fasta_problems": problems,
    }
    result["note"] = (
        "Replay of a retained journal, not a new execution: a fresh bounded run "
        "needs the exact input bytes, which are no longer retained."
    )
    text = json.dumps(result, indent=2)
    print(text)
    if args.json_out:
        args.json_out.write_text(text + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
