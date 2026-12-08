# Known-truth final-stage diagnostic audit

This read-only audit compares the signed reference-free metrics against
synthetic final-consensus truth alignment, independently for covered and
uncovered stages. It never substitutes final consensus for the P1
raw-multitruth metric. Only the canonical 464-case synthetic cohort,
known family outside the seven raw-multitruth families, and exactly one
scoring truth (nominal abundance at least 15%) are eligible. A case may
still contain a below-threshold additional generating genome.

The final alignment value must match the corresponding signed per-truth
recovery fraction. Missing alignment, recovery or source-bound evidence
stays missing. The original pair-sample binding is checked before each
pairwise ordering. Likelihood is lower-is-better; molecule k-mer recall
and precision, assembly supported fraction and joint placement fraction
are higher-is-better diagnostics, not a composite or a qualification gate.

Run from the repository root:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.known_truth_read_metric_audit
```

Supply both `--snapshot-repository` and `--snapshot` to replay an exact
locally retained signed commit. The report contains only aggregate
counts, no sequence data, paths, sample identities or input digests.

The individual panels describe each metric's available comparisons.
Common likelihood, support and all-metric panels restrict every ordering
within a panel to the same complete arms and compatible read samples.
Ties are reported separately from strict reversals. Pair counts within
the same case are statistically dependent; missingness is nonrandom.

Initial signed readback c380c6f (2026-12-08 UTC): 352 eligible cases;
covered common-all panel 40 arms / 114 compatible pairs, uncovered 58
arms / 292 pairs. On the uncovered common-all panel, 44 strict reversals
for each of the four likelihood metrics, 10 for joint placement, 9 for
molecule recall, and 176 each for molecule precision and assembly
supported fraction. This is descriptive, not a claim that any single
metric is superior on the complete benchmark. Read support can favor a
shorter reconstruction and exact matches can miss reads with errors.
