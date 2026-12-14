"""Declared runner for the low-copy specificity audit of the singleton gate.

Phases are ordered: generate and authenticate source cases, derive label
variants (UB:Z token only), run every arm with read paths only, seal all
outputs, and only then open hidden truth for post hoc scoring.  The assembler
never receives a truth, label, seed, origin or audit path.  This is benchmark
analysis of a default-off experiment feature, not an integrated MiCall panel.
"""
import argparse
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
EVIDENCE = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka"))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka" / "benchmarks"))

import harness  # noqa: E402
from harness import (DATA, OUT, LOGS, append_record, dense_molecule_umis,  # noqa: E402
                     encode_umi, fingerprint, fresh_mutation, label_case,
                     pair_rng, read_fastq, read_records, run_arm, umi_of,
                     verify_label_case)

BIN = EVIDENCE / "bin"
ARMS = {
    "off": BIN / "ivanka-off",
    "current": BIN / "ivanka-current",
    "relaxed": BIN / "ivanka-relaxed",
    "trace": BIN / "ivanka-trace",
    "relaxed-trace": BIN / "ivanka-relaxed-trace",
}

# One copy-scale ladder of exact-UMI jackpot molecules (520 original
# fragments) plus the two bracket controls.  Mean copies per molecule is
# pairs/520: 1.15, 2.31, 7.69, 38.46.
SOURCES = (
    ("jackpot-p600", dict(pool="jackpot", molecules=520, seed=23000, pairs=600)),
    ("jackpot-p1200", dict(pool="jackpot", molecules=520, seed=23001, pairs=1200)),
    ("jackpot-p4000", dict(pool="jackpot", molecules=520, seed=23002, pairs=4000)),
    ("jackpot-p20000", dict(pool="jackpot", molecules=520, seed=23003, pairs=20000)),
    ("clonal-p200", dict(pool="clonal", molecules=1, seed=23004, pairs=200)),
    ("independent-p520", dict(pool="independent", molecules=520, seed=23005,
                              pairs=520)),
)
ERROR_RATES = {"error10": 0.10, "error01": 0.01}
TRACE_ARMS = ("trace", "relaxed-trace")
PLAIN_ARMS = ("off", "current", "relaxed")


def case_name(pool, molecules, seed):
    return (f"pcr_jackpot-{pool}-s{seed:03d}" if molecules == 13
            else f"pcr_jackpot-{pool}-m{molecules}-s{seed:03d}")


def ensure_source(name, spec):
    from benchmarks.expanded.synthetic import (
        PCR_JACKPOT_UMI_MODE, generate_case)
    DATA.mkdir(parents=True, exist_ok=True)
    case = DATA / case_name(spec["pool"], spec["molecules"], spec["seed"])
    declared = {"synthetic_mode": PCR_JACKPOT_UMI_MODE,
                "umi_pool": spec["pool"], "seed": spec["seed"],
                "umi_molecule_count": spec["molecules"]}
    if not (case / "manifest.json").is_file():
        generate_case(DATA, "pcr_jackpot", spec["seed"], spec["pairs"],
                      umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=spec["pool"],
                      umi_molecules=spec["molecules"])
    manifest = json.loads((case / "manifest.json").read_text())
    for key, value in declared.items():
        if manifest.get(key) != value:
            raise ValueError(f"source {name}: {key}={manifest.get(key)!r} != {value!r}")
    for relative, digest in manifest["sha256"].items():
        if fingerprint(case / relative) != digest:
            raise ValueError(f"source digest mismatch: {case}/{relative}")
    return case, manifest


def origins(case):
    labels = json.loads((Path(case) / "hidden-truth" / "molecule-labels.json").read_text())
    return [row["molecule"] for row in labels["pairs"]]


def variant_umis(source, manifest, transform):
    """Deterministic new UB:Z value per pair for one declared variant."""
    pairs = read_fastq(Path(source) / "reads" / "R1.fastq.gz")
    source_umis = [umi_of(row[0]) for row in pairs]
    origin = origins(source)
    if transform == "exact":
        return source_umis, {"fallbacks": 0}
    used = {}
    for umi, molecule in zip(source_umis, origin):
        used.setdefault(umi, molecule)
    out = []
    fallbacks = 0
    if transform == "split":
        originals = set(source_umis)
        for index in range(len(pairs)):
            candidate = encode_umi(index)
            bump = 0
            while candidate in originals or candidate in used:
                bump += 1
                candidate = encode_umi(index + 1_000_000 * bump)
            used[candidate] = origin[index]
            out.append(candidate)
        return out, {"fallbacks": 0}
    if transform not in ERROR_RATES:
        raise ValueError(transform)
    rate = ERROR_RATES[transform]
    for index, (umi, molecule) in enumerate(zip(source_umis, origin)):
        value = pair_rng(Path(source).name, index, "error")
        if value % 1000 < int(rate * 1000):
            candidate, fresh = fresh_mutation(umi, value // 1000, used, molecule)
            if not fresh:
                fallbacks += 1
            used[candidate] = molecule
            out.append(candidate)
        else:
            out.append(umi)
    return out, {"fallbacks": fallbacks}


def panel():
    declared = []
    for name, spec in SOURCES:
        source = DATA / case_name(spec["pool"], spec["molecules"], spec["seed"])
        declared.append((f"{name}-exact", source, "exact"))
        declared.append((f"{name}-error10", source, "error10"))
        if spec["pool"] == "jackpot":
            declared.append((f"{name}-error01", source, "error01"))
    split_source = DATA / case_name("jackpot", 520, 23000)
    split_source_1200 = DATA / case_name("jackpot", 520, 23001)
    declared.append(("jackpot-p600-split", split_source, "split"))
    declared.append(("jackpot-p1200-split", split_source_1200, "split"))
    return declared


def arms_for(variant):
    if variant.endswith("-error01"):
        return TRACE_ARMS
    return TRACE_ARMS + PLAIN_ARMS


def prepare():
    manifests = {}
    for name, spec in SOURCES:
        source, manifest = ensure_source(name, spec)
        manifests[source.name] = fingerprint(source / "manifest.json")
    derived = []
    transform_stats = {}
    for variant, source, transform in panel():
        destination = DATA / f"{source.name}--{variant}"
        new_umis, stats = variant_umis(source, json.loads(
            (source / "manifest.json").read_text()), transform)
        manifest = label_case(
            source, destination, new_umis, transform.upper(),
            f"{variant}: {transform}",
            {"transform_variant": variant, "transform_kind": transform,
             "declared_error_rate": ERROR_RATES.get(transform, 0.0),
             "transform_fallbacks": stats["fallbacks"]})
        verify_label_case(source, destination, transform.upper())
        if transform == "exact":
            for relative in ("reads/R1.fastq.gz", "reads/R2.fastq.gz"):
                if (fingerprint(source / relative)
                        != fingerprint(destination / relative)):
                    raise ValueError(f"identity transform changed {relative}")
        transform_stats[variant] = {
            **stats, "pairs": len(new_umis),
            "distinct_umis": len(set(new_umis)),
            "dense_umis": len(dense_molecule_umis(
                read_fastq(destination / "reads" / "R1.fastq.gz")))}
        derived.append((variant, destination, transform))
        manifests[destination.name] = fingerprint(destination / "manifest.json")
    (OUT / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    (OUT / "transform-stats.json").write_text(
        json.dumps(transform_stats, indent=2, sort_keys=True) + "\n")
    print(f"prepared {len(panel())} label variants over {len(SOURCES)} sources")
    return derived


def records_path():
    return OUT / "runs.jsonl"


def done():
    return {(record["arm"], record["panel"]): record
            for record in read_records(records_path())}


def run(derived):
    records = done()
    todo = [(arm, variant, case) for variant, case, _ in derived
            for arm in arms_for(variant)
            if (arm, variant) not in records]
    print(f"{len(todo)} arms to run, {len(records)} recorded")
    for index, (arm, variant, case) in enumerate(todo):
        output = OUT / arm / f"{variant}.fasta"
        log = LOGS / arm / f"{variant}.log"
        record = run_arm(ARMS[arm], case, output, log)
        record.update({"arm": arm, "panel": variant})
        append_record(records_path(), record)
        print(f"[{index + 1}/{len(todo)}] {arm} {variant} rc={record['rc']} "
              f"{record['elapsed_seconds']}s", flush=True)


def seal(derived):
    records = done()
    expected = {(arm, variant) for variant, _, _ in derived
                for arm in arms_for(variant)}
    missing = expected - set(records)
    if missing:
        raise SystemExit(f"missing {len(missing)} arms before sealing: "
                         f"{sorted(missing)[:5]}")
    lines = [f"{records[(arm, variant)]['output_sha256']}  "
             f"{arm}/{variant}.fasta"
             for variant, _, _ in derived for arm in arms_for(variant)]
    (OUT / "SEAL.sha256").write_text("\n".join(lines) + "\n")
    print(f"sealed {len(lines)} outputs")


def score(derived):
    from benchmarks.expanded.pcr_jackpot_umi_molecule import score_output
    records = done()
    results = {}
    for variant, case, _ in derived:
        for arm in PLAIN_ARMS:
            if (arm, variant) not in records:
                continue
            record = records[(arm, variant)]
            output = OUT / arm / f"{variant}.fasta"
            scored = score_output(case, output) if output.is_file() else {
                "score": 0.0, "fraction": 0.0, "contig_count": 0,
                "max_contig_len": 0, "truth31_union_recovery": 0.0}
            results[f"{arm}/{variant}"] = {
                **scored, "output_sha256": record["output_sha256"],
                "elapsed_seconds": record["elapsed_seconds"]}
    (OUT / "summary.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n")
    print(f"scored {len(results)} plain arms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("phase", choices=("prepare", "run", "seal", "score",
                                          "all"))
    args = parser.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    derived = prepare()
    if args.phase in ("run", "all"):
        run(derived)
    if args.phase in ("seal", "all"):
        seal(derived)
    if args.phase in ("score", "all"):
        score(derived)


if __name__ == "__main__":
    main()
