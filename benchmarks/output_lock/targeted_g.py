"""Targeted lock inputs, seventh round (Intent 027, milestone 1).

Inputs for reachable audit-B changes that were read in round seven (the 47
survivors that rounds five and six had not classified; see
benchmarks/output_lock/auditB-classification.tsv). Same conventions as
targeted.py and targeted_b.py to targeted_f.py, whose helpers this module
reuses. Each case's docstring names the audit changes it catches; only the
cases in LOCKED run in the lock. Every catch was confirmed by the rerun rule
(reference and mutant each repeat their output before a difference counts) on
the case exactly as this module writes it.
"""
import random

from benchmarks.output_lock.targeted_d import canon_rand, mix, rand_seq, rc, write
from benchmarks.output_lock.targeted_e import _plain
from benchmarks.output_lock.targeted_f import _rj

CASES = {}
def case(f): CASES[f.__name__] = f; return f

# ======================================================== command line (setup/cli/finish.rs)

@case
def maxc1000(d):
    """--max-contigs 1000, the largest value accepted: the reference writes the one contig.
    Catches 5223 (upper bound 999: exit 1)."""
    write(d, _plain(), args=['--max-contigs', '1000'])

# ======================================================== repeat join shared-word guard (output/repeat_join/shared.rs)

@case
def rj_seg1(d):
    """targeted_f's repeat-join pair with one shared 24-nt word in the bodies: 10 shared
    15-mers of about 3,480 (0.3%), under the 1% guard, so the reference joins (Y trimmed).
    Catches 2568 (guard 0%: any shared 15-mer refuses the join)."""
    write(d, _rj(segs=(24,)))

# ======================================================== native fragment support (native_fragments/support.rs, rank/pair_support.rs)
# targeted_d.frag_support14: an unrelated 150-nt read U in distinct pairs with random
# mates, next to 1,000 pairs of a 3-kb genome, with --seeds. With 14 pairs U is not
# written; with 15 or more U is written either way, so the native support floor itself
# (changes 1704 and 1640) does not show in the output.

def _frag(n, self_pair=False):
    rng = random.Random(1); G = rand_seq(rng, 3000); U = canon_rand(rng, 150)
    reads = mix(rng, [(G, 1)], 1000)
    reads += [(U, rand_seq(rng, 150)) for _ in range(n)]
    random.Random(3).shuffle(reads)
    if self_pair: reads.append((U, rc(U)))
    return G, reads

@case
def frag_self14(d):
    """U in 13 distinct pairs with random mates and one pair (U, rc U), whose two mates are
    one identity: support 14, so the reference drops U. Catches 1656 (an equal-mate pair
    votes twice: support 15, U is written)."""
    G, reads = _frag(13, self_pair=True)
    write(d, reads, args=['--seeds', 'SEEDS'], seeds=[G[1000:1300]])

LOCKED = sorted(CASES)
