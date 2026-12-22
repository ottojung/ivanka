"""Binding v27 boundary-referent experiment.

Implements the cases, arms, probes, aggregation and decision rules of
PREDECLARATION-boundary-semantics-v27-20261222.md
(sha256 22bbbd01...). Hidden truth is opened only after every declared
arm output is sealed.
"""
import argparse
import concurrent.futures
import json
import resource
import statistics
import subprocess
import time
from pathlib import Path

from .mixture_discriminate_v26 import (
    category_v26,
    covered,
    digest,
    span_row,
    split_span,
    support_breakdown,
    symmetric_spans,
)
from .molecule_discriminate_v22 import classify, molecule_span, truth_of
from .pcr_jackpot_umi_molecule import score_output
from .synthetic import PCR_JACKPOT_UMI_MODE, generate_case

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent
EVIDENCE = WORK / "evidence"
CASES = WORK / "cases"
RECOVERY = WORK / "recovery"
OUT = EVIDENCE / "out"
LOGS = EVIDENCE / "logs"
RUNS = EVIDENCE / "runs.jsonl"
IDENTITY = EVIDENCE / "identity.txt"
MANIFESTS = EVIDENCE / "cases-manifests.json"
SEAL = EVIDENCE / "SEAL.sha256"
VERDICT = EVIDENCE / "verdict-v27.json"

SEEDS = tuple(range(26007, 26019))
REGIONS = {
    **{seed: (0, 1500) for seed in range(26007, 26013)},
    **{seed: (4000, 5500) for seed in range(26013, 26019)},
}
CLONAL, INDEPENDENT, NOUMI = 26019, 26020, 26021
RECOVERY_SEED = 25146
RECOVERY_SPAN = (5, 1268)
MIXTURE_PAIRS = 12441
CONTROL_PAIRS = 40000
MOLECULES = 520
MIN_SPAN = 50
BOUNDARY = 0.15
ELIGIBLE_T = 0.3
MIN_ELIGIBLE = 9
MIN_MEDIAN = 0.5
MIN_F_PROBES = 3
LADDER = [800, 80, 40]
PER_STRATUM = 13
INDEPENDENT_MOLECULES = 481
LADDER_MOLECULES = PER_STRATUM * len(LADDER)
LADDER_COPIES = PER_STRATUM * sum(LADDER)

ARM_FEATURES = {
    "off": [],
    "molecule": ["umi-copy-clamp",
                 "umi-independent-assigned-denominator-experiment"],
}
BINARIES = {
    "off": "0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1",
    "molecule": "40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b",
}
BINARY_ROOT = (ROOT / "benchmarks" / "expanded"
               / "x0Ksvf-mixture-discriminate-v26-20261222" / "bin")


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


def case(pool, seed):
    return CASES / case_name(pool, seed)


def noumi_case():
    return CASES / f"pcr_jackpot-s{NOUMI:03d}"


def generate(root, pool, seed, pairs, umi=True, ladder_region=None):
    name = case_name(pool, seed) if umi else f"pcr_jackpot-s{seed:03d}"
    target = root / name
    if target.exists():
        return json.loads((target / "manifest.json").read_text())
    return generate_case(root, "pcr_jackpot", seed, pairs,
                         umi_mode=PCR_JACKPOT_UMI_MODE if umi else None,
                         umi_pool=pool, umi_molecules=MOLECULES,
                         umi_ladder_region=ladder_region)


def umi_collisions(target):
    labels = target / "hidden-truth" / "molecule-labels.json"
    if not labels.is_file():
        return None
    tokens = [m["umi"] for m in json.loads(labels.read_text())["molecules"]]
    return len(tokens) - len(set(tokens))


def phase_generate():
    CASES.mkdir(parents=True, exist_ok=True)
    manifests = {}
    for seed in SEEDS:
        manifests[case_name("mixture", seed)] = generate(
            CASES, "mixture", seed, MIXTURE_PAIRS,
            ladder_region=REGIONS[seed])
    for pool, seed in (("clonal", CLONAL), ("independent", INDEPENDENT)):
        manifests[case_name(pool, seed)] = generate(
            CASES, pool, seed, CONTROL_PAIRS)
    manifests[noumi_case().name] = generate(
        CASES, "jackpot", NOUMI, 2000, umi=False)
    RECOVERY.mkdir(parents=True, exist_ok=True)
    manifests[f"recovery-{case_name('jackpot', RECOVERY_SEED)}"] = generate(
        RECOVERY, "jackpot", RECOVERY_SEED, CONTROL_PAIRS)
    summary = {}
    for name, manifest in sorted(manifests.items()):
        target = (RECOVERY / name.removeprefix("recovery-")
                  if name.startswith("recovery-") else CASES / name)
        summary[name] = {
            "family": manifest["family"], "seed": manifest["seed"],
            "pairs": manifest["pairs"],
            "synthetic_mode": manifest.get("synthetic_mode"),
            "umi_pool": manifest.get("umi_pool"),
            "umi_molecule_count": manifest.get("umi_molecule_count"),
            "umi_mixture_ladder": manifest.get("umi_mixture_ladder"),
            "umi_mixture_stratum_molecules":
                manifest.get("umi_mixture_stratum_molecules"),
            "umi_independent_molecules":
                manifest.get("umi_independent_molecules"),
            "umi_ladder_region": manifest.get("umi_ladder_region"),
            "umi_collisions": umi_collisions(target),
            "sha256": manifest["sha256"]}
    MANIFESTS.write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"cases": len(summary)}, sort_keys=True))


def limits():
    resource.setrlimit(resource.RLIMIT_AS, (4_000_000_000, 4_000_000_000))
    resource.setrlimit(resource.RLIMIT_CPU, (2400, 2400))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


def execute(binary, target, output, log):
    output.parent.mkdir(parents=True, exist_ok=True)
    log.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    with log.open("wb") as stream:
        proc = subprocess.run(
            [str(binary), "--reads1", str(target / "reads" / "R1.fastq.gz"),
             "--reads2", str(target / "reads" / "R2.fastq.gz"),
             "--output", str(output)],
            env={}, stdout=stream, stderr=stream, preexec_fn=limits,
            timeout=900, check=False)
    elapsed = round(time.monotonic() - started, 3)
    return {"rc": proc.returncode,
            "sha256": digest(output) if output.is_file() else None,
            "bytes": output.stat().st_size if output.is_file() else None,
            "stderr_sha256": digest(log), "elapsed_seconds": elapsed}


def read_records():
    if not RUNS.exists():
        return {}
    return {row["label"]: row
            for row in map(json.loads, RUNS.read_text().splitlines())}


def verify_reads():
    """Every case read digest matches its manifest before any arm runs."""
    for target in sorted(path for path in CASES.iterdir() if path.is_dir()):
        manifest = json.loads((target / "manifest.json").read_text())
        for name, expected in manifest["sha256"].items():
            if not name.startswith("reads/"):
                continue
            actual = digest(target / name)
            if actual != expected:
                raise SystemExit(f"read digest mismatch: {target.name}/{name}")
    print("read digests verified")


def arm_specs():
    specs = []
    for seed in SEEDS:
        for arm in ("off", "molecule"):
            specs.append((f"{arm}-s{seed}", arm, case("mixture", seed),
                          "mixture", seed))
    specs.append((f"off-clonal-{CLONAL}", "off", case("clonal", CLONAL),
                  "control", CLONAL))
    specs.append((f"off-independent-{INDEPENDENT}", "off",
                  case("independent", INDEPENDENT), "control", INDEPENDENT))
    specs.append(("off-noumi", "off", noumi_case(), "noumi", NOUMI))
    specs.append(("molecule-noumi", "molecule", noumi_case(), "noumi", NOUMI))
    specs.append((f"off-r-{SEEDS[0]}", "off", case("mixture", SEEDS[0]),
                  "repeat", SEEDS[0]))
    specs.append((f"molecule-r-{SEEDS[0]}", "molecule",
                  case("mixture", SEEDS[0]), "repeat", SEEDS[0]))
    return specs


def phase_run():
    verify_reads()
    records = read_records()
    for label, row in records.items():
        if row["record"]["rc"] == 0 and row["record"]["sha256"] != digest(
                OUT / f"{label}.fasta"):
            raise SystemExit(f"sealed record digest mismatch: {label}")
    specs = [spec for spec in arm_specs() if spec[0] not in records]
    with RUNS.open("a") as journal, \
            concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures = {}
        for label, arm, target, kind, seed in specs:
            future = pool.submit(
                execute, EVIDENCE / "bin" / arm, target,
                OUT / f"{label}.fasta", LOGS / f"{label}.log")
            futures[future] = (label, arm, target, kind, seed)
        for future in concurrent.futures.as_completed(futures):
            label, arm, target, kind, seed = futures[future]
            record = future.result()
            journal.write(json.dumps({
                "label": label, "arm": arm, "case": target.name,
                "kind": kind, "seed": seed, "record": record},
                sort_keys=True) + "\n")
            journal.flush()
            print(label, record["rc"], record["sha256"], flush=True)
    if len(read_records()) != len(arm_specs()):
        raise SystemExit("declared record set incomplete")


def phase_seal():
    entries = [f"{digest(path)}  {path.name}"
               for path in sorted(OUT.glob("*.fasta"))]
    SEAL.write_text("\n".join(entries) + "\n")
    verify_seal()


def verify_seal():
    expected = {}
    for line in SEAL.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        expected[name] = checksum
    actual = {path.name: digest(path) for path in OUT.glob("*.fasta")}
    if expected != actual:
        raise ValueError("seal mismatch")


def span_row_kind(seed, kind, direction, start, end, target):
    return span_row(seed, kind, direction, start, end, target)


def components(seed, region):
    target = case("mixture", seed)
    truth = truth_of(target)
    off = covered(OUT / f"off-s{seed}.fasta", truth)
    molecule = covered(OUT / f"molecule-s{seed}.fasta", truth)
    rows = []
    for span in symmetric_spans(off, molecule):
        for kind, start, end, direction in split_span(span, region):
            rows.append(span_row_kind(seed, kind, direction,
                                      start, end, target))
    return rows


def zone_probe(seed, region, target):
    measured = classify(target, list(region))
    breakdown = support_breakdown(target, list(region))
    row = {"seed": seed, "kind": "ZONE-PROBE",
           "direction": "DECLARED", "start": region[0], "end": region[1],
           "length": region[1] - region[0], **measured, **breakdown}
    row["category"] = category_v26(
        row["molecules"], row["max_molecule_share"], row["greedy_tiling"],
        row["tiling_reaches"], row["min_molecule_depth"],
        row["ladder_support"])
    return row


def controls():
    result = {}
    for pool, seed, expected in (("clonal", CLONAL, "AMPLIFICATION"),
                                 ("independent", INDEPENDENT, "INDEPENDENT")):
        target = case(pool, seed)
        span = molecule_span(target)
        measured = classify(target, span)
        measured["category"] = category_v26(
            measured["molecules"], measured["max_molecule_share"],
            measured["greedy_tiling"], measured["tiling_reaches"],
            measured["min_molecule_depth"],
            LADDER_MOLECULES if pool == "clonal" else 0)
        result[pool] = {"span": span, "expected": expected, **measured}
    return result


def recovery():
    target = RECOVERY / case_name("jackpot", RECOVERY_SEED)
    manifest = json.loads((target / "manifest.json").read_text())
    expected = {
        "reads/R1.fastq.gz":
            "b7b7717041ad464205fff153fb14b9edebbe7c89277abdef94b46181d45a2250",
        "reads/R2.fastq.gz":
            "2d950c5413f9e5b4622d8a86ad046e0ff86fe4273185414261dcbc59c162222d",
        "hidden-truth/haplotypes.fasta":
            "ccb0524c9b019bf23264121b4ad47003c28ed12a34f6eca383c0564160473679"}
    digests = all(manifest["sha256"].get(name) == value
                  for name, value in expected.items())
    result = classify(target, list(RECOVERY_SPAN))
    reproduced = (digests and result["molecules"] == 51
                  and result["total_reads"] == 3874
                  and result["max_molecule_reads"] == 96
                  and round(result["max_molecule_share"], 10) == 0.0247805885
                  and result["greedy_tiling"] == 6
                  and result["tiling_reaches"] is True
                  and result["min_molecule_depth"] == 1
                  and result["category"] == "INDEPENDENT")
    return {"read_digests_match": digests, "target": result,
            "reproduced": reproduced}


def fractions(rows):
    if not rows:
        return 0.0, 0.0
    return (sum(1 for row in rows if row["abundance"] >= BOUNDARY)
            / len(rows),
            sum(1 for row in rows if row["pair_abundance"] >= BOUNDARY)
            / len(rows))


def decide(validity, f_rows, z_rows):
    if not all(validity.values()):
        return "INVALID", {}
    if len(f_rows) < MIN_F_PROBES:
        return "INCONCLUSIVE-NO-INDEPENDENT", {}
    fA, fP = fractions(f_rows)
    zA, zP = fractions(z_rows)
    sepA, sepP = fA - zA, fP - zP
    scores = {"fA": fA, "fP": fP, "zA": zA, "zP": zP,
              "sepA": sepA, "sepP": sepP}
    if sepA >= 0.5 and sepP <= 0.0:
        return "MOLECULE-SEMANTICS", scores
    if sepP >= 0.5 and sepA <= 0.0:
        return "PAIR-SEMANTICS", scores
    if sepA >= 0.5 and sepP >= 0.5:
        return "BOTH-SEPARATE", scores
    if sepA <= 0.0 and sepP <= 0.0:
        return "NEITHER-SEPARATES", scores
    return "MIXED", scores


def manifest_path(name):
    if name.startswith("recovery-"):
        return RECOVERY / name.removeprefix("recovery-") / "manifest.json"
    return CASES / name / "manifest.json"


def manifest_ok(name, entry):
    manifest = json.loads(manifest_path(name).read_text())
    same = all(manifest.get(key) == entry[key]
               for key in ("family", "seed", "pairs"))
    if entry["umi_mixture_ladder"] is not None:
        same = same and (
            manifest.get("umi_mixture_ladder") == entry["umi_mixture_ladder"]
            and manifest.get("umi_mixture_stratum_molecules")
            == entry["umi_mixture_stratum_molecules"]
            and manifest.get("umi_independent_molecules")
            == entry["umi_independent_molecules"]
            and manifest.get("pairs")
            == entry["umi_independent_molecules"]
            + entry["umi_mixture_stratum_molecules"]
            * sum(entry["umi_mixture_ladder"]))
    if entry["umi_ladder_region"] is not None:
        region = entry["umi_ladder_region"]
        labels = json.loads(
            (manifest_path(name).parent / "hidden-truth"
             / "molecule-labels.json").read_text())["molecules"]
        amplified = entry["umi_mixture_stratum_molecules"] * len(
            entry["umi_mixture_ladder"])
        same = same and manifest.get("umi_ladder_region") == region
        same = same and all(
            region[0] <= molecule["fragment_start"]
            and molecule["fragment_start"] + molecule["fragment_insert"]
            <= region[1]
            for molecule in labels[:amplified])
    else:
        same = same and manifest.get("umi_ladder_region") is None
    return same and manifest["sha256"] == entry["sha256"]


def phase_score():
    verify_seal()
    records = read_records()
    specs = arm_specs()
    validity = {}
    identity = dict(line.split() for line in IDENTITY.read_text().splitlines()
                    if len(line.split()) == 2)
    validity["V0_binaries"] = all(
        identity.get(arm) == digest(EVIDENCE / "bin" / arm)
        and identity.get(arm) == expected
        for arm, expected in BINARIES.items())
    validity["V1_records"] = (
        len(records) == len(specs) and set(records) == {s[0] for s in specs}
        and all(row["record"]["rc"] == 0
                and row["record"]["sha256"] == digest(OUT / f"{label}.fasta")
                and (LOGS / f"{label}.log").is_file()
                for label, row in records.items()))
    validity["V2_determinism"] = all(
        records[f"{arm}-r-{SEEDS[0]}"]["record"]["sha256"]
        == records[f"{arm}-s{SEEDS[0]}"]["record"]["sha256"]
        for arm in ("off", "molecule"))
    validity["V3_noumi_identity"] = (
        records["off-noumi"]["record"]["sha256"]
        == records["molecule-noumi"]["record"]["sha256"])
    control = controls()
    validity["V4_controls"] = (
        control["clonal"]["category"] == "AMPLIFICATION"
        and control["independent"]["category"] == "INDEPENDENT")
    baseline = {}
    for seed in SEEDS:
        scored = score_output(case("mixture", seed),
                              OUT / f"off-s{seed}.fasta")
        baseline[seed] = {
            "T": scored["truth31_union_recovery"],
            "contigs": scored["contig_count"],
            "eligible": (scored["contig_count"] >= 1
                         and scored["truth31_union_recovery"] >= ELIGIBLE_T)}
    eligible = {seed: row for seed, row in baseline.items() if row["eligible"]}
    median = statistics.median(row["T"] for row in baseline.values())
    validity["V5a_eligible_count"] = len(eligible) >= MIN_ELIGIBLE
    validity["V5b_median"] = median >= MIN_MEDIAN
    recovered = recovery()
    validity["V6_v23_recovery"] = recovered["reproduced"]
    manifests = json.loads(MANIFESTS.read_text())
    validity["V7_case_manifests"] = all(
        manifest_path(name).is_file() and manifest_ok(name, entry)
        for name, entry in manifests.items())
    rows = [row for seed in eligible
            for row in components(seed, REGIONS[seed])]
    probes = [zone_probe(seed, REGIONS[seed], case("mixture", seed))
              for seed in eligible]
    validity["V8_ladder_free_integrity"] = all(
        row["ladder_support"] == 0 for row in rows if row["kind"] == "FREE")
    validity["V9_zone_integrity"] = all(
        probe["ladder_support"] == LADDER_MOLECULES
        and probe["copies_support"] >= LADDER_COPIES
        for probe in probes)
    free = [row for row in rows if row["kind"] == "FREE"]
    f_rows = [row for row in free if row["category"] == "INDEPENDENT"]
    verdict, scores = decide(validity, f_rows, probes)
    independent = [row for row in free + probes
                   if row["category"] == "INDEPENDENT"]
    result = {
        "predeclaration_sha256":
            "22bbbd013ff6ec92c83b265adafa38491956440c7e69eed15db16dd45a32e734",
        "branch": "work/x0Ksvf-boundary-semantics-v27-20261222",
        "validity": validity, "controls": control,
        "recovery_v23": recovered, "baseline": baseline,
        "median_T_off": median, "eligible_seeds": sorted(eligible),
        "ineligible_seeds": sorted(set(SEEDS) - set(eligible)),
        "K_free": len(free), "K_F": len(f_rows), "K_Z": len(probes),
        "scores": scores, "spans": rows, "zone_probes": probes,
        "boundary_hits": [
            {"seed": row["seed"], "kind": row["kind"],
             "start": row["start"], "end": row["end"],
             "n": row["molecules"], "abundance": row["abundance"],
             "pair_abundance": row["pair_abundance"]}
            for row in independent if row["abundance"] >= BOUNDARY],
        "molecule_rich_pair_poor":
            sum(1 for row in free if row["abundance"] >= BOUNDARY
                and row["pair_abundance"] < 0.05),
        "verdict": verdict}
    VERDICT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in
                      ("validity", "K_free", "K_F", "K_Z", "scores",
                       "verdict")}, indent=2, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True,
                        choices=("generate", "run", "seal", "score"))
    args = parser.parse_args()
    {"generate": phase_generate, "run": phase_run,
     "seal": phase_seal, "score": phase_score}[args.phase]()


if __name__ == "__main__":
    main()
