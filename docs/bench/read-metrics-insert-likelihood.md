# Insert-bin likelihood analysis (experimental)

`benchmarks/read_metrics_insert_crossfit.py` is a bounded analysis of one
likelihood model variant. It is **not** a qualification metric, gate,
composite, threshold, ranking key or P0/P1/PX policy input. It has no stage
identity, no proof family and no signed-snapshot slot, and it is never
published as an arm score. It exists to measure the paired-fragment model
with a fitted categorical insert-length prior, which the published exact and
abundance likelihoods do not have.

## Generative model

For one sampled original pair of adapter-trimmed reads, a fragment is an
inward pair: the left mate starts at `s`, the reverse-complemented right mate
ends at `e`, and the insert `e + len(right) - s` lies inside the configured
inclusive range with the whole fragment inside one contig. The prior is
uniform over the two contig orientations and over every feasible
`(insert, start)` placement in its insert bin. Emission is the shared Phred
substitution model: qualities clamp to Q2-Q60, observed `N` bases carry no
information, ambiguous expected bases emit uniform ACGT, and reads with
symbols outside ACGTN are refused.

The configured insert range is partitioned into at most six near-equal
inclusive bins. A bin's component is its placement sum divided by twice its
placement count, so each bin is a sub-probability distribution. A fixed 1%
independent uniform component covers unmapped or foreign pairs and bins with
no feasible placement. The mixture is contig weights on the simplex times
bin weights on the simplex, plus the fixed noise fraction.

Two round-robin folds are assigned by sampled pair order. Contig weights and,
in the joint arm, bin weights are fitted by MAP EM under a symmetric
Dirichlet(2) prior on the training folds; a held-out pair is scored only by
the fit that excludes its fold. The abundance-only arm keeps bin weights
uniform. The uniform arm fits nothing.

## Values

Every value is a mean negative log likelihood in **nats per sampled original
pair**, direction **lower is better**, with denominator **all sampled
original pairs** in the shared deterministic bottom-k sample.

| Value | Definition |
|---|---|
| `uniform_nll_upper_bound` | Mixture with uniform contig and bin weights and the fixed noise fraction; with no component it is the pure-noise value. |
| `abundance_only_heldout_nll_upper_bound` | Cross-fitted held-out mean NLL with contig weights fitted on the other fold and bin weights fixed uniform. |
| `joint_heldout_nll_upper_bound` | Cross-fitted held-out mean NLL with both contig and bin weights fitted on the other fold. |

The values are **upper bounds** on the exact NLL of the stated model, because
seed truncation retains only placements with an exact non-ambiguous seed
block while normalizing by the full placement count. The bound can therefore
favour a contig with fewer exact seeds; it is a truncation artifact, not
biological evidence.

## Counts and status

| Count | Meaning |
|---|---|
| `pairs` | Sampled original pairs in the shared bottom-k sample, including unmapped, foreign and exact duplicate pairs. |
| `components` | Distinct non-empty canonical contig sequences. |
| `bins` | Fixed near-equal insert-range bins. |
| `folds` | Completed cross-fit folds: zero unless measured with a component, otherwise two. |

`measured` means the calculation completed and every value is finite.
`insufficient_pairs` means fewer than two sampled pairs; every value is
`None`. `budget_exceeded` means the cell or seeded-candidate budget refused;
every value is `None`. The report validates that a measured non-empty
assembly has exactly two folds whose held-out counts partition the sample,
that each fit's contig and bin weights are simplices, that the
abundance-only arm did not fit the bins, and that each held-out mean equals
the fold-weighted total divided by the pair count.

## Missing, empty and ambiguous cases

- Missing is `None`, never zero: fewer than two pairs, budget refusal, or no
  completed calculation.
- An empty or nonviable assembly with at least two pairs is measured as pure
  noise: all three values equal and the folds are empty.
- Exact duplicate contigs and exact reverse complements collapse to one
  canonical component. Exact duplicate read pairs stay in the denominator
  but contribute identical scores to the means.
- Ambiguous assembly bases are carried as `N` and emit uniform ACGT;
  ambiguous observed read bases are ignored by the emission.
- No minimum read support is chosen: one pair is insufficient, and there is
  no threshold, gate or ranking.

## Provenance, version and configuration

The report pins `read-metrics-insert-crossfit-experimental-v2`, a
`qualification_claim: false` marker, the complete `Config` as a canonical
mapping, and the exact bin partition derived from that configuration. It
carries no source digest, stage, sample identity or signed provenance; the
bounded analysis is reproducible from its inputs, not authenticated. Budgets
are `MAX_CONTIGS = 128`, `MAX_CELLS = 768000` and the configured
`seeded_candidate_budget`; the pair bound is `Config.max_pairs`.

## Limitations

- Seed truncation makes each value an NLL upper bound, not an exact
  likelihood; the bound can favour fewer-seed contigs.
- MAP EM under a Dirichlet(2) prior is not maximum likelihood; convergence is
  a maximum weight-change test, not an objective-gap certificate, and an
  unconverged fit is retained with `converged: false`.
- The noise fraction is fixed, never fitted.
- Two folds are assigned by pair order; cross-fitting holds out mixture
  weights, not the assembly, which may have used every read.
- Insert bins are a fixed partition, not an empirical insert distribution;
  bin weights are identified only up to the sampled placement support.
- The model is not comparable with the exact or abundance likelihood
  families: prior, mixture and fitting scheme differ.
- It is one bounded analysis, not a cohort run, and it changes no
  qualification policy.

## Deterministic fixtures

`benchmarks/test_read_metrics_insert_crossfit.py` pins the twelve Founder
cases: perfect sequence, substitutions, deletion, false join, fragments,
repeats, duplicates (contig and read pair), two variants, low depth (one
pair), reverse complement, unmapped reads, and absent artifacts. It also
pins bin partition and normalization, subnormalized components, fold
exclusion, every count/value/status tamper class, matrix refusals and the
self-contained `describe()` contract. Synthetic fixtures only; no cohort
rerun and no patient data.
