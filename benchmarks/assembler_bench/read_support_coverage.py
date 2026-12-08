"""Count independently bound support diagnostics, once per canonical stage.

A completed proof may legitimately contain undefined metrics. Count its
status and defined values separately; do not confuse either with a missing
proof or count the combined cohort a second time.
"""
import argparse
import json
from pathlib import Path
import tempfile

from . import branch_data
from . import continuity_support as continuity
from . import exact_likelihood as exact
from . import kmer_support as kmer
from . import paired_consistency as paired

FAMILIES = {"kmer": kmer, "continuity": continuity, "paired": paired}
STATUSES = ("missing", "measured", "no_reads", "no_usable_reads")


def empty():
    return {
        cohort: {
            stage: {"eligible": 0, **{
                name: {"statuses": dict.fromkeys(STATUSES, 0),
                       "defined": dict.fromkeys(module.evaluator.VALUES, 0)}
                for name, module in FAMILIES.items()}}
            for stage in exact.STAGES}
        for cohort in ("real", "synthetic")}


def count(bucket, name, proof):
    family = bucket[name]
    family["statuses"][proof["status"] if proof else "missing"] += 1
    if proof is not None:
        for metric, value in proof["values"].items():
            family["defined"][metric] += value is not None


def summarize(report, *, stores=None):
    for module in FAMILIES.values():
        module.validate_report(report)
    exact.require(stores is None or set(stores) <= set(FAMILIES),
                  "unknown support cache family")
    signed = empty()
    cached = empty() if stores is not None else None
    ahead = dict.fromkeys(FAMILIES, 0)
    seen = set()
    for run in report["runs"]:
        cohort = run["cohort"]
        if cohort not in signed or run.get("archive"):
            continue
        for row in run["samples"]:
            for tool in run["tools"]:
                base = exact.base_proof(row, tool)
                if base is None:
                    continue
                exact.row_identity(run, row, tool, base)
                for stage in exact.STAGES:
                    if base["stages"][stage]["status"] != "measured":
                        continue
                    token = (cohort, row["alias"], tool, stage)
                    exact.require(token not in seen, "duplicate support coverage stage")
                    seen.add(token)
                    bucket = signed[cohort][stage]
                    bucket["eligible"] += 1
                    if cached is not None:
                        cached[cohort][stage]["eligible"] += 1
                    for name, module in FAMILIES.items():
                        proof = row.get(module.KEY, {}).get(tool, {}).get(stage)
                        count(bucket, name, proof)
                        if cached is not None:
                            local = stores[name].get(base, stage) if name in stores else proof
                            exact.require(proof is None or proof == local,
                                          "signed support proof missing or changed in cache")
                            if local is not None:
                                module.validate(local, base, stage)
                            count(cached[cohort][stage], name, local)
                            ahead[name] += local is not None and proof is None
    result = {"denominator": "source-bound prior read-metric stages", "signed": signed}
    if cached is not None:
        result.update(cache=cached, cache_ahead=ahead)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, help="existing support service root (read-only)")
    a = parser.parse_args()
    stores = ({n: m.Cache(a.cache / n, readonly=True) for n, m in FAMILIES.items()}
              if a.cache else None)
    with tempfile.TemporaryDirectory(prefix="support-coverage-") as directory:
        branch = branch_data.Branch(directory)
        tip = branch.tip()
        exact.require(tip is not None, "signed benchmark-data unavailable")
        report = json.loads(branch_data.unpack(branch.read(tip))["runs.json"])
        result = summarize(report, stores=stores)
    print(json.dumps({"snapshot_commit": tip, **result}, sort_keys=True), flush=True)


if __name__ == "__main__":
    main()
