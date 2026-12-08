# Rigorous k-mer support diagnostics (experimental v2)

Status: experimental. This is not a qualification gate, composite score, or
replacement for the frozen v1 public k-mer metrics. It changes no published
value, MiCall artifact, benchmark schedule or P0/P1 policy.

The five reference-independent metrics requested for Ivanka's benchmark are
already implemented on main as the frozen v1 diagnostics: k-mer recall,
k-mer precision, read-supported continuity, paired-read consistency and the
seeded likelihood upper bound, plus the separate exact likelihood diagnostic.
This document specifies the next rigor increment for the two k-mer metrics.
It is implemented by `benchmarks/read_metrics_kmer_support.py` with fixtures in
`benchmarks/test_read_metrics_kmer_support.py`.

## Why a v2

The v1 evaluator is frozen by its scientific implementation digest. Its k-mer
scalars answer two questions:

* recall: which distinct reliable read k-mers appear in the assembly;
* precision: which distinct assembly k-mers appear in the reliable read set.

A single binary threshold hides three distinctions that the metric request
requires explicitly:

1. **Molecules versus read records.** V1 counts a word once per original
   pair, but two byte-identical pairs are still counted as two supporting
   pairs. Exact PCR/optical duplicates can therefore manufacture
   "reliability" without new molecular evidence.
2. **Absent versus low depth.** An assembly k-mer seen zero times and one seen
   once or twice are both simply "unsupported" in the v1 scalar.
3. **Ambiguous windows.** Windows containing `N`, or bases below the Phred
   threshold, are silently excluded from both sets.

V2 keeps the same frozen primitives, sample, `k`, quality threshold, adapter
policy and reliability threshold, and reports these distinctions separately.
It is an additive diagnostic; v1 remains the published comparison key.

## Definitions

Common input: one deterministic bottom-k sample of at most 1,000 original read
pairs, shared by every assembler of a case. Both mates are always kept
together. Exact terminal standard-adapter prefixes of at least 12 nt are
trimmed exactly as in v1.

Parameters (all explicit in the report's `config`):

* `k = 31` canonical, strand-aware k-mers. A word and its reverse complement
  are the same word.
* `min_q = 15`: every base of a window must have Phred quality at least 15.
* `min_pairs = 3`: the reliability threshold `T`, in distinct molecules.
* ACGT windows only. `N` and other ambiguity codes never enter a word set.

For an assembly word `a`, let `s(a)` be the number of distinct sampled
molecules containing `a` (in either mate, at most once per molecule).
For the read side, `R` is the set of observed canonical words and
`R_T = {w in R : s(w) >= T}` is the reliable set. `A` is the set of distinct
canonical ACGT k-mers in the candidate sequences, after collapsing exact
reverse-complement duplicate contigs.

| Value | Unit | Direction | Definition | Denominator |
|---|---|---|---|---|
| `molecule_kmer_recall` | fraction | higher | `|R_T ∩ A| / |R_T|` | distinct reliable read k-mers |
| `molecule_kmer_precision` | fraction | higher | `|R_T ∩ A| / |A|` | distinct assembly k-mers |
| `assembly_kmer_observed_fraction` | fraction | higher | `|{a in A : s(a) >= 1}| / |A|` | distinct assembly k-mers |
| `read_kmer_reliable_fraction` | fraction | higher | `|R_T| / |R|` | distinct observed read k-mers |

`assembly_kmer_observed_fraction` is the explicit absent-versus-low-depth
split together with the counts: `assembly_kmers_absent` have `s(a)=0`,
`assembly_kmers_low_depth` have `1 <= s(a) < T`, and `assembly_kmers_reliable`
have `s(a) >= T`. `read_kmer_reliable_fraction` separates low-depth read words
from reliable ones. These are set fractions, not fitted heuristics.

## Missing, empty and ambiguous cases

Missing is never zero:

* No sampled pairs: `status = no_reads`, every value is `null`, all
  read-derived counts are zero and the three assembly support strata are
  `null` (unavailable). `assembly_kmers` can still be nonzero because the
  assembly is independent of the reads; none of it may be read as evidence.
* Sampled pairs exist but yield no usable read k-mer (every window ambiguous,
  low quality or shorter than `k`): recall, precision, observed fraction and
  reliable fraction are all `null`. No usable read evidence is missing, not
  proof that assembly words are absent.
* Empty but valid assembly with reliable read words: recall is `0` (nothing
  was recovered), precision is `null` (empty denominator), observed fraction
  is `null`.
* Empty reliable read set with observed reads: recall and precision are
  `null`; reliable fraction is `0`; observed fraction can still be computed.
* Absent assembly artifact: the caller fails closed (`FileNotFoundError`
  from the bounded FASTA reader); it is not an empty assembly.
* Ambiguous assembly windows: excluded from `A`, counted in
  `assembly_ambiguous_windows`.
* Read windows containing `N` or a base below the Phred threshold: excluded
  from `R`, counted in `read_rejected_windows`. Other IUPAC ambiguity codes in
  reads are rejected as invalid input, exactly as by the frozen v1 parser.

## Provenance, versioning and configuration

The report schema and policy are both `read-metrics-kmer-support-v2`. Each
report contains the full frozen configuration, the exact counts above and
`qualification_claim: false`. It contains no read names, sequences, qualities,
paths or individual placements. `adapter_trimmed_mates` counts trimming
operations over every sampled pair before molecule collapsing; all other
read-side counts are per distinct molecule. The CLI emits only aggregate
values and the sampling method plus original pair count. Source binding for publication must
follow the existing v1 contract: original mate hashes, stage source hashes,
receipt/seal identity and evaluator implementation digest. A future public
integration must use a separate proof family, so retained v1 proofs stay
valid; it must not rewrite them.

## Bounded resources

The evaluator scans the shared pair sample once, keeps at most 1,000 pairs'
worth of opaque molecule digests and the bounded read-word counter, and never
materializes read sequences beyond the sample. It reuses the v1
`max_unique_windows` and `max_assembly_bases` budgets and refuses rather than
truncating.

## Limitations

* Only byte-identical trimmed pairs are collapsed. PCR duplicates that differ
  by sequencing error remain separate molecules; no error-corrected molecule
  inference is claimed.
* The support threshold is an absolute count, not coverage-calibrated. Low
  abundance, long inserts and unequal library depths need calibration.
* Read k-mers containing sequencing errors can reach reliability at high
  depth; this is a property of any threshold-based k-mer metric, not an exact
  likelihood.
* A low-depth correct region can appear unsupported. Precision measures read
  support, not base correctness.
* The bottom-k sample is deterministic but finite; differences between arms
  inherit sampling variance.
* This metric alone must never establish assembly correctness or qualification.

## Deterministic fixtures

The test suite covers perfect sequence, substitutions, deletion, false joins,
fragments, repeats, exact duplicates, two variants, low depth, reverse
complement, unmapped/foreign reads, ambiguous bases and quality, absent
artifacts versus empty assemblies versus no reads, and report tampering.

## Publication integration

The four values are published per covered and uncovered final stage as
`covered_*`/`uncovered_*` diagnostics under the existing
`Read agreement` and `Reconstruction quality` categories. They are additive:
the frozen v1 keys keep their old proofs and values.

A separate proof family, `ivanka.final-consensus-kmer-support-proof.v1` with
policy `read-metrics-kmer-support-v2`, is stored under the distinct
`kmer_support_evidence` case key. Each stage proof binds the existing v1
stage proof's source identity, stage output hashes, provenance, configuration
and shared bottom-k sample, plus the evaluator implementation digest. It never
rewrites or replaces a v1 proof. The private cache is append-only,
stage-addressed and owner-only. `kmer_support_worker` recomputes every group
twice before writing; `kmer_support.apply` validates the whole proposed
projection before mutating any row. Publication remains opt-in through
`current_publish --kmer-support-cache`. An absent proof adds no diagnostic
key, and a measured stage with an undefined value stays absent rather than
zero.

## Stage-policy snapshot extension

`benchmarks/read_metrics_stage_policy.py` exposes validated v2 support
values as an additive snapshot extension. The frozen v1 `SNAPSHOT_KEYS`,
publication proof schema and collector code identity are unchanged: v2 keys
live in `V2_SNAPSHOT_KEYS` and are only emitted when a caller asks for
`snapshot_values(..., include_v2=True)` (or calls `v2_snapshot_values`
directly). Names are the existing `covered_/uncovered_` catalogue and
website keys.

The v2 extension is a namespace of independent evidence families, never a
composite. `V2_FAMILIES` currently registers:

* `kmer` (`read-metrics-kmer-support-v2`): `molecule_kmer_recall` and
  `molecule_kmer_precision`, documented above.
* `continuity` (`read-metrics-continuity-support-v2`):
  `nonredundant_supported_nt`, `longest_supported_segment_nt`,
  `assembly_supported_fraction` and `read_word_covered_fraction`, documented
  in [the continuity specification](read-metrics-continuity-support.md).

Evidence is a v2 report or stage proof carrying `status`, `counts` and
`values` under a record's optional `v2` key. The historical single k-mer
report/proof keeps working unchanged; a mapping `{family: evidence}` adds
other families. Evidence is re-validated by its own family evaluator, so
count identities, the explicit reliability threshold from the report's own
`config`, and every value formula cannot drift from the evidence.
Proof-family provenance fields (schema name, binding digest, implementation
pins) are ignored here exactly as the v1 snapshot ignores collector
provenance; the owning proof family validates them. A present report must
share the v1 pair denominator, all families within a stage must share one
denominator, and all stages must share one denominator. An absent family
artifact (old snapshot, stage without that evidence, unavailable stage) maps
to `None`, never zero; a measured empty assembly with reliable read words
maps to `0` for recall and `None` for precision (empty assembly
denominator), preserving missing-vs-zero.

`describe_v2_snapshot_policy` describes the envelope schema
`read-metrics-v2-snapshot`, each family's own schema/policy/model, the
production configuration and per-metric unit, direction, denominator and
missingness. This is a diagnostic extension, not a gate or composite, and
`proof_snapshot_values` remains v1-only.

## Bounded pilot (2026-12-07)

No benchmark arm was executed or rerun. The pilot used retained outputs and
the common original paired reads already bound by existing v1 proofs, with
the frozen 1,000-pair bottom-k sample and default configuration:

* Synthetic H001, all 17 assemblers in the case, covered and uncovered:
  34 stage proofs. Most assemblies measured recall .9356; penguin .5464;
  ray .9322; SAVAGE .0910 covered / .1735 uncovered. Precision and observed
  fraction ranged .8102–.9994, and read reliable fraction was .6904.
* Physical R001, Ivanka and IVA, covered and uncovered: 4 stage proofs.
  Ivanka recall .2430, precision .9297 covered / .9289 uncovered, observed
  fraction .9540/.9540, read reliable fraction .0945. Covered assembly
  words split into 55 absent, 29 low depth and 1,111 reliable (uncovered:
  55/30/1,111). IVA covered precision .9569 with 21 low-depth words.
* The same 38 proofs were applied to an isolated copy of the existing
  preview snapshot. All eight public validation groups passed after
  rebinding the raw canonical view. Zero pre-existing scores, timings,
  failures or diagnostics changed; 38 arms gained the new keys only
  (304 entries across canonical and combined views).

Exact-duplicate read pairs were zero in these six arm samples, so molecule
collapsing did not change these pilot values; the visible increment is the
explicit strata and the separately validated proof family. These two cases
do not establish cohort behavior. No PX arm was measured, no full cohort was
rerun, and no qualification rule changed.
