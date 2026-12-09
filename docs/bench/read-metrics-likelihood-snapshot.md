# V2 likelihood snapshot slot (opt-in diagnostic)

Independent reference-independent diagnostics only. These are **not**
qualification gates, not a composite score, and not P0/P1/PX policy inputs.
They do not replace frozen v1 read metrics, k-mer support, continuity, or
paired-read consistency.

## Slot

- Record slot: `"v2_likelihood"` on each covered/uncovered stage record.
- Flag: `include_v2_likelihood=False` by default; every earlier mapping
  (v1, v2 k-mer, v2 continuity, v2 paired-consistency) stays byte-identical
  unless the flag is set.
- Evidence bundle: `{"exact": exact_report_or_None,
  "abundance": abundance_report_or_None}` plus optional `"sampling"` and
  ignored proof provenance (binding digests, implementation pins).
- Keys: `exact_mean_pair_nll`, `abundance_fitted_mean_pair_nll`,
  `abundance_cross_fitted_mean_pair_nll`; snapshot keys are
  `{stage}_{key}` for `covered`/`uncovered`.
- Missing (absent bundle, no pairs, budget refusal, uncertified fit) is
  `null`, never zero.

## Model families (not directly comparable)

1. **Exact fixed-prior pair marginal** (`exact_mean_pair_nll`, nats/pair,
   lower). Uniform viable distinct contig, fragment and strand prior;
   quality-dependent substitution errors (Q clamped to [2,60]; `N` observed
   bases marginalized; ambiguous expected bases emit uniform ACGT); fixed 1%
   independent uniform noise for unmapped/foreign pairs. Empty/nonviable
   assemblies use pure noise. Exact reverse-complement duplicates are
   collapsed before scoring and earn no reward. Exact within the stated
   model (every feasible fragment summed in log space; ordinary
   floating-point arithmetic, **not exact real arithmetic**).
2. **Abundance-fitted mixture** (`abundance_fitted_mean_pair_nll`,
   nats/pair, lower). Nonnegative simplex weights on the same per-pair
   marginals; numerical global objective gap certificate
   (tolerance-bounded), **not exact-real arithmetic**. Uncertified fits are
   unavailable, not zero. Empty assemblies with reads fall back to the
   pure-noise measurement via the no-component path.
3. **Abundance cross-fitted held-out score**
   (`abundance_cross_fitted_mean_pair_nll`, nats/pair, lower).
   Round-robin: each pair scored with weights fitted without its fold.
   **Not a held-out assembly test** (the assembly itself may have used the
   reads). Requires at least two pairs and all training folds certified.

## Common semantics

- Denominator: all sampled original pairs in the common deterministic
  bottom-k sample (at most `max_pairs`, default 1000). Both sub-reports must
  share one pair count, and stages must share the v1 pair denominator.
- Config: both sub-reports carry canonical `Config`; they must agree with
  each other. Top-level `config`/`pairs`/`counts`/`values` proof fields, when
  present, must agree with the derived values.
- No-reads: explicit `no_reads`/`null`, never zero.
- Direction: lower is better (negative log likelihood). Units: nats per pair.
- Provenance: exact schema `read-metrics-exact-factorized-experimental-v1`;
  abundance schema `read-metrics-abundance-mle-experimental-v1`; configs,
  sampling, cell/matrix budgets and pair counts are bound in the reports.
- No patient/identifiable data; bounded memory/compute by explicit budgets.

## Fixtures

`benchmarks/test_read_metrics_stage_v2_likelihood_wiring.py` pins: perfect,
substitution, deletion, false join, fragments, repeats, duplicate contigs
(not rewarded), two variants, low depth (one pair, cross-fit unavailable),
reverse complement, unmapped/foreign, ambiguous bases, empty assembly
(pure noise), no reads (absent), budget refusal and uncertified fit
(explicit `null`). Synthetic only.
