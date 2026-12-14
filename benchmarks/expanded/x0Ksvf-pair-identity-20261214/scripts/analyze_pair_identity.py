"""Post hoc analysis of the UMI pair-identity specificity experiment.

Reads only sealed arm records and logs.  Each extension-gate rejection record
names its (molecule, coordinate, copies) groups.  Dense molecule ids are
reproduced from the transformed FASTQ in first appearance order (the
assembler's ordinary rule); the pair-identity arm additionally emits
``UMIMERGE child root`` lines, which are replayed into the same union-find so
every group is classified as amplification (same original molecule) or
independent evidence.  Truth labels are opened only here, after sealing.
"""
import json
import re
import sys
from pathlib import Path
from statistics import mean

SCRIPTS = Path(__file__).resolve().parent
EVIDENCE = SCRIPTS.parent
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka"))
sys.path.insert(0, str(EVIDENCE.parent / "ivanka" / "benchmarks"))

from harness import OUT, dense_molecule_umis, read_fastq, umi_of  # noqa: E402
from run_pair_identity import SOURCES, case_name, panel  # noqa: E402

RECORD = re.compile(
    r"^EXTDEC cap=(?P<cap>\d+) entries=(?P<entries>\d+) "
    r"molecules=(?P<molecules>\d+) coordinates=(?P<coordinates>\d+) "
    r"maxcopies=(?P<maxcopies>\d+) over=(?P<over>\d+) "
    r"reason=(?P<reason>\S+) groups=(?P<groups>.*)$")
MERGE = re.compile(r"^UMIMERGE (?P<child>\d+) (?P<root>\d+)$")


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


def parse_merges(path):
    merges = []
    for line in Path(path).read_text().splitlines():
        match = MERGE.match(line)
        if match:
            merges.append((int(match.group("child")), int(match.group("root"))))
    return merges


class Union:
    def __init__(self, size):
        self.parent = list(range(size))

    def find(self, item):
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left, right):
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[max(a, b)] = min(a, b)


def source_labels(source):
    labels = json.loads(
        (Path(source) / "hidden-truth" / "molecule-labels.json").read_text())
    return [row["molecule"] for row in labels["pairs"]]


def variant_labels(variant, source):
    """Exact dense ids per pair, dense UMI list and exact-id origin sets."""
    pair_origins = source_labels(source)
    derived = Path(source).parent / f"{Path(source).name}--{variant}"
    records = read_fastq(derived / "reads" / "R1.fastq.gz")
    umis = [umi_of(row[0]) for row in records]
    dense = dense_molecule_umis(records)
    position = {umi: index for index, umi in enumerate(dense)}
    pair_ids = [position[umi] for umi in umis]
    origins = {}
    for origin, umi in zip(pair_origins, umis):
        origins.setdefault(position[umi], set()).add(origin)
    return pair_ids, dense, origins, derived


def corrected(pair_ids, dense, origins, merges):
    union = Union(len(dense))
    for child, root in merges:
        union.union(child, root)
    roots = [union.find(index) for index in range(len(dense))]
    dense_ids = {}
    corrected_pair_ids = []
    for exact in pair_ids:
        root = roots[exact]
        corrected_pair_ids.append(dense_ids.setdefault(root, len(dense_ids)))
    merged_origins = {}
    for exact, root in enumerate(roots):
        merged_origins.setdefault(dense_ids[root], set()).update(
            origins.get(exact, set()))
    false_merges = {cid: sorted(names)
                    for cid, names in merged_origins.items() if len(names) > 1}
    return corrected_pair_ids, merged_origins, false_merges, roots


def verify_merges(merges, derived, dense):
    """Every merge joins two UMIs observed on one byte-identical read pair."""
    first = read_fastq(Path(derived) / "reads" / "R1.fastq.gz")
    second = read_fastq(Path(derived) / "reads" / "R2.fastq.gz")
    position = {umi: index for index, umi in enumerate(dense)}
    union = Union(len(dense))
    seen = {}
    for left, right in zip(first, second):
        seen.setdefault((left[1], right[1]), set()).add(umi_of(left[0]))
    for group in seen.values():
        ids = [position[umi] for umi in group]
        for other in ids[1:]:
            union.union(ids[0], other)
    return sum(1 for child, root in merges
               if union.find(child) == union.find(root))


def classify(groups, id_origins):
    singles = [(molecule, at) for molecule, at, copies in groups if copies == 1]
    result = {"same": 0, "cross": 0, "mixed": 0, "ambiguous": 0}
    for index, (molecule, at) in enumerate(singles):
        for other, there in singles[index + 1:]:
            if at != there or molecule == other:
                continue
            left = id_origins.get(molecule, set())
            right = id_origins.get(other, set())
            if not left or not right:
                result["ambiguous"] += 1
            elif len(left | right) == 1:
                result["same"] += 1
            elif left.isdisjoint(right):
                result["cross"] += 1
            else:
                result["mixed"] += 1
    return result


def fraction(row):
    total = row["same"] + row["cross"]
    return row["same"] / total if total else None


def summarize():
    specs = {case_name(spec["pool"], spec["molecules"], spec["seed"]): spec
             for _, spec in SOURCES}
    summary = json.loads((OUT / "summary.json").read_text())
    rows = {}
    for variant, source, transform in panel():
        spec = specs[Path(source).name]
        pair_ids, dense, origins, derived = variant_labels(variant, source)
        row = {"source": spec["pool"], "transform": transform,
               "pairs_per_molecule": spec["pairs"] / spec["molecules"],
               "uncorrected": {"same": 0, "cross": 0, "mixed": 0,
                               "ambiguous": 0},
               "corrected": {"same": 0, "cross": 0, "mixed": 0,
                             "ambiguous": 0},
               "merges": 0, "merges_verified": 0, "false_merges": {},
               "multi_umi_origins": 0, "fully_merged_origins": 0,
               "relaxed_trace_single_coordinate": None}
        for arm in ("trace", "corrected-trace"):
            log = EVIDENCE / "logs" / arm / f"{variant}.log"
            if not log.is_file():
                continue
            if arm == "trace":
                target, id_origins = "uncorrected", origins
            else:
                merges = parse_merges(log)
                _, merged_origins, false_merges, roots = corrected(
                    pair_ids, dense, origins, merges)
                row["merges"] = len(merges)
                row["merges_verified"] = verify_merges(merges, derived, dense)
                row["false_merges"] = false_merges
                by_origin = {}
                for exact, names in origins.items():
                    for name in names:
                        by_origin.setdefault(name, set()).add(exact)
                multi = {name: ids for name, ids in by_origin.items() if len(ids) > 1}
                row["multi_umi_origins"] = len(multi)
                row["fully_merged_origins"] = sum(
                    1 for ids in multi.values()
                    if len({roots[exact] for exact in ids}) == 1)
                target, id_origins = "corrected", merged_origins
            for record in parse_log(log):
                if record["reason"] != "single-coordinate":
                    continue
                result = classify(record["groups"], id_origins)
                for key in ("same", "cross", "mixed", "ambiguous"):
                    row[target][key] += result[key]
        relaxed_log = EVIDENCE / "logs" / "relaxed-trace" / f"{variant}.log"
        if relaxed_log.is_file():
            row["relaxed_trace_single_coordinate"] = sum(
                1 for record in parse_log(relaxed_log)
                if record["reason"] == "single-coordinate")
        for arm in ("uncorrected", "corrected"):
            row[f"{arm}_fraction"] = fraction(row[arm])
        row["low_copy"] = spec["pool"] == "jackpot" and spec["pairs"] <= 1200
        for arm in ("current", "relaxed", "relaxed-corrected"):
            row[f"score_{arm.replace('-', '_')}"] = summary.get(
                f"{arm}/{variant}", {}).get("score", 0.0)
        rows[variant] = row
    return rows


def aggregate(rows, names, arm):
    totals = {"same": 0, "cross": 0, "mixed": 0, "ambiguous": 0}
    for name in names:
        for key in totals:
            totals[key] += rows[name][arm][key]
    totals["fraction"] = fraction(totals)
    return totals


def verdict(rows):
    low = [name for name, row in rows.items()
           if row["low_copy"] and row["transform"] == "error10"]
    low_uncorrected = aggregate(rows, low, "uncorrected")
    low_corrected = aggregate(rows, low, "corrected")
    independent = ["independent-p520-error10"]
    independent_uncorrected = aggregate(rows, independent, "uncorrected")
    independent_corrected = aggregate(rows, independent, "corrected")
    umi_error_uncorrected = aggregate(
        rows, ["umi-error-p2000-error10"], "uncorrected")
    exact_merges = {name: rows[name]["merges"] for name in rows
                    if rows[name]["transform"] == "exact"
                    and rows[name]["source"] in ("jackpot", "independent")}
    scores = [(row["score_current"], row["score_relaxed"],
               row["score_relaxed_corrected"])
              for name, row in rows.items() if name in low]
    checks = {
        "G2_exact_no_merges": all(count == 0 for count in exact_merges.values()),
        "G3_independent_specific": (
            independent_uncorrected["fraction"] is not None
            and independent_uncorrected["fraction"] <= 0.10
            and independent_corrected["fraction"] is not None
            and independent_corrected["fraction"] <= 0.10),
        "G3_umi_error_positive": (
            umi_error_uncorrected["fraction"] is not None
            and umi_error_uncorrected["fraction"] >= 0.90),
        "G4_power": (low_uncorrected["same"] + low_uncorrected["cross"] >= 20
                     and low_corrected["same"] + low_corrected["cross"] >= 20),
        "G5_specificity": (
            low_corrected["fraction"] is not None
            and low_corrected["fraction"] <= 0.25
            and low_uncorrected["fraction"] is not None
            and low_corrected["fraction"] <= low_uncorrected["fraction"] - 0.50),
        "G6_retention": (
            independent_corrected["cross"] >= independent_uncorrected["cross"]),
        "G7_no_profit": (
            mean(fixed for _, _, fixed in scores)
            <= mean(relaxed for _, relaxed, _ in scores) + 50
            and mean(fixed for _, _, fixed in scores)
            <= mean(current for current, _, _ in scores) + 50),
    }
    return {"checks": checks, "low_uncorrected": low_uncorrected,
            "low_corrected": low_corrected,
            "independent_uncorrected": independent_uncorrected,
            "independent_corrected": independent_corrected,
            "umi_error_uncorrected": umi_error_uncorrected,
            "exact_merges": exact_merges,
            "verdict": "GO-SPECIFIC" if all(checks.values()) else "NO-GO"}


def main():
    rows = summarize()
    result = verdict(rows)
    (OUT / "analysis-pair-identity.json").write_text(
        json.dumps({"variants": rows, **result}, indent=2, sort_keys=True) + "\n")
    print("variant                              uncorr  corr  merges  false")
    for name, row in rows.items():
        def show(value):
            return "  n/a" if value is None else f"{value:.3f}"
        print(f"{name:36s} {show(row['uncorrected_fraction'])} "
              f"{show(row['corrected_fraction'])} {row['merges']:7d} "
              f"{len(row['false_merges']):6d}")
    print(json.dumps({"checks": result["checks"],
                      "low_uncorrected": result["low_uncorrected"],
                      "low_corrected": result["low_corrected"],
                      "verdict": result["verdict"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
