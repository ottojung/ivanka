#!/usr/bin/env python3
"""Post hoc descriptive analysis of the five non-zero cases (not a decision)."""
import json
import pathlib
import sys
from collections import Counter

ROOT = pathlib.Path("/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214")
EV = ROOT / "evidence"
sys.path.insert(0, str(ROOT / "ivanka"))
sys.path.insert(0, str(ROOT / "ivanka" / "benchmarks"))
from benchmarks.expanded.score import reference_truths  # noqa: E402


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


def canonical(s, k=31):
    words = set()
    for i in range(len(s) - k + 1):
        w = s[i:i + k]
        if set(w) <= set("ACGT"):
            rc = w.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            words.add(min(w, rc))
    return words


summary = json.loads((EV / "out" / "summary.json").read_text())
nonzero = [r for r in summary["cases"] if abs(r["d_lin"]) > 50]
print(f"{'seed':>6} {'d_lin':>10} {'d_circ':>9} {'len_off':>7} {'len_on':>7} "
      f"{'same_contig':>11} {'rot_off':>8} {'rot_match':>9} {'t31_off':>8} {'t31_on':>8}")
for row in nonzero:
    seed = row["seed"]
    name = row["case"]
    off = read_fasta(EV / "out" / "off" / f"{name}.fasta")
    on = read_fasta(EV / "out" / "on64" / f"{name}.fasta")
    o, n = off[0], on[0]
    same = o == n
    # dominant rotation offset of on relative to off via 31-mer anchors
    pos = {}
    for i in range(len(o) - 30):
        pos.setdefault(o[i:i + 31], []).append(i)
    votes = Counter()
    for j in range(len(n) - 30):
        for i in pos.get(n[j:j + 31], []):
            votes[(i - j) % len(n)] += 1
    if votes:
        r, v = votes.most_common(1)[0]
        rot = n[r:] + n[:r]
        match = sum(a == b for a, b in zip(rot, o)) / min(len(rot), len(o))
    else:
        r, v, match = None, 0, 0.0
    print(f"{seed:>6} {row['d_lin']:>10.2f} {row['d_circ']:>9.2f} {len(o):>7} {len(n):>7} "
          f"{str(same):>11} {str(r):>8} {match:>9.4f} {row['truth31_off']:>8.6f} {row['truth31_on']:>8.6f}")

print("\nbyte identity among zero cases:")
zero = [r for r in summary["cases"] if abs(r["d_lin"]) <= 50]
same = 0
for row in zero:
    name = row["case"]
    off = read_fasta(EV / "out" / "off" / f"{name}.fasta")
    on = read_fasta(EV / "out" / "on64" / f"{name}.fasta")
    same += off == on
print(f"  {same}/{len(zero)} zero-delta cases have byte-identical OFF and ON64 FASTA")

print("\ncase 18059 details:")
row = next(r for r in summary["cases"] if r["seed"] == 18059)
case = EV / "data" / row["case"]
manifest = json.loads((case / "manifest.json").read_text())
truth = reference_truths(manifest, case / manifest["hidden_truth_file"])[0][1]
for arm in ("off", "on64"):
    c = read_fasta(EV / "out" / arm / f"{row['case']}.fasta")[0]
    miss = sorted(truth.find(k) for k in canonical(truth) - canonical(c))
    runs = []
    for p in miss:
        if runs and p <= runs[-1][1] + 1:
            runs[-1][1] = p
        else:
            runs.append([p, p])
    print(f"  {arm}: len {len(c)} missing {len(miss)} truth 31-mers, runs "
          f"{[(a, b, b - a + 31) for a, b in runs][:8]}")
