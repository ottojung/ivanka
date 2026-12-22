"""Independent readback of the sealed v27 evidence.

Written from the predeclaration text and does NOT import the v27 runner.
It re-reads the records, seal, cases and verdict, re-scores the baseline
with the unchanged canonical scorer, re-derives the validity gates, the
FREE/ZONE span table, the Z probes and the binding decision, and reports
any disagreement.
"""
import hashlib
import itertools
import json
import statistics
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
RUNS = EVIDENCE / "runs.jsonl"
IDENTITY = EVIDENCE / "identity.txt"
MANIFESTS = EVIDENCE / "cases-manifests.json"
SEAL = EVIDENCE / "SEAL.sha256"
VERDICT = EVIDENCE / "verdict-v27.json"
PREDECLARATION = (ROOT / "benchmarks" / "expanded"
                  / "PREDECLARATION-boundary-semantics-v27-20261222.md")
EXPECTED_PREDECLARATION = (
    "22bbbd013ff6ec92c83b265adafa38491956440c7e69eed15db16dd45a32e734")
SEEDS = tuple(range(26007, 26019))
REGIONS = {
    **{seed: (0, 1500) for seed in range(26007, 26013)},
    **{seed: (4000, 5500) for seed in range(26013, 26019)},
}
CLONAL, INDEPENDENT, NOUMI = 26019, 26020, 26021
RECOVERY_SEED = 25146
RECOVERY_SPAN = (5, 1268)
MOLECULES = 520
MIN_SPAN = 50
BOUNDARY = 0.15
ELIGIBLE_T = 0.3
MIN_ELIGIBLE = 9
MIN_MEDIAN = 0.5
MIN_F_PROBES = 3
LADDER_MOLECULES = 39
LADDER_COPIES = 11960
EXPECTED_BINARIES = {
    "off": "0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1",
    "molecule": "40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b",
}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def case_name(pool, seed):
    return f"pcr_jackpot-{pool}-m{MOLECULES}-s{seed:03d}"


def case(pool, seed):
    return CASES / case_name(pool, seed)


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
        "copies_support": sum(c for c, _ in values),
        "pair_abundance": (sum(c for c, _ in values) / manifest["pairs"]
                           if manifest["pairs"] else 0.0),
        "abundance": len(supporting) / MOLECULES,
    }


def category(measured, support):
    n = measured["molecules"]
    share = measured["max_molecule_share"]
    if n <= 3 and support["ladder_support"] == 0:
        return "SPARSE"
    if n <= 3 or share >= 0.50:
        return "AMPLIFICATION"
    if (n >= 10 and share <= 0.10 and measured["greedy_tiling"] >= 3
            and measured["tiling_reaches"]
            and measured["min_molecule_depth"] >= 1):
        return "INDEPENDENT"
    return "INCONCLUSIVE"


def row(seed, kind, direction, start, end, target):
    measured = classify(target, [start, end])
    support = breakdown(target, [start, end])
    return {"seed": seed, "kind": kind, "direction": direction,
            "start": start, "end": end, **measured, **support,
            "category": category(measured, support)}


def main():
    problems = []
    verdict = json.loads(VERDICT.read_text())
    if digest(PREDECLARATION) != EXPECTED_PREDECLARATION:
        problems.append("predeclaration digest")
    records = {r["label"]: r for r in map(json.loads,
                                         RUNS.read_text().splitlines())}
    specs = [f"{arm}-s{seed}" for seed in SEEDS for arm in ("off", "molecule")]
    specs += [f"off-clonal-{CLONAL}", f"off-independent-{INDEPENDENT}",
              "off-noumi", "molecule-noumi", f"off-r-{SEEDS[0]}",
              f"molecule-r-{SEEDS[0]}"]
    if sorted(records) != sorted(specs) or len(records) != len(specs):
        problems.append("declared record set")
    for label, entry in records.items():
        record = entry["record"]
        if record["rc"] != 0:
            problems.append(f"rc {label}")
        if record["sha256"] != digest(OUT / f"{label}.fasta"):
            problems.append(f"output digest {label}")
        if not (LOGS / f"{label}.log").is_file():
            problems.append(f"log {label}")
    for line in SEAL.read_text().splitlines():
        checksum, name = line.split("  ", 1)
        if digest(OUT / name) != checksum:
            problems.append(f"seal {name}")
    identity = dict(line.split() for line in IDENTITY.read_text().splitlines()
                    if len(line.split()) == 2)
    for arm, expected in EXPECTED_BINARIES.items():
        if (identity.get(arm) != expected
                or digest(EVIDENCE / "bin" / arm) != expected):
            problems.append(f"binary {arm}")
    for arm in ("off", "molecule"):
        if (records[f"{arm}-r-{SEEDS[0]}"]["record"]["sha256"]
                != records[f"{arm}-s{SEEDS[0]}"]["record"]["sha256"]):
            problems.append(f"determinism {arm}")
    if (records["off-noumi"]["record"]["sha256"]
            != records["molecule-noumi"]["record"]["sha256"]):
        problems.append("no-umi identity")
    controls = {}
    for pool, seed, expected in (("clonal", CLONAL, "AMPLIFICATION"),
                                 ("independent", INDEPENDENT, "INDEPENDENT")):
        target = case(pool, seed)
        measured = classify(target, molecule_span(target))
        support = {"ladder_support": LADDER_MOLECULES if pool == "clonal"
                   else 0}
        controls[pool] = category(measured, support)
        if controls[pool] != expected:
            problems.append(f"control {pool}")
    baseline = {}
    for seed in SEEDS:
        scored = score_output(case("mixture", seed), OUT / f"off-s{seed}.fasta")
        baseline[seed] = {
            "T": scored["truth31_union_recovery"],
            "contigs": scored["contig_count"],
            "eligible": (scored["contig_count"] >= 1
                         and scored["truth31_union_recovery"] >= ELIGIBLE_T)}
    eligible = [seed for seed in SEEDS if baseline[seed]["eligible"]]
    median = statistics.median(row["T"] for row in baseline.values())
    if len(eligible) < MIN_ELIGIBLE:
        problems.append("V5a")
    if median < MIN_MEDIAN:
        problems.append("V5b")
    recovery = RECOVERY / case_name("jackpot", RECOVERY_SEED)
    manifest = json.loads((recovery / "manifest.json").read_text())
    recovered = classify(recovery, list(RECOVERY_SPAN))
    if not (manifest["sha256"].get("reads/R1.fastq.gz")
            == "b7b7717041ad464205fff153fb14b9edebbe7c89277abdef94b46181d45a2250"
            and manifest["sha256"].get("reads/R2.fastq.gz")
            == "2d950c5413f9e5b4622d8a86ad046e0ff86fe4273185414261dcbc59c162222d"
            and recovered["molecules"] == 51
            and recovered["total_reads"] == 3874
            and recovered["greedy_tiling"] == 6
            and recovered["tiling_reaches"]
            and round(recovered["max_molecule_share"], 10) == 0.0247805885):
        problems.append("V6 v23 recovery")
    manifests = json.loads(MANIFESTS.read_text())
    for name, entry in manifests.items():
        target = (RECOVERY / name.removeprefix("recovery-")
                  if name.startswith("recovery-") else CASES / name)
        case_manifest = json.loads((target / "manifest.json").read_text())
        if not (case_manifest.get("family") == entry["family"]
                and case_manifest.get("seed") == entry["seed"]
                and case_manifest.get("pairs") == entry["pairs"]
                and case_manifest.get("sha256") == entry["sha256"]):
            problems.append(f"manifest {name}")
        for file, checksum in case_manifest["sha256"].items():
            if digest(target / file) != checksum:
                problems.append(f"case digest {name}/{file}")
        region = entry["umi_ladder_region"]
        if region is not None:
            labels = json.loads((target / "hidden-truth"
                                 / "molecule-labels.json").read_text())
            if not all(region[0] <= m["fragment_start"]
                       and m["fragment_start"] + m["fragment_insert"] <= region[1]
                       for m in labels["molecules"][:LADDER_MOLECULES]):
                problems.append(f"region containment {name}")
    spans = []
    for seed in eligible:
        target = case("mixture", seed)
        truth = truth_of(target)
        off = contig_intervals(OUT / f"off-s{seed}.fasta", truth)
        molecule = contig_intervals(OUT / f"molecule-s{seed}.fasta", truth)
        for span in differential(off, molecule):
            for kind, start, end, direction in split(span, REGIONS[seed]):
                spans.append(row(seed, kind, direction, start, end, target))
    probes = [row(seed, "ZONE-PROBE", "DECLARED", *REGIONS[seed],
                  case("mixture", seed)) for seed in eligible]
    free = [entry for entry in spans if entry["kind"] == "FREE"]
    f_rows = [entry for entry in free if entry["category"] == "INDEPENDENT"]
    if any(entry["ladder_support"] != 0 for entry in free):
        problems.append("V8")
    if any(entry["ladder_support"] != LADDER_MOLECULES
           or entry["copies_support"] < LADDER_COPIES for entry in probes):
        problems.append("V9")

    def fractions(rows):
        return (sum(1 for r in rows if r["abundance"] >= BOUNDARY) / len(rows),
                sum(1 for r in rows if r["pair_abundance"] >= BOUNDARY)
                / len(rows))

    if len(f_rows) >= MIN_F_PROBES:
        fA, fP = fractions(f_rows)
        zA, zP = fractions(probes)
        scores = {"fA": fA, "fP": fP, "zA": zA, "zP": zP,
                  "sepA": fA - zA, "sepP": fP - zP}
        if scores["sepA"] >= 0.5 and scores["sepP"] <= 0.0:
            decision = "MOLECULE-SEMANTICS"
        elif scores["sepP"] >= 0.5 and scores["sepA"] <= 0.0:
            decision = "PAIR-SEMANTICS"
        elif scores["sepA"] >= 0.5 and scores["sepP"] >= 0.5:
            decision = "BOTH-SEPARATE"
        elif scores["sepA"] <= 0.0 and scores["sepP"] <= 0.0:
            decision = "NEITHER-SEPARATES"
        else:
            decision = "MIXED"
    else:
        decision, scores = "INCONCLUSIVE-NO-INDEPENDENT", {}
    recorded = {key: verdict["scores"].get(key) for key in scores}
    for key, value in scores.items():
        if recorded.get(key) is None or abs(recorded[key] - value) > 1e-12:
            problems.append(f"score {key}")
    if verdict["verdict"] != decision:
        problems.append("decision")
    if verdict["K_F"] != len(f_rows) or verdict["K_Z"] != len(probes):
        problems.append("probe counts")
    result = {
        "problems": problems,
        "decision": decision,
        "decision_agrees": not problems,
        "scores": scores,
        "K_free": len(free), "K_F": len(f_rows), "K_Z": len(probes),
        "eligible_seeds": eligible, "median_T_off": median,
        "controls": controls,
        "verdict": verdict["verdict"],
    }
    Path(EVIDENCE / "verify-v27.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
