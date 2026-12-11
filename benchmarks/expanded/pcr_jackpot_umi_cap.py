"""Matched native-only cap-sensitivity matrix for the strand copy-multiplicity rule.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of the
same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel.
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

PRIMARY_CAP = 64
SWEEP_CAPS = (32, 128, 256, 512, 1024)
SWEEP_SEEDS = tuple(range(1040, 1048))
FIXED_SEEDS = tuple(range(1040, 1056))
BROAD_SEEDS = tuple(range(1056, 1072))
BROAD_INSERTS = (180, 284)
DENSE_MOLECULES = 520

POOLS = {
    "jackpot": {"gen": "jackpot", "pairs": 10000, "molecules": 13,
                "seeds": FIXED_SEEDS},
    "clonal": {"gen": "clonal", "pairs": 10000, "molecules": 1,
               "seeds": FIXED_SEEDS},
    "independent": {"gen": "independent", "pairs": 13, "molecules": 13,
                    "seeds": FIXED_SEEDS},
    "coordinate-collision": {"gen": "coordinate-collision", "pairs": 2000,
                             "molecules": 2, "seeds": FIXED_SEEDS},
    "umi-collision": {"gen": "umi-collision", "pairs": 2000, "molecules": 2,
                      "seeds": FIXED_SEEDS},
    "umi-error": {"gen": "umi-error", "pairs": 2000, "molecules": 1,
                  "seeds": FIXED_SEEDS},
    "jackpot-dense": {"gen": "jackpot", "pairs": 20000,
                      "molecules": DENSE_MOLECULES, "seeds": FIXED_SEEDS},
    "independent-dense": {"gen": "independent", "pairs": DENSE_MOLECULES,
                          "molecules": DENSE_MOLECULES, "seeds": FIXED_SEEDS},
    "jackpot-broad": {"gen": "jackpot", "pairs": 10000, "molecules": 13,
                      "seeds": BROAD_SEEDS, "inserts": BROAD_INSERTS},
    "jackpot-dense-broad": {"gen": "jackpot", "pairs": 20000,
                            "molecules": DENSE_MOLECULES,
                            "seeds": BROAD_SEEDS, "inserts": BROAD_INSERTS},
    "independent-dense-broad": {"gen": "independent",
                                "pairs": DENSE_MOLECULES,
                                "molecules": DENSE_MOLECULES,
                                "seeds": BROAD_SEEDS,
                                "inserts": BROAD_INSERTS},
}
CORE_POOLS = ("clonal", "jackpot", "jackpot-dense", "independent-dense")
IDENTITY_POOLS = ("jackpot", "independent", "coordinate-collision")
SAFE_POOLS = ("independent", "independent-dense", "independent-dense-broad",
              "jackpot-dense", "jackpot-dense-broad", "umi-error")
PREDECLARATION_SHA256 = {
    "cap-v3": "8ed0bb3fda72b1cf1707fe3cd8eef4ef03bbfabfb08fa5e5bbbc17a5f64b4152",
}


def case_name(pool, seed):
    """Mirror the generator's UMI case naming for this pool."""
    spec = POOLS[pool]
    stem = f"pcr_jackpot-{spec['gen']}"
    if spec["molecules"] == 13:
        return f"{stem}-s{seed:03d}"
    return f"{stem}-m{spec['molecules']}-s{seed:03d}"


def expected_total(spec):
    """Pair count the generator produces for one pool."""
    return spec["molecules"] if spec["gen"] == "independent" else spec["pairs"]


def ensure_case(data_root, pool, seed):
    """Generate one declared UMI case, or verify an existing one's digests."""
    spec = POOLS[pool]
    case = Path(data_root) / case_name(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": spec["gen"],
            "seed": seed,
            "pairs": expected_total(spec),
            "umi_molecule_count": spec["molecules"],
            "umi_insert_range": list(spec["inserts"]) if "inserts" in spec else None,
        }
        for key, value in declared.items():
            observed = manifest.get(key)
            if key == "umi_insert_range" and value is None:
                if observed is not None:
                    raise ValueError(f"existing case has an insert range: {case}")
            elif observed != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, spec["pairs"],
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=spec["gen"],
            umi_molecules=spec["molecules"],
            umi_insert_range=spec.get("inserts"))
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
        if (manifest.get("synthetic_mode") is not None
                or manifest.get("seed") != seed
                or manifest.get("pairs") != pairs):
            raise ValueError(f"existing case is not the declared no-UMI case: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(data_root, "pcr_jackpot", seed, pairs)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def score_output(case, output):
    """Post hoc single-truth raw score on a sealed output."""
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


def _suppressed(values, strict=False):
    hits = sum(value < 0 if strict else value <= 0 for value in values)
    return mean(values) <= -100 and hits >= 14


def decide_primary(deltas, identity_ok, arms_ok):
    """Binding primary-cap rule over per-pool mean deltas (ON minus OFF)."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not _suppressed(deltas["clonal"], strict=True):
        reasons.append("clonal-not-suppressed")
    for pool in ("jackpot", "jackpot-broad"):
        if not _suppressed(deltas[pool]):
            reasons.append(f"{pool}-not-suppressed")
    for pool in ("jackpot-dense", "jackpot-dense-broad"):
        if mean(deltas[pool]) < -50:
            reasons.append(f"{pool}-regression")
    for pool in ("independent-dense", "independent-dense-broad"):
        values = deltas[pool]
        if (mean(values) < 50 or any(value < 0 for value in values)
                or sum(value > 0 for value in values) < 14):
            reasons.append(f"{pool}-not-improved")
    if mean(deltas["independent"]) < -50:
        reasons.append("independent-regression")
    for pool in ("coordinate-collision", "umi-collision", "umi-error"):
        if mean(deltas[pool]) > 50:
            reasons.append(f"{pool}-profit")
    safe = [value for pool in SAFE_POOLS for value in deltas[pool]]
    if mean(safe) < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return (not reasons, reasons)


def core_separates(deltas):
    """Eight-seed core separation used only for the cap-sensitivity sweep."""
    reasons = []
    clonal = deltas["clonal"]
    if mean(clonal) > -100 or sum(value < 0 for value in clonal) < 7:
        reasons.append("clonal-not-suppressed")
    jackpot = deltas["jackpot"]
    if mean(jackpot) > -100 or sum(value <= 0 for value in jackpot) < 7:
        reasons.append("jackpot-not-suppressed")
    if mean(deltas["jackpot-dense"]) < -50:
        reasons.append("jackpot-dense-regression")
    dense = deltas["independent-dense"]
    if (mean(dense) < 50 or any(value < 0 for value in dense)
            or sum(value > 0 for value in dense) < 7):
        reasons.append("independent-dense-not-improved")
    return (not reasons, reasons)


def decide_sensitivity(primary_go, core):
    """Binding cap-sensitivity rule: robust through 4x, falsified at 16x."""
    reasons = []
    if not primary_go:
        reasons.append("primary-panel-no-go")
    for cap in (128, 256):
        if not core[cap][0]:
            reasons.append(f"cap-{cap}-not-separating")
    if core[1024][0]:
        reasons.append("cap-1024-still-separating")
    return (not reasons, reasons)


def separating_caps(core):
    return [cap for cap in sorted(core) if core[cap][0]]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on-bin", type=Path, required=True,
                        help="strand experiment at the primary cap")
    for cap in SWEEP_CAPS:
        parser.add_argument(f"--on-bin-{cap}", type=Path, required=True)
    parser.add_argument("--seeds", type=int, nargs="+", default=None)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin,
                f"on{PRIMARY_CAP}": args.on_bin}
    for cap in SWEEP_CAPS:
        binaries[f"on{cap}"] = getattr(args, f"on_bin_{cap}")
    seeds = {pool: tuple(args.seeds or spec["seeds"])
             for pool, spec in POOLS.items()}
    sweep_seeds = tuple(args.seeds or SWEEP_SEEDS)

    started = time.monotonic()
    # Phase A: generate and run. Truth files stay sealed inside cases.
    cases = {}
    for pool, spec in POOLS.items():
        for seed in seeds[pool]:
            cases[(pool, seed)] = ensure_case(args.data_root, pool, seed)
    noumi = {seed: ensure_noumi_case(args.data_root, seed)
             for seed in FIXED_SEEDS[:2]}
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in list(cases.values()) + list(noumi.values())}
    (out_dir / "case-manifests.json").parent.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    out_dir.mkdir(parents=True, exist_ok=True)
    records = {}
    records_path = out_dir / "runs.jsonl"
    if records_path.is_file():
        for line in records_path.read_text().splitlines():
            row = json.loads(line)
            output = out_dir / row["arm"] / f"{row['name']}.fasta"
            record = row["record"]
            if (output.is_file() and record["sha256"]
                    and fingerprint(output) == record["sha256"]):
                records[(row["arm"], row["name"])] = record

    def run(arm, name, case):
        if (arm, name) in records:
            return
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        record = run_arm(binaries[arm], case, output, log)
        records[(arm, name)] = record
        with records_path.open("a") as handle:
            handle.write(json.dumps({"arm": arm, "name": name,
                                     "record": record}, sort_keys=True) + "\n")

    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        run("off", name, case)
        run(f"on{PRIMARY_CAP}", name, case)
    for pool in CORE_POOLS:
        for seed in sweep_seeds:
            name = case_name(pool, seed)
            for cap in SWEEP_CAPS:
                run(f"on{cap}", name, cases[(pool, seed)])
    for pool in IDENTITY_POOLS:
        for seed in FIXED_SEEDS[:3]:
            run("base", case_name(pool, seed), cases[(pool, seed)])
    for seed, case in sorted(noumi.items()):
        for arm in ("base", "off", f"on{PRIMARY_CAP}"):
            run(arm, case.name, case)

    # Phase B: seal every output before scoring anything.
    seal_outputs(out_dir, records)

    # Phase C: identity comparisons on digests alone.
    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity = {"I1": [], "I2": []}
    for pool in IDENTITY_POOLS:
        for seed in FIXED_SEEDS[:3]:
            name = case_name(pool, seed)
            identity["I1"].append({"case": name,
                                   "base": digest("base", name),
                                   "off": digest("off", name),
                                   "equal": digest("base", name) == digest("off", name)
                                   and digest("base", name) is not None})
    for seed, case in sorted(noumi.items()):
        values = [digest(arm, case.name)
                  for arm in ("base", "off", f"on{PRIMARY_CAP}")]
        identity["I2"].append({"case": case.name, "digests": values,
                               "equal": len(set(values)) == 1
                               and values[0] is not None})
    identity_ok = all(row["equal"] for rows in identity.values() for row in rows)
    arms_ok = all(record["rc"] == 0 for record in records.values())

    # Phase D: open truth post hoc and score.
    cached = {}

    def scored(case, arm, name):
        key = (arm, name)
        if key not in cached:
            cached[key] = score_output(case, out_dir / arm / f"{name}.fasta") \
                if records[key]["rc"] == 0 else {
                    "score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0}
        return cached[key]

    rows = []
    deltas = {pool: [] for pool in POOLS}
    sweep = {cap: {pool: [] for pool in CORE_POOLS} for cap in SWEEP_CAPS}
    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        off = scored(case, "off", name)
        on = scored(case, f"on{PRIMARY_CAP}", name)
        delta = on["score"] - off["score"]
        deltas[pool].append(delta)
        row = {"case": name, "pool": pool, "seed": seed, "delta": delta,
               "off": off, "on": on}
        if pool in CORE_POOLS and seed in sweep_seeds:
            row["sweep_delta"] = {}
            for cap in SWEEP_CAPS:
                arm = f"on{cap}"
                arm_score = scored(case, arm, name)
                value = arm_score["score"] - off["score"]
                sweep[cap][pool].append(value)
                row["sweep_delta"][str(cap)] = value
        rows.append(row)
    primary_go, primary_reasons = decide_primary(deltas, identity_ok, arms_ok)
    core = {cap: core_separates(sweep[cap]) for cap in SWEEP_CAPS}
    go, reasons = decide_sensitivity(primary_go, core)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "cap-v3",
        "primary_cap": PRIMARY_CAP, "sweep_caps": list(SWEEP_CAPS),
        "sweep_seeds": list(sweep_seeds), "broad_inserts": list(BROAD_INSERTS),
        "dense_molecules": DENSE_MOLECULES,
        "pools": list(POOLS),
        "seeds": {pool: list(values) for pool, values in seeds.items()},
        "predeclaration_sha256": PREDECLARATION_SHA256["cap-v3"],
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok, "arms_ok": arms_ok,
        "per_pool": {pool: {"mean_delta": mean(values), "deltas": values}
                     for pool, values in deltas.items()},
        "sweep": {str(cap): {"separates": core[cap][0],
                            "reasons": core[cap][1],
                            "per_pool": {pool: {"mean_delta": mean(values),
                                                "deltas": values}
                                         for pool, values in sweep[cap].items()}}
                  for cap in SWEEP_CAPS},
        "separating_caps": separating_caps(core),
        "primary_go": primary_go, "primary_no_go_reasons": primary_reasons,
        "go": go, "no_go_reasons": reasons,
        "cases": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"go": go, "reasons": reasons,
                      "primary_go": primary_go,
                      "primary_reasons": primary_reasons,
                      "separating_caps": summary["separating_caps"],
                      "identity_ok": identity_ok, "arms_ok": arms_ok,
                      "per_pool_mean_delta": {
                          pool: summary["per_pool"][pool]["mean_delta"]
                          for pool in POOLS}}, sort_keys=True))


if __name__ == "__main__":
    main()
