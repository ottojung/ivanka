"""Length-balanced, strain-exclusive local alignment of raw assembler FASTA.

Only synthetic cases with multiple qualifying generating truths use this
revision. No stitching, reference selection, read mapping or truth at
assembly time. This independent scorer does not mutate historical receipts.
"""
import argparse
import csv
import io
import re
from fractions import Fraction
import hashlib
import json
from pathlib import Path

from benchmarks.expanded.score import reference_truths, read_fasta, reverse_complement
from benchmarks.reference_panel import best_panel_alignment

REVISION="raw_multitruth_exclusive_alignment_v1"
RAW_NAME="unstitched_contigs.fasta"
# Fixed v4 canonical synthetic generator roster (112 of 464 cases).
FAMILIES=frozenset(("equal_strains","minority_30pct","complex_mixture",
                    "hcv_hiv_15pct","hcv_hiv_30pct","hcv_v3_15pct","hcv_v3_30pct"))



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


def csv_source(folder, *, pins=None):
    """Founder-approved historical proxy; never claim it is native FASTA.

    Compare collated and scratch sequence multisets modulo orientation.
    When an original contig count survives, reject a different CSV count
    (merged-read records may be present). Without a count the entire
    pre-stitch table is accepted as the best surviving proxy.
    """
    candidates = [folder/n for n in ("unstitched_contigs.csv",
                   "scratch_unstitched_contigs.csv", "scratch/unstitched_contigs.csv")]
    copies = []
    evidence = {}
    counts = set()
    for name in ("podman.log", "stderr.log", "stdout.log", "podman.stderr.log", "podman.stdout.log"):
        p = folder/name
        if p.is_file() and not p.is_symlink():
            counts.update(int(x) for x in re.findall(
                r"micall\.core\.denovo\.denovo\(\): Assembled (\d+) contigs",
                p.read_text(errors="replace")))
    if len(counts)>1:
        raise ValueError("conflicting original assembly counts")
    count = next(iter(counts), None)
    for p in candidates:
        if not p.exists() and not p.is_symlink():
            continue
        if p.is_symlink() or not p.is_file() or p.resolve()!=p:
            raise ValueError("unsafe unstitched CSV")
        data = p.read_bytes()
        sha = hashlib.sha256(data).hexdigest()
        key = str(p.relative_to(folder))
        pin = (pins or {}).get(key)
        if pin is not None and pin!=sha:
            raise ValueError("unstitched CSV digest differs")
        reader = csv.DictReader(io.StringIO(data.decode("utf-8"), newline=""), strict=True)
        if not reader.fieldnames or "contig" not in reader.fieldnames:
            raise ValueError("missing unstitched contig column")
        sequences = []
        for row in reader:
            seq = row.get("contig")
            if None in row or not seq or not re.fullmatch(r"[ACGTRYSWKMBDHVNacgtryswkmbdhvn]+",seq):
                raise ValueError("invalid unstitched CSV sequence")
            seq=seq.upper()
            sequences.append(min(seq,reverse_complement(seq)))
        if count is not None and count!=len(sequences):
            raise ValueError("unstitched CSV includes different number of contigs")
        if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
            raise ValueError("unstitched CSV changed during read")
        copies.append(sorted(sequences))
        evidence[key]={"sha256":sha, "provenance":"historical_csv_count_matched" if count is not None else "historical_csv_proxy",
                       "original_contig_count":count}
    if not copies:
        raise FileNotFoundError("raw FASTA and unstitched CSV unavailable")
    if any(x!=copies[0] for x in copies[1:]):
        raise ValueError("conflicting unstitched CSV copies")
    return copies[0],evidence


def raw_source(folder,*,pins=None):
    """Prefer pure assembler FASTA; use approved historical CSV if absent.

    If several known copies survive, their sequence multisets must agree
    (headers and order may differ); never select by the resulting score.
    """
    folder=Path(folder)
    if folder.is_symlink() or folder.resolve()!=folder:
        raise ValueError("unsafe raw output directory")
    candidates=[]
    retained_scratch=folder/("scratch_"+RAW_NAME)
    if retained_scratch.exists() or retained_scratch.is_symlink():
        candidates.append(retained_scratch)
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
        return csv_source(folder,pins=pins)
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
    if len(panel)!=2 or manifest.get("family") not in FAMILIES:
        raise ValueError("unreviewed multi-truth roster")
    assembled,sources=raw_source(Path(folder),pins=pins)
    return {**score_panel(panel,assembled),"truth_sha256":truth_sha,"raw_sources":sources,
            "qualification_claim":False}


def terminal_pins(folder, *, covered, source_hashes=None, diagnostic_sha256=None, receipt_sha256=None):
    """Bind native and copied FASTA digests to an already verified arm."""
    folder=Path(folder)
    path=folder/"terminal_evidence.json"
    if not path.exists() and not path.is_symlink():
        return {}
    side=folder/"terminal_evidence.json.sha256"
    if path.is_symlink() or side.is_symlink():
        raise ValueError("unsafe raw terminal seal")
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=side.read_text().strip():
        raise ValueError("raw terminal seal differs")
    seal=json.loads(raw)
    if seal.get("sealed") is not True or seal.get("schema")!="ivanka.retention.terminal.v1":
        raise ValueError("invalid raw terminal seal")
    binding=seal["source_hashes"]
    if source_hashes is not None:
        matches=binding==source_hashes
    elif diagnostic_sha256 is not None:
        matches=binding.get("diagnostic_sha256")==diagnostic_sha256
    elif receipt_sha256 is not None:
        matches=binding.get("receipt")==receipt_sha256
    else:
        raise ValueError("missing raw source binding")
    if not matches:
        raise ValueError("raw terminal source differs")
    outputs=seal["metrics"]["outputs"]
    if outputs["conseq.csv"]["sha256"]!=covered:
        raise ValueError("raw terminal final binding differs")
    pins=dict(seal.get("native_outputs",{}))
    if outputs.get(RAW_NAME,{}).get("sha256"):
        pins[RAW_NAME]=outputs[RAW_NAME]["sha256"]
    for name in ("unstitched_contigs.csv","scratch_unstitched_contigs.csv","scratch/unstitched_contigs.csv"):
        if outputs.get(name,{}).get("sha256"):
            pins[name]=outputs[name]["sha256"]
    return pins


def validate_result(proof):
    """Check exact public score arithmetic and distinct-contig assignment."""
    import math
    import re
    def hex64(x):
        return isinstance(x,str) and re.fullmatch(r"[0-9a-f]{64}",x) is not None
    if proof.get("revision")!=REVISION or not hex64(proof.get("truth_sha256")):
        raise ValueError("invalid raw revision or truth binding")
    if not isinstance(proof.get("raw_sources"),dict) or not proof["raw_sources"]:
        raise ValueError("missing raw source evidence")
    for name,src in proof["raw_sources"].items():
        if not hex64(src.get("sha256")):
            raise ValueError("invalid raw source digest")
        provenance=src.get("provenance")
        if re.fullmatch(r"(?:scratch/)?(?:scratch_)?unstitched_contigs\.csv",name):
            count=src.get("original_contig_count")
            if not ((provenance=="historical_csv_count_matched" and type(count) is int and count==proof.get("input_contigs"))
                    or (provenance=="historical_csv_proxy" and count is None)):
                raise ValueError("invalid historical CSV evidence")
        elif (not re.fullmatch(r"(?:scratch/)?(?:(?:scratch_)?unstitched_contigs\.fasta|assembly_[A-Za-z0-9_.-]+/contigs\.fasta)",name)
                or provenance not in ("pinned","retained_sibling_snapshot")):
            raise ValueError("invalid raw source evidence")
    if (type(proof.get("unique_contigs")) is not int or type(proof.get("input_contigs")) is not int
            or not 0<=proof["unique_contigs"]<=proof["input_contigs"]):
        raise ValueError("invalid raw contig counts")
    rows=proof["per_truth"]
    if len(rows)!=2:
        raise ValueError("invalid raw truth count")
    fractions=[]; assigned=set()
    for name,x in rows.items():
        if (not re.fullmatch(r"truth_[0-9]+",name) or not hex64(x.get("truth_sha256"))
                or type(x.get("length")) is not int or type(x.get("score")) is not int
                or not 0<=x["score"]<=x["length"] or x["length"]<=0
                or x.get("fraction")!=x["score"]/x["length"]):
            raise ValueError("invalid raw truth arithmetic")
        c=x.get("contig_sha256")
        if c is None:
            if x["score"]!=0:raise ValueError("unmatched raw truth has score")
        elif not hex64(c) or c in assigned or x["score"]==0:
            raise ValueError("raw contig reused or invalid")
        else:assigned.add(c)
        fractions.append(Fraction(x["score"],x["length"]))
    score=proof.get("score")
    if (len(assigned)>proof["unique_contigs"] or type(score) not in (float,int)
            or not math.isfinite(score) or score!=float(sum(fractions)*10000/len(rows))):
        raise ValueError("invalid raw combined score")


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
