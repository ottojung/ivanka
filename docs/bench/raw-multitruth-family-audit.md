# Read-only original-input raw multi-truth audit

Run `PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.raw_multitruth_audit` from the
repository with the benchmark dependencies installed. The default reads one
authenticated signed benchmark-data frame; use both
`--snapshot-repository PATH --snapshot COMMIT` to reproduce a locally available
signed frame. It does not run an assembler, change a receipt, publish a frame,
select a champion or evaluate a qualification gate.

The report requires the original 464-case roster and exactly sixteen
original cases for each of the seven two-scoring-truth families. It validates
the raw registry, source binding of the canonical hybrid view, and agreement
of both hybrid axes with every scored raw proof. It never substitutes MAX
consensus for missing raw measurements. Historical MAX deltas are descriptive
differences between objectives, not paired improvements in assembly quality.

The base section describes historical base-image receipts (not necessarily
the current source champion). Raw provenance is reported as native FASTA,
historical count-matched CSV, native-prefix CSV, or CSV proxy. Failure,
unavailable raw evidence, and a measured zero are distinct. An unmatched
truth means the exclusive raw assignment did not assign it a contig; it does
not establish biological absence. The weaker and stronger normalized
truth fractions are summarized separately.

Each published Ivanka version or overlay has a separate section, even if
multiple overlays used the same container image. It includes only exact
original-input cases, excluding calibrated variants and non-original aliases.
If the base Ivanka raw proof cannot establish the identical original
input and truth binding, the version observation remains unverified for this
audit. A missing attempt is distinct from a failure or missing raw proof.
A coalesced historical catalog entry is not silently assigned a new identity.

Every rival comparison and every version pair requires the same input and
truth binding. Version pairs report a minus b on their measured intersection,
with the full original family denominator and counts of missing/incompatible
pairs; they also give the weaker-truth difference and both-assigned counts.
An empty intersection is omitted. There is no best-of-version pooling,
imputation, or ranking across different subsets. The output contains
aggregate statistics and public image/version identities, not input digests,
sequences, aliases, or source paths.

## Example readback (2026-12-08)

Signed frame `e42d481b859069203cf3674484d125e6415fbd60`:

* Historical Ivanka base: 112/112 raw measurements, 111 with an unmatched
  truth, median combined raw score 4993.77. These are old receipts.
* Preferred image `daa25883d0...` (source `1a5e4c53b9...`) and previous
  preferred `602d3899f0...` (source `1bb4bbe58e...`): 74 matched
  original cases. Newer image improves 18, ties 56, regresses 0; both truths
  assigned in 58 vs 40. Mean combined-score difference (newer minus older) +1162.19. Both
  cross-virus families lack original-input measurements for these images;
  the calibrated variants are excluded.
* Experimental repeat-dip overlay `a3b5e8fc88...` (source `bba95cf3dd...`)
  versus overlay `a11f371f05...` (source `6438e61f0c...`): 13 matched
  original cases, 8 improvements, 4 ties, 1 regression, mean +885.46 (repeat-dip minus its comparator).
  Both truths assigned in 13 vs 12. The largest regression is 14.50
  combined-score points. This is a small, selected experimental panel,
  not a cohort-wide conclusion.

The full P1 qualification and coherent admitted input cohort remain separate.
