"""Reference-independent original-pair metrics; bounded small-case likelihood oracle.

This is a diagnostic prototype, not a qualification gate. See
docs/bench/read-metrics-oracle.md for the exact model and limitations.
"""
import argparse
from bisect import bisect_left
from collections import Counter
from dataclasses import dataclass, asdict
import heapq
import hashlib
import sys
import json
import math

from benchmarks.snv_q15_fastq import iter_original_pairs

DNA = frozenset("ACGT")
COMPLEMENT = str.maketrans("ACGTN", "TGCAN")
AMBIGUOUS = str.maketrans({c: "N" for c in "RYSWKMBDHVX-"})
# Standard Illumina adapter sequences, independent of candidate or truth.
ADAPTERS = ("AGATCGGAAGAGCACACGTCTGAACTCCAGTCA",
            "AGATCGGAAGAGCGTCGTGTAGGGAAAGAGTGT")


def rc(seq):
    return seq.translate(COMPLEMENT)[::-1]


def canonical(seq):
    return min(seq, rc(seq))


def windows(seq, k, quality=None, min_q=0):
    if k > len(seq):
        return
    # Sliding invalid-base count avoids rechecking every Phred window.
    valid = [c in DNA and (quality is None or ord(quality[i])-33 >= min_q)
             for i,c in enumerate(seq)]
    invalid = sum(not v for v in valid[:k])
    for i in range(len(seq)-k+1):
        if i:
            invalid += (not valid[i+k-1]) - (not valid[i-1])
        if not invalid:
            yield i, canonical(seq[i:i+k])


@dataclass(frozen=True)
class Config:
    k: int = 31
    min_q: int = 15
    min_pairs: int = 3
    insert_min: int = 100
    insert_max: int = 800
    noise: float = .01
    max_pairs: int = 1000
    max_unique_windows: int = 500000
    max_assembly_bases: int = 1000000
    likelihood_base_budget: int = 2000000
    adapter_trim_min: int = 12
    seed_blocks: int = 4
    seeded_candidate_budget: int = 1000000

    def __post_init__(self):
        if not (1 <= self.k <= 255 and 0 <= self.min_q <= 93
                and self.min_pairs >= 1 and 1 <= self.insert_min <= self.insert_max
                and 0 < self.noise < 1 and self.max_pairs >= 1
                and self.max_unique_windows >= 1 and self.max_assembly_bases >= 1
                and self.likelihood_base_budget >= 0 and self.seed_blocks >= 1
                and (self.adapter_trim_min == 0 or self.adapter_trim_min >= 12)
                and self.seeded_candidate_budget >= 0):
            raise ValueError("invalid read metric configuration")


def occurrences(seq, pattern):
    start = seq.find(pattern)
    while start >= 0:
        yield start
        start = seq.find(pattern, start+1)


def compatible_pair(oriented, left, right, config):
    """Any exact inward pair, including overlap; never choose a primary mapping."""
    if not set(left) <= DNA or not set(right) <= DNA:
        return False
    right = rc(right)
    for seq in oriented:
        ends = list(occurrences(seq, right))
        for start in occurrences(seq, left):
            lo = max(start, start+len(left)-len(right),
                     start+config.insert_min-len(right))
            hi = start+config.insert_max-len(right)
            j = bisect_left(ends, lo)
            if j < len(ends) and ends[j] <= hi:
                return True
    return False


def fragment_count(seq, left_len, right_len, cfg):
    lo = max(left_len, right_len, cfg.insert_min)
    hi = min(len(seq), cfg.insert_max)
    n = max(0, hi-lo+1)
    return n*(len(seq)+1) - n*(lo+hi)//2


def emission(observed, quality, expected):
    # Condition on ambiguity mask: N contributes no base information.
    value = 0.
    for obs, q, exp in zip(observed, quality, expected):
        if obs == "N":
            continue
        if exp not in DNA:
            value -= math.log(4)
        else:
            e = 10 ** (-max(2, min(60, ord(q)-33))/10)
            value += math.log1p(-e) if obs == exp else math.log(e/3)
    return value


def logadd(a, b):
    if a == -math.inf:
        return b
    if b == -math.inf:
        return a
    hi, lo = max(a,b), min(a,b)
    return hi + math.log1p(math.exp(lo-hi))


def pair_nll(contigs, left, right, cfg, counts):
    """Exact marginal likelihood in the documented finite substitution-only model."""
    a, aq = left
    b, bq = right
    log_noise = -(sum(c != "N" for c in a+b))*math.log(4)
    viable = sum(n > 0 for n in counts)
    if not viable:
        return -log_noise  # no possible assembly fragments: pure noise
    total = -math.inf
    for seq, n in zip(contigs, counts):
        if not n:
            continue
        acc = -math.inf
        for oriented in (seq, rc(seq)):
            for length in range(max(len(a), len(b), cfg.insert_min),
                                min(len(seq), cfg.insert_max)+1):
                for start in range(len(seq)-length+1):
                    end = start+length
                    score = emission(a, aq, oriented[start:start+len(a)])
                    score += emission(b, bq, rc(oriented[end-len(b):end]))
                    acc = logadd(acc, score)
        total = logadd(total, acc-math.log(2*n*viable))
    mixture = logadd(math.log1p(-cfg.noise)+total,
                     math.log(cfg.noise)+log_noise)
    return max(0., -mixture)


class CandidateBudgetExceeded(Exception):
    """Cannot supply a complete score for this bounded approximation."""


def seed_starts(seq, read, blocks, remaining):
    """All placements with at least one exact non-ambiguous seed block."""
    result = set()
    for block in range(min(blocks, len(read))):
        n = min(blocks, len(read))
        start, end = block*len(read)//n, (block+1)*len(read)//n
        seed = read[start:end]
        if not set(seed) <= DNA:
            continue
        for position in occurrences(seq, seed):
            remaining[0] -= 1
            if remaining[0] < 0:
                raise CandidateBudgetExceeded
            offset = position-start
            if 0 <= offset <= len(seq)-len(read):
                result.add(offset)
    return sorted(result)


def seeded_pair_stats(contigs, left, right, cfg, counts, remaining):
    """Upper bound on NLL: omit unseeded placements, keep full normalizer.

    This approximation includes every placement with fewer substitution
    errors than seed blocks in each mate, provided all blocks are ACGT.
    No indels are part of the underlying model, exact or approximate.
    """
    a, aq = left
    b, bq = right
    log_noise = -sum(c != "N" for c in a+b)*math.log(4)
    viable = sum(n > 0 for n in counts)
    if not viable:
        return -log_noise, 0
    total = -math.inf
    compatible = 0
    for seq, n in zip(contigs, counts):
        if not n:
            continue
        acc = -math.inf
        for oriented in (seq, rc(seq)):
            starts = seed_starts(oriented, a, cfg.seed_blocks, remaining)
            ends = seed_starts(oriented, rc(b), cfg.seed_blocks, remaining)
            right_scores = {}
            right_good = {}
            a_limit = min(cfg.seed_blocks, len(a))-1
            b_limit = min(cfg.seed_blocks, len(b))-1
            for start in starts:
                lo = max(start, start+len(a)-len(b),
                         start+cfg.insert_min-len(b))
                hi = start+cfg.insert_max-len(b)
                j = bisect_left(ends,lo)
                if j >= len(ends) or ends[j] > hi:
                    continue
                left_expected = oriented[start:start+len(a)]
                left_score = emission(a,aq,left_expected)
                left_good = sum(x != y or x not in DNA for x,y in zip(a,left_expected)) <= a_limit
                while j < len(ends) and ends[j] <= hi:
                    remaining[0] -= 1
                    if remaining[0] < 0:
                        raise CandidateBudgetExceeded
                    end = ends[j]
                    if end not in right_scores:
                        right_expected = rc(oriented[end:end+len(b)])
                        right_scores[end] = emission(b,bq,right_expected)
                        right_good[end] = sum(x != y or x not in DNA for x,y in zip(b,right_expected)) <= b_limit
                    compatible += left_good and right_good[end]
                    acc = logadd(acc,left_score+right_scores[end])
                    j += 1
        total = logadd(total,acc-math.log(2*n*viable))
    mixture = logadd(math.log1p(-cfg.noise)+total,
                     math.log(cfg.noise)+log_noise)
    return max(0.,-mixture), compatible


def bounded_fasta(path, max_bases):
    """Stream FASTA with explicit total base cap, never silently truncate."""
    total = 0
    pieces = []
    header = False
    with open(path) as stream:
        for line in stream:
            if line.startswith(">"):
                if header:
                    yield "".join(pieces)
                header = True
                pieces = []
            elif line.strip():
                if not header:
                    raise ValueError("FASTA sequence before header")
                piece = line.strip()
                total += len(piece)
                if total > max_bases:
                    raise ValueError("assembly base budget exceeded")
                pieces.append(piece)
    if header:
        yield "".join(pieces)


def nonredundant_run(run, k, best):
    """Max span covering each word among contiguous duplicate-free windows.

    Maximal left-anchored windows are generated in linear time; a heap
    selects the longest covering window at every occurrence.
    """
    ends = []
    seen = set()
    right = 0
    for left, word in enumerate(run):
        while right < len(run) and run[right] not in seen:
            seen.add(run[right])
            right += 1
        ends.append(right)
        seen.remove(word)
    active = []
    for left, word in enumerate(run):
        end = ends[left]
        heapq.heappush(active, (-(end-left+k-1), end))
        while active[0][1] <= left:
            heapq.heappop(active)
        length = -active[0][0]
        best[word] = max(best.get(word, 0), length)


def continuity(contigs, reliable, links, k):
    """Mean longest supported local-run length assigned to distinct reliable k-mers."""
    best = {}
    for seq in contigs:
        run = []
        previous = -2
        def finish(run):
            if run:
                nonredundant_run(run,k,best)
                run.clear()
        for i, word in windows(seq, k):
            if word not in reliable:
                finish(run)
                previous = -2
                continue
            if i != previous+1 or canonical(seq[i-1:i+k]) not in links:
                finish(run)
            run.append(word)
            previous = i
        finish(run)
    return sum(best.values()) / len(reliable) if reliable else None


def trim_adapter(read, minimum):
    """Trim a terminal exact prefix of a fixed technical adapter.

    No internal matching, candidate-dependent clipping, or fuzzy trimming.
    Return the original read when no qualifying tail exists.
    """
    seq,qual = read
    if minimum:
        for length in range(min(len(seq)-1,max(map(len,ADAPTERS))),minimum-1,-1):
            tail = seq[-length:]
            if any(adapter.startswith(tail) for adapter in ADAPTERS):
                return seq[:-length],qual[:-length]
    return read


def evaluate(contigs, pairs, cfg=Config()):
    """Pairs yield ((sequence, ASCII Phred+33), (sequence, ASCII Phred+33))."""
    seqs = []
    bases = 0
    for seq in contigs:
        seq = seq.upper().translate(AMBIGUOUS)
        if set(seq) - (DNA | {"N"}):
            raise ValueError("assembly contains unsupported nucleotide symbols")
        bases += len(seq)
        if bases > cfg.max_assembly_bases:
            raise ValueError("assembly base budget exceeded")
        if seq:
            seqs.append(canonical(seq))
    unique = sorted(set(seqs))
    oriented = sorted(set(unique) | {rc(s) for s in unique})
    kcounts, lcounts = Counter(), Counter()
    n = consistent = tolerant = ambiguous = trimmed_mates = 0
    work = 0
    nll = 0.
    likelihood_available = True
    seeded_available = True
    seeded_nll = 0.
    remaining = [cfg.seeded_candidate_budget]
    for left, right in pairs:
        if n >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        for seq, qual in (left, right):
            if not seq or len(seq) != len(qual) or set(seq) - (DNA | {"N"}) or any(
                    not 33 <= ord(q) <= 126 for q in qual):
                raise ValueError("invalid paired read")
        n += 1
        ltrim, rtrim = trim_adapter(left,cfg.adapter_trim_min), trim_adapter(right,cfg.adapter_trim_min)
        trimmed_mates += (ltrim != left) + (rtrim != right)
        left, right = ltrim, rtrim
        for width, counter in ((cfg.k,kcounts),(cfg.k+1,lcounts)):
            words = {word for seq,qual in (left,right)
                     for _,word in windows(seq,width,qual,cfg.min_q)}
            counter.update(words)
            if len(kcounts)+len(lcounts) > cfg.max_unique_windows:
                raise ValueError("distinct read-window budget exceeded")
        consistent += compatible_pair(oriented, left[0], right[0], cfg)
        counts = [fragment_count(s,len(left[0]),len(right[0]),cfg) for s in unique]
        if seeded_available:
            try:
                loss, placements = seeded_pair_stats(unique,left,right,cfg,counts,remaining)
                seeded_nll += loss
                tolerant += placements > 0
                ambiguous += placements > 1
            except CandidateBudgetExceeded:
                seeded_available = False
        if likelihood_available:
            work += 2*sum(counts)*(len(left[0])+len(right[0]))
            if work > cfg.likelihood_base_budget:
                likelihood_available = False
            else:
                nll += pair_nll(unique,left,right,cfg,counts)
    reliable = {w for w,count in kcounts.items() if count >= cfg.min_pairs}
    links = {w for w,count in lcounts.items() if count >= cfg.min_pairs}
    assembly = {w for seq in unique for _,w in windows(seq,cfg.k)}
    common = len(reliable & assembly)
    return {
        "schema": "read-metrics-oracle-v1",
        "config": asdict(cfg),
        "counts": {"pairs":n,"compatible_pairs":consistent,"adapter_trimmed_mates":trimmed_mates,
                   "reliable_kmers":len(reliable),"assembly_kmers":len(assembly),
                   "shared_kmers":common,"reliable_links":len(links),
                   "assembly_kmers_observed_below_threshold":len((assembly & set(kcounts)) - reliable),
                   "tolerant_compatible_pairs":tolerant if seeded_available else None,
                   "tolerant_ambiguous_pairs":ambiguous if seeded_available else None},
        "values": {
            "read_kmer_recall": common/len(reliable) if reliable else None,
            "read_kmer_precision": common/len(assembly) if assembly and reliable else None,
            "read_supported_continuity_nt": continuity(unique,reliable,links,cfg.k),
            "exact_paired_read_consistency": consistent/n if n else None,
            "paired_read_consistency": tolerant/n if n and seeded_available else None,
            "paired_read_ambiguity": ambiguous/n if n and seeded_available else None,
            "oracle_mean_pair_nll": nll/n if n and likelihood_available else None,
            "seeded_mean_pair_nll_upper_bound": (seeded_nll/n if n and seeded_available else None),
        },
        "seeded_likelihood_status": ("budget_exceeded" if not seeded_available
                                     else "measured" if n else "no_reads"),
        "likelihood_status": ("budget_exceeded" if not likelihood_available
                              else "measured" if n else "no_reads"),
    }


def original_pair_sample(path1, path2, max_pairs, method="bottom-k"):
    """Use a shared deterministic sample, never assembler-selected reads.

    Hash the original normalized read-pair ID and tie-break by record order;
    do not retain or publish identifiers. The bottom-k sampler scans the
    entire synchronized stream, retaining only the bounded sample in RAM.
    """
    if method == "prefix":
        return [(a,b) for _,a,b in iter_original_pairs(
            path1,path2,max_pairs=max_pairs)], None
    if method != "bottom-k":
        raise ValueError("unknown sampling method")
    heap = []
    total = 0
    for ident,a,b in iter_original_pairs(path1,path2,max_pairs=sys.maxsize):
        rank = int.from_bytes(hashlib.sha256(
            b"ivanka-read-metrics-v1\0"+ident.encode()).digest(), "big")
        key = (-rank,-total)
        item = (*key,a,b)
        total += 1
        if len(heap) < max_pairs:
            heapq.heappush(heap,item)
        elif key > heap[0][:2]:
            heapq.heapreplace(heap,item)
    return [(a,b) for _,_,a,b in sorted(heap,reverse=True)], total


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("assembly","reads1","reads2"):
        parser.add_argument("--"+name, required=True)
    defaults = Config()
    for name,value in asdict(defaults).items():
        parser.add_argument("--"+name.replace("_","-"), type=type(value), default=value)
    parser.add_argument("--sampling",choices=("bottom-k","prefix"),default="bottom-k")
    args = vars(parser.parse_args())
    assembly, r1, r2 = (args.pop(key) for key in ("assembly","reads1","reads2"))
    sampling = args.pop("sampling")
    cfg = Config(**args)
    pairs,total = original_pair_sample(r1,r2,cfg.max_pairs,sampling)
    result = evaluate(bounded_fasta(assembly,cfg.max_assembly_bases),pairs,cfg)
    result["sampling"] = {"method":sampling,"original_pair_count":total}
    print(json.dumps(result,sort_keys=True,allow_nan=False))


if __name__ == "__main__":
    main()
