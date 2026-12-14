"""Post hoc analysis of the low-copy specificity audit.

Reads only sealed arm records and logs.  Each extension-gate rejection record
names its (molecule, coordinate, copies) groups; the relaxed rule admits a
record exactly when two different molecules share one coordinate with one copy
each.  Dense molecule ids are reproduced from the transformed FASTQ in first
appearance order (the assembler's own rule), and joined to the generator's
original-fragment labels, so every would-be admission is classified as
amplification (same original molecule) or independent evidence.
"""
import json
import re
import sys
from pathlib import Path
from statistics import mean, median

SCRIPTS = Path(__file__).resolve().parent
EVIDENCE = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka"))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka" / "benchmarks"))

from harness import (DATA, OUT, LOGS, dense_molecule_umis, read_fastq)  # noqa: E402

RECORD = re.compile(
    r"^EXTDEC cap=(?P<cap>\d+) entries=(?P<entries>\d+) "
    r"molecules=(?P<molecules>\d+) coordinates=(?P<coordinates>\d+) "
    r"maxcopies=(?P<maxcopies>\d+) over=(?P<over>\d+) "
    r"reason=(?P<reason>\S+) groups=(?P<groups>.*)$")
TRACE_ARMS = ("trace", "relaxed-trace")
COPY_CAP = 64

SOURCES = {
    "jackpot-p600": dict(pool="jackpot", molecules=520, seed=23000, pairs=600),
    "jackpot-p1200": dict(pool="jackpot", molecules=520, seed=23001, pairs=1200),
    "jackpot-p4000": dict(pool="jackpot", molecules=520, seed=23002, pairs=4000),
    "jackpot-p20000": dict(pool="jackpot", molecules=520, seed=23003,
                           pairs=20000),
    "clonal-p200": dict(pool="clonal", molecules=1, seed=23004, pairs=200),
    "independent-p520": dict(pool="independent", molecules=520, seed=23005,
                             pairs=520),
}


def case_name(pool, molecules, seed):
    return (f"pcr_jackpot-{pool}-s{seed:03d}" if molecules == 13
            else f"pcr_jackpot-{pool}-m{molecules}-s{seed:03d}")


def variants():
    declared = []
    for name, spec in SOURCES.items():
        declared.append((f"{name}-exact", spec, "exact"))
        declared.append((f"{name}-error10", spec, "error10"))
        if spec["pool"] == "jackpot":
            declared.append((f"{name}-error01", spec, "error01"))
    declared.append(("jackpot-p600-split", SOURCES["jackpot-p600"], "split"))
    declared.append(("jackpot-p1200-split", SOURCES["jackpot-p1200"], "split"))
    return declared


def parse_log(path):
    records = []
    for line in Path(path).read_text().splitlines():
        match = RECORD.match(line)
        if not match:
            continue
        groups = []
        text = match.group("groups")
        if text:
            for item in text.split(","):
                molecule, at, copies = item.split(":")
                groups.append((int(molecule), int(at), int(copies)))
        records.append({**{key: int(match.group(key))
                           for key in ("cap", "entries", "molecules",
                                       "coordinates", "maxcopies", "over")},
                        "reason": match.group("reason"), "groups": groups})
    return records


def variant_origins(variant, spec, transform):
    source = DATA / case_name(spec["pool"], spec["molecules"], spec["seed"])
    labels = json.loads(
        (source / "hidden-truth" / "molecule-labels.json").read_text())
    pair_origins = [row["molecule"] for row in labels["pairs"]]
    derived = DATA / f"{source.name}--{variant}"
    umis = [row[0] for row in read_fastq(derived / "reads" / "R1.fastq.gz")]
    from harness import umi_of
    new_umis = [umi_of(header) for header in umis]
    dense = dense_molecule_umis(read_fastq(derived / "reads" / "R1.fastq.gz"))
    umi_origins = {}
    for origin, umi in zip(pair_origins, new_umis):
        umi_origins.setdefault(umi, set()).add(origin)
    origin_counts = {}
    for origin in pair_origins:
        origin_counts[origin] = origin_counts.get(origin, 0) + 1
    return {index: umi_origins[umi] for index, umi in enumerate(dense)}, origin_counts


def classify(groups, id_origins, origin_counts=None):
    """Count would-be admitted same-origin / cross-origin singleton tie pairs."""
    origin_counts = origin_counts or {}
    singles = [(molecule, at) for molecule, at, copies in groups
               if copies == 1 and copies <= COPY_CAP]
    same = cross = ambiguous = 0
    same_copies = []
    cross_copies = []
    pairs = 0
    for i, (molecule, at) in enumerate(singles):
        for other, there in singles[i + 1:]:
            if at != there or molecule == other:
                continue
            pairs += 1
            left = id_origins.get(molecule)
            right = id_origins.get(other)
            if not left or not right:
                ambiguous += 1
            elif left & right:
                same += 1
                same_copies.append(origin_counts.get(next(iter(left & right)), 0))
            else:
                cross += 1
                cross_copies.extend(origin_counts.get(origin, 0)
                                    for origin in (next(iter(left)),
                                                   next(iter(right))))
    return {"pairs": pairs, "same": same, "cross": cross,
            "ambiguous": ambiguous, "same_copies": same_copies,
            "cross_copies": cross_copies}


def summarize():
    rows = {}
    for variant, spec, transform in variants():
        id_origins, origin_counts = variant_origins(variant, spec, transform)
        if set(id_origins) != set(range(len(id_origins))):
            raise ValueError(f"dense id map is not a prefix at {variant}")
        row = {"pairs_per_molecule": spec["pairs"] / spec["molecules"],
               "transform": transform, "source": spec["pool"],
               "records": 0, "single_coordinate": 0, "flip_records": 0,
               "flip_same": 0, "flip_cross": 0, "flip_ambiguous": 0,
               "pair_same": 0, "pair_cross": 0, "pair_ambiguous": 0,
               "same_copies": [], "cross_copies": [],
               "relaxed_trace_single_coordinate": None}
        for arm in TRACE_ARMS:
            log = LOGS / arm / f"{variant}.log"
            if not log.is_file():
                continue
            records = parse_log(log)
            if arm == "relaxed-trace":
                row["relaxed_trace_single_coordinate"] = sum(
                    1 for record in records
                    if record["reason"] == "single-coordinate")
                continue
            row["records"] = len(records)
            row["single_coordinate"] = sum(
                1 for record in records if record["reason"] == "single-coordinate")
            for record in records:
                if record["reason"] != "single-coordinate":
                    continue
                result = classify(record["groups"], id_origins, origin_counts)
                if not result["pairs"]:
                    continue
                row["flip_records"] += 1
                row["pair_same"] += result["same"]
                row["pair_cross"] += result["cross"]
                row["pair_ambiguous"] += result["ambiguous"]
                row["same_copies"].extend(result["same_copies"])
                row["cross_copies"].extend(result["cross_copies"])
                if result["same"] and not result["cross"]:
                    row["flip_same"] += 1
                elif result["cross"] and not result["same"]:
                    row["flip_cross"] += 1
                elif result["same"] and result["cross"]:
                    row["flip_same"] += 1  # mixed records count as unsafe
                else:
                    row["flip_ambiguous"] += 1
        total = row["pair_same"] + row["pair_cross"]
        row["same_origin_fraction"] = (row["pair_same"] / total) if total else None
        for key in ("same_copies", "cross_copies"):
            values = row[key]
            row[key] = {"n": len(values),
                        "median": median(values) if values else None,
                        "min": min(values) if values else None,
                        "max": max(values) if values else None}
        rows[variant] = row
    return rows


def aggregate(rows, names):
    same = sum(rows[name]["pair_same"] for name in names)
    cross = sum(rows[name]["pair_cross"] for name in names)
    ambiguous = sum(rows[name]["pair_ambiguous"] for name in names)
    return {"variants": list(names), "same": same, "cross": cross,
            "ambiguous": ambiguous,
            "fraction": same / (same + cross) if same + cross else None}


def controls(rows):
    return {
        "clonal_positive": aggregate(rows, ["clonal-p200-error10"]),
        "independent_negative": aggregate(rows, ["independent-p520-error10"]),
        "exact_ladder": aggregate(rows, [
            "jackpot-p600-exact", "jackpot-p1200-exact",
            "jackpot-p4000-exact", "jackpot-p20000-exact"]),
        "split_amplification": aggregate(rows, [
            "jackpot-p600-split", "jackpot-p1200-split"]),
    }


def verdict(rows, control):
    checks = {}
    low = aggregate(rows, ["jackpot-p600-error10", "jackpot-p1200-error10"])
    checks["G2_clonal_positive"] = (
        control["clonal_positive"]["fraction"] is not None
        and control["clonal_positive"]["fraction"] >= 0.90)
    checks["G2_independent_negative"] = (
        control["independent_negative"]["fraction"] is not None
        and control["independent_negative"]["fraction"] <= 0.10)
    checks["G3_power"] = (low["same"] + low["cross"]) >= 20
    checks["G4_lowcopy_specific"] = (
        low["fraction"] is not None and low["fraction"] <= 0.25)
    return {
        "checks": checks,
        "lowcopy": low,
        "verdict": ("GO-SPECIFIC" if all(checks.values())
                    else "NO-GO M-AMPLIFICATION" if checks["G3_power"]
                    else "INCONCLUSIVE"),
    }


def main():
    rows = summarize()
    control = controls(rows)
    result = verdict(rows, control)
    summary = {"variants": rows, "controls": control, **result}
    (OUT / "analysis-lowcopy.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print("variant                          pairs/mol  flip  same cross  frac")
    for name, row in rows.items():
        fraction = ("  n/a" if row["same_origin_fraction"] is None
                    else f"{row['same_origin_fraction']:.3f}")
        print(f"{name:32s} {row['pairs_per_molecule']:9.2f} "
              f"{row['flip_records']:5d} {row['pair_same']:5d} "
              f"{row['pair_cross']:5d} {fraction}")
    print(json.dumps({"controls": control, "checks": result["checks"],
                      "lowcopy": result["lowcopy"],
                      "verdict": result["verdict"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
