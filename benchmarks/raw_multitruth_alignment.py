"""Length-balanced, strain-exclusive local alignment of raw assembler FASTA.

Only synthetic cases with multiple qualifying generating truths use this
revision. No stitching, reference selection, read mapping or truth at
assembly time. This independent scorer does not mutate historical receipts.
"""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from benchmarks.expanded.score import reference_truths, read_fasta, reverse_complement
from benchmarks.reference_panel import best_panel_alignment

REVISION="raw_multitruth_exclusive_alignment_v1"
RAW_NAME="unstitched_contigs.fasta"


def distinct(sequences):
    """Duplicates, including reverse complements, are not extra genomes."""
    return sorted({min(s,reverse_complement(s)) for s in sequences})


def score_panel(truths, assembled):
    """Each unique contig can serve at most one of its best-fitting truths.

    Optimize the sum of normalized local alignment scores. Dynamic
    programming over the small truth panel handles exact ties without
    arbitrarily favoring truth order. Empty slots contribute zero.
    """
    if len(truths)<2:
        raise ValueError("raw multi-truth score requires multiple truths")
    truths=tuple(sorted(truths))
    if len({name for name,_ in truths})!=len(truths) or any(not s for _,s in truths):
        raise ValueError("invalid truth panel")
    if len({min(s,reverse_complement(s)) for _,s in truths})!=len(truths):
        raise ValueError("indistinguishable generating truths")
    contigs=distinct(assembled)
    # mask -> (exact sum of fractions, tuple of (truth index, contig index, score))
    states={0:(Fraction(0),())}
    for i,contig in enumerate(contigs):
        points=[]
        for name,truth in truths:
            raw=best_panel_alignment([contig],[(name,truth)])["score"]
            if not 0<=raw<=len(truth) or raw!=int(raw):
                raise ValueError("invalid raw local alignment")
            points.append(int(raw))
        values=[Fraction(x,len(s)) for x,(_,s) in zip(points,truths,strict=True)]
        best=max(values)
        if not best:
            continue
        nxt=dict(states)
        for mask,(total,assignment) in states.items():
            for j,value in enumerate(values):
                if value!=best or mask&(1<<j):
                    continue
                newmask=mask|(1<<j)
                candidate=(total+value,assignment+((j,i,points[j]),))
                if newmask not in nxt or candidate[0]>nxt[newmask][0]:
                    nxt[newmask]=candidate
        states=nxt
    total,assignment=max(states.values(),key=lambda x:x[0])
    chosen={j:(i,raw) for j,i,raw in assignment}
    per={}
    for j,(name,truth) in enumerate(truths):
        i,raw=chosen.get(j,(None,0))
        per[name]={"score":raw,"length":len(truth),"fraction":raw/len(truth),
                   "truth_sha256":hashlib.sha256(truth.encode()).hexdigest(),
                   "contig_sha256":None if i is None else hashlib.sha256(contigs[i].encode()).hexdigest()}
    return {"revision":REVISION,"score":float(total*10000/len(truths)),
            "per_truth":per,"unique_contigs":len(contigs),"input_contigs":len(assembled)}


def raw_source(folder,*,pins=None):
    """Accept only pure assembler FASTA, not MiCall's combined contig CSV.

    If several known copies survive, their sequence multisets must agree
    (headers and order may differ); never select by the resulting score.
    """
    folder=Path(folder)
    if folder.is_symlink() or folder.resolve()!=folder:
        raise ValueError("unsafe raw output directory")
    candidates=[]
    for origin in (folder,folder/"scratch"):
        if origin.is_symlink():
            raise ValueError("unsafe scratch directory")
        candidates.extend(p for p in (origin/RAW_NAME,) if p.exists() or p.is_symlink())
        for sub in sorted(origin.glob("assembly_*")):
            if sub.is_symlink():
                raise ValueError("unsafe native assembly directory")
            p=sub/"contigs.fasta"
            if p.exists() or p.is_symlink():candidates.append(p)
    if not candidates:
        raise FileNotFoundError("pure assembler FASTA unavailable")
    copies=[]; evidence={}
    for p in candidates:
        if p.is_symlink() or not p.is_file() or p.resolve()!=p:
            raise ValueError("unsafe raw FASTA")
        key=str(p.relative_to(folder)); logical=key.removeprefix("scratch/")
        sha=hashlib.sha256(p.read_bytes()).hexdigest()
        pin=(pins or {}).get(logical)
        if pin is not None and sha!=pin:
            raise ValueError("raw FASTA digest differs")
        seq=read_fasta(p)
        if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
            raise ValueError("raw FASTA changed during read")
        copies.append(sorted(seq));evidence[key]={"sha256":sha,"provenance":"pinned" if pin else "retained_sibling_snapshot"}
    if any(s!=copies[0] for s in copies[1:]):
        raise ValueError("conflicting raw assembly copies")
    return copies[0],evidence


def evaluate(folder,manifest,truth_path,*,pins=None):
    truth_path=Path(truth_path)
    truth_sha=hashlib.sha256(truth_path.read_bytes()).hexdigest()
    if manifest["sha256"][manifest["hidden_truth_file"]]!=truth_sha:
        raise ValueError("truth digest differs")
    panel=reference_truths(manifest,truth_path)
    if hashlib.sha256(truth_path.read_bytes()).hexdigest()!=truth_sha:
        raise ValueError("truth changed during read")
    if len(panel)<2:
        raise ValueError("single qualifying truth retains final MiCall scoring")
    assembled,sources=raw_source(Path(folder),pins=pins)
    return {**score_panel(panel,assembled),"truth_sha256":truth_sha,"raw_sources":sources,
            "qualification_claim":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--folder",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--manifest-sha256",required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    raw=a.manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=a.manifest_sha256:
        raise ValueError("manifest digest differs")
    manifest=json.loads(raw)
    result=evaluate(a.folder,manifest,a.manifest.parent/manifest["hidden_truth_file"])
    with a.out.open("x") as f:
        json.dump(result,f,sort_keys=True,indent=2);f.write("\n")


if __name__=="__main__":
    main()
