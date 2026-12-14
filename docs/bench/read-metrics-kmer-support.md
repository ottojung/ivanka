# Rigorous k-mer support diagnostics (experimental)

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
reverse-complement duplicate contigs. `C` is the set of distinct non-empty
canonical contigs and `C_short = {c in C : len(c) < k}` the short subset;
short contigs yield no k-mer and no ambiguous window but are counted, so a
short-only assembly (`|A| = 0`, `|C_short| = |C| > 0`) differs from an empty
one (`|C| = 0`).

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
  proof that assembly words are absent. The v3 proof-level strata are likewise
  `null` (unavailable) in this case; retained v2 proofs report every assembly
  word as `absent` there and remain valid under the v2 schema.
* Empty but valid assembly with reliable read words: recall is `0` (nothing
  was recovered), precision is `null` (empty denominator), observed fraction
  is `null`. `assembly_contigs` and `assembly_short_contigs` are `0`.
* Short-only assembly (every contig shorter than `k`) with usable reads:
  recall is `0`, precision and observed fraction are `null` (empty `A`
  denominator), reliable fraction stays defined; `assembly_kmers` is `0`
  with `assembly_short_contigs = assembly_contigs > 0`, distinct from empty.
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

Current reports use schema and policy `read-metrics-kmer-support-v3` with
counts `pairs`, `distinct_molecules`, `duplicate_pairs`,
`adapter_trimmed_mates`, `observed_read_kmers`, `reliable_read_kmers`,
`assembly_kmers`, `shared_kmers`, `assembly_kmers_absent`,
`assembly_kmers_low_depth`, `assembly_kmers_reliable`,
`assembly_ambiguous_windows`, `read_rejected_windows`,
`assembly_contigs`, `assembly_short_contigs`. Retained v2 reports use schema
and policy `read-metrics-kmer-support-v2` without the two contig counts and
with all-absent strata when pairs exist but no read word is usable; they
remain valid and read identically at the value layer. Each report contains
the full frozen configuration, the exact counts above and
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
artifacts versus empty assemblies versus no reads, and report tampering. It
also cross-checks the molecule revision against the frozen v1 public k-mer
oracle on the same inputs: without exact duplicate pairs each compared shared
count and fraction must agree exactly, and duplicated observations may widen
the v1 reliable set but never the molecule one.

## Publication integration

The four values are published per covered and uncovered final stage as
`covered_*`/`uncovered_*` diagnostics under the existing
`Read agreement` and `Reconstruction quality` categories. They are additive:
the frozen v1 keys keep their old proofs and values.

A separate proof family, `ivanka.final-consensus-kmer-support-proof.v1` with
policy `read-metrics-kmer-support-v3` (retained v2 proofs with policy
`read-metrics-kmer-support-v2` stay valid), is stored under the distinct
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

`benchmarks/read_metrics_stage_policy.py` exposes the v2 k-mer support
values `molecule_kmer_recall`, `molecule_kmer_precision`, the assembly
observed fraction `assembly_kmer_observed_fraction` and the read reliable
fraction `read_kmer_reliable_fraction` as an additive
snapshot extension. The frozen v1 `SNAPSHOT_KEYS`, publication proof schema
and collector code identity are unchanged: v2 keys live in
`V2_SNAPSHOT_KEYS` and are only emitted when a caller asks for
`snapshot_values(..., include_v2=True)` (or calls `v2_snapshot_values`
directly). Names are the existing `covered_/uncovered_` catalogue and
website keys (`covered_molecule_kmer_recall`,
`covered_molecule_kmer_precision`,
`covered_assembly_kmer_observed_fraction`,
`covered_read_kmer_reliable_fraction`, and the uncovered counterparts).

Evidence is a v2 or v3 report or stage proof carrying `status`, `counts` and
`values` under a record's optional `v2` key. It is re-validated by the
evaluator under its own schema, so count identities, the explicit
reliability threshold from the report's own `config` (`k=31`, Q15,
`min_pairs=3` in production), and the fraction formula cannot drift from the
evidence. At this snapshot boundary a present sampling record must also
reproduce the pair denominator under the report's own `max_pairs`
(`pairs == min(max_pairs, original_pair_count)`, as the continuity and
paired-consistency validators already require of their evaluators), and
configuration values must have the canonical types, not merely compare
equal to them. The evaluator file is pinned by the proof family's
implementation digest: current v3 reports validate under the v3 schema and
retained v2 reports under the v2 schema, so retained proofs keep validating
and this stricter binding applies only to evidence entering
the snapshot surface. Proof-family provenance fields (schema name, binding digest,
implementation pins) are ignored here exactly as the v1 snapshot ignores
collector provenance; the owning proof family validates them. A present
report must share the v1 pair denominator, and all stages must share one
denominator. An absent v2 artifact (old snapshot, stage without v2
evidence, unavailable stage) maps to `None`, never zero; a measured empty
assembly with reliable read words maps to `0` for recall and `None` for
precision and the observed fraction (empty assembly denominator), while
the read reliable fraction stays defined because it is assembly-independent,
preserving missing-vs-zero. The observed fraction is also `None` when no
read k-mer was usable, unlike a measured `0` for a present but unobserved
assembly word set; the reliable fraction is likewise `None` with no usable
read k-mer, and `0` when observed read words exist but none reaches the
reliability threshold. All four units are fraction, direction higher.
Recall's denominator is distinct reliable read k-mers; precision's and the
observed fraction's denominator is distinct canonical ACGT assembly
k-mers, but the observed fraction needs only one observation (support at
least 1 distinct molecule), so it separates absent support from low-depth
support below the reliability threshold. The reliable fraction's
denominator is distinct observed read k-mers (`|R|`); it separates
low-depth read words from reliable ones (`|R_T| / |R|`) and needs no
assembly word, with minimum read support `min_pairs` distinct molecules
from the report's own `config` (exact duplicate pairs collapse to one). `describe_v2_snapshot_policy` records the
schema, policy, production configuration and missingness. This is a
diagnostic extension, not a gate or composite, and `proof_snapshot_values`
remains v1-only.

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

## Bounded version 3 pilot (2026-12-13)

No benchmark arm was executed or rerun. One bounded group, physical R001 with
Ivanka, covered and uncovered, was recomputed through the ordinary
`read_support_service` backfill path from the retained stage outputs and the
common original paired reads, with a fresh isolated cache and the production
configuration (`k=31`, Q15, at least 3 distinct molecules, 1,000-pair bottom-k
sample). The worker reads the group twice and writes a proof only when the two
independent readings agree.

Both stages used 1,000 sampled pairs (1,000 distinct molecules, no exact
duplicate pairs), 48,399 observed read k-mers, 4,572 reliable read k-mers and
169,629 rejected read windows. Covered: recall 0.24300087489063868, precision
0.9297071129707113, observed fraction 0.9539748953974896, reliable fraction
0.09446476166862952, with 1,195 assembly k-mers (55 absent, 29 low depth,
1,111 reliable), 50 ambiguous assembly windows and one contig. Uncovered:
recall and reliable fraction unchanged, precision 0.9289297658862876, observed
fraction 0.9540133779264214, with 1,196 assembly k-mers (55 absent, 30 low
depth, 1,111 reliable), no ambiguous assembly window and one contig.

All eight values and all 26 shared counts (34 fields) equal the retained
signed version 2 evidence in snapshot `e4d1ee5b`; the version 3 proofs add
only `assembly_contigs = 1` and `assembly_short_contigs = 0` per stage.
This reproduces the 2026-12-07 pilot's Ivanka values with the current
evaluator and shows the additive revision moved no published value on this
arm. It is one arm on one host, not cohort behavior, and establishes no
qualification.
