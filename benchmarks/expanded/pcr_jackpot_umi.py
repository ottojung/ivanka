"""Benchmark-only exact-UMI molecule grouping for the PCR jackpot pools.

The UMI is assigned to an original fragment before amplification, so exact
UMI equality is direct read-level molecule identity. This module generates
the six predeclared pools, writes read-side cluster outputs, and only then
opens the sealed generator labels to count cross-molecule merges and splits.
It is benchmark analysis, not production assembly.
"""
import argparse
import gzip
import json
import resource
import time
from pathlib import Path

from .synthetic import (
    PCR_JACKPOT_UMI_MODE, UMI_LENGTH, UMI_POOLS, fingerprint, generate_case)

HOLDOUT_SEEDS = tuple(range(900, 916))
PAIRS = {
    "jackpot": 10000,
    "clonal": 10000,
    "independent": 13,
    "coordinate-collision": 2000,
    "umi-collision": 2000,
    "umi-error": 2000,
}
EXPECTED_CLUSTERS = {
    "jackpot": 13,
    "clonal": 1,
    "independent": 13,
    "coordinate-collision": 2,
}
LABELS_FILE = Path("hidden-truth") / "molecule-labels.json"


def case_id(pool, seed):
    return f"pcr_jackpot-{pool}-s{seed:03d}"


def read_umi_pairs(path):
    """Return the UB:Z UMI of every FASTQ record, rejecting malformed input."""
    umis = []
    with gzip.open(path, "rt", encoding="ascii") as stream:
        while True:
            header = stream.readline()
            if not header:
                break
            sequence, plus, quality = (stream.readline() for _ in range(3))
            if not (sequence and plus and quality):
                raise ValueError(f"truncated FASTQ record in {path}")
            tokens = [token for token in header.split()
                      if token.startswith("UB:Z:")]
            if len(tokens) != 1:
                raise ValueError(f"expected one UB:Z token: {header!r}")
            umi = tokens[0][len("UB:Z:"):]
            if len(umi) != UMI_LENGTH or set(umi) - set("ACGT"):
                raise ValueError(f"invalid UMI {umi!r}")
            umis.append(umi)
    return umis


def read_clusters(case):
    """Cluster pairs by exact UMI using reads only; both mates must agree."""
    first = read_umi_pairs(case / "reads" / "R1.fastq.gz")
    second = read_umi_pairs(case / "reads" / "R2.fastq.gz")
    if len(first) != len(second):
        raise ValueError(f"mate length mismatch in {case}")
    if first != second:
        raise ValueError(f"mate UMI mismatch in {case}")
    clusters = {}
    for pair, umi in enumerate(first):
        clusters.setdefault(umi, []).append(pair)
    return {"pairs": len(first), "mate_umis_agree": True,
            "clusters": clusters}


def exact_pair_clusters(case):
    """UMI-blind baseline: exact canonical (R1, R2) sequence identity."""
    sequences = []
    for mate in ("R1.fastq.gz", "R2.fastq.gz"):
        records = []
        with gzip.open(case / "reads" / mate, "rt", encoding="ascii") as stream:
            while True:
                header = stream.readline()
                if not header:
                    break
                sequence = stream.readline().strip()
                stream.readline()
                stream.readline()
                records.append(sequence)
        sequences.append(records)
    return len({(a, b) for a, b in zip(*sequences)})


def open_labels(case):
    """Open sealed generator labels only after read-side clusters are written."""
    labels = json.loads((case / LABELS_FILE).read_text())
    if not labels.get("evaluation_only"):
        raise ValueError(f"labels are not evaluation-only: {case}")
    return labels


def evaluate(clusters, labels, case):
    by_pair = {row["pair"]: row for row in labels["pairs"]}
    if sorted(by_pair) != list(range(clusters["pairs"])):
        raise ValueError(f"label/pair count mismatch in {case}")
    cluster_molecules = {}
    molecule_clusters = {}
    for umi, pairs in clusters["clusters"].items():
        molecules = sorted({by_pair[pair]["molecule"] for pair in pairs})
        cluster_molecules[umi] = molecules
        for molecule in molecules:
            molecule_clusters.setdefault(molecule, set()).add(umi)
    merges = {umi: molecules for umi, molecules
              in cluster_molecules.items() if len(molecules) > 1}
    splits = {str(molecule): sorted(umis) for molecule, umis
              in molecule_clusters.items() if len(umis) > 1}
    coordinates = sorted({(row["fragment_start"], row["fragment_insert"])
                          for row in labels["pairs"]})
    return {
        "cluster_count": len(clusters["clusters"]),
        "molecule_count": len(labels["molecules"]),
        "cross_molecule_merges": len(merges),
        "molecule_splits": len(splits),
        "merge_detail": merges,
        "split_detail": splits,
        "coordinate_key_clusters": len(coordinates),
    }


def _ensure_case(data_root, pool, seed):
    case = data_root / case_id(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("synthetic_mode") != PCR_JACKPOT_UMI_MODE
                or manifest.get("umi_pool") != pool
                or manifest.get("seed") != seed
                or manifest.get("pairs") != PAIRS[pool]):
            raise ValueError(f"existing case is not the declared pool: {case}")
        for relative, digest in manifest["sha256"].items():
            if fingerprint(case / relative) != digest:
                raise ValueError(f"existing case digest mismatch: {case}")
        return case
    generate_case(data_root, "pcr_jackpot", seed, PAIRS[pool],
                  umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool)
    return case


def run_matrix(data_root, out_dir, seeds=HOLDOUT_SEEDS, pools=UMI_POOLS):
    """Generate, cluster, then open labels; return the predeclared verdict."""
    started = time.monotonic()
    data_root = Path(data_root)
    out_dir = Path(out_dir)
    cluster_dir = out_dir / "clusters"
    result_dir = out_dir / "results"
    cluster_dir.mkdir(parents=True, exist_ok=True)
    result_dir.mkdir(parents=True, exist_ok=True)

    # Phase A: generate and write every read-side cluster output.
    cases = []
    for seed in seeds:
        for pool in pools:
            case = _ensure_case(data_root, pool, seed)
            clusters = read_clusters(case)
            name = case_id(pool, seed)
            document = {"schema": "ivanka.pcr-jackpot-umi.clusters.v1",
                        "case": name, "pool": pool, "seed": seed,
                        "umi_length": UMI_LENGTH, **clusters}
            (cluster_dir / f"{name}.json").write_text(
                json.dumps(document, indent=2, sort_keys=True) + "\n")
            cases.append((seed, pool, case))

    # Phase B: the discriminator is frozen; open the sealed labels once.
    results = []
    for seed, pool, case in cases:
        clusters = json.loads(
            (cluster_dir / f"{case_id(pool, seed)}.json").read_text())
        labels = open_labels(case)
        metrics = evaluate(clusters, labels, case)
        expected = EXPECTED_CLUSTERS.get(pool)
        if pool == "umi-error":
            outcome = ("declared-split" if metrics["molecule_splits"]
                       else "no-split")
        elif pool == "umi-collision":
            outcome = ("declared-merge" if metrics["cross_molecule_merges"]
                       else "no-merge")
        else:
            outcome = ("pass" if metrics["cluster_count"] == expected
                       and metrics["cross_molecule_merges"] == 0
                       and metrics["molecule_splits"] == 0 else "fail")
        if pool == "coordinate-collision":
            # The strongest UMI-blind key is the true fragment coordinate;
            # it must merge the two molecules, otherwise the test is vacuous.
            if metrics["coordinate_key_clusters"] != 1:
                outcome = "vacuous"
        row = {"case": case_id(pool, seed), "pool": pool, "seed": seed,
               "expected_clusters": expected, "outcome": outcome, **metrics}
        if pool == "coordinate-collision":
            row["exact_pair_clusters"] = exact_pair_clusters(case)
        (result_dir / f"{case_id(pool, seed)}.json").write_text(
            json.dumps(row, indent=2, sort_keys=True) + "\n")
        results.append(row)

    go = all(row["outcome"] == "pass" for row in results
             if row["pool"] in EXPECTED_CLUSTERS)
    per_pool = {}
    for pool in pools:
        rows = [row for row in results if row["pool"] == pool]
        per_pool[pool] = {
            "cases": len(rows),
            "outcomes": sorted({row["outcome"] for row in rows}),
            "cluster_counts": sorted({row["cluster_count"] for row in rows}),
        }
    elapsed = round(time.monotonic() - started, 3)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE,
        "seeds": list(seeds),
        "pools": list(pools),
        "go": go,
        "per_pool": per_pool,
        "declared_bounds": {
            "umi_collision": "distinct molecules sharing a UMI merge",
            "umi_error": "exact UMIs split copies with a mutated UMI",
        },
        "cases": [{key: row[key] for key in
                   ("case", "pool", "seed", "cluster_count", "molecule_count",
                    "cross_molecule_merges", "molecule_splits",
                    "coordinate_key_clusters", "outcome")}
                  for row in results],
        "elapsed_seconds": elapsed,
        "max_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(HOLDOUT_SEEDS))
    parser.add_argument("--pools", nargs="+", choices=UMI_POOLS,
                        default=list(UMI_POOLS))
    args = parser.parse_args()
    summary = run_matrix(args.data_root, args.out, tuple(args.seeds),
                         tuple(args.pools))
    print(json.dumps({"go": summary["go"],
                      "per_pool": summary["per_pool"],
                      "elapsed_seconds": summary["elapsed_seconds"]},
                     sort_keys=True))


if __name__ == "__main__":
    main()
