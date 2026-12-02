"""Local read-backed length spectrum between shared unique collinear flanks.

Both anchors must occur in one quality-qualified original mate; interior
sequence need not equal either reconstruction. Separately report pairs with
enough sequenced length, in their actual sequencing direction, to have
observed either proposed length. This limits length-dependent ascertainment
bias but is not a validated abundance estimator or haplotype phasing method.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from .anchored_allele_support import discover, longest_path
from .paired_reconstruction_support import BASES, digest, max_sequences, paired_fastq, reverse

SCHEMA = "ivanka.anchored-length-spectrum.v1"


def occurrences(read, anchor):
    pos = read.find(anchor)
    while pos >= 0:
        yield pos
        pos = read.find(anchor,pos+1)


def observed_spans(read, quality, words, k, minimum_quality):
    """Return one mate's direct spans and length-eligibility, no sequence output."""
    if len(read) != len(quality):
        raise ValueError("sequence and quality lengths differ")
    a,b = words[0][:k],words[0][-k:]
    if words[1][:k] != a or words[1][-k:] != b:
        raise ValueError("candidate flanks differ")
    required = max(map(len,words))
    found = set()
    for strand,s,q in ((1,read.upper(),quality),(-1,reverse(read.upper()),quality[::-1])):
        starts,ends = list(occurrences(s,a)),list(occurrences(s,b))
        # Multiple placements in this mate are intrinsically ambiguous.
        if len(starts)>1 or len(ends)>1:
            return None
        if not starts or not ends:
            continue
        lo,hi=starts[0],ends[0]+k
        if hi-lo<2*k:
            continue
        seq=s[lo:hi]
        if not set(seq)<=BASES or any(ord(c)-33<minimum_quality for c in q[lo:hi]):
            continue
        label = "left" if seq==words[0] else "right" if seq==words[1] else "other"
        opportunity = len(s)-lo if strand==1 else hi
        found.add((len(seq),label,opportunity>=required))
    if len({(n,label) for n,label,_ in found})>1:
        return None
    return found


def category(observations, *, eligible_only=False):
    """One original pair contributes at most one length; conflict is explicit."""
    if observations is None:
        return "ambiguous_mate",None
    if not observations:
        return "unobserved",None
    if len({n for n,_,_ in observations})>1:
        return "conflicting_lengths",None
    selected = {o for o in observations if o[2] or not eligible_only}
    if not selected:
        return "insufficient_opportunity",None
    labels = {label for _,label,_ in selected}
    length = next(iter(selected))[0]
    return next(iter(labels)) if len(labels)==1 else "mixed_sequence",length


def combine(one,two):
    return None if one is None or two is None else one|two


class Spectrum:
    def __init__(self):
        self.counts = [(Counter(),Counter()),(Counter(),Counter())]

    def add(self,obs):
        for eligible,(counts,lengths) in zip((False,True),self.counts,strict=True):
            label,length=category(obs,eligible_only=eligible)
            counts[label]+=1
            if length is not None:
                lengths[length]+=1

    def report(self):
        return {key:{"categories":dict(counts),"span_lengths":dict(sorted(lengths.items()))}
                for key,(counts,lengths) in zip(("all","length_eligible"),self.counts,strict=True)}


def report_spectra(records):
    spectrum=Spectrum()
    for obs in records:
        spectrum.add(obs)
    return spectrum.report()


def compare(left,right,pairs,*,anchor=25,minimum_quality=20):
    if type(minimum_quality) is not int or not 0<=minimum_quality<=93:
        raise ValueError("minimum Phred must be in [0,93]")
    events,orientation=discover(left,right,anchor)
    # Store only observed pairs' private in-memory signatures. The emitted
    # report has no read names, nucleotide strings or per-pair observations.
    records=[Spectrum() for _ in events]
    signatures=[{} for _ in events]
    seen=0
    for one,two in pairs:
        if len(one[0])!=len(one[1]) or len(two[0])!=len(two[1]):
            raise ValueError("sequence and quality lengths differ")
        seen+=1
        key=min((one[0],two[0]),(reverse(two[0]),reverse(one[0])))
        for i,(_,words) in enumerate(events):
            obs=combine(observed_spans(*one,words,anchor,minimum_quality),
                        observed_spans(*two,words,anchor,minimum_quality))
            if obs:
                signatures[i][key]=combine(signatures[i].get(key,set()),obs)
            elif obs is None:
                signatures[i][key]=None
            records[i].add(obs)
    if not seen:
        raise ValueError("no original read pairs")
    blocks=[]
    for idx,(info,_) in enumerate(events):
        blocks.append(dict(info,pair_records=records[idx].report(),
                           distinct_observed_sequence_pair_signatures=report_spectra(signatures[idx].values())))
    return {"schema":SCHEMA,"anchor_length":anchor,"minimum_phred":minimum_quality,
            "pairs":seen,"orientation":orientation,"blocks":blocks,
            "interpretation":"Local observed lengths only; length-eligible strata control one ascertainment difference, not PCR amplification, sequencing errors, independent molecules, or full phase."}


def authenticated(paths,expected,*,anchor=25,minimum_quality=20):
    keys=("left_consensus","right_consensus","read1","read2")
    if set(paths)!=set(keys) or set(expected)!=set(keys):
        raise ValueError("four explicit input paths and SHA-256 pins required")
    paths={key:Path(path) for key,path in paths.items()}
    def check():
        for key,p in paths.items():
            if not p.is_file() or p.is_symlink() or digest(p)!=expected[key]:
                raise ValueError("input digest mismatch: "+key)
    check()
    left,right=(longest_path(max_sequences(paths[key],longest=True)) for key in keys[:2])
    result=compare(left,right,paired_fastq(paths["read1"],paths["read2"]),
                   anchor=anchor,minimum_quality=minimum_quality)
    check()
    return dict(result,input_sha256=expected,consensus_scope="unique_longest_MAX_path")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    keys=("left_consensus","right_consensus","read1","read2")
    for key in keys:
        p.add_argument("--"+key.replace("_","-"),required=True,type=Path)
        p.add_argument("--"+key.replace("_","-")+"-sha256",required=True)
    p.add_argument("--anchor",type=int,default=25)
    p.add_argument("--minimum-quality",type=int,default=20)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    result=authenticated({k:getattr(args,k) for k in keys},
                         {k:getattr(args,k+"_sha256") for k in keys},
                         anchor=args.anchor,minimum_quality=args.minimum_quality)
    with args.out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__=="__main__":
    main()
