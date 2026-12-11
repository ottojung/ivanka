# OUJ P1 phase split: reachable internal-junction enforcement

Owner: agent-JtDXEzFUwpTm2G4hMh17BT-arrested (marceline-dev)
Issue: `OUJpy9ordKqiscQcCJ9k9b-victim`
Review addressed: REQUEST-CHANGES on `ouj-p1-phase-veto-20261207`
(`ad83b308`), findings B1-B6. Base: current `origin/main`.

This branch replaces the candidate-only phase veto with enforcement at
two interfaces sharing one mapped-pair statistic:

1. **Candidate veto (fragment stage).** A candidate containing an old
   contig is judged at its span-boundary junctions and dropped when
   discordant. This is reachable there because stage contigs are short
   fragments a candidate can contain.
2. **Internal-junction split (finish stage).** Long contigs are tested
   at clustered change-point junctions inside the contig itself and split
   at armed discordant junctions, before pool preparation/selection and
   again (bounded) after native-fragment growth. This reaches the
   motivating 16 kb main-cycle composite, which no short candidate can
   contain. Seeds (the protected prefix) are never split.

## Statistic and armed cell (B2, B6)

Pairs are *truly spanning*: both mates of an original pair place on the
sequence by unique exact 31-mer anchors (at least 8 votes), in opposite
orientations, with insert gap in `(-len(left), 2000]`. For a junction,
each spanning pair with at least 20 observed bases per side is
*one-sided-dirty* when one side mismatches at most 10% and the other at
least 25%. A junction is discordant when spanning pairs >= 20,
one-sided-dirty pairs >= 12, and dirty pairs are at least **V = 25%** of
spanning pairs. This V is for this statistic only; it cites nothing
from the withdrawn allele statistic, whose B2 no-separation result
stands for that statistic.

Measured with a read-only prototype of the same statistic on sealed
12d8c72 coh finals (reads/contigs only, no truth in the statistic):

| case / contig | junction | spanning | dirty | dirty % |
|---|---|---:|---:|---:|
| equal_strains-s001 16353 nt | 6761 | 52 | 24 | 46.2 |
| equal_strains-s001 16353 nt | 9559 | 23 | 0 | 0 |
| equal_strains-s001 16353 nt | 16196 | 98 | 0 | 0 |
| equal_strains-s001 other contigs | worst tested | 233 | 0 | 0 |
| equal_strains-s002 (5 contigs) | worst tested | 227 | 0 | 0 |
| equal_strains-s007 (3 contigs) | worst tested | 182 | 0 | 0 |
| discordant_pairs-s000 | 922 | 237 | 0 | 0 |
| minority_30pct-s000 | worst tested | 242 | 0 | 0 |
| complex_mixture-s000 (2 finals) | worst tested | 225 | 0 | 0 |
| clonal-s000 | no candidate junction | - | - | - |

Revcomp of the s001 contig mirrors the result (junction 9592, dirty
24/52). V = 25% with the count floors sits between the positive (46.2%)
and every measured control (0%). Scope, honestly: the dirty floor
(>=25% on one side) targets divergent-haplotype switches; related-strain
mosaics (s002/s007, complex finals) produce no dirty pairs and are not
claimed. Whether splitting divergent composites helps integrated
alignment is exactly what the sealed A/B must measure.

## Cost bound (B3)

Per judged sequence: one index build `O(len)`, one mapping pass over
original pairs `O(pairs x readlen)` hash votes, per-mate change-point
prefix scans `O(readlen)` each, then at most 4 cluster candidates per
contig scored from the already-mapped pairs (no per-junction rescan).
Candidate veto maps a candidate only when it contains an old span.
Measured debug-binary native overhead vs base on this host: s001
unseeded 61.3s vs 17.2s, complex unseeded 91.8s vs 19.8s (evidence
logs). The bound is the pass structure above; release timing and any
further optimisation belong to the A/B measurement, not this branch.

## Downstream filtering and refresh (B4, B5)

Every consumer of candidates now receives phase-filtered lists, and the
filter is recomputed after mutations: `additive::fill` re-filters before
each addition; recycle's merge loop re-filters per accepted merge and
passes a post-fill filtered list to `extension::extend`;
`extension::verified` filters before extending; seeded refill goes
through the same `fill`; direct ranked additions in `select` are
checked individually. The finish-stage split runs before reservoir pool
preparation and selection, and again bounded after fragment growth.

## Native comparison (bounded, no containers)

Base `origin/main` vs candidate, `--max-contigs 100`, debug binaries,
same reads. Two seeded configurations, each using one same-sample
read-derived seeds file for both binaries (base unseeded output, and
candidate unseeded output):

- equal_strains-s001 seeded: byte-identical in both configurations
  (base-seeds config removes all seed duplicates in both arms;
  candidate-seeds config yields the same two contigs).
- complex_mixture-s000 seeded: byte-identical in both configurations.
- equal_strains-s001 unseeded: changed as intended -
  `IVANKA_PHASE_SPLIT 16353 1`, pieces 6761 + 9592 nt (the motivating
  composite, reached without seeds).
- complex_mixture-s000 unseeded: changed - the split fires on prepared
  candidate contigs of the complex mixture (13 splits logged), a set
  the sealed-final calibration did not cover. No no-regression claim is
  made for this configuration; the sealed A/B under a coordinator P1
  grant must decide it. Seeded configurations (protected seeds) are
  byte-identical in both cases.

## Related-strain switch at the final selection

The junction statistic above needs one-sided-dirty spanning pairs, which
related haplotypes may not produce: their divergence can stay below the
dirty floor, so a composite survives with a flat discordance profile.
After the read-backed output selection (which keeps one dominant path), a
selected contig is tested for a second, read-only shape: a sharp mismatch
spike beside a coverage step. Reads from one haplotype cover one side
only, so the two populations separate at the join even when their
sequences are too similar for the dirty floor. The contig is replaced by
its two exact substrings; no base is invented or dropped and both phase
paths survive. The test is bounded: at least 500 bases from either end,
at least 4% mismatch in a 200-base window, at least 25 times the contig
median, and at least a 3:2 coverage step between the flanks. Pure
haplotypes keep a flat rate and are unchanged.

## Sibling lineage retention across the final selection

The finish-stage split is not the last filter: the read-backed
dominant-path selection can keep one piece of an armed split and
discard its exact complement, leaving one generating truth without a
contig. For equal_strains-s001 the 16353 nt composite splits into 6761 +
9592 nt, but the final selection kept 9592 + 9625 nt only. The finish
stage now carries one lineage group id per contig through the support
selection, the residual/rescue appends and the bounded final split.
After the read-backed selection, the complementary pieces of the chosen
contig's group are appended when still present, deduplicated by exact
sequence and bounded by `--max-contigs`. A group is joined only by exact
pieces of one armed split; no truth or reference participates.

Native `raw_multitruth_exclusive_alignment_v1`, same reads and tip:
equal_strains-s001 4336.55 -> 7825.03 (truth_0 0.0000 -> 0.6977,
truth_1 0.8673 unchanged). The other eight two-truth cases and the four
clonal/discordant controls are byte-identical, including
complex_mixture-s000 and minority_30pct-s010 (no contig inflation).
Covered MiCall-final scores for this tip need a new portable image plan
and a guarded campaign admission; none are claimed here.

## Remaining prerequisite

No benchmark arm was run. Promotion requires the preregistered sealed
A/B under a coordinator-issued P1 grant (equal-strain targets plus
clonal/discordant/minority/complex controls, integrated MiCall
measurement), independent review of this branch, and only then the
champion-promotion comparison. This branch alone claims reachability,
calibration on measured controls, bounded cost structure, and hermetic
positive/negative behaviour - not a P1 pass.
