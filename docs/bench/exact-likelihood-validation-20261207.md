# Exact fixed-prior likelihood diagnostics: validation record

This record documents the exactness scope, model assumptions, independent
review and validation evidence for `covered_exact_mean_pair_nll` and
`uncovered_exact_mean_pair_nll` under policy
`exact-fixed-prior-pair-marginal-v1`. They are additive read-agreement
diagnostics in nats per original read pair, lower is better. They are not an
alignment score, a composite score, or a qualification input, and they do not
change the frozen MiCall base, assembly execution or scheduling.

## Model

The evaluator keeps the frozen oracle's finite substitution-only model. For a
sampled original read pair with mate lengths a and b:

- Every assembly sequence is upper-cased, IUPAC ambiguity is mapped to N,
  only ACGTN is accepted, and the total assembly length is bounded. Empty
  contigs are dropped. Each sequence is collapsed to its canonical strand and
  de-duplicated.
- Each distinct sequence with at least one feasible inward fragment gets
  prior mass 1/(2 n V): V is the number of such sequences, n its feasible
  fragments, and 2 the two orientations. Insert lengths are uniform over
  [max(a,b,insert_min), min(length,insert_max)]; starts are uniform over
  feasible positions. Overlapping mates are included.
- Emission is per observed non-N base: 1-e for a match, e/3 otherwise, with
  e = 10^(-clip(Phred,2,60)/10). Observed N contributes no factor; expected
  N contributes 1/4 per observed base. There are no indels.
- The assembly component is mixed with a fixed 1% noise component,
  (1/4)^(observed non-N bases). The value is max(0, -log mixture), averaged
  over the deterministically sampled pairs (bottom-k by hashed pair identity,
  at most 1,000 pairs, shared by every assembler of a sample).

## What is exact, and what is approximate

Exact: for each sampled pair the sum covers every feasible fragment, both
orientations and every viable distinct sequence, with no seed truncation or
candidate pruning. The log-space range sum is a complete reordering of that
sum, not an approximation. The per-pair marginal is exact under the model.

Approximate or limited, explicitly:

1. The 1,000-pair bottom-k sample is a subsample of the full read set; the
   published value is not the full-data likelihood. Its uncertainty is not
   attached to each published arm (see below).
2. Arithmetic is IEEE double precision, not exact real arithmetic.
3. The model is substitution-only: no indel or structural error model, no
   read-mapping step, no explicit unmapped-read component beyond the fixed
   noise mixture, no base-context bias.
4. The prior is uniform over distinct viable sequences with uniform
   fragments and strands. It is not a fitted abundance mixture. A separate
   experimental abundance-MLE model exists but is not adopted.
5. The 1% noise fraction is fixed, not estimated.
6. Phred qualities are clipped to [2,60]; observed N bases carry no
   information.
7. Terminal standard-adapter prefixes are trimmed by a fixed exact-prefix
   heuristic (minimum 12 nt).
8. Canonical de-duplication means duplicate contigs add no reward, but the
   uniform contig prior is sensitive to fragmentation and coverage.
9. A 20-billion charged-cell allowance per stage is a hard policy: exceeding
   it yields status `budget_exceeded` and no numeric value. Missing is not
   zero.
10. The score is not the probability that an assembly is correct, and values
    are not comparable across samples or read sets.

## Conventions that are easy to misread

- **Clamp.** The reported value is `max(0, -log mixture)`. Under the
  observed-N marginalization the mixture can reach 1 only for an all-N read
  pair, so the clamp is a rounding guard rather than a model term; it creates
  a flat zero region for that degenerate observation.
- **Pure-noise branch.** When no contig has a feasible fragment the code
  reports the pure-noise value `k log 4` for k observed non-N bases. This is
  the noise model on its own, not the 1% noise component of the stated
  mixture, which would be `k log 4 - log(0.01)`, i.e. 4.605 nats higher. The
  convention is inherited from the frozen oracle and creates a 4.605-nat
  discontinuity when the first fragment becomes feasible. It is a
  convention, not a hidden approximation of the placement sum.
- **Not normalized as a probability.** Because observed N bases receive
  probability 1, the score is a penalized agreement score rather than a
  normalized probability over ACGTN observations.
- **Palindromic sequences** enter once per orientation with identical terms,
  matching the `2n` orientation denominator, so the value is unchanged.

## Sampling uncertainty

The mean is over at most 1,000 of the original pairs. Per-pair NLL is
heavy-tailed, so small differences between arms are not resolvable. One
authenticated arm (R025/Minia, covered; 1,000 of 3,374 original pairs) was
measured pair by pair: mean 117.35 nats/pair, per-pair standard deviation
145.85, finite-population-corrected standard error 3.87 nats/pair, median
55.37, 99th percentile 700.52. The standard error is therefore several
nats/pair, not a fraction of one. Differences of a few nats/pair between
assemblers (for example the reported 0.36 and 2.05 reversals) are within
sampling error and must not be read as assembler differences. This is one
arm; each sample has its own pair count and NLL spread.

## Validation

- Canonical Python suite on main 228ead1: 1,083 tests OK in 66.4 s with the
  CI-equivalent Python 3.13 environment.
- Targeted exact/oracle/description suites: 40 tests OK in 1.7 s.
- Rust: default rustfmt check clean; `cargo test --locked --all-targets`
  156 + 51 + 6 passed; clippy with the CI deny set passed.
- Ruff CI subset clean; website image-version-selection Node test passed.
- Independent reviewer, with its own brute-force oracle, exact rational
  probability-space oracle and exhaustive boundary grid: about 38,500
  per-pair comparisons, maximum absolute discrepancy 7.1e-15 nats, zero
  mismatches. `fragment_count` matched direct fragment enumeration in all
  37,911 boundary cases (reads longer than the contig, insert range above the
  contig length, equal insert bounds, overlapping mates).
- Durable private stage-proof cache: 76 owner-only, digest-verified files
  (73 measured, 3 budget refusals). Independently recomputing every binding
  from a signed benchmark-data snapshot and revalidating every proof found no
  unbound, mutable or approximate entry.
- The signed snapshot publishes all 76 stage proofs across 38 arms; numeric
  values appear only for the 73 measured stages. The three refusals charge
  more than the budget and publish no value.
- Consecutive signed snapshots: exact stage values 60 -> 76 with none changed
  or removed, and no non-exact score, failure, diagnostic or row field
  changed. Applying the cache to a snapshot changes zero pre-existing metric
  values.
- Bounded real-data repeat: one authenticated arm (R025/Minia, both stages)
  was rebound from the signed snapshot and recomputed twice in a separate
  private cache; both proofs are byte-identical to the durable entries.
  This is a deterministic repeat with full source re-binding, not a second
  independent implementation; implementation independence is evidenced by
  the reviewer's separately written oracles and the repository's oracle
  tests.
- The publication opt-in is one explicit cache argument in the neutral
  publisher script, syntax-checked, with the previous script retained.

## Independent review

Verdict: **approve with conditions**; no blocker and no major implementation
defect. The reviewer re-derived the factorization, proved the mate-2 emission
identity, and found the denominator equal to the enumerated fragment count.
Conditions and their resolution:

1. Document the clamp and the pure-noise convention. Done in the conventions
   section above; the behavior is retained because changing it would change
   published metric values and requires a new reviewed policy.
2. State sampling uncertainty. Done: measured example above, with the
   explicit warning that small differences are not interpretable.
3. Reword the double-readback claim. Done: it is described as a deterministic
   repeat with source re-binding.

Accepted or addressed nits: the public description now carries the
`Experimental` tag and the exact adapter wording, and the all-N saturation and
pure-noise offset are pinned by a dedicated test. Remaining: the proof binds
source hashes but not the Python/NumPy numeric environment, and the
charged-cell allowance is an accounting policy rather than a measured
operation count.

## Remaining limitations

- Cache coverage is partial: most real arms and all synthetic arms are not
  measured, and no cohort rerun is justified for a diagnostic.
- Three arms refuse one stage above the cell budget.
- Sampling uncertainty is calibrated on one arm only; per-arm standard
  errors are not published.
- The model limitations above remain even with complete cache coverage.
