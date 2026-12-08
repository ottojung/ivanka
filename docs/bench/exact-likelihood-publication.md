# Exact final-consensus likelihood diagnostic (v1)

Founder direction, December 7: prefer exact likelihood calculations to
seed-truncated approximations. This implements the **full marginal** of the
existing fixed-parameter model, not an optimized abundance fit or an
unrestricted maximum-likelihood genome reconstruction. It does not change
the frozen MiCall images, assembly execution, P0/P1 gates, or historical
metrics. For the model and range-sum derivation see
[the exact evaluator](read-metrics-exact-factorized.md).

## Separate metric identity

`covered_exact_mean_pair_nll` and `uncovered_exact_mean_pair_nll` are
distinct, lower-is-better measurements in nats per original pair, under
`exact-fixed-prior-pair-marginal-v1`. The website lists them ahead of the
historical seeded upper-bound metrics. The alignment selector's default is
unchanged. An old signed snapshot lacking the two new keys remains valid.

The exact result uses the default frozen Config, including the 1,000-pair
bottom-k sample (or all pairs for a smaller input), adapter trimming, Phred
substitution-only emissions, viable distinct consensus prior, uniform
feasible fragment and strand, and 1% noise. Every feasible placement is
summed, with stable log-space range aggregation and ordinary floating-point
arithmetic. There is no seed truncation, no fitted abundance, no indel
model, and no approximation fallback. The separate 20-billion-cell
allowance per stage is a bounded computational policy. A full-sample
budget refusal or zero-pair observation carries a status but no numeric
score. Missing source evidence is not an empty assembly.

The proof pins the exact evaluator, frozen oracle, FASTQ sampler and
consensus parser hashes. Its content-addressed binding includes the prior
v1 read-metric proof's original receipt, exact original mate hashes, stage
output hashes/provenance, configuration and shared sampling policy. It
does not depend on the unrelated other stage: a verified uncovered-stage
completion does not invalidate an existing covered measurement. A changed
read/receipt/output identity cannot inherit a prior measurement.

The existing approximate proofs and scientific identities are not
rewritten. Exact NLL must be no larger than the same-model seeded NLL
where that bound exists, up to floating-point tolerance. A missing seeded
value does not prevent exact calculation if the stage is authenticated.

## Read-only backfill

Use `python -m benchmarks.assembler_bench.exact_likelihood_worker` with
the same immutable archive source arguments as the existing read-metric
worker, plus the PX root, sibling-registry path/digest and (if needed)
content-addressed registry version directory. Supply a verified local
Git repository and signed benchmark-data snapshot commit, an independent
owner-only `--cache` directory, explicit `--limit` (number of original
case groups), and one or two workers. Optional `--cohort`, repeated
`--alias`, and repeated `--tool` limit scope.

Example extra arguments (source paths must be supplied separately):

    --snapshot-repository SIGNED_SNAPSHOT_REPOSITORY --snapshot EXACT_COMMIT \
    --cache /workspace/ivanka-exact-final-likelihood-cache-20261207 \
    --workers 2 --limit 3 --alias R100 --alias R150 --alias R198

Only already authenticated original-seven/remap or PX final-consensus
stages present in the signed snapshot are eligible. Rebind each source
against the exact historical receipt, current original input bytes and
pinned stage table. Historical sibling versions are resolved by digest,
not a mutable latest pointer. Each group samples the identical original
pairs, computes all candidate stages, rebinds all sources and checks the
science hashes; an independent complete second calculation must exactly
agree before atomic append-only cache writes. Identical sequence sets
within one calculation can reuse the same exact mathematical result.
One unavailable arm does not block its verified peers.

The cache is private, stage-addressed and append-only. Never publish
private reads, sequence strings or source paths. Re-run bounded batches
against successive verified signed snapshots to grow coverage. Existing
cache proofs are skipped; no benchmark execution or historical FASTA
recovery is necessary.

## Publication

After source review, configure `--exact-likelihood-cache PATH` on
`current_publish`, or set `EXACT_LIKELIHOOD_CACHE` for the neutral
publisher script. The publisher independently validates the source v1
proofs and joins only matching exact-cache bindings before its existing
monotonicity and signed snapshot validation. Canonical and combined
views must carry identical proof/value projections. The join refuses
unbound numeric values, image/input/receipt drift, mutation of a
previous exact proof, and a later publication that drops previously
published exact metrics. Do not publish an exact snapshot using an old
runtime which cannot preserve those proofs. Switch the runtime source
and explicit cache configuration together, only at the ordinary
publication cycle boundary. Keep the new cache outside scratch cleanup.

The metric is a model-dependent read-agreement diagnostic, not a
reference alignment, fitted MLE, or demonstrated biological accuracy.
The previous experiment found rank reversals on R001 and R100. This is
the reason to prefer the exact model evaluation; it is not proof of
overall assembler dominance. See the
[validation record](exact-likelihood-validation-20261207.md) for the
exactness scope, assumptions, evidence and remaining limitations.

## Initial conformance

The full fixed-model implementation passed 150 randomized exhaustive
oracle checks. The initial receipt-bound pilot independently calculated
26 stage measurements from 13 successful arms (R100, R150, R198),
including original assemblers, Minia and MiCall-remap. All exact and
seeded bounds were consistent. A subsequent backfill uses the same
pinned model and sample policy; record the actual signed publication
commit and case counts before declaring deployment complete.

### Explicit larger-budget completion

The first allowance remains 20 billion charged cells. If that exact stage
recorded a budget refusal, the operator may run the same worker with
`--retry-budget` to consider **only** those primary refusals under a
separate 80-billion-cell allowance. The full sample, evaluator hash,
configuration, receipt and stage binding do not change. The original refusal
remains in its immutable cache file; the retry is appended under
`budget-upgrades/` and carries the exact earlier proof in `prior_refusal`.
One larger allowance is permitted, no recursive retries. A retry that still
exceeds the budget stays numerically unavailable. The signed publication
allows only this forward transition and cannot erase or change an earlier
measured value. This is a computational policy extension, not a new model,
subsample, qualification rule, or approximate fallback. Retain both cache
directories; do not delete the primary refusal after successful completion.

### Exact shared-component verification

The first of the two source-bound calculations can use
`read_metrics_exact_grouped.evaluate_many`: one original read pair at a
time, share identical unnormalized contig placement sums across stages
and assemblers. The second calculation still uses the pinned authoritative
scalar evaluator. The two complete proof objects must match exactly; a
mismatch writes no proof. This changes neither the scientific proof identity
nor the per-stage charged-cell accounting, even if the actual computation
shares component work. No seeded calculations, matrix approximation or
cross-arm score borrowing are involved. Memory is bounded by one pair's
distinct components and at most 64 supplied assembly sets. The group
implementation also checks the same contig normalization, full sample,
budget refusals and accumulation order as the scalar implementation.

A randomized 100-group conformance suite compares complete result dictionaries
(500 stage results including missing, refused, duplicates and ambiguous inputs).
Initial authenticated readback on R198, R100, R150 and R025 matches all 38
previous stage proofs exactly at the original 1,000-pair sample. A 128-pair
timing smoke check showed roughly parity on R198/R150 and lower computation
time on R100/R025, not a qualification/runtime claim or a formal speed
benchmark.

### Restartable exact backfill controller

The read-only supervisor `python -m benchmarks.assembler_bench.exact_likelihood_service`
uses the same immutable archive and PX source arguments and private cache as
the one-shot worker. It fetches and validates the signed public snapshot,
filters authenticated stage proofs, and keeps one or two case groups in
flight. It refreshes the signed snapshot every ten minutes, prioritizes three
physical groups per synthetic group while both are available, and stores
one-hour failure cooldowns by exact stage binding. These are scheduler
records, not scientific evidence. A successful proof is determined from
the cache, never from a scheduler exit status. A missing stage cannot block
unrelated stages. The operator can use `--limit`, `--once`, `--cohort`,
repeated `--alias` and `--tool` for a bounded pilot. The optional
`--retry-budget` pass only schedules existing primary budget refusals.

The one-shot worker and supervisor share an exclusive controller lock in
the private cache scheduler directory. Allow any pre-lock legacy worker
to finish before starting this supervisor against the same cache. SIGTERM
drains in-flight groups; it does not interrupt assemblers or modify original
read/receipt files. Network or signature failure stops the supervisor;
use external supervision with a bounded restart backoff if deploying it
continuously. No automatic deployment is implied by merging the source.

### Exact refusal preflight

Before either complete calculation, determine the charged-cell work from
the complete validated sample's trimmed mate lengths and normalized
distinct contig lengths. A feasible contig of length G contributes
2[(G-a+1)a+(G-b+1)b+G] cells for mate lengths a,b. The first crossing
charge is retained exactly as in the authoritative evaluator. The two
readbacks use the fragment-count test and an independently derived
length-histogram formula respectively. A refusal does not evaluate a
discarded prefix or produce a numerical likelihood. Every pair is still
validated, including the suffix after the first crossing. For admitted
samples both full calculations are performed, and their charges are
checked against preflight. This changes neither the scientific model
nor any existing proof identity or numerical result.

### Lossless emission-table reuse

The shared-component readback can reuse a single quality-dependent lookup
table for each mate across all oriented contigs. Encode each distinct
orientation once. For short contigs, use bounded (at most 1,048,576 cells)
matrix accumulation of emission values in read-position order; for longer
contigs, use the same ordered vector additions as the scalar evaluator,
with precomputed lookup rows. No placement is pruned and the fragment
range sum and reduction order are unchanged. The second complete
calculation remains the pinned original scalar evaluator, and proof
equality is mandatory. This is a computational implementation improvement
for offline diagnostics only, not an assembler runtime qualification.

Randomized complete-report equality and emission-array equality cover
ambiguous bases, varying lengths, qualities, budgets and both execution
shapes. Retained physical R108 (32 sampled pairs, four stages) and R125
(16 pairs, four stages) prefix pilots were bit-identical; these smaller
samples are conformance experiments, not public benchmark measurements.

### Importing independently verified isolated retries

Use `python -m benchmarks.assembler_bench.exact_likelihood_retry_import`
with `--source`, `--destination`, `--snapshot-repository` and
`--snapshot` to promote completed budget-retry proofs from an isolated
cache. The snapshot must be signed and include the corresponding
authenticated source arms. Both cache controller locks must be free;
the destination must already contain the matching immutable primary
refusals (or exactly the same completed retries). All retry files are
matched and validated before append, and a subsequent import is
idempotent. This is not a substitute for the worker's independently
repeated calculations. It never imports a new primary measurement or
overwrites a proof. An interrupted append can be repeated safely.
### Optional fitted abundance likelihood

The separate `abundance_likelihood_evidence` proof uses the same authenticated
original-pair sample and full component placement marginals, but optimizes
nonnegative contig weights on the simplex under a fixed noise component.
It is not a seeded estimate or the existing fixed-prior likelihood. The
reported objective is numerical, with a total log-likelihood gradient gap
of at most 1e-6 nats, not an exact-real certificate. The gap is calculated
in binary64 arithmetic. The five-fold cross-fitted metric uses weights
trained without the scored fold; it is not a held-out assembly experiment.
Infeasible components assign the noise distribution; zero-weight components
can be ignored by the optimizer, so this is not a standalone contig
completeness or qualification criterion.

The new source-bound cache is optional via `--abundance-likelihood-cache`
and `ABUNDANCE_LIKELIHOOD_CACHE`. No cache means no fitted values. Missing
reads, a matrix/work-budget refusal or an uncertified fit produces no
numeric fitted score. The held-out value is also withheld unless every
training fold converges to tolerance. Existing fixed-prior measurements,
alignment certificates and qualification gates are unchanged. Both
complete source-bound calculations must agree before an append-only proof
is stored. An isolated authenticated preview validated 20 fitted stages
(40 fitted/cross-fitted values) against both the historical and new
catalogues, with all previously published rows and alignment certificates
unchanged. This preview does not activate publication.

The eight-family synthetic control panel attempted 61 fits. All 54
admitted fits and all their training folds converged (maximum recorded
full-fit gap 8.04e-11 nats); seven complex-mixture variants exceeded the
work budget. In the seven evaluable families, deletion, fragmentation
and substitution controls were worse than truth; all four evaluable
missing-variant controls were worse. Duplicate, short noise, and
unrelated extra-contig controls tied truth, illustrating the zero-weight
limitation. These are private model controls, not public benchmark scores.

### Scheduled abundance-fitted backfill

The same restartable controller can run fitted/cross-fitted diagnostics
with `--fit-abundance`, using its own owner-only cache directory.
It re-fetches the signed benchmark snapshot periodically, verifies both
likelihood proof families, and schedules outstanding authenticated stages
with the existing three-physical-to-one-synthetic work-conserving policy.
Each stage has a fitted-model-specific cooldown identity; a missing
source does not suppress good peers, and a controller restart never
promotes a partial calculation. The worker recomputes complete
source-bound evidence twice before storing a proof. Use a separate cache
from fixed-prior likelihood; `--retry-budget` applies only to that
fixed-prior policy. Neither mode launches an assembler.

### Verified numerical coverage and cache backlog

The data publisher emits `VERIFIED_LIKELIHOOD_COVERAGE` only after a
successful signed branch readback. Its denominator is the distinct
source-bound stages whose prior read-metric source is measured, not
all possible tool/sample combinations. Counts distinguish missing,
measured, explicit refusals, fixed-prior budget retries and available
cross-fitted values. The combined view is not counted again.

For an independent status check, run
`python -m benchmarks.assembler_bench.likelihood_coverage` with the
optional separate `--fixed-cache` and `--fitted-cache` directories.
The command verifies the signed snapshot and the bound cached proofs.
A cache entry that is newer than the public stage is counted as awaiting
publication, never as already published. A missing or changed previously
signed proof fails closed.

### One-time completion of an older uncertified training fold

The December 8 correction compares the row-wise objective differences
with a compensated sum rather than subtracting separately rounded totals.
An adverse EM step transitions to safeguarded exchange without accepting
the adverse step. The simplex certificate, tolerance (1e-6 total nats),
sample, model, work/matrix allowance and fold assignments are unchanged.

A new fit uses the new solver digest; both exact older solver digests
remain accepted for their immutable historical proofs. A prior certified
in-sample fit with a missing held-out value may receive a one-time
`crossfit-completions/` proof. It embeds the entire prior proof, including
failed training-fold gaps, and requires a fully certified recomputation
with identical already-measured fit NLL, uniform NLL and source/work
identity. A different fitted value or another nonconverged training fold
does not authorize an append. No already-measured value is overwritten.

Use `python -m benchmarks.assembler_bench.abundance_crossfit_completion
measure` with the same source arguments as the fitted worker, explicit
`--limit`, an existing signed snapshot repository/commit, `--source`
pointing to the primary fitted cache and a distinct owner-only
`--destination` isolated cache. It selects only older incomplete
cross-fits and computes the complete source-bound proof twice. The
`import` subcommand takes the isolated source, destination primary cache
and signed snapshot repository/commit. Both controller locks must be free,
the signed stage and destination primary must match, and every isolated
completion is checked before append. A successful import is idempotent.

On authenticated R136/SPAdes covered consensus (1,000 original pairs),
the older two failed training gaps were 6.35e-6 and 2.85e-5 nats.
Independent shared-component and scalar readbacks at the unchanged
tolerance produced identical complete proofs: all five folds certified,
the in-sample NLL remained 569.3670070497217 and held-out NLL became
569.36887588211. This was an isolated completion, not a claim of
publication, assembly improvement or full-cohort convergence.

### Completion of an older uncertified in-sample fit

The same corrected solver can recover an older proof whose status was
`uncertified`, not merely a missing held-out value. This is a distinct
one-time `ivanka.abundance-final-consensus-fit-completion.v1` transition.
The prior primary file is immutable and its full proof is embedded; the
new proof must have exactly the same source binding, work counts, policy,
uniform NLL, sample and component dimensions. Only a newly certified
in-sample value and, if every fold certifies, the held-out value may be
added. No published value can change. A work-budget refusal, matrix
refusal, no-read result, or already completed proof is ineligible.
A result still lacking a certificate remains unavailable; there is no
recursive completion, tolerance relaxation or approximate fallback.

Use the same isolated `abundance_crossfit_completion measure` command
with explicit `--recover-uncertified` and a bounded group limit to select
only older uncertified primary fits. The two authenticated full
calculations must agree exactly. Completions are stored separately under
`fit-completions/`; the existing cross-fit completion namespace and
proof identities are unchanged. The same `import` command verifies both
namespaces under the two controller locks. Duplicate stage files across
completion namespaces, a missing or mismatched primary, changed uniform
NLL or unverified signed source all fail closed. Coverage counts a
recovered stage once, not as a second observation.

The authenticated December 8 isolated pilot recovered three previously
uncertified physical stages (R146/SPAdes uncovered, R003/ABySS covered,
R003/Unicycler covered). The older gaps were respectively 2.8582e-5,
2.1056e-5, and 7.7469e-6 total nats; new gaps were 3.5664e-7, 2.2400e-7,
and 5.7054e-7. Both complete readbacks agreed exactly and retained each
uniform NLL; all training folds certified. These are isolated proof
recoveries, not new assembly measurements or qualification evidence.

### Recovery coverage and read-only cache inspection

The coverage command opens cache roots in inspection-only mode. Existing
owner-only roots and optional completion directories are validated without
creating absent child directories; cache writes through that mode are
rejected. A nonexistent root is an error rather than an implicitly
created empty cache. The isolated completion measurement likewise reads
its primary source cache without creating directories there. Import
remains an explicit locked append operation.

Coverage includes the partition of measured fitted stages into measured
cross-fits, missing cross-fits (at least two sampled pairs), and not
applicable (one sampled pair). It separately counts eligible older
uncertified fits, eligible older incomplete cross-fits, and the two
immutable completion proof types. These are stage counts, not new
observations or guarantees that recomputation will succeed. Budget/matrix
refusals remain separate from solver recovery. The observer accepts
historical markers without recovery fields and validates the complete
additive partition when present; it exposes recovery counts without
changing worker control or qualification.
