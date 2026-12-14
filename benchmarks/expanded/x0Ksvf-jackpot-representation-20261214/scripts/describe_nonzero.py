#!/usr/bin/env python3
"""Post hoc orientation/k-mer description of the non-zero cases (not a decision)."""
import json
import pathlib
from collections import Counter

EV = pathlib.Path("/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/evidence")


def read_fasta(path):
    out, chunks = [], []
    for line in pathlib.Path(path).read_text().splitlines():
        if line.startswith(">"):
            if chunks:
                out.append("".join(chunks).upper())
            chunks = []
        else:
            chunks.append(line.strip())
    if chunks:
        out.append("".join(chunks).upper())
    return out


def rc(s):
    return s.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def best_rotation(a, b):
    """Dominant offset mapping b onto a (same orientation), with match fraction."""
    pos = {}
    for i in range(len(a) - 30):
        pos.setdefault(a[i:i + 31], []).append(i)
    votes = Counter()
    for j in range(len(b) - 30):
        for i in pos.get(b[j:j + 31], []):
            votes[(i - j) % len(b)] += 1
    if not votes:
        return None, 0.0
    r, _ = votes.most_common(1)[0]
    rot = b[r:] + b[:r]
    return r, sum(x == y for x, y in zip(rot, a)) / min(len(rot), len(a))


summary = json.loads((EV / "out" / "summary.json").read_text())
for row in summary["cases"]:
    if abs(row["d_lin"]) <= 50:
        continue
    name = row["case"]
    o = read_fasta(EV / "out" / "off" / f"{name}.fasta")[0]
    n = read_fasta(EV / "out" / "on64" / f"{name}.fasta")[0]
    r1, m1 = best_rotation(o, n)
    r2, m2 = best_rotation(o, rc(n))
    ko = Counter(o[i:i + 31] for i in range(len(o) - 30))
    kn = Counter(n[i:i + 31] for i in range(len(n) - 30))
    sym = sum((ko - kn).values()) + sum((kn - ko).values())
    print(f"seed {row['seed']}: len {len(o)}->{len(n)} "
          f"d_lin {row['d_lin']:.2f} d_circ {row['d_circ']:.2f}")
    print(f"  rotation same-strand offset {r1} match {m1:.4f}; "
          f"revcomp offset {r2} match {m2:.4f}")
    print(f"  31-mer multiset symmetric difference {sym} "
          f"(off unique {len(ko)}, on unique {len(kn)})")
