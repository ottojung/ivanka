"""Count-backed mixture alignment of related, abundant synthetic HIV truths.

MiCall's frozen nuc.csv is a coordinate-aligned, unphased nucleotide report.
Project the two known generating sequences onto the same pinned HXB2
coordinate reference, and score the reported allele sets. No evaluator
knowledge enters assembly or remapping. Single-truth and unrelated-target
cases retain their exact existing alignment definition.
"""
from collections import defaultdict
from functools import lru_cache
import hashlib
from pathlib import Path
import re

from benchmarks.expanded.score import reference_truths, read_fasta
from benchmarks.weighted_alignment import _rows
from benchmarks.uncovered_consensus import _table

REVISION = "hxb2_count_mixture_jaccard_v1"
RELATED = frozenset(("equal_strains", "minority_30pct", "complex_mixture"))
UNRELATED = frozenset(("hcv_hiv_15pct", "hcv_hiv_30pct", "hcv_v3_15pct", "hcv_v3_30pct"))
HXB2 = Path(__file__).parent / "expanded/references/K03455.1.fasta"
HXB2_SHA = "47158f89c4c96bbe6690d1b5808b18cbd5768156042c07487c5d8c07ac3d554d"
G2P = "HIV1-CON-XX-Consensus-seed"
# A/C/G/T and explicit deletion are distinct alleles. Zero means no evidence.
BASES = "ACGT-"
BITS = {c:1<<i for i,c in enumerate(BASES)}
IUPAC = {k:v for k,v in zip("ACGTRYSWKMBDHV", (
    "A","C","G","T","AG","CT","CG","AT","GT","AC","CGT","AGT","ACT","ACG"), strict=True)}
# 30 gives exact integer 2*J-1 for all union sizes 1..5.
SCALE = 30
ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUV"


def related(manifest, truth_path):
    truths = reference_truths(manifest, truth_path)
    if len(truths) <= 1:
        return False
    if manifest["family"] in UNRELATED:
        return False
    if len(truths) != 2 or manifest["family"] not in RELATED:
        raise ValueError("unreviewed multi-truth homology model")
    return True


def bits(seq):
    return sum(BITS[b] for b in set(seq))


def points(a, b):
    if not a or not b:
        return -SCALE
    n,d = (a & b).bit_count(), (a | b).bit_count()
    return SCALE*(2*n-d)//d


@lru_cache(maxsize=1)
def hxb2():
    if hashlib.sha256(HXB2.read_bytes()).hexdigest()!=HXB2_SHA:
        raise ValueError("HXB2 coordinate reference drift")
    seq, = read_fasta(HXB2)
    if len(seq)!=9719 or set(seq)-set("ACGT"):
        raise ValueError("invalid HXB2 coordinate reference")
    return seq


def align_strings(a,b):
    """Global truth projection uses the generator's fixed HXB2 gap model."""
    if not a:return "-"*len(b),b
    if not b:return a,"-"*len(a)
    import parasail
    m=parasail.matrix_create("ACGT",2,-1)
    r=parasail.nw_trace_scan_32(a,b,7,1,m)
    if r.saturated:raise ValueError("truth projection saturated")
    q,t=r.traceback.query,r.traceback.ref
    if q.replace("-","")!=a or t.replace("-","")!=b:
        raise ValueError("truth projection traceback differs")
    return q,t


def project(seq, reference):
    if set(seq)-set("ACGT") or set(reference)-set("ACGT"):
        raise ValueError("nonconcrete truth")
    a,b=align_strings(seq,reference)
    pos=0; calls={}; insertions=defaultdict(str)
    for x,y in zip(a,b,strict=True):
        if y=="-":
            insertions[pos]+=x
        else:
            pos+=1;calls[pos]=BITS[x]
    if pos!=len(reference):raise ValueError("coordinate projection incomplete")
    return calls,dict(insertions)


@lru_cache(maxsize=64)
def truth_profile(a,b,reference):
    """Expected unphased sets at reference columns and insertion anchors."""
    a,b=sorted((a,b))
    x,xi=project(a,reference)
    y,yi=project(b,reference)
    core={i:x[i]|y[i] for i in x}
    ins={}
    for i in sorted(xi.keys()|yi.keys()):
        q,t=align_strings(xi.get(i,""),yi.get(i,""))
        ins[i]=tuple(BITS[u]|BITS[v] for u,v in zip(q,t,strict=True))
    length=sum(bool(v&15) for v in core.values())+sum(len(v) for v in ins.values())
    if not length:raise ValueError("empty expected truth profile")
    return core,ins,length


def checked_seed(name):
    # MiCall's landmark reference uses HIV.* -> HXB2. Numbered insertions
    # carry a detail seed; nuc.csv has the merged seed group.
    name=re.sub(r"^\d+-","",name)
    if not name.startswith("HIV"):
        return None
    return name


def read_counts(rows,reference_length, *, seed_key=checked_seed):
    """Deduplicate reports by seed and HXB2 position, never sum overlap."""
    best={}; conflicts=set()
    for row in rows:
        if row["q-cutoff"]!="15":
            raise ValueError("unexpected nucleotide quality cutoff")
        seed=seed_key(row["seed"])
        if seed is None or not row["genome.pos"]:continue
        pos=int(row["genome.pos"])
        if not 1<=pos<=reference_length:
            raise ValueError("HIV report outside HXB2 coordinates")
        c=tuple(int(row[b]) for b in ("A","C","G","T","del"))
        depth=int(row["coverage"])
        if min(*c,depth)<0 or sum(c)!=depth:
            raise ValueError("invalid nucleotide counts/depth")
        key=(seed,pos)
        old=best.get(key)
        if old is None or depth>old[0]:
            best[key]=(depth,c);conflicts.discard(key)
        elif depth==old[0] and c!=old[1]:
            # Tied but discordant overlapping coding alignments: no arbitrary
            # winner and no artificial new allele from combining same reads.
            conflicts.add(key)
    return best,conflicts


def stage_calls(best, conflicts, depth):
    primary=defaultdict(int); auxiliary=defaultdict(int)
    for (seed,pos),(total,c) in best.items():
        if total<depth or (seed,pos) in conflicts:continue
        mask=sum(1<<i for i,v in enumerate(c) if v>0 and 10*v>=total)
        if mask:
            dest=auxiliary if seed==G2P else primary
            dest[pos]|=mask
    # Auxiliary V3/G2P reuses reads and is only fallback at otherwise
    # unreported coordinates; it cannot add alleles to another report.
    return {**auxiliary,**primary}


def insertion_masks(s):
    out=[]
    for c in s:
        if c=="X" or c=="x" or c=="N" or c=="n":
            # N is not distinguishable from no resolved call in this CSV.
            out.append(0);continue
        if c=="-":
            out.append(BITS["-"]);continue
        if c.upper() not in IUPAC:
            raise ValueError("invalid insertion symbol")
        out.append(bits(IUPAC[c.upper()])|(BITS["-"] if c.islower() else 0))
    return tuple(out)


def read_insertions(rows,reference_length, *, seed_key=checked_seed):
    by_seed=defaultdict(set)
    for row in rows:
        if row["mixture_cutoff"]!="0.100":continue
        seed=seed_key(row["seed"])
        if seed is None:continue
        pos=int(row["ref_genome_pos"])
        if not 0<=pos<=reference_length:
            raise ValueError("insertion outside HXB2 coordinates")
        seq=insertion_masks(row["insertion"])
        if not seq:raise ValueError("empty insertion report")
        by_seed[seed,pos].add(seq)
    by_pos=defaultdict(list); conflicts=0
    for (seed,pos),values in sorted(by_seed.items()):
        if len(values)!=1:
            conflicts+=1;continue
        by_pos[pos].append((seed,next(iter(values))))
    result={}
    for pos,values in by_pos.items():
        paths=[seq for seed,seq in values if seed!=G2P]
        result[pos]=tuple(sorted(set(paths or [seq for _,seq in values])))
    return result,conflicts


@lru_cache(maxsize=1)
def matrix():
    import parasail
    m=parasail.matrix_create(ALPHABET,SCALE,-SCALE)
    for a in range(32):
        for b in range(32):
            m.set_value(int(m.mapper[ord(ALPHABET[a])]),
                        int(m.mapper[ord(ALPHABET[b])]),points(a,b))
    return m


def insertion_columns(expected,paths):
    """Project exact reported insertion strings to one fixed anchor.

    Same anchor from distinct seed paths may contribute distinct alleles.
    Extra columns incur affine penalties; unreported low-depth insertion
    sequence never receives credit. No inference from insertion counts.
    """
    if not expected:
        return [(0,1)]*max((len(s) for s in paths),default=0)
    if not paths:
        return [(x,0) for x in expected]
    import parasail
    target="".join(ALPHABET[x] for x in expected)
    calls=defaultdict(int); extra=defaultdict(int)
    for seq in paths:
        s="".join(ALPHABET[x] for x in seq)
        r=parasail.nw_trace_scan_32(s,target,2*SCALE,SCALE,matrix())
        if r.saturated:raise ValueError("insertion alignment saturated")
        i=0; ins=defaultdict(int)
        for q,t in zip(r.traceback.query,r.traceback.ref,strict=True):
            if t=="-":
                if q!="-":ins[i]+=1
            else:
                if q!="-":calls[i]|=ALPHABET.index(q)
                i+=1
        if i!=len(expected):raise ValueError("insertion traceback incomplete")
        for i,n in ins.items():extra[i]=max(extra[i],n)
    out=[]
    for i in range(len(expected)+1):
        out.extend([(0,1)]*extra[i])
        if i<len(expected):out.append((expected[i],calls[i]))
    return out


def columns(profile, calls, inserts):
    core,expected,_=profile
    yield from insertion_columns(expected.get(0,()),inserts.get(0,()))
    for pos,truth in core.items():
        observed=calls.get(pos,0)
        # A coordinate absent in both truths offers no positive score.
        if truth&15:
            yield truth,observed
        elif observed&15:
            yield 0,observed
        yield from insertion_columns(expected.get(pos,()),inserts.get(pos,()))


def score(profile,calls,inserts):
    """Best contiguous coordinate-aligned segment, affine gap penalties.

    No independent credit for matching deletion-only reference positions.
    Missing and extra columns use -2 open/-1 extend; substitutions use
    2*Jaccard-1. All expected nucleotide-bearing columns normalize score.
    """
    best=cur=0;last=None; expected_n=observed_n=0
    for a,b in columns(profile,calls,inserts):
        expected_n+=bool(a);observed_n+=bool(a and b)
        gap="missing" if not b else "extra" if not a else None
        if gap:
            v=-SCALE*(1 if gap==last else 2)
        else:
            v=points(a,b)
        cur=max(0,cur+v);best=max(best,cur)
        last=gap if cur else None
    length=profile[2]
    if expected_n!=length:
        raise ValueError("profile column count drift")
    return {"score":10000*best/(SCALE*length),
            "profile_length":length,"called_profile_columns":observed_n}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def evaluate(folder,manifest,truth_path,*,covered_pin,uncovered_pin=None,
             nuc_pin=None,insertion_pin=None):
    """Verify exact source bytes; old receipt provenance is not rewritten."""
    folder,truth_path=Path(folder),Path(truth_path)
    if not related(manifest,truth_path):
        raise ValueError("unchanged score does not require mixture rescore")
    truth_sha=digest(truth_path)
    if manifest["sha256"][manifest["hidden_truth_file"]]!=truth_sha:
        raise ValueError("truth hash mismatch")
    truths=reference_truths(manifest,truth_path)
    profile=truth_profile(*(s for _,s in truths),hxb2())
    _,csha,_=_table(folder,"conseq.csv")
    if csha!=covered_pin:raise ValueError("covered source digest differs")
    if uncovered_pin is not None:
        _,usha,_=_table(folder,"conseq_all.csv")
        if usha!=uncovered_pin:raise ValueError("uncovered source digest differs")
    nuc,nsha=_rows(folder/"nuc.csv",{"seed","genome.pos","q-cutoff","A","C","G","T","del","coverage"})
    ins,isha=_rows(folder/"insertions.csv",{"seed","ref_genome_pos","mixture_cutoff","insertion"})
    if nuc_pin is not None and nuc_pin!=nsha:raise ValueError("nucleotide evidence digest differs")
    if insertion_pin is not None and insertion_pin!=isha:raise ValueError("insertion evidence digest differs")
    best,conflicts=read_counts(nuc,len(hxb2()))
    inserts,ic=read_insertions(ins,len(hxb2()))
    result={"revision":REVISION,"truth_sha256":truth_sha,"coordinate_sha256":HXB2_SHA,
            "nuc_sha256":nsha,"insertions_sha256":isha,
            "nuc_provenance":"pinned" if nuc_pin else "retained_sibling_snapshot",
            "insertion_provenance":"pinned" if insertion_pin else "retained_sibling_snapshot",
            "overlap_tied_conflicts":len(conflicts),"insertion_overlap_conflicts":ic,
            "allele_cutoff":0.1,"uncovered_insertion_sequence_scope":"covered_only"}
    for stage,depth,pin in (("covered",100,covered_pin),("uncovered",1,uncovered_pin)):
        result[stage]=None if pin is None else {"output_sha256":pin,
            **score(profile,stage_calls(best,conflicts,depth),inserts)}
    return result
