"""Independent readback of the sealed v25 evidence.

Written from the predeclaration text and does NOT import the v25 runner.
It re-reads the records, seal, cases and verdict, re-scores every FASTA with
the unchanged canonical scorer, re-derives the validity gates, the span
table and the binding decision, and reports any disagreement.
"""
import hashlib
import itertools
import json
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
VERDICT = EVIDENCE / "verdict-v25.json"
PREDECLARATION = (ROOT / "benchmarks" / "expanded"
                  / "PREDECLARATION-mixture-discriminate-v25-20261222.md")
EXPECTED_PREDECLARATION = (
    "64707483c2ae41312bc1b8b4a9ffe649c30eb3f97950c5fdee7cff979e4a9e8f")
MIXTURE = tuple(range(25800, 25824))
CLONAL, INDEPENDENT, NOUMI = 25824, 25825, 25826
CLAMP_SEEDS = MIXTURE[:6]
RECOVERY_SEED = 25146
RECOVERY_SPAN = (5, 1268)
MOLECULES = 520
K_MIN = 5
BOUNDARY = 0.15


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


def differential(left, right, minimum=50):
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


def summarize(spans):
    categories = Counter(span["category"] for span in spans)
    independent = [span for span in spans if span["category"] == "INDEPENDENT"]
    return {
        "K": len(spans),
        "kI": categories["INDEPENDENT"],
        "kA": categories["AMPLIFICATION"],
        "kX": categories["INCONCLUSIVE"],
        "A_max": max((span["abundance"] for span in independent), default=0.0),
        "PA_max": max((span["pair_abundance"] for span in independent),
                      default=0.0),
        "kS": sum(1 for span in spans if span["sparse_amp_label"]),
        "kIL": sum(1 for span in spans if span["ind_with_ladder"]),
        "kL": sum(1 for span in spans if span["ladder_support"] >= 1),
        "kPureI": sum(1 for span in spans if span["ladder_support"] == 0),
        "k_off_only": sum(1 for span in spans
                          if span["direction"] == "OFF-ONLY"),
        "k_molecule_only": sum(1 for span in spans
                               if span["direction"] == "MOLECULE-ONLY"),
    }


def decide(validity, summary):
    if not all(validity.values()):
        return "INVALID", ["INVALID"]
    flags = []
    if summary["kS"] >= 1:
        flags.append("SPARSE-AMPLIFICATION-LABEL")
    if summary["A_max"] >= BOUNDARY:
        flags.append("BOUNDARY-CHALLENGED")
    if summary["K"] < K_MIN:
        flags.append("LOW-K")
    if (summary["K"] >= K_MIN and 5 * summary["kA"] >= summary["K"]
            and summary["kS"] == 0):
        flags.append("AMPLIFICATION-CONFIRMED")
    if (summary["K"] >= K_MIN and summary["kA"] == 0
            and 5 * summary["kI"] >= 4 * summary["K"]):
        flags.append("INDEPENDENT-CONFIRMED")
    return (flags[0] if flags else "MIXED"), flags


def expected_labels():
    labels = [f"{arm}-s{seed}" for seed in MIXTURE
              for arm in ("off", "molecule")]
    labels += [f"clamp-s{seed}" for seed in CLAMP_SEEDS]
    labels += ["off-clonal-25824", "off-independent-25825",
               "off-noumi", "molecule-noumi",
               "off-r-25800", "molecule-r-25800"]
    return labels


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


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
    reproduced = (
        all(manifest["sha256"].get(name) == value
            for name, value in expected.items())
        and result["molecules"] == 51 and result["total_reads"] == 3874
        and result["max_molecule_reads"] == 96
        and round(result["max_molecule_share"], 10) == 0.0247805885
        and result["greedy_tiling"] == 6 and result["tiling_reaches"]
        and result["min_molecule_depth"] == 1
        and result["category"] == "INDEPENDENT")
    return reproduced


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
        records[f"{arm}-r-25800"]["record"]["sha256"]
        == records[f"{arm}-s25800"]["record"]["sha256"]
        for arm in ("off", "molecule"))
    checks["noumi"] = (records["off-noumi"]["record"]["sha256"]
                       == records["molecule-noumi"]["record"]["sha256"])
    controls = {}
    for pool, seed in (("clonal", CLONAL), ("independent", INDEPENDENT)):
        target = CASES / case_name(pool, seed)
        controls[pool] = classify(target, molecule_span(target))["category"]
    checks["controls"] = (controls["clonal"] == "AMPLIFICATION"
                          and controls["independent"] == "INDEPENDENT")
    scores = {seed: score_output(CASES / case_name("mixture", seed),
                                 OUT / f"off-s{seed}.fasta")
              ["truth31_union_recovery"] for seed in MIXTURE}
    checks["baseline"] = all(value >= 0.3 for value in scores.values())
    checks["recovery"] = recovery_check()
    manifests = json.loads((EVIDENCE / "cases-manifests.json").read_text())
    checks["manifests"] = all(
        json.loads(((RECOVERY / name.removeprefix("recovery-")
                     if name.startswith("recovery-") else CASES / name)
                    / "manifest.json").read_text())["sha256"] == entry["sha256"]
        for name, entry in manifests.items())
    wiring = all(not (Counter(canon(seq) for _, seq in read_fasta(
        OUT / f"clamp-s{seed}.fasta"))
        - Counter(canon(seq) for _, seq in read_fasta(
            OUT / f"molecule-s{seed}.fasta"))) for seed in CLAMP_SEEDS)
    checks["clamp_wiring"] = wiring
    spans = []
    for seed in MIXTURE:
        target = CASES / case_name("mixture", seed)
        truth = truth_of(target)
        left = contig_intervals(OUT / f"off-s{seed}.fasta", truth)
        right = contig_intervals(OUT / f"molecule-s{seed}.fasta", truth)
        for start, end, direction in differential(left, right):
            row = {"seed": seed, "direction": direction, "start": start,
                   "end": end, "length": end - start,
                   **classify(target, [start, end]),
                   **breakdown(target, [start, end])}
            row["sparse_amp_label"] = (row["category"] == "AMPLIFICATION"
                                       and row["ladder_support"] == 0)
            row["ind_with_ladder"] = (row["category"] == "INDEPENDENT"
                                      and row["ladder_support"] >= 1)
            spans.append(row)
    summary = summarize(spans)
    validity = {"V0_binaries": checks["binaries"],
                "V1_records": checks["records_complete"],
                "V2_determinism": checks["determinism"],
                "V3_noumi_identity": checks["noumi"],
                "V4_controls": checks["controls"],
                "V5_baseline": checks["baseline"],
                "V6_v23_recovery": checks["recovery"],
                "V7_case_manifests": checks["manifests"],
                "V8_clamp_wiring": checks["clamp_wiring"]}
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
              "min_baseline_T_off": min(scores.values()),
              "controls": controls, "problems": problems,
              "decision_agrees": agrees}
    (EVIDENCE / "verify-v25.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
