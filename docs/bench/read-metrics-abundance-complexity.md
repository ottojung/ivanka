# Abundance fit-complexity diagnostics (2026-12-10)

Diagnostic-only increment for the recorded remaining item "abundance fitted
ranking/penalty". It reads the complexity of the in-sample fitted abundance
mixture and publishes it separately. It chooses **no** penalty, changes **no**
ranking, threshold, gate or composite, and does not resolve the Founder policy
question about demoting or penalising the fitted likelihood.

## Definitions

Input: one abundance evaluator report
(`benchmarks/read_metrics_abundance_mle.py`) for the final whole-seed MAX
MiCall consensus at one stage, on the common deterministic bottom-k sample of
at most 1,000 original pairs. The report's own canonical configuration and
pair/component/matrix identities are revalidated; a claimed qualification or
a fitted noise fraction is rejected.

| Value | Unit | Direction | Definition | Denominator |
|---|---|---|---|---|
| `abundance_fitted_support_size` | count | informational | number of mixture components whose fitted weight exceeds `1e-8` | none; describes the fitted weight vector |
| `abundance_fitted_effective_components` | count | informational | `exp(Shannon entropy of the fitted weights)`: the effective number of contributing components | none; describes the fitted weight vector |

`effective_components` is `1` for a single-component fit and `c` for equal
weights over `c` components. Neither value is a penalty, a ranking key, a
gate or an input to a composite. A lower support size is simpler but not
automatically better.

## Missing, empty and ambiguous cases

Missing is never zero:

* No sampled pairs: both values are unavailable (`None`), never zero.
* A report whose pair denominator differs from the v1 final-stage sample
  (including a no-pairs report beside a measured stage) is refused with an
  error, never mapped to `None`: every stage must describe the same
  original-pair sample.
* An uncertified fit (simplex-gradient gap above `1e-6` total nats, or no
  certificate) is unavailable: the complexity of a non-optimal point is not
  published as if it were the optimum.
* Absent artifact: the caller passes no report and the stage mapping returns
  `None` for both values.
* An assembly with no component has a **measured** structural zero:
  support size `0` and effective components `0`. This is not a failed fit.
* A fitted mixture with components always has support size at least `1`.
* Ambiguous assembly bases are handled by the evaluator exactly as before;
  this readback adds no sequence interpretation.

## Provenance, versioning and configuration

* Schema `read-metrics-abundance-complexity-v1`, policy
  `abundance-fit-complexity-diagnostic-v1`.
* The values are read from the evaluator's own fit summary. The report is
  **not** a signed publication proof, and the abundance proof family does not
  bind these values, so they carry no publication provenance. They are never
  merged into the signed publication catalogue.
* Configuration is the report's canonical `Config`; the two values inherit
  the evaluator's `k`, quality, insert, noise and sampling settings.
* Minimum read support: the fitted mixture's own pair sample and a certified
  simplex-gradient gap of at most `1e-6` total nats. No new read-count
  threshold is introduced, and no existing threshold changes.

## Integration

`benchmarks/read_metrics_stage_policy.py` exposes
`abundance_complexity_values({stage: report-or-None}, reference_pairs=None)`,
which returns `{stage_<key>: value-or-None}` for covered and uncovered final
stages. Every present report must share one pair denominator, because every
stage scores the identical original-pair sample; when `reference_pairs` is
given, present reports must also share that final-stage denominator. The
snapshot/display path consumes it through
`snapshot_values(..., include_abundance_complexity=True)`: each stage record's
optional `abundance_complexity` slot carries one abundance evaluator report
(or is absent), the flag defaults off so every existing snapshot mapping is
byte-identical, and the v1 pair denominator is the cross-check. An absent
artifact is `None`, never zero; a measured zero stays zero and an uncertified
fit is `None`. `describe_abundance_complexity_policy()` records units,
direction, missingness, the snapshot wiring and the unauthenticated
provenance. `benchmarks/assembler_bench/metric_catalog_abundance_complexity.py`
is the standalone catalogue, and the website carries human-readable entries
for both stages. The keys have no category entry, so the ranking surface
ignores them.

## Native diagnostic parity

`native_diagnostic_values(..., include_abundance_complexity=True)` exposes
the same two values with a `native_` prefix for caller-declared native
contigs, matching the final-stage mapping. The native record carries the same
optional `abundance_complexity` slot; its pair denominator must agree with the
shared original-pair sample (and with `reference_pairs` when supplied),
otherwise the comparison is refused rather than silently mixing samples. An
unavailable native record may not carry complexity evidence, an absent report
maps to `None`, and a measured zero stays zero. The native catalogue
(`benchmarks/assembler_bench/metric_catalog_native.py`) defines the same
`native_` keys, and the website carries descriptions for them. Native
provenance is unauthenticated and
diagnostic-only: these values are never merged into the signed snapshot and
change no policy, penalty or ranking.

## Limitations

* The fitted point is in-sample and optimistic by construction; the
  cross-fitted likelihood is the held-out-weight counterpart, and neither is
  a held-out assembly test.
* Support size depends on the evaluator's documented `1e-8` positive-weight
  cutoff. Effective components is a weight-concentration summary, not a
  model-selection criterion.
* These diagnostics do not test whether the extra components are real
  biological variants, sequencing-error artifacts or noise; they only record
  how concentrated the fitted weights are.
* A complexity penalty or demotion of the fitted ranking key remains a
  Founder policy/science decision. This document records the evidence, not a
  decision.

## Fixtures

`benchmarks/test_read_metrics_abundance_complexity.py` (deterministic,
synthetic only) covers a perfect single component, reverse-complement and
duplicate contig collapse, an extraneous contig that receives negligible
weight, two genuinely supported variants, an empty assembly (measured zero),
no sampled pairs (missing), low depth, uncertified fits, tampered summaries,
shared and mixed stage denominators, absent stages, the opt-in snapshot
wiring with its v1 denominator cross-check and fail-closed cases,
catalogue/website agreement and signed-catalogue disjointness, and the
native mapping (opt-in, absent-is-missing, measured zero, uncertified and
no-pairs missingness, unavailable-record refusal, mixed-denominator
refusal, native catalogue/website parity). No cohort arm was run or rerun.
