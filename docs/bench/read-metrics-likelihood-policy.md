# Probabilistic likelihood diagnostics (policy surface)

Independent reference-independent diagnostics only. These are **not**
qualification gates, not a composite score, and not P0/P1/PX policy inputs.
They do not replace frozen v1 read metrics, k-mer support, continuity, or
paired-read consistency.

## Model families (not directly comparable)

1. **Exact fixed-prior pair marginal** (`exact_mean_pair_nll`, nats/pair, lower).
   - Generative model: uniform viable distinct contig, fragment and strand prior;
     observed read lengths conditioned on; quality-dependent substitution errors
     (Phred, Q clamped to [2,60]; `N` observed bases marginalized; ambiguous
     expected bases emit uniform ACGT); fixed 1% independent uniform noise
     component for unmapped/foreign pairs. Empty/nonviable assemblies use the
     pure-noise model. Exact reverse-complement duplicates are collapsed before
     scoring.
   - Exact within stated model: sums every feasible fragment in log space (no
     seed truncation, no fitted abundance/indel parameters). Ordinary
     floating-point arithmetic, **not exact real arithmetic**.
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

## Common semantics

- Denominator: all sampled original pairs in the common deterministic bottom-k
  sample (at most `max_pairs`, default 1000). Stages share the same sample.
- Missing/unavailable: `null` when source missing/unverified, no sampled pairs,
  computation budget exceeded, or (cross-fit) fewer than two pairs / uncertified
  fold fit. Missing is distinct from zero.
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
abundance-fitted and cross-fitted mixture values are separate model
families and are not wired into this slot.

No benchmark arm was executed or rerun for this wiring: validation is the
deterministic synthetic fixture suite in
`benchmarks/test_read_metrics_stage_v2_likelihood_wiring.py` (present
likelihood, proof/report equivalence, budget retry, absent evidence,
no reads, budget refusal, measured zero, empty assembly, denominator and
shape refusals, malformed evidence, catalogue/website agreement and
backward-compatible mappings). These fixtures do not establish cohort
behavior; no PX arm was measured and no qualification rule changed.

## Deterministic fixture coverage

`benchmarks/test_read_metrics_likelihood_policy_surface.py` pins: perfect
sequence, substitution, deletion, false join, repeats, fragmented contigs,
reverse-complement duplicate (not rewarded), unmapped/foreign reads, ambiguous
bases, low depth (one pair), two-variant support, duplicate-contig mass, no
reads (absent), and budget refusal (explicit, not zero). Synthetic only.
