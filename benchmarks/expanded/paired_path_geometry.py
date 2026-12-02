"""Reference-blind diagnostic of exact paired-read placements on two paths.

Each read needs two non-overlapping, quality-qualified, unique canonical
anchors consistent with a single offset and orientation. Ambiguous or
conflicting anchors are not silently resolved. This is a conservative local
geometry observation, not a full mapper, truth oracle or qualifying metric.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from .anchored_allele_support import longest_path, unique_anchors
from .paired_reconstruction_support import digest, max_sequences, paired_fastq, reverse

SCHEMA = "ivanka.paired-path-geometry.v1"


def index(path, k):
    if type(k) is not int or not 3 <= k <= 100:
        raise ValueError("anchor length must be an integer in [3,100]")
    lookup = {}
    for _, (position, word) in unique_anchors(path, k).items():
        lookup[word] = (position, 1)
        lookup[reverse(word)] = (position, -1)
    return lookup


def windows(read, quality, k, threshold):
    if len(read) != len(quality):
        raise ValueError("sequence and quality lengths differ")
    read = read.upper()
    bad = [ord(q)-33 < threshold for q in quality]
    n = sum(bad[:k])
    for i in range(len(read)-k+1):
        if i:
            n += bad[i+k-1] - bad[i-1]
        if not n:
            yield i, read[i:i+k]


def locate(windows, length, k, lookup):
    """Strict agreement of every unique hit; never choose among offsets."""
    placement = None
    first = last = None
    for i, word in windows:
        hit = lookup.get(word)
        if hit is None:
            continue
        pos, strand = hit
        start = pos - (i if strand == 1 else length-i-k)
        candidate = start, strand
        if placement is not None and candidate != placement:
            return "conflict", None
        if placement is None:
            first = i
        placement = candidate
        last = i
    if placement is None:
        return "no_unique_anchor", None
    if last-first < k:
        return "insufficient_anchor_span", None
    return "placed", placement


def geometry(one, two, lengths, path_length):
    """Inward/outward directions follow the projected read 5-prime ends."""
    if one is None or two is None:
        return ("unresolved", None)
    if any(p[0] < 0 or p[0]+n > path_length
           for p, n in zip((one, two), lengths, strict=True)):
        return ("overhang", None)
    if one[1] == two[1]:
        return ("same_strand", None)
    forward, backward = ((one, (two[0], lengths[1])) if one[1] == 1
                         else (two, (one[0], lengths[0])))
    span = backward[0]+backward[1]-forward[0]
    if span <= 0:
        return ("outward", None)
    return ("inward", span)


def quantile(histogram, fraction):
    n = sum(histogram.values())
    if not n:
        return None
    # Nearest-rank quantiles, no invented interpolation of integer spans.
    target = max(1, (n*fraction+99)//100)
    count = 0
    for key, value in sorted(histogram.items()):
        count += value
        if count >= target:
            return key
    raise AssertionError("quantile outside histogram")


def summary(histogram):
    return {"count": sum(histogram.values()),
            **{f"p{q}":quantile(histogram,q) for q in (1,10,25,50,75,90,99)},
            "min":min(histogram,default=None), "max":max(histogram,default=None)}


def compare(left, right, pairs, *, k=31, minimum_quality=20):
    if type(minimum_quality) is not int or not 0 <= minimum_quality <= 93:
        raise ValueError("minimum Phred must be in [0,93]")
    paths = [left.upper(),right.upper()]
    lookups = [index(path,k) for path in paths]
    read_counts = [Counter(),Counter()]
    pair_counts = [Counter(),Counter()]
    spans = [Counter(),Counter()]
    cross = Counter()
    span_delta = Counter()
    same_span = Counter()
    delta_regions = Counter()
    shifted_spans = defaultdict(lambda: (Counter(),Counter()))
    n = 0
    for one,two in pairs:
        lengths = (len(one[0]),len(two[0]))
        qualified = [list(windows(*read,k,minimum_quality)) for read in (one,two)]
        n += 1
        values = []
        placements = []
        for idx,path in enumerate(paths):
            states, hits = zip(*(locate(ws,length,k,lookups[idx])
                                for ws,length in zip(qualified,lengths,strict=True)))
            read_counts[idx].update(states)
            status, span = geometry(*hits,lengths,len(path))
            pair_counts[idx][status] += 1
            if span is not None:
                spans[idx][span] += 1
            values.append((status,span))
            placements.append(hits)
        cross[values[0][0]+":"+values[1][0]] += 1
        a,b = values[0][1],values[1][1]
        if a is not None and b is not None:
            delta = a-b
            span_delta[delta] += 1
            if abs(delta) <= 3:
                same_span[a] += 1
            if abs(delta) >= 25:
                shifted_spans[delta][0][a] += 1
                shifted_spans[delta][1][b] += 1
                # The region is merely a coarse left-path midpoint, not a
                # discovered break point or a proposed sequence edit.
                f = next(p[0] for p in placements[0] if p[1] == 1)
                region = ((f+a//2)//100)*100
                delta_regions[(region,delta)] += 1
    if not n:
        raise ValueError("no original read pairs")
    sides = []
    for idx,path in enumerate(paths):
        sides.append({"path_length":len(path),
                      "unique_canonical_anchors":len(lookups[idx])//2,
                      "read_placement_counts":dict(read_counts[idx]),
                      "pair_geometry_counts":dict(pair_counts[idx]),
                      "inward_span":summary(spans[idx])})
    return {"schema":SCHEMA, "anchor_length":k, "minimum_phred":minimum_quality,
            "pair_records":n,"left":sides[0],"right":sides[1],
            "cross_geometry_counts":dict(cross),
            "left_minus_right_inward_span":summary(span_delta),
            "span_agreement_within_3":summary(same_span),
            "shifted_span_groups":[{"delta":d,"left":summary(h[0]),"right":summary(h[1])}
                                   for d,h in sorted(shifted_spans.items())],
            "large_span_deltas":[{"left_midpoint_bin_start":r,"delta":d,"pairs":v}
                                  for (r,d),v in sorted(delta_regions.items())],
            "interpretation":"Exact unique-anchor projected read geometry; not full alignment, global phase, truth, or independent molecules."}


def authenticated(paths, expected, *, k=31, minimum_quality=20):
    keys = ("left_consensus","right_consensus","read1","read2")
    if set(paths) != set(keys) or set(expected) != set(keys):
        raise ValueError("four explicit input paths and SHA-256 pins required")
    paths = {key:Path(path) for key,path in paths.items()}
    def check():
        for key,path in paths.items():
            if not path.is_file() or path.is_symlink() or digest(path) != expected[key]:
                raise ValueError("input digest mismatch: "+key)
    check()
    left,right = (longest_path(max_sequences(paths[key],longest=True)) for key in keys[:2])
    result = compare(left,right,paired_fastq(paths["read1"],paths["read2"]),
                     k=k,minimum_quality=minimum_quality)
    check()
    return dict(result,input_sha256=expected,consensus_scope="unique_longest_MAX_path")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    keys = ("left_consensus","right_consensus","read1","read2")
    for key in keys:
        p.add_argument("--"+key.replace("_","-"),required=True,type=Path)
        p.add_argument("--"+key.replace("_","-")+"-sha256",required=True)
    p.add_argument("--k",type=int,default=31)
    p.add_argument("--minimum-quality",type=int,default=20)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    result = authenticated({key:getattr(args,key) for key in keys},
                           {key:getattr(args,key+"_sha256") for key in keys},
                           k=args.k,minimum_quality=args.minimum_quality)
    with args.out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
