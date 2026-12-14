# Original-pair sample-size sensitivity of the abundance likelihood (2026-12-14)

Bounded, synthetic-only evidence for the abundance-weighted member of the
likelihood family. The support families already have
[the sample-size sensitivity contract](read-metrics-sampling-sensitivity.md);
that module explicitly excludes the abundance mixture because its cross-fit
fold assignment depends on sampled pair order and its fit has its own matrix
budget. This module supplies the missing evidence without choosing a sample
size.

Nothing here is a gate, a threshold, a ranking change or a composite. The
sensitivity chooses no policy and claims no qualification.

## Method

`benchmarks/read_metrics_abundance_sensitivity.py` takes an assembly, the
complete bottom-k original-pair sample in rank order, the source pair count
and a ladder of sample sizes. It re-runs the unchanged
`benchmarks.read_metrics_abundance_mle.evaluate` on the nested prefixes of
that one sample and reads every row through the ordinary publication boundary
(`benchmarks.read_metrics_stage_policy._v2_abundance_likelihood_report`).

Only `Config.max_pairs` differs between rows, and only as the sample bound
itself. The evaluator, its schema and its implementation digest are
untouched.

## Units, direction and denominator

The retained values are the three published abundance NLL keys:

| Value | Unit | Direction | Denominator |
|---|---|---|---|
| `abundance_fitted_mean_pair_nll` | nats / pair | lower is better | sampled original pairs |
| `abundance_cross_fitted_mean_pair_nll` | nats / pair | lower is better | sampled original pairs, each scored once from weights fitted without its round-robin fold |
| `abundance_uniform_mean_pair_nll` | nats / pair | lower is better | sampled original pairs |

The fitted value is the certified in-sample maximum and is optimistic by
construction. The cross-fitted value is its held-out counterpart. The uniform
value uses equal weights and needs no fit certificate. The three are never
combined into a composite.

## Missing, empty and ambiguous cases

* No sampled pairs: every value is `None` with status `no_reads`, never a
  measured zero.
* Fewer than two pairs (or one fold): only the cross-fitted value is `None`;
  the fitted and uniform values remain measured.
* Empty assembly with reads: the fit has zero components and the boundary
  maps the uniform value to the pure-noise value, as the five-metric contract
  already pins.
* Ambiguous bases: handled exactly as the evaluators document; this module
  adds no new ambiguity rule.
* Matrix budget refusal: the calculation raises and the ladder aborts; no
  row is invented and no refusal is reported as zero.

## Minimum read support

The abundance family has no `min_pairs` reliability threshold: one sampled
pair is enough for a defined mean, and the cross-fit needs at least two pairs
to form folds. The publication boundary pins the five-fold split, so the
module accepts only that split or one (no cross-fit). The report records the
sampled and original pair counts and the configuration fields that affect
the model.

## Provenance, version and configuration

Every row keeps the raw abundance evaluator report beside its boundary
mapping, so validation re-derives the mapping from the pinned evaluator
schema and re-checks the canonical configuration, the pair denominator, the
matrix budget and the fold count. The report records the effective and
requested ladders, the production size, the available and original pair
counts and an optional bottom-k sampling record. It carries no stage identity
and never enters the signed publication snapshot.

## Bounded resources

The matrix budget bounds the evaluated sample; the default ladder has four
sizes and at most 32 are accepted. Rows retain aggregate counts and values
only: no read names, sequences, qualities, paths or individual placements.

## Retained-case pilot (2026-12-14)

Four retained synthetic cases were scored at a ladder of 2, 5 and 10 sampled
original pairs, using the generating truth as the fixed assembly and the
common original-pair sample. These are aggregate values only.

| Case | Size | fitted | cross-fitted | uniform |
|---|---:|---:|---:|---:|
| `ultradeep-s003` | 2 | 16.483411 | 16.483411 | 16.483411 |
| | 5 | 19.267549 | 19.267549 | 19.267549 |
| | 10 | 19.078971 | 19.078971 | 19.078971 |
| `equal_strains-s000` | 2 | 17.046356 | 305.871777 | 17.046356 |
| | 5 | 19.949331 | 20.246726 | 19.969467 |
| | 10 | 22.692703 | 22.864375 | 22.712838 |
| `low_depth-s007` | 2 | 21.283176 | 21.283176 | 21.283176 |
| | 5 | 19.958091 | 19.958091 | 19.958091 |
| | 10 | 18.179016 | 18.179016 | 18.179016 |
| `tandem_repeat-s003` | 2 | 132.831582 | 132.831582 | 132.831582 |
| | 5 | 66.210241 | 66.210241 | 66.210241 |
| | 10 | 66.674061 | 66.674061 | 66.674061 |

Observations from those rows, none of them a policy claim:

* Every value was sample-size dependent in all four cases; no value was stable
  on this ladder.
* A single-component assembly has one feasible weight vector, so the fitted,
  cross-fitted and uniform values coincide exactly there. The two-variant
  `equal_strains` case is the only one that distinguishes them.
* The cross-fitted value is the least stable: with two pairs and two folds its
  folds train on one pair each, producing the 305.87 outlier on
  `equal_strains` while the in-sample value stays at 17.05. Small samples make
  the held-out value extremely fold-driven.
* The ordering across sizes is not monotone (`ultradeep-s003` 16.48 at two
  pairs, 19.27 at five, 19.08 at ten), so a smaller sample is not uniformly
  optimistic or pessimistic.

## Limitations

* The ladder is one nested deterministic bottom-k sample, not independent
  replicates; no interval or standard error is claimed.
* The cross-fitted fold assignment is round-robin over pair order, so a
  smaller prefix is not a sub-fold of the larger sample.
* Four synthetic cases at ten pairs each on one host, with the generating
  truth as the assembly: this is not cohort behavior and establishes no
  ranking between assemblers or metrics.
* The in-sample fitted value is optimistic by construction; only the
  cross-fitted value is held out.
* Whether to change the production sample bound or split it per family
  remains a Founder policy decision. This report changes nothing.

## Reproduce

```sh
PYTHONPATH=.:benchmarks python3 -m benchmarks.read_metrics_abundance_sensitivity \
  --assembly /path/to/assembly.fasta \
  --reads1 /path/to/R1.fastq.gz --reads2 /path/to/R2.fastq.gz \
  --max-pairs 10 --sizes 2,5,10
```

The retained-case pilot table was produced by this exact script against
`/workspace/ivanka-synthetic-abundance15-464-20261117`, using the case
`hidden-truth/haplotypes.fasta` as the fixed assembly, the common original
pair sample, `matrix_entries=10**6` and five folds:

```python
from dataclasses import replace
from benchmarks import read_metrics_abundance_sensitivity as s
from benchmarks.read_metrics_oracle import Config, bounded_fasta, original_pair_sample
root = '/workspace/ivanka-synthetic-abundance15-464-20261117'
cfg = replace(Config(), max_pairs=10)
for case in ('ultradeep-s003', 'equal_strains-s000', 'low_depth-s007',
             'tandem_repeat-s003'):
    base = f'{root}/{case}'
    contigs = list(bounded_fasta(base + '/hidden-truth/haplotypes.fasta',
                                 cfg.max_assembly_bases))
    pairs, total = original_pair_sample(base + '/reads/R1.fastq.gz',
                                        base + '/reads/R2.fastq.gz',
                                        cfg.max_pairs)
    rep = s.evaluate(contigs, pairs, total, cfg, sizes=(2, 5, 10),
                     matrix_entries=10**6, folds=5)
    s.validate(rep)
    print(case, rep['rows'][str(10)]['mapped'])
```

Run the focused tests with:

```sh
PYTHONPATH=.:benchmarks python3 -m unittest \
  benchmarks.test_read_metrics_abundance_sensitivity
```
