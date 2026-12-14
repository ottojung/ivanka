"""Declared design and decision logic for the B2 dense-jackpot follow-up.

The v4 B2 gate failed on ``jackpot-dense`` with mean -112.40, but 15 of 16
seeds were exactly 0.00 and the panel was already saturated in OFF.  v5
re-tested a fresh dense panel and its G5 conflated "the OFF and ON64 contig
sets differ" with "truth evidence was lost": improvements and exchanges
failed even when zero truth 31-mers were lost.  This module declares, before
any case exists, a separation of those two questions on a fresh holdout:

* is a negative ON64 delta accompanied by lost truth content, and is that
  loss recovered by cap 128 (cap truncation), or
* does the output change while the truth content is preserved (exchange),
  and
* is raising the cap to 128 ever truth-unsafe?

The canonical metric is unchanged: the single-truth ``score_panel`` from
``benchmarks/raw_multitruth_alignment.py``.  No threshold here is tuned to
this panel; every constant is inherited from a sealed predecessor and the
inheritance is stated in the predeclaration.

This module contains no case generation and no assembler invocation.
"""

MOLECULES = 520
PRIMARY_CAP = 64
ALTERNATE_CAP = 128
UMI_POOL = "jackpot"
ARMS = ("off", "on64", "on128")
TRACE_ARM = "trace"
NOUMI_PAIRS = 2000

# Fresh, disjoint seed blocks (19000-19025).  The dense block is the exact
# v4/v5 B2 regime (M=520, 20000 pairs); the deep block is the cap-binding
# regime measured by the cap-binding experiment (median copies ~77).
PANELS = {
    "dense": {"pairs": 20000, "seeds": tuple(range(19000, 19012))},
    "deep": {"pairs": 40000, "seeds": tuple(range(19012, 19024))},
}
IDENTITY_SEEDS = (19024, 19025)

# Declared tolerances:
#   0.01 truth31  -- one percent of a truth k-mer set (about 97 k-mers of the
#                    ~9.7k set), far above floating-point noise and small
#                    against the observed 0.948 -> 0.995 recovery.  Newly
#                    declared here, not tuned to this panel.
#   50.0 score    -- the v5 SATURATED tolerance, inherited.
#   0.90 support  -- v5 G5's kept-truth support floor, inherited.
#   -50.0 mean    -- v5 G2's jackpot-dense survival floor, inherited.
TRUTH_MARGIN = 0.01
SCORE_MARGIN = 50.0
SUPPORT_FLOOR = 0.90
DENSE_MEAN_FLOOR = -50.0

NEUTRAL = "NEUTRAL"
EXCHANGE = "EXCHANGE"
CAP_LOSS_RECOVERED = "CAP-LOSS-RECOVERED"
CAP_LOSS_UNRECOVERED = "CAP-LOSS-UNRECOVERED"
ABOVE_128 = "ABOVE-128"


def panel_cases(panel):
    return [(seed, PANELS[panel]["pairs"]) for seed in PANELS[panel]["seeds"]]


def all_cases():
    return tuple((panel, seed, pairs)
                 for panel in PANELS
                 for seed, pairs in panel_cases(panel))


def case_name(seed):
    return f"pcr_jackpot-{UMI_POOL}-m{MOLECULES}-s{seed:03d}"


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


def contig_kmers(contigs, k=31):
    covered = set()
    for contig in contigs:
        covered |= canonical_kmers(contig, k)
    return covered


def truth_recovery(truth, contigs, k=31):
    """Fraction of the truth k-mer set covered by any contig k-mer."""
    expected = canonical_kmers(truth, k)
    if not expected:
        return 0.0
    return len(expected & contig_kmers(contigs, k)) / len(expected)


def truth_sets(truth, contigs, k=31):
    expected = canonical_kmers(truth, k)
    covered = contig_kmers(contigs, k) & expected
    return {"truth": len(expected), "covered": len(covered),
            "recovery": (len(covered) / len(expected)) if expected else 0.0,
            "covered_set": covered}


def kept_support(covered_off, covered_on):
    """Fraction of ON64's recovered truth k-mers that OFF also recovered.

    Defined only when ON64 recovered something.  It is applied by the
    binding rule only to non-improvement exchanges, so an OFF-empty
    improvement can never fail it (the v5 G5 defect).
    """
    if not covered_on:
        return None
    return len(covered_on & covered_off) / len(covered_on)


def longest_exact_common_block(first, second):
    """Longest exact common substring length of two contigs (descriptive)."""
    if not first or not second:
        return 0
    best = 0
    previous = [0] * (len(second) + 1)
    for a in first:
        current = [0] * (len(second) + 1)
        for j, b in enumerate(second, start=1):
            if a == b:
                current[j] = previous[j - 1] + 1
                if current[j] > best:
                    best = current[j]
        previous = current
    return best


def classify(off_sha, on64_sha, maxcopies, lost, truth64, truth128):
    """Exclusive per-case class, in the declared order."""
    if maxcopies is not None and maxcopies > ALTERNATE_CAP:
        return ABOVE_128
    if off_sha is not None and off_sha == on64_sha:
        return NEUTRAL
    if lost > 0 and truth128 > truth64 + TRUTH_MARGIN:
        return CAP_LOSS_RECOVERED
    if lost > 0:
        return CAP_LOSS_UNRECOVERED
    return EXCHANGE


def flags(off_truth, truth64, truth128, delta, delta128):
    """Independent flags; the class is a summary, the flags bind."""
    return {
        "improvement": truth64 > off_truth + TRUTH_MARGIN,
        "harm_truth": truth128 < truth64 - TRUTH_MARGIN,
        "harm_score": (delta128 is not None and delta is not None
                       and delta128 < delta - SCORE_MARGIN),
    }


def power_ok(deep_rows):
    """Pre-data power requirement on the deep block.

    At least ten of twelve deep cases must show cap binding both in the
    trace copy maximum and in an explicit cap-class gate rejection.
    """
    bound = sum(1 for row in deep_rows
                if row["copy"]["maxcopies"] is not None
                and (row["copy"]["maxcopies"] > PRIMARY_CAP
                     or row["copy"]["over"] > 0))
    rejected = sum(1 for row in deep_rows if row["gates"]["cap"] > 0)
    return bound >= 10 and rejected >= 10


def decide(integrity_ok, deep_rows, rows):
    """Binding G1-G8 rule.  Returns (go, named reasons, vacuous gates).

    ``rows`` are the analysed dense and deep cases; ``deep_rows`` their
    deep subset.
    """
    reasons = []
    vacuous = []
    if not integrity_ok:
        reasons.append("G1-integrity-failed")
    if not power_ok(deep_rows):
        reasons.append("G2-power-inadequate")
    unrecovered = [row["case"] for row in rows
                   if row["class"] == CAP_LOSS_UNRECOVERED]
    if unrecovered:
        reasons.append("G3-unrecovered-cap-loss")
    bad_exchange = [row["case"] for row in rows
                    if row["class"] == EXCHANGE
                    and not row["flags"]["improvement"]
                    and row["support"] is not None
                    and row["support"] < SUPPORT_FLOOR]
    if bad_exchange:
        reasons.append("G4-exchange-with-evidence-loss")
    harmed = [row["case"] for row in rows if row["flags"]["harm_truth"]]
    if harmed:
        reasons.append("G5-cap128-loses-truth")
    dense = [row for row in rows if row["panel"] == "dense"]
    dense_mean = (sum(row["delta"] for row in dense) / len(dense)
                  if dense else None)
    if dense_mean is not None and dense_mean < DENSE_MEAN_FLOOR:
        reasons.append("G6-dense-mean-regression")
    if not dense or not any(row["delta"] < -SCORE_MARGIN for row in dense):
        vacuous.append("G7")
    bad_regression = [row["case"] for row in dense
                      if row["delta"] < -SCORE_MARGIN
                      and row["class"] not in (EXCHANGE,
                                               CAP_LOSS_RECOVERED)]
    if bad_regression:
        reasons.append("G7-dense-regression-with-evidence-loss")
    cap_mean = sum(row["delta128"] - row["delta"] for row in rows) / len(rows)
    if cap_mean < DENSE_MEAN_FLOOR:
        reasons.append("G8-cap128-mean-worse")
    return (not reasons, reasons, vacuous)
