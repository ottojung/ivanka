"""Targeted lock inputs, fifth round (Intent 027, milestone 1).

Built for audit B, the second mutation sample (400 single-token changes drawn on
the beta.1 tree, December 30 2026). Same conventions as targeted.py and
targeted_b.py to targeted_d.py, whose helpers this module reuses. Each case's
docstring names the audit changes it catches; only the cases in LOCKED run in the
lock. benchmarks/output_lock/auditB-classification.tsv lists every change that
audit B left uncaught and how it was settled.
"""
import random

from benchmarks.output_lock.targeted_b import FILLER, _detour
from benchmarks.output_lock.targeted_c import mix2
from benchmarks.output_lock.targeted_d import (canon_rand, fragment_base, fragments, mix,
                                               one_snp, rand_seq, rc, short_pairs, write)

CASES = {}
def case(f): CASES[f.__name__] = f; return f

def _plain():
    rng = random.Random(1); g = rand_seq(rng, 3000)
    return fragments(rng, [(g, 1)], 2000)

# ======================================================== input checking and command line

@case
def len65535(d):
    """2,000 pairs of a 3-kb genome plus one pair whose first read is 65,535 nt, the
    longest read the u16 index accepts. Catches 923 (reads of 65,535 nt rejected:
    exit 1 instead of a contig)."""
    rng = random.Random(9)
    write(d, _plain() + [(rand_seq(rng, 65535), rand_seq(rng, 150))])

@case
def maxc0(d):
    """--max-contigs 0: the reference refuses it (exit 1). Catches 5220 (range test `||`
    -> `&&`: the value is accepted and an empty FASTA is written)."""
    write(d, _plain(), args=['--max-contigs', '0'])

@case
def seeds6x_c3(d):
    """seeds6x (six unrelated 1.5-kb genomes, one 150-nt --seeds contig each) with
    --max-contigs 3: the seed quota is max(3 / 3, 1) = 1. Catches 4928 (quota floor 2:
    a second seed is extended)."""
    rng = random.Random(2)
    gs = [rand_seq(rng, 1500) for _ in range(6)]
    reads = []
    for g in gs: reads += fragments(rng, [(g, 1)], 125)
    rng.shuffle(reads)
    write(d, reads, args=['--seeds', 'SEEDS', '--max-contigs', '3'],
          seeds=[g[600:750] for g in gs])

# ======================================================== SNV alternative test near the left end (--unphased-snv-audit)
# one_snp(2, pos, 0.45): a 3-kb strain pair one base apart, B at 45%, with the audit.
# The candidates hold the substitution at the same offset as the genome.

@case
def snv2_at30(d):
    """Substitution at offset 30: the SNV test needs 31 nt of context on the left, so it
    rejects B and the unauditable-haplotype rule keeps B as a second contig. Catches 593
    (left bound 30: the test passes and B is withheld)."""
    write(d, one_snp(2, 30, 0.45)[2], args=['--unphased-snv-audit', 'AUDIT'])

@case
def snv2_at31(d):
    """Substitution at offset 31, the first one the SNV test accepts: B is withheld and the
    audit writes its row. Catches 5185 (the audit's own left bound 32: no row)."""
    write(d, one_snp(2, 31, 0.45)[2], args=['--unphased-snv-audit', 'AUDIT'])

# ======================================================== disjoint single-component supplement (independent/single)
# A 3-kb genome A and an unrelated genome Q. When Q's exclusive pairs are under 15% of the
# placed pairs, choice::additional skips Q and the supplement decides whether Q is written
# as a conditioned pair (`ivanka_2`) or only as a novel path (`ivanka_novel`): it accepts Q
# when Q's single-mate share of the assigned pairs is within three null standard
# deviations of 15% (threshold.rs). IVANKA_SINGLE_MATE prints the counts
# [unknown, primary, other, ambiguous].

def _aq(lq, m, n, seed=7):
    rng = random.Random(seed); A = rand_seq(rng, 3000); Q = rand_seq(rng, lq)
    return A, Q, mix(rng, [(A, 1 - m), (Q, m)], n)

@case
def aqq_125(d):
    """Q 700 nt at 12.5%, 1,000 pairs: Q's share is 118 of 1,000 assigned (11.8%), under the
    12% early floor, so the reference rejects Q (novel path). Catches 3433 (floor 11%) and
    3406 (`||` -> `&&`: no early return; 11.8% is within 3 sd at this total)."""
    write(d, _aq(700, 0.125, 1000)[2])

@case
def aqq_tie12(d):
    """aqq_125 with two A pairs dropped and two Q pairs added: exactly 120 of 1,000 (12%),
    accepted (conditioned pair). Catches 3381 (`<` -> `<=` at the 12% floor: rejected)."""
    A, Q, reads = _aq(700, 0.125, 1000)
    out, k = [], 0
    for p in reads:
        if k < 2 and (p[0] in A or rc(p[0]) in A):
            k += 1; continue
        out.append(p)
    write(d, out + fragments(random.Random(99), [(Q, 1)], 2))

@case
def aqs_130(d):
    """Q 2,000 nt at 13%, 4,000 pairs: 531 of 3,987 assigned, the first count inside the 3-sd
    band (accepted). Catches 3441 (band 9 * t * 14 * 85: 531 rejected)."""
    write(d, _aq(2000, 0.13, 4000)[2])

@case
def aqs_130_d1(d):
    """aqs_130 with its first Q pair removed: 530 of 3,986, just outside the band
    (rejected). Catches 3440 (band 9 * t * 16 * 85: accepted)."""
    A, Q, reads = _aq(2000, 0.13, 4000)
    out, k = [], 0
    for p in reads:
        if k < 1 and (p[0] in Q or rc(p[0]) in Q):
            k += 1; continue
        out.append(p)
    write(d, out)

@case
def aqf_128_160(d):
    """Q at 12.8% plus 160 distinct 20-nt pairs: counts [160, 3464, 523, 0] of 4,147, outside
    the 3-sd band, and placed pairs are over two thirds of the total, so the membership
    fallback is off and Q is rejected. Catches 3355 (`placed * 3` -> `placed + 3`: the
    fallback is on, possible_boundary accepts Q)."""
    reads = _aq(2000, 0.128, 4000)[2] + short_pairs(160)
    random.Random(3).shuffle(reads); write(d, reads)

def _aq_hole(d, w, m, h0=800):
    """_aq(2000, m, 4000), but Q pairs with a mate overlapping Q[h0:h0+w] go after 80,000
    pairs (identical 20-nt filler), so Q's read-covered breadth has a hole there."""
    A, Q, reads = _aq(2000, m, 4000)
    def touches(s):
        for x in (s, rc(s)):
            i = Q.find(x)
            if i >= 0 and i < h0 + w and i + len(x) > h0: return True
        return False
    early = [p for p in reads if not (touches(p[0]) or touches(p[1]))]
    late = [p for p in reads if touches(p[0]) or touches(p[1])]
    write(d, early + [FILLER] * (80000 - len(early)) + late)

@case
def aqh_50_165(d):
    """Q at 16.5% with a 50-nt hole: Q covers 1,851 of 1,956 windows (94.6%), under the
    supplement's 95% breadth floor, so the reference writes Q as a novel path. Catches 3361
    (floor 95/101, about 94.1%: Q is accepted as a conditioned pair)."""
    _aq_hole(d, 50, 0.165)

# ======================================================== primary support (choice/paths.rs primary_supported)
# A at 35% (3 kb, the primary) and an unrelated 1-kb Q at 65%, plus distinct 20-nt pairs.
# The primary's 1,398 exclusive pairs must be 15% of all distinct pairs; when they are,
# Q is added by choice::additional (ivanka_2), otherwise it is only a novel path.

def _ps(nshort):
    rng = random.Random(7); A = rand_seq(rng, 3000); Q = rand_seq(rng, 1000)
    reads = mix(rng, [(A, 0.35), (Q, 0.65)], 4000) + short_pairs(nshort)
    random.Random(3).shuffle(reads); return reads

@case
def ps_5000(d):
    """5,000 short pairs: 1,398 of 8,972 (15.6%), supported. Catches 2850 (floor 16%)."""
    write(d, _ps(5000))

@case
def ps_5400(d):
    """5,400 short pairs: 1,398 of 9,372 (14.9%), not supported. Catches 2848 (floor about
    14.85%)."""
    write(d, _ps(5400))

# ======================================================== path breadth (choice/paths.rs eligible_paths)

def _q_hole(d, w, h0=300, lq=800):
    """targeted_b.q_hole with a hole of width w in Q."""
    rng = random.Random(41)
    A = rand_seq(rng, 3000); E = rand_seq(rng, 2000)
    tail = rand_seq(random.Random(99), 20)
    reads = fragments(rng, [(A + tail, 2000), (A + E, 300)], 2300)
    rng.shuffle(reads)
    Q = rand_seq(rng, lq); early, late = [], []
    for _ in range(3000):
        L = max(150, int(rng.gauss(250, 30))); st = rng.randint(0, lq - L)
        frag = Q[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        hit = any(a < h0 + w and b > h0 for a, b in ((st, st + 150), (st + L - 150, st + L)))
        (late if hit else early).append((frag[:150], rc(frag)[:150]))
    early = reads + early; rng.shuffle(early)
    write(d, early + [FILLER] * (80000 - len(early)) + late)

@case
def qh_124(d):
    """q_hole with Q[300:424] as the hole: Q (799 nt) covers 615 of 769 windows, one under
    the 80% floor (616). Catches 2832 (`len - K + 1` -> `len - K - 1`: floor 614)."""
    _q_hole(d, 124)

# ======================================================== insert bound (placement INSERT_MAX)

def _fixed_inserts(L):
    """3,000 pairs of a 3-kb genome and 1,500 pairs of an unrelated 4-kb genome Q whose
    fragments are all exactly L nt."""
    rng = random.Random(8); A = rand_seq(rng, 3000); Q = rand_seq(rng, 4000)
    reads = fragments(rng, [(A, 1)], 3000)
    for _ in range(1500):
        st = rng.randint(0, len(Q) - L); frag = Q[st:st + L]
        if rng.random() < 0.5: frag = rc(frag)
        reads.append((frag[:150], rc(frag)[:150]))
    random.Random(3).shuffle(reads); return reads

@case
def ins2000(d):
    """Q's pairs span exactly 2,000 nt: placed (INSERT_MAX 2,000), so Q is written. Catches
    3042 (bound 1,999: Q has no pair support and is dropped)."""
    write(d, _fixed_inserts(2000))

@case
def ins2001(d):
    """Q's pairs span 2,001 nt: unplaced, Q is not written. Catches 3041 (bound 2,001)."""
    write(d, _fixed_inserts(2001))

# ======================================================== read-backed depth, end trimming and islands
# As targeted.py's sortL family: the first 80,000 pairs (the ones read-backed depth counts)
# come from chosen regions of a 6-kb genome, 3,000 more cover all of it (insert 250).

def _regions(regs, seed=3, n_first=80000, n_rest=3000, ins=(250, 30)):
    rng = random.Random(seed); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[a:b], b - a) for a, b in regs], n_first, ins=ins)
    return first + fragments(rng, [(g, 1)], n_rest)

@case
def sort31(d):
    """sortL with the first 80,000 pairs made of 31-nt reads (2x31, insert 80): their single
    31-mers give the right half its depth, so the contig is trimmed to about 3.7 kb.
    Catches 4773 (reads of exactly 31 nt skipped: no depth, nothing trimmed)."""
    rng = random.Random(3); g = rand_seq(rng, 6000)
    first = fragments(rng, [(g[3000:6000], 1)], 80000, rlen=31, ins=(80, 10))
    write(d, first + fragments(rng, [(g, 1)], 3000))

@case
def rt5_4972(d):
    """Genome seed 5, first pairs from 0-4,972: the well-covered stretch ends exactly 1,023 nt
    before the contig end, one short of the 1,024 needed to trim. Catches 4911 (1,023 is
    enough: the right end is trimmed)."""
    write(d, _regions([(0, 4972)], seed=5))

@case
def isl499b(d):
    """Islands of about 300 and exactly 499 good positions (regions 1,000-1,330 and 3,000-3,529); none
    reaches 500, so nothing is clipped. Catches 2319 (the first island's count starts at 1:
    500, clipped)."""
    write(d, _regions([(1000, 1330), (3000, 3529)]))

@case
def ihole_102(d):
    """One island made of 1,000-1,400 and 1,502-1,902 (about 740 good positions over 872, 84.9%),
    under the island density floor of 85%. Catches 2332 (floor 84%: clipped)."""
    write(d, _regions([(1000, 1400), (1502, 1902)]))

@case
def tdens_224(d):
    """A 1,400-nt and a 200-nt region 224 nt apart: about 1,540 good positions over 1,794
    (85.8%),
    so the terminal trim keeps both. Catches 4900 (density floor 85/99, about 85.9%: the
    island rule keeps only the larger)."""
    write(d, _regions([(1000, 2400), (2624, 2824)]))

@case
def tdens_242(d):
    """As tdens_224, 242 nt apart: about 1,540 over 1,812 positions, just
    under 85%, so the
    terminal trim is refused and the island rule keeps the larger region. Catches 4904
    (span counted one short: 85% reached, both kept)."""
    write(d, _regions([(1000, 2400), (2642, 2842)]))

# ======================================================== presentation tiling (read_backed/tiling.rs)

def _rep9(G, ulen=70, copies=9, seed=1, pairs=None):
    """targeted_d.rep9x70 with genome length G: nine dispersed copies of one unit, so the
    contig is not uniformly supported and is written as tiles."""
    rng = random.Random(seed); U = rand_seq(rng, ulen)
    gap = (G - copies * ulen) // (copies + 1); g = ''
    for _ in range(copies): g += rand_seq(rng, gap) + U
    g += rand_seq(rng, G - len(g))
    return mix(rng, [(g, 1)], pairs or G)

@case
def rep9_6005(d):
    """A 6,005-nt genome: a 5,999-nt contig in three tiles. Catches 4845 (tile span 1,999:
    four tiles)."""
    write(d, _rep9(6005))

@case
def rep9s_2000(d):
    """A 2,003-nt genome with nine copies of a 50-nt unit (seed 7, 2,500 pairs): a contig of
    exactly 2,000 nt, written whole. Catches 4811 (`len <= SPAN` -> `<`: one tile,
    `_tile1` header)."""
    write(d, _rep9(2003, ulen=50, pairs=2500, seed=7))

# ======================================================== rescue and contained-primary floors

@case
def dil60_3889(d):
    """targeted_c.dil60_5000 with 3,889 short pairs: placed pairs are exactly half of the
    distinct pairs, and the reservoir pair is written. Catches 4519 (`<` -> `<=`: the
    search stops at exactly half; the residual graph writes another contig)."""
    write(d, mix2(60, 0.45, nshort=3889)[2])

@case
def cq_13450(d):
    """targeted_b.contained_q15 with 13,450 pairs of Q: C's share just under 15%, so the
    contained rule does not fire. Catches 3125 (floor 15/101, about 14.85%: it fires)."""
    _detour(d, nq=13450)

# ======================================================== native read fragments (--seeds)

@case
def frag_ov15(d):
    """targeted_d.frag_merge_two, but U's first mate is M = U[-15:] + 135 random nt: a 15-nt
    overlap, under the 16-nt merge minimum, so U is written alone (150 nt). Catches 1617
    (minimum 15: merged, 285 nt)."""
    rng, G, reads = fragment_base(); random.Random(3).shuffle(reads)
    U = canon_rand(rng, 150)
    reads.append((U, U[-15:] + rand_seq(rng, 135)))
    reads += [(U, rand_seq(rng, 150)) for _ in range(19)]
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[G[1000:1300]])

@case
def fext_555(d):
    """targeted_d.frag_extend1 with 555 of the 49,000 filler pairs replaced by distinct 20-nt
    pairs: the extension W's weakest k-mer is seen in 16 distinct pairs, exactly 1% of the
    distinct-pair total, so W still extends U (151 nt). Catches 1576 (floor 16 * 99 >= total:
    U stays, 150 nt)."""
    rng, G, reads = fragment_base(); random.Random(3).shuffle(reads)
    while True:
        U = canon_rand(rng, 150); b = rng.choice('ACGT'); W = U[1:] + b
        if W < rc(W): break
    reads += short_pairs(555)
    reads += [('ACGTTGCAACGTTGCAACGT', 'TTGCAACGTTGCAACGTACG')] * (49000 - 555)
    reads += [(U, rand_seq(rng, 150)) for _ in range(30)]
    reads.append((W, U))
    reads += [(W, rand_seq(rng, 150)) for _ in range(15)]
    write(d, reads, args=['--seeds', 'SEEDS', '--max-contigs', '2'], seeds=[G[1000:1300]])


# The cases that catch at least one audit change.
LOCKED = sorted(CASES)
