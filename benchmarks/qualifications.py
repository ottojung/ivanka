"""Canonical executable catalogue; ordinary Python syntax, no eval or parser tricks."""
from benchmarks.qualification_dsl import (
    Advantage, ByScope, Dominate, Efficiency, Floor, Input, Maximize,
    MaybeNormalizedAlignmentScore, Normalize, PerShare, Physical, Product, PSI, Q,
    ScaleByBest, ShareOfBest, Synthetic, Unclipped, Weighted,
)

Alignment = Input("hybrid_alignment")
# 0..1 known-truth alignment on synthetic rows, 0 on physical rows. Scored in
# VAR (founder decision 2026-12-18T06:20:23Z, "Count in P4 too"); every
# physical row is a tie on it.
MaybeNormalizedAlignment = MaybeNormalizedAlignmentScore()
CoveredAlignment = Input("covered_alignment")
PhysicalAlign = Weighted(ScaleByBest(CoveredAlignment, minimum=100))
RAM = Input("peak_ram", higher=False, full_row=True)
Time = Input("retired_instructions", higher=False, full_row=True)

ExactCoverage = Input("exact_coverage")
Likelihood = Input("likelihood", higher=False)
Continuity = Input("continuity")
KmerPrecision = Input("kmer_precision")
KmerRecall = Input("kmer_recall")
SoftClipCount = Input("soft_clip_count", higher=False)

# Founder decision 2026-12-18: k-mer precision ranked assemblies against
# known truth worse than chance, so it stays a reported diagnostic but is
# not one of the scored QMET advantages.
VAR = (
    Advantage(Normalize(ExactCoverage)),
    Advantage(Normalize(Likelihood)),
    Advantage(Normalize(Continuity)),
    Advantage(Normalize(KmerRecall)),
    Advantage(Normalize(SoftClipCount)),
    Advantage(Normalize(MaybeNormalizedAlignment)),
)
MAG = Weighted(PSI(1, VAR))
VAR_EXTRA = (*VAR, Advantage(Normalize(Time)), Advantage(Normalize(RAM)))
MAG_EXTRA = Weighted(PSI(1, VAR_EXTRA))

QA0 = Q(Floor("0.90", "0.95", Alignment, over=Synthetic))
QA_PHYSICAL = Dominate(Advantage(PhysicalAlign), over=Physical)
QA_SYNTHETIC = Dominate(Advantage(Alignment), over=Synthetic)
QA_PLUS = Q(QA_PHYSICAL, QA_SYNTHETIC)
# Founder decision 2026-12-20 ("With gentler factors"): every resource check
# compares raw cost divided by the arm's share of the best output on its sample.
# Synthetic: known-truth hybrid alignment. Physical: covered alignment x
# (best NLL / NLL) x unclipped share; a factor missing for any arm is left out
# for all arms of that sample, and zero output counts as one point. This
# replaces the half-of-best cutoff of December 12 and 19; no sample is excluded.
Share = ByScope(
    physical=Product(ShareOfBest(CoveredAlignment, minimum=100, least=1),
                     ShareOfBest(Likelihood), ShareOfBest(Unclipped(SoftClipCount))),
    synthetic=ShareOfBest(Alignment, minimum=1, least=1))
AdjustedRAM = PerShare(RAM, Share)
AdjustedTime = PerShare(Time, Share)
QR0 = Q(Floor("0.70", "20/21", Efficiency(AdjustedRAM)))
QR_PLUS = Q(Dominate(Advantage(AdjustedRAM)))
QT0 = Q(Floor("0.70", "20/21", Efficiency(AdjustedTime)))
QT_PLUS = Q(Dominate(Advantage(AdjustedTime)))
QMET_PLUS = Q(Dominate(MAG))
QMET_MAX = Q(Maximize(MAG_EXTRA))

CATALOGUE = {
    "QA0": QA0, "QA+": QA_PLUS, "QR0": QR0, "QR+": QR_PLUS,
    "QT0": QT0, "QT+": QT_PLUS, "QMET+": QMET_PLUS, "QMET!": QMET_MAX,
}
