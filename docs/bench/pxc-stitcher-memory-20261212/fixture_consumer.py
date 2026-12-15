#!/usr/bin/env python3
"""Deterministic FASTA consumer used by the fixture tests.

This is a stand-in for the frozen stitcher, not a stitcher: it proves that
the bounded runner delivers the fixture bytes unchanged, aggregates the
process tree and records an honest outcome.  ``fixture_harness.py`` runs the
real frozen stitcher on the same fixtures.

Exit status is 0 for parseable FASTA and non-zero for anything else; a
malformed input is never silently reported as an empty assembly.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import time
from pathlib import Path

from fixture_validation import max_kmer_occurrences, read_fasta, repeated_kmers


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path)
    parser.add_argument("summary", type=Path)
    parser.add_argument("--allocate-bytes", type=int, default=0,
                        help="hold this many resident bytes until exit")
    parser.add_argument("--hold-seconds", type=float, default=0.0,
                        help="keep the allocation resident this long before exit")
    args = parser.parse_args(argv)

    raw = args.input.read_bytes()
    records = read_fasta(args.input) if raw else []

    # A real resident allocation makes the sampled tree peak meaningful
    # instead of a few megabytes of interpreter noise.
    held = bytearray(args.allocate_bytes) if args.allocate_bytes else b""
    for offset in range(0, len(held), 4096):
        held[offset] = 1
    # The sampler runs in the parent at a fixed interval; without a hold a
    # short-lived child can finish between two samples and the measured peak
    # would understate a real allocation.
    if args.hold_seconds > 0:
        time.sleep(args.hold_seconds)

    sequences = [sequence for _name, sequence in records]
    summary = {
        "input_sha256": hashlib.sha256(raw).hexdigest(),
        "input_bytes": len(raw),
        "contigs": len(records),
        "total_bases": sum(len(sequence) for sequence in sequences),
        "repeated_kmers_30": repeated_kmers(sequences),
        "max_kmer_occurrences_30": max_kmer_occurrences(sequences),
        "ambiguous_bases": sum(sequence.count("N") for sequence in sequences),
        "records": [{"name": name, "length": len(sequence)}
                    for name, sequence in records],
    }
    args.summary.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
