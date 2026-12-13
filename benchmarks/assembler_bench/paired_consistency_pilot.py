"""Read-only retained v2 / recomputed v3 paired-consistency pilot comparison.

The version 3 evaluator is a documented refinement of version 2: it only
collapses the two strand representations of one physical placement. A pilot
must therefore show, for each stage of one arm, that the two proofs describe
the same assembly and that no value moved except the documented
ambiguous-to-unique direction. This module validates both proofs through the
owning proof family, applies that refinement relation and emits an aggregate
comparison only. It writes no cache and no benchmark output.

The signed benchmark-data branch is read through a disposable bare
repository, exactly as the ordinary read-support backfill does. No read,
sequence, quality, path or individual placement enters the output.
"""
import argparse
import json
import tempfile
from pathlib import Path

from . import branch_data
from . import paired_consistency as paired


def compare_stage(stage, old, new):
    """Compare one validated v2 proof with the v3 proof of the same stage.

    Both proofs must already have been read through their owning caches, so
    their schema, policy, configuration, source binding and payload
    identities are validated. The refinement relation is rechecked here and
    every shared count is reported with both values; a moved count is never
    hidden by an aggregate. The v3-only ``placement_representations`` count is
    the number of physical-placement representations observed before
    collapsing, so it may exceed the v3 placed-pair count.
    """
    paired.require_v3_refines_v2(stage, old, new)
    shared = sorted(set(old["counts"]) & set(new["counts"]))
    values = sorted(set(old["values"]) | set(new["values"]))
    return {
        "stage": stage,
        "status": {"v2": old["status"], "v3": new["status"]},
        "schema": {"v2": old["schema"], "v3": new["schema"]},
        "policy": {"v2": old["policy"], "v3": new["policy"]},
        "pairs": new["counts"]["pairs"],
        "values": {
            key: {"v2": old["values"].get(key), "v3": new["values"].get(key)}
            for key in values
        },
        "counts": {
            key: {"v2": old["counts"][key], "v3": new["counts"][key]}
            for key in shared
        },
        "moved_counts": [key for key in shared
                         if old["counts"][key] != new["counts"][key]],
        "v2_only_counts": sorted(set(old["counts"]) - set(new["counts"])),
        "v3_only_counts": {
            key: new["counts"][key]
            for key in sorted(set(new["counts"]) - set(old["counts"]))
        },
    }


def compare_base(v2_store, v3_store, base):
    """Compare every measured stage of one signed arm.

    A stage measured by the source proof but absent from either cache stays
    explicitly incomplete with per-revision presence flags; it is never
    summarised as a numeric zero. Both stores must be read-only caches of
    their declared revision.
    """
    paired.require(isinstance(v2_store, paired.Cache) and v2_store.revision == "v2"
                   and v2_store.readonly, "pilot needs a read-only v2 cache")
    paired.require(isinstance(v3_store, paired.Cache) and v3_store.revision == "v3"
                   and v3_store.readonly, "pilot needs a read-only v3 cache")
    source = base["source"]
    stages = {}
    for stage in paired.STAGES:
        if base["stages"][stage]["status"] != "measured":
            continue
        old = v2_store.get(base, stage)
        new = v3_store.get(base, stage)
        if old is None or new is None:
            stages[stage] = {"stage": stage, "complete": False,
                             "v2_present": old is not None,
                             "v3_present": new is not None}
            continue
        item = compare_stage(stage, old, new)
        item["complete"] = True
        stages[stage] = item
    return {
        "cohort": source["cohort"],
        "alias": source["alias"],
        "tool": source["tool"],
        "sampling": base["sampling"],
        "stages": stages,
        "complete": bool(stages) and all(s["complete"] for s in stages.values()),
    }


def arm_bases(report, *, cohort=None, aliases=(), tools=()):
    """Signed source proofs for the selected arms, in report order.

    Only authenticated prior stage proofs are read; a failed or absent arm is
    never scheduled or invented. Selection is a filter, never a replacement
    for the signed report.
    """
    found = []
    seen = set()
    for run in report["runs"]:
        if run["cohort"] not in ("real", "synthetic") or (cohort and run["cohort"] != cohort):
            continue
        for row in run["samples"]:
            if aliases and row["alias"] not in aliases:
                continue
            for tool in run["tools"]:
                if tools and tool not in tools:
                    continue
                base = paired.base_proof(row, tool)
                if base is None:
                    continue
                key = (base["source"]["cohort"], base["source"]["alias"], tool)
                if key in seen:
                    raise ValueError("duplicate signed paired arm")
                seen.add(key)
                found.append(base)
    return found


def report_from_branch():
    """Read the current signed report from a disposable bare repository."""
    with tempfile.TemporaryDirectory(prefix="paired-pilot-snapshot-") as tmp:
        branch = branch_data.Branch(tmp)
        tip = branch.tip()
        paired.require(tip is not None, "signed benchmark-data unavailable")
        report = branch_data.unpack_report(branch.read(tip))
    return tip, report


def run(report, tip, v2_store, v3_store, *, cohort=None, aliases=(), tools=()):
    """Compare the selected signed arms and return one aggregate document."""
    bases = arm_bases(report, cohort=cohort, aliases=aliases, tools=tools)
    paired.require(bases, "no signed paired arm matched the selection")
    return {"snapshot": tip,
            "selection": {"cohort": cohort,
                          "aliases": sorted(set(aliases)),
                          "tools": sorted(set(tools))},
            "arms": [compare_base(v2_store, v3_store, base) for base in bases]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--v2-cache", type=Path, required=True)
    parser.add_argument("--v3-cache", type=Path, required=True)
    parser.add_argument("--cohort", choices=("real", "synthetic"))
    parser.add_argument("--alias", action="append", default=[])
    parser.add_argument("--tool", action="append", default=[])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    tip, report = report_from_branch()
    v2_store = paired.Cache(args.v2_cache, readonly=True, revision="v2")
    v3_store = paired.Cache(args.v3_cache, readonly=True, revision="v3")
    document = run(report, tip, v2_store, v3_store, cohort=args.cohort,
                   aliases=tuple(args.alias), tools=tuple(args.tool))
    encoded = json.dumps(document, sort_keys=True, indent=1, allow_nan=False) + "\n"
    if args.out is None:
        print(encoded, end="")
    else:
        paired.require(not args.out.exists(), "refusing to overwrite pilot output")
        args.out.write_text(encoded)


if __name__ == "__main__":
    main()
