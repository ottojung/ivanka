"""Targeted lock inputs, third round (Intent 027, milestone 1).

Same conventions as targeted.py and targeted_b.py. Each case's docstring
names the audit changes it catches; only the cases in LOCKED run in the lock.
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

def pair_of(frag, rlen=150, rlen2=None):
    """One pair read from both ends of an exact fragment (R1 forward)."""
    return (frag[:rlen], rc(frag)[:rlen if rlen2 is None else rlen2])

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

CASES = {}
def case(f): CASES[f.__name__] = f; return f


FILLER = ('ACGTTGCAACGTTGCAACGT', 'TTGCAACGTTGCAACGTACG')   # 20-nt mates: no 31-mer, never placed

def mutate(rng, s, n):
    """s with n random substitutions at distinct positions (away from the ends)."""
    s = list(s); pos = rng.sample(range(40, len(s) - 40), n)
    for p in pos: s[p] = rng.choice([b for b in 'ACGT' if b != s[p]])
    return ''.join(s)

def mix(rng, haps, pairs, **kw):
    reads = fragments(rng, haps, pairs, **kw); rng.shuffle(reads); return reads

# ================================================================= cases

def placed_fragments(rng, haps, pairs, rlen=150, ins=(350, 50)):
    """Like fragments(), but returns ((mate1, mate2), (start, end)) with genome coordinates."""
    tot = sum(f for _, f in haps); out = []
    for _ in range(pairs):
        x = rng.random() * tot
        for g, f in haps:
            x -= f
            if x <= 0: break
        L = min(max(rlen, int(rng.gauss(*ins))), len(g)); st = rng.randint(0, len(g) - L)
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        out.append(((frag[:rlen], rc(frag)[:rlen]), (st, st + L)))
    return out

def hole_order(fr, h0, w, rlen=150, nfill=80000):
    """Pairs with a mate overlapping [h0, h0+w) go after 80,000 pairs (20-nt filler), so the
    read-backed statistics (first 80,000 pairs only) see a depth hole there."""
    hit = lambda s, e: any(a < h0 + w and b > h0 for a, b in ((s, s + rlen), (e - rlen, e)))
    early = [p for p, (s, e) in fr if not hit(s, e)]; late = [p for p, (s, e) in fr if hit(s, e)]
    return early + [FILLER] * (nfill - len(early)) + late

def mix2(snps, m, n=4000, nshort=0, extraA=0, L=3000, seed=None, shortseed=77):
    """Two strains: A (random) and B = A with `snps` substitutions, B at fraction m.
    Optional extra exact pairs of A (extraA) and distinct 20-nt pairs (nshort, never placed;
    they only enlarge the distinct-pair total that the rescue shares are measured on)."""
    rng = random.Random(seed if seed is not None else snps * 100 + int(m * 100))
    A = rand_seq(rng, L); B = mutate(rng, A, snps)
    reads = mix(rng, [(A, 1 - m), (B, m)], n)
    if extraA: reads += fragments(random.Random(5), [(A, 1)], extraA)
    if nshort:
        r = random.Random(shortseed); reads += [(rand_seq(r, 20), rand_seq(r, 20)) for _ in range(nshort)]
    if nshort or extraA: random.Random(3).shuffle(reads)
    return A, B, reads

# ---------------------------------------------------------------- reservoir-pair rescue (rescue/search.rs)
# Two strains 20 SNPs apart (B at 35%): the main selection writes one contig, and the
# rescue stage's reservoir-pair search adds B (output [A, reservoir_1]). The search
# measures the smaller strain's exclusive pairs against the distinct-pair total, which
# distinct 20-nt pairs enlarge without placing anywhere.

@case
def rt_508(d):
    """mix2(20 SNPs, 35%) plus 508 distinct 20-nt pairs: distinct-pair total 4,500, B's
    exclusive pairs 451 = 10.02% (the floor is 10%: at 4,512 the search fails and the
    residual graph writes a different second contig). Kills 4572 (floor about 10.1%) and
    4573 (floor 11%)."""
    write(d, mix2(20, 0.35, nshort=508)[2])

@case
def dil60_5000(d):
    """mix2(60 SNPs, 45%) plus 5,000 distinct 20-nt pairs: placed pairs 3,941 are under half
    of the 8,993 distinct pairs, so the reservoir search stops and the residual graph writes
    the second contig. Kills 4555 (stop only under a third: the reservoir pair is written)."""
    write(d, mix2(60, 0.45, nshort=5000)[2])

# ---------------------------------------------------------------- residual-graph rescue (rescue/residual_graph)

@case
def tie_90_13_249(d):
    """Two strains 90 SNPs apart, B at 13% (seed 1), plus 249 extra exact pairs of A: the
    residual-graph admission's best alternative has exactly 206 novel pairs of 4,120 placed
    = 5.00% (floor 5%, >=), and the residual graph writes B's path. Kills 4110 (> instead of
    >=: no alternative, the novel paths are appended instead, 3 contigs)."""
    write(d, mix2(90, 0.13, extraA=249, seed=1)[2])

def mix2_snphole(snps, m, nhole, n=4000, nshort=0, seed=None, rlen=150, skip=0):
    """mix2's strains, but the B pairs with a mate covering one of `nhole` SNP sites (sites
    `skip`.. in order, each at least 62 nt from the next chosen one) go after 80,000 pairs:
    B's read-covered breadth then lacks up to 31 windows per site, while A's depth there
    is unchanged (A's pairs stay)."""
    rng = random.Random(seed if seed is not None else snps * 100 + int(m * 100))
    A = rand_seq(rng, 3000); B = mutate(rng, A, snps)
    sites = [i for i in range(len(A)) if A[i] != B[i]]
    chosen = []
    for s in sites[skip:]:
        if all(abs(s - c) >= 62 for c in chosen) and 100 < s < len(A) - 100: chosen.append(s)
        if len(chosen) == nhole: break
    early, late = [], []
    for _ in range(n):
        isb = rng.random() < m; g = B if isb else A
        L = min(max(rlen, int(rng.gauss(350, 50))), len(g)); st = rng.randint(0, len(g) - L)
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        p = (frag[:rlen], rc(frag)[:rlen])
        hit = isb and any(a <= c < b for c in chosen for a, b in ((st, st + rlen), (st + L - rlen, st + L)))
        (late if hit else early).append(p)
    if nshort:
        r = random.Random(77); early += [(rand_seq(r, 20), rand_seq(r, 20)) for _ in range(nshort)]
        random.Random(3).shuffle(early)
    return early + [FILLER] * (80000 - len(early)) + late

# ---------------------------------------------------------------- pair cover (choice/cover)

@case
def two_s90_m13(d):
    """Two strains 90 SNPs apart, B at 13% (seed 1): several mosaic paths; the residual graph
    writes B's path. Kills 2652 (pair cover's novel count wraps below zero, so a pair of
    mosaics with too few novel pairs is admitted and replaces the output)."""
    write(d, mix2(90, 0.13, seed=1)[2])

@case
def two_s90_m11(d):
    """As two_s90_m13 with B at 11%: the reference appends two novel paths (3 contigs).
    Kills 2652 (pair cover then admits a mosaic pair: 2 contigs)."""
    write(d, mix2(90, 0.11, seed=1)[2])

def rep_pair(snps, m, n=4000, seed=1, r0=1000, r1=2000, rl=45, pre=('A', 'C')):
    """mix2's strains with an exact rl-nt repeat at r0 and r1 (SNPs kept out of both copies),
    the copies preceded by the bases `pre`."""
    rng = random.Random(seed)
    A = list(rand_seq(rng, 3000)); A[r1:r1 + rl] = A[r0:r0 + rl]; A[r0 - 1], A[r1 - 1] = pre
    A = ''.join(A); B = list(mutate(rng, A, snps))
    for lo in (r0 - 1, r1 - 1):
        B[lo:lo + rl + 1] = A[lo:lo + rl + 1]
    B = ''.join(B)
    return A, B, mix(rng, [(A, 1 - m), (B, m)], n)

# ---------------------------------------------------------------- circle repair (read_backed/circle)
# A linear genome R + V + R with a short terminal repeat R (under the 125-nt support window):
# the assembler closes the path into a cycle (R V)(R V)... and the circle repair reopens it at
# the one junction no read supports (V's end -> R -> V's start), IVANKA_READ_BACKED_REOPENED_CYCLE.

def _rvr(d, lv, lr):
    rng = random.Random(lv + lr); R = rand_seq(rng, lr); V = rand_seq(rng, lv)
    write(d, mix(rng, [(R + V + R, 1)], 3000))

@case
def rvr_3000_100(d):
    """R 100 nt, V 3,000 nt: the closed path (core 3,100 nt plus its terminal duplicate) is
    between 3,524 and 4,035 nt, and the reference writes one 3,464-nt contig, longer than the
    3,200-nt genome (it repeats sequence from both ends). Kills 1972 (repair needs 4,036 nt:
    the closed path stays, 2 contigs)."""
    _rvr(d, 3000, 100)

@case
def rvr_3300_60(d):
    """R 60 nt, V 3,300 nt: as rvr_3000_100 (one 3,692-nt contig from a 3,420-nt genome). Kills 1972."""
    _rvr(d, 3300, 60)

# ---------------------------------------------------------------- collapsed-repeat split (independent/split/collapse.rs)

def fus3(lx=1200, lr=250, ly=1200, k=2, wb=1.0, n=4000, seed=2):
    """Two molecules X + R1 and R2 + Y, where R1 and R2 are copies of a repeat R with k SNPs
    each (R1 in its last third, R2 in its first third). The assembler joins them through R
    into one contig X + R + Y."""
    rng = random.Random(seed); X, R, Y = (rand_seq(rng, l) for l in (lx, lr, ly))
    def sn(s, lo, hi):
        s = list(s)
        for p in rng.sample(range(lo, hi), k): s[p] = rng.choice([b for b in 'ACGT' if b != s[p]])
        return ''.join(s)
    R1 = sn(R, 2 * lr // 3, lr - 5); R2 = sn(R, 5, lr // 3)
    return mix(rng, [(X + R1, 1.0), (R2 + Y, wb)], n)

@case
def f3_r250_k2_w10(d):
    """fus3 with 1,200-nt X and Y: one joined contig of 2,643 nt, under the collapsed-repeat
    split's 3,000-nt minimum, so the reference writes it whole. Kills 3559 and 3580 (minimum
    lowered to about 2,000 / 2,500 nt: the contig is split in two)."""
    write(d, fus3())

# ---------------------------------------------------------------- pair cover length ratio (choice/cover/search.rs)

@case
def fxa_900_6(d):
    """Two molecules X + R + Z (X, Z 1,200 nt) and W + R + Y (W, Y 900 nt, weight 0.6) sharing a
    150-nt repeat R: four paths (the two molecules and two mosaics). The only pair that would
    cover the pairs is 1,943 vs 2,536 nt (ratio 0.77, under the 0.8 limit), so the reference
    appends two novel paths (3 contigs). Kills 2747 (ratio limit 0.6: the pair cover fires)."""
    rng = random.Random(2); X, Z = rand_seq(rng, 1200), rand_seq(rng, 1200)
    W, Y = rand_seq(rng, 900), rand_seq(rng, 900); R = rand_seq(rng, 150)
    write(d, mix(rng, [(X + R + Z, 1.0), (W + R + Y, 0.6)], 4000))


# The cases that catch at least one audit change.
LOCKED = ['dil60_5000', 'f3_r250_k2_w10', 'fxa_900_6', 'rt_508', 'rvr_3000_100', 'rvr_3300_60',
          'tie_90_13_249', 'two_s90_m11', 'two_s90_m13']
