"""Cap-boundary and dense-headroom matrix for the strand copy-multiplicity rule.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel. The sealed v3 harness is reused unchanged.
"""
import argparse
import json
import time
from pathlib import Path
from statistics import mean, median

from benchmarks.expanded.score import reference_truths
from benchmarks.raw_multitruth_alignment import score_panel

from .pcr_jackpot_umi_cap import core_separates, score_output
from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

CAPS = (16, 32, 64, 96, 128)
PRIMARY_CAP = 64
CORE_SWEEP_CAPS = (16, 32, 96, 128)
DENSE_CAPS = (64, 96, 128)
SWEEP_SEEDS = tuple(range(1072, 1080))
CORE_SEEDS = tuple(range(1072, 1088))
DEPTH_SEEDS = tuple(range(1088, 1096))
WIDTH_SEEDS = tuple(range(1096, 1104))
DENSE_MOLECULES = 520
WIDE_MOLECULES = 1040
CORE_POOLS = ("clonal", "jackpot", "jackpot-dense", "independent-dense")
IDENTITY_POOLS = ("jackpot", "independent", "coordinate-collision")
SAFE_POOLS = ("independent", "independent-dense", "jackpot-dense", "umi-error")
PREDECLARATION_SHA256 = (
    "a8b868891c871342a0be3ce02fc267f9b72308cd17216d437716a14ce1bdccc9")

POOLS = {
    "clonal": {"gen": "clonal", "pairs": 10000, "molecules": 1,
               "seeds": CORE_SEEDS},
    "jackpot": {"gen": "jackpot", "pairs": 10000, "molecules": 13,
                "seeds": CORE_SEEDS},
    "independent": {"gen": "independent", "pairs": 13, "molecules": 13,
                    "seeds": CORE_SEEDS},
    "coordinate-collision": {"gen": "coordinate-collision", "pairs": 2000,
                             "molecules": 2, "seeds": CORE_SEEDS},
    "umi-collision": {"gen": "umi-collision", "pairs": 2000, "molecules": 2,
                      "seeds": CORE_SEEDS},
    "umi-error": {"gen": "umi-error", "pairs": 2000, "molecules": 1,
                  "seeds": CORE_SEEDS},
    "jackpot-dense": {"gen": "jackpot", "pairs": 20000,
                      "molecules": DENSE_MOLECULES, "seeds": CORE_SEEDS},
    "independent-dense": {"gen": "independent", "pairs": DENSE_MOLECULES,
                          "molecules": DENSE_MOLECULES, "seeds": CORE_SEEDS},
    "jackpot-depth": {"gen": "jackpot", "pairs": 40000,
                      "molecules": DENSE_MOLECULES, "seeds": DEPTH_SEEDS},
    "independent-depth": {"gen": "independent", "pairs": DENSE_MOLECULES,
                          "molecules": DENSE_MOLECULES, "seeds": DEPTH_SEEDS},
    "jackpot-width": {"gen": "jackpot", "pairs": 40000,
                      "molecules": WIDE_MOLECULES, "seeds": WIDTH_SEEDS},
    "independent-width": {"gen": "independent", "pairs": WIDE_MOLECULES,
                          "molecules": WIDE_MOLECULES, "seeds": WIDTH_SEEDS},
}
DENSE_PANELS = {
    "depth": ("jackpot-depth", "independent-depth"),
    "width": ("jackpot-width", "independent-width"),
}
# The predeclared 8-pool sweep runs on the pools generated from CORE_SEEDS;
# depth and width pools have disjoint seeds and are swept by DENSE_CAPS only.
SWEEP_POOLS = tuple(pool for pool, spec in POOLS.items()
                    if spec["seeds"] == CORE_SEEDS)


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
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, spec["pairs"],
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=spec["gen"],
            umi_molecules=spec["molecules"])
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


def required_hits(values):
    """ceil(7n/8): the v2/v3 per-case majority bound for n seeds."""
    return (7 * len(values) + 7) // 8


def suppressed(values, strict=False):
    """Mean <= -100 with a per-case majority on the declared side of zero."""
    hits = sum(value < 0 if strict else value <= 0 for value in values)
    return mean(values) <= -100 and hits >= required_hits(values)


def dense_survives(values):
    return mean(values) >= -50


def independent_improved(values):
    return (mean(values) >= 50 and all(value >= 0 for value in values)
            and sum(value > 0 for value in values) >= required_hits(values))


def decide_primary(deltas, identity_ok, arms_ok):
    """Binding cap-64 rule over the 16-seed core panel."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not suppressed(deltas["clonal"], strict=True):
        reasons.append("clonal-not-suppressed")
    if not suppressed(deltas["jackpot"]):
        reasons.append("jackpot-not-suppressed")
    if not dense_survives(deltas["jackpot-dense"]):
        reasons.append("jackpot-dense-regression")
    if not independent_improved(deltas["independent-dense"]):
        reasons.append("independent-dense-not-improved")
    if mean(deltas["independent"]) < -50:
        reasons.append("independent-regression")
    for pool in ("coordinate-collision", "umi-collision", "umi-error"):
        if mean(deltas[pool]) > 50:
            reasons.append(f"{pool}-profit")
    safe = [value for pool in SAFE_POOLS for value in deltas[pool]]
    if mean(safe) < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return (not reasons, reasons)


def decide_dense_panel(deltas):
    """Positive panel must survive: jackpot not suppressed, independent better."""
    reasons = []
    if not dense_survives(deltas["jackpot"]):
        reasons.append("jackpot-dense-regression")
    if not independent_improved(deltas["independent"]):
        reasons.append("independent-not-improved")
    return (not reasons, reasons)


def decide_boundary(primary_go, core, dense):
    """Binding v4 rule: lower probe 16, robust 32-128, dense headroom at two caps."""
    reasons = []
    if not primary_go:
        reasons.append("primary-panel-no-go")
    for cap in (32, 64, 96, 128):
        if not core[cap][0]:
            reasons.append(f"cap-{cap}-not-separating")
    if core[16][0]:
        reasons.append("cap-16-still-separating")
    if not dense["depth"][128][0]:
        reasons.append("depth-panel-not-surviving-at-128")
    if not dense["width"][64][0]:
        reasons.append("width-panel-not-surviving-at-64")
    return (not reasons, reasons)


def separating(caps, decisions):
    return [cap for cap in caps if decisions[cap][0]]


def copy_scale(case):
    """Per-molecule pair counts from the post hoc molecule labels.

    This is an upper bound on the assembler's per-(molecule, placement) copy
    count: one molecule keeps one fragment, but its reads may still split
    across matched suffix lengths.
    """
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    labels = json.loads(
        (Path(case) / manifest["molecule_labels_file"]).read_text())
    counts = {}
    for pair in labels["pairs"]:
        key = (pair["molecule"], pair["fragment_start"], pair["fragment_insert"])
        counts[key] = counts.get(key, 0) + 1
    return list(counts.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    for cap in CAPS:
        parser.add_argument(f"--on-bin-{cap}", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin}
    for cap in CAPS:
        binaries[f"on{cap}"] = getattr(args, f"on_bin_{cap}")

    started = time.monotonic()
    # Phase A: generate and run. Truth files stay sealed inside cases.
    cases = {}
    for pool, spec in POOLS.items():
        for seed in spec["seeds"]:
            cases[(pool, seed)] = ensure_case(args.data_root, pool, seed)
    noumi = {seed: ensure_noumi_case(args.data_root, seed)
             for seed in CORE_SEEDS[:2]}
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in list(cases.values()) + list(noumi.values())}
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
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
    for pool in SWEEP_POOLS:
        for seed in SWEEP_SEEDS:
            name = case_name(pool, seed)
            for cap in CORE_SWEEP_CAPS:
                run(f"on{cap}", name, cases[(pool, seed)])
    for panel in DENSE_PANELS.values():
        for pool in panel:
            for seed in POOLS[pool]["seeds"]:
                name = case_name(pool, seed)
                for cap in (96, 128):
                    run(f"on{cap}", name, cases[(pool, seed)])
    for pool in IDENTITY_POOLS:
        for seed in CORE_SEEDS[:3]:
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
        for seed in CORE_SEEDS[:3]:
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
    sweep = {cap: {pool: [] for pool in CORE_POOLS} for cap in CAPS}
    dense = {panel: {cap: {role: [] for role in ("jackpot", "independent")}
                     for cap in DENSE_CAPS}
             for panel in DENSE_PANELS}
    copies = {pool: [] for pool in POOLS}
    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        off = scored(case, "off", name)
        on = scored(case, f"on{PRIMARY_CAP}", name)
        delta = on["score"] - off["score"]
        deltas[pool].append(delta)
        copies[pool].extend(copy_scale(case))
        row = {"case": name, "pool": pool, "seed": seed, "delta": delta,
               "off": off, "on": on}
        if pool in CORE_POOLS and seed in SWEEP_SEEDS:
            row["sweep_delta"] = {}
            for cap in CAPS:
                arm = f"on{cap}"
                value = scored(case, arm, name)["score"] - off["score"]
                sweep[cap][pool].append(value)
                row["sweep_delta"][str(cap)] = value
        for panel, (jackpot_pool, independent_pool) in DENSE_PANELS.items():
            if pool in (jackpot_pool, independent_pool):
                role = "jackpot" if pool == jackpot_pool else "independent"
                row["dense_delta"] = {}
                for cap in DENSE_CAPS:
                    arm = f"on{cap}"
                    value = scored(case, arm, name)["score"] - off["score"]
                    dense[panel][cap][role].append(value)
                    row["dense_delta"][str(cap)] = value
        rows.append(row)
    primary_go, primary_reasons = decide_primary(deltas, identity_ok, arms_ok)
    core = {cap: core_separates(sweep[cap]) for cap in CAPS}
    dense_decisions = {panel: {cap: decide_dense_panel(dense[panel][cap])
                               for cap in DENSE_CAPS}
                       for panel in DENSE_PANELS}
    go, reasons = decide_boundary(primary_go, core, dense_decisions)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-boundary-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "cap-v4",
        "primary_cap": PRIMARY_CAP, "caps": list(CAPS),
        "sweep_seeds": list(SWEEP_SEEDS),
        "dense_molecules": DENSE_MOLECULES, "wide_molecules": WIDE_MOLECULES,
        "pools": list(POOLS),
        "seeds": {pool: list(spec["seeds"]) for pool, spec in POOLS.items()},
        "predeclaration_sha256": PREDECLARATION_SHA256,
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
                  for cap in CAPS},
        "separating_caps": separating(CAPS, core),
        "dense": {panel: {str(cap): {"survives": dense_decisions[panel][cap][0],
                                    "reasons": dense_decisions[panel][cap][1],
                                    "per_pool": {
                                        role: {"mean_delta": mean(values),
                                               "deltas": values}
                                        for role, values in dense[panel][cap].items()}}
                          for cap in DENSE_CAPS}
                  for panel in DENSE_PANELS},
        "dense_separating_caps": {
            panel: separating(DENSE_CAPS, dense_decisions[panel])
            for panel in DENSE_PANELS},
        "copy_scale_upper_bound": {
            pool: {"median": median(values), "max": max(values),
                   "molecules": len(values)}
            for pool, values in copies.items()},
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
                      "dense_separating_caps": summary["dense_separating_caps"],
                      "identity_ok": identity_ok, "arms_ok": arms_ok,
                      "per_pool_mean_delta": {
                          pool: summary["per_pool"][pool]["mean_delta"]
                          for pool in POOLS}}, sort_keys=True))


if __name__ == "__main__":
    main()
