"""Read-only molecule attribution of the sealed 25131 clamp truncation.

Never runs an assembler. Verifies sealed FASTA digests against their own
SEAL.sha256 entries, maps contigs to truth, and attributes the appended
component to evaluation-only generator molecule labels and read UB:Z tags.
"""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

from .pcr_jackpot_umi_molecule import canonical_kmers, score_output
from .synthetic import fingerprint


def read_fasta(path):
    contigs, name, chunks = [], None, []
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if name is not None:
                contigs.append((name, "".join(chunks)))
            name, chunks = line[1:], []
        else:
            chunks.append(line.strip())
    if name is not None:
        contigs.append((name, "".join(chunks)))
    return contigs


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical(sequence):
    return min(sequence, reverse_complement(sequence))


def truth_kmer_index(truth, k=31):
    index = {}
    for j in range(len(truth) - k + 1):
        word = truth[j:j + k]
        if set(word) - set("ACGT"):
            continue
        index.setdefault(canonical(word), []).append(j)
    return index


def map_to_truth(sequence, truth):
    """Plurality canonical 31-mer offset in either orientation.

    Returns (start, end) on the forward truth, or None when no 31-mer
    anchors. Reverse-complement hits are transformed back to forward
    truth coordinates, so the span is orientation-correct.
    """
    index = truth_kmer_index(truth)
    reverse = truth_kmer_index(reverse_complement(truth))
    forward_votes, reverse_votes = {}, {}
    k = 31
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) - set("ACGT"):
            continue
        key = canonical(word)
        for j in index.get(key, ()):
            forward_votes[j - i] = forward_votes.get(j - i, 0) + 1
        for j in reverse.get(key, ()):
            reverse_votes[j - i] = reverse_votes.get(j - i, 0) + 1
    best_forward = max(forward_votes.values(), default=0)
    best_reverse = max(reverse_votes.values(), default=0)
    if not best_forward and not best_reverse:
        return None
    length = len(truth)
    if best_forward >= best_reverse:
        offset = max(forward_votes, key=forward_votes.get)
        return max(0, offset), min(length, offset + len(sequence))
    offset = max(reverse_votes, key=reverse_votes.get)
    return (max(0, length - (offset + len(sequence))),
            min(length, length - offset))


def read_counts(case):
    counts = {}
    with gzip.open(Path(case) / "reads" / "R1.fastq.gz", "rt") as stream:
        while True:
            header = stream.readline()
            if not header:
                break
            stream.readline()
            stream.readline()
            stream.readline()
            for token in header.split():
                if token.startswith("UB:Z:"):
                    counts[token[5:]] = counts.get(token[5:], 0) + 1
    return counts


def seal_entry(root, relative):
    for line in (Path(root) / "out" / "SEAL.sha256").read_text().splitlines():
        digest, candidate = line.split("  ", 1)
        if candidate == relative:
            return digest
    raise ValueError(f"no seal entry {relative} in {root}")


def verify_sealed(root, relative):
    path = Path(root) / "out" / relative
    digest = fingerprint(path)
    expected = seal_entry(root, relative)
    if digest != expected:
        raise ValueError(f"seal mismatch {relative}: {digest} != {expected}")
    return path, digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v18-root", type=Path, required=True)
    parser.add_argument("--v19-root", type=Path, required=True)
    parser.add_argument("--case", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    name = args.case.name
    arms = {}
    for arm, root in (("off", args.v18_root), ("on64", args.v18_root),
                      ("clamp", args.v18_root), ("retain2", args.v19_root)):
        relative = (f"retain2-d-s25131/{name}.fasta" if arm == "retain2"
                    else f"{arm}-s25131/{name}.fasta")
        path, digest = verify_sealed(root, relative)
        arms[arm] = {"path": str(path), "sha256": digest,
                     "contigs": [(header, len(sequence))
                                 for header, sequence in read_fasta(path)]}
    truth = "".join(sequence for _, sequence in read_fasta(
        args.case / "hidden-truth" / "haplotypes.fasta"))
    words = canonical_kmers(truth)
    labels = json.loads(
        (args.case / "hidden-truth" / "molecule-labels.json").read_text())
    molecules = labels["molecules"]
    counts = read_counts(args.case)
    lengths = [molecule["fragment_insert"] for molecule in molecules]
    span = max(molecule["fragment_start"] + molecule["fragment_insert"]
               for molecule in molecules)
    depth = [0] * (len(truth) + 2)
    for molecule in molecules:
        left = molecule["fragment_start"]
        right = left + molecule["fragment_insert"]
        depth[left] += 1
        depth[right] -= 1
    running, coverage = 0, []
    for position in range(len(truth)):
        running += depth[position]
        coverage.append(running)
    result = {"case": name, "truth_length": len(truth),
              "molecule_count": len(molecules),
              "fragment_insert_lengths": sorted(set(lengths)),
              "arms": {}}
    contig_by_arm = {arm: [sequence for _, sequence in read_fasta(
        (args.v18_root if arm != "retain2" else args.v19_root) / "out" /
        (f"retain2-d-s25131/{name}.fasta" if arm == "retain2"
         else f"{arm}-s25131/{name}.fasta"))]
        for arm in arms}
    for arm in arms:
        scored = score_output(args.case,
                              (args.v18_root if arm != "retain2"
                               else args.v19_root) / "out" /
                              (f"retain2-d-s25131/{name}.fasta"
                               if arm == "retain2" else f"{arm}-s25131/{name}.fasta"))
        contig_rows = []
        for sequence in contig_by_arm[arm]:
            contig_rows.append({"len": len(sequence),
                                "truth_span": map_to_truth(sequence, truth)})
        result["arms"][arm] = {**{key: scored[key] for key in
                                  ("truth31_union_recovery", "contig_count",
                                   "max_contig_len")},
                               "contigs": contig_rows}
    appended = contig_by_arm["retain2"][1]
    span_appended = map_to_truth(appended, truth)
    start, end = span_appended
    supporting = []
    for index, molecule in enumerate(molecules):
        left = molecule["fragment_start"]
        right = left + molecule["fragment_insert"]
        overlap = max(0, min(right, end) - max(left, start))
        if overlap >= 50:
            supporting.append({"molecule": index, "umi": molecule["umi"],
                               "reads": counts.get(molecule["umi"], 0),
                               "fragment_start": left,
                               "fragment_insert": molecule["fragment_insert"]})
    supporting.sort(key=lambda row: -row["reads"])
    intervals = sorted((molecule["fragment_start"],
                        molecule["fragment_start"] + molecule["fragment_insert"])
                       for molecule in molecules)
    position, tiling = start, 0
    while position < end:
        reach = [right for left, right in intervals if left <= position]
        if not reach:
            break
        position = max(reach)
        tiling += 1
    segment = coverage[start:end]
    total_reads = sum(row["reads"] for row in supporting)
    result["appended"] = {
        "span": [start, end],
        "supporting_molecules": len(supporting),
        "greedy_tiling_molecules": tiling,
        "greedy_reached": position,
        "min_molecule_depth": min(segment),
        "mean_molecule_depth": sum(segment) / len(segment),
        "positions_below_3": sum(1 for value in segment if value < 3),
        "total_reads": total_reads,
        "max_molecule_reads": supporting[0]["reads"] if supporting else 0,
        "max_molecule_share": ((supporting[0]["reads"] / total_reads)
                               if total_reads else 1.0),
        "top_molecules": supporting[:10],
    }
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
