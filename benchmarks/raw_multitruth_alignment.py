"""Post-execution raw assembly alignment.

Only the exclusive multi-truth revision changes the default benchmark
alignment. Single-truth and physical results are separate display metrics.
No stitching, read mapping or truth at assembly time; receipts stay intact.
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
from benchmarks.raw_csv_contract import contract

REVISION="raw_multitruth_exclusive_alignment_v1"
SINGLE_REVISION="raw_singletruth_alignment_v1"
PHYSICAL_REVISION="raw_reference_panel_alignment_v1"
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
    if len(truths) not in (1,2):
        raise ValueError("raw score requires one or two qualifying truths")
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
    return {"revision":REVISION if len(truths)==2 else SINGLE_REVISION,"score":float(total*10000/len(truths)),
            "per_truth":per,"unique_contigs":len(contigs),"input_contigs":len(assembled)}


COUNT_LOGS=("podman.log","stderr.log","stdout.log","podman.stderr.log","podman.stdout.log")


def csv_source(folder, *, pins=None, prefix_image=None):
    """Founder-approved historical proxy; never claim it is native FASTA.

    Compare collated and scratch sequence multisets modulo orientation.
    An audited exact MiCall image and a surviving native contig count
    permit taking the assembler-only prefix before merged-read records.
    Without a count the entire pre-stitch table is accepted as the best
    surviving proxy. Unknown image and short CSV mismatches fail closed.
    """
    candidates = [folder/n for n in ("unstitched_contigs.csv",
                   "scratch_unstitched_contigs.csv", "scratch/unstitched_contigs.csv")]
    copies = []
    evidence = {}
    counts = set()
    count_logs = {}
    for name in COUNT_LOGS:
        p = folder/name
        if p.is_file() and not p.is_symlink():
            payload=p.read_bytes()
            observed={int(x) for x in re.findall(
                r"micall\.core\.denovo\.denovo\(\): Assembled (\d+) contigs",
                payload.decode(errors="replace"))}
            if observed:
                sha=hashlib.sha256(payload).hexdigest()
                if (pins or {}).get(name,sha)!=sha or hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
                    raise ValueError("native count log digest differs")
                counts.update(observed)
                count_logs[name]=sha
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
        sample_names=set()
        for row in reader:
            if "sample" in row:
                sample_names.add(row["sample"])
            seq = row.get("contig")
            if None in row or not seq or not re.fullmatch(r"[ACGTRYSWKMBDHVNacgtryswkmbdhvn]+",seq):
                raise ValueError("invalid unstitched CSV sequence")
            seq=seq.upper()
            sequences.append(min(seq,reverse_complement(seq)))
        if len(sample_names)>1 or None in sample_names or "" in sample_names:
            raise ValueError("unstitched CSV contains multiple or unnamed samples")
        extra = {}
        provenance = "historical_csv_count_matched" if count is not None else "historical_csv_proxy"
        if count is not None and count!=len(sequences):
            proof=contract(prefix_image)
            if (proof is None or count>len(sequences)
                    or reader.fieldnames not in (["ref","match","group_ref","contig"],
                        ["sample","ref","match","group_ref","contig"])):
                raise ValueError("unstitched CSV includes different number of contigs")
            extra={"csv_row_count":len(sequences),"count_logs":count_logs,
                   "prefix_contract":proof}
            provenance="historical_csv_native_prefix"
            sequences=sequences[:count]
        if hashlib.sha256(p.read_bytes()).hexdigest()!=sha:
            raise ValueError("unstitched CSV changed during read")
        copies.append(sorted(sequences))
        evidence[key]={"sha256":sha, "provenance":provenance,
                       "original_contig_count":count,**extra}
    if not copies:
        raise FileNotFoundError("raw FASTA and unstitched CSV unavailable")
    if any(x!=copies[0] for x in copies[1:]):
        raise ValueError("conflicting unstitched CSV copies")
    return copies[0],evidence


def raw_source(folder,*,pins=None,prefix_image=None):
    """Prefer pure assembler FASTA; use approved historical CSV if absent.

    If several known copies survive, their sequence multisets must agree
    modulo reverse complement (headers and order may differ); never select
    by the resulting score. Each file still has its own exact digest check.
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
        return csv_source(folder,pins=pins,prefix_image=prefix_image)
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
    # Preserve multiplicity: distinct() would hide missing duplicate records.
    # The raw score already treats strand orientation as immaterial.
    canonical = [sorted(min(s, reverse_complement(s)) for s in seqs)
                 for seqs in copies]
    if any(s != canonical[0] for s in canonical[1:]):
        raise ValueError("conflicting raw assembly copies")
    # Stage inspection should use the pinned orientation when available.
    first_pinned = next((i for i, src in enumerate(evidence.values())
                         if src["provenance"] == "pinned"), 0)
    return copies[first_pinned],evidence


def evaluate(folder,manifest,truth_path,*,pins=None,diagnostic=False,prefix_image=None):
    truth_path=Path(truth_path)
    truth_sha=hashlib.sha256(truth_path.read_bytes()).hexdigest()
    if manifest["sha256"][manifest["hidden_truth_file"]]!=truth_sha:
        raise ValueError("truth digest differs")
    panel=reference_truths(manifest,truth_path)
    if hashlib.sha256(truth_path.read_bytes()).hexdigest()!=truth_sha:
        raise ValueError("truth changed during read")
    expected=2 if manifest.get("family") in FAMILIES else 1
    if len(panel)<2 and not diagnostic:
        raise ValueError("single qualifying truth retains final MiCall scoring")
    if len(panel)!=expected or len(panel) not in (1,2):
        raise ValueError("unreviewed synthetic truth roster")
    assembled,sources=raw_source(Path(folder),pins=pins,prefix_image=prefix_image)
    return {**score_panel(panel,assembled),"truth_sha256":truth_sha,"raw_sources":sources,
            "qualification_claim":False}


def evaluate_physical(folder,panel,*,pins=None,prefix_image=None):
    """Same fixed-panel local alignment as the physical final score.

    Consider all distinct raw contigs, but take one maximum rather than
    summing repeat/overlap contributions or guessing the number of strains.
    Physical data have no known generating genome.
    """
    from benchmarks.reference_panel import panel_sha256
    from benchmarks.uncovered_scoring import physical_alignment
    from benchmarks.assembler_bench.current_inputs import PANEL
    if panel_sha256(panel)!=PANEL:
        raise ValueError("physical reference panel drift")
    assembled,sources=raw_source(Path(folder),pins=pins,prefix_image=prefix_image)
    contigs=distinct(assembled)
    best=physical_alignment(contigs,panel)
    ordered=sorted(contigs,key=len,reverse=True)
    winner=ordered[best["contig_index"]] if contigs else None
    name=best.get("reference")
    return {"revision":PHYSICAL_REVISION,"score":best["score"],
            "reference_panel_sha256":PANEL,"reference":name,
            "reference_length":len(dict(panel)[name]) if name else 0,
            "best_contig_length":len(winner) if winner else 0,
            "best_contig_sha256":hashlib.sha256(winner.encode()).hexdigest() if winner else None,
            "input_contigs":len(assembled),"unique_contigs":len(contigs),
            "raw_sources":sources,"qualification_claim":False}


def terminal_pins(folder, *, covered, source_hashes=None, diagnostic_sha256=None,
                  receipt_sha256=None, indexed_source=None):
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
        # Only current indexed PX jobs can use the shared retry verifier.
        # No old failure pin describes the raw output of the successful retry.
        if (indexed_source is not None and source_hashes is None
                and diagnostic_sha256 is None and receipt_sha256 is not None
                and indexed_source["receipt_file_sha256"] == receipt_sha256
                and indexed_source["covered_sha256"] == covered):
            from benchmarks.assembler_bench.uncovered_extended import verify_prior_failure_seal
            verify_prior_failure_seal(folder, indexed_source, seal)
            return {}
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
    revision=proof.get("revision")
    if revision not in (REVISION,SINGLE_REVISION,PHYSICAL_REVISION):
        raise ValueError("invalid raw revision")
    if revision!=PHYSICAL_REVISION and not hex64(proof.get("truth_sha256")):
        raise ValueError("invalid raw truth binding")
    if not isinstance(proof.get("raw_sources"),dict) or not proof["raw_sources"]:
        raise ValueError("missing raw source evidence")
    for name,src in proof["raw_sources"].items():
        if not hex64(src.get("sha256")):
            raise ValueError("invalid raw source digest")
        provenance=src.get("provenance")
        if re.fullmatch(r"(?:scratch/)?(?:scratch_)?unstitched_contigs\.csv",name):
            count=src.get("original_contig_count")
            if not ((provenance=="historical_csv_count_matched" and type(count) is int and count==proof.get("input_contigs"))
                    or (provenance=="historical_csv_proxy" and count is None)
                    or (provenance=="historical_csv_native_prefix"
                        and type(count) is int and count==proof.get("input_contigs")
                        and type(src.get("csv_row_count")) is int and src["csv_row_count"]>count
                        and isinstance(src.get("prefix_contract"),dict)
                        and src["prefix_contract"]==contract(src["prefix_contract"].get("image_sha256"))
                        and isinstance(src.get("count_logs"),dict) and src["count_logs"]
                        and all(n in COUNT_LOGS and hex64(h) for n,h in src["count_logs"].items()))):
                raise ValueError("invalid historical CSV evidence")
        elif (not re.fullmatch(r"(?:scratch/)?(?:(?:scratch_)?unstitched_contigs\.fasta|assembly_[A-Za-z0-9_.-]+/contigs\.fasta)",name)
                or provenance not in ("pinned","retained_sibling_snapshot")):
            raise ValueError("invalid raw source evidence")
    if (type(proof.get("unique_contigs")) is not int or type(proof.get("input_contigs")) is not int
            or not 0<=proof["unique_contigs"]<=proof["input_contigs"]):
        raise ValueError("invalid raw contig counts")
    if revision==PHYSICAL_REVISION:
        from benchmarks.assembler_bench.current_inputs import PANEL
        score=proof.get("score")
        length=proof.get("reference_length")
        contig=proof.get("best_contig_length")
        present=proof["unique_contigs"]>0
        if (proof.get("reference_panel_sha256")!=PANEL
                or type(score) not in (int,float) or not math.isfinite(score)
                or type(length) is not int or type(contig) is not int
                or score!=int(score) or not 0<=score<=min(length,contig)
                or (present and (not isinstance(proof.get("reference"),str)
                    or not proof["reference"] or length<=0 or contig<=0
                    or not hex64(proof.get("best_contig_sha256"))))
                or (not present and (length!=0 or contig!=0
                    or proof.get("reference") is not None
                    or proof.get("best_contig_sha256") is not None))):
            raise ValueError("invalid physical raw score")
        return
    rows=proof["per_truth"]
    if len(rows)!=(2 if revision==REVISION else 1):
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
