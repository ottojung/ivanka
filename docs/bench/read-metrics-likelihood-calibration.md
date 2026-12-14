# Synthetic ground-truth calibration of the likelihood metrics (2026-12-13)

Bounded, synthetic-only evidence for the two reference-independent likelihood
families - the exact fixed-prior pair marginal and the abundance-weighted
mixture. It complements
[the support-metric calibration](../bench/read-metrics-rigor-audit-20261209.md)
(k-mer, continuity and paired consistency) with the same idea: known truth
constructs assembly controls, and the metrics are scored on truth and on
deterministic damages of it rather than only on hand-written fixtures.

Nothing here is a gate, a threshold, a ranking change or a composite. The
calibration chooses no policy and claims no qualification.

## Method

`benchmarks/read_metrics_likelihood_calibration.py` takes one synthetic case
directory (`reads/R1.fastq.gz`, `reads/R2.fastq.gz`,
`hidden-truth/haplotypes.fasta`) and the common original-pair sample of the
case - the same bottom-k sample every assembler would see, never
assembler-selected reads. For each truth-derived control it runs:

* `benchmarks.read_metrics_exact_factorized.evaluate` with the seeded
  comparison disabled, so the exact fixed-prior pair marginal is the only
  likelihood value read;
* `benchmarks.read_metrics_abundance_mle.evaluate`, which fits per-contig
  abundance weights with the fixed 1% noise component and reports the
  certified in-sample fit, the same-model uniform-weight value and the
  held-out cross-fitted value.

Both values are read through the publication boundary
(`benchmarks/read_metrics_stage_policy._v2_likelihood_report` and
`_v2_abundance_likelihood_report`). The retained unit is therefore the mean
pair negative log likelihood (NLL) in nats per sampled original pair, with
direction **lower is better** for every key. A missing or refused value is
`None`, never zero.

The controls are the shared ones from the support calibration:
`truth`, `reverse_complement`, `duplicate_rc`, `fragmented` (two overlapping
halves), `deletion_10pct`, `substitution_1pct`, and `one_variant` when truth
has more than one sequence. One `extra_random_contig` is appended as an
additional control because the Founder text explicitly asks that an
arbitrary extra contig not be rewarded.

## What is checked, and what is only recorded

The report separates guaranteed relations from directional observations.

Guaranteed checks (`checks`), each a boolean or `None` when unavailable:

| Check | Why it holds |
|---|---|
| `reverse_complement_exact` | Contigs are canonicalised; every value and the component count must be identical to truth. |
| `duplicate_rc_exact` | An exact reverse-complement copy collapses to one component; nothing may change. |
| `fitted_not_worse_than_uniform` | Uniform weights are one feasible point of the fit, so fitted NLL <= uniform NLL (within the publication boundary's 1e-8 tolerance). |

Directional observations (`observed`), recorded with the raw values but not
claimed as theorems: a deletion or substitution usually looks worse, a
fragmented assembly usually raises the held-out NLL, dropping a variant
usually cannot help, and an unrelated extra contig usually cannot help
(`extra_contig_uniform_not_better`). That last one is *not* a theorem:
spreading uniform weight over one more component dilutes, but the extra
component's own emission can outweigh the dilution - when the reads actually
came from the extra contig, its uniform value improves (pinned by a test).
A finite sample can reverse any of these, and the report
keeps the outcome instead of treating a reversal as a failure. This is
deliberate: the likelihood measures read support under a documented
generative model, not base correctness or truth rank.

## Missing, empty and ambiguous cases

* No sampled pairs: the exact status is `no_reads` with `None`; the
  abundance publication adapter maps its zero-pair calculation to `None` for
  every value. Never a measured zero.
* Empty assembly with reads: the exact value is the pure-noise NLL; the
  abundance fit has zero components and its fitted value is the same pure
  noise. The adapter maps the undefined uniform value to that same number, as
  the five-metric contract already pins.
* Ambiguous bases: handled exactly as the evaluators document (observed `N`
  is marginalised; the assembly reader translates ambiguity). The calibration
  adds no new ambiguity rule.
* Absent assembly artifact: the bounded FASTA reader refuses rather than
  truncating, so it is not an empty assembly.

## Minimum read support

The likelihood families have no `min_pairs` reliability threshold: one
sampled pair is enough for a defined mean, and the abundance cross-fit needs
at least two pairs to form folds. The calibration records the sampled and
original pair counts, uses the production `Config` except for the explicit
bounded `--max-pairs`, and reports the configuration fields that affect the
model (`k`, `min_q`, `min_pairs`, insert bounds, `max_pairs`,
`max_assembly_bases`, `adapter_trim_min`).

## Bounded resources and provenance

The evaluators keep their documented cell and matrix budgets; a run that
exceeds the exact cell budget refuses explicitly instead of truncating. The
CLI retains only aggregate values and counts per control: no read names,
sequences, qualities, paths or individual placements. The report carries the
schema-free calibration name, the case directory leaf name (the deliberate
label for the evidence row; no sample or read identity is retained beyond
it), the sampled/original pair counts, the configuration subset and the
limitations string. It is analysis evidence, not a proof, and never enters
the signed publication snapshot.

## Retained-case pilot (2026-12-13)

Four retained synthetic cases were scored at 10 sampled original pairs each
(the abundance matrix budget, not a policy, bounds the sample size for
10 kb truth with a 700 nt insert range). These are aggregate values only.

| Case | truth exact / fitted / held-out | fragmented exact / fitted / held-out | extra-contig exact / fitted / uniform |
|---|---|---|---|
| `ultradeep-s003` | 19.0790 / 19.0790 / 19.0790 | 19.0709 / 19.0508 / 19.2224 | 19.7721 / 19.0790 / 19.7721 |
| `equal_strains-s000` | 22.7128 / 22.6927 / 22.8644 | 22.7047 / 22.4867 / 54.3443 | 23.1183 / 22.6927 / 23.1183 |
| `low_depth-s007` | 18.1790 / 18.1790 / 18.1790 | 18.1709 / 18.1508 / 18.3225 | 18.8722 / 18.1790 / 18.8722 |
| `tandem_repeat-s003` | 66.6741 / 66.6741 / 66.6741 | 66.6659 / 66.5836 / 66.6630 | 67.3672 / 66.6741 / 67.3672 |

Observations from those rows, none of them a policy claim:

* Every guaranteed check held on every case: reverse-complement and exact
  duplicate equality, and fitted no worse than uniform.
* The extra random contig never improved the fitted value (it stayed exactly
  equal, with the extra component given zero weight) while it always worsened
  the uniform and fixed-prior values in these cases. That is an observation,
  not a guarantee - a contig the reads actually came from would improve the
  uniform value - but an arbitrary unrelated contig is not rewarded here.
* A 10% internal deletion *improved* the NLL in two cases (`ultradeep-s003`
  19.0790 -> 18.9680 and `equal_strains` 22.7128 -> 22.6018) because the
  removed sequence carried little or no read support and the assembly got
  shorter. In the other two cases it was much worse. The likelihood is not a
  length or truth penalty.
* Fragmentation slightly improved the in-sample values in all four cases but
  raised the held-out value in three of four (dramatically for
  `equal_strains`, 22.8644 -> 54.3443). The cross-fitted value is the honest
  overfitting control; the in-sample fit alone is not.

## Limitations

* The sample is finite and deterministic; no interval is claimed.
* Controls are homologous damages of the generating sequences, not
  independent assemblies or a hold-out corpus.
* The fixed-prior and abundance models differ by construction; their values
  are not interchangeable and are never combined.
* Both families measure read support, not base correctness. A short or
  fragmented assembly can score better, as recorded above.
* One host, four synthetic cases, ten pairs each. This is not cohort
  behaviour and establishes no ranking between assemblers or metrics.

## Reproduce

```sh
PYTHONPATH=.:benchmarks python3 -m benchmarks.read_metrics_likelihood_calibration \
  --max-pairs 10 /path/to/synthetic-case
```

Run the focused tests with:

```sh
PYTHONPATH=.:benchmarks python3 -m unittest \
  benchmarks.test_read_metrics_likelihood_calibration
```
