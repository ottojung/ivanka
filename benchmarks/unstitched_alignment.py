"""Prospective read-supported multi-truth evaluation, before either stitcher.

This is an independent diagnostic revision; missing reports never substitute
final consensus or raw assembly. Activate only after a cohort-wide evidence
audit and scientific validation. All truth use is post-execution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re

from benchmarks import mixture_alignment as m
from benchmarks.expanded.score import reference_truths, score_sequences
from benchmarks.uncovered_consensus import whole_seed_rows
from benchmarks.compressed_tables import find_table, logical_digest, open_table
from benchmarks.retention_policy import UNSTITCHED_SCORING
from benchmarks.weighted_alignment import _rows

REVISION="unstitched_multitruth_read_supported_v1"
FAMILIES=m.RELATED|m.UNRELATED
REQUIRED=frozenset(("unstitched_conseq.csv","unstitched_conseq_all.csv",
                    "unstitched_nuc_details.csv","unstitched_insertions.csv"))
NUMBERED=re.compile(r"[1-9][0-9]*-")
COUNT_FIELDS={"seed","genome.pos","q-cutoff","A","C","G","T","del","coverage"}
INSERT_FIELDS={"seed","ref_genome_pos","mixture_cutoff","insertion"}


def numbered_hiv(seed):
    """Retain path identity; do not pool overlapping copies of the same reads."""
    return seed if NUMBERED.match(seed) and m.checked_seed(seed) is not None else None


def required(manifest,truth_path):
    panel=reference_truths(manifest,truth_path)
    if len(panel)<2:
        return False
    if len(panel)!=2 or manifest["family"] not in FAMILIES:
        raise ValueError("unknown multi-truth evaluation model")
    return True


def read_bound(folder,name,pin=None):
    # Root collated report wins consistently, exactly as the original
    # terminal sealer. Never search arbitrary directories or switch to a
    # different report just because a requested digest differs.
    path=find_table(folder/name,folder/"scratch"/name,folder/("scratch_"+name))
    if path is None:
        raise FileNotFoundError(name)
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("symlinked unstitched evidence")
    digest,size=logical_digest(path)
    if pin is not None and pin!=digest:
        raise ValueError("unstitched evidence digest differs: "+name)
    with open_table(path,newline="") as stream:
        raw=stream.read().encode()
    if len(raw)!=size or hashlib.sha256(raw).hexdigest()!=digest:
        raise ValueError("unstitched evidence changed during read")
    return path,raw,digest


def read_max(raw,*,uncovered):
    rows=whole_seed_rows(raw,uncovered=uncovered)
    # G2P is separately computed before the assembly and not evidence
    # produced by an assembler. Only the numbered contig paths count.
    return [seq for (_,name,q),(_,seq) in rows.items()
            if NUMBERED.match(name) and q=="15"]


def evidence_pins(folder,expected_covered,*,source_hashes=None):
    """Return original sealed table pins only when exact receipt is bound."""
    folder=Path(folder)
    seal=folder/"terminal_evidence.json"
    if not seal.is_file():
        return {}
    side=folder/"terminal_evidence.json.sha256"
    if seal.is_symlink() or side.is_symlink() or hashlib.sha256(seal.read_bytes()).hexdigest()!=side.read_text().strip():
        raise ValueError("terminal seal drift")
    doc=json.loads(seal.read_bytes())
    if not doc.get("sealed") or doc.get("schema")!="ivanka.retention.terminal.v1":
        raise ValueError("invalid terminal receipt")
    outputs=doc["metrics"]["outputs"]
    if outputs["conseq.csv"]["sha256"]!=expected_covered:
        raise ValueError("terminal final source differs")
    if source_hashes is not None and doc["source_hashes"]!=source_hashes:
        raise ValueError("terminal input source differs")
    return {k:outputs[k]["sha256"] for k in UNSTITCHED_SCORING
            if outputs.get(k,{}).get("sha256") is not None}


def evaluate(folder,manifest,truth_path,*,final_pin,table_pins=None):
    """Read the original unstitched outputs; never run assembly or MiCall.

    Related HIV strains: count-supported allele unions across individually
    numbered contig paths, without summing duplicate multi-mapping depth.
    Unrelated viruses: existing length-balanced independent truth scores.
    The 100x clinical threshold still applies per path; uncovered is depth 1.
    """
    folder,truth_path=Path(folder),Path(truth_path)
    if not required(manifest,truth_path):
        raise ValueError("single truth: retain final scoring")
    truth_sha=hashlib.sha256(truth_path.read_bytes()).hexdigest()
    if manifest["sha256"][manifest["hidden_truth_file"]]!=truth_sha:
        raise ValueError("truth digest differs")
    _,_,final_sha=read_bound(folder,"conseq.csv",final_pin)
    pins=table_pins or {}
    files={}; raw={}; paths={}
    names=REQUIRED if manifest["family"] in m.RELATED else frozenset(("unstitched_conseq.csv","unstitched_conseq_all.csv"))
    for name in sorted(names):
        path,content,digest=read_bound(folder,name,pins.get(name))
        files[name]=digest;raw[name]=content;paths[name]=path
    covered=read_max(raw["unstitched_conseq.csv"],uncovered=False)
    uncovered=read_max(raw["unstitched_conseq_all.csv"],uncovered=True)
    result={"revision":REVISION,"final_source_sha256":final_sha,"truth_sha256":truth_sha,
            "source_sha256":files,"source_provenance":{n:"pinned" if n in pins else "retained_sibling_snapshot" for n in files},
            "covered_paths":len(covered),"uncovered_paths":len(uncovered),
            "qualification_claim":False}
    if manifest["family"] in m.RELATED:
        ref=m.hxb2()
        profile=m.truth_profile(*(s for _,s in reference_truths(manifest,truth_path)),ref)
        counts,digest=_rows(paths["unstitched_nuc_details.csv"],COUNT_FIELDS)
        if digest!=files["unstitched_nuc_details.csv"]:
            raise ValueError("count table changed")
        ins,digest=_rows(paths["unstitched_insertions.csv"],INSERT_FIELDS)
        if digest!=files["unstitched_insertions.csv"]:
            raise ValueError("insertion table changed")
        best,conflicts=m.read_counts(counts,len(ref),seed_key=numbered_hiv)
        inserts,ic=m.read_insertions(ins,len(ref),seed_key=numbered_hiv)
        result.update(coordinate_sha256=m.HXB2_SHA,overlap_tied_conflicts=len(conflicts),
                      insertion_overlap_conflicts=ic,allele_cutoff=.1,
                      uncovered_insertion_sequence_scope="covered_only")
        for name,depth in (("covered",100),("uncovered",1)):
            result[name]=m.score(profile,m.stage_calls(best,conflicts,depth),inserts)
    else:
        for name,seqs in (("covered",covered),("uncovered",uncovered)):
            scores=score_sequences(manifest,truth_path,seqs)
            result[name]={k:scores[k] for k in ("score","per_truth")}
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--final-sha256",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    raw=a.manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
        raise ValueError("manifest digest differs")
    manifest=json.loads(raw)
    truth=a.manifest.parent/manifest["hidden_truth_file"]
    proof=evaluate(a.folder,manifest,truth,final_pin=a.final_sha256,
                   table_pins=evidence_pins(a.folder,a.final_sha256))
    with a.out.open("x") as f:
        json.dump(proof,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main()
