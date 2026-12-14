# Original-pair sample-size sensitivity (2026-12-14)

Diagnostic-only increment for the recorded Founder-policy item "sampling
uncertainty". It measures how the five reference-independent read metrics move
across an explicit ladder of bottom-k original-pair sample sizes. It chooses no
sample size and changes no gate, ranking, default or qualification policy.

## Why this increment

Every read metric is computed on one deterministic bottom-k sample of at most
`Config.max_pairs` original paired reads (production 1,000). The sample bound
is a resource policy as well as a statistical one: a smaller sample costs less
work but carries more sampling noise, and a larger one costs more. The rigor
audit records the sampling uncertainty as a Founder decision. This increment
supplies exact sensitivity evidence: the frozen evaluators are re-run on
nested prefixes of one sample at every requested size, and each value is
reported with the exact outcome at each size. The decision stays with the
Founder; nothing is selected here.

## What is measured

`benchmarks/read_metrics_sampling_sensitivity.py` takes an assembly and one
complete bottom-k sample in rank order, exactly as
`read_metrics_oracle.original_pair_sample` returns it. A smaller sample is
the prefix of a larger one, so every row is nested in the production row on
the same reads. For every size `S` in the evaluated ladder it calls the
unchanged evaluators with `Config.max_pairs = S`:

| Family | Evaluator | Revision |
|---|---|---|
| `oracle` | `read_metrics_oracle.evaluate` | frozen v1 seeded likelihood upper bound and v1 values |
| `kmer` | `read_metrics_kmer_support.evaluate` | `read-metrics-kmer-support-v3` |
| `continuity` | `read_metrics_continuity.evaluate` | `read-metrics-continuity-support-v3` |
| `paired` | `read_metrics_paired_consistency.evaluate` | `read-metrics-paired-consistency-v2` (production default) |
| `exact` | `read_metrics_exact_factorized.evaluate` | exact fixed-prior pair marginal with the seeded bound and the truncation gap |

The abundance mixture is a separate fitted model family with its own
publication path and is deliberately not included; it has its own bounded
ladder in [the abundance sensitivity contract](read-metrics-abundance-sensitivity.md).
The paired version 3
revision is a refinement of the same physical-placement identity; the
production default is version 2, so version 2 is the row here.

* Default ladder: `100, 250, 500, 1000`. Positive integers, strictly
  increasing, at most 32 entries **after** the production size is included.
  The requested ladder is recorded as `requested_sizes`; requested sizes are
  clamped to the available sample and the production size
  `min(Config.max_pairs, original pairs)` is always evaluated, so the
  current policy point is never missing from the evidence.
* Every row is a complete evaluator report for its family: the k-mer,
  continuity and paired rows carry schema, policy, configuration, counts and
  values; the frozen v1 oracle row carries schema, configuration, counts and
  values but no policy; the exact row carries schema, configuration, pair
  counts, cell accounting and statuses but no policy and no `counts`
  mapping.
* Per family and value the summary records `by_size` (one outcome per size),
  `distinct` (sorted unique available outcomes), `measured` (at least one
  available outcome), `stable` (at most one distinct outcome),
  `sample_size_dependent` (more than one), `production_value`,
  `missing_sizes` and every consecutive `change` between ladder points.

Units and directions are the evaluators' existing ones. The likelihood
values are nats per pair, lower better; the support fractions are unitless
with direction higher except `ambiguous_placement_fraction` lower; supported
lengths are nt and counts are counts. The sensitivity summary is
informational: it states which values depend on the sample size, never which
size is better.

## Denominators

Each row keeps its documented evaluator denominator. The pair denominator is
the nested bottom-k original-pair prefix, never an assembler-selected subset,
and every family in one row scores the identical prefix. The validator checks
that identity across families at each size: sampled pairs, distinct
molecules, duplicate pairs and adapter-trimmed mates (sample-only counts)
must agree wherever a family reports them, as must the distinct assembly
k-mer denominator across the oracle, k-mer and continuity rows; distinct
molecules and adapter trims are also non-decreasing across sizes, as nested
prefixes require. The k-mer and continuity families additionally count
distinct k-mers; the paired family counts distinct molecules; the exact
likelihood counts feasible fragments per pair. A row's `counts["pairs"]` (or
exact `pairs`) must equal the ladder size, and each row's configuration must
equal the production configuration with only `max_pairs` replaced by that
size (`1` for the zero-pair row, because the configuration requires a positive
bound).

## Missing, empty and ambiguous cases

Missing is never zero, at every size:

* No sampled pairs (original count zero): the ladder is `[0]`, every value is
  `None`; the summary has no measured outcome, never a numeric zero.
* Pairs exist but no usable read k-mer: every support value is `None` at
  every size, exactly as the owning evaluator defines.
* Empty but valid assembly with usable reads: the evaluators keep their
  documented measured zeros and empty-denominator `None` values; the exact
  likelihood still has the pure-noise value.
* A budget refusal in the exact likelihood is `None` at that size, never a
  worse zero; the seeded value may still be measured.
* Ambiguous assembly windows and read windows are excluded and counted by
  the owning evaluators; they never become a word at any size.
* Absent assembly artifact: the bounded FASTA reader fails closed
  (`FileNotFoundError`) when consumed; it is not an empty assembly.

## Provenance, version and configuration

* Schema `read-metrics-sampling-sensitivity-v1`, policy
  `sampling-sensitivity-diagnostic-v1`, `qualification_claim: false`.
* The configuration is the canonical `Config`; `validate` re-derives it, so a
  non-canonical or mistyped field is refused.
* The k-mer, continuity and paired rows are revalidated by their owning
  evaluators under their own schema and policy. The oracle and exact rows
  have no public validator in their modules, so this module shape-checks
  them fail-closed: complete field set, canonical configuration, sample
  denominator, status/value/gap consistency for the exact row (including
  cell accounting and measured-vs-refused consistency), and status/value
  consistency, count identities, fraction-from-count derivation and ranges
  for the oracle row. The summary is recomputed from the rows and must
  match exactly.
* These are analysis reports, not proofs: they carry no stage identity,
  source or seal binding, and never enter the signed publication snapshot.
  The optional `sampling` record names only the bottom-k method and the
  original pair count. The CLI prints aggregate JSON only, with no read
  names, sequences, qualities, paths or individual placements.

## Bounded resources

The ladder is capped at 32 sizes, one bottom-k sample is read once, and only
the aggregate reports are retained per size. The evaluators keep their
existing `max_pairs`, `max_unique_windows`, `max_assembly_bases`,
`likelihood_base_budget` and exact cell-budget limits. No artifact is
written.

## Limitations

* The ladder is one nested deterministic sample, not independent
  replicates. It shows sensitivity to the sample bound but claims no
  confidence interval or standard error.
* The bottom-k sample is deterministic but finite; a stable value on this
  ladder does not prove stability on another library.
* A sample-size ladder is analysis metadata, not a new metric identity. The
  signed snapshot still carries exactly one policy-bound value per metric.
* The exact fixed-prior likelihood is bounded by its own cell allowance; a
  refusal at a larger size is missing evidence, never a worse zero.
* The abundance mixture and the version 3 paired revision are separate model
  or identity families and are not rows here.
* Fixtures are small synthetic constructions, not a cohort. One ladder over
  them cannot establish an absolute sample size for real libraries.
* This document records evidence, not a decision. Whether to keep 1,000,
  lower it, raise it, or make it family-specific remains a Founder policy
  choice.

## Fixtures

`benchmarks/test_read_metrics_sampling_sensitivity.py` (deterministic,
synthetic only) covers the twelve requested cases: perfect sequence
(recall one at every available size), substitutions (no improvement), a
deletion (longest segment not longer), a false join (observed unsupported
junctions), fragments (total not lower, longest not higher), repeats (no
extra credit versus one copy), exact duplicates (identical production
values), two variants (both measured), low depth (unavailable when no word
reaches the threshold, distinct from an absent sample), reverse complement
(exact invariance), unmapped reads (kept in the denominator with a measured
fraction), and absent artifacts versus empty assemblies versus no reads
versus an exact budget refusal. It also pins nested-sample prefixes from real
FASTQ, ladder validation and the 32-entry cap (including the post-production
union), production-size inclusion, requested-ladder recording and clamping,
incomplete-sample refusal, missing excluded from the distinct set, measured
zero versus missing, JSON round-trip validation, tampered rows, configs and
summaries, mixed-sample refusal (including a same-configuration different
sample), exact-row status/gap/cell-accounting refusal, boolean ladder
metadata refusal, the policy description, privacy of the aggregate, and the
CLI aggregate.

Run `PYTHONPATH=. python -m pytest
benchmarks/test_read_metrics_sampling_sensitivity.py -q`. No cohort arm was
run or rerun.
