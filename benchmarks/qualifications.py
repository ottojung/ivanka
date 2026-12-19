"""Canonical executable catalogue; ordinary Python syntax, no eval or parser tricks."""
from benchmarks.qualification_dsl import (
    Advantage, ByScope, Dominate, Efficiency, Floor, Input, Maximize,
    MaybeNormalizedAlignmentScore, Normalize, Physical, PSI, Q, ScaleByBest,
    Synthetic, Weighted,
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
# Founder decision 2026-12-12: a rival that built under half of what the best
# rival built on a sample does not set that sample's RAM floor.
Built = ByScope(physical=CoveredAlignment, synthetic=Alignment)
QR0 = Q(Floor("0.70", "20/21", Efficiency(RAM), built=Built, built_share="1/2"))
QR_PLUS = Q(Dominate(Advantage(RAM)))
# Founder decision 2026-12-19 ("Extend the rule"): the same rival sets no time floor.
QT0 = Q(Floor("0.70", "20/21", Efficiency(Time), built=Built, built_share="1/2"))
QT_PLUS = Q(Dominate(Advantage(Time)))
QMET_PLUS = Q(Dominate(MAG))
QMET_MAX = Q(Maximize(MAG_EXTRA))

CATALOGUE = {
    "QA0": QA0, "QA+": QA_PLUS, "QR0": QR0, "QR+": QR_PLUS,
    "QT0": QT0, "QT+": QT_PLUS, "QMET+": QMET_PLUS, "QMET!": QMET_MAX,
}
