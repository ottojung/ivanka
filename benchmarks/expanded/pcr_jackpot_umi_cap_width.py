"""Width-headroom matrix for the strand copy-multiplicity rule.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel. The sealed v4 harness is reused unchanged; the only
generator addition is the amplification-ladder mixture pool. This is the v5
execution of the never-run width-v1 design on fresh seeds; the binding B1-B5
rule is unchanged.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path
from statistics import mean, median

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_cap_boundary import (
    copy_scale, ensure_noumi_case, independent_improved, suppressed)
from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import (
    PCR_JACKPOT_UMI_MODE, UMI_MIXTURE_LADDER, UMI_MIXTURE_POOL,
    UMI_MIXTURE_STRATUM_MOLECULES, fingerprint, generate_case)

CAPS = (16, 64, 96, 128)
PRIMARY_CAP = 64
PRIMARY_CAPS = CAPS
SEEDS = tuple(range(21260, 21268))
AMPLIFIED_PAIRS = (UMI_MIXTURE_STRATUM_MOLECULES * sum(UMI_MIXTURE_LADDER))
AMPLIFIED_MOLECULES = UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)
WIDTHS = (520, 780, 1040)
PRIMARY_WIDTH = 780

POOLS = {
    **{f"mixture-{width}": {
        "gen": UMI_MIXTURE_POOL,
        "independent": width,
        "pairs": width + AMPLIFIED_PAIRS,
        "molecules": width + AMPLIFIED_MOLECULES,
        "seeds": SEEDS}
       for width in WIDTHS},
    "amplified-only": {
        "gen": UMI_MIXTURE_POOL, "independent": 0,
        "pairs": AMPLIFIED_PAIRS, "molecules": AMPLIFIED_MOLECULES,
        "seeds": SEEDS},
    "independent-1040": {
        "gen": "independent", "independent": 1040,
        "pairs": 1040, "molecules": 1040, "seeds": SEEDS},
    "independent-780": {
        "gen": "independent", "independent": 780,
        "pairs": 780, "molecules": 780, "seeds": SEEDS},
}
PRIMARY_POOL = f"mixture-{PRIMARY_WIDTH}"
OTHER_POOLS = tuple(pool for pool in POOLS if pool != PRIMARY_POOL)
IDENTITY_POOLS = (PRIMARY_POOL, "independent-1040", "amplified-only")
PREDECLARATION = Path(__file__).with_name("PREDECLARATION-v5-width-mixture.md")


def case_name(pool, seed):
    """Mirror the generator's UMI case naming for this pool."""
    spec = POOLS[pool]
    stem = f"pcr_jackpot-{spec['gen']}"
    return f"{stem}-m{spec['molecules']}-s{seed:03d}"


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
            "pairs": spec["pairs"],
            "umi_molecule_count": spec["molecules"],
        }
        if spec["gen"] == UMI_MIXTURE_POOL:
            declared.update({
                "umi_mixture_ladder": list(UMI_MIXTURE_LADDER),
                "umi_mixture_stratum_molecules": UMI_MIXTURE_STRATUM_MOLECULES,
                "umi_independent_molecules": spec["independent"],
            })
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


def decide_width(deltas, identity_ok, arms_ok):
    """Binding rule: B5's independent-width failure is retested with headroom.

    B2 is the named replacement for the v4 width condition: on a wide panel
    that also carries amplification bias, the cap must actually improve the
    score. B3/B5 bound the wide end (no regression), B4 keeps the negative
    control honest.
    """
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not independent_improved(deltas[PRIMARY_POOL]):
        reasons.append("mixture-width-not-improved")
    if mean(deltas["mixture-1040"]) < -50:
        reasons.append("mixture-1040-regression")
    if not suppressed(deltas["amplified-only"]):
        reasons.append("amplified-only-not-suppressed")
    if mean(deltas["independent-1040"]) < -50:
        reasons.append("independent-1040-regression")
    return (not reasons, reasons)


def separating_caps(cap_deltas):
    """Descriptive: caps whose primary-panel mean is not below -50."""
    return [cap for cap in PRIMARY_CAPS if mean(cap_deltas[cap]) >= -50]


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
    noumi = {seed: ensure_noumi_case(args.data_root, seed) for seed in SEEDS[:2]}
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
        if pool == PRIMARY_POOL:
            for cap in PRIMARY_CAPS:
                if cap != PRIMARY_CAP:
                    run(f"on{cap}", name, case)
    for pool in IDENTITY_POOLS:
        run("base", case_name(pool, SEEDS[0]), cases[(pool, SEEDS[0])])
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
        name = case_name(pool, SEEDS[0])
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
    cap_deltas = {cap: [] for cap in PRIMARY_CAPS}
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
        if pool == PRIMARY_POOL:
            row["cap_delta"] = {}
            for cap in PRIMARY_CAPS:
                arm = f"on{cap}"
                value = scored(case, arm, name)["score"] - off["score"]
                cap_deltas[cap].append(value)
                row["cap_delta"][str(cap)] = value
        rows.append(row)
    go, reasons = decide_width(deltas, identity_ok, arms_ok)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-width-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "cap-width-v5",
        "primary_cap": PRIMARY_CAP, "primary_pool": PRIMARY_POOL,
        "caps": list(CAPS), "seeds": list(SEEDS),
        "widths": list(WIDTHS),
        "mixture_ladder": list(UMI_MIXTURE_LADDER),
        "mixture_stratum_molecules": UMI_MIXTURE_STRATUM_MOLECULES,
        "amplified_pairs": AMPLIFIED_PAIRS,
        "amplified_molecules": AMPLIFIED_MOLECULES,
        "pools": list(POOLS),
        "predeclaration_sha256": hashlib.sha256(
            PREDECLARATION.read_bytes()).hexdigest(),
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok, "arms_ok": arms_ok,
        "per_pool": {pool: {"mean_delta": mean(values), "deltas": values,
                            "off_fraction_mean": mean(
                                row["off"]["fraction"] for row in rows
                                if row["pool"] == pool)}
                     for pool, values in deltas.items()},
        "cap_deltas": {str(cap): {"mean_delta": mean(values),
                                 "deltas": values}
                       for cap, values in cap_deltas.items()},
        "separating_caps_descriptive": separating_caps(cap_deltas),
        "copy_scale_upper_bound": {
            pool: {"median": median(values), "max": max(values),
                   "molecules": len(values)}
            for pool, values in copies.items()},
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
                          for pool in POOLS},
                      "cap_mean_delta": {
                          cap: summary["cap_deltas"][str(cap)]["mean_delta"]
                          for cap in PRIMARY_CAPS}}, sort_keys=True))


if __name__ == "__main__":
    main()
