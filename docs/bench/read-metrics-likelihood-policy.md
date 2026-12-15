# Probabilistic likelihood diagnostics (policy surface)

Independent reference-independent diagnostics only. These are **not**
qualification gates, not a composite score, and not P0/P1/PX policy inputs.
They do not replace frozen v1 read metrics, k-mer support, continuity, or
paired-read consistency.

## Model families (not directly comparable)

1. **Exact fixed-prior pair marginal** (`exact_mean_pair_nll`, nats/pair, lower).
   - Generative model: uniform viable distinct contig, fragment and strand prior;
     observed read lengths conditioned on (a fragment runs from
     `max(insert_min, longer trimmed mate)` through `insert_max`, never beyond
     the contig); quality-dependent substitution errors
     (Phred, Q clamped to [2,60]; `N` observed bases marginalized; ambiguous
     expected bases emit uniform ACGT); fixed 1% independent uniform noise
     component for unmapped/foreign pairs. Empty/nonviable assemblies use the
     pure-noise model. Exact reverse-complement duplicates are collapsed before
     scoring.
   - Exact within stated model: sums every feasible fragment in log space (no
     seed truncation, no fitted abundance/indel parameters). Ordinary
     floating-point arithmetic, **not exact real arithmetic**.
   - The public catalogue text states these fixed constants and the
     ≤1,000-pair common sample. Retained signed snapshots carrying an
     earlier exact wording revision remain readable through exact
     per-family vintage admission, never a mixture; new publications
     carry the current text.
   - Budget refusal is explicit (`budget_exceeded`, value `null`), never zero.

2. **Abundance-fitted mixture** (`abundance_fitted_mean_pair_nll`, nats/pair, lower).
   - Fits nonnegative contig weights on the simplex over exact per-pair marginals
     (same frozen emission/noise model). Reports a numerical simplex-gradient
     objective-gap certificate (tolerance-bounded), **not exact-real arithmetic**.
     Uncertified fits are unavailable, not zero.

3. **Abundance cross-fitted held-out score**
   (`abundance_cross_fitted_mean_pair_nll`, nats/pair, lower).
   - Round-robin: each pair scored with weights fitted without its fold.
     Distinct from fitted in-sample value. **Not a held-out assembly test** (the
     assembly itself may have used the reads).

4. **Same-model uniform-weight score**
   (`abundance_uniform_mean_pair_nll`, nats/pair, lower).
   - Fixed equal weights over the distinct viable components under the
     abundance model above; nothing is fitted, so no fit certificate is
     needed and a completed calculation publishes it even when the fitted
     value is uncertified. It is the bound the fitted value must not exceed.
     With no components it is the pure-noise value. The proof family
     publishes it as a metric alongside the fitted values, and it is also
     exposed through the stage-policy snapshot slot below.

A separate **experimental** insert-bin analysis
(`benchmarks/read_metrics_insert_crossfit.py`) fits contig and insert-bin
weights by cross-fitted MAP EM. It is not one of the published families
above, is never published as an arm score, and carries no stage identity or
signed provenance; see
[the insert-bin contract](read-metrics-insert-likelihood.md). Its values are
NLL upper bounds under seed truncation and are not comparable with the
exact or abundance values.

## Common semantics

- Denominator: all sampled original pairs in the common deterministic bottom-k
  sample (at most `max_pairs`, default 1000). Stages share the same sample.
- Missing/unavailable: `null` when source missing/unverified, no sampled pairs,
  computation budget exceeded, or (cross-fit) fewer than two pairs / uncertified
  fold fit. The uniform-weight value is the one exception: fixed weights need
  no fit certificate, so it is missing only for absent, refused or no-pair
  evidence (a derived empty-assembly evaluator value additionally needs the
  fit certificate or the cross-fitted corroboration). Missing is distinct
  from zero.
- No-reads: explicit `no_reads`/`null` value, never zero.
- Empty/nonviable assembly with reads: pure-noise model (measured), not missing.
- Direction: lower is better (negative log likelihood / NLL).
- Units: nats per pair.
- Provenance: proof objects bind source digest, stage, config, sampling,
  implementation hash, cell/matrix budget, and pair count; schema/policy pinned
  in code (`read_metrics_exact_factorized` / `read_metrics_abundance_mle` and
  `assembler_bench.exact_likelihood` / `abundance_likelihood`).
- No patient/identifiable data; bounded memory/compute by explicit budgets.

## Stage-policy snapshot extension

`benchmarks/read_metrics_stage_policy.py` exposes the exact fixed-prior
value as one more additive snapshot extension. The frozen v1 `SNAPSHOT_KEYS`,
the v2 k-mer, continuity and paired-consistency mappings, the publication
proof schemas and the collector code identity are unchanged: the exact key
lives in `V2_LIKELIHOOD_SNAPSHOT_KEYS` (`exact_mean_pair_nll`) and is only
emitted when a caller asks for
`snapshot_values(..., include_v2_likelihood=True)` (or calls
`v2_likelihood_snapshot_values` directly). The display name is the existing
`covered_exact_mean_pair_nll` / `uncovered_exact_mean_pair_nll` catalogue and
website key; the same value already published from the exact likelihood
proof family.

Evidence is either the exact evaluator report
(`benchmarks/read_metrics_exact_factorized.py`) or its Otto-signed
publication proof payload, carried under a record's optional
`v2_likelihood` key. The scientific payload is revalidated here: canonical
configuration, nonnegative counts, explicit exact and seeded statuses, a
value only for a completed exact calculation inside its cell budget, a
budget refusal with no numeric fallback, no-reads only with an empty pair
denominator, and the seeded value remaining an upper bound on the exact one
when both are available. A retry proof must reconstruct the exact prior
refusal it upgraded. Proof-family provenance fields (schema name, binding
digest, implementation pins) are ignored here exactly as the v1 snapshot
ignores collector provenance; the owning proof family validates them. A
claimed qualification is rejected.

A present report must share the v1 pair denominator, and all stages must
share one denominator. An absent artifact (old snapshot, stage without
likelihood evidence, unavailable stage) maps to `None`, never zero; a
measured value of zero stays `0.0`; a budget refusal or no-reads result is
`None`. The unit is nats per pair and the direction is lower (better).
`describe_v2_likelihood_policy` records the schema, policy, model,
missingness and limitations. This is a diagnostic extension, not a gate or
composite, and `proof_snapshot_values` remains v1-only. The
abundance-fitted and cross-fitted mixture values are a separate model
family wired only through the abundance slot below, not into this slot.

No benchmark arm was executed or rerun for this wiring: validation is the
deterministic synthetic fixture suite in
`benchmarks/test_read_metrics_stage_v2_likelihood_wiring.py` (present
likelihood, proof/report equivalence, budget retry, absent evidence,
no reads, budget refusal, measured zero, empty assembly, denominator and
shape refusals, malformed evidence, catalogue/website agreement and
backward-compatible mappings). These fixtures do not establish cohort
behavior; no PX arm was measured and no qualification rule changed.

## Abundance-likelihood snapshot extension

The same stage-policy module exposes the abundance-fitted, cross-fitted
and same-model uniform-weight mixture values as a separate additive
extension. The frozen v1 mapping, every existing v2 mapping and the
fixed-prior slot above are unchanged and byte-identical by default: the
fitted keys live in `V2_ABUNDANCE_LIKELIHOOD_SNAPSHOT_KEYS`
(`abundance_fitted_mean_pair_nll`, `abundance_cross_fitted_mean_pair_nll`,
`abundance_uniform_mean_pair_nll`) and are only emitted when a caller asks
for `snapshot_values(..., include_v2_abundance_likelihood=True)` (or calls
`v2_abundance_likelihood_snapshot_values` directly). The display names are
the existing `covered_`/`uncovered_` abundance catalogue and website keys
published from the abundance proof family; pinning that single tuple to
`abundance_likelihood.FIT`/`HELD`/`UNIFORM` is asserted by test. The
uniform key is derived at this boundary from the already-validated
proof/evaluator uniform fields, exactly as the proof family publishes it.
Reports and signed snapshots published before the uniform key was a
catalogue metric remain readable: retained reports may lack exactly the
uniform entries (any present uniform value must still match its proof,
and re-publication upgrades them from the proof), and the snapshot
validator admits the exact prior-uniform catalogue, never a partial mix.

Evidence is either the abundance evaluator report
(`benchmarks/read_metrics_abundance_mle.py`) or its publication proof
payload — primary, cross-fit completion or fit completion — carried under
a record's optional `v2_abundance_likelihood` key. The scientific payload
is revalidated here: canonical configuration, a fixed (never fitted)
noise fraction, refusal of any qualification claim, pair/component/matrix
identities and reported budgets, explicit convergence flags with
simplex-gradient gap certificates at most `1e-6` total nats, a fitted
value that never exceeds the same-model uniform-weight value, fold
coverage and total/mean identities for the cross-fit, and status/value
combinations in which refusals (`no_reads`, `matrix_exceeded`,
`budget_exceeded`) and uncertified fits carry no fitted numbers (the
uniform-weight value, which needs no fit, is the snapshot exception noted
below). A completion
payload must satisfy the proof family's own completion predicate —
immutable prior, reviewed implementation transition, every carried field
preserved — and both prior and completion must revalidate as primary
proofs; a cross-fit completion may only add the held-out value to an
unchanged fitted value, and a fit completion may only recover a
previously uncertified fit. Proof-family provenance fields (binding
digest) are shape-checked and otherwise ignored exactly as the other v2
extensions ignore collector provenance; the owning proof family validates
them against the v1 source at the publication boundary.

Present evidence must share the v1 pair denominator, and all stages must
share one denominator. An absent artifact, a budget/matrix refusal, an
uncertified fit, or a cross-fit with fewer than two pairs or any
uncertified training fold maps the affected key to `None`, never zero; a
measured value of zero stays `0.0`. The uniform-weight key follows the
completed calculation rather than the fit: an uncertified fit still
publishes it (fixed weights need no certificate), while absences,
refusals and no-pair evidence keep it `None`. A completion payload must
also preserve the uniform value exactly, as it must the fitted value. All
units are nats per pair and the direction is lower (better).
`describe_v2_abundance_likelihood_policy`
records the schema, policy, model, missingness and limitations. Cross-fitting
holds out mixture weights, not the assembly (which may have used every
read), and the seeded fixed-prior upper bound belongs to a different
mixture: it is not a bound on, and must not be compared with, these
values. This is a diagnostic extension, not a gate or composite, and
`proof_snapshot_values` remains v1-only.

No benchmark arm was executed or rerun for this wiring either: validation
is the deterministic synthetic fixture suite in
`benchmarks/test_read_metrics_stage_v2_abundance_likelihood_wiring.py`
(present abundance values including the uniform-weight value,
report/proof/completion equivalence, absent evidence, empty assembly,
no reads, one pair, budget/matrix refusals, uncertified fits with the
uniform value still published, measured zero, substitution, foreign
reads, duplicate/reverse-complement collapse, an extraneous contig
fitted to zero weight while its uniform value stays strictly worse,
denominator and shape refusals, malformed proofs and reports including
uniform tampering, catalogue/website agreement for all three abundance
keys, backward-compatible mappings, and retained-report/catalogue
transition fixtures proving snapshots without the uniform key stay
readable while partial mixes are refused).
These fixtures do not establish cohort behavior; no qualification rule
changed.

## Deterministic fixture coverage

`benchmarks/test_read_metrics_likelihood_policy_surface.py` pins: perfect
sequence, substitution, deletion, false join, repeats, fragmented contigs,
reverse-complement duplicate (not rewarded), unmapped/foreign reads, ambiguous
bases, low depth (one pair), two-variant support, duplicate-contig mass, no
reads (absent), and budget refusal (explicit, not zero). Synthetic only.
