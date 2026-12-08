# Original-read assembly diagnostics (experimental v1)

These are reference-independent optimization diagnostics, not Ivanka's
qualification gates. They use the same original paired FASTQ input for every
assembler. They do not select a viral reference, invoke/modify MiCall, or
look at truth while scoring. A known truth can be scored as a candidate in
a separate synthetic calibration experiment.

## Measurements

* **K-mer recall**: |R ∩ A| / |R|. R is the set of distinct canonical ACGT
  k-mers observed in at least min_pairs original pairs, with every base
  meeting the configured Phred threshold. Each read pair contributes at
  most once to a word, even if both mates overlap or the word repeats.
  A is the set of distinct canonical ACGT k-mers in the candidate assembly.
  Missing reliable read words (empty R) make recall unavailable.
* **K-mer precision**: |R ∩ A| / |A|. Empty R or A makes this unavailable.
  This measures read support, not the probability that a reconstructed
  base is correct: a true word in a low-depth region can lack support.
  The count of observed-but-below-threshold assembly words is also reported.
* **Read-supported continuity (nt)**: break each candidate sequence into
  runs of reliable k-mers linked by reliable (k+1)-mers in the same read.
  For each distinct reliable read word, find the longest such contiguous
  window containing it with no repeated canonical word; use zero for an
  unreconstructed word. Average these lengths over R. This rewards local
  continuity and completeness without counting overlapping contigs or
  exact duplicates multiple times or rewarding repeat padding.
  It is conservative in genuine repeats and does not establish long-range
  phasing across locally supported links. It is not N50 or genome length.
* **Paired-read consistency**: fraction of all sampled original pairs
  with at least one inward-facing placement on the same candidate contig,
  within the configured inclusive fragment-length range. Each mate may
  differ by up to min(seed_blocks, mate_length)-1 substitutions (ambiguous
  characters count as nonmatches); no gaps, trimming, or soft-clipping.
  Exhaustive enumeration within that tolerance is guaranteed by partitioning
  each mate into disjoint seed blocks, at least one of which must match
  exactly. Alternative compatible placements count only once per pair;
  the fraction with more than one compatible placement is a separate
  ambiguity diagnostic. The exact-match variant is reported separately.
  Unmapped and ambiguous-read pairs remain in the denominator.
* **Probabilistic likelihood**: mean negative log marginal probability
  (nats per original pair, lower is better). Conditional on the observed
  read lengths, first choose a distinct viable contig uniformly, then a
  fragment uniformly among its allowed insert lengths and start positions,
  then one of its two DNA orientations uniformly. The quality-dependent
  substitution emission probability for a called ACGT base is 1-e for
  a match and e/3 for a mismatch, with e=10^(-Q/10) and Q clamped to
  [2,60]. An ambiguous expected base emits a uniform ACGT call; ambiguous
  observed N positions are marginalized (condition on the missing mask).
  Each read pair also has a fixed noise probability (default .01) with
  independent uniform called bases. Empty/nonviable assemblies use the
  pure-noise model. The exact oracle sums over all placements in log space.
  The scalable seeded score omits fragment placements without at least
  one exact ACGT seed per mate, but keeps the full model normalizer. Its
  negative log likelihood is therefore an **upper bound** on the exact
  model's negative log likelihood, not an exact whole-experiment likelihood.
  With no seeded placements the noise component still supplies a finite
  score. This simple model does not learn variant abundance, coverage bias,
  insert distributions, indels, adapters or PCR duplication. The uniform
  viable-contig mixture is a deliberate baseline; it must be validated
  and improved before any qualification use. Exact reverse-complement
  duplicate contigs are collapsed before scoring.

## Sampling and limits

The default CLI uses deterministic bottom-k SHA-256 sampling of normalized
original pair IDs, with a fixed domain separator and a record-order tie
breaker; it scans the entire synchronized input stream once, retaining only
the sampled pairs in RAM. A prefix sample is explicitly opt-in for rapid
local experiments and is not equivalent to bottom-k. Both mates always
remain together. Output includes sampling method, original count when known,
sample count, exact configuration, algorithm schema, and aggregate counts.
No read names, sequences, qualities, or individual placements are emitted.
Input files and large temporary alignment artifacts are never copied.

Budgets are deliberately fail-closed: a unique-window or assembly size
overflow refuses the evaluation; a likelihood work-budget overflow makes
the whole corresponding likelihood unavailable (not a partial average).
Seeded candidate-budget exhaustion also makes tolerant consistency and
ambiguity unavailable. An empty valid assembly is different from an absent
assembly file, and an empty reliable read set is different from zero recall.

Example (experimental standalone command):
```sh
python3 -m benchmarks.read_metrics_oracle \
  --assembly contigs.fasta --reads1 R1.fastq.gz --reads2 R2.fastq.gz \
  --max-pairs 1000
```

The default parameters (31-mers, Q15, three supporting pairs, 100–800 nt
inserts, four seed blocks, 1000 sampled pairs, exact terminal adapter trim of at least 12 nt) are **not yet a frozen
production policy**. In particular, long-insert libraries and small
abundance fractions need calibration. Adapter trimming uses only fixed standard Illumina adapter prefixes at the read end, never the candidate or truth; it is not a general adapter aligner. Neither exact nor seeded likelihood
includes an insert-size distribution or fitted abundance beyond the
explicit uniform model. Do not silently interpret scores as biological
truth or compare differently configured evaluations.

The synthetic calibration command uses existing generating sequences as
positive and damaged controls and reports only aggregate metrics:
```sh
python3 -m benchmarks.read_metrics_calibration --max-pairs 500 CASE_DIR ...
```

## Integration contract

Measure native assembly FASTA and final whole-seed MAX consensus separately;
retain the distinction between covered (100x) and uncovered (1x) final
consensus. Never substitute a MiCall unstitched table for native FASTA
without identifying it as a different stage. Missing source artifacts
remain unavailable. For publication, bind original mate hashes, stage source
hash, evaluator implementation/schema/config, and run identity. Use a
separate immutable sidecar rather than rewriting terminal receipts or
historical metrics. Only aggregate counts/values enter public snapshots.
Do not deploy until the provenance and stage selection paths have been
reviewed and a common sampling/insert policy validated across methods.

## Related methods

* Merqury (Rhie et al., Genome Biology 2020):
  https://doi.org/10.1186/s13059-020-02134-9
* REAPR (Hunt et al., Genome Biology 2013):
  https://doi.org/10.1186/gb-2013-14-5-r47
* ALE (Clark et al., Bioinformatics 2013):
  https://doi.org/10.1093/bioinformatics/bts723

These are design precedents, not claims that this prototype implements
the same statistical estimators or software.

### Receipt-bound collection and staged publication

For a completed indexed PX receipt, the explicit collector checks the
original R1/R2 hashes, successful receipt, exact covered consensus hash
and execution seal before scoring. Native FASTA is used only when listed
in a verified native-output manifest; uncovered MAX requires a verified
terminal seal. Legacy missing/unsealed stages remain unavailable. Both
mates, the receipt, stage files, seal, and evaluator code are checked
again after computation. Do not run this command on an active arm.

    PYTHONPATH=.:benchmarks python3 -m benchmarks.assembler_bench.read_metrics_sidecar \
      --root PX_ROOT --receipt-id RECEIPT_ID \
      --reads1 ORIGINAL_R1 --reads2 ORIGINAL_R2 --out NEW_SIDECAR_JSON

The private sidecar is separate from the benchmark root and cannot
overwrite an existing sidecar. It includes the exact configuration,
sample count, code hashes and receipt/stage hashes, but no sequences,
read identifiers, or input paths.

An explicit optional --read-metrics-manifest on
benchmarks.assembler_bench.px_cohort_ingest accepts a private JSON array
of objects with receipt_id, sidecar, reads1, reads2. It independently
recomputes the sidecar at the standard default configuration and only
adds the five diagnostic measurements per stage to an existing
identity-matching successful PX case. A changed result is rejected,
not overwritten. The website catalogue labels each stage separately and
offers the direction, units, denominator and limitations. The existing
public snapshot validator checks joined diagnostic/proof consistency.
No qualification rule or live scheduling policy changes.

The v1 public keys share one explicitly digest-pinned scientific evaluator,
original-pair sampler and whole-seed consensus parser. Both PX and archive
proofs bind the common default policy and include the sampled-pair and
distinct-word counts. Validation recomputes recall, precision and pairing
fractions, and checks likelihood/continuity missingness against their
denominators. A scientific implementation change requires a reviewed
policy revision; provenance-only adapters may evolve without relabeling
the underlying comparison. This contract does not prevent separate
standalone research with other configurations or models.

This is deliberately opt-in: first validate the entire staged site,
then obtain review and deployment authorization. The canonical seven
and remap have other receipt formats; use the dedicated archival
collector below rather than the PX collector. The generic standalone
FASTA evaluator remains usable for scientific experiments. The
read-metric policy and sampling sizes are experimental, not
qualification thresholds.

### Initial held-out calibration (2026-12-04)

The initial eight seed-000 synthetic cases exposed false poor pair scores
on adapter-tail and long-insert libraries. A fixed 12-base adapter-prefix
trim and widening the candidate-independent insert window to 100–800 nt
improved truth paired consistency from 0 to .998 on the adapter-tail
case and from .722 to .996 on the long-insert case (500 sampled pairs).

Held-out evaluation used seed 009 from each of the 29 frozen synthetic
scenario families, 194–1,000 original pairs per case. Reproduction:

    python3 -m benchmarks.read_metrics_calibration --max-pairs 1000 \
      "$SYNTHETIC_ROOT"/*-s009

The calibration CLI disables the exhaustive likelihood and uses a
two-million seeded candidate budget; its other settings match the
prototype defaults. These are control comparisons, not assembler
rankings. For each control, the number below is the count of cases
where the true sequence(s) were strictly preferred:

| Metric | 1% substitutions | 10% deletion | Fragmentation | Omitted variant |
|---|---:|---:|---:|---:|
| Seeded NLL upper bound | 29/29 | 29/29 | 27/29 | 8/8 |
| K-mer recall | 29/29 | 29/29 | 0/29 | 8/8 |
| K-mer precision | 29/29 | 26/29 | 0/29 | 1/8 |
| Read-supported continuity | 29/29 | 29/29 | 27/29 | 8/8 |
| Paired-read consistency | 29/29 | 29/29 | 27/29 | 8/8 |

Exact reverse-complement duplicate addition tied on every metric in
all 29 cases. Fragmentation tied on both k-mer metrics in all 29.
Continuity and paired consistency tied in the other two fragmentation
cases; seeded NLL preferred the fragments in those two cases. Precision
preferred the omitted-variant assembly in seven of eight comparisons.
Perfect truth precision ranged from .215 to 1 (median .993), indicating
that sparse read support must not be mistaken for evidence of an error.
A complete correct genome can lack local linkage evidence at a coverage
hole. Do not use any metric alone as proof of correctness.

A receipt-bound pilot of Fermi-lite, synthetic H006, measured 1,000 of
10,000 original read pairs. Covered and uncovered final stages both
passed the provenance checks. Native evidence was unavailable, not
zero. Covered/uncovered recall were .9847/1; continuity 9298.8/9573.3 nt;
pair consistency .976/.998; seeded NLL 26.009/18.272 nats per pair.
The independent attachment reproduced all ten values, preserved the
existing case measurements, and passed the public evidence validator.
No live publication or scheduler change was made.


### Original-seven and remap archival collection

Use `benchmarks.assembler_bench.read_metrics_core` to collect a single
historical successful arm. It validates the original image/runner and
cohort manifests, actual read-pair hashes, selected original or reviewed
retry receipt, and exact table bytes. Original synthetic execution
evidence must match the pinned original result matrix. Remap requires
the canonical attempt directory, matching receipt and plan, frozen
MiCall image/source, and original-input binding. Legacy remap receipts
outside that directory are not accepted.

Covered evidence is execution-pinned. Physical uncovered evidence is
also execution-pinned when the exact recorded table survives. A retained
synthetic/remap sibling table without a terminal execution pin can only
be measured from the separately verified uncovered readback registry.
Its provenance is explicitly `retained_sibling_snapshot`, never
`execution_pinned`. Native assemblies without execution-pinned FASTA
are unavailable. No source or receipt is rewritten.

Both the collector and registry builder accept these common arguments
(see their `--help` for the complete contract):

    --real-root REAL_ARCHIVE --real-data ORIGINAL_REAL_DATA
    --real-runner FROZEN_REAL_RUNNER --retries REAL_RETRY_ARCHIVE
    --synthetic-root SYNTHETIC_ARCHIVE --synthetic-data ORIGINAL_SYNTHETIC_DATA
    --synthetic-runner FROZEN_SYNTHETIC_RUNNER --images IMAGE_MANIFEST
    --attestation IMAGE_ATTESTATION --physical-witness PHYSICAL_WITNESS
    --physical-attestation PHYSICAL_ATTESTATION
    --uncovered-registry ORIGINAL_READBACK --uncovered-sha256 ORIGINAL_SHA256
    --remap-root REMAP_ARCHIVE --extended-registry REMAP_READBACK
    --extended-sha256 REMAP_SHA256

Collect with `--alias H006 --tool ivanka --out NEW_SIDECAR`. Then run
`benchmarks.assembler_bench.read_metrics_archive_publication` with the
same common arguments, one or more `--sidecar SIDECAR` arguments and
`--out NEW_REGISTRY`. The registry builder independently recomputes
every sidecar at the default policy. It prints the registry's SHA-256.
Keep sidecars and registry outside the original benchmark roots.

The current publisher accepts the opt-in
`--verified-archive-read-metrics-registry` and
`--verified-archive-read-metrics-sha256` flags, and separately
`--archive-read-metrics-extended-registry` and
`--archive-read-metrics-extended-sha256` for a pinned historical remap
readback. It rebinds sources before applying the registry; all previously
published metric values and proofs must survive unchanged. It checks
both source-cohort and combined views. The PX publisher also replaces
the validated mapping catalogue when its schema changes, including
when no new benchmark score was added.

The bounded pilot covered 18 actual retained arms: seven H006, eight
H138, and three R001, spanning all seven original assemblers and MiCall
remap. All 18 sidecars were independently reproduced, and an isolated
full website snapshot passed all eight validation groups with the
original scores, timings, and failures unchanged. No live publication,
qualification rule, or benchmark scheduling change was made.


### Experimental cross-fitted abundance model

The separate `benchmarks.read_metrics_crossfit` CLI accepts
`--assembly`, `--reads1`, `--reads2`, and `--max-pairs`.
It does not replace the v1 public metric. Each canonical unique contig
is a normalized inward-fragment component, conditional on read lengths;
an infeasible component emits uniform noise rather than changing the
mixture weights per pair. The fixed independent noise fraction remains
0.01. The seed-truncated component marginal uses the full fragment
normalizer, so its held-out negative log likelihood is an upper bound
at the fitted weights, not the exact maximum likelihood. There is no
fitted insert-size distribution yet.

The common bottom-k hash-ranked sample is split by alternating ranks.
Each fold's contig weights are fitted by MAP EM on the opposite fold,
with a symmetric Dirichlet prior (alpha=2), at most 100 iterations and
absolute weight convergence tolerance 1e-8. Results include held-out
mean NLL, uniform-weight NLL under the same component model, fold
counts and convergence. Exact reverse-complement duplicates collapse
before fitting. Empty assemblies emit uniform noise, and a sample
with fewer than two pairs or exhausted work budget is not measured.
The experiment caps components at 128 and the likelihood matrix at
128,000 cells, in addition to the existing read/assembly/candidate caps.

Synthetic calibration:

    python3 -m benchmarks.read_metrics_crossfit_calibration --max-pairs 500 \
      "$SYNTHETIC_ROOT"/*-s009

Across all 29 seed-009 families, 182 controls/truths were measured;
every fitted fold converged. Correct truth was preferred over 1%
substitution (29/29), 10% deletion (29/29), omitted variant (8/8),
rotation (28/29, one tie), and fragmentation (25/29, four losses).
All 29 duplicate controls tied. The same-model uniform baseline had
the same control rankings at 500 pairs. For seven of eight multi-strain
truths fitting reduced held-out NLL by 0.063–0.530 nats/pair; the equal
strains case increased by 0.0068. The other 21 truths each have one
component and did not change. These results establish a bounded
proof of concept, not biological validity or improvement in assembler
rankings. In particular, this metric alone still sometimes favors
fragmentation. It must not be a qualification gate.

A second pilot evaluated 15 actual synthetic archived arms (H006 and
H138, 30 covered/uncovered stages), rebinding original mates, stage
bytes and receipts before and after the evaluation. All were measured.
The 15 covered outputs each had one unique component, so abundance
fitting made no material difference. All seven H006 uncovered outputs
had two components and fitted NLL fell by 0.431–0.687 nats/pair.
H138 uncovered changes ranged from -0.0147 to +0.0010 nats/pair.
The uncovered assembler order was unchanged in both cases. This
checks practical evaluation of retained assemblies but remains too
small to establish better assembly discrimination.

### Experimental insert-bin cross-fitting

The separate schema `read-metrics-insert-crossfit-experimental-v1` fits
both contig abundance and insert-length bin probabilities. The priors
factor as the product of independent categorical distributions. Each
component is uniform over feasible inward fragments in its bin and both
orientations; an infeasible component emits uniform independent noise.
The explicit fixed noise mixture is unchanged. Seed truncation preserves
an upper bound on mean negative log likelihood at the fitted parameters.
Six fixed near-equal contiguous bins partition the configured inclusive
insert range; the bins are not adapted to candidate assemblies.

Two deterministic folds fit on disjoint original-pair samples and score
only the held-out fold. MAP EM uses independent symmetric Dirichlet
priors (alpha=2), a maximum of 100 iterations, and reports convergence.
Factorized fitting is not convex; convergence does not certify a global
optimum. The same-model uniform and abundance-only controls are reported
separately. Exact duplicates are deduplicated, and work, pair, component,
and matrix-cell budgets remain explicit.

Calibration on 29 frozen synthetic seed-009 families, 500 original pairs
per family and a 2,000,000 seeded-candidate budget:

* All 182 control evaluations measured; all joint fits converged.
* Joint fitting reduced held-out mean NLL for the true assembly in all
  29 families compared with the same-model abundance-only fit (median
  reduction 1.1201, range 0.7703 to 1.7720).
* Truth beat 10% deletion and 1% substitution in 29/29, and omitted
  variant in 8/8. Exact duplicates tied in 29/29. Rotation: 28 wins,
  one tie. Fragmentation: 27 wins, two losses (coverage hole and GC
  dropout). The latter counts match the same-model abundance-only fit.
* A lower held-out loss does not prove better assembly discrimination.
  Candidate-specific insert fitting may compensate for assembly defects.
  This experiment is not the public v1 metric, a selection rule, or a
  qualification gate.

Reproduce with `python -m benchmarks.read_metrics_insert_calibration
CASE_DIR ... --max-pairs 500`.

### Bounded grouped archival collection

For several successful arms of the same original case, replace `--tool`
with `--tools ivanka,iva,abyss,...`. The collector authenticates every
arm and verifies that the original mate paths and hashes are identical,
then performs one bounded bottom-k sample of the original reads. It
evaluates each stage separately using exactly the existing v1 evaluator
and checks all source bindings, retained bytes and implementation hashes
again before returning any reports. The output is a roster-bound batch
JSON file; the registry builder accepts it alongside ordinary single-arm
sidecars through the same `--sidecar` option. Independent recomputation
also groups reports by original case. No read sequence, read identifier
or cached sample is written to disk. A mismatched arm refuses the group;
the operator must explicitly choose a valid roster. The scientific
configuration and metric semantics are unchanged.

### Incremental registry and publisher operation

To extend an independently verified registry, pass `--prior` and
`--prior-sha256` to the archive registry builder, along with the new
single-arm or grouped sidecars. The prior exact sources are rebound and
each new sidecar is independently recomputed. The builder rejects any
replacement of an existing proof; the new file is created exclusively,
outside the original benchmark roots. Preserve both registry files and
their digests. Reusing a prior registry is not a claim that a missing
or unverified arm was measured.

The neutral data-branch publisher accepts the following optional paired
environment settings. All paths and SHA-256 values are coordinator-owned:

* `VERIFIED_ARCHIVE_READ_METRICS_REGISTRY` and
  `VERIFIED_ARCHIVE_READ_METRICS_SHA256`
* `ARCHIVE_READ_METRICS_UNCOVERED_REGISTRY` and
  `ARCHIVE_READ_METRICS_UNCOVERED_SHA256`
* `ARCHIVE_READ_METRICS_EXTENDED_REGISTRY` and
  `ARCHIVE_READ_METRICS_EXTENDED_SHA256`

The last two pairs bind the historical original and remap sibling-readback
registries used for the metric proof, independently of the live
uncovered-alignment registries. The original archive pair can be omitted
for compatibility when the same pinned original registry is used by both.
An incomplete pair, orphan sibling configuration, or an extended
archive without the canonical remap configuration refuses to start.
The public projection must pass full evidence, monotonicity, and privacy
validation before the ordinary signed data-branch push. Enabling this
source code does not by itself configure the running service or publish
new measurements.

### Final consensus only, semantic categories and automatic collection

The public benchmark has ten reference-independent metric keys: the five
metrics for covered (100×) and uncovered (1×) final whole-seed MAX MiCall
consensuses. Native contig FASTA is never an input to these benchmark
measurements. Existing signed archive proofs with the historical, entirely
unavailable native sentinel are accepted unchanged; no native value or key
is published in the current catalogue.

Metric categories describe meaning (Reference agreement, Reconstruction
quality, Read agreement, Coverage and depth, Contig structure, Resource
usage). The precise source and stage remain in metric descriptions. The
shared sample weight is visible as context, not an independent ranking or
dominance subject. Category coverage and the generated browser mapping must
agree with the complete catalogue.

The automatic path uses the ordinary neutral publisher and a supervised
low-priority worker, not additional timed benchmark executions. Set
`AUTOMATIC_READ_METRICS_CACHE` to a private owner-only directory, retaining
the pinned archive-registry configuration. Set the optional
`READ_METRICS_SIBLING_REGISTRY` and `READ_METRICS_SIBLING_SHA256` pair for
historical PX uncovered outputs that lack execution seals but have a
verified retained-sibling readback. Run
`python -m benchmarks.assembler_bench.read_metrics_worker run --help`
for the frozen source configuration; the worker must use the same archive
and sibling pins as the publisher. Use a bounded number of low-priority
processes, separately supervised from the benchmark workers.

After each successful signed data-branch publication the publisher
automatically writes the work queue for all newly eligible successful
canonical arms not yet measured, including the backfill. The worker
groups original pairs by case, independently computes each group twice,
checks exact input and final-consensus hashes and receipts, and atomically
creates immutable digest-bound aggregate proofs. The next publication
rebinds these proofs to the corresponding current public source before
joining values. It never copies native contigs, read sequences, FASTQ paths
or sample names into public data. Pending/unavailable results remain
missing, not zero. Unsealed new PX arms wait for a verified final sibling;
historical sibling provenance is distinguished from execution-pinned
provenance. A refused job cannot prevent other cases from being measured.
No manual per-case sidecar command or manual registry update is required.

### Native-versus-final stage reporting and production likelihood policy (v1 diagnostic)

`benchmarks.read_metrics_stage_policy.evaluate_stages` scores named stages
(for example `native`, `covered`, `uncovered`) separately with one
shared deterministic original-pair sample and one configuration.
No stage resamples or selects its own reads. Each stage returns the
same frozen v1 `evaluate` counts/values contract, so denominators stay
comparable: k-mer recall over distinct reliable read words, precision
over distinct candidate words, continuity averaged over reliable words
(nt, higher), paired consistency over all sampled pairs (fraction,
higher), and the seeded likelihood upper bound in nats per pair
(lower). An empty stage scores recall/continuity/consistency zero;
zero pairs make every value unavailable (`no_reads`), never zero.
The benchmark snapshot publishes only covered/uncovered final
consensuses; native FASTA remains an experiment-local stage (missing,
not zero) until execution-pinned native evidence exists. Native and
final values must never be averaged into a composite or used as a
qualification gate.

The production likelihood policy is `read-metrics-production-v1`, equal
to the default `Config()`: 31-mers, Q15, three supporting pairs,
100-800 nt inserts, four seed blocks, at most 1,000 pairs, 1% noise.
The generative model conditions on read lengths, chooses a distinct
viable canonical contig uniformly, then a fragment and orientation
uniformly, emits substitutions from Phred qualities (N marginalized,
ambiguous expected bases uniform), and mixes 1% uniform noise for
unmapped/foreign pairs. Exact reverse-complement duplicates collapse
before scoring. The seeded score keeps the full normalizer while
omitting unseeded placements, so it is strictly an upper bound on the
exact model NLL at the same parameters, labeled
`seeded_mean_pair_nll_upper_bound`. Use `production_config`,
`require_production_config` and `describe_production_likelihood_policy`
to pin and audit this policy.

### Collector and snapshot wiring (v1 diagnostic)

The receipt-bound collectors (`read_metrics_sidecar.collect_many` for PX
arms and `read_metrics_core.CoreArchive.stage_result` for archived cases)
already implement the stage policy by construction: each arm or case takes
one shared deterministic bottom-k original-pair sample, rebinds every
receipt and consensus against the same input hashes, and evaluates every
measured stage with the identical configuration. No stage resamples or
selects its own reads. `benchmarks/test_read_metrics_stage_wiring.py`
locks this conformance: per-stage collector reports equal
`evaluate_stages` on the same pairs, and every measured stage shares one
pair denominator.

`read_metrics_stage_policy.snapshot_values` maps wrapped collector
records (`{"status", "report"}`) onto the covered/uncovered snapshot
display categories (`{stage}_{metric}`, missing as None). It refuses
native stage names, absent stages, malformed records, and divergent
denominators instead of inventing values. An unavailable stage (for
example an unsealed uncovered consensus) yields None for all five keys,
which is distinct from an empty assembly scoring zero. Native contigs
remain experiment-local diagnostics scored separately with
`evaluate_stages`; they never enter snapshot diagnostics, are never
averaged into a composite, and never gate qualification. Snapshot keys,
units, and directions are pinned equal to `SNAPSHOT_KEYS`, the production
policy description, `metric_catalog_read`, and the website
`metric_descriptions.js` / `metric_categories.js` display files.

The PX publication mapper (`read_metrics_publication.proof_values`) and
the archive publication mapper now delegate to
`read_metrics_stage_policy.proof_snapshot_values` after the applicable
provenance checks. The archive adapter still validates the historical
unavailable native sentinel before dropping it. Neither collector nor
its scientific implementation identity is changed.
The stage-policy mapping is behavior-preserving on valid proofs:
unavailable stages contribute no keys (missing stays absent, never zero)
and every measured stage keeps its five public values; it additionally
fails closed on malformed records and divergent denominators.
The receipt-bound collectors
(`read_metrics_sidecar`, `read_metrics_core`) are intentionally not
edited to call the stage module: each collected report embeds the
collector's own `code_identity` digest, and retained proofs rebind by
exact digest equality (`attach_cached`, `verify`). Changing collector
bytes would orphan already-collected sidecar evidence without a reviewed
migration, so the collector side stays locked by conformance tests
instead of by call.

The additive v2 extension is separate from all of the above:
`V2_SNAPSHOT_KEYS` names the display keys of independent evidence families
(currently `molecule_kmer_recall`/`molecule_kmer_precision` from k-mer
support and the four continuity values), available through
`snapshot_values(..., include_v2=True)` or `v2_snapshot_values` when a
collector record carries validated v2 evidence under `v2` (a single
report/proof, or a `{family: evidence}` mapping). It defaults to absent
(`None`, never zero), must share the v1 pair denominator, and never changes
the five v1 keys or the retained proof path. See
[the k-mer support specification](read-metrics-kmer-support.md) and
[the continuity support specification](read-metrics-continuity-support.md).
