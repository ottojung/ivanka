# Rigorous joint paired-read consistency diagnostics (experimental v2; explicit v3 revision)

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

## Version 3 revision: one physical placement counted once

Version 2 counts left-forward joint placements over **both strand
representations** of every distinct assembly sequence. Its text claims that
this counts every physical fragment once because "every physical inward
fragment has exactly one representation with the left mate forward". That
claim fails when both representations match: for example `TTACGTGG` and its
reverse complement `CCACGTAA` both carry `ACGT` at position 2, so the pair
`ACGT`/`ACGT` with a 4 nt insert is enumerated twice even though it is one
locus. Version 2 then reports `placements_2` and `ambiguous_pairs` for a
fragment that is physically unique.

Version 3 identifies one physical placement by

    (canonical assembly sequence, fragment interval on the canonical strand)

The interval `[start, stop)` on a sequence and `[len - stop, len - start)` on
its reverse complement are the same physical fragment. The interval is
therefore expressed in coordinates of the canonical strand: it is kept when
the observed sequence is already the canonical representative and mirrored
otherwise. Taking the smaller interval under the involution regardless of
the observed strand would be wrong: two genuinely distinct loci can be
mirror images of each other, and would collapse into one key. Two placements
share a key exactly when they are one locus seen from opposite strands;
distinct loci, including the copies of a genuine repeat, keep distinct keys.
Multiplicity is the size of that set, saturated at the documented bucket
cap.

One boundary remains. An assembly sequence equal to its own reverse
complement (for example `ACGTACGT`) cannot distinguish one locus from a
tandem repeat: the sequence is its own canonical representative, so a
fragment interval and its mirror interval both keep their canonical-strand
coordinates and distinct keys. Collapsing mirror intervals in that case
would wrongly merge genuinely distinct mirror-symmetric loci, so version 3
conservatively keeps such a pair ambiguous (`placements_2`). The
`joint_placement_fraction` and `mate_concordant_fraction` are unaffected.

The revision is selected explicitly by schema and policy
`read-metrics-paired-consistency-v3`, implemented in
`benchmarks/read_metrics_paired_consistency_v3.py` with fixtures in
`benchmarks/test_read_metrics_paired_consistency_v3.py`. It adds the
`placement_representations` count: the number of strand representations
enumerated, which is at least the sum of the placement buckets. The
difference is the number of mirrored duplicates collapsed; it is exact when
the bucket cap is not reached and a lower bound when it is.

The count also has construction bounds. One physical placement has at most
one representation per strand, so a molecule contributes at least one
representation per counted placement and at most two, and counting stops at
the bucket cap of nine placements. Equivalently, a bucket of one placement
carries 1-2 representations, two placements 2-4, three or four 3-8, five to
eight 5-16, and the top bucket 9-18. `benchmarks/read_metrics_paired_representation.py`
checks these bounds at the publication projection and at the stage-policy
snapshot, because the version 3 evaluator is pinned by its proof family's
science digest and its own validator cannot be tightened for retained proofs.
A genuine report always satisfies them; an impossible representation count
is refused rather than published. This changes no value, schema, proof or
qualification policy.

What changes and what does not:

* `joint_placement_fraction` and `mate_concordant_fraction` are unchanged:
  a pair is placed or concordant whether or not its locus was represented
  twice.
* `unique_placement_fraction`, `ambiguous_placement_fraction` and the
  multiplicity buckets change only for pairs whose representations collapse.
  A pair can only move from ambiguous to unique, never the reverse.
* The denominator, reason classes, duplicate-molecule identity, sampling,
  adapter policy, insert bounds, configuration and the four value names,
  units and directions are unchanged.
* Version 2 reports still validate byte-for-byte under their own schema and
  policy, through the pinned version 2 validator. A version 2 report cannot
  be relabelled as version 3 (it lacks `placement_representations`), and a
  version 3 report cannot be relabelled as version 2.
* The version 2 evaluator file is untouched, so the version 2 proof family's
  recorded implementation digest still matches. The stage-policy snapshot
  and the native diagnostic readback expose version 3 behind an explicit
  opt-in flag (see the next section). An additive version 3 proof family
  (`ivanka.final-consensus-paired-consistency-v3-proof.v1` and its indexed
  variant) pins the version 3 evaluator, and
  `benchmarks/read_metrics_paired_index_v3.py` computes the version 3
  physical-placement arithmetic under the same explicit index budgets. The
  publication worker and its cache accept an explicit version 3 revision
  (`--revision v3`, `Cache(..., revision="v3")`): the scalar evaluator, the
  indexed fallback, the proof schema and the cache validation are then all
  version 3. Version 2 remains the default revision of the publication
  projection (`apply`); a version 3 cache selects the version 3 projection
  into its own evidence slot, so no published version 2 diagnostic is
  rewritten.

## Stage-policy snapshot and native readback

`benchmarks/read_metrics_stage_policy.py` reads version 3 evidence from a
`v3_paired_consistency` record slot only when the caller passes
`include_v3_paired_consistency=True` to `snapshot_values` or
`native_diagnostic_values`. Every flag defaults to `False`, so the frozen
version 1 mapping and every version 2 mapping stay byte-identical.

The four fractions keep the version 3 names, units and directions (joint,
unique and mate-concordant higher is better; ambiguous lower is better) and
the distinct-molecule denominator. At this boundary they are namespaced
`v3_` (`{stage}_v3_joint_placement_fraction`, ..., `native_v3_...`) so
requesting both versions never overwrites the version 2 identity.
`v3_placement_representations` is an informational integer count with no
direction: it is the number of strand representations enumerated, at least
the sum of the placement buckets, exact below the bucket cap and a lower
bound at it. The difference between it and the bucket total is the number of
mirrored duplicates collapsed.

Missing and empty remain distinct:

* An absent version 3 artifact maps every key to `None`, never zero.
* A report with no sampled pairs has all four fractions `None`; its
  representation count is the measured zero.
* An empty but valid assembly with sampled pairs has measured zero
  fractions, not missing values.
* An unavailable stage that carries version 3 evidence is refused.

Provenance, versioning and configuration are the version 3 report's own:
schema and policy `read-metrics-paired-consistency-v3`, the frozen
configuration, the sampling record (bottom-k method and original pair
count), and `qualification_claim: false`. A version 3 proof-family payload
is read back by its counts and values; the owning proof family validates its
schema, binding and implementation pins, exactly as the snapshot boundary
does not re-validate version 2 proof provenance.

No minimum read support is introduced: as in version 2 a single distinct
molecule can define a fraction, and a no-read sample yields unavailable
rather than a zero. The reliability threshold of the k-mer and continuity
families is a different metric and does not apply here.

When both the version 2 and version 3 flags are requested, the two reports
for a stage must describe the same assembly. The boundary requires equal
pair denominators, equal placed-pair and mate-concordant classes, unchanged
joint and mate-concordant fractions, version 3 unique placements no smaller
and version 3 ambiguous placements no larger than version 2. These are
exactly the properties of the collapse; any other relation fails closed
instead of mixing evidence. This readback is diagnostic only and changes no
gate, threshold, default or composite.

## Provenance, versioning and configuration

The published report schema and policy remain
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

The version 3 family is additive and namespaced:
`ivanka.final-consensus-paired-consistency-v3-proof.v1` and
`ivanka.final-consensus-paired-consistency-v3-indexed-proof.v1`. It binds the
version 3 policy on the same source, stage and sample, pins the version 3
evaluator (and, for the indexed variant, both the frozen version 2 index and
the version 3 index), and validates its counts and values through the
version 3 evaluator. The version 2 schemas and science maps are unchanged, so
a version 2 proof can never be relabelled as version 3, or the reverse, and a
scalar proof can never claim the indexed implementation.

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
not on invalid input or source errors. The version 3 index computes the
version 3 physical-placement identity under the same budgets and saturation,
and is selected explicitly; the version 2 index and fallback are unchanged.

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
* If an assembly sequence equals its own reverse complement, one locus
  seen from opposite strands cannot be distinguished from a tandem repeat;
  the conservative choice keeps the pair ambiguous.
* Multiplicity above 8 is bucketed, not counted exactly.
* The version 3 revision is a separate explicit evaluator with its own
  additive proof family and indexed arithmetic. The publication worker and
  its cache select version 2 by default and accept version 3 only when the
  revision is requested explicitly; the two revisions share a cache root
  safely because the address is the policy binding digest, and neither
  returns or relabels the other's proof. The publication projection
  selects its revision from the cache: version 2 (the default) writes the
  version 2 slot, and an explicit version 3 cache writes the version 3 slot
  with `v3_`-namespaced diagnostics instead of overwriting published
  version 2 diagnostics. Version 3 proofs also read back through
  `paired_consistency.v3_stages` into the stage-policy `v3_` slot.
* Version 2 keeps its exact frozen behaviour, including the over-count of a
  fragment whose two strand representations both match; only version 3
  applies the physical-placement identity.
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
deletion in a mate, an assembly deletion breaking mate placement,
same-strand-only orientation, insert bounds, overlapping mates, repeats with
multiple placements, mates on different sequences, duplicate read pairs,
reverse-complement contigs, two variants (and a dropped variant), a false
join that places a spanning pair uniquely (placement-only phasing
limitation), a single molecule with no minimum-support threshold, unmapped
reads, ambiguous bases, an empty assembly versus no reads versus an absent
artifact, bucket saturation and report tampering. Version 3 adds the
palindromic double-representation reproduction, a genuine repeat that stays
ambiguous, a mirror-symmetric repeat whose two distinct loci stay distinct,
a self-reverse-complement assembly that conservatively stays ambiguous,
two variants, reverse-complement assemblies, insert and
same-strand cases, the unchanged joint/concordant fractions against version 2
on fixed and generated cases, bucket saturation, hybrid/relabelled report
rejection and an exact frozen version 2 report. The version 3 index is
checked differentially against the version 3 scalar evaluator on those fixed
cases, adversarial inputs and seeded random assemblies and reads, including
bucket saturation and explicit budget refusal without truncation. The
proof-family consumers are covered by
`benchmarks/test_paired_consistency_v3_worker.py`: cache revision isolation
and append-only immutability, version 3 worker measurement and caching,
version 3-only indexed fallback and refusal, the unchanged version 2 default,
version 2/version 3 equivalence and divergence, and the cached-proof to
snapshot readback where a missing stage stays distinct from a no-read stage
and from a measured zero.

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

The stage-policy snapshot surface also exposes an additive opt-in v2 mapping
(`read_metrics_stage_policy.v2_paired_consistency_snapshot_values` and
`snapshot_values(..., include_v2_paired_consistency=True)`) under the
distinct record slot `v2_paired_consistency`. The frozen v1 snapshot keys and
the v2 k-mer mapping remain byte-identical unless the paired-consistency flag
is explicitly requested. Evidence is revalidated by
`read_metrics_paired_consistency.validate`; qualification claims and policy
drift are rejected; denominators must match the shared v1 pair sample.
A present sampling record must reproduce the pair denominator under the
report's own `max_pairs` (`pairs == min(max_pairs, original_pair_count)`),
and configuration values must have the canonical types, not merely compare
equal to them (`min_pairs=True` and `k=7.0` are rejected at this snapshot
boundary even though the pinned evaluator's equality-only check accepts
them). The evaluator file itself is unchanged: it is pinned by the proof
family's implementation digest, so retained proofs keep validating
byte-for-byte, and this stricter binding applies only to evidence entering
the snapshot surface.

The version 3 cache and worker are selected explicitly:
`paired_consistency.Cache(root, revision="v3")`,
`paired_consistency_worker ... --revision v3`, and
`read_support_service ... --paired-revision v3`. In that mode the scalar
evaluator, the occurrence-budget indexed fallback, the proof schema
(`...-v3-proof.v1` or `...-v3-indexed-proof.v1`) and the cache validator are
all version 3; a version 3 scalar refusal never falls back to the version 2
index and a version 3 index refusal leaves the stage missing. The cache
address is the policy binding digest, so version 2 and version 3 proofs can
share one owner-only append-only root without either revision returning the
other's evidence, and a proof of the wrong revision is refused rather than
relabelled. `paired_consistency.v3_stages(base, store)` reads the cached
version 3 proofs for one source as the per-stage evidence expected by
`snapshot_values(..., include_v3_paired_consistency=True)`; a stage without a
cached proof is absent from the mapping and therefore `None` in the snapshot,
never a zero.

The publication projection follows the same explicit revision. A version 2
cache projects version 2 proofs under `paired_consistency_evidence` exactly
as before. A version 3 cache projects version 3 proofs under the separate
`paired_consistency_v3_evidence` slot with `{stage}_v3_<key>` diagnostics
(the four fractions plus `v3_placement_representations`); both slots may
coexist on one row, and a stage present in both must satisfy the same
refinement relation the stage-policy readback checks. That relation is one
shared predicate (`benchmarks/read_metrics_paired_refinement.py`): the
sampled pairs, molecule identity, ambiguity classification, placed-pair and
mate-concordant classes, every unplaced reason class and the joint/mate
fractions must be identical, and version 3 unique placements may only rise
while ambiguous placements may only fall. The unique/ambiguous counts,
their multiplicity buckets and the representation count are the only counts
allowed to move. The publisher accepts
the version 3 cache explicitly (`--paired-consistency-v3-cache`) and refuses
to change or drop previously verified version 3 evidence, exactly as for
version 2. The website catalogue carries the ten version 3 keys
(`metric_catalog_paired_v3`, units fraction/count, directions higher/higher/
lower/higher/unspecified) with self-contained descriptions; signed snapshots
predating them keep validating as the pre-v3 vintage. No gate, threshold,
default, composite or qualification policy changed.

Missing evidence is `None`, never zero.

## Bounded pilot: retained version 2 versus recomputed version 3 (2026-12-13)

No benchmark arm was executed or rerun. Four retained arms were recomputed
through the ordinary `read_support_service` backfill path with
`--paired-revision v3`, a fresh isolated cache and the common original paired
reads already bound by the existing stage proofs. The worker reads every group
twice and writes a proof only when the two independent readings agree. The
production configuration applies (insert 100-800 nt bounded by the longer
trimmed mate, no minimum support beyond one distinct molecule); every stage
used the frozen 1,000-pair bottom-k sample and 1,000 distinct molecules with no
exact duplicate pair. Both covered and uncovered final stages are compared for
each arm:

| Cohort | Arm | Tool | Stages | Joint / mate-concordant | Unique | Ambiguous | `placement_representations` |
|---|---|---|---|---|---:|---:|---:|
| real | R001 | Ivanka | covered, uncovered | .018 / .018 | .018 | 0 | 18 |
| synthetic | H001 | Ivanka | covered, uncovered | .748 / .748 | .748 | 0 | 748 |
| synthetic | H044 | Ivanka | covered | .983 / .983 | .983 | 0 | 983 |
| synthetic | H044 | Ivanka | uncovered | 1.0 / 1.0 | .982 | .018 | 1018 |
| synthetic | H012 | ray | covered | .783 / .783 | .06 | .723 | 1506 |
| synthetic | H012 | ray | uncovered | .798 / .798 | .063 | .735 | 1533 |

The H044 uncovered stage and both H012 stages carry non-zero ambiguous
placements, so the pilot does cover the retained ambiguity buckets, and
`placement_representations` reproduces `placements_1 + 2*placements_2 + ...`
exactly (H012 covered 60 + 2*723 = 1506; H012 uncovered 63 + 2*735 = 1533;
H044 uncovered 982 + 2*18 = 1018). Across all eight stage comparisons every
shared count and every value is exactly equal between the retained version 2
proof and the fresh version 3 proof; the only version 3 addition is
`placement_representations`, and no pair moved between buckets on these arms.
The documented mirrored-representation collapse is therefore exercised by the
deterministic fixtures, not by these four retained arms.

The production version 2 cache was read only; the fresh version 3 cache is
isolated. Both proofs are validated by their own proof family, and the
comparison (`benchmarks/assembler_bench/paired_consistency_pilot.py`, fixtures
`benchmarks/test_paired_consistency_pilot.py`) applies the same refinement
relation as the stage-policy readback: equal pair and distinct-molecule
denominators, equal placed and mate-concordant classes, version 3 unique no
lower and ambiguous no higher, and equal joint and mate-concordant fractions.
A stage absent from either cache is reported as incomplete with per-revision
presence flags, never as a numeric zero. The comparator emits aggregate counts
and values only, with no read, sequence, quality, path or individual
placement.

These are four retained arms on one host, not cohort behavior. The bottom-k
sample is deterministic but finite, so the equal values inherit its sampling
variance; equal v2/v3 values on these arms do not establish that the
refinement never moves a real value. No PX arm was measured, no full cohort was
rerun, and no gate, threshold, ranking, default, composite, MiCall artifact or
qualification policy changed.
