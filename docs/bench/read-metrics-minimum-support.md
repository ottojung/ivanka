# Minimum-support threshold sensitivity (2026-12-13)

Diagnostic-only increment for the recorded Founder-policy item
"minimum-support thresholds". It measures how the k-mer and continuity support
values move across an explicit ladder of reliability thresholds. It chooses no
threshold and changes no gate, ranking, default or qualification policy.

## Why this increment

The two support evaluators classify a read k-mer as reliable when its support
reaches `Config.min_pairs` distinct original molecules (production `3`). That
absolute count is a policy choice, not a coverage-calibrated constant: a lower
threshold admits low-depth evidence, a higher one demands more independent
molecules. The rigor audit records the threshold as a Founder decision. This
increment supplies the missing exact evidence: the same frozen evaluators are
re-run on one shared sample at every threshold in a ladder, and each value is
reported with the exact set of thresholds that produce each distinct outcome.
The decision stays with the Founder; nothing is selected here.

## Declared current minima

| Family | What is thresholded | Current minimum | Unit |
|---|---|---|---|
| k-mer support | read k-mer reliability | `Config.min_pairs = 3` | distinct original molecules |
| continuity support | reliable k-mers and `(k+1)`-mer links | `Config.min_pairs = 3` | distinct original molecules |
| paired consistency | nothing beyond placement | one distinct molecule can place | distinct original molecules |

Exact duplicate trimmed pairs collapse to one molecule in every family, so
repeated copies never manufacture reliability. The likelihood families are
bounded by their own documented pair samples and budgets, not by `min_pairs`;
their contracts define those limits.

## What is measured

`benchmarks/read_metrics_minimum_support.py` takes an assembly and one shared
original-pair sample in exactly the frozen evaluator shapes. For every
threshold `T` in the evaluated ladder it calls the unchanged
`read_metrics_kmer_support.evaluate` and `read_metrics_continuity.evaluate`
with `Config.min_pairs = T` and revalidates each report with that family's own
`validate`. Nothing else in the configuration differs between rows.

* Default ladder: `1, 2, 3, 5, 10`. Positive integers, strictly increasing,
  at most 32 entries **after** the production point is included. The
  production threshold is always evaluated even when the caller's ladder
  omits it, so the current policy point is never missing from the evidence.
* Every row is a complete evaluator report: its own schema, policy,
  configuration, counts and values.
* Per value the summary records `by_threshold` (one outcome per threshold),
  `distinct` (sorted unique available outcomes), `measured` (at least one
  available outcome), `stable` (at most one distinct outcome),
  `threshold_dependent` (more than one), `production_value`, and every
  consecutive `change` between ladder points.

Units and directions are the evaluators' existing ones: fractions are
unitless with direction higher except `ambiguous_placement_fraction` lower;
supported lengths and segment counts are nt or counts with higher
descriptively better; `read_kmer_reliable_fraction` is higher. The
sensitivity summary is informational: it states which values depend on `T`,
never which threshold is better.

## Denominators

Each row keeps its documented evaluator denominator (distinct reliable read
k-mers for recall, distinct assembly k-mers for precision and the observed
fraction, distinct observed read k-mers for the reliable fraction, distinct
segments/read words for continuity). The threshold changes only the reliable
subsets, so every row of one family must share the same sampled-pair and
distinct-molecule counts; `validate` refuses a mixed sample. The pair
denominator is the shared bottom-k original-pair sample, never an
assembler-selected subset.

## Missing, empty and ambiguous cases

Missing is never zero, at every threshold:

* No sampled pairs: every value is `None` at every `T`; the summary has no
  measured outcome, never a numeric zero.
* Pairs exist but no usable read k-mer (all windows ambiguous or below the
  Phred threshold, or shorter than `k`): every value is `None` at every `T`.
* Empty but valid assembly with usable reads: recall is a measured `0`,
  precision and the observed fraction are `None` (empty denominator), and the
  read reliable fraction stays defined because it is assembly-independent.
* Usable reads but no reliable word at `T`: recall and precision are `None`,
  the reliable fraction is a measured `0`, and continuity keeps measured zero
  totals with `read_word_covered_fraction` and the junction fraction `None`.
  Once unavailable, a value stays unavailable at every higher threshold
  because the reliable set only shrinks; the tests pin this.
* Ambiguous assembly windows are excluded by the evaluator and counted in
  `assembly_ambiguous_windows`; they never become a word at any threshold.
* Absent assembly artifact: the bounded FASTA reader fails closed
  (`FileNotFoundError`); it is not an empty assembly.

## Provenance, version and configuration

* Schema `read-metrics-minimum-support-v1`, policy
  `minimum-support-sensitivity-diagnostic-v1`,
  `qualification_claim: false`.
* The configuration is the canonical `Config`; `validate` re-derives it, so a
  non-canonical or mistyped field is refused.
* Rows are revalidated by the owning evaluator under its own schema and
  policy; the summary is recomputed from the rows and must match exactly.
* These are analysis reports, not proofs: they carry no stage identity, source
  or seal binding, and never enter the signed publication snapshot. The
  optional `sampling` record names only the bottom-k method and the original
  pair count. The CLI prints aggregate JSON only, with no read names,
  sequences, qualities, paths or individual placements.

## Bounded resources

The ladder is capped at 32 thresholds. The evaluators keep their existing
`max_pairs`, `max_unique_windows` and `max_assembly_bases` budgets, the sample
is read once, and only the small aggregate reports are retained per threshold.
No read sequence is materialized beyond the shared sample and no artifact is
written.

## Limitations

* The bottom-k sample is deterministic but finite; threshold crossings inherit
  its sampling variance and no interval is claimed.
* The threshold is an absolute count, not coverage-calibrated; unequal library
  depths and insert sizes need their own calibration.
* Fixtures are small synthetic constructions, not a cohort. One ladder over
  them cannot establish an absolute threshold for real libraries.
* A lower threshold does not make a low-depth region correct; a higher one does
  not remove sequencing-error words at high depth. The metric measures read
  support, not base correctness.
* A threshold ladder is analysis metadata, not a new metric identity. The
  signed snapshot still carries exactly one policy-bound value per metric.
* This document records evidence, not a decision. Whether to keep `3`, lower
  it, raise it, or make it family-specific remains a Founder policy choice.

## Fixtures

`benchmarks/test_read_metrics_minimum_support.py` (deterministic, synthetic
only) covers the twelve requested cases: perfect sequence, substitutions,
deletion, false join (observed unsupported junctions at low threshold that
become an unobserved gap at production threshold), fragments (total not lower,
longest not higher), repeats (no extra credit versus one copy), exact
duplicates (identical values and summary), two variants (the weaker one drops
out as `T` rises), low depth (recall `1` at `T=1`, unavailable at `T=2`),
reverse complement (exact invariance), unmapped reads (kept in the
denominator), and absent artifacts versus empty assemblies versus no reads
versus unusable reads. It also pins ladder validation and the 32-entry cap,
production-threshold inclusion, persistent unavailability, non-increase of the
reliable-set counts and fixed-denominator fractions (recall is a ratio of two
shrinking sets and is explicitly not assumed monotone: a one-molecule foreign
region leaving the reliable set can raise it, while precision falls),
persistent unavailability, threshold-independent denominators, measured zero
versus missing, JSON round-trip validation, tampered rows and summaries,
sampling-record checks, mixed-sample refusal, the policy description and the
CLI aggregate.

Run `PYTHONPATH=. python -m pytest
benchmarks/test_read_metrics_minimum_support.py -q`. No cohort arm was run or
rerun.
