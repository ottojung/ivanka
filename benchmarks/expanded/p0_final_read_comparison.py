"""Diagnostic final MiCall read agreement on two guarded physical candidates.

Use an exact paired readback and its immutable source campaign identities.
Compare only verified terminal outputs, never intermediate native FASTA.
No read sequences or clinical identifiers enter the aggregate report.
"""
import argparse
import hashlib
import json
from pathlib import Path

from benchmarks import read_metrics_oracle as oracle
from benchmarks.assembler_bench import read_metrics_core as core
from benchmarks.assembler_bench.read_metrics_sidecar import PUBLIC_VALUES
from .p0_guarded_comparison import SCHEMA as PAIRED_SCHEMA
from .p0_physical_evidence import ROSTER, batch_rows, campaign_batches
from .p1_full464_controller import input_fingerprint

SCHEMA = "ivanka.p0.final-consensus-read-comparison.v1"
RECOVERIES = {
    "incumbent": ("identity_failure_recoveries", "missing_input_recoveries",
                  "reviewed_collateral_recoveries", "reviewed_rss_collateral_recoveries",
                  "reviewed_scratch_loss_recoveries", "reviewed_exited_member_recoveries"),
    "experiment": ("experiment_reviewed_identity_recoveries",
                   "experiment_reviewed_rss_collateral_recoveries"),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def pinned(path, expected):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "missing pinned diagnostic file")
    raw = path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected, "diagnostic input digest differs")
    return json.loads(raw)


def source_batch(report, name, alias, batches):
    case = "physical-canary-" + alias
    matches = [p for p in batches if p.parent.name == case]
    require(len(matches) == 1, "missing or duplicate paired source batch")
    root = matches[0]
    recovered = [r for field in RECOVERIES[name] for r in report.get(field, [])
                 if r["alias"] == alias]
    require(len(recovered) <= 1, "duplicate paired recovery")
    if recovered:
        proof = recovered[0]
        require(Path(proof["batch"]).resolve() == root.resolve()
                and core.sha(root/case/"case.json") == proof["case_sha256"],
                "paired original recovery source differs")
        old = list(batch_rows(root, report[name+"_image"], report[name+"_commit"]))
        require(len(old)==1 and old[0][0]==alias and old[0][2]["status"]=="failed",
                "paired recovery lacks its original failed arm")
        root = Path(proof["retry_batch"])
        require(core.sha(root/"results.jsonl")==proof["retry_ledger_sha256"]
                and core.sha(root/case/"case.json")==proof["retry_case_sha256"],
                "paired retry source differs")
    result = list(batch_rows(root, report[name+"_image"], report[name+"_commit"]))
    require(len(result)==1 and result[0][0]==alias and result[0][2]["status"]=="success",
            "paired source is not a single successful terminal arm")
    _, fingerprint, arm = result[0]
    if recovered:
        require(fingerprint==proof["input_sha256"],"paired recovery input differs")
    return root/case, fingerprint, arm


def input_paths(spec, alias, fingerprint):
    record=spec["cases"]["physical-canary-"+alias]
    paths=[Path(record["reads_dir"])/record[m] for m in ("r1","r2")]
    hashes={"reads/"+m.upper()+".fastq.gz":record[m+"_sha256"] for m in ("r1","r2")}
    require(input_fingerprint(hashes)==fingerprint
            and [core.sha(p) for p in paths]==list(hashes.values()),
            "diagnostic reads differ from original pair")
    return paths,hashes


def stage(folder, arm, name):
    file="conseq.csv" if name=="covered" else "conseq_all.csv"
    pin=arm["output_sha256"].get(file)
    if pin is None:
        return None
    source=core.select_pinned_table(folder,file,pin)
    require(source is not None, "execution-pinned consensus missing or changed")
    return pin, core.read_stage(source,pin,uncovered=name=="uncovered")


def values(report):
    return {k:report["values"][k] for k in PUBLIC_VALUES}


def compare_stages(old, new, pairs, cfg=oracle.Config()):
    if old is None or new is None:
        return {"status":"unavailable"}
    left,right=old[0],new[0]
    if left==right:
        return {"status":"identical_bytes","incumbent_sha256":left,"experiment_sha256":right}
    a,b=values(oracle.evaluate(old[1],pairs,cfg)),values(oracle.evaluate(new[1],pairs,cfg))
    require(a==values(oracle.evaluate(old[1],pairs,cfg))
            and b==values(oracle.evaluate(new[1],pairs,cfg)),
            "independent final read metric recomputation differs")
    differences={}
    for key in PUBLIC_VALUES:
        x,y=a[key],b[key]
        direction=-1 if key=="seeded_mean_pair_nll_upper_bound" else 1
        differences[key]=None if x is None or y is None else direction*(y-x)
    return {"status":"measured","incumbent_sha256":left,"experiment_sha256":right,
            "incumbent":a,"experiment":b,"improvement":differences}


def compare_case(report, row, spec, campaigns, cfg=oracle.Config()):
    alias=row["id"]
    sources=[source_batch(report,name,alias,campaigns[name])
             for name in ("incumbent","experiment")]
    require(sources[0][1]==sources[1][1],"paired fingerprint differs")
    for name,source in zip(("incumbent","experiment"),sources,strict=True):
        require(source[2]["score"]==row[name+"_covered"],"paired covered score differs")
    old,new=[{name:stage(folder,arm,name) for name in ("covered","uncovered")}
             for folder,_,arm in sources]
    require(old["covered"] is not None and new["covered"] is not None
            and (old["covered"][0]==new["covered"][0])==row["final_bytes_equal"],
            "paired final output equality differs")
    paths,hashes=input_paths(spec,alias,sources[0][1])
    changed=any(old[n] is not None and new[n] is not None and old[n][0]!=new[n][0]
                for n in ("covered","uncovered"))
    pairs,total=oracle.original_pair_sample(*paths,cfg.max_pairs) if changed else ([],None)
    result={name:compare_stages(old[name],new[name],pairs,cfg)
            for name in ("covered","uncovered")}
    require([core.sha(p) for p in paths]==list(hashes.values()),"original read bytes changed")
    for (folder,_,arm),prior in zip(sources,(old,new),strict=True):
        require(all(stage(folder,arm,name)==prior[name] for name in prior),
                "final consensus changed during diagnostic")
    return {"id":alias,"input_sha256":sources[0][1],
            "alignment_delta":row["delta"],"sampled_pairs":len(pairs) if changed else None,
            "original_pair_count":total,"stages":result}


def run(paired, paired_sha, spec_path, spec_sha, legacy_direct=()):
    report=pinned(paired,paired_sha)
    spec=pinned(spec_path,spec_sha)
    require(report["schema"]==PAIRED_SCHEMA and report["qualification_claim"] is False,
            "invalid paired diagnostic report")
    rows=[r for r in report["rows"] if r["status"]=="paired"]
    ids=[r["id"] for r in rows]
    require(len(rows)==report["paired"] and len(ids)==len(set(ids))
            and set(ids)<=ROSTER
            and set(spec["cases"])=={"physical-canary-"+a for a in ROSTER},
            "paired or original physical roster differs")
    campaigns={}
    for name in ("incumbent","experiment"):
        campaigns[name]=[b for root,pin in report[name+"_campaign_pins"]
                         for b in campaign_batches(Path(root),pin,report[name+"_image"],
                                                   report[name+"_commit"])]
    recorded=report.get("incumbent_batch_pins")
    require(recorded is None or not legacy_direct, "legacy direct pins conflict with paired report")
    direct=recorded if recorded is not None else legacy_direct
    for root,pin in direct:
        path=Path(root)
        require(core.sha(path/"results.jsonl")==pin and path.resolve()==path,
                "direct incumbent batch ledger differs")
        campaigns["incumbent"].append(path)
    result=[]
    for row in rows:
        result.append(compare_case(report,row,spec,campaigns))
        print("P0_FINAL_READ_COMPARISON",row["id"],
              ",".join(r["status"] for r in result[-1]["stages"].values()),flush=True)
    require(all(core.sha(Path(root)/"results.jsonl")==pin for root,pin in direct)
            and pinned(paired,paired_sha)==report and pinned(spec_path,spec_sha)==spec,
            "paired diagnostic inputs changed")
    return {"schema":SCHEMA,"paired_report_sha256":paired_sha,
            "physical_spec_sha256":spec_sha,"incumbent_direct_batch_pins":direct,"incumbent_image":report["incumbent_image"],
            "experiment_image":report["experiment_image"],"implementation":core.code_identity(),
            "pairs":len(rows),"qualification_claim":False,
            "interpretation":"Final read agreement is a diagnostic, not a replacement qualification rule.",
            "rows":result}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--paired",type=Path,required=True)
    p.add_argument("--paired-sha256",required=True)
    p.add_argument("--physical-spec",type=Path,required=True)
    p.add_argument("--physical-spec-sha256",required=True)
    p.add_argument("--legacy-incumbent-batch",action="append",nargs=2,default=[])
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    report=run(a.paired,a.paired_sha256,a.physical_spec,a.physical_spec_sha256,a.legacy_incumbent_batch)
    with a.out.open("x") as stream:
        json.dump(report,stream,sort_keys=True,indent=2,allow_nan=False)
        stream.write("\n")


if __name__=="__main__":
    main()
