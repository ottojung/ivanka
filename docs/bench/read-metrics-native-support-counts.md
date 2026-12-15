# Native-stage diagnostics and break/support-count publication (2026-12-09)

Diagnostic-only increment, no qualification, threshold, stage, lease,
cohort, MiCall, or resource change. Synthetic fixtures only.

## Native stage: reported separately, never in the signed snapshot

Only `covered`/`uncovered` final MiCall stages are published in the signed
snapshot. Native contigs exist only in unauthenticated diagnostics.
Publishing a native stage in the signed snapshot would need a new proof
binding and metric identity, a policy decision not made here.

`benchmarks/read_metrics_stage_policy.py` therefore provides a separate
surface:

- `NATIVE_DIAGNOSTIC_STAGE = "native"`,
  `NATIVE_DIAGNOSTIC_SCHEMA = "read-metrics-native-diagnostic-v1"`.
- `describe_native_stage_policy()` documents unauthenticated provenance,
  the shared deterministic original-pair sample and configuration, missing
  distinct from zero, and the limitation that native contigs predate MiCall
  stitching/mapping/consensus filtering, so a native advantage alone never
  establishes final pipeline improvement.
- `native_diagnostic_values(native_record, reference_pairs=None, ...)`
  validates one native record shaped like one entry of `snapshot_values`
  (`status` measured/unavailable, `report` plus optional `v2`,
  `v2_continuity`, `v2_paired_consistency`, `v2_likelihood`,
  `v2_abundance_likelihood`, `abundance_complexity`,
  `v3_paired_consistency` slots) and returns
  `{native_<key>: value-or-None}`. An unavailable record yields None for
  every requested key. When `reference_pairs` is given, present evidence
  must share that
  pair denominator, otherwise the comparison is refused instead of silently
  comparing different samples. Any non-production stage name still raises
  in `snapshot_values`/`proof_snapshot_values`; native values never leak
  there.

`benchmarks/assembler_bench/metric_catalog_native.py` is the standalone
diagnostic catalogue (stage `native`, same bare value keys as the final
stages, explicit native provenance). It is never merged into the signed
publication catalogue, never ranked, and never a qualification input.

## Version 3 paired-consistency readback

The native value surface also carries the opt-in version 3
paired-consistency readback (`include_v3_paired_consistency=True`): the four
physical-placement fractions and the informational representation count
appear as `native_v3_<key>`, namespaced so a mapping that requests both
revisions never overwrites the version 2 identity. One physical placement is
identified by its canonical sequence and fragment interval on the canonical
strand, so mirrored representations of one locus count once. Units and
directions are exactly the final-stage v3 ones (fractions higher except
ambiguous lower; representations unspecified). A no-read sample keeps the
four fractions missing (`None`) while `native_v3_placement_representations`
is a measured zero; an absent artifact maps all five to `None`; when both
revisions are requested the documented v3-refines-v2 relation is enforced.

The standalone native catalogue and the website now carry every `native_`
value key emitted by the mapping, including these five, and the website also
carries every native count key. No emitted native key is left without a
human-readable description, unit, direction and denominator statement.

## Break/support counts: additive integer diagnostics

Continuity `unsupported_joins`/`repeat_breaks`/`variant_segments`,
paired reason classes and the distinct-molecule denominator, and k-mer
absent/low-depth/reliable strata including ambiguous-window and
short-contig counts are computed by the v2 evaluators but were not
published as snapshot values. The shared sampling provenance is published
the same way: `sampled_pairs` is the v1 pair denominator, and
`original_pairs` is the full library size only when an explicit bottom-k
sampling record is bound (`None` otherwise: missing, never zero). Every
present sampling record must name bottom-k, satisfy
`sampled == min(config.max_pairs, original)`, and agree across stages and
families. The sample is finite, so arm differences inherit sampling
variance. Widening the public value surface is additive
here and diagnostic-only. The continuity v3 junction counts
(`observed_junctions`/`supported_junctions`, the denominator and numerator
of `junction_supported_fraction`) are published the same way: unit
`count`, direction informational, missing (`None`) for an absent artifact,
an unavailable stage, or retained v2 continuity evidence that predates
them, and measured integers (including a measured zero supported count
when a junction is observed and none is supported) for present v3
evidence, on both the final-stage and native surfaces.

- `SUPPORT_COUNT_DIAGNOSTIC_SCHEMA = "read-metrics-support-counts-v1"`.
- `describe_support_count_policy()` documents every published count with
  unit `count`, per-count direction notes (fewer breaks is descriptively
  better; segment totals and denominators are informational), denominator,
  and missing semantics (None distinct from zero).
- `support_count_snapshot_values(stages, include_v2=False,
  include_v2_continuity=False, include_v2_paired_consistency=False,
  include_sampling=False)`
  accepts the same record shape as `snapshot_values` and returns
  `{stage_<count_key>: int-or-None}`. An unavailable stage yields None.
  Present evidence must share one pair denominator across stages and with
  the v1 sample. Shared denominator keys (e.g. `distinct_molecules`)
  appearing in two families must agree, otherwise the mapping refuses.
- `native_support_count_values(native_record, ..., reference_pairs=None)`
  is the single-record native counterpart with a `native_` prefix. It
  applies the same fail-closed validation as the final-stage mapping: an
  unavailable record must carry no report or requested-family evidence, a
  measured record must carry a v1 pair denominator, and all present
  families (plus `reference_pairs` when given) must share that sampled-pair
  denominator — a duplicate pair that changes the sampled-pair count while
  leaving the distinct-molecule count unchanged is a different sample and
  is refused.

`benchmarks/assembler_bench/metric_catalog_support_counts.py` is the
standalone diagnostic catalogue (stages `covered`/`uncovered`, counts only).
It is never merged into the signed publication catalogue, never ranked,
and never a qualification input.

Units, direction, denominator, and missingness:

- Values keep their existing units/directions (fractions higher except
  ambiguous lower; NLL lower; nt higher).
- Counts use unit `count`. Break/reason counts use direction `lower`
  (fewer breaks is descriptively better); segment totals, strata totals,
  denominators and ambiguous counts use `informational` (no better/worse
  claim). None of them is a gate and no composite is formed.
- Missing is None distinct from zero in every helper: no sampled pairs,
  no usable read k-mer, absent artifact, retained v2 reports without
  contig counts (those contig counts are None), and budget refusals stay
  missing, never zero. An empty assembly yields measured zeros where the
  evaluator defines them.
- Provenance/version/config: reports carry their own `schema`, `policy`,
  and canonical `config`; native records carry unauthenticated
  provenance and are never publication-eligible. Minimum read support is
  the evaluator's own `min_pairs` distinct molecules (production k=31,
  Q15 throughout, at least 3 distinct molecules; exact duplicate trimmed
  pairs collapse to one molecule). The snapshot boundary revalidates every
  payload through the evaluator, so count identities, fractions, and
  missingness cannot drift.

## Limitations kept

- Read-only links do not establish long-range phase across repeats or
  variants; overlapping fragments can credit homologous flanks twice;
  exact matching is a conservative lower bound and sequencing errors can
  hide a correct molecule; the tolerant v1 metric remains the
  error-tolerant view. Documented, not solved, here.
- Continuity fractions remain reliable-k-mer intersections for the
  assembly and read-word coverage values; a separate additive
  `junction_supported_fraction` now measures link-supported junctions
  without redefining them, so the qualification-bound metric identity is
  unchanged. Nonredundant totals still merge only within each distinct
  sequence. Fitted abundance ranking, minimum-support thresholds, the
  QMET-vs-diagnostic tension, reliable-fraction ranking, duplicate-molecule
  identity and native-stage publication remain policy questions recorded in
  `read-metrics-rigor-audit-20261209.md` and are not changed here.

## Fixtures

`benchmarks/test_read_metrics_native_support_counts.py` (deterministic,
synthetic only) covers perfect, substitution, deletion, false join
(unsupported join = 1), fragments, repeats, exact duplicates, two variants,
low depth, reverse complement, unmapped reads, ambiguous windows, empty
assembly, and absent artifacts, plus policy/catalogue/website agreement
(including every emitted native value and count key), the version 3
paired-consistency readback with missing distinct from a measured zero, and
denominator-refusal checks.

Run `PYTHONPATH=.:benchmarks python -m pytest
benchmarks/test_read_metrics_native_support_counts.py -q`. No cohort run.
No retained physical or synthetic archive was accessed for this change.
