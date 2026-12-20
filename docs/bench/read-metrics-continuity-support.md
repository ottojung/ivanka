# Rigorous read-supported continuity diagnostics (experimental v3, retained v2)

Status: experimental. This is not a qualification gate, composite score, or
replacement for the frozen v1 public continuity metric. It changes no
published value, MiCall artifact, benchmark schedule or P0/P1 policy.

The five reference-independent metrics requested for Ivanka's benchmark are
already implemented on main as the frozen v1 diagnostics: k-mer recall,
k-mer precision, read-supported continuity, paired-read consistency and the
seeded likelihood upper bound, plus the separate exact likelihood diagnostic.
This document specifies the next rigor increment for read-supported
continuity. It is implemented by `benchmarks/read_metrics_continuity.py` with
fixtures in `benchmarks/test_read_metrics_continuity.py`. The current schema
is version 3; version 2 reports remain retained science under their own
schema and policy.

## Why a v2

The v1 evaluator is frozen by its scientific implementation digest. It assigns
every reliable read k-mer the longest duplicate-free supported window covering
it and averages those lengths over reliable read words. That scalar rewards
local continuity, but it also:

1. **Sums overlapping windows.** One long assembly stretch is credited once
   per read word it contains, so a segment's weight depends on how many read
   words happen to fall in it.
2. **Cannot separate break reasons.** An unreliable k-mer, an unsupported
   junction and a repeated word all end a window, but they mean different
   things: low depth, a false join, or a repeat.
3. **Has no nonredundant total.** Identical segments from duplicate contigs and
   shared backbone between two variants are not accounted for separately.

V2 keeps the same frozen primitives, sample, `k`, quality threshold, adapter
policy and reliability threshold, and reports these distinctions explicitly.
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

Read support counts **distinct original molecules**, not read records: exact
duplicate trimmed pairs (both mates, qualities included) contribute once. A
k-mer is reliable when at least `T` molecules contain it; a link is the
corresponding `(k+1)`-mer and is reliable under the same rule.

For each distinct canonical assembly sequence (exact reverse-complement
duplicates collapsed), a **supported run** is a maximal stretch of
consecutive k-mer windows such that:

* every k-mer is reliable;
* every junction `(k+1)`-mer is a reliable link;
* no canonical k-mer repeats inside the run (a repeat ends it rather than
  padding its length).

Runs end at an unreliable k-mer, an ambiguous window, an unsupported junction
between two reliable k-mers, or a repeated word; the last two are counted
separately.

Runs are then deduplicated by canonical sequence and credited **longest
first**. A run is credited when it contains at least one k-mer not already
credited by a longer run. Its novel k-mers are the uncredited ones, grouped
into contiguous blocks. This means:

* an exact duplicate or contained segment adds nothing;
* two variants sharing a backbone are each credited, but only the
  variant-specific k-mers are added for the second one;
* the primary total never counts the same k-mer twice.

| Value | Unit | Direction | Definition | Denominator |
|---|---|---|---|---|
| `nonredundant_supported_nt` | nt | higher | union of assembly bases covered by credited novel k-mers, merged across adjacent or overlapping blocks | none (total) |
| `longest_supported_segment_nt` | nt | higher | longest supported run span | none (maximum) |
| `assembly_supported_fraction` | fraction | higher | distinct assembly k-mers in any supported run / distinct assembly k-mers | distinct assembly k-mers |
| `read_word_covered_fraction` | fraction | higher | reliable read k-mers in any supported run / reliable read k-mers | distinct reliable read k-mers |
| `junction_supported_fraction` | fraction | higher | distinct reliable-link junctions / distinct junctions between two reliable assembly k-mers, each junction identified by its canonical spanning `(k+1)`-mer | distinct observed junctions |

The first two fractions are set intersections over k-mers. They answer "how
much sequence sits in supported runs", not "is the reconstruction joined by
supported links": every reliable assembly k-mer lies in some supported run,
even a single-k-mer one, and an unsupported join splits the longest run
without lowering either fraction. `junction_supported_fraction` supplies the
junction measure. A junction is observed when two consecutive assembly
k-mer windows are both reliable; it is supported when its spanning
`(k+1)`-mer is also a reliable link. A repeated junction is one canonical
identity, ambiguous windows create no junction, and a false join between two
reliable blocks is an observed junction; it is unsupported unless the
identical canonical junction also occurs as a genuine reliable link elsewhere
(a repeat or duplicate locus), because the fraction counts identities, not
occurrences. Local links do not establish long-range phase, so the fraction
measures local junction support, not haplotype continuity.

The total is a base union per distinct assembly sequence, not a sum of
segment spans: two runs of the same sequence that meet at an unsupported join
share `k-1` bases, and those bases are counted once. Different sequences are
never merged, so a genuine variant is still credited for its distinguishing
k-mers exactly as before.

The counts additionally expose `runs`, `distinct_segments`,
`credited_segments`, `variant_segments` (credited segments that partially
overlapped an earlier one), `credited_novel_kmers`, `credited_novel_blocks`,
`credited_supported_bases` (the merged union),
`supported_assembly_kmers`, `covered_reliable_read_kmers`,
`longest_supported_segment_nt`, `unsupported_joins`, `repeat_breaks`,
`observed_junctions` and `supported_junctions`.
`longest_supported_segment_nt` is deliberately reported together with the
total and the coverage fractions, never as the only number.

## Missing, empty and ambiguous cases

Missing is never zero:

* No sampled pairs: `status = no_reads`, every value is `null`, the read-side
  counts are zero (assembly-side counts may still be nonzero).
* Sampled pairs but no usable read k-mer (every window ambiguous, low quality
  or shorter than `k`): `status = no_usable_reads` and every value is `null`.
  No usable read evidence is missing, not proof that the assembly is
  unsupported.
* Usable read words but none reaching `T`: the supported totals are `0` by
  definition of the threshold, `assembly_supported_fraction` is `0` for a
  nonempty assembly, and `read_word_covered_fraction` is `null` (there is no
  reliable denominator). Low depth is not silently reported as missing.
* Empty but valid assembly with usable reads: totals are `0`,
  `assembly_supported_fraction` is `null` (empty denominator) and
  `read_word_covered_fraction` is `0` when reliable words exist.
* No observed junction between two reliable assembly k-mers (empty assembly,
  no reliable k-mer, or no adjacency): `junction_supported_fraction` is
  `null` and `observed_junctions` is `0`. A measured `0` requires at least
  one observed junction and none supported, so low depth is not confused
  with a measured zero. For a nonempty assembly with usable reads but no
  reliable k-mer, the assembly fraction is a measured `0` while the junction
  fraction is missing: the junction denominator itself does not exist.
* Retained version 2 evidence has no junction value; the snapshot maps it to
  `null`, never zero.
* Absent assembly artifact: the caller fails closed (`FileNotFoundError` from
  the bounded FASTA reader); it is not an empty assembly.
* Ambiguous assembly windows: excluded from the k-mer walk and counted in
  `assembly_ambiguous_windows`; they are not part of the distinct assembly
  k-mer denominator.
* Read k-mer windows containing `N` or a base below the Phred threshold:
  excluded, counted in `read_rejected_windows` (links are not counted there). Other IUPAC ambiguity codes in reads are
  rejected as invalid input, exactly as by the frozen v1 parser.

## Provenance, versioning and configuration

The report schema and policy are both `read-metrics-continuity-support-v3`.
Retained version 2 reports keep `read-metrics-continuity-support-v2`; the
validator accepts each version only with its own exact count and value sets,
so a relabelled or hybrid report fails closed.
Each report contains the full frozen configuration, the exact counts above
and `qualification_claim: false`. It contains no read names, sequences,
qualities, paths, segments or individual placements. `adapter_trimmed_mates`
counts trimming operations over every sampled pair before molecule
collapsing; all other read-side counts are per distinct molecule. The CLI
emits only aggregate values and the sampling method plus original pair count.
Source binding for publication follows the existing v1 contract: original
mate hashes, stage source hashes, receipt/seal identity and evaluator
implementation digest. A separate proof family keeps retained v1 proofs
valid and never rewrites them.

## Bounded resources

The evaluator scans the shared pair sample once, keeps at most 1,000 pairs'
worth of opaque molecule digests plus the bounded k-mer and link counters, and
stores one record per distinct supported run (bounded by the assembly k-mer
count). It reuses the v1 `max_unique_windows` and `max_assembly_bases` budgets
and refuses rather than truncating.

## Limitations

* Read-only links are local. They do not establish long-range phase across
  repeats, variants or low-depth gaps, and nothing here claims a haplotype.
  A recombinant joining variant sites further apart than a read link still
  forms one uninterrupted supported segment (pinned by a deterministic
  fixture); locality limits the claim to the segment span, not its phase.
* Every reliable assembly k-mer lies in some supported segment, even a
  single-k-mer one, so the two intersection fractions measure reliable-k-mer
  support, not junction continuity: an unsupported join breaks the longest
  segment without lowering either fraction. `junction_supported_fraction`
  carries the junction measure instead, as a distinct additive value; the
  intersection fractions keep their exact version 2 meaning.
* The junction fraction is local and set-valued. It counts distinct canonical
  junctions, so a repeat or a duplicated contig cannot inflate it, and it
  excludes junctions whose flank is unreliable or ambiguous. It cannot say
  which of two possible continuations is the true one, and a single reliable
  k-mer with no neighbour leaves it unavailable rather than 1.
* Bases are merged only within each distinct sequence, so overlapping
  fragments can credit homologous flanking bases twice and the total can
  exceed the underlying sequence length (pinned by a deterministic
  fixture).
* Only byte-identical trimmed pairs are collapsed. PCR duplicates that differ
  by sequencing error remain separate molecules; no error-corrected molecule
  inference is claimed.
* The support threshold is an absolute count, not coverage-calibrated. A
  low-depth correct region can appear unsupported.
* A variant is distinguished only by k-mers that differ; a variant closer
  than `k` bases to an already credited segment shares that much backbone.
* The greedy longest-first credit is deterministic but order-dependent by
  design: ties break on canonical sequence, and a shorter variant is always
  the one that gets partial credit.
* The bottom-k sample is deterministic but finite; differences between arms
  inherit sampling variance.
* This metric alone must never establish assembly correctness or
  qualification.

## Deterministic fixtures

The test suite covers perfect sequence, substitution, deletion, a false join
of two reliable k-mers with an unsupported junction (the junction fraction is
a measured zero while the intersection fraction is one), fragments, repeats
(a repeated junction counts once), exact duplicates and reverse complements,
two variants, a recombinant of distant variants (full local credit; phasing
limitation), overlapping fragments (homologous flanks credited twice), low
depth, unmapped reads, ambiguous assembly and read windows (no junction is
created across them), absent artifacts versus empty assemblies versus no
reads, retained version 2 acceptance with hybrid rejection, and report
tampering.

## Publication integration

The five values are published per covered and uncovered final stage as
`covered_*`/`uncovered_*` diagnostics in the `Reconstruction quality`
category. They are additive: the frozen v1 keys keep their old proofs and
values.

A separate proof family,
`ivanka.final-consensus-continuity-support-proof.v1` with policy
`read-metrics-continuity-support-v3`, is stored under the distinct
`continuity_support_evidence` case key. Retained version 2 proofs keep their
version 2 policy and implementation pin and stay valid; the validator never
relabels one version as the other. Each stage proof binds the existing v1
stage proof's source identity, stage output hashes, provenance, configuration
and shared bottom-k sample, plus the evaluator implementation digest. It never
rewrites or replaces a v1 proof. The private cache is append-only,
stage-addressed and owner-only. `continuity_support_worker` recomputes every
group twice before writing; `continuity_support.apply` validates the whole
proposed projection before mutating any row. Publication remains opt-in
through `current_publish --continuity-support-cache`. An absent proof adds no
diagnostic key, and a measured stage with an undefined value stays absent
rather than zero.

## Stage-policy snapshot extension

`benchmarks/read_metrics_stage_policy.py` exposes the five continuity
values as an additive snapshot extension, one metric increment after the
v2 k-mer recall/precision wiring. The frozen v1 `SNAPSHOT_KEYS`, the v2
k-mer `V2_SNAPSHOT_KEYS` and mapping, the publication proof schema and the
collector code identity are unchanged: continuity keys live in
`V2_CONTINUITY_SNAPSHOT_KEYS` and are only emitted when a caller asks for
`snapshot_values(..., include_v2_continuity=True)` (or calls
`v2_continuity_snapshot_values` directly). Names are the existing
`covered_/uncovered_` catalogue and website keys
(`covered_nonredundant_supported_nt`,
`covered_longest_supported_segment_nt`,
`covered_assembly_supported_fraction`,
`covered_read_word_covered_fraction`,
`covered_junction_supported_fraction`, and the uncovered counterparts).

Evidence is a version 2 or version 3 continuity report or stage proof
carrying `status`, `counts` and `values` under a record's optional
`v2_continuity` key. It is re-validated by the evaluator under the
evidence's own schema and policy, so count identities (including the
credited-base union bounds), the explicit reliability threshold from the
report's own `config`, and the value formulas cannot drift from the
evidence. Proof-family provenance fields (schema name, binding digest,
implementation pins) are ignored here exactly as the v1 snapshot ignores
collector provenance; the owning proof family validates them. A claimed
qualification is rejected. A present report must share the v1 pair
denominator, and all stages must share one denominator. An absent artifact
(old snapshot, stage without continuity evidence, unavailable stage) maps
to `None`, never zero; a measured empty assembly maps to `0` for the two
lengths, `None` for the assembly and junction fractions (empty denominators)
and `0.0` for read-word coverage when reliable words exist, preserving
missing-vs-zero. Retained version 2 evidence has no junction value and maps
that key to `None`, never zero. Units are nt (higher) for the two lengths
and fraction (higher) for the three coverage values. The junction counts
also ride the separate break-count diagnostic surface
(`observed_junctions`/`supported_junctions` as informational integer
counts on `support_count_snapshot_values` and its native counterpart);
present v3 evidence keeps its measured integers there (a measured zero
supported count when a junction is observed and none is supported), while
an absent artifact, an unavailable stage, or retained version 2 evidence
maps them to `None`, never zero.
`describe_v2_continuity_policy` records the schema, policy, production
configuration, missingness and the read-only phasing limitation. This is a
diagnostic extension, not a gate or composite, and `proof_snapshot_values`
remains v1-only.

No benchmark arm was executed or rerun for this wiring: validation is the
deterministic synthetic fixture suite in
`benchmarks/test_read_metrics_stage_v2_continuity_wiring.py` (perfect,
substitution, deletion, false join, fragments, repeats, exact duplicates,
two variants with single- and both-haplotype reads, sparse low depth,
reverse complement, foreign/unmapped reads, ambiguous and unusable inputs,
absent artifacts versus empty assemblies versus no reads, proof payloads
and report tampering). A bounded pilot on retained outputs is recorded in
the next section; these fixtures alone do not establish cohort behavior. No
PX arm was measured, no full cohort was rerun, and no qualification rule
changed.

## Bounded pilot (2026-12-12)

No benchmark arm was executed or rerun. The pilot reused retained covered and
uncovered stage outputs and the common original paired reads already bound by
the existing v1 stage proofs, with the frozen 1,000-pair bottom-k sample and
the production configuration (`k=31`, Q15, at least 3 distinct molecules),
through the ordinary `read_support_service` backfill path. Every group is
recomputed twice and the two independent readings must agree before a proof
is written.

* Physical R001, Ivanka, covered and uncovered: two version 3 stage proofs,
  each from 1,000 sampled original pairs (1,000 distinct molecules, no exact
  duplicate pairs). Covered: `nonredundant_supported_nt` 1141,
  `longest_supported_segment_nt` 1141, `assembly_supported_fraction`
  0.9297071129707113, `read_word_covered_fraction` 0.24300087489063868,
  `junction_supported_fraction` 1.0 with 1,110 observed junctions, all
  supported. Uncovered differs only in the assembly denominator (1,196
  assembly k-mers): `assembly_supported_fraction` 0.9289297658862876, the
  other values identical. Both stages have one run, one credited segment,
  zero unsupported joins, zero repeat breaks and zero variant segments.
* Synthetic H001, Ivanka, covered and uncovered: two version 3 stage proofs,
  again 1,000 pairs and 1,000 distinct molecules. Covered:
  `nonredundant_supported_nt` 8994, `longest_supported_segment_nt` 8876,
  `assembly_supported_fraction` 0.9994422132976349,
  `read_word_covered_fraction` 0.9355680868838764,
  `junction_supported_fraction` 1.0 with 8,957 observed junctions, all
  supported. Uncovered: 8,965 assembly k-mers,
  `assembly_supported_fraction` 0.9993307306190742, the other values
  identical; three distinct runs but two credited segments (one segment
  contributed no novel k-mer).
* Physical R001, skesa, covered and uncovered: the measured-zero boundary.
  Covered has an empty assembly (zero assembly k-mers), so
  `assembly_supported_fraction` and `junction_supported_fraction` are
  unavailable (`null`) while `nonredundant_supported_nt` and
  `longest_supported_segment_nt` are measured `0` and
  `read_word_covered_fraction` is a measured `0.0` (reliable read words
  exist, none covered). Uncovered has 31,242 distinct assembly k-mers, none
  in a supported run: `assembly_supported_fraction` is a measured `0.0`,
  the two lengths are `0`, and the junction fraction is unavailable because
  no junction between two consecutive reliable assembly k-mers is observed.
  Missing is never reported as zero.
* Exact equality with retained signed evidence, re-verified 2026-12-20: for
  all three arms and both stages (12 arm/family/stage comparisons), every
  version 2 value and count in each freshly recomputed k-mer and continuity
  proof equals the retained signed version 2 proof, with no differing key.
  The version 3 continuity proof adds exactly
  `junction_supported_fraction` and the `observed_junctions` and
  `supported_junctions` counts; the version 3 k-mer proof adds exactly
  `assembly_contigs` and `assembly_short_contigs`. The retained version 2
  proofs stay valid under their own schema and are never relabelled.

## Equality re-verification (2026-12-20)

The rolling `benchmark-data` branch is force-rewritten on every publication,
so the pilot's original snapshot commit is no longer reachable. The 12
claimed slots were therefore re-measured against the signed snapshot tip
`ca7eeb0c` (current at the time) on marceline-dev, through the ordinary
`read_support_service` backfill path with a fresh isolated cache, the
retained stage outputs and the common original paired reads. Each group is
read twice and a proof is written only when the two independent readings
agree.

The re-verification covers exactly the 12 claimed arm/family/stage slots:
R001 Ivanka, H001 Ivanka and R001 skesa, each covered and uncovered, each in
both the k-mer and continuity families. Every version 2 value and every
version 2 count equals the retained signed version 2 proof, with no
differing key (12 EQUAL, 0 mismatches). The same bounded R001 group also
reproduced the other five R001 tools in both families and stages: 28 R001
tool/family/stage slots in all, 20 beyond the claimed ones, all equal. The
version 3 key additions are checked as exact set differences, not inferred
from containment, on every comparison.

These are three retained arms, not cohort behavior. The junction fraction is
1.0 on the two Ivanka arms and unavailable on the empty/fragmented skesa
assembly, so this pilot does not exercise an unsupported real junction; the
deterministic fixtures do. No PX arm was measured, no full cohort was rerun,
and no qualification rule changed.
