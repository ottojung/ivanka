"""Repeat-copy exchange matrix for the dense-jackpot cap-64 regression.

The v4 dense panel had one large cap-64 regression while fifteen seeds were
exactly neutral. Post hoc comparison of the sealed v4 outputs shows the
regressed seed is a repeat-copy exchange: ON64 and OFF have the same canonical
31-mer set, but ON64 traverses one repeat copy twice and skips the other, so its
wrap-around junction cannot be aligned in one piece to the linear truth. The
neutral seeds are either identical or reverse-complement equivalent.

This matrix tests that mechanism on fresh seeds. Phases are strictly ordered:
generate cases, run the cap arms with only read paths, seal every output by
digest, and only then open the sealed truth for post hoc raw alignment
scoring. The cap ladder (64/96/128) runs on every path-changed seed plus a
fixed control block, because the cap is non-binding when no placement exceeds
it. This is benchmark analysis of a default-off experiment feature, not an
integrated MiCall panel.
"""
import argparse
import json
import time
from pathlib import Path
from statistics import mean

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_molecule import clear_partial, run_arm, seal_outputs
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

DENSE_SEEDS = tuple(range(1104, 1152))
CONTROL_SEEDS = DENSE_SEEDS[:8]
IDENTITY_SEEDS = DENSE_SEEDS[:3]
NOUMI_SEEDS = DENSE_SEEDS[:2]
DENSE_MOLECULES = 520
DENSE_PAIRS = 20000
PRIMARY_CAP = 64
LADDER_CAPS = (96, 128)
KMER = 31
REGRESSION_MARGIN = -100.0
MIN_DIFFERING = 6
IDENTITY_POOLS = {
    "jackpot": {"gen": "jackpot", "pairs": 10000, "molecules": 13},
    "independent": {"gen": "independent", "pairs": 13, "molecules": 13},
    "coordinate-collision": {"gen": "coordinate-collision", "pairs": 2000,
                             "molecules": 2},
}
PREDECLARATION_SHA256 = (
    "fcda3240052ec1ea1b5a804b04734bdde56a7cbbdb656bbfd513ed7053d30b79")


def dense_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed:03d}"


def identity_case_name(pool, seed):
    spec = IDENTITY_POOLS[pool]
    if spec["molecules"] == 13:
        return f"pcr_jackpot-{spec['gen']}-s{seed:03d}"
    return f"pcr_jackpot-{spec['gen']}-m{spec['molecules']}-s{seed:03d}"


def verified_case(data_root, name, declared, generate):
    """Generate one declared case, or verify an existing one's read digests."""
    case = Path(data_root) / name
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate()
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_dense_case(data_root, seed):
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": "jackpot",
                "seed": seed, "pairs": DENSE_PAIRS,
                "umi_molecule_count": DENSE_MOLECULES,
                "umi_insert_range": None}
    return verified_case(
        data_root, dense_case_name(seed), declared,
        lambda: generate_case(data_root, "pcr_jackpot", seed, DENSE_PAIRS,
                              umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
                              umi_molecules=DENSE_MOLECULES))


def ensure_identity_case(data_root, pool, seed):
    spec = IDENTITY_POOLS[pool]
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE, "umi_pool": spec["gen"],
                "seed": seed, "pairs": spec["pairs"],
                "umi_molecule_count": spec["molecules"],
                "umi_insert_range": None}
    return verified_case(
        data_root, identity_case_name(pool, seed), declared,
        lambda: generate_case(data_root, "pcr_jackpot", seed, spec["pairs"],
                              umi_mode=PCR_JACKPOT_UMI_MODE,
                              umi_pool=spec["gen"],
                              umi_molecules=spec["molecules"]))


def ensure_noumi_case(data_root, seed, pairs=2000):
    declared = {"synthetic_mode": None, "seed": seed, "pairs": pairs}
    return verified_case(
        data_root, f"pcr_jackpot-s{seed:03d}", declared,
        lambda: generate_case(data_root, "pcr_jackpot", seed, pairs))


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical_sequence(sequence):
    """A contig and its reverse complement are one orientation class."""
    return min(sequence, reverse_complement(sequence))


def canonical_kmers(sequence, k=KMER):
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            words.add(min(word, reverse_complement(word)))
    return words


def contig_sequences(path):
    from .score import read_fasta
    return read_fasta(path) if Path(path).is_file() else []


def classify(off_path, on_path):
    """Structural relation between one OFF/ON pair of sealed FASTA files.

    orientation-equal: the contig sets agree up to reverse complement, which
    score_panel treats identically. A differing pair that keeps the canonical
    31-mer set but not the orientation class is a repeat-copy exchange: the
    same de Bruijn graph content traversed in a different order.
    """
    off = contig_sequences(off_path)
    on = contig_sequences(on_path)
    off_raw = sorted(off)
    on_raw = sorted(on)
    off_sig = sorted(canonical_sequence(sequence) for sequence in off)
    on_sig = sorted(canonical_sequence(sequence) for sequence in on)
    off_kmers = set().union(*(canonical_kmers(s) for s in off)) if off else set()
    on_kmers = set().union(*(canonical_kmers(s) for s in on)) if on else set()
    differing = off_raw != on_raw
    orientation_equal = off_sig == on_sig
    return {
        "diff": differing,
        "orientation_equal": orientation_equal,
        "kmer_equal": off_kmers == on_kmers,
        "exchange": differing and off_kmers == on_kmers and not orientation_equal,
        "off_lengths": sorted(len(s) for s in off),
        "on_lengths": sorted(len(s) for s in on),
        "lost_kmers": len(off_kmers - on_kmers),
        "gained_kmers": len(on_kmers - off_kmers),
    }


def copy_upper_bound(case):
    """Per-molecule pair counts: an upper bound on any placement's copies."""
    manifest = json.loads((Path(case) / "manifest.json").read_text())
    labels = json.loads(
        (Path(case) / manifest["molecule_labels_file"]).read_text())
    counts = {}
    for pair in labels["pairs"]:
        key = (pair["molecule"], pair["fragment_start"], pair["fragment_insert"])
        counts[key] = counts.get(key, 0) + 1
    return list(counts.values())


def truth_repeat_kmers(case):
    """Canonical 31-mers occurring at least twice in the hidden truth."""
    from .score import reference_truths
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    truth = panel[0][1]
    counts = {}
    for i in range(len(truth) - KMER + 1):
        word = truth[i:i + KMER]
        if set(word) <= set("ACGT"):
            key = min(word, reverse_complement(word))
            counts[key] = counts.get(key, 0) + 1
    return sum(1 for count in counts.values() if count >= 2)


def decide(rows, identity_ok, arms_ok, seal_ok):
    """Binding repeat-exchange rule, fixed in the predeclaration."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not seal_ok:
        reasons.append("seal-incomplete")
    tested = [row for row in rows if row["cap_ladder"]]
    if any(not row["caps_identical"] for row in tested):
        reasons.append("cap-dependent-output")
    if any(not row["cap_deltas_identical"] for row in tested):
        reasons.append("cap-dependent-delta")
    differing = [row for row in rows if row["diff"]]
    if len(differing) < MIN_DIFFERING:
        reasons.append("path-variation-not-reproduced")
    if any(not row["kmer_equal"] for row in differing):
        reasons.append("graph-content-changed")
    if any(row["orientation_equal"] and row["delta64"] != 0 for row in differing):
        reasons.append("orientation-not-neutral")
    exchanges = [row for row in differing if row["exchange"]]
    if not any(row["delta64"] <= REGRESSION_MARGIN for row in exchanges):
        reasons.append("no-exchange-regression")
    if any(row["delta64"] <= REGRESSION_MARGIN and not row["exchange"]
           for row in rows):
        reasons.append("unexplained-regression")
    return (not reasons, reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    parser.add_argument("--on-bin-64", type=Path, required=True)
    parser.add_argument("--on-bin-96", type=Path, required=True)
    parser.add_argument("--on-bin-128", type=Path, required=True)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin,
                "on64": args.on_bin_64, "on96": args.on_bin_96,
                "on128": args.on_bin_128}

    started = time.monotonic()
    # Phase A: generate every declared case; truth stays sealed inside.
    dense = {seed: ensure_dense_case(args.data_root, seed)
             for seed in DENSE_SEEDS}
    identity = {(pool, seed): ensure_identity_case(args.data_root, pool, seed)
                for pool in IDENTITY_POOLS for seed in IDENTITY_SEEDS}
    noumi = {seed: ensure_noumi_case(args.data_root, seed)
             for seed in NOUMI_SEEDS}
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in list(dense.values()) + list(identity.values())
                 + list(noumi.values())}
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

    for seed, case in sorted(dense.items()):
        name = dense_case_name(seed)
        run("off", name, case)
        run("on64", name, case)
    # The cap ladder runs on every path-changed seed plus the fixed control
    # block; which seeds changed is decided from sealed digests, not scores.
    differing = [seed for seed in DENSE_SEEDS
                 if records[("off", dense_case_name(seed))]["sha256"]
                 != records[("on64", dense_case_name(seed))]["sha256"]]
    ladder = sorted(set(differing) | set(CONTROL_SEEDS))
    for seed in ladder:
        for cap in LADDER_CAPS:
            run(f"on{cap}", dense_case_name(seed), dense[seed])
    for (pool, seed), case in sorted(identity.items()):
        for arm in ("base", "off"):
            run(arm, identity_case_name(pool, seed), case)
    for seed, case in sorted(noumi.items()):
        for arm in ("base", "off", "on64"):
            run(arm, case.name, case)

    # Phase B: seal every output before opening any truth.
    seal_outputs(out_dir, records)
    seal = (out_dir / "SEAL.sha256").read_text().splitlines()
    sealed = {line.split("  ", 1)[1] for line in seal if line}
    expected = {f"{arm}/{name}.fasta" for (arm, name), record in records.items()
                if record["sha256"]}
    seal_ok = sealed == expected and all(
        record["sha256"] for record in records.values())

    # Phase C: identity comparisons on digests alone.
    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity_rows = {"I1": [], "I2": []}
    for (pool, seed), case in sorted(identity.items()):
        name = identity_case_name(pool, seed)
        identity_rows["I1"].append({
            "case": name, "base": digest("base", name),
            "off": digest("off", name),
            "equal": digest("base", name) == digest("off", name)
            and digest("base", name) is not None})
    for seed, case in sorted(noumi.items()):
        values = [digest(arm, case.name) for arm in ("base", "off", "on64")]
        identity_rows["I2"].append({"case": case.name, "digests": values,
                                    "equal": len(set(values)) == 1
                                    and values[0] is not None})
    identity_ok = all(row["equal"] for rows in identity_rows.values()
                      for row in rows)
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
    for seed, case in sorted(dense.items()):
        name = dense_case_name(seed)
        off = scored(case, "off", name)
        on = scored(case, "on64", name)
        relation = classify(out_dir / "off" / f"{name}.fasta",
                            out_dir / "on64" / f"{name}.fasta")
        row = {"case": name, "seed": seed, "delta64": on["score"] - off["score"],
               "off": off, "on64": on, "cap_ladder": seed in ladder,
               "copies": copy_upper_bound(case), **relation}
        row["copies_max"] = max(row["copies"])
        row["copies_median"] = sorted(row["copies"])[len(row["copies"]) // 2]
        row["cap_deltas"] = {}
        row["cap_digests"] = {"64": records[("on64", name)]["sha256"]}
        for cap in LADDER_CAPS:
            arm = f"on{cap}"
            if seed in ladder:
                row["cap_deltas"][str(cap)] = \
                    scored(case, arm, name)["score"] - off["score"]
                row["cap_digests"][str(cap)] = records[(arm, name)]["sha256"]
        row["caps_identical"] = all(
            row["cap_digests"][str(cap)] == row["cap_digests"]["64"]
            for cap in LADDER_CAPS if str(cap) in row["cap_digests"])
        row["cap_deltas_identical"] = all(
            value == row["delta64"] for value in row["cap_deltas"].values())
        if row["exchange"]:
            row["truth_repeat_kmers"] = truth_repeat_kmers(case)
        rows.append(row)

    go, reasons = decide(rows, identity_ok, arms_ok, seal_ok)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-repeat-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "cap-repeat-v5",
        "primary_cap": PRIMARY_CAP, "ladder_caps": list(LADDER_CAPS),
        "dense_seeds": list(DENSE_SEEDS), "control_seeds": list(CONTROL_SEEDS),
        "dense_molecules": DENSE_MOLECULES, "dense_pairs": DENSE_PAIRS,
        "min_differing": MIN_DIFFERING, "regression_margin": REGRESSION_MARGIN,
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity_rows, "identity_ok": identity_ok,
        "arms_ok": arms_ok, "seal_ok": seal_ok,
        "differing_seeds": differing, "ladder_seeds": ladder,
        "exchange_seeds": [row["seed"] for row in rows if row["exchange"]],
        "orientation_seeds": [row["seed"] for row in rows
                              if row["diff"] and row["orientation_equal"]],
        "mean_delta64": mean([row["delta64"] for row in rows]),
        "go": go, "no_go_reasons": reasons,
        "cases": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "go": go, "reasons": reasons, "identity_ok": identity_ok,
        "arms_ok": arms_ok, "seal_ok": seal_ok,
        "differing": len(differing), "ladder": len(ladder),
        "exchange_seeds": summary["exchange_seeds"],
        "orientation_seeds": summary["orientation_seeds"],
        "mean_delta64": summary["mean_delta64"]}, sort_keys=True))


if __name__ == "__main__":
    main()
