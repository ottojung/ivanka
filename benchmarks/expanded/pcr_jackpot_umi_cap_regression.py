"""Dense-jackpot cap-64 regression mechanism experiment (v5).

Bounded follow-up to the single v4 dense-jackpot regression at seed 1082:
distinguish amplification collapse (cap-dependent, over-cap copies, recurring)
from a case-specific assembly artifact (cap-independent above 64, a block
rearrangement of the same content, non-recurring).

Phases are strictly ordered: generate cases, run every assembler arm with only
read paths, seal all outputs by digest, and only then open the sealed truth for
post hoc raw alignment scoring. The assembler never receives a truth, label,
seed, audit or cap argument: cap variants are separate default-off builds of
the same source. This is benchmark analysis of an experiment feature, not an
integrated MiCall panel. The sealed v4 harness is imported unchanged.
"""
import argparse
import gzip
import hashlib
import io
import json
import time
from pathlib import Path
from statistics import median

from .pcr_jackpot_umi_cap import score_output
from .pcr_jackpot_umi_cap_boundary import copy_scale, ensure_noumi_case
from .pcr_jackpot_umi_molecule import (canonical_kmers, clear_partial,
                                       run_arm, seal_outputs)
from .synthetic import PCR_JACKPOT_UMI_MODE, fingerprint, generate_case

PRIMARY_SEEDS = (1082,) + tuple(range(1104, 1116))
FRESH_SEEDS = tuple(range(1104, 1116))
TITRATION_SEED = 1082
WIRING_SEED = 1072
NOUMI_SEEDS = (1072, 1073)
POSITIVE_SEED = FRESH_SEEDS[0]
DENSE_PAIRS = 20000
DENSE_MOLECULES = 520
POSITIVE_PAIRS = 520
POSITIVE_MOLECULES = 520
CAPS = (16, 32, 64, 96, 128, 1024)
PRIMARY_CAP = 64
TITRATION_CAPS = (16, 32, 96, 128, 1024)
ORDER_SALT = "order-control:20261212"
REGRESSION_MARGIN = -50
REPRODUCTION_MARGIN = -100
RECOVERY_MARGIN = -50
FRACTION_DROP = 0.10
TRUTH31_TOLERANCE = -0.01
BLOCK_TOLERANCE = 100
BLOCK_GAP = 50
BLOCK_MIN_RUN = 500
BLOCK_COVERAGE = 0.95
CONTENT_COVERAGE = 0.99
PREDECLARATION_SHA256 = (
    "b570fbe82feff58aba6c1335ba6a2758aae0dd61ab02297af0fde1dc9c582104")


def dense_case_name(seed):
    """Mirror the generator's UMI case naming for the jackpot-dense pool."""
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed:03d}"


def positive_case_name(seed):
    return f"pcr_jackpot-independent-m{POSITIVE_MOLECULES}-s{seed:03d}"


def order_case_name(seed):
    return f"pcr_jackpot-jackpot-m{DENSE_MOLECULES}-s{seed:03d}-order-control"


def ensure_dense_case(data_root, seed):
    """Generate one declared jackpot-dense case, or verify an existing one."""
    case = Path(data_root) / dense_case_name(seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": "jackpot",
            "seed": seed,
            "pairs": DENSE_PAIRS,
            "umi_molecule_count": DENSE_MOLECULES,
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
        if manifest.get("umi_insert_range") is not None:
            raise ValueError(f"existing case has an insert range: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, DENSE_PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
            umi_molecules=DENSE_MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def ensure_positive_case(data_root, seed):
    """Generate one declared independent-dense positive control case."""
    case = Path(data_root) / positive_case_name(seed)
    manifest_path = case / "manifest.json"
    if manifest_path.is_file():
        manifest = json.loads(manifest_path.read_text())
        declared = {
            "synthetic_mode": PCR_JACKPOT_UMI_MODE,
            "umi_pool": "independent",
            "seed": seed,
            "pairs": POSITIVE_PAIRS,
            "umi_molecule_count": POSITIVE_MOLECULES,
        }
        for key, value in declared.items():
            if manifest.get(key) != value:
                raise ValueError(f"existing case is not the declared pool: {case}")
    else:
        clear_partial(case)
        manifest = generate_case(
            data_root, "pcr_jackpot", seed, POSITIVE_PAIRS,
            umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="independent",
            umi_molecules=POSITIVE_MOLECULES)
    for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
        if fingerprint(case / relative) != manifest["sha256"][relative]:
            raise ValueError(f"read digest mismatch: {case}/{relative}")
    return case


def order_permutation(count):
    """Deterministic pair permutation: sort by sha256(salt:index)."""
    return sorted(range(count), key=lambda index: hashlib.sha256(
        f"{ORDER_SALT}:{index}".encode()).hexdigest())


def _read_fastq_pairs(path):
    with gzip.open(path, "rt", encoding="ascii") as handle:
        lines = handle.read().splitlines()
    if len(lines) % 4:
        raise ValueError(f"fastq line count is not a multiple of four: {path}")
    return [lines[i:i + 4] for i in range(0, len(lines), 4)]

def _write_gzip(path, records):
    with path.open("xb") as handle:
        with gzip.GzipFile(fileobj=handle, filename="", mode="wb", mtime=0) as gz:
            with io.TextIOWrapper(gz, encoding="ascii", newline="\n") as output:
                output.writelines(records)


def ensure_order_control(data_root, seed):
    """Derive the predeclared pair-order permutation of one dense case."""
    source = ensure_dense_case(data_root, seed)
    case = Path(data_root) / order_case_name(seed)
    if (case / "manifest.json").is_file():
        manifest = json.loads((case / "manifest.json").read_text())
        for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
            if fingerprint(case / relative) != manifest["sha256"][relative]:
                raise ValueError(f"read digest mismatch: {case}/{relative}")
        return case
    clear_partial(case)
    first = _read_fastq_pairs(source / "reads" / "R1.fastq.gz")
    second = _read_fastq_pairs(source / "reads" / "R2.fastq.gz")
    if len(first) != len(second):
        raise ValueError(f"mate counts differ in {source}")
    order = order_permutation(len(first))
    (case / "reads").mkdir(parents=True)
    (case / "hidden-truth").mkdir()
    _write_gzip(case / "reads" / "R1.fastq.gz",
                [line + "\n" for index in order for line in first[index]])
    _write_gzip(case / "reads" / "R2.fastq.gz",
                [line + "\n" for index in order for line in second[index]])
    source_manifest = json.loads((source / "manifest.json").read_text())
    truth = source / source_manifest["hidden_truth_file"]
    target_truth = case / source_manifest["hidden_truth_file"]
    target_truth.write_bytes(truth.read_bytes())
    manifest = dict(source_manifest)
    manifest["order_control"] = {
        "source": source.name,
        "salt": ORDER_SALT,
        "method": "sort pair index by sha256(salt:index); pairs stay together",
    }
    manifest["sha256"] = {
        "reads/R1.fastq.gz": fingerprint(case / "reads" / "R1.fastq.gz"),
        "reads/R2.fastq.gz": fingerprint(case / "reads" / "R2.fastq.gz"),
        manifest["hidden_truth_file"]: fingerprint(target_truth),
    }
    (case / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return case


def read_fasta(path):
    contigs, current = [], []
    for line in Path(path).read_text().splitlines():
        if line.startswith(">"):
            if current:
                contigs.append("".join(current))
                current = []
        else:
            current.append(line.strip())
    if current:
        contigs.append("".join(current))
    return contigs


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def _kmer_positions(sequence, k=31):
    positions = {}
    for index in range(len(sequence) - k + 1):
        word = sequence[index:index + k]
        if set(word) <= set("ACGT"):
            positions[word] = index if word not in positions else -1
    return positions


def rearrangement_blocks(on_contig, off_contig):
    """Block decomposition of one contig against another (predeclared metric).

    Maps every ON 31-mer to its unique OFF position, segments the mapped
    positions into runs of stable OFF-minus-ON offset (within the declared
    tolerance) and counts runs of at least the declared length.
    """
    positions = _kmer_positions(off_contig)
    mapped = []
    for index in range(len(on_contig) - 31 + 1):
        position = positions.get(on_contig[index:index + 31])
        if position is not None and position >= 0:
            mapped.append((index, position))
    off_words = {off_contig[i:i + 31]
                 for i in range(len(off_contig) - 31 + 1)}
    on_words = {on_contig[i:i + 31]
                for i in range(len(on_contig) - 31 + 1)}
    content = len(off_words & on_words) / len(off_words) if off_words else 0.0
    if not mapped:
        return {"block_coverage": 0.0, "block_count": 0,
                "content_coverage": content, "mapped": 0}
    runs, current = [], [mapped[0]]
    for item in mapped[1:]:
        previous = current[-1]
        if (abs((item[1] - item[0]) - (previous[1] - previous[0]))
                <= BLOCK_TOLERANCE and item[0] - previous[0] <= BLOCK_GAP):
            current.append(item)
        else:
            runs.append(current)
            current = [item]
    runs.append(current)
    kept = [run for run in runs if len(run) >= BLOCK_MIN_RUN]
    coverage = sum(len(run) for run in kept) / len(mapped)
    return {"block_coverage": coverage, "block_count": len(kept),
            "content_coverage": content, "mapped": len(mapped)}


def rearrangement(on_path, off_path):
    """Rearrangement metric in the better of the two ON orientations."""
    on_contigs = read_fasta(on_path)
    off_contigs = read_fasta(off_path)
    if not on_contigs or not off_contigs:
        return {"block_coverage": 0.0, "block_count": 0,
                "content_coverage": 0.0, "mapped": 0, "orientation": "none",
                "rearrangement_like": False}
    on = max(on_contigs, key=len)
    off = max(off_contigs, key=len)
    forward = rearrangement_blocks(on, off)
    reverse = rearrangement_blocks(reverse_complement(on), off)
    if forward["block_coverage"] >= reverse["block_coverage"]:
        best = dict(forward)
        best["orientation"] = "forward"
    else:
        best = dict(reverse)
        best["orientation"] = "reverse-complement"
    best["rearrangement_like"] = (
        best["block_coverage"] >= BLOCK_COVERAGE
        and best["block_count"] >= 2
        and best["content_coverage"] >= CONTENT_COVERAGE)
    return best


def planned_arms():
    """The exact 45 declared (arm, case) cells, in run order."""
    arms = []
    for seed in PRIMARY_SEEDS:
        for arm in ("off", f"on{PRIMARY_CAP}"):
            arms.append((arm, dense_case_name(seed), ("dense", seed)))
    for cap in TITRATION_CAPS:
        arms.append((f"on{cap}", dense_case_name(TITRATION_SEED),
                     ("dense", TITRATION_SEED)))
    for arm in ("off", f"on{PRIMARY_CAP}"):
        arms.append((arm, order_case_name(TITRATION_SEED),
                     ("order", TITRATION_SEED)))
    for arm in (f"on{PRIMARY_CAP}", "on1024"):
        arms.append((arm, dense_case_name(WIRING_SEED), ("dense", WIRING_SEED)))
    for seed in (TITRATION_SEED, FRESH_SEEDS[0]):
        arms.append(("base", dense_case_name(seed), ("dense", seed)))
    for seed in NOUMI_SEEDS:
        for arm in ("base", "off", f"on{PRIMARY_CAP}"):
            arms.append((arm, f"pcr_jackpot-s{seed:03d}", ("noumi", seed)))
    for arm in ("off", f"on{PRIMARY_CAP}"):
        arms.append((arm, positive_case_name(POSITIVE_SEED),
                     ("positive", POSITIVE_SEED)))
    return arms


def decide(control_reasons, deltas, digests, pmax, rearrangement_result,
           fraction_drop, truth31_delta, fresh_regressions):
    """Binding v5 rule: confirm exactly one mechanism or record the residual."""
    if control_reasons:
        return ("NO-GO", ["control-failed:" + reason
                          for reason in control_reasons])
    a1 = any(deltas[cap] >= RECOVERY_MARGIN
             for cap in (96, 128, 1024))
    a2 = pmax > PRIMARY_CAP
    a3 = fresh_regressions >= 1
    b1 = len({digests[cap] for cap in (64, 96, 128, 1024)}) == 1
    b2 = (rearrangement_result["rearrangement_like"]
          and fraction_drop >= FRACTION_DROP
          and truth31_delta >= TRUTH31_TOLERANCE)
    b3 = fresh_regressions <= 1
    h1 = a1 and a2 and a3
    h2 = b1 and b2 and b3
    if h1 and not h2:
        return ("GO-H1", ["amplification-collapse-confirmed"])
    if h2 and not h1:
        return ("GO-H2", ["case-specific-rearrangement-artifact-confirmed"])
    reasons = []
    if not a1:
        reasons.append("H1-A1-no-cap-recovery")
    if not a2:
        reasons.append("H1-A2-no-over-cap-placement")
    if not a3:
        reasons.append("H1-A3-no-fresh-seed-recurrence")
    if not b1:
        reasons.append("H2-B1-cap-dependent")
    if not b2:
        reasons.append("H2-B2-not-rearrangement-like")
    if not b3:
        reasons.append("H2-B3-fresh-seed-recurrence")
    return ("NO-GO", ["mechanism-unresolved"] + reasons)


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
    cases = {}
    for seed in PRIMARY_SEEDS + (WIRING_SEED,):
        cases[("dense", seed)] = ensure_dense_case(args.data_root, seed)
    cases[("order", TITRATION_SEED)] = ensure_order_control(
        args.data_root, TITRATION_SEED)
    cases[("positive", POSITIVE_SEED)] = ensure_positive_case(
        args.data_root, POSITIVE_SEED)
    for seed in NOUMI_SEEDS:
        cases[("noumi", seed)] = ensure_noumi_case(args.data_root, seed)
    manifests = {case.relative_to(args.data_root).as_posix():
                 json.loads((case / "manifest.json").read_text())
                 for case in cases.values()}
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

    planned = planned_arms()
    if len(planned) != len({(arm, name) for arm, name, _ in planned}):
        raise ValueError("declared arm list contains a duplicate cell")
    for arm, name, key in planned:
        run(arm, name, cases[key])

    # Seal every output before opening any truth.
    seal_outputs(out_dir, records)

    def digest(arm, name):
        record = records[(arm, name)]
        return record["sha256"] if record["rc"] == 0 else None

    identity = {"I1": [], "I2": []}
    for seed in (TITRATION_SEED, FRESH_SEEDS[0]):
        name = dense_case_name(seed)
        identity["I1"].append({
            "case": name, "base": digest("base", name),
            "off": digest("off", name),
            "equal": digest("base", name) == digest("off", name)
            and digest("base", name) is not None})
    for seed in NOUMI_SEEDS:
        name = f"pcr_jackpot-s{seed:03d}"
        values = [digest(arm, name) for arm in ("base", "off", f"on{PRIMARY_CAP}")]
        identity["I2"].append({
            "case": name, "digests": values,
            "equal": len(set(values)) == 1 and values[0] is not None})
    identity_ok = all(row["equal"] for rows in identity.values()
                      for row in rows)
    arms_ok = all(record["rc"] == 0 for record in records.values())
    wiring = {
        "case": dense_case_name(WIRING_SEED),
        "on64": digest(f"on{PRIMARY_CAP}", dense_case_name(WIRING_SEED)),
        "on1024": digest("on1024", dense_case_name(WIRING_SEED)),
    }
    wiring["equal"] = wiring["on64"] == wiring["on1024"] \
        and wiring["on64"] is not None

    # Phase D: open truth post hoc and score.
    cached = {}

    def truth31_union(case, output):
        """Union of canonical truth 31-mers recovered by the arm's contigs."""
        manifest = json.loads((Path(case) / "manifest.json").read_text())
        truth_text = (Path(case) / manifest["hidden_truth_file"]).read_text()
        truth = "".join(line.strip() for line in truth_text.splitlines()
                        if not line.startswith(">"))
        contigs = read_fasta(output) if Path(output).is_file() else []
        covered = set()
        for contig in contigs:
            covered |= canonical_kmers(contig)
        expected = canonical_kmers(truth)
        return len(expected & covered) / len(expected) if expected else 0.0

    def scored(key, arm, name):
        if (arm, name) not in cached:
            case = cases[key]
            output = out_dir / arm / f"{name}.fasta"
            if records[(arm, name)]["rc"] == 0:
                result = score_output(case, output)
                result["truth31_union_recovery"] = truth31_union(case, output)
            else:
                result = {"score": 0.0, "fraction": 0.0, "contig_count": 0,
                          "max_contig_len": 0, "truth31_union_recovery": 0.0}
            cached[(arm, name)] = result
        return cached[(arm, name)]

    rows = []
    primary_delta = {}
    primary_digest = {}
    pmax = {}
    for seed in PRIMARY_SEEDS:
        key = ("dense", seed)
        name = dense_case_name(seed)
        off = scored(key, "off", name)
        on = scored(key, f"on{PRIMARY_CAP}", name)
        primary_delta[seed] = on["score"] - off["score"]
        primary_digest[seed] = digest(f"on{PRIMARY_CAP}", name)
        copies = copy_scale(cases[key])
        pmax[seed] = max(copies)
        rows.append({
            "case": name, "pool": "jackpot-dense", "seed": seed,
            "delta": primary_delta[seed], "off": off, "on": on,
            "pmax": pmax[seed], "copies_median": median(copies),
            "copies_max": max(copies)})
    titration_delta = {}
    titration_digest = {}
    for cap in CAPS:
        name = dense_case_name(TITRATION_SEED)
        value = scored(("dense", TITRATION_SEED), f"on{cap}", name)["score"]
        base = scored(("dense", TITRATION_SEED), "off", name)["score"]
        titration_delta[cap] = value - base
        titration_digest[cap] = digest(f"on{cap}", name)
    order = {}
    for arm in ("off", f"on{PRIMARY_CAP}"):
        name = order_case_name(TITRATION_SEED)
        result = scored(("order", TITRATION_SEED), arm, name)
        order[arm] = {
            "score": result["score"],
            "digest": digest(arm, name),
            "same_as_original": digest(arm, name) == (
                digest(arm, dense_case_name(TITRATION_SEED))
                if arm == "off" else digest(f"on{PRIMARY_CAP}",
                                            dense_case_name(TITRATION_SEED)))}
    order_delta = order[f"on{PRIMARY_CAP}"]["score"] - order["off"]["score"]
    positive = {}
    for arm in ("off", f"on{PRIMARY_CAP}"):
        name = positive_case_name(POSITIVE_SEED)
        positive[arm] = scored(("positive", POSITIVE_SEED), arm, name)
    positive_delta = positive[f"on{PRIMARY_CAP}"]["score"] \
        - positive["off"]["score"]
    rearrangement_result = rearrangement(
        out_dir / f"on{PRIMARY_CAP}" / f"{dense_case_name(TITRATION_SEED)}.fasta",
        out_dir / "off" / f"{dense_case_name(TITRATION_SEED)}.fasta")
    off_row = next(row for row in rows if row["seed"] == TITRATION_SEED)
    fraction_drop = off_row["off"]["fraction"] - off_row["on"]["fraction"]
    truth31_delta = (off_row["on"]["truth31_union_recovery"]
                     - off_row["off"]["truth31_union_recovery"])
    fresh_regressions = sum(
        1 for seed in FRESH_SEEDS if primary_delta[seed] <= REGRESSION_MARGIN)
    control_reasons = []
    if not identity_ok:
        control_reasons.append("C1-identity")
    if not arms_ok:
        control_reasons.append("C2-nonzero-arm-exit")
    if not wiring["equal"]:
        control_reasons.append("C3-cap-wiring")
    if primary_delta[TITRATION_SEED] > REPRODUCTION_MARGIN:
        control_reasons.append("C4-regression-not-reproduced")
    decision, reasons = decide(
        control_reasons, titration_delta, titration_digest,
        pmax[TITRATION_SEED], rearrangement_result, fraction_drop,
        truth31_delta, fresh_regressions)
    summary = {
        "schema": "ivanka.pcr-jackpot-umi-cap-regression-native.summary.v1",
        "mode": PCR_JACKPOT_UMI_MODE, "experiment_rule": "cap-v5",
        "predeclaration_sha256": PREDECLARATION_SHA256,
        "primary_seeds": list(PRIMARY_SEEDS),
        "fresh_seeds": list(FRESH_SEEDS),
        "caps": list(CAPS), "primary_cap": PRIMARY_CAP,
        "arm_count": len(records),
        "binaries": {arm: {"path": str(path), "sha256": fingerprint(path)}
                     for arm, path in binaries.items()},
        "identity": identity, "identity_ok": identity_ok, "arms_ok": arms_ok,
        "wiring": wiring,
        "primary": {"per_seed": rows,
                    "deltas": {str(seed): value
                               for seed, value in primary_delta.items()},
                    "fresh_regressions": fresh_regressions,
                    "pmax": {str(seed): value for seed, value in pmax.items()}},
        "titration": {"seed": TITRATION_SEED,
                      "deltas": {str(cap): value
                                 for cap, value in titration_delta.items()},
                      "digests": {str(cap): value
                                  for cap, value in titration_digest.items()}},
        "order_control": {"seed": TITRATION_SEED, "arms": order,
                          "delta": order_delta},
        "positive_control": {"seed": POSITIVE_SEED,
                             "off": positive["off"],
                             "on": positive[f"on{PRIMARY_CAP}"],
                             "delta": positive_delta},
        "mechanism": {"pmax": pmax[TITRATION_SEED],
                      "rearrangement": rearrangement_result,
                      "fraction_drop": fraction_drop,
                      "truth31_delta": truth31_delta},
        "decision": decision, "reasons": reasons,
        "elapsed_seconds": round(time.monotonic() - started, 1),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"decision": decision, "reasons": reasons,
                      "titration": summary["titration"]["deltas"],
                      "fresh_regressions": fresh_regressions,
                      "pmax": pmax[TITRATION_SEED],
                      "rearrangement": rearrangement_result,
                      "fraction_drop": fraction_drop,
                      "truth31_delta": truth31_delta,
                      "order_delta": order_delta,
                      "positive_delta": positive_delta},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
