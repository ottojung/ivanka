"""Source-bound raw-pair evidence for current vs archived P0 consensuses.

Independent diagnostic only: read the exact original FASTQs and verified
whole-seed MAX results. No reference-based assembly or score modification.
Raw pairs are observations, not independent physical molecules.
"""
import argparse
import json
from pathlib import Path

from benchmarks.p2_archived_physical import bound_archive
from .p0_candidate_comparison import archive_index, pinned
from .p0_physical_evidence import batch_rows, read_json, read_rows
from .p1_full464_controller import sha256
from .p1_physical_score import score_final_max
from .paired_reconstruction_support import authenticated

SCHEMA = "ivanka.p0.paired-raw-support.v1"


def read_paths(batch, case, hashes, *, physical_spec=None, spec_sha256=None):
    """Use explicitly pinned original inputs when disposable staging is gone."""
    mates = ("reads/R1.fastq.gz", "reads/R2.fastq.gz")
    if (physical_spec is None) != (spec_sha256 is None):
        raise ValueError("physical source spec and digest must be supplied together")
    if physical_spec is not None:
        spec = read_json(pinned(Path(physical_spec), spec_sha256))
        entry = spec["cases"][case]
        if [entry[m+"_sha256"] for m in ("r1","r2")] != [hashes[m] for m in mates]:
            raise ValueError("physical source spec differs from original read evidence")
        paths = [Path(entry["reads_dir"])/entry[m] for m in ("r1","r2")]
        return paths, {"kind":"pinned_original_spec","sha256":spec_sha256}
    staged = batch/"physical-inputs"/case
    source = read_json(staged/"manifest.json")
    if (source["id"] != case or source["sha256"] != hashes
            or source["hidden_truth_file"] is not None):
        raise ValueError("original read evidence differs")
    return [staged/m for m in mates], {"kind":"staged_manifest",
                                       "sha256":sha256(staged/"manifest.json")}


def audit_batch(batch, image, commit, archive, plan, index, frozen, *,
                k=31, minimum_quality=20, scorer=score_final_max, audit=authenticated,
                physical_spec=None, spec_sha256=None):
    batch = Path(batch)
    if batch.resolve() != batch:
        raise ValueError("batch path must be canonical")
    rows = read_rows(batch/"results.jsonl")
    if len(rows) != 1:
        raise ValueError("raw support audit requires singleton batch")
    row = rows[0]
    validated = list(batch_rows(batch,image,commit,scorer=scorer))
    if len(validated) != 1:
        raise ValueError("batch lacks exact terminal result")
    alias, fingerprint, candidate = validated[0]
    if candidate["status"] != "success":
        raise ValueError("raw comparison requires a successful current arm")
    original,witness,entry,key = index[fingerprint]
    old_folder = archive/"physical-cases"/key
    if old_folder.resolve()!=old_folder:
        raise ValueError("unsafe archive folder")
    checkpoint = frozen/"phase-real198/ivanka/checkpoints"/(key+".json")
    old = bound_archive(old_folder,entry,original,witness,plan,checkpoint)
    if scorer(old_folder) != (old["score"],old["conseq_sha256"]):
        raise ValueError("archived score readback differs")
    current_folder = batch/row["case_id"]
    hashes = row["case_hashes"]
    if (set(hashes) != {"reads/R1.fastq.gz","reads/R2.fastq.gz"}
            or [hashes[n] for n in ("reads/R1.fastq.gz","reads/R2.fastq.gz")]
               != [item["sha256"] for item in witness]):
        raise ValueError("original read evidence differs")
    mates, source = read_paths(batch,row["case_id"],hashes,
                               physical_spec=physical_spec,spec_sha256=spec_sha256)
    paths = {"left_consensus":current_folder/"conseq.csv",
             "right_consensus":old_folder/"conseq.csv",
             "read1":mates[0],"read2":mates[1]}
    pins = {"left_consensus":candidate["output_sha256"]["conseq.csv"],
            "right_consensus":old["conseq_sha256"],
            "read1":hashes["reads/R1.fastq.gz"],"read2":hashes["reads/R2.fastq.gz"]}
    if any(p.resolve()!=p for p in paths.values()):
        raise ValueError("raw evidence path is not canonical")
    proof = audit(paths,pins,k=k,minimum_quality=minimum_quality)
    return {"alias":alias,"input_fingerprint":fingerprint,
            "current_covered":candidate["score"],"archived_covered":old["score"],
            "current_case_sha256":sha256(current_folder/"case.json"),
            "archived_receipt_sha256":old["receipt_sha256"],
            "raw_support":proof,"read_source":source,"qualification_claim":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("archive","frozen","out"):
        p.add_argument("--"+name,type=Path,required=True)
    for name in ("archive-plan-sha256","original-ledger-sha256","input-witness-sha256",
                 "image","commit"):
        p.add_argument("--"+name,required=True)
    p.add_argument("--batch",action="append",type=Path,required=True)
    p.add_argument("--k",type=int,default=31)
    p.add_argument("--minimum-quality",type=int,default=20)
    p.add_argument("--physical-spec",type=Path)
    p.add_argument("--physical-spec-sha256")
    a=p.parse_args()
    plan,index=archive_index(a.archive,a.archive_plan_sha256,a.frozen,
                             a.original_ledger_sha256,a.input_witness_sha256)
    rows=[]
    seen=set()
    for batch in a.batch:
        result=audit_batch(batch,a.image,a.commit,a.archive,plan,index,a.frozen,
                           k=a.k,minimum_quality=a.minimum_quality,
                           physical_spec=a.physical_spec,spec_sha256=a.physical_spec_sha256)
        if result["alias"] in seen:
            raise ValueError("duplicate physical alias")
        seen.add(result["alias"])
        rows.append(result)
        s=result["raw_support"]
        print(result["alias"],"current exclusive",s["left"]["distinct_exclusive"],
              "archived exclusive",s["right"]["distinct_exclusive"],flush=True)
    with a.out.open("x") as f:
        json.dump({"schema":SCHEMA,"current_commit":a.commit,"current_image":a.image,
                   "archived_commit":plan["candidate_rust_commit"],
                   "archived_image":plan["candidate_image_id"],
                   "archive_plan_sha256":a.archive_plan_sha256,
                   "original_ledger_sha256":a.original_ledger_sha256,
                   "input_witness_sha256":a.input_witness_sha256,
                   "rows":rows,"qualification_claim":False},f,sort_keys=True,indent=2)
        f.write("\n")


if __name__=="__main__":
    main()
