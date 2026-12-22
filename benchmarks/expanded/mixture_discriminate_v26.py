"""Binding v26 sparse-label and boundary-reachability experiment.

Implements the cases, arms, span selection, stratum decomposition,
aggregation and decision rules of
PREDECLARATION-mixture-discriminate-v26-20261222.md
(sha256 5cd583ed...). Hidden truth is opened only after every declared arm
output is sealed.
"""
import argparse
import concurrent.futures
import hashlib
import itertools
import json
import resource
import statistics
import subprocess
import time
from collections import Counter
from pathlib import Path

from .analyze_25131_v21 import map_to_truth, read_counts, read_fasta
from .molecule_discriminate_v22 import (
    AMPLIFICATION_MAX_MOLECULES,
    AMPLIFICATION_SHARE,
    INDEPENDENT_MIN_MOLECULES,
    INDEPENDENT_SHARE,
    INDEPENDENT_TILING,
    OVERLAP,
    classify,
    molecule_span,
    truth_of,
)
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
VERDICT = EVIDENCE / "verdict-v26.json"

STANDARD = tuple(range(25900, 25912))
LOCALIZED_REGIONS = {
    **{seed: (0, 1500) for seed in (25912, 25913, 25914, 25915, 25916, 25918)},
    **{seed: (4000, 5500) for seed in (25919, 25920, 25921,
                                      25922, 25923, 25924)},
}
LOCALIZED = tuple(sorted(LOCALIZED_REGIONS))
MIXTURE = STANDARD + LOCALIZED
CLONAL, INDEPENDENT, NOUMI = 25925, 25926, 25927
CLAMP_SEEDS = STANDARD[:6]
RECOVERY_SEED = 25146
RECOVERY_SPAN = (5, 1268)
MIXTURE_PAIRS = 12441
CONTROL_PAIRS = 40000
MOLECULES = 520
MIN_SPAN = 50
BOUNDARY = 0.15
ELIGIBLE_T = 0.3
MIN_ELIGIBLE = 20
MIN_PER_PANEL = 9
MIN_MEDIAN = 0.5

ARM_FEATURES = {
    "off": [],
    "clamp": ["umi-copy-clamp"],
    "molecule": ["umi-copy-clamp",
                 "umi-independent-assigned-denominator-experiment"],
}


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


def case(pool, seed):
    return CASES / case_name(pool, seed)


def noumi_case():
    return CASES / f"pcr_jackpot-s{NOUMI:03d}"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def reverse_complement(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canonical(sequence):
    return min(sequence, reverse_complement(sequence))


def union(intervals):
    merged = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def covered(output, truth):
    intervals = [span for _, sequence in read_fasta(output)
                 if (span := map_to_truth(sequence, truth)) is not None]
    return union(intervals)


def symmetric_spans(left, right, minimum=MIN_SPAN):
    """Maximal intervals covered by exactly one side, at least minimum long."""
    left, right = union(left), union(right)
    points = sorted({point for interval in left + right for point in interval})
    spans = []
    for start, end in itertools.pairwise(points):
        in_left = any(s <= start and end <= e for s, e in left)
        in_right = any(s <= start and end <= e for s, e in right)
        if in_left == in_right:
            continue
        direction = "OFF-ONLY" if in_left else "MOLECULE-ONLY"
        if spans and spans[-1][2] == direction and spans[-1][1] == start:
            spans[-1] = (spans[-1][0], end, direction)
        else:
            spans.append((start, end, direction))
    return [span for span in spans if span[1] - span[0] >= minimum]


def split_span(span, region):
    """Split one differential span into ZONE and FREE intersections."""
    start, end, direction = span
    if region is None:
        return [("ALL", start, end, direction)]
    left, right = region
    pieces = []
    for kind, a, b in (("FREE", start, min(end, left)),
                      ("ZONE", max(start, left), min(end, right)),
                      ("FREE", max(start, right), end)):
        if b - a >= MIN_SPAN and (kind, a, b, direction) not in pieces:
            pieces.append((kind, a, b, direction))
    return pieces


def overlap(molecule, span):
    start, end = span
    left = molecule["fragment_start"]
    right = left + molecule["fragment_insert"]
    return max(0, min(right, end) - max(left, start))


def stratum_copies(index, ladder, per_stratum):
    """Copies of one original molecule under the declared mixture schedule."""
    if per_stratum and index < per_stratum * len(ladder):
        return ladder[index // per_stratum]
    return 1


def support_breakdown(case_dir, span):
    """Evaluation-only ladder versus independent support of one span."""
    manifest = json.loads((case_dir / "manifest.json").read_text())
    labels = json.loads(
        (case_dir / "hidden-truth" / "molecule-labels.json").read_text())
    ladder = manifest.get("umi_mixture_ladder", [])
    per_stratum = manifest.get("umi_mixture_stratum_molecules", 0)
    counts = read_counts(case_dir)
    supporting = [m for m in labels["molecules"]
                  if overlap(m, span) >= OVERLAP]
    copies = [stratum_copies(m["molecule"], ladder, per_stratum)
              for m in supporting]
    reads = [counts.get(m["umi"], 0) for m in supporting]
    ladder_support = sum(1 for value in copies if value > 1)
    independent_support = sum(1 for value in copies if value == 1)
    ladder_reads = sum(r for r, c in zip(reads, copies) if c > 1)
    independent_reads = sum(r for r, c in zip(reads, copies) if c == 1)
    total_pairs = manifest["pairs"]
    return {
        "ladder_support": ladder_support,
        "independent_support": independent_support,
        "ladder_reads": ladder_reads,
        "independent_reads": independent_reads,
        "copies_support": sum(copies),
        "pair_abundance": sum(copies) / total_pairs if total_pairs else 0.0,
        "abundance": len(supporting) / MOLECULES,
    }


def category_v26(n, share, tiling, reaches, depth, ladder):
    """The v22 category with the explicit v26 SPARSE branch first."""
    if n <= AMPLIFICATION_MAX_MOLECULES and ladder == 0:
        return "SPARSE"
    if n <= AMPLIFICATION_MAX_MOLECULES or share >= AMPLIFICATION_SHARE:
        return "AMPLIFICATION"
    if (n >= INDEPENDENT_MIN_MOLECULES and share <= INDEPENDENT_SHARE
            and tiling >= INDEPENDENT_TILING and reaches and depth >= 1):
        return "INDEPENDENT"
    return "INCONCLUSIVE"


def span_row(seed, kind, direction, start, end, target):
    measured = classify(target, [start, end])
    breakdown = support_breakdown(target, [start, end])
    row = {"seed": seed, "kind": kind, "direction": direction,
           "start": start, "end": end, "length": end - start,
           **measured, **breakdown}
    row["category"] = category_v26(
        row["molecules"], row["max_molecule_share"], row["greedy_tiling"],
        row["tiling_reaches"], row["min_molecule_depth"],
        row["ladder_support"])
    row["amp_support"] = row["ladder_support"] >= 1
    row["sparse_label"] = row["category"] == "SPARSE"
    row["amp_without_ladder"] = (row["category"] == "AMPLIFICATION"
                                 and row["ladder_support"] == 0)
    row["ind_with_ladder"] = (row["category"] == "INDEPENDENT"
                              and row["ladder_support"] >= 1)
    row["boundary_hit"] = (row["category"] == "INDEPENDENT"
                           and row["abundance"] >= BOUNDARY)
    return row


def components(seed, region):
    target = case("mixture", seed)
    truth = truth_of(target)
    off = covered(OUT / f"off-s{seed}.fasta", truth)
    molecule = covered(OUT / f"molecule-s{seed}.fasta", truth)
    rows = []
    for span in symmetric_spans(off, molecule):
        for kind, start, end, direction in split_span(span, region):
            rows.append(span_row(seed, kind, direction, start, end, target))
    return rows


def aggregate(rows):
    def block(subset):
        counts = Counter(row["category"] for row in subset)
        independent = [row for row in subset
                       if row["category"] == "INDEPENDENT"]
        return {
            "K": len(subset),
            "kI": counts["INDEPENDENT"],
            "kA": counts["AMPLIFICATION"],
            "kX": counts["INCONCLUSIVE"],
            "kSP": counts["SPARSE"],
            "kA_bad": sum(1 for row in subset if row["amp_without_ladder"]),
            "kIL": sum(1 for row in subset if row["ind_with_ladder"]),
            "kL": sum(1 for row in subset if row["amp_support"]),
            "kPureI": sum(1 for row in subset if not row["amp_support"]),
            "A_max": max((row["abundance"] for row in independent),
                         default=0.0),
            "PA_max": max((row["pair_abundance"] for row in independent),
                          default=0.0),
            "k_off_only": sum(1 for row in subset
                              if row["direction"] == "OFF-ONLY"),
            "k_molecule_only": sum(1 for row in subset
                                   if row["direction"] == "MOLECULE-ONLY"),
        }

    summary = block(rows)
    summary["free"] = block([row for row in rows if row["kind"] == "FREE"])
    summary["zone"] = block([row for row in rows if row["kind"] == "ZONE"])
    summary["standard"] = block([row for row in rows
                                 if row["kind"] == "ALL"])
    summary["A_max_free"] = summary["free"]["A_max"]
    summary["PA_max_free"] = summary["free"]["PA_max"]
    summary["kI_free"] = summary["free"]["kI"]
    summary["boundary_hits"] = [
        {"seed": row["seed"], "kind": row["kind"], "start": row["start"],
         "end": row["end"], "n": row["molecules"],
         "abundance": row["abundance"],
         "pair_abundance": row["pair_abundance"]}
        for row in rows if row["boundary_hit"]]
    return summary


def decide(validity, summary):
    if not all(validity.values()):
        return "INVALID", ["INVALID"]
    flags = []
    if summary["kA_bad"] >= 1:
        flags.append("SPARSE-MISLABEL")
    elif summary["kSP"] >= 1:
        flags.append("SPARSE-FIXED")
    else:
        flags.append("SPARSE-NOT-EXERCISED")
    if summary["A_max_free"] >= BOUNDARY:
        flags.append("BOUNDARY-CHALLENGED")
    elif summary["kI_free"] >= 1:
        flags.append("INDEPENDENT-BELOW-BOUNDARY")
    else:
        flags.append("NO-INDEPENDENT-SPAN")
    sparse = next(flag for flag in flags if flag.startswith("SPARSE"))
    boundary = next(flag for flag in flags if flag in (
        "BOUNDARY-CHALLENGED", "INDEPENDENT-BELOW-BOUNDARY",
        "NO-INDEPENDENT-SPAN"))
    return f"{sparse}/{boundary}", flags


def arm_specs():
    specs = []
    for seed in MIXTURE:
        for arm in ("off", "molecule"):
            specs.append((f"{arm}-s{seed}", arm, case("mixture", seed),
                          "mixture", seed))
    for seed in CLAMP_SEEDS:
        specs.append((f"clamp-s{seed}", "clamp", case("mixture", seed),
                      "clamp", seed))
    specs.append(("off-clonal-25925", "off", case("clonal", CLONAL),
                  "control", CLONAL))
    specs.append(("off-independent-25926", "off",
                  case("independent", INDEPENDENT), "control", INDEPENDENT))
    specs.append(("off-noumi", "off", noumi_case(), "noumi", NOUMI))
    specs.append(("molecule-noumi", "molecule", noumi_case(), "noumi", NOUMI))
    specs.append(("off-r-25900", "off", case("mixture", STANDARD[0]),
                  "repeat", STANDARD[0]))
    specs.append(("molecule-r-25900", "molecule", case("mixture", STANDARD[0]),
                  "repeat", STANDARD[0]))
    return specs


def generate(root, pool, seed, pairs, umi=True, ladder_region=None):
    name = (case_name(pool, seed) if umi else f"pcr_jackpot-s{seed:03d}")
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
    molecules = json.loads(labels.read_text())["molecules"]
    tokens = [m["umi"] for m in molecules]
    return len(tokens) - len(set(tokens))


def phase_generate():
    CASES.mkdir(parents=True, exist_ok=True)
    manifests = {}
    for seed in STANDARD:
        manifests[case_name("mixture", seed)] = generate(
            CASES, "mixture", seed, MIXTURE_PAIRS)
    for seed in LOCALIZED:
        manifests[case_name("mixture", seed)] = generate(
            CASES, "mixture", seed, MIXTURE_PAIRS,
            ladder_region=LOCALIZED_REGIONS[seed])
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


def phase_run():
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
    entries = []
    for path in sorted(OUT.glob("*.fasta")):
        entries.append(f"{digest(path)}  {path.name}")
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


def controls():
    result = {}
    for pool, seed, expected in (("clonal", CLONAL, "AMPLIFICATION"),
                                 ("independent", INDEPENDENT, "INDEPENDENT")):
        target = case(pool, seed)
        span = molecule_span(target)
        measured = classify(target, span)
        # The clonal pool is one molecule carrying every pair, so its single
        # molecule is amplification-supported; the independent pool has no
        # amplified stratum. Controls are not mixture spans, so the v26
        # SPARSE branch is not applied to them.
        measured["category"] = category_v26(
            measured["molecules"], measured["max_molecule_share"],
            measured["greedy_tiling"], measured["tiling_reaches"],
            measured["min_molecule_depth"],
            1 if pool == "clonal" else 0)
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


def clamp_wiring(records):
    checks = {}
    for seed in CLAMP_SEEDS:
        clamp = Counter(canonical(sequence) for _, sequence in read_fasta(
            OUT / f"clamp-s{seed}.fasta"))
        molecule = Counter(canonical(sequence) for _, sequence in read_fasta(
            OUT / f"molecule-s{seed}.fasta"))
        checks[seed] = {
            "subset": not (clamp - molecule),
            "identical": records[f"clamp-s{seed}"]["record"]["sha256"]
            == records[f"molecule-s{seed}"]["record"]["sha256"]}
    return {"seeds": checks,
            "wire_ok": all(entry["subset"] for entry in checks.values())}


def phase_score():
    verify_seal()
    records = read_records()
    specs = arm_specs()
    validity = {}
    identity = dict(line.split() for line in IDENTITY.read_text().splitlines()
                    if len(line.split()) == 2)
    validity["V0_binaries"] = all(
        identity.get(arm) == digest(EVIDENCE / "bin" / arm)
        for arm in ARM_FEATURES)
    validity["V1_records"] = (
        len(records) == len(specs) and set(records) == {s[0] for s in specs}
        and all(row["record"]["rc"] == 0
                and row["record"]["sha256"] == digest(OUT / f"{label}.fasta")
                and (LOGS / f"{label}.log").is_file()
                for label, row in records.items()))
    validity["V2_determinism"] = all(
        records[f"{arm}-r-25900"]["record"]["sha256"]
        == records[f"{arm}-s25900"]["record"]["sha256"]
        for arm in ("off", "molecule"))
    validity["V3_noumi_identity"] = (
        records["off-noumi"]["record"]["sha256"]
        == records["molecule-noumi"]["record"]["sha256"])
    control = controls()
    validity["V4_controls"] = (
        control["clonal"]["category"] == "AMPLIFICATION"
        and control["independent"]["category"] == "INDEPENDENT")
    baseline = {}
    for seed in MIXTURE:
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
    validity["V5b_stratified"] = (
        sum(1 for seed in STANDARD if baseline[seed]["eligible"])
        >= MIN_PER_PANEL
        and sum(1 for seed in LOCALIZED if baseline[seed]["eligible"])
        >= MIN_PER_PANEL)
    validity["V5c_median"] = median >= MIN_MEDIAN
    recovered = recovery()
    validity["V6_v23_recovery"] = recovered["reproduced"]
    manifests = json.loads(MANIFESTS.read_text())

    def manifest_path(name):
        if name.startswith("recovery-"):
            return RECOVERY / name.removeprefix("recovery-") / "manifest.json"
        return CASES / name / "manifest.json"

    def manifest_ok(name, entry):
        manifest = json.loads(manifest_path(name).read_text())
        base = {"family": entry["family"], "seed": entry["seed"],
                "pairs": entry["pairs"]}
        same = all(manifest.get(key) == value
                   for key, value in base.items())
        if entry["umi_mixture_ladder"] is not None:
            same = same and (
                manifest.get("umi_mixture_ladder")
                == entry["umi_mixture_ladder"]
                and manifest.get("umi_mixture_stratum_molecules")
                == entry["umi_mixture_stratum_molecules"]
                and manifest.get("umi_independent_molecules")
                == entry["umi_independent_molecules"]
                and manifest.get("pairs")
                == (manifest.get("umi_independent_molecules") or 0)
                + entry["umi_mixture_stratum_molecules"]
                * sum(entry["umi_mixture_ladder"]))
        if entry["umi_ladder_region"] is not None:
            region = entry["umi_ladder_region"]
            labels = json.loads(
                (manifest_path(name).parent / "hidden-truth"
                 / "molecule-labels.json").read_text())["molecules"]
            amplified = (entry["umi_mixture_stratum_molecules"]
                         * len(entry["umi_mixture_ladder"]))
            same = same and manifest.get("umi_ladder_region") == region
            same = same and all(
                region[0] <= molecule["fragment_start"]
                and molecule["fragment_start"]
                + molecule["fragment_insert"] <= region[1]
                for molecule in labels[:amplified])
        else:
            same = same and manifest.get("umi_ladder_region") is None
        return same and manifest["sha256"] == entry["sha256"]

    validity["V7_case_manifests"] = all(
        manifest_path(name).is_file() and manifest_ok(name, entry)
        for name, entry in manifests.items())
    wiring = clamp_wiring(records)
    validity["V8_clamp_wiring"] = wiring["wire_ok"]
    rows = [row for seed in MIXTURE if baseline[seed]["eligible"]
            for row in components(seed, None if seed in STANDARD
                                  else LOCALIZED_REGIONS[seed])]
    validity["V9_ladder_free_integrity"] = all(
        row["ladder_support"] == 0 for row in rows if row["kind"] == "FREE")
    summary = aggregate(rows)
    verdict, flags = decide(validity, summary)
    result = {
        "predeclaration_sha256":
            "5cd583ed50f5f2afac8f4f1f5c98d2e9cf5215f5fa3a0ccdfa18076c0f80b002",
        "branch": "work/x0Ksvf-mixture-discriminate-v26-20261222",
        "validity": validity, "controls": control,
        "recovery_v23": recovered, "baseline": baseline,
        "median_T_off": median, "eligible_seeds": sorted(eligible),
        "ineligible_seeds": sorted(set(MIXTURE) - set(eligible)),
        "clamp_wiring": wiring, "summary": summary, "spans": rows,
        "span_seeds": sorted({row["seed"] for row in rows}),
        "verdict": verdict, "verdict_flags": flags}
    VERDICT.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({key: result[key] for key in
                      ("validity", "summary", "verdict", "verdict_flags")},
                     indent=2, sort_keys=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", required=True,
                        choices=("generate", "run", "seal", "score"))
    args = parser.parse_args()
    {"generate": phase_generate, "run": phase_run,
     "seal": phase_seal, "score": phase_score}[args.phase]()


if __name__ == "__main__":
    main()
