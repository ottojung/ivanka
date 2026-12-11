"""Matched native-only experiment for UMI molecule support through consensus
and read-backed statistics.

Phases are strictly ordered: generate cases, run every assembler arm with
only read paths, seal all outputs by digest, and only then open the sealed
truth for post hoc raw alignment scoring. The assembler never receives a
truth, label, seed or audit path. This is benchmark analysis of a
default-off experiment feature, not an integrated MiCall panel.
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import time
from pathlib import Path
from statistics import mean

from benchmarks.expanded.score import read_fasta, reference_truths
from benchmarks.raw_multitruth_alignment import score_panel

from .pcr_jackpot_umi import PAIRS, case_id
from .synthetic import PCR_JACKPOT_UMI_MODE, UMI_POOLS, fingerprint, generate_case

SEEDS = tuple(range(940, 956))
IDENTITY_POOLS = ("jackpot", "independent", "coordinate-collision")
OTHER_POOLS = ("jackpot", "coordinate-collision", "umi-collision", "umi-error")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def clear_partial(case):
    """Remove a manifest-less case directory left by interrupted generation.

    Generation is deterministic and the data root holds only regenerable
    cases for this experiment, so a partial directory is never resumed;
    a complete case always carries its manifest.
    """
    case = Path(case)
    if case.is_dir() and not (case / "manifest.json").is_file():
        shutil.rmtree(case)


def ensure_case(data_root, pool, seed):
    """Generate one UMI case, or verify a pre-existing one's read digests."""
    case = Path(data_root) / case_id(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("synthetic_mode") != PCR_JACKPOT_UMI_MODE
                or manifest.get("umi_pool") != pool
                or manifest.get("seed") != seed
                or manifest.get("pairs") != PAIRS[pool]):
            raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, PAIRS[pool],
                                 umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_noumi_case(data_root, seed, pairs=2000):
    """Generate one ordinary no-UMI pcr_jackpot case for identity arm I2."""
    case = Path(data_root) / f"pcr_jackpot-s{seed:03d}"
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if manifest.get("synthetic_mode") is not None or manifest.get("seed") != seed \
                or manifest.get("pairs") != pairs:
            raise ValueError(f"existing case is not the declared no-UMI case: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, pairs)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def run_arm(binary, case, output, log_path):
    """Run one native arm with an empty environment and reads-only argv."""
    started = time.monotonic()
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    result = subprocess.run(
        [str(binary), "--reads1", str(case / "reads" / "R1.fastq.gz"),
         "--reads2", str(case / "reads" / "R2.fastq.gz"),
         "--output", str(output)],
        env={}, capture_output=True, text=True, check=False)
    Path(log_path).parent.mkdir(parents=True, exist_ok=True)
    Path(log_path).write_text(result.stderr + result.stdout)
    record = {"rc": result.returncode,
              "elapsed_seconds": round(time.monotonic() - started, 3),
              "stderr_sha256": sha256_bytes(Path(log_path).read_bytes())}
    if output.is_file():
        record["sha256"] = fingerprint(output)
        record["bytes"] = output.stat().st_size
    else:
        record["sha256"] = None
        record["bytes"] = 0
    return record


def seal_outputs(out_dir, records):
    """Digest every produced FASTA before any truth is opened."""
    lines = []
    for (arm, name), record in sorted(records.items()):
        if record["sha256"]:
            lines.append(f"{record['sha256']}  {arm}/{name}.fasta")
    seal = Path(out_dir) / "SEAL.sha256"
    seal.write_text("\n".join(lines) + "\n")
    return seal


def canonical_kmers(sequence, k=31):
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            rc = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            words.add(min(word, rc))
    return words


def score_output(case, output):
    """Post hoc single-truth raw score plus union 31-mer diagnostic."""
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    truth = panel[0][1]
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    truth_words = canonical_kmers(truth)
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0),
            "truth31_union_recovery": (len(truth_words & covered) / len(truth_words)
                                       if truth_words else 0.0)}


def decide(deltas, identity_ok):
    """Binding predeclaration rule over per-pool mean deltas (ON minus OFF)."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    independent = deltas["independent"]
    if mean(independent) < 50:
        reasons.append("independent-mean-delta-below-50")
    if any(delta < 0 for delta in independent):
        reasons.append("independent-regression")
    if sum(delta > 0 for delta in independent) < 14:
        reasons.append("independent-fewer-than-14-improved")
    if mean(deltas["clonal"]) < -25:
        reasons.append("clonal-mean-delta-below-minus-25")
    for pool in OTHER_POOLS:
        if mean(deltas[pool]) < -50:
            reasons.append(f"{pool}-mean-delta-below-minus-50")
    pooled = [delta for pool, values in deltas.items()
              if pool != "independent" for delta in values]
    if mean(pooled) < -10:
        reasons.append("pooled-non-independent-mean-delta-below-minus-10")
    return (not reasons, reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on-bin", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    args = parser.parse_args()
    seeds = tuple(args.seeds)
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin, "on": args.on_bin}

    # Phase A: generate and run. Truth files stay sealed inside cases.
    cases = {(pool, seed): ensure_case(args.data_root, pool, seed)
             for seed in seeds for pool in UMI_POOLS}
    noumi = {seed: ensure_noumi_case(args.data_root, seed) for seed in (940, 941)}
    records = {}

    def run(arm, name, case):
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        records[(arm, name)] = run_arm(binaries[arm], case, output, log)

    for (pool, seed), case in sorted(cases.items()):
        for arm in ("off", "on"):
            run(arm, case_id(pool, seed), case)
    for pool in IDENTITY_POOLS:
        for seed in seeds[:3]:
            run("base", case_id(pool, seed), cases[(pool, seed)])
    for seed, case in sorted(noumi.items()):
        for arm in ("base", "off", "on"):
            run(arm, case.name, case)

    # Phase B: seal every output before scoring anything.
    seal_outputs(out_dir, records)

    # Phase C: identity comparisons on digests alone.
    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity = {"I1": [], "I2": []}
    for pool in IDENTITY_POOLS:
        for seed in seeds[:3]:
            name = case_id(pool, seed)
            identity["I1"].append({"case": name,
                                   "base": digest("base", name),
                                   "off": digest("off", name),
                                   "equal": digest("base", name) == digest("off", name)
                                   and digest("base", name) is not None})
    for seed, case in sorted(noumi.items()):
        values = [digest(arm, case.name) for arm in ("base", "off", "on")]
        identity["I2"].append({"case": case.name, "digests": values,
                                "equal": len(set(values)) == 1 and values[0] is not None})
    identity_ok = all(row["equal"] for rows in identity.values() for row in rows)

    # Phase D: open truth post hoc and score.
    rows = []
    deltas = {pool: [] for pool in UMI_POOLS}
    for (pool, seed), case in sorted(cases.items()):
        name = case_id(pool, seed)
        scored = {}
        for arm in ("off", "on"):
            output = out_dir / arm / f"{name}.fasta"
            scored[arm] = score_output(case, output) \
                if records[(arm, name)]["rc"] == 0 else {
                    "score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0, "truth31_union_recovery": 0.0}
        delta = scored["on"]["score"] - scored["off"]["score"]
        deltas[pool].append(delta)
        rows.append({"case": name, "pool": pool, "seed": seed, "delta": delta,
                     "off": scored["off"], "on": scored["on"]})
    go, reasons = decide(deltas, identity_ok)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE,
        "seeds": list(seeds), "pools": list(UMI_POOLS),
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok,
        "per_pool": {pool: {"mean_delta": mean(values), "deltas": values}
                     for pool, values in deltas.items()},
        "go": go, "no_go_reasons": reasons,
        "cases": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"go": go, "reasons": reasons, "identity_ok": identity_ok,
                      "per_pool_mean_delta": {pool: summary["per_pool"][pool]["mean_delta"]
                                              for pool in UMI_POOLS}}, sort_keys=True))


if __name__ == "__main__":
    main()
