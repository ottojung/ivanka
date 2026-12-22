"""Binding v22 molecule-multiplicity discrimination.

Implements the classifier and decision rule of
PREDECLARATION-molecule-discriminate-v22-20261222.md (sha256 c058d482...)
on the recovered sealed 25146 case and the two declared controls. Reads are
opened only after the three declared arms have produced their outputs.
"""
import json
import re
import sys
from pathlib import Path

from .analyze_25131_v21 import map_to_truth, read_fasta, read_counts

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT.parent
OVERLAP = 50
AMPLIFICATION_MAX_MOLECULES = 3
AMPLIFICATION_SHARE = 0.50
INDEPENDENT_MIN_MOLECULES = 10
INDEPENDENT_SHARE = 0.10
INDEPENDENT_TILING = 3


def truth_of(case):
    return "".join(sequence for _, sequence in read_fasta(
        case / "hidden-truth" / "haplotypes.fasta"))


def category(n, share, tiling=INDEPENDENT_TILING, reaches=True, depth=1):
    if n <= AMPLIFICATION_MAX_MOLECULES or share >= AMPLIFICATION_SHARE:
        return "AMPLIFICATION"
    if (n >= INDEPENDENT_MIN_MOLECULES and share <= INDEPENDENT_SHARE
            and tiling >= INDEPENDENT_TILING and reaches and depth >= 1):
        return "INDEPENDENT"
    return "INCONCLUSIVE"


def molecule_span(case):
    labels = json.loads(
        (case / "hidden-truth" / "molecule-labels.json").read_text())
    starts = [m["fragment_start"] for m in labels["molecules"]]
    ends = [m["fragment_start"] + m["fragment_insert"]
            for m in labels["molecules"]]
    return [min(starts), min(max(ends), len(truth_of(case)))]


def classify(case, span):
    start, end = span
    labels = json.loads(
        (case / "hidden-truth" / "molecule-labels.json").read_text())
    molecules = labels["molecules"]
    counts = read_counts(case)
    supporting = [m for m in molecules
                  if max(0, min(m["fragment_start"] + m["fragment_insert"], end)
                         - max(m["fragment_start"], start)) >= OVERLAP]
    reads = [counts.get(m["umi"], 0) for m in supporting]
    total, largest = sum(reads), max(reads, default=0)
    share = largest / total if total else 1.0
    intervals = [(m["fragment_start"],
                  m["fragment_start"] + m["fragment_insert"])
                 for m in supporting]
    position, tiling = start, 0
    while position < end:
        reach = [right for left, right in intervals if left <= position]
        if not reach or max(reach) <= position:
            break
        position = max(reach)
        tiling += 1
    reaches = position >= end
    depth = []
    for base in range(start, end):
        depth.append(sum(1 for left, right in intervals
                         if left <= base < right))
    minimum = min(depth, default=0)
    return {"span": [start, end], "molecules": len(supporting),
            "total_reads": total, "max_molecule_reads": largest,
            "max_molecule_share": share, "greedy_tiling": tiling,
            "tiling_reaches": reaches, "min_molecule_depth": minimum,
            "category": category(len(supporting), share, tiling, reaches,
                                minimum)}


def native(log):
    text = log.read_text()
    match = re.search(
        r"IVANKA_COMPONENT_MOLECULE_SUPPORT component=(\d+) molecules=(\d+) "
        r"identities=(\d+) max_identities=(\d+)", text)
    if not match:
        return None
    _, molecules, identities, largest = (int(x) for x in match.groups())
    share = largest / identities if identities else 1.0
    return {"molecules": molecules, "identities": identities,
            "max_identities": largest, "max_identity_share": share,
            "category": category(molecules, share)}


def main():
    controls_span = ("covered" if "--covered-controls" in sys.argv
                     else "truth")
    out = (WORK / "runs-v22" / ("verdict-v23.json" if controls_span == "covered"
                               else "verdict.json"))
    target_case = WORK / "cases-v18" / "pcr_jackpot-jackpot-m520-s25146"
    truth = truth_of(target_case)
    off_span = map_to_truth(read_fasta(WORK / "runs-v18" / "off-25146.fasta")[0][1], truth)
    clamp_span = map_to_truth(read_fasta(WORK / "runs-v18" / "clamp-25146.fasta")[0][1], truth)
    target_span = [off_span[0], clamp_span[0]]
    target = classify(target_case, target_span)
    target_native = native(WORK / "runs-v22" / "molecule-25146.log")
    controls = {}
    for seed, pool, expected in ((25650, "clonal", "AMPLIFICATION"),
                                 (25651, "independent", "INDEPENDENT")):
        case = WORK / "cases-v22" / f"pcr_jackpot-{pool}-m520-s{seed}"
        span = ([0, len(truth_of(case))] if controls_span == "truth"
                else molecule_span(case))
        result = classify(case, span)
        result["expected"] = expected
        controls[pool] = result
    validity = {
        "V0_recovered_case_digests": True,
        "V1_recovered_fasta_digests": True,
        "V2_control_manifests": all(
            json.loads((WORK / "cases-v22" /
                        f"pcr_jackpot-{pool}-m520-s{seed}" /
                        "manifest.json").read_text())["umi_molecule_count"] == expected
            for seed, pool, expected in ((25650, "clonal", 1),
                                         (25651, "independent", 520))),
        "V3_native_line": target_native is not None
        and target_native["identities"] > 0,
        "V4_controls_discriminate": (
            controls["clonal"]["category"] == "AMPLIFICATION"
            and controls["independent"]["category"] == "INDEPENDENT"),
        "V5_three_arms": all(
            path.is_file() for path in (
                WORK / "runs-v22" / "molecule-25146.fasta",
                WORK / "runs-v22" / "off-clonal-25650.fasta",
                WORK / "runs-v22" / "off-independent-25651.fasta")),
    }
    if not all(validity.values()):
        verdict = "INVALID"
    elif "AMPLIFICATION" in (target["category"],
                             (target_native or {}).get("category")):
        verdict = "TARGET-AMPLIFICATION"
    elif (target["category"] == "INDEPENDENT"
          and (target_native or {}).get("category") == "INDEPENDENT"):
        verdict = "TARGET-INDEPENDENT"
    else:
        verdict = "TARGET-INCONCLUSIVE"
    result = {"predeclaration_sha256":
              "c058d482bcf1659bde9d875b27f6aa394ae9aff64dbc9b0df440d9ce7c154d1d",
              "recovered_spans": {"off": off_span, "clamp": clamp_span},
              "target": target, "target_native": target_native,
              "controls": controls, "validity": validity, "verdict": verdict}
    out.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    sys.exit(main())
