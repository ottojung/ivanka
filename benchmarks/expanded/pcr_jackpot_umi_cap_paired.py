"""Fresh paired dense panel for the dense-jackpot cap-64 regression (v5).

Predeclaration: benchmarks/expanded/x0Ksvf-v5-paired/PREDECLARATION-v5.md
sha256 a99cd3c389b6de855960583fa60aa107d82d2d4cb9cce83957dc49a2ee8a5ef8.

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel.

The exchange classifier and the copy upper bound follow the sealed v5 repeat
design (PREDECLARATION-v5.md sha256 fcda3240...): the same canonical 31-mer
set traversed differently is a path exchange, not lost evidence.

Disclosed implementation necessity: the frozen predeclaration's I1 comparison
is base vs off on the 9 identity cases, but its arm list counted only the base
arms. The 9 off identity arms are required to evaluate I1 and are run here;
the rule is unchanged and the count is recorded in the summary.
"""
import argparse
import difflib
import json
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import mean, median

from benchmarks.expanded.pcr_jackpot_umi_cap import score_output
from benchmarks.expanded.pcr_jackpot_umi_molecule import (
    clear_partial, run_arm, seal_outputs)
from benchmarks.expanded.score import read_fasta, reference_truths
from benchmarks.expanded.synthetic import (
    PCR_JACKPOT_UMI_MODE, fingerprint, generate_case)
from benchmarks.raw_multitruth_alignment import score_panel

MAIN_SEEDS = tuple(range(1152, 1176))
LADDER_SEEDS = MAIN_SEEDS[:4]
LADDER_CAPS = (32, 96, 128)
IDENTITY_SEEDS = MAIN_SEEDS[:3]
NOUMI_SEEDS = MAIN_SEEDS[:2]
DENSE_MOLECULES = 520
PRIMARY_CAP = 64
KMER = 31
IDENTITY_POOLS = {
    "jackpot": {"gen": "jackpot", "pairs": 10000, "molecules": 13},
    "independent": {"gen": "independent", "pairs": 13, "molecules": 13},
    "coordinate-collision": {"gen": "coordinate-collision", "pairs": 2000,
                             "molecules": 2},
}
POOLS = {
    "jackpot-dense": {"gen": "jackpot", "pairs": 20000,
                      "molecules": DENSE_MOLECULES},
    "independent-dense": {"gen": "independent", "pairs": DENSE_MOLECULES,
                          "molecules": DENSE_MOLECULES},
}
PREDECLARATION_SHA256 = (
    "a99cd3c389b6de855960583fa60aa107d82d2d4cb9cce83957dc49a2ee8a5ef8")
PREDECLARED_ARMS = 135


def case_name(pool, seed):
    spec = POOLS[pool]
    return f"pcr_jackpot-{spec['gen']}-m{spec['molecules']}-s{seed:03d}"


def identity_case_name(pool, seed):
    spec = IDENTITY_POOLS[pool]
    if spec["molecules"] == 13:
        return f"pcr_jackpot-{spec['gen']}-s{seed:03d}"
    return f"pcr_jackpot-{spec['gen']}-m{spec['molecules']}-s{seed:03d}"


def expected_total(spec):
    return spec["molecules"] if spec["gen"] == "independent" else spec["pairs"]


def ensure_case(data_root, pool, seed):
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


def ensure_identity_case(data_root, pool, seed):
    spec = IDENTITY_POOLS[pool]
    case = Path(data_root) / identity_case_name(pool, seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                    "umi_pool": spec["gen"], "seed": seed,
                    "pairs": expected_total(spec),
                    "umi_molecule_count": spec["molecules"]}
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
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


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical_kmers(sequence, k=KMER):
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            words.add(min(word, reverse_complement(word)))
    return words


def canonical_sequence(sequence):
    return min(sequence, reverse_complement(sequence))


def contig_sequences(path):
    return read_fasta(path) if Path(path).is_file() else []


def read_kmers(case, k=KMER):
    found = set()
    for name in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        text = subprocess.run(["gzip", "-dc", str(Path(case) / name)],
                              capture_output=True, text=True, check=True).stdout
        lines = text.splitlines()
        for i in range(1, len(lines), 4):
            found |= canonical_kmers(lines[i], k)
    return found


def truth_sequence(case):
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    return read_fasta(case / manifest["hidden_truth_file"])[0]


def truth_kmers(case):
    return canonical_kmers(truth_sequence(case))


def classify(off_path, on_path):
    """Structural relation between one OFF/ON pair of sealed FASTA files."""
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


def rotation_readback(case, off_path, on_path):
    """Descriptive: align ON64 to the OFF origin by its longest exact block."""
    off = contig_sequences(off_path)
    on = contig_sequences(on_path)
    if len(off) != 1 or len(on) != 1:
        return None
    a, b = off[0], on[0]
    match = difflib.SequenceMatcher(None, a, b, autojunk=False)
    block = match.find_longest_match(0, len(a), 0, len(b))
    if block.size < 100:
        return None
    shift = (block.b - block.a) % len(b)
    rotated = b[shift:] + b[:shift]
    case = Path(case)
    manifest = json.loads((case / "manifest.json").read_text())
    panel = reference_truths(manifest, case / manifest["hidden_truth_file"])
    return {
        "block": block.size, "off_start": block.a, "on_start": block.b,
        "shift": shift,
        "off_score": score_panel(panel, [a])["score"],
        "on_score": score_panel(panel, [b])["score"],
        "rotated_score": score_panel(panel, [rotated])["score"],
    }


def verify_seal(out_dir, records):
    """Re-hash every sealed output and require full coverage of rc-0 arms."""
    out_dir = Path(out_dir)
    lines = [line for line in (out_dir / "SEAL.sha256").read_text().splitlines()
             if line]
    sealed = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in lines}
    expected = {f"{arm}/{name}.fasta": record["sha256"]
                for (arm, name), record in records.items()
                if record["rc"] == 0}
    if sealed != expected:
        return False
    for relative, digest in sealed.items():
        path = out_dir / relative
        if not path.is_file() or fingerprint(path) != digest:
            return False
    return True


def decide(rows, identity_ok, arms_ok, outputs_ok, seal_ok):
    """Binding G1-G6 rule fixed in the predeclaration."""
    reasons = []
    if not identity_ok:
        reasons.append("identity-byte-identity-failed")
    if not arms_ok:
        reasons.append("nonzero-arm-exit")
    if not outputs_ok:
        reasons.append("missing-output")
    if not seal_ok:
        reasons.append("seal-mismatch")

    def deltas(pool):
        return [row[f"delta{PRIMARY_CAP}"] for row in rows if row["pool"] == pool]

    jackpot = deltas("jackpot-dense")
    independent = deltas("independent-dense")
    if mean(jackpot) < -50:
        reasons.append("jackpot-dense-regression")
    required = (7 * len(independent) + 7) // 8
    if (mean(independent) < 50 or any(value < 0 for value in independent)
            or sum(value > 0 for value in independent) < required):
        reasons.append("independent-dense-not-improved")
    for row in rows:
        if row["cap_ladder"] and not row["cap_deltas_identical"]:
            reasons.append("cap-dependence-above-64")
            break
    for row in rows:
        if abs(row[f"delta{PRIMARY_CAP}"]) > 0 and not row["exchange_no_loss"]:
            reasons.append("exchange-with-evidence-loss")
            break
    pooled = jackpot + independent
    if mean(pooled) < -10:
        reasons.append("pooled-safe-mean-below-minus-10")
    return (not reasons, reasons)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--base-bin", type=Path, required=True)
    parser.add_argument("--off-bin", type=Path, required=True)
    for cap in (32, 64, 96, 128):
        parser.add_argument(f"--on-bin-{cap}", type=Path, required=True)
    parser.add_argument("--jobs", type=int, default=2)
    args = parser.parse_args()
    out_dir = args.out
    binaries = {"base": args.base_bin, "off": args.off_bin}
    for cap in (32, 64, 96, 128):
        binaries[f"on{cap}"] = getattr(args, f"on_bin_{cap}")

    started = time.monotonic()
    cases = {}
    for pool in POOLS:
        for seed in MAIN_SEEDS:
            cases[(pool, seed)] = ensure_case(args.data_root, pool, seed)
    identity_cases = {(pool, seed): ensure_identity_case(args.data_root, pool, seed)
                      for pool in IDENTITY_POOLS for seed in IDENTITY_SEEDS}
    noumi = {seed: ensure_noumi_case(args.data_root, seed)
             for seed in NOUMI_SEEDS}
    all_cases = (list(cases.values()) + list(identity_cases.values())
                 + list(noumi.values()))
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in all_cases}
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

    pending = []

    def plan(arm, name, case):
        if (arm, name) not in records:
            pending.append((arm, name, case))

    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        plan("off", name, case)
        plan(f"on{PRIMARY_CAP}", name, case)
    for pool in POOLS:
        for seed in LADDER_SEEDS:
            for cap in LADDER_CAPS:
                plan(f"on{cap}", case_name(pool, seed), cases[(pool, seed)])
    for (pool, seed), case in sorted(identity_cases.items()):
        name = identity_case_name(pool, seed)
        plan("base", name, case)
        plan("off", name, case)
    for seed, case in sorted(noumi.items()):
        for arm in ("base", "off", f"on{PRIMARY_CAP}"):
            plan(arm, case.name, case)

    def execute(item):
        arm, name, case = item
        output = out_dir / arm / f"{name}.fasta"
        log = out_dir / "logs" / arm / f"{name}.log"
        return arm, name, run_arm(binaries[arm], case, output, log)

    with ThreadPoolExecutor(max_workers=max(1, args.jobs)) as pool:
        for arm, name, record in pool.map(execute, pending):
            records[(arm, name)] = record
            with records_path.open("a") as handle:
                handle.write(json.dumps({"arm": arm, "name": name,
                                         "record": record},
                                        sort_keys=True) + "\n")

    seal_outputs(out_dir, records)

    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity = {"I1": [], "I2": []}
    for (pool, seed) in sorted(identity_cases):
        name = identity_case_name(pool, seed)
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
    outputs_ok = all((out_dir / arm / f"{name}.fasta").is_file()
                     for (arm, name), record in records.items()
                     if record["rc"] == 0)
    seal_ok = verify_seal(out_dir, records)

    def scored(case, arm, name):
        if records[(arm, name)]["rc"] != 0:
            return {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                    "max_contig_len": 0}
        return score_output(case, out_dir / arm / f"{name}.fasta")

    rows = []
    for (pool, seed), case in sorted(cases.items()):
        name = case_name(pool, seed)
        off = scored(case, "off", name)
        on = scored(case, f"on{PRIMARY_CAP}", name)
        relation = classify(out_dir / "off" / f"{name}.fasta",
                            out_dir / f"on{PRIMARY_CAP}" / f"{name}.fasta")
        t = truth_kmers(case)
        reads = read_kmers(case)
        off_k = set().union(*(canonical_kmers(s) for s in
                              contig_sequences(out_dir / "off" / f"{name}.fasta"))) or set()
        on_k = set().union(*(canonical_kmers(s) for s in
                             contig_sequences(out_dir / f"on{PRIMARY_CAP}" / f"{name}.fasta"))) or set()
        kept = t & off_k & on_k
        lost = (t & off_k) - on_k
        f_kept = (len(kept & reads) / len(kept)) if kept else None
        copies = copy_upper_bound(case)
        row = {
            "case": name, "pool": pool, "seed": seed,
            "off": off, "on": on,
            f"delta{PRIMARY_CAP}": on["score"] - off["score"],
            "relation": relation,
            "exchange_no_loss": (relation["kmer_equal"]
                                 and len(lost) == 0
                                 and (f_kept is None or f_kept >= 0.9)),
            "support": {"truth_kmers": len(t),
                        "off_recovered": len(t & off_k),
                        "on_recovered": len(t & on_k),
                        "kept": len(kept), "lost": len(lost),
                        "gained": len((t & on_k) - off_k),
                        "off_only": len(off_k - on_k),
                        "on_only": len(on_k - off_k),
                        "f_kept": f_kept,
                        "unsupported": (len(t - reads) / len(t)) if t else None},
            "copies": {"median": median(copies), "max": max(copies)},
        }
        if seed in LADDER_SEEDS:
            cap_deltas = {str(cap): scored(case, f"on{cap}", name)["score"]
                          - off["score"]
                          for cap in (PRIMARY_CAP,) + LADDER_CAPS}
            row["cap_deltas"] = cap_deltas
            row["cap_deltas_identical"] = (
                abs(cap_deltas["64"] - cap_deltas["96"]) <= 1e-9
                and abs(cap_deltas["64"] - cap_deltas["128"]) <= 1e-9)
            row["cap_outputs_identical"] = len({
                digest(f"on{cap}", name) for cap in (PRIMARY_CAP, 96, 128)}) == 1
        row["cap_ladder"] = seed in LADDER_SEEDS
        row["cap_deltas_identical"] = row.get("cap_deltas_identical", True)
        if abs(row[f"delta{PRIMARY_CAP}"]) > 0:
            row["rotation"] = rotation_readback(
                case, out_dir / "off" / f"{name}.fasta",
                out_dir / f"on{PRIMARY_CAP}" / f"{name}.fasta")
        rows.append(row)

    jackpot = [row[f"delta{PRIMARY_CAP}"] for row in rows
               if row["pool"] == "jackpot-dense"]
    independent = [row[f"delta{PRIMARY_CAP}"] for row in rows
                   if row["pool"] == "independent-dense"]
    go, reasons = decide(rows, identity_ok, arms_ok, outputs_ok, seal_ok)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-paired-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "paired-v5",
        "primary_cap": PRIMARY_CAP, "ladder_caps": list(LADDER_CAPS),
        "main_seeds": list(MAIN_SEEDS), "ladder_seeds": list(LADDER_SEEDS),
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "predeclared_arms": PREDECLARED_ARMS,
        "executed_arms": len(records),
        "arm_count_disclosure": (
            "I1 requires base vs off on the 9 identity cases; the frozen arm "
            "list counted only base, so 9 off identity arms are additionally "
            "executed. No rule changed."),
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok,
        "arms_ok": arms_ok, "outputs_ok": outputs_ok, "seal_ok": seal_ok,
        "per_pool": {
            "jackpot-dense": {"mean_delta": mean(jackpot), "deltas": jackpot,
                              "nonzero": sum(1 for value in jackpot if value)},
            "independent-dense": {"mean_delta": mean(independent),
                                  "deltas": independent,
                                  "positive": sum(1 for value in independent
                                                  if value > 0)},
        },
        "exchange": [{"case": row["case"], "delta": row[f"delta{PRIMARY_CAP}"],
                      "exchange": row["relation"]["exchange"],
                      "kmer_equal": row["relation"]["kmer_equal"],
                      "off_lengths": row["relation"]["off_lengths"],
                      "on_lengths": row["relation"]["on_lengths"]}
                     for row in rows if row["relation"]["diff"]],
        "go": go, "no_go_reasons": reasons,
        "cases": rows,
        "runs": {f"{arm}/{name}": record
                 for (arm, name), record in sorted(records.items())},
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "go": go, "reasons": reasons,
        "jackpot_mean": mean(jackpot),
        "jackpot_nonzero": summary["per_pool"]["jackpot-dense"]["nonzero"],
        "independent_mean": mean(independent),
        "independent_positive": summary["per_pool"]["independent-dense"]["positive"],
        "identity_ok": identity_ok, "arms_ok": arms_ok,
        "exchange_cases": len(summary["exchange"]),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
