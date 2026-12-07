"""Experimental exact-versus-seeded likelihood on source-bound archived arms.

Only neutral aliases, hashes, and aggregate diagnostics are returned. This
does not write to benchmark registries or modify existing metric policy.
"""
import argparse
from dataclasses import replace
import json
import re

from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks import read_metrics_exact_factorized as exact
from benchmarks import read_metrics_oracle as oracle


SCHEMA = "read-metrics-exact-archive-experimental-v1"


def calibrate(archive,alias,tools,cfg,*,cell_budget):
    tools=tuple(tools)
    if not re.fullmatch(r"[RH][0-9]{3}",alias):
        raise ValueError("expected a neutral archived alias")
    if (not tools or len(tools)!=len(set(tools))
            or not set(tools)<=set(archive.images)|{"micall-remap"}):
        raise ValueError("invalid archived comparator roster")
    sources={}
    unavailable=[]
    for tool in tools:
        try:
            sources[tool]=archive.sources(alias,tool)
        except (OSError,ValueError,KeyError) as exc:
            # Exception strings may contain private source paths.
            unavailable.append({"tool":tool,"reason":type(exc).__name__})
    if not sources:
        return {"schema":SCHEMA,"alias":alias,"results":{},"unavailable":unavailable,
                "qualification_claim":False}
    first=next(iter(sources.values()))
    paths=first[2]
    pins={m:core.sha(path) for m,path in zip(("R1","R2"),paths,strict=True)}
    core.require(all(bound[2]==paths and bound[0]["reads"]==pins
                     and bound[0]["alias"]==alias and bound[0]["tool"]==tool
                     and bound[0]["cohort"]==first[0]["cohort"]
                     for tool,bound in sources.items()),
                 "archive arms differ from exact shared input")
    core.require(archive._global_pins()==archive.global_pins,"archive global pins differ")
    pairs,total=oracle.original_pair_sample(*paths,cfg.max_pairs)
    results={}
    for tool,bound in sources.items():
        source,evidence,_,covered,uncovered,upin,kind=bound
        seqs=core.read_stage(covered,source["covered_sha256"],uncovered=False)
        score=exact.evaluate(seqs,pairs,cfg,cell_budget=cell_budget)
        results[tool]={"source":source,"existing_covered_alignment":evidence["covered_score"],
                       "exact_experiment":score}
    for tool,bound in sources.items():
        source,_,_,covered,_,_,_=bound
        core.require(archive.sources(alias,tool)==bound
                     and core.sha(covered)==source["covered_sha256"],
                     "archived source changed during calibration")
    core.require(pins=={m:core.sha(path) for m,path in zip(("R1","R2"),paths,strict=True)}
                 and archive._global_pins()==archive.global_pins,
                 "archived inputs changed during calibration")
    return {"schema":SCHEMA,"alias":alias,"original_pairs":total,
            "sampled_pairs":len(pairs),"sampling":"bottom-k","global_pins":archive.global_pins,
            "results":results,"unavailable":unavailable,"qualification_claim":False}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    core.arguments(parser)
    parser.add_argument("--alias",action="append",required=True)
    parser.add_argument("--tools",required=True,help="comma-separated original assembler IDs")
    parser.add_argument("--max-pairs",type=int,default=128)
    parser.add_argument("--cell-budget",type=int,default=2_000_000_000)
    args=vars(parser.parse_args())
    aliases,tools,max_pairs,budget=(args.pop(k) for k in ("alias","tools","max_pairs","cell_budget"))
    archive=core.CoreArchive(**args)
    cfg=replace(oracle.Config(),max_pairs=max_pairs)
    for alias in aliases:
        print(json.dumps(calibrate(archive,alias,tools.split(","),cfg,cell_budget=budget),
                         sort_keys=True,allow_nan=False),flush=True)


if __name__=="__main__":
    main()
