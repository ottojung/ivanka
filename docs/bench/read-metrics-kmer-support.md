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

* No sampled pairs: `status = no_reads`, every value is `null`. Counts remain
  exact zeros and must not be read as evidence.
* Empty but valid assembly with reliable read words: recall is `0` (nothing
  was recovered), precision is `null` (empty denominator), observed fraction
  is `null`.
* Empty reliable read set with observed reads: recall and precision are
  `null`; reliable fraction is `0`; observed fraction can still be computed.
* Absent assembly artifact: the caller fails closed (`FileNotFoundError`
  from the bounded FASTA reader); it is not an empty assembly.
* Ambiguous assembly windows: excluded from `A`, counted in
  `assembly_ambiguous_windows`.
* Ambiguous or low-quality read windows: excluded from `R`, counted in
  `read_rejected_windows`.

## Provenance, versioning and configuration

The report schema and policy are both `read-metrics-kmer-support-v2`. Each
report contains the full frozen configuration, the exact counts above and
`qualification_claim: false`. It contains no read names, sequences, qualities,
paths or individual placements. The CLI emits only aggregate values and the
sampling method plus original pair count. Source binding for publication must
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
