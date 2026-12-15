# Per-family rigor audit of the five reference-independent metrics (2026-12-09)

Audit of the merged implementations at `origin/main`
`1d83e00c58dd96a467633d50ca10753b16b69fe8` (which contains the
abundance-uniform catalogue merge `75751081`) against the Founder
requirement text for issue `fwOGmtCnyGH5eq56euwkFx-posture`.
Evaluator mathematics and proof provenance were found fail-closed and
sound in every family; the material gaps were public wording
(website/catalogue precision), missing deterministic fixtures for
named Founder cases, and policy-level questions recorded below
without changing any qualification policy, threshold, stage, or
metric definition. Synthetic fixtures only; no cohort run.

## Fixes in this change (wording + fixtures, no science change)

| Family | Fixed |
|---|---|
| Abundance likelihood | Catalogue/website now state the uniform feasible-fragment model (either orientation, insert 100–800 nt, every start), Q2–Q60 clamp, observed-`N` marginalisation, adapter trimming, the 1e-6-nats **total** (not per-pair) fit tolerance, five-fold cross-fitting, and the distinct matrix-size refusal. Fixtures: deletion, inserted false join, fragmented-vs-whole, RC-only for fitted/uniform/cross-fitted; extra contig ignored by fit but diluting uniform (pinned); strict two-variant improvement. |
| K-mer recall / precision | Observed-fraction denominator now names the no-usable-read-k-mer unavailable case; precision states ambiguous assembly windows leave its denominator (counted in the proof). Fixture: close one-substitution haplotypes sharing backbone k-mers. Count-layer strata limitation documented (below). |
| Read-supported continuity | Catalogue/website now define reliable (Q15, ≥3 distinct molecules), state the fractions measure reliable-k-mer support (a single reliable k-mer is a segment), the per-sequence merging caveat (overlapping fragments can credit homologous flanks twice), the low-depth 0-vs-unavailable asymmetry, and the read-only phasing limitation. Fixtures: recombinant of distant variants forms a full supported segment; overlapping fragments total exceeds the sequence length. |
| Paired-read consistency | Catalogue/website now name the 100–800 nt fixed insert bounds plus the longer-mate rule, define distinct molecules (byte-identical trimmed sequence+qualities counted once), correct the saturation wording (exact through eight placements), and state mate-concordance also counts same-strand/outward co-locations. Fixtures: false join placing a spanning pair uniquely while correct contigs place one mate, two variants and dropped variant, assembly deletion, single-molecule measured fractions. |
| Exact likelihood (website only) | Website technical text now names fragment lengths 100–800 nt, Q2–Q60 clamp, and observed-`N` marginalisation; plain text names the ≤1,000-pair common sample. The Python catalogue wording for this family is unchanged here (see policy notes). |
| Catalogue transition | Prior wording for the four catalogue-edited families is pinned verbatim (`legacy_description`) and admitted by `site_validation` in every published key vintage, full or subset; mixed prior/current wording and never-published key mixes are rejected (new transition test). |

## Policy questions recorded (not changed here)

1. **Native-stage publication (all families).** Only covered/uncovered
   final MiCall stages are published; native contigs exist only in
   unauthenticated diagnostics. Publishing a native stage needs a new
   proof binding/metric identity — a policy decision.
2. **Continuity fractions are intersections, not junction measures.**
   Redefining them (e.g. requiring link-supported interior words or a
   minimum segment length) changes metric identity and the
   qualification binding in `docs/benchmark-specification.md`. Addressed
   additively on 2026-12-10 by a version 3 junction-supported fraction
   (see the follow-up section); the published identity is unchanged.
3. **Nonredundant nt double-counts homologous flanks across distinct
   contigs.** A reference-blind homology-aware total is a new metric
   definition, not a wording fix.
4. **Break-reason and support-count diagnostics are computed but not
   published** (continuity `unsupported_joins`/`repeat_breaks`/
   `variant_segments`; paired reason counts and distinct-molecule
   denominator; k-mer strata incl. ambiguous-window counts). Widening
   the public surface is additive but is a catalogue/schema decision.
5. **Minimum support.** K-mer/continuity reliability is ≥3 distinct
   molecules (Q15). Abundance publishes fitted/uniform from one pair
   and cross-fitted from two; paired consistency has no minimum at
   all. Any threshold change is a policy decision.
6. **Fitted abundance ranking.** The fitted (and largely cross-fitted)
   value does not penalise extraneous contigs and is a preferred
   competitive key on the website; demotion or a complexity penalty
   is a policy/science decision. The uniform value is the
   penalising variant.
7. **K-mer count-layer strata.** With pairs present but no usable read
   k-mer, values are correctly unavailable while proof strata counts
   still report all assembly words as absent; short contigs (<k) are
   invisible in counts. Fixing requires a versioned evaluator
   revision (the evaluator is implementation-hash pinned).
8. **Duplicate-molecule identity** is byte-identical trimmed
   sequence+qualities in k-mer, continuity, and paired families;
   error-differing PCR duplicates count separately (disclosed).
9. **Snapshot-layer provenance** for v2 families is shape-checked in
   `read_metrics_stage_policy` while publication proofs pin config
   values; hardening the snapshot boundary (and per-arm
   sampled/original pair counts + sampling uncertainty on the
   website) is recorded, not changed here.
10. **Qualification tension.** `benchmarks/qualifications.py` places
    Likelihood/Continuity/KmerPrecision/KmerRecall inside the QMET
    composite/gate algebra, while the Founder text for these metrics
    says diagnostic targets, not gates or a composite, and the
    benchmark specification binds Likelihood to the exact
    fixed-prior value. This audit records the tension only; no
    qualification change is proposed or made here.
11. **Exact-likelihood Python catalogue wording** (insert bounds,
    Q clamp, `N` handling, sampled-pair counts) trailed the
    website text fixed here; the 2026-12-10 follow-up aligns the
    catalogue and admits the exact prior wording revisions with the
    same retained-snapshot vintage care described above (see the
    follow-up section). `read_kmer_reliable_fraction` is
    assembly-independent yet competitively ranked; demotion is a
    website policy choice.

## Fixture coverage after this change

All twelve Founder cases (perfect, substitutions, deletion, false
joins, fragments, repeats, duplicates, two variants, low depth,
reverse complement, unmapped reads, absent artifacts) are pinned by
deterministic fixtures for k-mer recall/precision, continuity
(including recombinant and overlapping-fragment limitations),
paired consistency (including false-join and two-variant cases),
and abundance/exact likelihood (including deletion, false join,
fragmentation, repeats, RC-only, and two variants).

## Follow-up: exact-likelihood catalogue alignment (2026-12-10)

The Python catalogue text for `exact_mean_pair_nll` now names the same
fixed model constants as the website technical text (Phred qualities
clamped to Q2–Q60, observed `N` bases marginalised out, fragment
lengths 100–800 nt) while keeping the ≤1,000-pair common deterministic
sample and the full-marginal denominator. The model, evaluator and
values are unchanged; this is wording only. `site_validation` admits
each exact published wording revision — the first signed text, the
adapter-prefix revision and the current text — in uniform per-family
vintages, never a mixture, and rejects combinations that were never
signed. The remaining policy item in note 11 (competitive ranking of
the assembly-independent reliable k-mer fraction) is unchanged.

## Follow-up: longer-mate lower bound and literal wording pins (2026-12-10)

The exact and abundance likelihood catalogue/website texts now name the
fragment range actually enforced by both evaluators: from
`max(insert_min, the longer trimmed mate)` through `insert_max`, never
beyond the contig. They also name the existing uniform emission for
ambiguous consensus bases. This closes the first review follow-up from
the exact-likelihood catalogue alignment; no model, evaluator or value
changed. The retained exact-likelihood and abundance wording revisions
are pinned by literal strings in
`benchmarks/test_exact_likelihood_catalogue_transition.py` rather than
re-derived from the functions under test, closing the second follow-up.
`site_validation` admits only the actually published combinations of key
vintage and wording revision; mixing one family's current text with
another's retained text is rejected.

## Follow-up: junction-supported continuity fraction (2026-12-10)

The continuity evaluator is now version 3
(`read-metrics-continuity-support-v3`). It adds one value,
`junction_supported_fraction`, and two counts, `observed_junctions` and
`supported_junctions`: distinct canonical spanning `(k+1)`-mers that lie
between two consecutive reliable assembly k-mers, and how many of those are
themselves reliable read links. A junction is one canonical identity, so a
repeat or duplicated contig cannot inflate it; ambiguous windows create no
junction; a false join between two reliable blocks is observed and
unsupported unless the identical junction also occurs as a genuine link
elsewhere, which the intersection fractions cannot express. The value is
unavailable when no junction is observed; a measured `0` requires an
observed junction and none supported. Retained version 2 reports and proofs
validate under their own schema and policy, and the snapshot maps the new
key to `None` for them, never zero.

The two intersection fractions keep their exact version 2 meaning, and the
qualification binding (`longest_supported_segment_nt` in
`docs/benchmark-specification.md`) is unchanged, so this is an additive
diagnostic rather than a redefinition of a published metric. No gate,
threshold, composite, MiCall, stage, lease, grant or cohort changed;
synthetic fixtures only, no cohort rerun.

## Follow-up: abundance fit-complexity readback (2026-12-10)

The first recorded policy item, fitted abundance ranking/penalty, now has a
non-policy evidence increment. `abundance_fitted_support_size` (components
with weight above the evaluator's `1e-8` cutoff) and
`abundance_fitted_effective_components` (`exp(weight entropy)`) are read
from one validated abundance evaluator report and mapped through
`read_metrics_stage_policy.abundance_complexity_values`; the opt-in
`snapshot_values(..., include_abundance_complexity=True)` display path
consumes that mapping and cross-checks its pair denominator against the v1
final stages. They carry no
signed provenance because the abundance proof family does not bind them;
missing (no pairs, uncertified fit, absent artifact) stays distinct from a
measured zero (no viable component). No penalty was chosen, no ranking key
was demoted, and no threshold changed. The ranking/penalty decision remains
a Founder policy choice; see
[the complexity diagnostic contract](read-metrics-abundance-complexity.md).

## Follow-up: paired-consistency physical-placement revision (2026-12-11)

The paired-consistency multiplicity now has an explicit version 3 revision
(`read-metrics-paired-consistency-v3`) in
`benchmarks/read_metrics_paired_consistency_v3.py`. Version 2 counts
left-forward placements over both strand representations and therefore can
count one physical fragment twice when both representations match (for
example `ACGT`/`ACGT` on `TTACGTGG` with a 4 nt insert reports two placements
for one locus). Version 3 identifies a physical placement by the canonical
assembly sequence and the fragment interval expressed on the canonical strand
(kept on the canonical view, mirrored on the reverse view), so a mirrored
representation counts once while a genuine repeat at two loci stays
ambiguous, including when the two loci are mirror images of each other. The
joint-placement and mate-concordant fractions, the pair
denominator and every reason class are unchanged; only the unique/ambiguous
fractions and multiplicity buckets of affected pairs move, always from
ambiguous toward unique. Version 3 adds the `placement_representations`
count so a relabelled version 2 report fails closed.

The version 2 evaluator file is untouched and its recorded implementation
digest still matches, so retained version 2 reports and proofs stay
byte-identical. The stage-policy snapshot and native diagnostic readback
expose version 3 behind an explicit, default-off flag with a v2/v3
refinement cross-check. An additive version 3 proof family
(`ivanka.final-consensus-paired-consistency-v3-proof.v1` and its indexed
variant) pins the version 3 evaluator, and
`benchmarks/read_metrics_paired_index_v3.py` computes the version 3
physical-placement arithmetic under the frozen index budgets; the version 2
schemas, science maps and index are unchanged. The worker and its cache now
accept an explicit version 3 revision: the evaluator, indexed fallback, proof
schema and cache validation are all version 3 together, while version 2
stays the default and the publication projection remains version 2. Cached
version 3 proofs read back through `paired_consistency.v3_stages` into the
existing `v3_` snapshot slot, with missing distinct from a no-read and from a
measured zero. No gate, threshold, composite, MiCall, stage, lease, grant or
cohort changed; synthetic fixtures only, no cohort rerun.

## Follow-up: paired-consistency v3 publication projection and catalogue (2026-12-11)

The publication projection now follows the cache's explicit revision. A
version 2 cache keeps projecting version 2 proofs under
`paired_consistency_evidence` byte-identically; a version 3 cache projects
version 3 proofs under the separate `paired_consistency_v3_evidence` slot
with `{stage}_v3_<key>` diagnostics, including the informational
`v3_placement_representations` count. The two slots may coexist on one row,
and a stage present in both must satisfy the refinement relation (equal
denominators, placed/mate classes and joint/mate fractions; version 3 unique
no smaller, ambiguous no larger). The publisher accepts the version 3 cache
explicitly and protects previously verified version 3 evidence from change
or disappearance. The public catalogue and website carry the ten version 3
keys with self-contained descriptions, units and directions; snapshots
signed before them validate as the pre-v3 vintage, and the strict all-real-r
gate, every threshold, ranking and qualification policy are unchanged. The
recorded Founder-policy items (minimum support, QMET-vs-diagnostic,
reliable-fraction ranking, duplicate-molecule identity, native-stage
publication binding, abundance penalty, sampling uncertainty) remain open
and untouched; synthetic fixtures only, no cohort rerun.

## Follow-up: continuity junction counts on the support-count surface (2026-12-11)

The continuity v3 junction counts (`observed_junctions` and
`supported_junctions`, the denominator and numerator of
`junction_supported_fraction`) were computed and proof-bound but not
published on the break/support-count diagnostic surface, which predated
the v3 junction fraction. They are now additive informational integer
counts there (`CONTINUITY_BREAK_COUNT_KEYS`), on both the final-stage and
native mappings, in the standalone support-count catalogue and on the
website. Present v3 evidence keeps its measured integers, including a
measured zero supported count when a junction is observed and none is
supported; an absent artifact, an unavailable stage, or retained v2
continuity evidence maps both counts to unavailable, never zero. The
evaluator, its proof family and every published value are unchanged; no
gate, threshold, default, ranking or qualification policy changed, and
the recorded Founder-policy items remain open and untouched. Synthetic
fixtures only, no cohort rerun.

## Follow-up: bounded synthetic ground-truth calibration of the support metrics (2026-12-12)

`benchmarks/read_metrics_support_calibration.py` scores the k-mer, continuity
and paired-consistency (version 2 and version 3) diagnostics on generating
truth and on deterministic damages of it, so the support metrics are checked
against known truth rather than only hand-written fixtures. Controls are the
truth, its reverse complement, an exact reverse-complement duplicate, two
overlapping fragments, a 10% internal deletion, 1% substitutions and (for
multi-variant truth) the first variant alone. Only aggregate values and counts
are emitted; truth sequences, paths and read identifiers never enter the
output.

On five retained synthetic cases at 200 of 10,000-30,000 original pairs
(ultradeep-s003 also at 20 pairs) every recorded invariant held: exact
reverse-complement and exact-duplicate invariance in all four families,
unchanged k-mer values for overlapping fragments, and no improvement over
truth in the longest supported segment, paired joint-placement fraction,
deleted or substituted k-mer recall/precision, or single-variant recall. The
documented version 3 paired refinement held for every control (equal pair
denominator, placed and mate-concordant classes, unchanged joint and
mate-concordant fractions, unique no lower, ambiguous no higher).

One measured exception to naive monotonicity is the already documented
continuity limitation: the fragmented total exceeded the truth total because
overlapping fragments are distinct sequences and homologous flanks are
credited twice (ultradeep 8422 vs 8392, systematic_errors 8461 vs 8437,
hcv_hiv 9041 vs 9012, adapter_tails 7615 vs 7598; equal 2776 in
pcr_jackpot). The longest supported segment did not increase, and the
calibration records the total without asserting the invalid ordering.

This is bounded evidence on homologous controls from a finite deterministic
sample, not an independent assembly corpus, a hold-out benchmark, a gate or a
composite. No cohort was rerun and no MiCall artifact, threshold, ranking,
P0/P1 or qualification policy changed. The aggregate evidence is retained at
`/workspace/jB3n-fwOG-posture-20261212/evidence/`.

## Follow-up: five-metric acceptance lock (2026-12-12)

No metric of the five reference-independent metrics lacks its current
versioned revision. The k-mer support evaluator is at schema and policy
`read-metrics-kmer-support-v3` (`benchmarks/read_metrics_kmer_support.py`,
proof wrapper `benchmarks/assembler_bench/kmer_support.py`); continuity is at
`read-metrics-continuity-support-v3` (`benchmarks/read_metrics_continuity.py`,
proof wrapper `benchmarks/assembler_bench/continuity_support.py`); paired
consistency has an explicit `v2`/`v3` revision dispatch with the version 3
evaluator, exact index, proof family, worker, publication projection and
catalogue (`benchmarks/read_metrics_paired_consistency.py`,
`benchmarks/read_metrics_paired_consistency_v3.py`,
`benchmarks/read_metrics_paired_index_v3.py`,
`benchmarks/assembler_bench/paired_consistency.py`,
`benchmarks/assembler_bench/paired_consistency_worker.py`,
`benchmarks/assembler_bench/metric_catalog_paired_v3.py`); and the
likelihood family publishes the exact fixed-prior pair marginal plus the
abundance-fitted, cross-fitted and same-model uniform values
(`benchmarks/read_metrics_exact_factorized.py`,
`benchmarks/read_metrics_abundance_mle.py`,
`benchmarks/assembler_bench/exact_likelihood.py`,
`benchmarks/assembler_bench/abundance_likelihood.py`). All six variants are
consumed by the stage-policy snapshot and native readback
(`benchmarks/read_metrics_stage_policy.py`) and have catalogue and website
entries. The recorded Founder-policy items remain (minimum support
thresholds, QMET-versus-diagnostic tension, reliable-fraction ranking,
duplicate-molecule identity, native-stage publication binding, abundance
fitted ranking/penalty and sampling uncertainty); other recorded audit notes
are non-policy follow-ups rather than missing revisions, for example the
k-mer proof-strata count-layer visibility in note 7 (which would need a
versioned evaluator revision to fix) and the snapshot-layer provenance
hardening in note 9.

`benchmarks/test_read_metrics_five_metric_contract.py` locks the cross-family
contract on one deterministic synthetic case instead of checking each family
only in isolation:

- one original-pair sample reaches every family (the raw sampled pair count
  is shared);
- an assembly and its reverse complement are invariant in every family, and
  appending the exact reverse-complement duplicate changes neither the
  support counts nor the abundance component count;
- repeated read pairs stay in the raw pair count and count once as distinct
  molecules for the support fractions, while the fitted and uniform
  likelihood means are unchanged because each duplicate contributes the
  identical score (the cross-fitted mean is excluded because its fold
  assignment depends on pair order);
- no sampled pairs is missing at the support evaluator and at the exact and
  abundance publication adapters (all values `None` there), never a measured
  zero;
- foreign or unmapped reads stay in the denominator and yield measured zero
  support, with the unobserved junction fraction staying `None`;
- an empty assembly with reads stays measured where documented: k-mer recall
  zero with observed fraction and precision `None`, continuity supported and
  longest lengths zero with assembly fraction `None`, paired fractions zero,
  exact pure-noise value, and an abundance fit with zero components whose
  raw uniform value is undefined but whose publication adapter maps the
  uniform value to the same pure-noise value.

The lock is test-only evidence. It adds no gate, threshold, ranking, default,
composite, MiCall artifact or qualification-policy change, and it is not a
cohort run.

## Follow-up: shared v2/v3 paired-consistency refinement predicate (2026-12-12)

The stage-policy readback and the publication projection both claimed to
check the same refinement relation for a stage carrying version 2 and
version 3 paired-consistency evidence, but the predicates had drifted. The
snapshot check compared only the distinct-molecule denominator, the
placed/mate classes, the unique/ambiguous direction and the joint/mate
fractions; the publication check additionally required the sampled-pair
count. Neither compared the ambiguity classification or the unplaced reason
classes, so two reports from different samples that happened to agree on the
shared denominator and joint classes could be combined. One deterministic
case is a duplicated placed pair (version 2, two sampled pairs) against the
same molecule once (version 3, one pair): every compared value agreed and the
stage readback accepted it. Another is one ambiguous-base pair against one
pair with no mate occurrences: both revisions report zero placed, mate,
unique and ambiguous pairs, but different reason classes and ambiguity
counts.

The relation now lives once in `benchmarks/read_metrics_paired_refinement.py`
and is called by both boundaries: every version-invariant count (sampled
pairs, distinct molecules, duplicates, adapter trims, ambiguous pair bases,
placed pairs, mate-concordant pairs and the five unplaced reason classes)
and the joint/mate fractions must be equal, with unique placements only
rising and ambiguous only falling. `benchmarks/test_paired_consistency_v3_refinement.py`
pins both layers against the accepted mirrored-representation collapse and
against a mutation of every shared count, both directions, and both shared
values. This is validation plus test evidence; the evaluator files are
untouched, so retained proofs keep their pinned science identity. No gate,
threshold, ranking, default, composite or qualification policy changed.
## Follow-up: minimum-support threshold sensitivity (2026-12-13)

The recorded policy item "minimum-support thresholds" now has decision
evidence. `benchmarks/read_metrics_minimum_support.py` re-runs the unchanged
k-mer and continuity evaluators on one shared original-pair sample at an
explicit ladder of `Config.min_pairs` values (default `1, 2, 3, 5, 10`, at most
32, production always included) and reports per value the exact threshold set
producing each distinct outcome, whether it is stable or threshold-dependent,
the production outcome and every consecutive change. It validates each row
through the owning evaluator and recomputes the summary from the rows.

No threshold was chosen or changed: k-mer and continuity reliability remain at
`min_pairs = 3`, paired consistency still has no minimum beyond one distinct
molecule, and no gate, ranking, default or qualification policy moved. The
reports are not proofs and never enter the signed snapshot. Deterministic
fixtures cover the twelve requested cases plus ladder bounds, monotonicity,
persistent unavailability, measured zero versus missing, tampered rows and
summaries, mixed-sample refusal and the CLI aggregate; see
[the sensitivity contract](read-metrics-minimum-support.md). Whether to keep,
lower, raise or split the threshold remains a Founder policy decision.
Synthetic fixtures only, no cohort rerun.

## Follow-up: k-mer count-layer strata resolved by v3 (2026-12-14)

Note 7's two count-layer observations are addressed by the current version 3
k-mer support revision (`read-metrics-kmer-support-v3`,
`benchmarks/read_metrics_kmer_support.py`, proof wrapper
`benchmarks/assembler_bench/kmer_support.py`):

* with sampled pairs but no usable read k-mer, the proof-level assembly
  support strata are `None` (unavailable), never all-absent; retained version
  2 proofs keep their historical all-absent strata and remain valid under the
  version 2 schema;
* `assembly_contigs` and `assembly_short_contigs` are explicit counts, so a
  short-only assembly (`assembly_kmers = 0`, every contig shorter than `k`) is
  visible and distinct from an empty assembly.

The evaluator fixtures `test_no_usable_read_strata_unavailable_not_absent`
and `test_short_contigs_visible_not_empty` pin both behaviours. This records
an already-merged revision; it changes no metric value, threshold, gate,
ranking, default or qualification policy. Retained version 2 evidence keeps
its original meaning.

## Follow-up: original-pair sample-size sensitivity (2026-12-14)

The recorded policy item "sampling uncertainty" now has decision evidence.
`benchmarks/read_metrics_sampling_sensitivity.py` re-runs the unchanged
oracle, k-mer version 3, continuity version 3, paired-consistency version 2
and exact fixed-prior likelihood evaluators on nested prefixes of one
deterministic bottom-k original-pair sample at an explicit ladder of sample
sizes (default `100, 250, 500, 1000`, at most 32 after the production size is
included and always including it). Per family and value it reports the exact
outcome at every size, the distinct available outcomes, stability, the
production outcome, missing sizes and every consecutive change. It validates
each row through its owning evaluator and recomputes the summary from the
rows.

No sample size was chosen or changed: production remains at most 1,000
original pairs, the signed snapshot still carries exactly one policy-bound
value per metric, and no gate, ranking, default or qualification policy
moved. The reports are not proofs and never enter the signed snapshot. The
ladder is one nested sample, not independent replicates, so it claims no
confidence interval. Deterministic fixtures cover the twelve requested cases
plus ladder bounds, production inclusion and clamping, nested-prefix
verification, incomplete-sample refusal, persistent missingness, measured
zero versus missing, exact budget refusal, tampered rows and summaries,
mixed-sample refusal and the CLI aggregate; see
[the sensitivity contract](read-metrics-sampling-sensitivity.md). Whether to
keep, lower, raise or split the sample bound remains a Founder policy
decision. Synthetic fixtures only, no cohort rerun.

## Follow-up: original-pair sample-size sensitivity of the abundance likelihood (2026-12-14)

The recorded policy item "sampling uncertainty" had decision evidence for the
oracle, k-mer, continuity, paired-consistency and exact fixed-prior families,
but the abundance mixture was explicitly excluded from that ladder. It now
has its own bounded report, `benchmarks/read_metrics_abundance_sensitivity.py`:
the unchanged abundance evaluator is re-run on nested prefixes of one
deterministic bottom-k original-pair sample at an explicit ladder of sample
sizes (default `100, 250, 500, 1000`, at most 32, production always included),
and every row is read through the ordinary publication boundary. Per value
(fitted, cross-fitted, uniform) it reports the exact outcome at every size,
the distinct available outcomes, stability, the production outcome, missing
sizes and every consecutive change. Missing stays `None`; a matrix-budget
refusal aborts the ladder instead of inventing a zero row.

No sample size was chosen or changed: production remains at most 1,000
original pairs and no gate, ranking, default or qualification policy moved.
The reports are not proofs and never enter the signed snapshot. A four-case
retained pilot at 2, 5 and 10 pairs recorded every value as sample-size
dependent, with the cross-fitted value the least stable (a two-pair,
two-fold outlier of 305.87 nats/pair on `equal_strains-s000` while the
in-sample value stayed at 17.05). The ladder is one nested sample, so it
claims no confidence interval. Deterministic fixtures cover the twelve
requested cases plus ladder bounds, incomplete samples, low depth,
missing-versus-zero, no reads, duplicates, reverse complements, unmapped
reads, absent artifacts, tampered rows and summaries, and the CLI aggregate;
see [the abundance sensitivity contract](read-metrics-abundance-sensitivity.md).
Whether to change the sample bound remains a Founder policy decision.
Synthetic fixtures only, no cohort rerun.

## Follow-up: molecule-identity sensitivity (2026-12-14)

The recorded policy item "duplicate-molecule identity" (note 8) now has
decision evidence. `benchmarks/read_metrics_duplicate_identity.py` re-reads
one shared original-pair sample with the evaluators' exact adapter policy and
compares the production byte-identical (sequence and qualities) molecule rule
with sequence-only identity and a substitution ladder (`0, 1, 2`, at most
eight entries and four substitutions), using deterministic union-find with a
bounded comparison budget. Per row it reports the molecule total, component
size histogram, the net reduction against the production total, multi-member
pairs, largest component, and read k-mer observed/reliable totals where each
component's words are the union of its members' words, with reliable words
gained (structurally zero: merging only coarsens the partition) and lost
against production.

No identity rule was chosen or changed: all three support evaluators still
count byte-identical trimmed pairs, and no gate, ranking, default or
qualification policy moved. On five retained synthetic cases at 1,000 pairs,
`pcr_jackpot-s007` fell from 1,000 production molecules to 266 (sequence
only), 107 (one substitution) and 56 (two), losing 292 reliable k-mer words at
two substitutions; the other four samples had no near-duplicate pairs and all
rows agreed exactly. The reports are not proofs and never enter the signed
snapshot. Deterministic fixtures cover the identity cases, missingness,
ladder bounds and tampered reports; see
[the identity contract](read-metrics-duplicate-identity.md). Which identity
rule to keep remains a Founder policy decision. Synthetic fixtures and five
bounded samples only, no cohort rerun.

## Follow-up: insert-bin likelihood analysis contract (2026-12-15)

The likelihood family's least-complete stage was the insert-bin cross-fit
prototype (`benchmarks/read_metrics_insert_crossfit.py`, untouched since
2026-12-04): it had an experimental schema but no validator, no value/count
contract, no documentation and six tests. It is now a validated bounded
analysis at `read-metrics-insert-crossfit-experimental-v2`: three named mean
NLL upper bounds in nats per sampled original pair (uniform, abundance-only
held-out, joint held-out), explicit counts (pairs, components, bins, folds),
three statuses, and missing-versus-zero rules. Validation pins the canonical
configuration and bin partition, fold coverage and per-fold denominators,
contig/bin simplex weights, the unfitted abundance-only bins, nonnegative
finite values, and the fold-weighted value identities. The deterministic
suite now covers the twelve Founder cases plus every tamper class.

This is not a new published likelihood family: it has no stage identity,
proof family or signed-snapshot slot, is never ranked, and its values remain
NLL upper bounds under seed truncation (which can favour fewer-seed contigs).
The noise fraction stays fixed, fitting stays MAP EM under a Dirichlet(2)
prior, and no gate, threshold, ranking, default, composite or qualification
policy changed. See
[the insert-bin contract](read-metrics-insert-likelihood.md). Synthetic
fixtures only, no cohort rerun.

## Follow-up: sampling provenance on the support-count surface (2026-12-15)

The per-arm sampled/original pair counts recorded in note 9 are now published
additively on the support-count diagnostic surface (final covered/uncovered
and native), never in the signed snapshot. `sampled_pairs` is exactly the v1
pair denominator every sampled-pair fraction already uses.
`original_pairs` is read only from an explicit bottom-k sampling record and
is `None` when no record is bound: missing, never zero. A present record must
name bottom-k, satisfy `sampled == min(config.max_pairs, original)` under its
own canonical configuration, agree across stages and across families, and an
absent stage maps both counts to `None`. The website states the finite-sample
sampling-variance limitation next to both counts. This closes the
pair-count display part of note 9; exact production-config pinning at the
snapshot boundary is still not imposed because retained v2 proofs may predate
the current policy, and every remaining Founder-policy item is unchanged.
Synthetic fixtures only, no cohort rerun.
