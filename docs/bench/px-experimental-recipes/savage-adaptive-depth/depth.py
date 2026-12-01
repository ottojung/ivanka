"""Read-only deterministic estimate of a high-occupancy k-mer depth."""
import gzip
from math import ceil
from random import Random
from pathlib import Path

TRANSLATE = bytes.maketrans(b"ACGT", b"TGCA")
ALPHABET = frozenset(b"ACGT")
ANCHORS = 1024


def read_sequences(paths):
    for path in paths:
        opener = gzip.open if Path(path).suffix == ".gz" else open
        with opener(path, "rb") as stream:
            while header := stream.readline():
                seq = stream.readline().strip().upper()
                plus = stream.readline()
                qual = stream.readline().rstrip(b"\r\n")
                if (not header.startswith(b"@") or not plus.startswith(b"+")
                        or not seq or len(seq) != len(qual)):
                    raise ValueError("invalid SAVAGE input FASTQ")
                yield seq


def canonical(seq):
    return min(seq, seq.translate(TRANSLATE)[::-1])


def sample_depth(reads, k):
    rng = Random(43731)
    anchors = []
    count = bases = windows = 0
    for seq in reads():
        if len(seq) < k:
            continue
        count += 1
        bases += len(seq)
        windows += len(seq) - k + 1
        i = len(anchors) if len(anchors) < ANCHORS else rng.randrange(count)
        if i < ANCHORS:
            start = rng.randrange(len(seq) - k + 1)
            key = seq[start:start+k]
            key = canonical(key) if set(key) <= ALPHABET else None
            if i == len(anchors):
                anchors.append(key)
            else:
                anchors[i] = key
    hits = dict.fromkeys((key for key in anchors if key is not None), 0)
    aliases = {ori: key for key in hits
               for ori in (key, key.translate(TRANSLATE)[::-1])}
    for seq in reads():
        # One read contributes at most one count per anchor, even in repeats.
        seen = {key for i in range(len(seq) - k + 1)
                if (key := aliases.get(seq[i:i+k])) is not None}
        for key in seen:
            hits[key] += 1
    ranks = sorted(hits[key] for key in anchors if key is not None)
    if not ranks:
        return 0.
    return ranks[int(.9*(len(ranks)-1))] * bases / windows


def plan(reads):
    a, b = sample_depth(reads, 15), sample_depth(reads, 31)
    survival = min(1., max(.95, (b/a)**(1/16))) if a and b else 1.
    depth = a/survival**15
    # Upstream SAVAGE recommends approximately 500–1000-fold per patch.
    # 64 bounds metadata overhead when repeats defeat the depth estimator.
    return {"short_depth": a, "long_depth": b, "adjusted_depth": depth,
            "patches": min(64, max(1, ceil(depth/1000)))}
