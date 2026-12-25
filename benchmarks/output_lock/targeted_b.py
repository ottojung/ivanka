"""Targeted lock inputs, second round (Intent 027, milestone 1).

Same conventions as targeted.py: each case is a folder with R1.fastq.gz and
R2.fastq.gz (gzip mtime 0), optional args.txt and seeds.fasta. Each case's
docstring names the audit changes it catches. Cases that were tried and caught
nothing are built here too, so the attempts can be repeated, but only the
ones in LOCKED run in the lock.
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



# ---------------------------------------------------------------- MAS extension (--mas-anchor)
# The solid seed k-mers are counted on the first 50,000 pairs only. A filler of
# 50,000 pairs (300 distinct pairs of a 2-kb genome G, repeated) comes first, so the
# reads of a separate 220-nt region R that follow never seed the ordinary assembly,
# and R is too short (190 k-mers) for the residual stage's 200-novel-k-mer floor.
# R is then recovered only by the seeded native-fragment stage: its read
# X = R[0:150] has 35+ distinct mates, its first mate merges it into W = R[0:180],
# which is retained; the read Z = rc(R[70:220]) (fewer mates) merges with X into
# Y = R[0:220], which contains W and is the only extension candidate. Under
# --mas-anchor, Y is taken only if every k-mer crossing W's boundary is covered by
# at least 3 distinct anchors (pairs joining exactly to Y whose extending mate
# overlaps W's end by a distinct length). The reference writes [G, Y] when the
# floor is met and [G, W] when it is not.

def filler(rng, glen=2000, distinct=300, total=50000):
    G = rand_seq(rng, glen)
    base = fragments(rng, [(G, 1)], distinct)
    return G, [base[i % distinct] for i in range(total)]

def _mas(d, anchors, nXm=34, nZm=25, seed=21, rseed=5):
    rng = random.Random(seed)
    G, reads = filler(rng)
    R = rand_seq(random.Random(1000 + rseed), 220)
    X = R[0:150]
    amp = [(X, rc(R[30:180]))]                                  # X's first pair: W = R[0:180]
    amp += [(R[0:a], rc(R[b:220])) for a, b in anchors]          # pairs that join to Y
    amp += [(X, rc(R[30 + j:180 + j])) for j in range(1, nXm + 1)]
    Z = rc(R[70:220])
    amp += [(Z, R[j:150 + j]) for j in range(1, nZm + 1)]
    write(d, reads + amp, args=['--seeds', 'SEEDS', '--max-contigs', '2', '--mas-anchor'],
          seeds=[G[500:650]])

@case
def mas_floor3(d):
    """MAS extension with exactly 3 anchors (mate overlaps 80, 70, 60 nt): the reference
    extends W (180 nt) to Y (220 nt). Kills changes that stop the extension or raise the
    floor (see kills2.json; e.g. 1475, 1537, 1533)."""
    _mas(d, ((150, 70), (150, 80), (150, 90)))

@case
def mas_floor2(d):
    """MAS extension refused: the k-mer R[150:181] (the window crossing W's end by one
    base) has 2 anchors, every other boundary window 3; the reference writes W. Kills
    1538 (floor 3 -> 2) and 1542 (that last boundary window is not scored)."""
    _mas(d, ((150, 70), (150, 80), (180, 151), (180, 152)))

@case
def mas_overlap25(d):
    """MAS extension with 3 anchors; the third pair's left mate R[0:185] contains W, so it
    anchors at overlap 180 (not through its 25-nt right mate). The reference extends.
    Same kills as mas_floor3; does NOT kill 1480 (see mas_dupkey25)."""
    _mas(d, ((150, 70), (150, 80), (185, 155)))



def _mas_pairs(d, pairs, nXm=34, nZm=25, seed=21, rseed=5):
    """Like _mas, but `pairs` lists explicit (mate1, mate2) intervals of R: each entry is
    ((start, end, forward?), (start, end, forward?))."""
    rng = random.Random(seed)
    G, reads = filler(rng)
    R = rand_seq(random.Random(1000 + rseed), 220)
    X = R[0:150]
    get = lambda s, e, fwd: R[s:e] if fwd else rc(R[s:e])
    amp = [(X, rc(R[30:180])), (X, rc(R[70:220]))]
    amp += [(get(*m1), get(*m2)) for m1, m2 in pairs]
    amp += [(X, rc(R[30 + j:180 + j])) for j in range(1, nXm + 1)]
    Z = rc(R[70:220])
    amp += [(Z, R[j:150 + j]) for j in range(1, nZm + 1)]
    write(d, reads + amp, args=['--seeds', 'SEEDS', '--max-contigs', '2', '--mas-anchor'],
          seeds=[G[500:650]])

@case
def mas_dupkey25(d):
    """Anchors are keyed by (contig, overlap). Pair (R[0:190], rc R[100:220]) takes key 180;
    a later pair (rc R[155:220], R[0:185]) anchors through its first mate at overlap exactly
    25 (a new key, so it counts: floor 3, the reference extends). Kills 1480: with 25
    rejected the pair falls through to its second mate, key 180 again, is skipped, floor 2."""
    _mas_pairs(d, [((0, 190, True), (100, 220, False)), ((155, 220, False), (0, 185, True))])

# ---------------------------------------------------------------- contained-primary rule
# Two strains share a 3,000-nt genome A: strain 1 is A plus a 20-nt tail (2,000
# pairs), strain 2 is A followed by a low-depth extension E (300+ pairs). The
# assembler writes two paths: C = A + tail and the longer primary P = A + E. The
# contained rule (primary/contained.rs) makes C lead when C is 40%-67% of P's
# length, nearly every pair on C also places on P, C holds at least 15% of the
# distinct pairs and P's own pairs are at most half as dense per base.

def _detour(d, le=2000, ne=300, nq=0, la=3000, na=2000, tl=20, lq=800, seed=41):
    rng = random.Random(seed)
    A = rand_seq(rng, la); E = rand_seq(rng, le)
    tail = rand_seq(random.Random(99), tl)
    reads = fragments(rng, [(A + tail, na), (A + E, ne)], na + ne)
    rng.shuffle(reads)
    if nq:   # an unrelated 800-nt genome Q dilutes C's share of the distinct pairs
        Q = rand_seq(rng, lq); reads = reads + fragments(rng, [(Q, 1)], nq, ins=(250, 30))
        rng.shuffle(reads)
    write(d, reads)

@case
def contained20(d):
    """E = 2,000 nt: the contained rule fires (C, 3,015 nt, replaces P, 4,807 nt, as the
    first contig). Kills changes that disable the rule or need three eligible paths
    (see kills2.json; e.g. 3091, 3050, 3112)."""
    _detour(d)

@case
def contained_lo(d):
    """E = 5,000 nt, 600 pairs: C is 37.8% of P, under the 40% lower length bound, so
    the reference keeps P (one contig). Kills 3102 (bound lowered to 33%)."""
    _detour(d, le=5000, ne=600)

@case
def contained_hi(d):
    """E = 1,000 nt: C is 76% of P, over the 2/3 upper length bound, so the reference
    keeps P. Kills 3086 (upper bound made almost unbounded)."""
    _detour(d, le=1000, ne=300)

@case
def contained_q15(d):
    """contained20 plus 13,400 pairs of an unrelated 800-nt genome: C's share of the
    distinct pairs sits just above the 15% floor (13,500 pairs of Q already stop the
    rule). Kills 3127 (floor 16%)."""
    _detour(d, nq=13400)


FILLER = ('ACGTTGCAACGTTGCAACGT', 'TTGCAACGTTGCAACGTACG')   # 20-nt mates: no 31-mer, never placed

def _hole_detour(d, h0, w, la=3000, le=2000, na=2000, ne=300, tl=20, seed=41, nfill=80000, rlen=150):
    """contained20's reads, but every pair with a mate overlapping A[h0:h0+w] is moved
    behind 80,000 pairs (filler of identical 20-nt pairs), so the read-backed statistics,
    counted on the first 80,000 pairs only, see a depth hole there; assembly still uses
    every pair. This sets C's read-covered breadth exactly."""
    rng = random.Random(seed)
    A = rand_seq(rng, la); E = rand_seq(rng, le)
    tail = rand_seq(random.Random(99), tl)
    haps = [(A + tail, na), (A + E, ne)]; tot = na + ne; fr = []
    for _ in range(tot):
        x = rng.random() * tot
        for g, f in haps:
            x -= f
            if x <= 0: break
        L = min(max(rlen, int(rng.gauss(350, 50))), len(g)); st = rng.randint(0, len(g) - L)
        frag = g[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        fr.append(((frag[:rlen], rc(frag)[:rlen]), (st, st + L)))
    rng.shuffle(fr)
    hit = lambda s, e: any(a < h0 + w and b > h0 for a, b in ((s, s + rlen), (e - rlen, e)))
    early = [p for p, (s, e) in fr if not hit(s, e)]; late = [p for p, (s, e) in fr if hit(s, e)]
    write(d, early + [FILLER] * (nfill - len(early)) + late)

@case
def hole_tie95(d):
    """C (3,010 nt, 2,980 windows) has exactly 2,831 read-covered windows = 95.00%; the
    contained rule still fires. Kills 3062 (> instead of >=) and 3108 (denominator + 1)."""
    _hole_detour(d, 1501, 110)

@case
def hole_96(d):
    """C's read-covered breadth is about 95.7% (rule fires). Kills 3110 (floor 96%)."""
    _hole_detour(d, 1500, 90)

@case
def hole_lt95(d):
    """C's read-covered breadth just under 95%: the rule does not fire (P stays primary).
    Kills 3091 (breadth test made always true)."""
    _hole_detour(d, 1501, 111)

# ---------------------------------------------------------------- complete-pair and discordant primary rules
# As above, but the extension E of strain 2 carries a copy of a stretch of A, so
# the primary P = A + E is "repeated" (2% or more of its 31-mers occur twice) and
# its pairs in that stretch place ambiguously. The shorter C = A + tail then has
# more complete pairs, and primary/mod.rs switches the primary to C (through
# primary_choice.rs or, when the 5:4 margin fails, through discordant.rs).

def _rdetour(d, e1=200, e2=200, dl=300, ne=300, nq=0, nshort=0, extra=0, la=3000, ds=1000, na=2000, tl=20, lq=800, seed=61):
    rng = random.Random(seed)
    A = rand_seq(rng, la); E = rand_seq(rng, e1) + A[ds:ds + dl] + rand_seq(rng, e2)
    tail = rand_seq(random.Random(99), tl)
    reads = fragments(rng, [(A + tail, na), (A + E, ne)], na + ne)
    rng.shuffle(reads)
    if nq:
        Q = rand_seq(rng, lq); reads = reads + fragments(rng, [(Q, 1)], nq, ins=(250, 30))
        rng.shuffle(reads)
    if extra:    # `extra` unrelated 600-nt genomes, 300 pairs each
        r88 = random.Random(88)
        for _ in range(extra):
            g = rand_seq(r88, 600); reads += fragments(r88, [(g, 1)], 300, ins=(250, 30))
        r88.shuffle(reads)
    if nshort:   # distinct random 20-nt pairs: no 31-mer, never placed; they only dilute pair shares
        r77 = random.Random(77)
        reads = reads + [(rand_seq(r77, 20), rand_seq(r77, 20)) for _ in range(nshort)]
        r77.shuffle(reads)
    write(d, reads)

@case
def rep_discordant(d):
    """E = 200 + 300 (copy of A[1000:1300]) + 200 nt: the complete-pair margin fails and
    the discordant-breadth rule switches the primary to C (output: C alone)."""
    _rdetour(d)

@case
def rep_choice(d):
    """E = 300 + 400 (copy of A[1000:1400]) + 300 nt, 600 strain-2 pairs: the
    complete-pair choice itself switches the primary to C."""
    _rdetour(d, e1=300, e2=300, dl=400, ne=600)


@case
def rep_q3000(d):
    """rep_discordant plus 3,000 pairs of an unrelated 800-nt genome Q: the discordant rule
    still switches to C (output C, Q). Kills 3146: with the primary test inverted, the
    pairs on neither path (Q's) count as losses and the rule no longer fires; the output
    becomes three contigs."""
    _rdetour(d, nq=3000)

@case
def rep_dl280(d):
    """As rep_q3000 with a 280-nt copy: neither primary rule fires (probe case)."""
    _rdetour(d, nq=3000, dl=280)

@case
def rep_dl220(d):
    """As rep_q3000 with a 220-nt copy: the complete-pair choice fires (probe case)."""
    _rdetour(d, nq=3000, dl=220)


@case
def rep_floor15(d):
    """rep_dl220's genomes (no Q) plus 12,540 distinct 20-nt pairs: C's complete-pair share
    falls just under 15% (12,460 still fire), so neither rule switches. Kills 3262
    (floor about 14.85%)."""
    _rdetour(d, dl=220, nshort=12540)

@case
def rep_floor_disc(d):
    """rep_discordant plus 12,463 distinct 20-nt pairs: C's share is just under the
    discordant rule's 15% floor (12,462 still fire). Kills 3168 (support counted +1)."""
    _rdetour(d, nshort=12463)


@case
def rep16(d):
    """rep_q3000 plus 13 unrelated 600-nt genomes: exactly 16 read-backed candidates, and
    the complete-pair rule still switches the primary. Kills 3225 (rule skipped at 16)."""
    _rdetour(d, nq=3000, extra=13)

# ---------------------------------------------------------------- independent-path eligibility (choice/paths.rs)

@case
def q500(d):
    """contained20 plus 3,000 pairs of an unrelated 500-nt genome Q, which assembles to a
    contig of exactly 500 nt and is appended as a novel independent path. Kills 2838
    (path length floor 501)."""
    _detour(d, nq=3000, lq=500)

@case
def q_hole(d):
    """contained20 plus 3,000 pairs of an unrelated 800-nt genome Q whose pairs touching
    Q[300:480] come after 80,000 pairs (20-nt filler), so Q's read-covered breadth is
    about 70%: under the 80% floor for an independent path. Probe for 2840 (floor 67%)."""
    rng = random.Random(41)
    A = rand_seq(rng, 3000); E = rand_seq(rng, 2000)
    tail = rand_seq(random.Random(99), 20)
    reads = fragments(rng, [(A + tail, 2000), (A + E, 300)], 2300)
    rng.shuffle(reads)
    Q = rand_seq(rng, 800); early, late = [], []
    for _ in range(3000):
        L = max(150, int(rng.gauss(250, 30))); st = rng.randint(0, 800 - L)
        frag = Q[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        hit = any(a < 480 and b > 300 for a, b in ((st, st + 150), (st + L - 150, st + L)))
        (late if hit else early).append((frag[:150], rc(frag)[:150]))
    early = reads + early; rng.shuffle(early)
    write(d, early + [FILLER] * (80000 - len(early)) + late)


# The cases that catch at least one audit change; generate() writes these.
LOCKED = ['contained20', 'contained_hi', 'contained_lo', 'contained_q15', 'hole_96', 'hole_lt95', 'hole_tie95', 'mas_dupkey25', 'mas_floor2', 'mas_floor3', 'mas_overlap25', 'q500', 'q_hole', 'rep16', 'rep_dl220', 'rep_floor15', 'rep_floor_disc', 'rep_q3000']
