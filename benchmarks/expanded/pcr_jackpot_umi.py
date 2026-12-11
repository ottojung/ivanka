"""Benchmark-only PCR-jackpot UMI experiment; never used by assembly.

The existing synthetic generator is the default mode and is not modified.
The opt-in ``pcr_jackpot_umi_v1`` mode writes a 12 nt UMI as a trailing
``UB:Z:`` FASTQ comment on both mates, so exact-UMI clustering can be
compared with the strongest UMI-blind identity (the fragment coordinate).

Molecule labels live under ``hidden-truth/`` and are evaluation-only.  The
cluster phase never opens them; the evaluate phase runs after every cluster
output has been written.
"""
import argparse
import gzip
import hashlib
import json
import random
from pathlib import Path

from .hxb2_truth import haplotypes as hxb2_haplotypes
from .read_model import PROFILE, insert_length
from .synthetic import (DNA, FRAGMENT, READ_LENGTH, _write_gzip, fingerprint,
                        generate_case as generate_plain_case, rc, read_errors)

UMI_LENGTH = 12
UMI_COUNT = 13
UMI_SEED = "pcr_jackpot_umi_v1:umis"
MODE = "pcr_jackpot_umi_v1"

# pairs is the declared holdout matrix size; molecules is the number of
# original fragments in the pool (not the number of observed clusters).
POOLS = {
    "jackpot": {"molecules": 13, "pairs": 10000,
                "purpose": "primary discrimination"},
    "clonal": {"molecules": 1, "pairs": 10000,
               "purpose": "must refuse amplification"},
    "independent": {"molecules": 13, "pairs": 13,
                    "purpose": "must accept independent fragments"},
    "coordinate-collision": {"molecules": 2, "pairs": 2000,
                             "purpose": "UMI must beat coordinate identity"},
    "umi-collision": {"molecules": 2, "pairs": 2000,
                      "purpose": "declared exact-UMI false-merge bound"},
    "umi-error": {"molecules": 1, "pairs": 2000,
                  "purpose": "declared exact-UMI error-split bound"},
}
EXPECTED_CLUSTERS = {
    "jackpot": 13, "clonal": 1, "independent": 13,
    "coordinate-collision": 2, "umi-collision": 1, "umi-error": 2,
}


def seed_int(token):
    return int.from_bytes(hashlib.sha256(token.encode()).digest()[:8], "big")


def umis():
    """13 distinct fixed 12 nt UMIs from the declared deterministic seed."""
    rng = random.Random(seed_int(UMI_SEED))
    result = []
    while len(result) < UMI_COUNT:
        candidate = "".join(rng.choices(DNA, k=UMI_LENGTH))
        if candidate not in result:
            result.append(candidate)
    return tuple(result)


def mutate_umi(umi):
    """One deterministic single-base change; used only by the umi-error bound."""
    return umi[:-1] + DNA[(DNA.index(umi[-1]) + 1) % len(DNA)]


def _genome(seed):
    genomes, _, _, ancestry = hxb2_haplotypes("pcr_jackpot", seed, revision=2)
    return genomes[0], ancestry


def _pair_reads(rng, genome, start, insert):
    """The pcr_jackpot read model from synthetic.generate_case, unchanged."""
    r1 = genome[start:start+READ_LENGTH]
    r2 = rc(genome[start+insert-READ_LENGTH:start+insert])
    if rng.random() < 0.5:
        r1, r2 = r2, r1
    r1, q1 = read_errors(r1, "pcr_jackpot", rng, mate=1, start=start,
                         calibrated=True)
    r2, q2 = read_errors(r2, "pcr_jackpot", rng, mate=2,
                         start=start+insert-READ_LENGTH, calibrated=True)
    return r1, q1, r2, q2


def _molecules(pool, rng, genome):
    width = len(genome) - FRAGMENT + 1
    tags = umis()
    if pool == "jackpot":
        fragments = [(rng.randrange(width), FRAGMENT) for _ in range(13)]
        return [{"id": i, "start": s, "insert": n, "umi": tags[i]}
                for i, (s, n) in enumerate(fragments)]
    if pool == "clonal":
        return [{"id": 0, "start": rng.randrange(width), "insert": FRAGMENT,
                 "umi": tags[0]}]
    if pool == "independent":
        return [{"id": i, "start": rng.randrange(width), "insert": FRAGMENT,
                 "umi": tags[i]} for i in range(13)]
    if pool == "coordinate-collision":
        start = rng.randrange(width)
        return [{"id": 0, "start": start, "insert": FRAGMENT, "umi": tags[0]},
                {"id": 1, "start": start, "insert": FRAGMENT, "umi": tags[1]}]
    if pool == "umi-collision":
        first = rng.randrange(width)
        second = rng.randrange(width - 1)
        if second >= first:
            second += 1
        return [{"id": 0, "start": first, "insert": FRAGMENT, "umi": tags[0]},
                {"id": 1, "start": second, "insert": FRAGMENT, "umi": tags[0]}]
    if pool == "umi-error":
        return [{"id": 0, "start": rng.randrange(width), "insert": FRAGMENT,
                 "umi": tags[0]}]
    raise ValueError(f"unknown pool {pool}")


def generate_case(root, pool, seed):
    if pool not in POOLS:
        raise ValueError(f"unknown pool {pool}")
    if not isinstance(seed, int) or seed < 0:
        raise ValueError("invalid seed")
    case = Path(root) / f"{pool}-s{seed:03d}"
    if case.exists():
        raise FileExistsError(f"refusing to overwrite {case}")
    read_dir = case / "reads"
    truth_dir = case / "hidden-truth"
    read_dir.mkdir(parents=True)
    truth_dir.mkdir()
    genome, ancestry = _genome(seed)
    count = POOLS[pool]["pairs"]
    if pool == "jackpot":
        # Same seed, genome, fragment pool and per-pair draws as the existing
        # pcr_jackpot family; only the UMI comment token is added.  The draws
        # stay interleaved with read generation so the RNG stream is identical.
        rng = random.Random(seed_int(f"expanded-v1:pcr_jackpot:{seed}"))
        fragments = [(rng.randrange(len(genome)-FRAGMENT+1), FRAGMENT)
                     for _ in range(13)]
        molecules = [{"id": i, "start": s, "insert": n, "umi": umis()[i]}
                     for i, (s, n) in enumerate(fragments)]
        name_family = "pcr_jackpot"
    else:
        rng = random.Random(seed_int(f"{MODE}:{pool}:{seed}"))
        molecules = _molecules(pool, rng, genome)
        name_family = f"{MODE}:{pool}"
    pair_molecules, pair_umis = [], []
    first, second = [], []
    for i in range(count):
        if pool == "jackpot":
            # Mirror synthetic.choose_fragment's draws for pcr_jackpot.
            rng.choices([0], weights=[1.0])
            insert_length(rng, "pcr_jackpot")
            molecule_index = rng.randrange(13)
        elif pool == "independent":
            molecule_index = i
        elif pool in ("coordinate-collision", "umi-collision"):
            molecule_index = rng.randrange(2)
        else:
            molecule_index = 0
        molecule = molecules[molecule_index]
        if pool == "umi-error":
            umi = (mutate_umi(molecule["umi"]) if rng.random() < 0.10
                   else molecule["umi"])
        else:
            umi = molecule["umi"]
        pair_molecules.append(molecule_index)
        pair_umis.append(umi)
        r1, q1, r2, q2 = _pair_reads(rng, genome, molecule["start"],
                                    molecule["insert"])
        name = f"synthetic:{name_family}:{seed}:{i:08d}"
        first.append(f"@{name} 1:N:0:1 UB:Z:{umi}\n{r1}\n+\n{q1}\n")
        second.append(f"@{name} 2:N:0:1 UB:Z:{umi}\n{r2}\n+\n{q2}\n")
    fq1, fq2 = read_dir / "R1.fastq.gz", read_dir / "R2.fastq.gz"
    truth = truth_dir / "haplotypes.fasta"
    labels = truth_dir / "molecule-labels.json"
    _write_gzip(fq1, first)
    _write_gzip(fq2, second)
    truth.write_text(f">haplotype_1\n{genome}\n")
    labels.write_text(json.dumps({
        "schema": "ivanka.expanded.pcr_jackpot_umi.labels.v1",
        "pool": pool, "seed": seed, "pairs": count,
        "molecules": molecules, "pair_molecules": pair_molecules,
        "pair_umis": pair_umis,
    }, indent=2, sort_keys=True) + "\n")
    data = {
        "schema": "ivanka.expanded.pcr_jackpot_umi.v1",
        "benchmark_only": True,
        "mode": MODE, "pool": pool, "seed": seed,
        "pairs": count, "read_length": READ_LENGTH,
        "fragment_length": FRAGMENT,
        "haplotype_count": 1,
        "nominal_fractions": [1.0],
        "molecule_count": len(molecules),
        "umi_length": UMI_LENGTH,
        "umi_seed": UMI_SEED,
        "truth_model_revision": 2,
        "read_model_revision": 2,
        "quality_profile_sha256": fingerprint(PROFILE),
        "truth_is_evaluation_only": True,
        "read_files": ["reads/R1.fastq.gz", "reads/R2.fastq.gz"],
        "hidden_truth_file": "hidden-truth/haplotypes.fasta",
        "molecule_labels_file": "hidden-truth/molecule-labels.json",
        "hxb2_ancestry": ancestry,
        "sha256": {str(path.relative_to(case)): fingerprint(path)
                   for path in (fq1, fq2, truth, labels)},
    }
    (case / "manifest.json").write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n")
    return data


def generate_matrix(root, seeds, pools=tuple(POOLS)):
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"refusing nonempty matrix {root}")
    root.mkdir(parents=True, exist_ok=True)
    records = []
    for pool in pools:
        for seed in seeds:
            records.append(generate_case(root, pool, seed))
    manifest = {"schema": "ivanka.expanded.pcr_jackpot_umi.matrix.v1",
                "mode": MODE, "pools": list(pools),
                "seeds": list(seeds), "cases": [
                    {"id": f"{x['pool']}-s{x['seed']:03d}",
                     "sha256": x["sha256"]} for x in records]}
    (root / "matrix.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def _fastq_records(path):
    with gzip.open(path, "rt", encoding="ascii") as stream:
        while True:
            header = stream.readline()
            if not header:
                return
            sequence = stream.readline().rstrip("\n")
            plus = stream.readline()
            quality = stream.readline().rstrip("\n")
            if not header.startswith("@") or not plus.startswith("+"):
                raise ValueError(f"invalid FASTQ record in {path}")
            yield header[1:].rstrip("\n"), sequence, quality


def read_pair_umis(case):
    """Exact UMI per pair from reads alone; never opens hidden-truth/."""
    case = Path(case)
    first = list(_fastq_records(case / "reads/R1.fastq.gz"))
    second = list(_fastq_records(case / "reads/R2.fastq.gz"))
    if len(first) != len(second):
        raise ValueError("mate record counts differ")
    pair_umis, names = [], []
    for (h1, _, _), (h2, _, _) in zip(first, second):
        n1, *t1 = h1.split()
        n2, *t2 = h2.split()
        if n1 != n2:
            raise ValueError("mate names differ")
        u1 = [x[5:] for x in t1 if x.startswith("UB:Z:")]
        u2 = [x[5:] for x in t2 if x.startswith("UB:Z:")]
        if len(u1) != 1 or u1 != u2:
            raise ValueError(f"missing or unequal mate UMI for {n1}")
        names.append(n1)
        pair_umis.append(u1[0])
    return names, pair_umis


def cluster_case(case):
    """Write-free exact-UMI clustering result; only reads are opened."""
    names, pair_umis = read_pair_umis(case)
    groups = {}
    for index, umi in enumerate(pair_umis):
        groups.setdefault(umi, []).append(index)
    return {"pairs": len(names), "pair_umis": pair_umis,
            "clusters": [{"umi": umi, "pairs": pairs}
                         for umi, pairs in sorted(groups.items())]}


def write_clusters(case, out):
    record = cluster_case(case)
    record.update({"schema": "ivanka.expanded.pcr_jackpot_umi.clusters.v1",
                   "case": Path(case).name})
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
    return record


def _cluster_membership(record):
    membership = [None] * record["pairs"]
    for index, cluster in enumerate(record["clusters"]):
        for pair in cluster["pairs"]:
            if membership[pair] is not None:
                raise ValueError("pair in two clusters")
            membership[pair] = index
    if any(x is None for x in membership):
        raise ValueError("pair without a cluster")
    return membership


def evaluate_case(case, record):
    """Open the sealed labels only after the cluster record exists."""
    case = Path(case)
    labels = json.loads((case / "hidden-truth/molecule-labels.json").read_text())
    if labels["pairs"] != record["pairs"]:
        raise ValueError("label and cluster pair counts differ")
    membership = _cluster_membership(record)
    molecules = [m["id"] for m in labels["molecules"]]
    clusters_of = {molecule: set() for molecule in molecules}
    for pair, molecule in enumerate(labels["pair_molecules"]):
        clusters_of[molecule].add(membership[pair])
    cluster_molecules = [set() for _ in record["clusters"]]
    for pair, molecule in enumerate(labels["pair_molecules"]):
        cluster_molecules[membership[pair]].add(molecule)
    merges = sum(len(seen) - 1 for seen in cluster_molecules)
    splits = sum(1 for seen in clusters_of.values() if len(seen) != 1)
    pair_coordinates = {
        (labels["molecules"][molecule]["start"],
         labels["molecules"][molecule]["insert"])
        for molecule in labels["pair_molecules"]}
    return {
        "schema": "ivanka.expanded.pcr_jackpot_umi.acceptance.v1",
        "case": case.name, "pool": labels["pool"], "seed": labels["seed"],
        "observed_clusters": len(record["clusters"]),
        "expected_clusters": EXPECTED_CLUSTERS[labels["pool"]],
        "cross_molecule_merges": merges,
        "molecule_splits": splits,
        "coordinate_baseline_clusters": len(pair_coordinates),
        "cluster_sizes": sorted((len(c["pairs"]) for c in record["clusters"]),
                                reverse=True),
    }


def pool_verdict(pool, rows):
    """Apply the predeclared rule; bounds are reported, never pass criteria."""
    if pool == "jackpot":
        ok = all(r["observed_clusters"] == 13 and r["cross_molecule_merges"] == 0
                 and r["molecule_splits"] == 0 for r in rows)
    elif pool == "clonal":
        ok = all(r["observed_clusters"] == 1 for r in rows)
    elif pool == "independent":
        ok = all(r["observed_clusters"] == 13 for r in rows)
    elif pool == "coordinate-collision":
        ok = all(r["observed_clusters"] == 2
                 and r["coordinate_baseline_clusters"] == 1 for r in rows)
    else:
        return {"pool": pool, "criterion": "reported bound", "pass": None,
                "clusters": [r["observed_clusters"] for r in rows]}
    return {"pool": pool, "criterion": "predeclared acceptance", "pass": ok,
            "clusters": [r["observed_clusters"] for r in rows]}


def evaluate_matrix(cases_root, clusters_root):
    cases_root, clusters_root = Path(cases_root), Path(clusters_root)
    rows = []
    for case in sorted(p for p in cases_root.iterdir() if p.is_dir()):
        record = json.loads(
            (clusters_root / f"{case.name}.json").read_text())
        rows.append(evaluate_case(case, record))
    verdicts = [pool_verdict(pool, [r for r in rows if r["pool"] == pool])
                for pool in POOLS]
    return {"schema": "ivanka.expanded.pcr_jackpot_umi.verdict.v1",
            "cases": rows, "pools": verdicts,
            "go": all(v["pass"] for v in verdicts if v["pass"] is not None)}


def _seeds(spec):
    if "," in spec:
        return [int(x) for x in spec.split(",")]
    start, end = (int(x) for x in spec.split("-"))
    return list(range(start, end + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    generate = sub.add_parser("generate")
    generate.add_argument("out", type=Path)
    generate.add_argument("--seeds", required=True,
                          help="inclusive range A-B or comma list")
    generate.add_argument("--mode", choices=("off", MODE), default="off",
                          help="off keeps the existing pcr_jackpot generator")
    generate.add_argument("--pairs", type=int, default=10000,
                          help="pairs per case in off mode")
    generate.add_argument("--pools", default=",".join(POOLS))
    cluster = sub.add_parser("cluster")
    cluster.add_argument("cases", type=Path)
    cluster.add_argument("out", type=Path)
    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("cases", type=Path)
    evaluate.add_argument("clusters", type=Path)
    args = parser.parse_args()
    if args.command == "generate":
        seeds = _seeds(args.seeds)
        if args.mode == "off":
            for seed in seeds:
                generate_plain_case(args.out, "pcr_jackpot", seed, args.pairs)
            print(json.dumps({"mode": "off", "cases": len(seeds)}))
        else:
            manifest = generate_matrix(args.out, seeds,
                                       tuple(args.pools.split(",")))
            print(json.dumps({"mode": MODE, "cases": len(manifest["cases"])}))
    elif args.command == "cluster":
        count = 0
        for case in sorted(p for p in args.cases.iterdir() if p.is_dir()):
            write_clusters(case, args.out / f"{case.name}.json")
            count += 1
        print(json.dumps({"clustered": count}))
    else:
        verdict = evaluate_matrix(args.cases, args.clusters)
        print(json.dumps({"go": verdict["go"],
                          "pools": verdict["pools"]}, sort_keys=True))
        for pool in verdict["pools"]:
            if pool["pass"] is False:
                raise SystemExit(1)


if __name__ == "__main__":
    main()
