"""Declared runner for the coordinate-sum amplification panel.

Phases are ordered: generate and authenticate source cases, derive label
variants (UB:Z token only), run every arm with read paths only, seal all
outputs, and only then open hidden truth for post hoc scoring.  The assembler
never receives a truth, label, seed, origin or audit path.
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

from harness import (DATA, LOGS, OUT, append_record, dense_molecule_umis,  # noqa: E402
                     fingerprint, fresh_mutation, label_case,
                     pair_rng, read_fastq, read_records, run_arm, umi_of,
                     verify_label_case)

BIN = EVIDENCE / "bin"
ARMS = {
    "off": BIN / "ivanka-off",
    "current": BIN / "ivanka-current",
    "coordsum": BIN / "ivanka-coordsum",
    "trace-all": BIN / "ivanka-trace-all",
}
SOURCES = (
    ("jackpot-dense", dict(pool="jackpot", molecules=520, seed=27100, pairs=20000)),
    ("jackpot-low1200", dict(pool="jackpot", molecules=520, seed=27101, pairs=1200)),
    ("jackpot-low600", dict(pool="jackpot", molecules=520, seed=27102, pairs=600)),
    ("independent", dict(pool="independent", molecules=520, seed=27103, pairs=520)),
    ("clonal", dict(pool="clonal", molecules=1, seed=27104, pairs=2000)),
    ("coordinate-collision", dict(pool="coordinate-collision", molecules=2,
                                 seed=27105, pairs=2000)),
    ("umi-collision", dict(pool="umi-collision", molecules=2, seed=27106,
                           pairs=2000)),
)
NOUMI = ("no-umi", dict(seed=27107, pairs=2000))
ERROR_RATE = 0.10
PLAIN_ARMS = ("off", "current", "coordsum")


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


def ensure_noumi():
    from benchmarks.expanded.synthetic import generate_case
    seed, pairs = NOUMI[1]["seed"], NOUMI[1]["pairs"]
    case = DATA / f"pcr_jackpot-s{seed:03d}"
    if not (case / "manifest.json").is_file():
        generate_case(DATA, "pcr_jackpot", seed, pairs)
    manifest = json.loads((case / "manifest.json").read_text())
    if manifest.get("synthetic_mode") is not None or manifest.get("seed") != seed:
        raise ValueError(f"not the declared no-UMI case: {case}")
    for relative, digest in manifest["sha256"].items():
        if fingerprint(case / relative) != digest:
            raise ValueError(f"source digest mismatch: {case}/{relative}")
    return case, manifest


def origins(case):
    labels = json.loads(
        (Path(case) / "hidden-truth" / "molecule-labels.json").read_text())
    return [row["molecule"] for row in labels["pairs"]]


def variant_umis(source):
    """Exact source UMIs and the error10 variant, deterministic per pair."""
    pairs = read_fastq(Path(source) / "reads" / "R1.fastq.gz")
    source_umis = [umi_of(row[0]) for row in pairs]
    origin = origins(source)
    used = {}
    for umi, molecule in zip(source_umis, origin):
        used.setdefault(umi, molecule)
    error = []
    fallbacks = 0
    for index, (umi, molecule) in enumerate(zip(source_umis, origin)):
        value = pair_rng(Path(source).name, index, "error")
        if value % 1000 < int(ERROR_RATE * 1000):
            candidate, fresh = fresh_mutation(umi, value // 1000, used, molecule)
            if not fresh:
                fallbacks += 1
            used[candidate] = molecule
            error.append(candidate)
        else:
            error.append(umi)
    return source_umis, error, {"fallbacks": fallbacks}


def panel():
    declared = []
    for name, spec in SOURCES:
        source = DATA / case_name(spec["pool"], spec["molecules"], spec["seed"])
        for variant, transform in ((f"{name}-exact", "exact"),
                                   (f"{name}-error10", "error10")):
            declared.append((variant, DATA / f"{source.name}--{variant}",
                             transform, name))
    declared.append(("no-umi-raw", DATA / f"pcr_jackpot-s{NOUMI[1]['seed']:03d}",
                     None, "no-umi"))
    return declared


def prepare():
    manifests = {}
    for name, spec in SOURCES:
        source, manifest = ensure_source(name, spec)
        manifests[source.name] = fingerprint(source / "manifest.json")
    source, manifest = ensure_noumi()
    manifests[source.name] = fingerprint(source / "manifest.json")
    transform_stats = {}
    for name, spec in SOURCES:
        source = DATA / case_name(spec["pool"], spec["molecules"], spec["seed"])
        for variant, transform in ((f"{name}-exact", "exact"),
                                   (f"{name}-error10", "error10")):
            destination = DATA / f"{source.name}--{variant}"
            exact, error, stats = variant_umis(source)
            new_umis = exact if transform == "exact" else error
            label_case(
                source, destination, new_umis, transform.upper(),
                f"{variant}: {transform}",
                {"transform_variant": variant, "transform_kind": transform,
                 "declared_error_rate": (ERROR_RATE if transform == "error10"
                                         else 0.0),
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
            manifests[destination.name] = fingerprint(
                destination / "manifest.json")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "case-manifests.json").write_text(
        json.dumps(manifests, indent=2, sort_keys=True) + "\n")
    (OUT / "transform-stats.json").write_text(
        json.dumps(transform_stats, indent=2, sort_keys=True) + "\n")
    print(f"prepared {len(panel())} variants over {len(SOURCES) + 1} sources")


def records_path():
    return OUT / "runs.jsonl"


def done():
    return {(record["arm"], record["panel"]): record
            for record in read_records(records_path())}


def run():
    records = done()
    todo = [(arm, variant, case)
            for variant, case, _transform, _name in panel()
            for arm in ARMS if (arm, variant) not in records]
    print(f"{len(todo)} arms to run, {len(records)} recorded")
    for index, (arm, variant, case) in enumerate(todo):
        output = OUT / arm / f"{variant}.fasta"
        log = LOGS / arm / f"{variant}.log"
        record = run_arm(ARMS[arm], case, output, log)
        record.update({"arm": arm, "panel": variant})
        append_record(records_path(), record)
        print(f"[{index + 1}/{len(todo)}] {arm} {variant} rc={record['rc']} "
              f"{record['elapsed_seconds']}s", flush=True)


def seal():
    records = done()
    expected = {(arm, variant) for variant, _case, _t, _n in panel()
                for arm in ARMS}
    missing = expected - set(records)
    if missing:
        raise SystemExit(f"missing {len(missing)} arms before sealing: "
                         f"{sorted(missing)[:5]}")
    lines = [f"{records[(arm, variant)]['output_sha256']}  {arm}/{variant}.fasta"
             for variant, _case, _t, _n in panel() for arm in ARMS]
    (OUT / "SEAL.sha256").write_text("\n".join(lines) + "\n")
    print(f"sealed {len(lines)} outputs")


def score():
    from benchmarks.expanded.pcr_jackpot_umi_molecule import score_output
    records = done()
    results = {}
    for variant, case, _transform, _name in panel():
        for arm in PLAIN_ARMS:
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
    LOGS.mkdir(parents=True, exist_ok=True)
    prepare()
    if args.phase in ("run", "all"):
        run()
    if args.phase in ("seal", "all"):
        seal()
    if args.phase in ("score", "all"):
        score()


if __name__ == "__main__":
    main()
