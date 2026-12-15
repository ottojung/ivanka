"""Post hoc probe: would a Hamming-1 UMI collapse merge origins safely?

This is descriptive analysis of sealed trace records, outside the binding rule.
For every coordinate of every recorded decision, eligible groups are joined
when their UMI strings are Hamming-1 (optionally only when the larger copy
count is at least ``RATIO`` times the smaller).  Each joined pair is classified
by the generator origin of its molecules.  It estimates whether a coordinate
scoped UMI-error collapse would merge amplification without merging
independent fragments; it runs no assembler and changes no declared rule.
"""
import json
from collections import Counter

from harness import LOGS, OUT, dense_molecule_umis, read_fastq
from analyze_coordinate_sum import origins_for_variant, panel, parse_log

RATIO = 3
VARIANTS = ("jackpot-low600-error10", "jackpot-low1200-error10",
            "jackpot-dense-error10", "jackpot-dense-exact",
            "independent-exact", "jackpot-low1200-exact")


def hamming(left, right):
    return sum(a != b for a, b in zip(left, right))


def components(groups, umis, ratio):
    """Union Hamming-1 eligible groups, optionally with a copy ratio floor."""
    parent = list(range(len(groups)))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for i, (_m, _at, copies) in enumerate(groups):
        for j in range(i + 1, len(groups)):
            other = groups[j][2]
            if hamming(umis[i], umis[j]) != 1:
                continue
            if ratio and max(copies, other) < RATIO * min(copies, other):
                continue
            a, b = find(i), find(j)
            if a != b:
                parent[max(a, b)] = min(a, b)
    return [find(index) for index in range(len(groups))]


def probe(variant):
    case = next(case for name, case, _t, _s in panel() if name == variant)
    dense = dense_molecule_umis(read_fastq(case / "reads" / "R1.fastq.gz"))
    id_origins = origins_for_variant(variant)
    rows = {}
    for ratio in (False, True):
        counter = Counter()
        for record in parse_log(LOGS / "trace-all" / f"{variant}.log"):
            sums = {}
            for _m, at, copies in record["groups"]:
                sums[at] = sums.get(at, 0) + copies
            for at in {g[1] for g in record["groups"]}:
                groups = [g for g in record["groups"] if g[1] == at]
                umis = [dense[g[0]] for g in groups]
                roots = components(groups, umis, ratio)
                for i in range(len(groups)):
                    for j in range(i + 1, len(groups)):
                        if roots[i] != roots[j]:
                            continue
                        left = id_origins.get(groups[i][0], set())
                        right = id_origins.get(groups[j][0], set())
                        relation = ("same" if left & right
                                    else "cross" if left and right else "amb")
                        counter[relation] += 1
        rows["ratio3" if ratio else "hamming1"] = dict(counter)
    return rows


def main():
    result = {variant: probe(variant) for variant in VARIANTS}
    (OUT / "analysis-umi-adjacency.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n")
    for variant, rows in result.items():
        print(variant, rows)


if __name__ == "__main__":
    main()
