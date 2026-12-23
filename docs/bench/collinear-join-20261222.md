# Collinear-overlap join of haplotype pieces

Status: bounded native development evidence (GO on the sealed panel); not a
QA0/QA+/QMET! qualification and not a merge authorization.

## Mechanism

Ivanka can write two contigs that are pieces of one haplotype: each extends
the other on one side and they agree over a long interval, but neither covers
the whole genome. `repeat_join::join` looks for such pairs after the final
output shaping and appends the joined sequence as a new contig; every original
is kept and the requested contig cap is respected.

A shared repeat produces the same overlap shape, so an overlap alone is not
enough. A join is accepted only when:

- the best oriented overlap is at least 1000 bases with at least 99% exact
  identity on one exact 31-mer diagonal;
- the two contigs are not reciprocal near-duplicates (95% k-mer containment);
- the merged sequence extends beyond the overlap;
- other written contigs disagree with the overlap at five or more positions.
  A repeat shared by haplotypes is matched by every contig and has no such
  phase witnesses; a haplotype-specific interval has many.

Only Ivanka's own contigs are consulted: no reference, truth, score or case
name enters the decision.

## Sealed bounded panel

Predeclaration `PREDECLARATION-collinear-join.md` sha256
`6535d86b4ffbac7d2e523f57e9ac48d483b1a8d5f73b85fecee5a716b83ce3aa`, sealed
before the panel arms ran. Base `origin/maxloop/next`
`6f065832` (release binary `5749db3d`), candidate branch
`agent/doSRNa-T2y9-collinear-join-20261222` (release binary `45ea7509`),
unchanged evaluator `59d4ed55`. Sealed invocation and 4GB/2400s limits as in
the issue evidence; frozen cohort read-only; 21 cases x 2 arms, all exit 0.

Mean per-case minimum 0.889397 -> 0.892267. One case changes its minimum:

| case | base | candidate | delta |
| --- | ---: | ---: | ---: |
| complex_mixture-s009 | 0.8776 | 0.9379 | +0.0603 |

The other 20 cases are unchanged: complex_mixture-s001/s008/s010/s013,
equal_strains-s014, minority_30pct-s008, hcv_v3_15pct-s000,
hcv_v3_30pct-s000, hcv_hiv_30pct-s000, hcv_hiv_15pct-s000,
adapter_tails-s000, coverage_hole-s000, amplicon_hotspots-s000,
tandem_repeat-s000, inverted_repeat-s000, contaminated-s000, clonal-s000,
quality_decay-s000, long_inserts-s000, ultradeep-s000.

The sealed decision rule passes: G0 execution, G1 target (+0.0603 >= +0.01),
G2 no new sub-0.90, G3 no drop below -0.005, G4 non-decreasing mean, G5 the
three changed outputs are byte-identical on repeat. No per-truth drop below
-0.02 was observed.

## Limits

- Native proxy only: no MiCall, no integrated campaign, no RAM or retired
  instruction measurement. The single-truth families' official metric is the
  covered MiCall alignment, which this panel cannot measure.
- The 464-case cohort was not rerun. Two cases (`complex_mixture-s008`,
  `complex_mixture-s013`) only had their FASTA rewritten by the later tandem
  pass with an identical sequence multiset (s008) or two score-neutral extra
  joined contigs (s013).
- `complex_mixture-s010` is unchanged: its joined candidates are dropped by
  the tandem pass. The remaining complex-mixture losses need a separate
  mechanism.
- No gate, threshold, roster, RAM rule, MiCall image, frozen data or shared
  checkout changed.
