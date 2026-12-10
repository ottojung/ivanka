# Experimental abundance-weight MLE over exact pair marginals

This is a diagnostic experiment, not a production metric, P0/P1
qualification result, or MiCall change. It reuses the frozen oracle
model (fixed noise fraction, read-length conditioning,
quality-dependent substitution emission, adapter handling,
reverse-complement duplicate collapse) and the exact range-sum
component marginals, but it is a **separate model** from the frozen
viable-uniform prior: it estimates nonnegative contig weights on the
simplex instead of mixing per-pair viable contigs uniformly. Scores
from the two models are not directly comparable, and no report claims
an improvement over the frozen prior.

Each component marginal is uniform over every feasible fragment
(either orientation, fragment lengths from `max(insert_min, longer
trimmed mate)` through `insert_max` and never beyond the contig,
every start), with Phred
substitution emission (qualities clamped to Q2–Q60), observed `N`
bases marginalised out, and exact terminal adapter prefixes of at
least 12 nt removed first. Reads containing symbols other than
`ACGTN` are refused fail-closed; assembly ambiguity codes are
normalised to `N`. The fitted mixture can assign an extraneous contig
zero weight, so the fitted value does not penalise extra sequence;
the fixed uniform weights do (pinned by a deterministic fixture).
A pairs-by-components matrix over the size limit is a distinct
matrix-size refusal returning no value, separate from the shared
emission cell-budget refusal.

## Length-conditioned normalization

Observed read lengths are conditioned upon. A component with no
feasible fragment for a pair's lengths emits the same normalized noise
distribution as the background on those lengths, rather than zero.
Zero probability for every possible read of the observed lengths would
be subnormalized conditional on the observed lengths. With this fallback the
per-pair mixture is normalized, the log likelihood stays concave in
the weights, and a pair no component can produce (or the empty
assembly) scores pure noise. Components that never admit a fragment
remain in the simplex; they contribute only noise.

## Objective, gap certificate, and cross-fit

The noise fraction stays fixed; only the weights are fitted. EM initializes the fit; safeguarded pairwise mass transfers with log-domain derivative bisection polish it, including boundary optima.
Concavity gives a mathematically defensible upper bound on the global
optimum from the simplex gradient: optimum − fitted ≤ max(grad) −
grad·w, reported in nats alongside the per-pair mean. This is a floating-point certificate, not an exact rational enclosure. If the gap is unrepresentable, the result is explicitly uncertified. The in-sample
fitted maximum is optimistic by construction, so a round-robin
cross-fit scores every held-out pair exactly once with weights fitted
without its fold. The fitted (in-sample) and cross-fitted
(out-of-sample) scores are reported as distinct values with different
score kinds.

## Bounds

The pairs-by-components matrix is bounded before any computation
(default 1,000,000 entries, fail-closed); the emission cell budget is
shared with the exact evaluator and a prefix is never reported.

Run the standalone evaluator with:

    PYTHONPATH=.:benchmarks python3 -m benchmarks.read_metrics_abundance_mle \
      --assembly ASSEMBLY_FASTA --reads1 ORIGINAL_R1 --reads2 ORIGINAL_R2 \
      --max-pairs 30

No new assembly runs are necessary. No benchmark launches, production
metric changes, or qualification claims.
