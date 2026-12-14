"""Post hoc analysis of the coordinate-sum amplification panel.

Reads only sealed arm records, logs and the derived case manifests.  Every
EXTALL record names the (molecule, coordinate, copies) groups of one extension
decision.  Dense molecule ids are reproduced from the transformed FASTQ in
first-appearance order and joined to the generator's original-fragment labels,
so each counterfactual admission is classified as amplification (same origin)
or independent evidence (cross origin).
"""
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
EVIDENCE = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka"))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka" / "benchmarks"))

from harness import LOGS, OUT, dense_molecule_umis, read_fastq, umi_of  # noqa: E402
from run_coordinate_sum import panel  # noqa: E402

RECORD = re.compile(
    r"^EXTALL accepted=(?P<accepted>true|false) cap=(?P<cap>\d+) "
    r"entries=(?P<entries>\d+) molecules=(?P<molecules>\d+) "
    r"coordinates=(?P<coordinates>\d+) maxcopies=(?P<maxcopies>\d+) "
    r"over=(?P<over>\d+) groups=(?P<groups>.*)$")
COPY_CAP = 64
CLONAL = ("clonal-exact", "clonal-error10")
INDEPENDENT = ("independent-exact", "independent-error10")
EXACT_JACKPOT = ("jackpot-dense-exact", "jackpot-low1200-exact",
                 "jackpot-low600-exact")
LOWCOPY_ERROR = ("jackpot-low600-error10", "jackpot-low1200-error10")
UMI_COLLISION = ("umi-collision-exact", "umi-collision-error10")
DENSE = ("jackpot-dense-exact", "jackpot-dense-error10")
TRUTH_MEAN = ("jackpot-dense-exact", "jackpot-dense-error10",
              "jackpot-low1200-error10", "jackpot-low600-error10")


def parse_log(path):
    records = []
    for line in Path(path).read_text().splitlines():
        match = RECORD.match(line)
        if not match:
            continue
        groups = []
        for item in match.group("groups").split(","):
            if item:
                molecule, at, copies = item.split(":")
                groups.append((int(molecule), int(at), int(copies)))
        records.append({"accepted": match.group("accepted") == "true",
                        "groups": groups})
    return records


def origins_for_variant(variant):
    case = next(case for name, case, _t, _s in panel() if name == variant)
    labels = json.loads(
        (case / "hidden-truth" / "molecule-labels.json").read_text())
    pair_origins = [row["molecule"] for row in labels["pairs"]]
    records = read_fastq(case / "reads" / "R1.fastq.gz")
    umis = [umi_of(row[0]) for row in records]
    umi_origins = {}
    for origin, umi in zip(pair_origins, umis):
        umi_origins.setdefault(umi, set()).add(origin)
    dense = dense_molecule_umis(records)
    return {index: umi_origins[umi] for index, umi in enumerate(dense)}


def coordinate_sums(groups):
    sums = {}
    for _molecule, at, copies in groups:
        sums[at] = sums.get(at, 0) + copies
    return sums


def coordsum_accepts(groups):
    return sum(1 for copies in coordinate_sums(groups).values()
               if copies <= COPY_CAP) >= 2


def classify(left, right, counter):
    if not left or not right:
        counter["ambiguous"] += 1
    elif left & right:
        counter["same"] += 1
    else:
        counter["cross"] += 1


def new_pairs(groups, id_origins):
    counter = {"same": 0, "cross": 0, "ambiguous": 0}
    sums = coordinate_sums(groups)
    eligible = sorted(at for at, copies in sums.items() if copies <= COPY_CAP)
    coordinate_origins = {at: set() for at in eligible}
    for molecule, at, _copies in groups:
        if at in coordinate_origins:
            coordinate_origins[at] |= id_origins.get(molecule, set())
    for index, left in enumerate(eligible):
        for right in eligible[index + 1:]:
            classify(coordinate_origins[left], coordinate_origins[right], counter)
    return counter


def rejection(groups, id_origins):
    """Reason for a current rejection plus origin pairs at one shared coordinate."""
    eligible = [group for group in groups if group[2] <= COPY_CAP]
    if not eligible:
        return "cap", empty()
    coordinates = {at for _m, at, _c in eligible}
    molecules = {molecule for molecule, _at, _c in eligible}
    if len(molecules) < 2:
        return "single-molecule", empty()
    if len(coordinates) >= 2:
        return "single-coordinate", empty()
    counter = empty()
    for index, (molecule, _at, _c) in enumerate(eligible):
        for other, _there, _count in eligible[index + 1:]:
            if molecule != other:
                classify(id_origins.get(molecule, set()),
                         id_origins.get(other, set()), counter)
    return "single-coordinate", counter


def current_pairs(groups, id_origins):
    counter = {"same": 0, "cross": 0, "ambiguous": 0}
    eligible = [group for group in groups if group[2] <= COPY_CAP]
    for index, (molecule, at, _copies) in enumerate(eligible):
        for other, there, _count in eligible[index + 1:]:
            if molecule != other and at != there:
                classify(id_origins.get(molecule, set()),
                         id_origins.get(other, set()), counter)
    return counter


def add(total, part):
    for key in ("same", "cross", "ambiguous"):
        total[key] = total.get(key, 0) + part[key]


def empty():
    return {"same": 0, "cross": 0, "ambiguous": 0}


def fraction(counter):
    classified = counter["same"] + counter["cross"]
    return counter["same"] / classified if classified else None


def summarize():
    rows = {}
    for variant, _case, _transform, _source in panel():
        if variant == "no-umi-raw":
            continue
        id_origins = origins_for_variant(variant)
        log = LOGS / "trace-all" / f"{variant}.log"
        row = {"records": 0, "accepted": 0, "rejected": 0,
               "new_records": 0, "lost_records": 0,
               "new": empty(), "lost": empty(), "current": empty(),
               "rejected_reasons": {"cap": 0, "single-molecule": 0,
                                    "single-coordinate": 0},
               "single_coordinate": empty()}
        for record in parse_log(log):
            row["records"] += 1
            row["accepted" if record["accepted"] else "rejected"] += 1
            counterfactual = coordsum_accepts(record["groups"])
            if not record["accepted"]:
                reason, pairs = rejection(record["groups"], id_origins)
                row["rejected_reasons"][reason] += 1
                add(row["single_coordinate"], pairs)
            if not record["accepted"] and counterfactual:
                row["new_records"] += 1
                add(row["new"], new_pairs(record["groups"], id_origins))
            if record["accepted"] and not counterfactual:
                row["lost_records"] += 1
                add(row["lost"], current_pairs(record["groups"], id_origins))
            if record["accepted"]:
                add(row["current"], current_pairs(record["groups"], id_origins))
        rows[variant] = row
    return rows


def aggregate(rows, names):
    total = {"new": empty(), "lost": empty(), "current": empty()}
    for name in names:
        for key in total:
            add(total[key], rows[name][key])
    return {"variants": list(names), **total,
            "new_fraction": fraction(total["new"]),
            "lost_fraction": fraction(total["lost"])}


def truth():
    summary = json.loads((OUT / "summary.json").read_text())
    rows = {}
    for variant, _case, _t, _s in panel():
        rows[variant] = {arm: summary[f"{arm}/{variant}"]["truth31_union_recovery"]
                         for arm in ("off", "current", "coordsum")}
    return rows


def verdict(rows, controls, truth_rows):
    independent = controls["independent"]
    exact = controls["exact_jackpot"]
    umi = controls["umi_collision"]
    low = controls["lowcopy_error10"]
    clonal = controls["clonal"]
    checks = {}
    checks["G2_independent"] = (independent["new"]["same"] == 0
                                and independent["new"]["ambiguous"] == 0)
    exact_fraction = fraction(exact["new"])
    checks["G2_exact_jackpot"] = (exact_fraction is None
                                  or exact_fraction <= 0.10)
    checks["G2_umi_collision"] = (
        sum(umi["new"].values()) >= 1
        and all(truth_rows[name]["coordsum"] >= truth_rows[name]["current"]
                for name in UMI_COLLISION))
    checks["G2_clonal"] = clonal["empty"]
    checks["G3_power"] = (low["new"]["same"] + low["new"]["cross"]
                          + low["new"]["ambiguous"]) >= 20
    checks["G4_specificity"] = (fraction(low["new"]) is not None
                                and fraction(low["new"]) <= 0.25)
    current_pairs = controls["independent"]["current"]
    total_current = sum(current_pairs.values())
    total_lost = sum(controls["independent"]["lost"].values())
    checks["G5_independent_retention"] = (
        total_lost <= max(1, 0.10 * total_current))
    lost_fraction = fraction(controls["lowcopy_error10"]["lost"])
    checks["G5_loss_is_amplification"] = (lost_fraction is not None
                                          and lost_fraction >= 0.75)
    deltas = {variant: truth_rows[variant]["coordsum"]
              - truth_rows[variant]["current"] for variant in truth_rows}
    checks["G6_no_variant_regression"] = min(deltas.values()) >= -0.01
    mean_delta = sum(deltas[name] for name in TRUTH_MEAN) / len(TRUTH_MEAN)
    checks["G6_mean"] = mean_delta >= -0.002
    dense_off = [truth_rows[name]["off"] for name in DENSE]
    dense_coordsum = [truth_rows[name]["coordsum"] for name in DENSE]
    checks["G6_dense_not_below_off"] = (
        sum(dense_coordsum) / len(dense_coordsum)
        >= sum(dense_off) / len(dense_off) - 0.002)
    if not checks["G3_power"]:
        result = "INCONCLUSIVE"
    elif all(checks.values()):
        result = "GO M-AMPCOORD"
    else:
        result = "NO-GO"
    return {"checks": checks, "verdict": result,
            "truth31_deltas": deltas, "truth31_mean_delta": mean_delta,
            "named_reasons": [name for name, passed in checks.items() if not passed]}


def main():
    rows = summarize()
    controls = {
        "independent": aggregate(rows, INDEPENDENT),
        "exact_jackpot": aggregate(rows, EXACT_JACKPOT),
        "lowcopy_error10": aggregate(rows, LOWCOPY_ERROR),
        "umi_collision": aggregate(rows, UMI_COLLISION),
    }
    summary = json.loads((OUT / "summary.json").read_text())
    controls["clonal"] = {
        "variants": list(CLONAL),
        "new": aggregate(rows, CLONAL)["new"],
        "empty": all(summary[f"{arm}/{name}"]["contig_count"] == 0
                     for name in CLONAL for arm in ("current", "coordsum")),
        "trace_records": sum(rows[name]["records"] for name in CLONAL),
    }
    truth_rows = truth()
    result = verdict(rows, controls, truth_rows)
    document = {"variants": rows, "controls": controls, "truth31": truth_rows,
                **result}
    (OUT / "analysis-coordinate-sum.json").write_text(
        json.dumps(document, indent=2, sort_keys=True) + "\n")
    print("variant                     rec  new lost  new-same new-cross new-frac")
    for name, row in rows.items():
        frac = fraction(row["new"])
        print(f"{name:27s} {row['records']:4d} {row['new_records']:4d} "
              f"{row['lost_records']:4d} {row['new']['same']:8d} "
              f"{row['new']['cross']:9d} "
              f"{'n/a' if frac is None else f'{frac:.3f}':>8s}")
    print(json.dumps({"checks": result["checks"],
                      "verdict": result["verdict"],
                      "named_reasons": result["named_reasons"],
                      "mean_truth31_delta": result["truth31_mean_delta"]},
                     indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
