"""Matched native-only experiment for strand-invariant fragment-coordinate admissibility with a copy-multiplicity cap.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed or audit path. This is benchmark analysis of a default-off experiment
feature, not an integrated MiCall panel.
"""
import argparse
import json
import time
from pathlib import Path
from statistics import mean

from benchmarks.expanded.score import read_fasta, reference_truths
from benchmarks.raw_multitruth_alignment import score_panel

from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

SEEDS = tuple(range(1008, 1024))
DENSE_MOLECULES = 260
POOLS = ("jackpot", "clonal", "independent", "coordinate-collision",
         "umi-collision", "umi-error", "jackpot-dense", "independent-dense")
GEN_POOL = {"jackpot-dense": "jackpot", "independent-dense": "independent"}
PAIRS = {"jackpot": 10000, "clonal": 10000, "independent": 13,
         "coordinate-collision": 2000, "umi-collision": 2000,
         "umi-error": 2000, "jackpot-dense": 10000,
         "independent-dense": DENSE_MOLECULES}
MOLECULES = {"jackpot-dense": DENSE_MOLECULES,
             "independent-dense": DENSE_MOLECULES}
IDENTITY_POOLS = ("jackpot", "independent", "coordinate-collision")
SAFE_POOLS = ("independent", "independent-dense", "jackpot-dense",
              "umi-error")


def case_name(pool, seed):
    if pool in MOLECULES:
        return (f"pcr_jackpot-{GEN_POOL[pool]}-m{MOLECULES[pool]}-s{seed:03d}")
    return f"pcr_jackpot-{pool}-s{seed:03d}"


def ensure_case(data_root, pool, seed):
    """Generate one UMI case, or verify a pre-existing one's read digests."""
    gen_pool = GEN_POOL.get(pool, pool)
    molecules = MOLECULES.get(pool, 13)
    case = Path(data_root) / case_name(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        if (manifest.get("synthetic_mode") != PCR_JACKPOT_UMI_MODE
                or manifest.get("umi_pool") != gen_pool
                or manifest.get("seed") != seed
                or manifest.get("umi_molecule_count") != molecules):
            raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, PAIRS[pool],
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=gen_pool,
            umi_molecules=molecules)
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


def score_output(case, output):
    """Post hoc single-truth raw score plus union 31-mer diagnostic."""
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    if len(panel) != 1:
        raise ValueError(f"expected one qualifying truth in {case}")
    contigs = read_fasta(output) if Path(output).is_file() else []
    result = score_panel(panel, contigs)
    return {"score": result["score"],
            "fraction": result["per_truth"][panel[0][0]]["fraction"],
            "contig_count": len(contigs),
            "max_contig_len": max((len(c) for c in contigs), default=0)}


def decide(deltas, identity_ok, arms_ok):
    """Binding predeclaration rule over per-pool mean deltas (ON minus OFF)."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    clonal = deltas["clonal"]
    if mean(clonal) > -100 or sum(delta < 0 for delta in clonal) < 14:
        reasons.append("clonal-not-suppressed")
    jackpot = deltas["jackpot"]
    if mean(jackpot) > -100 or sum(delta <= 0 for delta in jackpot) < 14:
        reasons.append("jackpot-not-suppressed")
    if mean(deltas["jackpot-dense"]) < -50:
        reasons.append("jackpot-dense-regression")
    dense = deltas["independent-dense"]
    if (mean(dense) < 50 or any(delta < 0 for delta in dense)
            or sum(delta > 0 for delta in dense) < 14):
        reasons.append("independent-dense-not-improved")
    if mean(deltas["independent"]) < -50:
        reasons.append("independent-regression")
    if mean(deltas["coordinate-collision"]) > 50:
        reasons.append("coordinate-collision-profit")
    if mean(deltas["umi-collision"]) > 50:
        reasons.append("umi-collision-profit")
    if mean(deltas["umi-error"]) > 50:
        reasons.append("umi-error-profit")
    safe = [delta for pool in SAFE_POOLS for delta in deltas[pool]]
    if mean(safe) < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return (not reasons, reasons)


PREDECLARATION_SHA256 = {
    "strand": "9438052e00daf02ca4197b40ef2f67112996c76cff7005cd051a8e962a70aa53",
    "strand-v2": "d355a95ae379b5569653f62936cef85beced33ca79c7f7675543ddd4681efaf9",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on-bin", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=list(SEEDS))
    parser.add_argument("--rule", choices=sorted(PREDECLARATION_SHA256),
                        default="strand-v2")
    args = parser.parse_args()
    seeds = tuple(args.seeds)
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin, "on": args.on_bin}

    # Phase A: generate and run. Truth files stay sealed inside cases.
    started = time.monotonic()
    cases = {(pool, seed): ensure_case(args.data_root, pool, seed)
             for seed in seeds for pool in POOLS}
    noumi = {seed: ensure_noumi_case(args.data_root, seed)
             for seed in seeds[:2]}
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in list(cases.values()) + list(noumi.values())}
    (out_dir / "case-manifests.json").parent.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    records = {}

    def run(arm, name, case):
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        records[(arm, name)] = run_arm(binaries[arm], case, output, log)

    for (pool, seed), case in sorted(cases.items()):
        for arm in ("off", "on"):
            run(arm, case_name(pool, seed), case)
    for pool in IDENTITY_POOLS:
        for seed in seeds[:3]:
            run("base", case_name(pool, seed), cases[(pool, seed)])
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
            name = case_name(pool, seed)
            identity["I1"].append({"case": name,
                                   "base": digest("base", name),
                                   "off": digest("off", name),
                                   "equal": digest("base", name) == digest("off", name)
                                   and digest("base", name) is not None})
    for seed, case in sorted(noumi.items()):
        values = [digest(arm, case.name) for arm in ("base", "off", "on")]
        identity["I2"].append({"case": case.name, "digests": values,
                               "equal": len(set(values)) == 1
                               and values[0] is not None})
    identity_ok = all(row["equal"] for rows in identity.values() for row in rows)
    arms_ok = all(record["rc"] == 0 for record in records.values())

    # Phase D: open truth post hoc and score.
    rows = []
    deltas = {pool: [] for pool in POOLS}
    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        scored = {}
        for arm in ("off", "on"):
            scored[arm] = score_output(case, out_dir / arm / f"{name}.fasta") \
                if records[(arm, name)]["rc"] == 0 else {
                    "score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0}
        delta = scored["on"]["score"] - scored["off"]["score"]
        deltas[pool].append(delta)
        rows.append({"case": name, "pool": pool, "seed": seed, "delta": delta,
                     "off": scored["off"], "on": scored["on"]})
    go, reasons = decide(deltas, identity_ok, arms_ok)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-strand-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "dense_molecules": DENSE_MOLECULES,
        "experiment_rule": args.rule,
        "seeds": list(seeds), "pools": list(POOLS),
        "predeclaration_sha256": PREDECLARATION_SHA256[args.rule],
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok, "arms_ok": arms_ok,
        "per_pool": {pool: {"mean_delta": mean(values), "deltas": values}
                     for pool, values in deltas.items()},
        "go": go, "no_go_reasons": reasons,
        "cases": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"go": go, "reasons": reasons,
                      "identity_ok": identity_ok, "arms_ok": arms_ok,
                      "per_pool_mean_delta": {
                          pool: summary["per_pool"][pool]["mean_delta"]
                          for pool in POOLS}}, sort_keys=True))


if __name__ == "__main__":
    main()
