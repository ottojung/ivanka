# Rigorous joint paired-read consistency diagnostics (experimental v2)

Status: experimental. This is not a qualification gate, composite score, or
replacement for the frozen v1 public paired-read consistency metric. It
changes no published value, MiCall artifact, benchmark schedule or P0/P1
policy.

The five reference-independent metrics requested for Ivanka's benchmark are
already implemented on main as the frozen v1 diagnostics: k-mer recall,
k-mer precision, read-supported continuity, paired-read consistency and the
seeded likelihood upper bound, plus the separate exact likelihood
diagnostic. This document specifies the next rigor increment for paired-read
consistency. It is implemented by
`benchmarks/read_metrics_paired_consistency.py` with fixtures in
`benchmarks/test_read_metrics_paired_consistency.py`.

## Why a v2

The v1 evaluator is frozen by its scientific implementation digest. It
publishes one seed-tolerant boolean: the share of sampled pairs with at
least one approximate placement. That scalar:

1. **Hides the exact relation.** The exact joint-placement fraction and the
   ambiguity fraction are computed by the oracle but never catalogued.
2. **Collapses ambiguity.** One bit says "more than one placement"; the
   number of placements is not reported.
3. **Cannot separate break reasons.** A missing mate, mates on different
   sequences, a wrong orientation and an impossible insert length all look
   identical: no placement.
4. **Counts duplicate molecules repeatedly.** Exact duplicate read pairs are
   independent records in v1.

V2 keeps the same frozen original-pair sample, adapter policy, insert
bounds and exact inward-placement relation, and reports these distinctions
explicitly. It is an additive diagnostic; v1 remains the published
comparison key.

## Definitions

Common input: one deterministic bottom-k sample of at most 1,000 original
read pairs, shared by every assembler of a case. Both mates are always kept
together. Exact terminal standard-adapter prefixes of at least 12 nt are
trimmed exactly as in v1.

Assembly input: the final whole-seed MAX MiCall consensus sequences for one
stage. Sequences are upper-cased, ambiguity codes are translated to `N`,
exact reverse-complement duplicates are collapsed, and both strands of each
distinct sequence are considered.

Read support counts **distinct original molecules**, not read records:
exact duplicate trimmed pairs (both mates, qualities included) contribute
once. This is exact trimmed-record identity, not biological molecule
inference: two records of one molecule with different quality strings count
twice, and two independent molecules with identical reads and qualities
count once. `pairs` and `adapter_trimmed_mates` are record counts; the other
counts are per distinct molecule. A pair whose mates are not both ACGT (for
example containing `N`) stays in the denominator and is counted as
`ambiguous_pair_bases`; it is never silently dropped.

A **joint placement** is a pair of positions on the same oriented sequence
such that:

* the left mate occurs forward at `s`;
* the reverse complement of the right mate occurs at `e` (the right mate is
  read on the opposite strand);
* the implied fragment length `e + len(right) - s` is between
  `insert_min` and `insert_max` inclusive;
* mates may overlap, with the same overlap arithmetic as v1.

All placements are enumerated; no best mapping is chosen. Every physical
fragment has exactly one strand representation with the left mate forward,
so counting left-forward placements over both strands counts every mapping
once. The fragment length must also be at least the longer mate, as in v1's
overlap arithmetic. Multiplicity is counted exactly for 1-8 placements and
then reported in the `placements_9_plus` bucket, which is explicitly a lower
bound rather than a fabricated exact total.

Per-pair classes are mutually exclusive and assigned in this order:

| Class | Meaning |
|---|---|
| `ambiguous_pair_bases` | at least one mate contains a non-ACGT base |
| placed (bucketed) | at least one joint placement |
| `no_mate_pairs` | neither mate occurs anywhere |
| `one_mate_pairs` | exactly one mate occurs somewhere |
| `different_sequence_pairs` | both mates occur but never on a common sequence |
| `same_strand_only_pairs` | both mates share a sequence only in the same orientation |
| `insert_incompatible_pairs` | the mates share a sequence but no insert-compatible inward placement exists (including an opposite-strand pair pointing outward) |

Values, per covered and uncovered final stage:

| Value | Unit | Direction | Definition | Denominator |
|---|---|---|---|---|
| `joint_placement_fraction` | fraction | higher | pairs with at least one joint placement | distinct molecules |
| `unique_placement_fraction` | fraction | higher | pairs with exactly one joint placement | distinct molecules |
| `ambiguous_placement_fraction` | fraction | lower | pairs with at least two joint placements | distinct molecules |
| `mate_concordant_fraction` | fraction | higher | pairs whose mates share a sequence in any relative orientation | distinct molecules |

The denominator is always the number of distinct original molecules,
including unmapped and unplaceable pairs. Counts additionally expose
`pairs`, `duplicate_pairs`, `adapter_trimmed_mates`, the multiplicity
buckets, every reason class and `mate_concordant_pairs`.

## Missing, empty and ambiguous cases

Missing is never zero:

* No sampled pairs: `status = no_reads`, every value is `null`.
* Empty but valid assembly with sampled pairs: every fraction is `0`, a
  real zero because the pairs have no support; they are not missing.
* Absent assembly artifact: the caller fails closed (`FileNotFoundError`
  from the bounded FASTA reader); it is not an empty assembly.
* A pair with `N` or another ambiguity code in a mate is counted in the
  denominator and classified `ambiguous_pair_bases`; it is never placed.
* Multiplicity above 8 is the `placements_9_plus` bucket, a documented
  lower bound on that pair's exact count.
* The scalar occurrence-scan budget is unchanged. When the publication
  worker encounters that exact refusal, it can attempt the independently
  bounded exact indexed implementation. If that also exhausts its budget,
  the affected stage remains unavailable. Nothing is truncated or guessed.

## Provenance, versioning and configuration

The report schema and policy are both
`read-metrics-paired-consistency-v2`. Each report contains the full frozen
configuration, every count above and `qualification_claim: false`. It
contains no read names, sequences, qualities, paths or individual
placements. The CLI emits only aggregate values and the sampling method plus
original pair count.

Source binding for publication follows the existing v1 contract: original
mate hashes, stage source hashes, receipt/seal identity and evaluator
implementation digest. A separate proof family
(`ivanka.final-consensus-paired-consistency-proof.v1`) keeps retained v1
proofs valid and never rewrites them. An exact indexed calculation has
its own schema, `ivanka.final-consensus-paired-consistency-indexed-proof.v1`,
with the original scientific implementation map plus the indexed evaluator
digest. The stage binding, sample, policy, counts and values are unchanged;
existing scalar proofs retain their original bytes and implementation identity.

## Bounded resources

The evaluator scans the shared pair sample once, keeps at most 1,000 pairs'
worth of opaque molecule digests plus bounded occurrence lists, and stores
one record per pair classification. It reuses the v1 `max_pairs` and
`max_assembly_bases` budgets and adds an explicit occurrence-scan budget; it
refuses rather than truncating. The indexed alternative first groups
requested nonempty exact mate strings by prefixes of at most 16 bases,
verifies the full string at every candidate occurrence, and retains sorted
positions per oriented assembly sequence. Binary searches count inward
placements in the allowed insert interval, with the same multiplicity
saturation and co-occurrence flags as the scalar evaluator. Prefix work,
full-string verification, retained positions and pair searches are
separately charged against explicit bounds (100,000,000 work units and
1,000,000 retained positions). Repetitive inputs or many distinct prefix
widths can still refuse explicitly. The scalar evaluator remains the
default; fallback is permitted only on its occurrence-budget refusal,
not on invalid input or source errors.

## Limitations

* Exact matching is conservative: a pair with sequencing errors can be
  absent from the exact relation even when its molecule is correct. The
  tolerant v1 seeded diagnostic remains the error-tolerant view.
* No indels, variant bases or quality-weighted placement are modeled here;
  this is a combinatorial consistency diagnostic, not a likelihood.
* The insert bounds are the configured fixed interval, not an empirically
  estimated insert distribution.
* Read-only placement does not establish phase, a unique molecule or a
  haplotype; repeats can make a correct pair look ambiguous.
* Multiplicity above 8 is bucketed, not counted exactly.
* The bottom-k sample is deterministic but finite; differences between arms
  inherit sampling variance.
* The scalar occurrence-scan budget bounds assembly length times sampled
  pairs (about 16.7 kb of distinct assembly at 1,000 pairs). The exact
  index can recover many such refusals but has independent finite resource
  bounds; neither calculation truncates the evidence.
* A pair whose mates occur only on opposite strands pointing outward is
  classified `insert_incompatible` and still counts as mate-concordant; the
  concordance fraction describes co-occurrence, not a valid fragment.
* This metric alone must never establish assembly correctness or
  qualification.

## Deterministic fixtures

The test suite covers a perfect inward pair, a substitution and an internal
deletion in a mate, same-strand-only orientation, insert bounds, overlapping
mates, repeats with multiple placements, mates on different sequences,
duplicate read pairs, reverse-complement contigs, unmapped reads, ambiguous
bases, an empty assembly versus no reads versus an absent artifact, bucket
saturation and report tampering.

## Publication integration

The four values are published per covered and uncovered final stage as
`covered_*`/`uncovered_*` diagnostics in the `Read agreement` category.
They are additive: the frozen v1 keys keep their old proofs and values. The
private cache is append-only, stage-addressed and owner-only; the worker
recomputes every group twice before writing, and `apply` validates the whole
proposed projection before mutating any row. Publication remains opt-in.
An absent proof adds no diagnostic key, and a measured stage with an
undefined value stays absent rather than zero. Both independent computations
must agree, including implementation provenance. A budget refusal in one
stage does not invalidate an independently verified sibling stage; the
worker reports that stage's reason separately and caches no partial proof.

## Stage-policy snapshot extension

`benchmarks/read_metrics_stage_policy.py` exposes the four v2
paired-consistency values as an additive snapshot extension, one metric
increment after the v2 k-mer recall/precision wiring. The frozen v1
`SNAPSHOT_KEYS`, the v2 k-mer `V2_SNAPSHOT_KEYS` and mapping, the
publication proof schema and the collector code identity are unchanged:
paired-consistency keys live in `V2_PAIRED_CONSISTENCY_SNAPSHOT_KEYS` and
are only emitted when a caller asks for
`snapshot_values(..., include_v2_paired_consistency=True)` (or calls
`v2_paired_consistency_snapshot_values` directly). Names are the existing
`covered_/uncovered_` catalogue and website keys
(`covered_joint_placement_fraction`,
`covered_unique_placement_fraction`,
`covered_ambiguous_placement_fraction`,
`covered_mate_concordant_fraction`, and the uncovered counterparts).

Evidence is a v2 paired-consistency report or stage proof carrying
`status`, `counts` and `values` under a record's optional
`v2_paired_consistency` key. It is re-validated by the v2 evaluator, so
count identities (joint/unique/ambiguous/concordant, reason classes and
multiplicity buckets), the configured insert bounds from the report's own
`config`, and the value formulas cannot drift from the evidence.
Proof-family provenance fields (schema name, binding digest,
implementation pins) are ignored here exactly as the v1 snapshot ignores
collector provenance; the owning proof family validates them. A claimed
qualification is rejected. A present report must share the v1 pair
denominator, and all stages must share one denominator. An absent artifact
(old snapshot, stage without paired-consistency evidence, unavailable
stage) maps to `None`, never zero; a measured empty assembly maps to `0`
for every fraction, while no sampled pairs maps every value to `None`,
preserving missing-vs-zero. Units are fraction; direction is higher for
joint, unique and concordant and lower for ambiguous.
`describe_v2_paired_consistency_policy` records the schema, policy,
production configuration, missingness and the read-only phasing
limitation. This is a diagnostic extension, not a gate or composite, and
`proof_snapshot_values` remains v1-only.

No benchmark arm was executed or rerun for this wiring: validation is the
deterministic synthetic fixture suite in
`benchmarks/test_read_metrics_stage_v2_paired_consistency_wiring.py`
(perfect, substitution, deletion, false join, fragments, repeats, exact
duplicates, two variants with single- and both-haplotype reads, sparse low
depth, reverse complement, foreign/unmapped reads, orientation and insert
reasons, ambiguous windows, absent artifacts versus empty assemblies
versus no reads, proof payloads and report tampering). A bounded pilot on
retained outputs remains future work; these fixtures do not establish
cohort behavior. No PX arm was measured, no full cohort was rerun, and no
qualification rule changed.
