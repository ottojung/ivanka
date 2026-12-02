"""Reference-blind full-read evidence for distinct local reconstruction alleles.

Find consecutive, unique, exact shared anchors in both longest MAX paths.
Only collinear flanks with differing distances are considered. Neither path
is treated as truth; no read stitching, global phase or molecule-independence
claim is made. Output only lengths, positions, counts and input byte digests.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

from .paired_reconstruction_support import BASES, digest, max_sequences, paired_fastq, reverse

SCHEMA = "ivanka.anchored-allele-support.v1"


def unique_anchors(sequence, k):
    positions = {}
    for i in range(len(sequence)-k+1):
        word = sequence[i:i+k]
        if not set(word) <= BASES:
            continue
        rev = reverse(word)
        if word == rev:
            continue  # no strand identity
        key = min(word, rev)
        positions[key] = None if key in positions else (i, word)
    return {key: value for key, value in positions.items() if value is not None}


def common_anchors(left, right, k):
    a, b = unique_anchors(left, k), unique_anchors(right, k)
    return sorted((i, b[key][0]) for key, (i, word) in a.items()
                  if key in b and b[key][1] == word)


def longest_path(sequences):
    paths = {min(s.upper(), reverse(s.upper())) for s in sequences}
    if not paths:
        raise ValueError("no reconstructed path")
    length = max(map(len, paths))
    longest = {s for s in paths if len(s) == length}
    if len(longest) != 1:
        raise ValueError("distinct tied-longest MAX paths; no arbitrary selection")
    return longest.pop()


def discover(left, right, k):
    if type(k) is not int or not 3 <= k <= 100:
        raise ValueError("anchor length must be an integer in [3,100]")
    left, right = left.upper(), right.upper()
    forward = common_anchors(left, right, k)
    rev = reverse(right)
    backward = common_anchors(left, rev, k)
    orientation = {"forward_shared":len(forward), "reverse_shared":len(backward)}
    if len(forward) == len(backward):
        return [], dict(orientation, state="orientation_unresolved")
    if len(backward) > len(forward):
        right, anchors = rev, backward
        orientation["state"] = "right_reverse_complement"
    else:
        anchors = forward
        orientation["state"] = "right_forward"
    # Both anchors must be consecutive in BOTH paths, in the same order.
    # Crossing/rearranged placements must not create spurious indels.
    right_order = {j:idx for idx,j in enumerate(sorted(j for _,j in anchors))}
    events = []
    for index in range(len(anchors)-1):
        (x,y),(u,v) = anchors[index:index+2]
        if v <= y or right_order[v] != right_order[y]+1 or u-x == v-y:
            continue
        # In a short repeat a true offset transition can have overlapping
        # adjacent anchors. Widen only inside the same two collinear offset
        # runs, never across a second transition or reordered placement.
        lo,hi = index,index+1
        while min(u-x,v-y) < k:
            prev = anchors[lo-1] if lo else None
            nxt = anchors[hi+1] if hi+1 < len(anchors) else None
            can_left = (prev is not None and prev[1]-prev[0] == y-x
                        and right_order[y] == right_order[prev[1]]+1)
            can_right = (nxt is not None and nxt[1]-nxt[0] == v-u
                         and right_order[nxt[1]] == right_order[v]+1)
            if not can_left and not can_right:
                break
            if can_left and (not can_right or x-prev[0] <= nxt[0]-u):
                lo -= 1
                x,y = prev
            else:
                hi += 1
                u,v = nxt
        if min(u-x,v-y) < k:
            continue
        words = left[x:u+k], right[y:v+k]
        if not all(set(w) <= BASES for w in words):
            continue
        events.append(({"left_anchor_start":x, "right_anchor_start":y,
                        "left_span":len(words[0]), "right_span":len(words[1]),
                        "left_minus_right_bases":len(words[0])-len(words[1])},
                       words))
    if len(events) > 1000:
        raise ValueError("too many distinct candidate blocks for bounded readback")
    return events, orientation


def full_hit(read, quality, word, threshold):
    if len(read) != len(quality):
        raise ValueError("sequence and quality lengths differ")
    for allele in {word, reverse(word)}:
        pos = read.find(allele)
        while pos >= 0:
            if all(ord(q)-33 >= threshold for q in quality[pos:pos+len(allele)]):
                return True
            pos = read.find(allele,pos+1)
    return False


def compare(left, right, pairs, *, anchor=25, minimum_quality=20):
    if type(minimum_quality) is not int or not 0 <= minimum_quality <= 93:
        raise ValueError("minimum Phred must be in [0,93]")
    events, orientation = discover(left, right, anchor)
    counts = [Counter() for _ in events]
    seen = max_read = 0
    for one,two in pairs:
        if len(one[0]) != len(one[1]) or len(two[0]) != len(two[1]):
            raise ValueError("sequence and quality lengths differ")
        seen += 1
        max_read = max(max_read,len(one[0]),len(two[0]))
        for idx,(_,words) in enumerate(events):
            a,b = (any(full_hit(*mate,word,minimum_quality) for mate in (one,two))
                   for word in words)
            counts[idx]["both" if a and b else "left_only" if a else "right_only" if b else "neither"] += 1
    if not seen:
        raise ValueError("no original read pairs")
    rows = []
    for idx,(info,words) in enumerate(events):
        rows.append(dict(info, left_spannable=len(words[0])<=max_read,
                         right_spannable=len(words[1])<=max_read,
                         pair_categories={key:counts[idx][key] for key in
                                          ("left_only","right_only","both","neither")}))
    return {"schema":SCHEMA,"anchor_length":anchor,"minimum_phred":minimum_quality,
            "pairs":seen,"maximum_read_length":max_read,"orientation":orientation,
            "blocks":rows,"interpretation":"Exact local spanning read-pair observations, not global phase or independent molecules."}


def authenticated(paths, expected, *, anchor=25, minimum_quality=20):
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
                     anchor=anchor,minimum_quality=minimum_quality)
    check()
    return dict(result,input_sha256=expected,consensus_scope="unique_longest_MAX_path",
                left_length=len(left),right_length=len(right))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    keys = ("left_consensus","right_consensus","read1","read2")
    for key in keys:
        p.add_argument("--"+key.replace("_","-"),required=True,type=Path)
        p.add_argument("--"+key.replace("_","-")+"-sha256",required=True)
    p.add_argument("--anchor",type=int,default=25)
    p.add_argument("--minimum-quality",type=int,default=20)
    p.add_argument("--out",type=Path,required=True)
    args = p.parse_args()
    result = authenticated({k:getattr(args,k) for k in keys},
                           {k:getattr(args,k+"_sha256") for k in keys},
                           anchor=args.anchor,minimum_quality=args.minimum_quality)
    with args.out.open("x") as f:
        json.dump(result,f,indent=2,sort_keys=True)
        f.write("\n")


if __name__ == "__main__":
    main()
