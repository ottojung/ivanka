"""Declared design and decision logic for the pure-independent width ladder.

The ladder varies only the number of distinct UMI molecules on the
``independent`` pool, where every molecule contributes exactly one read pair.
That makes per-placement copies exactly one, so the copy cap cannot bind and
the panel isolates the coordinate/admissibility half of the default-off
experiment. Endpoint evidence from v4/v9 (520 molecules: OFF recovers almost
no truth; 1040: OFF is already saturated) bounds the expected transition.

This module contains no case generation and no assembler invocation. The
runner imports it; the tests exercise it in memory.
"""

M_VALUES = (520, 620, 720, 820, 1040)
SEEDS_PER_M = 10
SEED_START = 18100
IDENTITY_SEEDS = (18150, 18151)
PRIMARY_CAP = 64
ALTERNATE_CAP = 128
ARMS = ("off", "on64", "on128")
TRACE_ARM = "trace"
UMI_POOL = "independent"
NOUMI_PAIRS = 2000

# Classification constants. They are fixed before any case exists.
HEADROOM_MIN_DELTA = 100.0
HEADROOM_MAX_OFF_TRUTH = 0.90
HEADROOM_MIN_TRUTH_GAIN = 0.10
SATURATED_MAX_ABS_DELTA = 50.0
SATURATED_MIN_OFF_TRUTH = 0.95
MONOTONE_TOLERANCE = 0.02

HEADROOM = "HEADROOM"
SATURATED = "SATURATED"
MIXED = "MIXED"


def seeds_for(molecules):
    """Ten fresh seeds per ladder point, in one contiguous declared block."""
    index = M_VALUES.index(molecules)
    first = SEED_START + index * SEEDS_PER_M
    return tuple(range(first, first + SEEDS_PER_M))


def all_width_seeds():
    return tuple(seed for m in M_VALUES for seed in seeds_for(m))


def case_name(molecules, seed):
    return f"pcr_jackpot-{UMI_POOL}-m{molecules}-s{seed:03d}"


def noumi_case_name(seed):
    return f"pcr_jackpot-s{seed:03d}"


def canonical_kmers(sequence, k=31):
    """Canonical (reverse-complement collapsed) k-mer set of one sequence."""
    words = set()
    for i in range(len(sequence) - k + 1):
        word = sequence[i:i + k]
        if set(word) <= set("ACGT"):
            reverse = word.translate(str.maketrans("ACGT", "TGCA"))[::-1]
            words.add(min(word, reverse))
    return words


def truth_recovery(truth, contigs, k=31):
    """Fraction of the truth k-mer set covered by any contig k-mer."""
    expected = canonical_kmers(truth, k)
    if not expected:
        return 0.0
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig, k)
    return len(expected & covered) / len(expected)


def classify(deltas, off_truth, on_truth):
    """Classify one ladder point from its paired arms.

    HEADROOM requires a real score gain AND that OFF is not already reading
    the truth AND that ON actually recovers more truth. SATURATED requires a
    score-neutral comparison AND an already-saturated OFF. Everything else is
    MIXED and is reported, never silently promoted.
    """
    average_delta = sum(deltas) / len(deltas)
    average_off = sum(off_truth) / len(off_truth)
    average_on = sum(on_truth) / len(on_truth)
    if (average_delta >= HEADROOM_MIN_DELTA
            and average_off <= HEADROOM_MAX_OFF_TRUTH
            and average_on - average_off >= HEADROOM_MIN_TRUTH_GAIN):
        return HEADROOM
    if (abs(average_delta) <= SATURATED_MAX_ABS_DELTA
            and average_off >= SATURATED_MIN_OFF_TRUTH):
        return SATURATED
    return MIXED


def monotone_off_truth(values_by_m):
    """OFF truth recovery must not fall as molecule count grows."""
    ordered = [values_by_m[m] for m in M_VALUES]
    return all(later >= earlier - MONOTONE_TOLERANCE
               for earlier, later in zip(ordered, ordered[1:]))


def no_reversal(classes):
    """Once a point is SATURATED, no larger point may be HEADROOM again."""
    saturated = False
    for m in M_VALUES:
        if classes[m] == SATURATED:
            saturated = True
        elif saturated and classes[m] == HEADROOM:
            return False
    return True


def boundary_bracket(classes):
    """(last HEADROOM, first SATURATED after it), or None."""
    last_headroom = None
    for m in M_VALUES:
        if classes[m] == HEADROOM:
            last_headroom = m
        elif classes[m] == SATURATED and last_headroom is not None:
            return (last_headroom, m)
    return None


def decide(integrity_ok, classes, off_truth_by_m):
    """Binding G1-G3 rule. Returns (go, named reasons)."""
    reasons = []
    if not integrity_ok:
        reasons.append("G1-integrity-failed")
    if classes[M_VALUES[0]] != HEADROOM:
        reasons.append(f"G2-m{M_VALUES[0]}-not-headroom")
    if classes[M_VALUES[-1]] != SATURATED:
        reasons.append(f"G2-m{M_VALUES[-1]}-not-saturated")
    if not monotone_off_truth(off_truth_by_m):
        reasons.append("G3-off-truth-not-monotone")
    if not no_reversal(classes):
        reasons.append("G3-headroom-reversal-after-saturation")
    return (not reasons, reasons)
