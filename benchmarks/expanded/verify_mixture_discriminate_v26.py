"""Independent readback of the sealed v26 evidence.

Written from the predeclaration text and does NOT import the v26 runner.
It re-reads the records, seal, cases and verdict, re-scores every FASTA with
the unchanged canonical scorer, re-derives the validity gates, the FREE/ZONE
span table and both binding decisions, and reports any disagreement.
"""
import hashlib
import itertools
import json
import statistics
from collections import Counter
from pathlib import Path

from .analyze_25131_v21 import map_to_truth, read_counts, read_fasta
from .molecule_discriminate_v22 import OVERLAP, classify, molecule_span, truth_of
from .pcr_jackpot_umi_molecule import score_output

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent
EVIDENCE = WORK / "evidence"
CASES = WORK / "cases"
RECOVERY = WORK / "recovery"
OUT = EVIDENCE / "out"
LOGS = EVIDENCE / "logs"
VERDICT = EVIDENCE / "verdict-v26.json"
PREDECLARATION = (ROOT / "benchmarks" / "expanded"
                  / "PREDECLARATION-mixture-discriminate-v26-20261222.md")
EXPECTED_PREDECLARATION = (
    "5cd583ed50f5f2afac8f4f1f5c98d2e9cf5215f5fa3a0ccdfa18076c0f80b002")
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
MOLECULES = 520
MIN_SPAN = 50
BOUNDARY = 0.15
ELIGIBLE_T = 0.3
MIN_ELIGIBLE = 20
MIN_PER_PANEL = 9
MIN_MEDIAN = 0.5


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def rc(sequence):
    return sequence.translate(str.maketrans("ACGT", "TGCA"))[::-1]


def canon(sequence):
    return min(sequence, rc(sequence))


def merge(intervals):
    result = []
    for start, end in sorted(intervals):
        if end <= start:
            continue
        if result and start <= result[-1][1]:
            result[-1] = (result[-1][0], max(result[-1][1], end))
        else:
            result.append((start, end))
    return result


def contig_intervals(path, truth):
    return merge([span for _, sequence in read_fasta(path)
                  if (span := map_to_truth(sequence, truth)) is not None])


def differential(left, right, minimum=MIN_SPAN):
    left, right = merge(left), merge(right)
    edges = sorted({p for interval in left + right for p in interval})
    spans = []
    for start, end in itertools.pairwise(edges):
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


def split(span, region):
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


def breakdown(case_dir, span):
    manifest = json.loads((case_dir / "manifest.json").read_text())
    labels = json.loads(
        (case_dir / "hidden-truth" / "molecule-labels.json").read_text())
    ladder = manifest.get("umi_mixture_ladder", [])
    per = manifest.get("umi_mixture_stratum_molecules", 0)
    counts = read_counts(case_dir)

    def copies(index):
        return ladder[index // per] if per and index < per * len(ladder) else 1

    start, end = span
    supporting = [m for m in labels["molecules"]
                  if max(0, min(m["fragment_start"] + m["fragment_insert"], end)
                         - max(m["fragment_start"], start)) >= OVERLAP]
    values = [(copies(m["molecule"]), counts.get(m["umi"], 0))
              for m in supporting]
    return {
        "ladder_support": sum(1 for c, _ in values if c > 1),
        "independent_support": sum(1 for c, _ in values if c == 1),
        "ladder_reads": sum(r for c, r in values if c > 1),
        "independent_reads": sum(r for c, r in values if c == 1),
        "copies_support": sum(c for c, _ in values),
        "pair_abundance": (sum(c for c, _ in values) / manifest["pairs"]
                           if manifest["pairs"] else 0.0),
        "abundance": len(supporting) / MOLECULES,
    }


def category(n, share, tiling, reaches, depth, ladder):
    if n <= 3 and ladder == 0:
        return "SPARSE"
    if n <= 3 or share >= 0.50:
        return "AMPLIFICATION"
    if (n >= 10 and share <= 0.10 and tiling >= 3 and reaches and depth >= 1):
        return "INDEPENDENT"
    return "INCONCLUSIVE"


def span_row(seed, kind, direction, start, end, target):
    measured = classify(target, [start, end])
    support = breakdown(target, [start, end])
    category_name = category(
        measured["molecules"], measured["max_molecule_share"],
        measured["greedy_tiling"], measured["tiling_reaches"],
        measured["min_molecule_depth"], support["ladder_support"])
    return {
        "seed": seed, "kind": kind, "direction": direction,
        "start": start, "end": end, "length": end - start,
        **measured, **support, "category": category_name,
        "amp_support": support["ladder_support"] >= 1,
        "sparse_label": category_name == "SPARSE",
        "amp_without_ladder": (category_name == "AMPLIFICATION"
                               and support["ladder_support"] == 0),
        "ind_with_ladder": (category_name == "INDEPENDENT"
                            and support["ladder_support"] >= 1),
        "boundary_hit": (category_name == "INDEPENDENT"
                         and support["abundance"] >= BOUNDARY),
    }


def summarize(spans):
    def block(subset):
        categories = Counter(row["category"] for row in subset)
        independent = [row for row in subset
                       if row["category"] == "INDEPENDENT"]
        return {
            "K": len(subset),
            "kI": categories["INDEPENDENT"],
            "kA": categories["AMPLIFICATION"],
            "kX": categories["INCONCLUSIVE"],
            "kSP": categories["SPARSE"],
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

    summary = block(spans)
    summary["free"] = block([row for row in spans if row["kind"] == "FREE"])
    summary["zone"] = block([row for row in spans if row["kind"] == "ZONE"])
    summary["standard"] = block([row for row in spans if row["kind"] == "ALL"])
    summary["A_max_free"] = summary["free"]["A_max"]
    summary["PA_max_free"] = summary["free"]["PA_max"]
    summary["kI_free"] = summary["free"]["kI"]
    summary["boundary_hits"] = [
        {"seed": row["seed"], "kind": row["kind"], "start": row["start"],
         "end": row["end"], "n": row["molecules"],
         "abundance": row["abundance"],
         "pair_abundance": row["pair_abundance"]}
        for row in spans if row["boundary_hit"]]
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


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


def expected_labels():
    labels = [f"{arm}-s{seed}" for seed in MIXTURE
              for arm in ("off", "molecule")]
    labels += [f"clamp-s{seed}" for seed in CLAMP_SEEDS]
    labels += ["off-clonal-25925", "off-independent-25926",
               "off-noumi", "molecule-noumi",
               "off-r-25900", "molecule-r-25900"]
    return labels


def recovery_check():
    target = RECOVERY / case_name("jackpot", RECOVERY_SEED)
    manifest = json.loads((target / "manifest.json").read_text())
    expected = {
        "reads/R1.fastq.gz":
            "b7b7717041ad464205fff153fb14b9edebbe7c89277abdef94b46181d45a2250",
        "reads/R2.fastq.gz":
            "2d950c5413f9e5b4622d8a86ad046e0ff86fe4273185414261dcbc59c162222d",
        "hidden-truth/haplotypes.fasta":
            "ccb0524c9b019bf23264121b4ad47003c28ed12a34f6eca383c0564160473679",
    }
    result = classify(target, list(RECOVERY_SPAN))
    return (
        all(manifest["sha256"].get(name) == value
            for name, value in expected.items())
        and result["molecules"] == 51 and result["total_reads"] == 3874
        and result["max_molecule_reads"] == 96
        and round(result["max_molecule_share"], 10) == 0.0247805885
        and result["greedy_tiling"] == 6 and result["tiling_reaches"]
        and result["min_molecule_depth"] == 1
        and result["category"] == "INDEPENDENT")


def main():
    problems = []
    checks = {}
    checks["predeclaration"] = digest(PREDECLARATION) == EXPECTED_PREDECLARATION
    if not checks["predeclaration"]:
        problems.append("predeclaration digest")
    records = {row["label"]: row for row in map(
        json.loads, (EVIDENCE / "runs.jsonl").read_text().splitlines())}
    labels = expected_labels()
    checks["records_complete"] = (
        len(records) == len(labels) and set(records) == set(labels)
        and all(row["record"]["rc"] == 0
                and row["record"]["sha256"] == digest(OUT / f"{label}.fasta")
                and (LOGS / f"{label}.log").is_file()
                for label, row in records.items()))
    if not checks["records_complete"]:
        problems.append("records")
    seal = {}
    for line in (EVIDENCE / "SEAL.sha256").read_text().splitlines():
        checksum, name = line.split("  ", 1)
        seal[name] = checksum
    checks["seal"] = seal == {path.name: digest(path)
                              for path in OUT.glob("*.fasta")}
    if not checks["seal"]:
        problems.append("seal")
    identity = dict(line.split() for line in
                    (EVIDENCE / "identity.txt").read_text().splitlines()
                    if len(line.split()) == 2)
    checks["binaries"] = all(
        identity.get(arm) == digest(EVIDENCE / "bin" / arm)
        for arm in ("off", "clamp", "molecule"))
    if not checks["binaries"]:
        problems.append("binaries")
    checks["determinism"] = all(
        records[f"{arm}-r-25900"]["record"]["sha256"]
        == records[f"{arm}-s25900"]["record"]["sha256"]
        for arm in ("off", "molecule"))
    checks["noumi"] = (records["off-noumi"]["record"]["sha256"]
                       == records["molecule-noumi"]["record"]["sha256"])
    controls = {}
    for pool, seed in (("clonal", CLONAL), ("independent", INDEPENDENT)):
        target = CASES / case_name(pool, seed)
        measured = classify(target, molecule_span(target))
        controls[pool] = category(
            measured["molecules"], measured["max_molecule_share"],
            measured["greedy_tiling"], measured["tiling_reaches"],
            measured["min_molecule_depth"], 1 if pool == "clonal" else 0)
    checks["controls"] = (controls["clonal"] == "AMPLIFICATION"
                          and controls["independent"] == "INDEPENDENT")
    baseline = {}
    for seed in MIXTURE:
        scored = score_output(CASES / case_name("mixture", seed),
                              OUT / f"off-s{seed}.fasta")
        baseline[seed] = {
            "T": scored["truth31_union_recovery"],
            "contigs": scored["contig_count"],
            "eligible": (scored["contig_count"] >= 1
                         and scored["truth31_union_recovery"] >= ELIGIBLE_T)}
    eligible = [seed for seed, row in baseline.items() if row["eligible"]]
    median = statistics.median(row["T"] for row in baseline.values())
    checks["V5a"] = len(eligible) >= MIN_ELIGIBLE
    checks["V5b"] = (sum(1 for seed in STANDARD if baseline[seed]["eligible"])
                     >= MIN_PER_PANEL
                     and sum(1 for seed in LOCALIZED
                             if baseline[seed]["eligible"])
                     >= MIN_PER_PANEL)
    checks["V5c"] = median >= MIN_MEDIAN
    checks["recovery"] = recovery_check()
    manifests = json.loads((EVIDENCE / "cases-manifests.json").read_text())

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
                manifest.get("umi_mixture_ladder")
                == entry["umi_mixture_ladder"]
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

    checks["manifests"] = all(
        manifest_path(name).is_file() and manifest_ok(name, entry)
        for name, entry in manifests.items())
    wiring = all(not (Counter(canon(seq) for _, seq in read_fasta(
        OUT / f"clamp-s{seed}.fasta"))
        - Counter(canon(seq) for _, seq in read_fasta(
            OUT / f"molecule-s{seed}.fasta"))) for seed in CLAMP_SEEDS)
    checks["clamp_wiring"] = wiring
    spans = []
    for seed in MIXTURE:
        if seed not in eligible:
            continue
        target = CASES / case_name("mixture", seed)
        truth = truth_of(target)
        left = contig_intervals(OUT / f"off-s{seed}.fasta", truth)
        right = contig_intervals(OUT / f"molecule-s{seed}.fasta", truth)
        region = None if seed in STANDARD else LOCALIZED_REGIONS[seed]
        for raw in differential(left, right):
            for kind, start, end, direction in split(raw, region):
                spans.append(span_row(seed, kind, direction, start, end,
                                      target))
    checks["ladder_free_integrity"] = all(
        row["ladder_support"] == 0 for row in spans if row["kind"] == "FREE")
    summary = summarize(spans)
    validity = {"V0_binaries": checks["binaries"],
                "V1_records": checks["records_complete"],
                "V2_determinism": checks["determinism"],
                "V3_noumi_identity": checks["noumi"],
                "V4_controls": checks["controls"],
                "V5a_eligible_count": checks["V5a"],
                "V5b_stratified": checks["V5b"],
                "V5c_median": checks["V5c"],
                "V6_v23_recovery": checks["recovery"],
                "V7_case_manifests": checks["manifests"],
                "V8_clamp_wiring": checks["clamp_wiring"],
                "V9_ladder_free_integrity": checks["ladder_free_integrity"]}
    verdict, flags = decide(validity, summary)
    recorded = json.loads(VERDICT.read_text())
    agrees = (recorded["summary"] == summary
              and recorded["verdict"] == verdict
              and recorded["verdict_flags"] == flags
              and recorded["validity"] == validity
              and len(recorded["spans"]) == len(spans))
    if not agrees:
        problems.append("verdict disagreement")
    result = {"predeclaration_sha256": EXPECTED_PREDECLARATION,
              "checks": checks, "validity": validity,
              "summary": summary, "verdict": verdict,
              "verdict_flags": flags,
              "median_T_off": median,
              "eligible_seeds": sorted(eligible),
              "ineligible_seeds": sorted(set(MIXTURE) - set(eligible)),
              "controls": controls, "problems": problems,
              "decision_agrees": agrees}
    (EVIDENCE / "verify-v26.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
