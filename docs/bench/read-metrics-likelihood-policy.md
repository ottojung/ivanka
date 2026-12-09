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

## Deterministic fixture coverage

`benchmarks/test_read_metrics_likelihood_policy_surface.py` pins: perfect
sequence, substitution, deletion, false join, repeats, fragmented contigs,
reverse-complement duplicate (not rewarded), unmapped/foreign reads, ambiguous
bases, low depth (one pair), two-variant support, duplicate-contig mass, no
reads (absent), and budget refusal (explicit, not zero). Synthetic only.
