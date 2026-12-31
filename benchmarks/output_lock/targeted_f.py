"""Targeted lock inputs, sixth round (Intent 027, milestone 1).

More inputs for the reachable audit-B changes that round five left uncaught
(benchmarks/output_lock/auditB-classification.tsv). Same conventions as
targeted.py and targeted_b.py to targeted_e.py, whose helpers this module
reuses. Each case's docstring names the audit changes it catches; only the
cases in LOCKED run in the lock. Every catch was confirmed by the rerun rule
(reference and mutant each repeat their output before a difference counts) on
the case exactly as this module writes it.
"""
import random

from benchmarks.output_lock.targeted_c import mix2, mutate
from benchmarks.output_lock.targeted_d import diverge, fragments, mix, rand_seq, write

CASES = {}
def case(f): CASES[f.__name__] = f; return f

# ======================================================== repeat join (read_backed/output/repeat_join)
# When exactly two contigs are selected and the end of one and the start of the other share
# a long, weak terminal overlap (net score 60 to 150, identity at least 50%) and almost no
# other sequence, the second contig loses up to 150 nt of its repeated prefix
# (IVANKA_REPEAT_TRIMMED). Two unrelated 3.5-kb bodies X and Y, 60:40, X ending and Y
# starting with its own copy of a 560-nt repeat (each copy 25% away from a common
# ancestor, so the copies are about 57% identical: net about 78).

def _rj(seed=1, by_len=3500, segs=(), seg_rng=None, cut=None, flips=0, bx_len=3500, by_draw=None):
    rng = random.Random(seed)
    anc = rand_seq(rng, 560)
    r1, r2 = diverge(rng, anc, 0.25), diverge(rng, anc, 0.25)
    bx = rand_seq(rng, bx_len)
    by = rand_seq(rng, by_draw or by_len)[:by_len]
    sr = seg_rng or rng
    for i, sl in enumerate(segs):
        # The same short word in both bodies: shared 15-mers but no shared 31-mer.
        s = rand_seq(sr, sl); p = 300 + i * 600; q = 200 + i * 650
        bx = bx[:p] + s + bx[p + sl:]; by = by[:q] + s + by[q + sl:]
    if cut == 'x': bx = bx[:200]
    x, y = bx + r1, r2 + by
    if flips:
        # Turn matching repeat positions into mismatches: each lowers the net score by 2.
        fr = random.Random(5)
        pos = fr.sample([i for i in range(100, 400) if r1[i] == r2[i]], flips)
        y = list(y)
        for i in pos: y[i] = {'A': 'C', 'C': 'G', 'G': 'T', 'T': 'A'}[y[i]]
        y = ''.join(y)
    return mix(rng, [(x, 0.6), (y, 0.4)], 4000)

@case
def rj_net60(d):
    """Nine repeat matches turned into mismatches: the best overlap (546 nt) scores exactly
    the floor, net 60, and the reference trims Y. Catches 2513 (`net < 60` -> `net <= 60`:
    no join)."""
    write(d, _rj(flips=9))

@case
def rj_short(d):
    """X is only 200 nt + the repeat (760 nt): the overlap (553 nt) leaves less than 256 nt
    of X, so the reference refuses the join. Catches 2547 and 2548 (the x and the y
    length guards `len + 256` -> `len - 256`: the join is taken in one orientation or the
    other and 150 nt are trimmed)."""
    write(d, _rj(cut='x'))

@case
def rj_seg4(d):
    """Four shared 24-nt words in the bodies: 41 shared 15-mers of about 3,480 (1.2%), over
    the 1% guard, so the reference refuses the join. Catches 2567 (guard 2%: joined)."""
    write(d, _rj(segs=(24, 24, 24, 24)))

@case
def rj_tie3799(d):
    """Shared words of 24, 24, 24 and 20 nt; X body 3,502 nt, Y body 3,818 nt: in the
    orientation with Y second, 38 shared 15-mers of exactly 3,799 (38 x 100 = 3,799 + 1),
    so the reference refuses (3,800 > 3,799) by one. Catches 2566 (`1 * total` ->
    `1 + total`: 3,800 > 3,800 fails, joined)."""
    write(d, _rj(bx_len=3502, by_len=3818, by_draw=3900, segs=(24, 24, 24, 20),
                 seg_rng=random.Random(3)))

# ======================================================== terminal polish length floor (output/polish)

@case
def pol999(d):
    """A 1,019-nt genome, 300 pairs: the one contig is exactly 999 nt before the polish, one
    short of the 1,000-nt floor, so the reference leaves it as it is. Catches 2399 (floor
    999: the contig is polished)."""
    rng = random.Random(1019); g = rand_seq(rng, 1019)
    write(d, fragments(rng, [(g, 1)], 300))

# ======================================================== tandem split (finish/tandem/detect)

@case
def tan1514(d):
    """A 5.2-kb genome holding a 1,514-nt segment twice, 2,514 nt apart, the second copy
    5% diverged inside its first and last 15 nt: the hits of the copy band span exactly
    1,499 nt, one short of 1,500, so the reference writes one contig. Catches 1067 (span
    floor 1,499: the contig is split)."""
    rng = random.Random(1)
    c = rand_seq(rng, 1514); c2 = c[:15] + diverge(rng, c[15:-15], 0.05) + c[-15:]
    g = rand_seq(rng, 600) + c + rand_seq(rng, 1000) + c2 + rand_seq(rng, 600)
    write(d, fragments(rng, [(g, 1)], len(g) // 3))

@case
def tan3x(d):
    """Three copies of a 2,100-nt unit in tandem (each 5% diverged): the first copy of the
    best band runs past the start of the second, so the split cuts at the last first-copy
    word + 15 (4,458). Catches 1054 (`q_last + 15` -> `q_last - 15`: cut 30 nt earlier)."""
    rng = random.Random(1)
    c = rand_seq(rng, 2100)
    g = rand_seq(rng, 300) + c + diverge(rng, c, 0.05) + diverge(rng, c, 0.05) + rand_seq(rng, 300)
    write(d, fragments(rng, [(g, 1)], len(g) // 3))

# ======================================================== reservoir search union floor (ranking/rescue/search.rs)
# The reservoir-pair search takes a pair of pool paths only when the pairs placed on either
# of them are at least 90% of the placed pairs. targeted_c's res cases (mix2(20, 35%):
# strains A and B 20 SNPs apart) place every pair on A or B; a third strain C (A with 150
# substitutions, first 2,200 nt) adds pool paths and pairs placed elsewhere, which lower the
# best pair's union share step by step.

def _res(nc):
    reads = mix2(20, 0.35)[2]
    rng = random.Random(9); c = mutate(rng, mix2(20, 0.35)[0], 150)[:2200]
    reads += fragments(rng, [(c, 1)], nc)
    random.Random(4).shuffle(reads)
    return reads

@case
def res_c570(d):
    """570 pairs of C: the best pair's union is 90.42% of the placed pairs, just over the
    floor, and the reference takes it (two contigs). Catches 4569 (floor 91%: no pair)."""
    write(d, _res(570))

@case
def res_c600(d):
    """600 pairs of C: the best pair's union is 89.99% of the placed pairs, just under the
    floor, so the reference takes no pair (three contigs). Catches 4567 (`union * 101`:
    floor about 89.1%, the pair is taken)."""
    write(d, _res(600))

LOCKED = sorted(CASES)
