"""Targeted lock inputs, fourth round (Intent 027, milestone 1).

Same conventions as targeted.py, targeted_b.py and targeted_c.py. Each case's
docstring names the audit changes it catches; only the cases in LOCKED run in
the lock.
"""
import gzip
import random


def rc(s): return s.translate(str.maketrans('ACGTN', 'TGCAN'))[::-1]

def rand_seq(rng, n, gc=0.5):
    return ''.join(rng.choice('GC') if rng.random() < gc else rng.choice('AT') for _ in range(n))

def fragments(rng, haps, pairs, rlen=150, ins=(350, 50)):
    """Pairs drawn from haplotypes [(sequence, weight)], uniform start, random strand."""
    tot = sum(f for _, f in haps)
    out = []
    for _ in range(pairs):
        x = rng.random() * tot
        for g, f in haps:
            x -= f
            if x <= 0: break
        L = min(max(rlen, int(rng.gauss(*ins))), len(g))
        st = rng.randint(0, len(g) - L)
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        out.append((frag[:rlen], rc(frag)[:rlen]))
    return out

def mix(rng, haps, pairs, **kw):
    reads = fragments(rng, haps, pairs, **kw); rng.shuffle(reads); return reads

def write(case, reads, h1=' 1:N:0:1', h2=' 2:N:0:1', args=None, seeds=None):
    case.mkdir(parents=True, exist_ok=True)
    for name, idx, h in (('R1', 0, h1), ('R2', 1, h2)):
        with open(case / f'{name}.fastq.gz', 'wb') as raw, \
                gzip.GzipFile(fileobj=raw, mode='wb', mtime=0) as gz:
            for n, pair in enumerate(reads):
                s = pair[idx]
                gz.write(f'@r{n}{h}\n{s}\n+\n{"I" * len(s)}\n'.encode())
    if args: (case / 'args.txt').write_text('\n'.join(args) + '\n')
    if seeds: (case / 'seeds.fasta').write_text(''.join(f'>s{i}\n{s}\n' for i, s in enumerate(seeds)))

def diverge(rng, s, frac):
    """s with int(len*frac) substitutions at distinct random positions."""
    s = list(s)
    for p in rng.sample(range(len(s)), int(len(s) * frac)):
        s[p] = rng.choice([b for b in 'ACGT' if b != s[p]])
    return ''.join(s)

CASES = {}
def case(f): CASES[f.__name__] = f; return f

# ======================================================== two strains with a shared terminal repeat
# Strain A (random body of L nt) and strain B (A with 5% substitutions), each read as the
# linear molecule R + body + R with the same 100-nt terminal repeat R, 50:50.  Ivanka's
# extension runs through R from one strain into the other, so the selected contig is the
# chimera R B R A R (about 2L), and the reservoir pool holds each strain as a closed-path
# piece (body rotated, with a few hundred nt of its own sequence repeated at the cut).
# Pairs in that repeated stretch are unique on the chimera but only ambiguously placed on
# the pieces, so the ordinary reservoir search loses over 5% of the baseline and the split
# rescue (rescue/split_rescue) replaces the chimera by the two pieces
# (IVANKA_MOSAIC_SPLIT): the first inputs on which that stage fires.

def two_strain_reads(L, n, seed=1, div=0.05, rl=100, m=0.5, rlen=150):
    rng = random.Random(seed)
    R = rand_seq(rng, rl); A = rand_seq(rng, L); B = diverge(rng, A, div)
    reads = mix(rng, [(R + A + R, 1 - m), (R + B + R, m)], n, rlen=rlen)
    return R, A, B, reads

def short_pairs(n, seed=77):
    """n distinct pairs of 20-nt reads: no 31-mer, never placed, but counted as distinct pairs."""
    r = random.Random(seed); return [(rand_seq(r, 20), rand_seq(r, 20)) for _ in range(n)]

@case
def ts6(d):
    """L = 6,000, 18,000 pairs. Split rescue picks the pieces (6,573 + 6,527 nt). Kills 4643
    (shape test `base * 2 >= max * 3` inverted: no candidates, the chimera stays and is cut by
    the fusion split instead)."""
    write(d, two_strain_reads(6000, 18000)[3])

@case
def ts8(d):
    """L = 8,000, 24,000 pairs. Split rescue writes pieces 9 and 15 (8,609 + 9,647 nt; the
    tandem split then cuts the second). Kills 4643; 4649 (shape test `&&` -> `||`: another,
    longer pair qualifies and wins); 4686 (shape measured against piece 1's length instead of
    the chimera's: a different pair)."""
    write(d, two_strain_reads(8000, 24000)[3])

@case
def ts6_d500(d):
    """ts6 plus 500 distinct 20-nt pairs, shuffled in (total 18,428 distinct pairs). Kills 2889
    (every pair marked uniquely on the chimera: the unplaced pairs become baseline losses over
    5%) and 4608 (split rescue counts unplaced pairs as placed, so the pieces fall under 90%)."""
    reads = two_strain_reads(6000, 18000)[3] + short_pairs(500)
    random.Random(3).shuffle(reads); write(d, reads)

@case
def ts6_d20k(d):
    """ts6 plus 20,000 distinct 20-nt pairs: placed pairs (17,928) under half of the total, so
    the split rescue stops and the residual graph writes the output. Kills 4597 (stop only when
    both baseline is empty and placed is under half: the split rescue goes on)."""
    reads = two_strain_reads(6000, 18000)[3] + short_pairs(20000)
    random.Random(3).shuffle(reads); write(d, reads)

@case
def ts6_fwd(d):
    """ts6 with each pair's mates ordered so that mate 1 is the one on the molecule's forward
    strand. The pieces are reverse-complemented relative to the molecules, so every pair that
    the split rescue keeps only by relaxed placement is found by the second orientation test
    (mate 2, rc mate 1). Kills 2952 (that test checks mate 2, mate 1: the losses go over 5%)."""
    R, A, B, reads = two_strain_reads(6000, 18000)
    ga, gb = R + A + R, R + B + R
    write(d, [p if (p[0] in ga or p[0] in gb) else (p[1], p[0]) for p in reads])

@case
def ts6_twin1000(d):
    """ts6 plus, at the end, a mate-swapped copy of the first 1,000 pairs that have a mate inside
    the stretch each piece repeats (A 2,904-3,293, B 2,821-3,293 in body coordinates). The
    swapped copy is the same molecule read from the other strand, so the reference merges it
    with its original in the distinct-pair tables. Kills 2888 (pair identity uses raw mate 2:
    the copies count again and the output changes)."""
    R, A, B, reads = two_strain_reads(6000, 18000)
    Ad = (R + A + R)[100 + 2904:100 + 3293]; Bd = (R + B + R)[100 + 2821:100 + 3293]
    inside = lambda m: any(x in d_ for x in (m, rc(m)) for d_ in (Ad, Bd))
    sel = [p for p in reads if inside(p[0]) or inside(p[1])]
    write(d, reads + [(b, a) for a, b in sel[:1000]])


# ======================================================== collinear rescue (rescue/collinear)
# Same two-molecule design, but B differs from A by substitutions spaced 6-24 nt apart
# (about 6.7%), so the strains share no 31-mer except R (the split rescue's 10% overlap test
# fails) while unique 15-mers stay collinear along the whole length. With 12-kb bodies the
# pieces' 15-mer chain spans just over 90% of both, and the collinear rescue replaces the
# 24-kb chimera by the two strain pieces (IVANKA_COLLINEAR_SPLIT).

def spaced(rng, s, lo=6, hi=24):
    """s with one substitution every lo..hi positions: no identical run of 31 nt or more."""
    s = list(s); p = rng.randint(lo, hi)
    while p < len(s):
        s[p] = rng.choice([b for b in 'ACGT' if b != s[p]]); p += rng.randint(lo, hi)
    return ''.join(s)

def spaced_strain_reads(seed, L=12000, n=36000, m=0.5, rl=100, rlen=150):
    rng = random.Random(seed)
    R = rand_seq(rng, rl); A = rand_seq(rng, L); B = spaced(rng, A)
    reads = mix(rng, [(R + A + R, 1 - m), (R + B + R, m)], n, rlen=rlen)
    return R, A, B, reads

@case
def col5_half(d):
    """Seed 5, plus 35,846 distinct 20-nt pairs: placed pairs (35,846) are exactly half of the
    71,692 distinct pairs, and the collinear rescue still writes the two pieces. Kills 3791
    (collinear stage stops at exactly half: a later split stage cuts the chimera into two
    12.1-kb contigs instead)."""
    reads = spaced_strain_reads(5)[3] + short_pairs(35846)
    random.Random(3).shuffle(reads); write(d, reads)

def dup_fragments(rng, g, lo, hi, n, rlen=150, ins=(350, 50)):
    """n fragments of g with one mate lying wholly inside g[lo:hi]."""
    out = []
    for _ in range(n):
        L = max(rlen, int(rng.gauss(*ins))); m = rng.randint(lo, hi - rlen)
        st = m if rng.random() < 0.5 else m + rlen - L
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        out.append((frag[:rlen], rc(frag)[:rlen]))
    return out

@case
def col5_dup1600(d):
    """Seed 5, plus 1,600 extra pairs per strain with a mate inside the stretch that each piece
    repeats (A 5,721-6,233 and B 5,696-6,145 in body coordinates), appended. Those pairs are
    unique on the chimera and only ambiguous on the pieces, so the pieces' exact union falls to
    88.8% of placed pairs (floor 90%) and the collinear rescue finds no candidate. Kills 3854
    (pair histogram counted twice: the union passes and the pieces are written)."""
    R, A, B, reads = spaced_strain_reads(5)
    r = random.Random(11)
    extra = dup_fragments(r, R + A + R, 100 + 5721, 100 + 6233, 1600) + \
        dup_fragments(r, R + B + R, 100 + 5696, 100 + 6145, 1600)
    write(d, reads + extra)


# ======================================================== SNV alternative rules (--unphased-snv-audit)
# Without the audit the sampled 31-mer counts are released before contig selection, so the
# SNV-alternative test (ranking_score/snv.rs) and the "keep an unauditable Hamming-1
# haplotype" rule (ranking/evaluation.rs) never run in the default lock invocation; with
# --unphased-snv-audit they do.

def one_snp(seed, pos, m, L=3000, n=20000):
    """Strain A (random) and B = A with one substitution at pos, B at fraction m."""
    rng = random.Random(seed); A = rand_seq(rng, L); B = list(A)
    B[pos] = rng.choice([b for b in 'ACGT' if b != A[pos]]); B = ''.join(B)
    return A, B, mix(rng, [(A, 1 - m), (B, m)], n)

@case
def snv_end2975(d):
    """3-kb strain pair one base apart at 2,975 (25 nt from the end), B at 45%, 20,000 pairs,
    with the audit. Both full-length paths are candidates; the substitution has no 31-mer
    context on its right, so the SNV test rejects it and the unauditable-haplotype rule keeps
    B as its own contig (2 contigs). Kills 580 (end test `||` -> `&&`: the SNV test slices
    past the contig end and panics, exit 101) and 225 (rule looks for one matching base:
    B is dropped, 1 contig)."""
    write(d, one_snp(1, 2975, 0.45)[2], args=['--unphased-snv-audit', 'AUDIT'])


def snv_grid_reads(right, nr=150, left=32, nl=4, p=1500, L=3000, n=4000, seed=1):
    """4,000 pairs of strain A plus forward B fragments (B = A with one substitution at p)
    whose mate 1 carries the B allele: nr start `right` nt before p, nl start `left` nt
    before p. The audit samples a read's 31-mers at offsets 0, 3, 6, ... (first 50,000
    pairs), so the B-allele windows sampled 5 or more times are exactly those that the nr
    reads sample: windows p-right, p-right+3, ... up to p (left = 32 keeps the nl reads on the
    same 3-nt grid, and nl = 4 keeps every other window under 5). The nl reads let the B path
    extend past the substitution to full length."""
    rng = random.Random(seed); A = rand_seq(rng, L); B = list(A)
    B[p] = rng.choice([b for b in 'ACGT' if b != A[p]]); B = ''.join(B)
    reads = mix(rng, [(A, 1)], n)
    for back, k in ((right, nr), (left, nl)):
        for _ in range(k):
            Lf = rng.randint(400, 450); frag = B[p - back:p - back + Lf]
            reads.append((frag[:150], rc(frag)[:150]))
    random.Random(3).shuffle(reads)
    return reads

@case
def snv_win3(d):
    """Exactly 3 novel B-allele windows sampled 5 or more times (p-8, p-5, p-2), with the
    audit: the SNV test passes (3 >= 3), B is withheld as a duplicate and the audit writes one
    row with 3 witnesses. Kills 5162 (audit needs more than 3 witnesses: no row)."""
    write(d, snv_grid_reads(8), args=['--unphased-snv-audit', 'AUDIT'])

@case
def snv_win2(d):
    """Exactly 2 such windows (p-5, p-2), with the audit: the SNV test fails, so the
    unauditable-haplotype rule keeps B as its own contig (2 contigs). Kills 576 (window
    test `&&` -> `||`: every novel window counts, B is withheld, 1 contig); also differs on 225."""
    write(d, snv_grid_reads(5), args=['--unphased-snv-audit', 'AUDIT'])


@case
def snv_tiny128(d):
    """A 128-nt strain pair one base apart at 120 (8 nt from the end), B at 45%, 400 pairs of
    100-nt reads from 110-nt fragments (rng seed 5), with the audit. Candidates are exactly
    128 nt; the unauditable-haplotype rule keeps B, and because it compares raw (oriented)
    sequences it also keeps the reverse complements: the reference writes 4 contigs, A, B,
    rc(B) and rc(A). Kills 217 (length floor 129: 2 contigs); 580 also crashes here."""
    rng = random.Random(5); A = rand_seq(rng, 128); B = list(A)
    B[120] = rng.choice([b for b in 'ACGT' if b != A[120]]); B = ''.join(B)
    write(d, mix(rng, [(A, 0.55), (B, 0.45)], 400, rlen=100, ins=(110, 5)),
          args=['--unphased-snv-audit', 'AUDIT'])


# ======================================================== native read fragments (--seeds)
# With --seeds, unused contig slots are filled with intact read sequences that occur in at
# least 15 distinct read pairs and in at least 1% of them (native_fragments/support.rs); a
# read is merged with its first observed mate when they overlap exactly by 16 nt or more
# (rank/fragments.rs). 1,000 pairs of a 3-kb genome keep the 1% share low; one 300-nt seed
# from the genome switches the stage on.

def canon_rand(rng, n):
    """A random read that is its own canonical identity (lexically below its rc)."""
    while True:
        s = 'A' + rand_seq(rng, n - 2) + 'A'
        if s < rc(s): return s

def fragment_base(seed=1, n=1000, L=3000):
    rng = random.Random(seed); G = rand_seq(rng, L)
    return rng, G, mix(rng, [(G, 1)], n)

@case
def frag_support14(d):
    """One unrelated 150-nt read U as mate 1 of exactly 14 distinct pairs (random mates),
    shuffled in. The reference does not retain U (support 14 < 15). Kills 1712 (floor 14: U is
    written as a second, 150-nt contig)."""
    rng = random.Random(1); G = rand_seq(rng, 3000); U = rand_seq(rng, 150)
    reads = mix(rng, [(G, 1)], 1000)
    reads += [(U, rand_seq(rng, 150)) for _ in range(14)]
    random.Random(3).shuffle(reads)
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[G[1000:1300]])

@case
def frag_merge_two(d):
    """U (canonical) in 20 pairs appended at the end; its first pair's mate M = U[-40:] +
    90 nt + U[:20] overlaps U by 40 nt as (U, M) and by 20 nt as (M, U). The reference merges
    on the longest overlap (260-nt fragment). Kills 1613 (`>` -> `<`: the shorter overlap is
    used, 280 nt)."""
    rng, G, reads = fragment_base(); random.Random(3).shuffle(reads)
    U = canon_rand(rng, 150); X = rand_seq(rng, 90)
    reads.append((U, U[-40:] + X + U[:20]))
    reads += [(U, rand_seq(rng, 150)) for _ in range(19)]
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[G[1000:1300]])

@case
def frag_merge_pal(d):
    """As frag_merge_two, but U is mate 2 of its first pair and the mate is M = P + 110 nt +
    rc(P) with P = U[-20:]: U's 20-nt suffix overlaps both M and rc(M), a tie that the
    reference breaks by trying M first. Kills 1637 (the second identity's mate is stored as
    rc(mate 1): rc(M) is tried first and the other 280-nt fragment is written)."""
    rng, G, reads = fragment_base(); random.Random(3).shuffle(reads)
    U = canon_rand(rng, 150); P = U[-20:]; X = rand_seq(rng, 110)
    reads.append((P + X + rc(P), U))
    reads += [(U, rand_seq(rng, 150)) for _ in range(19)]
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[G[1000:1300]])


@case
def frag_extend1(d):
    """1,000 genome pairs (shuffled), then 49,000 identical 20-nt filler pairs (one distinct
    pair; they keep the fragment reads out of the first 50,000 pairs, so the ordinary assembly
    does not seed them), then a canonical read U in 30 pairs and W = U[1:] + one base in 16
    pairs, the first of them (W, U). With --max-contigs 2 the genome contig and U fill both
    slots; W merged with U is U plus one base, and the fragment extension replaces U by it
    (151 nt, one new 31-mer). Kills 1457 (an extension must add more than one k-mer: U stays,
    150 nt)."""
    rng, G, reads = fragment_base(); random.Random(3).shuffle(reads)
    while True:
        U = canon_rand(rng, 150); b = rng.choice('ACGT'); W = U[1:] + b
        if W < rc(W): break
    reads += [('ACGTTGCAACGTTGCAACGT', 'TTGCAACGTTGCAACGTACG')] * 49000
    reads += [(U, rand_seq(rng, 150)) for _ in range(30)]
    reads.append((W, U))
    reads += [(W, rand_seq(rng, 150)) for _ in range(15)]
    write(d, reads, args=['--seeds', 'SEEDS', '--max-contigs', '2'], seeds=[G[1000:1300]])


# ======================================================== read-backed index cap (read_backed/index/cap.rs)

@case
def rep9x70(d):
    """A 6-kb genome holding 9 dispersed exact copies of one 70-nt unit, 6,000 pairs. The
    read-backed index drops 31-mers placed more than 8 times on one contig, so the 40 windows
    inside each copy (360 windows, about 6% of the contig) get no depth and the contig is
    no longer "uniformly supported", so it is written as 3 overlapping tiles (8 copies: one
    contig). Kills 2291 (cap 9: the copies keep their depth, one 5,993-nt contig)."""
    rng = random.Random(1); U = rand_seq(rng, 70)
    gap = (6000 - 9 * 70) // 10; G = ''
    for _ in range(9): G += rand_seq(rng, gap) + U
    G += rand_seq(rng, 6000 - len(G))
    write(d, mix(rng, [(G, 1)], 6000))


# ======================================================== pair cover breadth (choice/cover/mod.rs)

def hole_late(reads, g, holes):
    """Pairs with a mate that overlaps a hole [h, h+w) of molecule g (found by exact match of
    the mate or its rc) go to the end, after the others (here more than 80,000 pairs), so the
    read-backed statistics, which use the first 80,000 pairs, see no depth there."""
    def span(m):
        i = g.find(m)
        if i < 0: i = g.find(rc(m))
        return (i, i + len(m)) if i >= 0 else None
    early, late = [], []
    for p in reads:
        hit = any((s := span(m)) and any(s[0] < h + w and s[1] > h for h, w in holes) for m in p)
        (late if hit else early).append(p)
    return early + late

@case
def pc_tie95(d):
    """Two 3,010-nt strains, B = A with 8% random substitutions, 50:50, 95,000 pairs; the B
    pairs touching B 800-845 or 2,000-2,052 go last. B's 31-mers are nearly all its own, so
    only B's paths lose depth there: the pair-cover components on B have exactly 2,831 of 2,980
    windows read-covered (95.00%), still qualified, and the pair cover writes components 0,1.
    Kills 2689 (`>=` -> `>`: the tie fails) and 2709 (floor 96%): the pair cover no longer
    fires and the rescue writes two reservoir contigs instead."""
    rng = random.Random(1); rand_seq(rng, 0); A = rand_seq(rng, 3010); B = diverge(rng, A, 0.08)
    reads = mix(rng, [(A, 0.5), (B, 0.5)], 95000)
    write(d, hole_late(reads, B, [(800, 45), (2000, 52)]))


@case
def res500(d):
    """Two 500-nt strains, B = A with 8% random substitutions, 50:50, 8,000 pairs. The paths
    are exactly 500 nt, the reservoir pool keeps them (length >= 500), and the rescue writes
    two reservoir contigs. Kills 1007 (pool needs more than 500 nt: no rescue, the novel-path
    append writes 3 contigs)."""
    rng = random.Random(1); rand_seq(rng, 0); A = rand_seq(rng, 500); B = diverge(rng, A, 0.08)
    write(d, mix(rng, [(A, 0.5), (B, 0.5)], 8000))


# The cases that catch at least one audit change.
LOCKED = ['col5_dup1600', 'col5_half', 'frag_extend1', 'frag_merge_pal', 'frag_merge_two', 'frag_support14', 'pc_tie95', 'rep9x70', 'res500', 'snv_end2975', 'snv_tiny128', 'snv_win2', 'snv_win3', 'ts6', 'ts6_d20k', 'ts6_d500', 'ts6_fwd', 'ts6_twin1000', 'ts8']
