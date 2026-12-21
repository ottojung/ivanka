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
and precision, assembly supported fraction, joint placement fraction and
the version 3 junction supported fraction are higher-is-better
diagnostics, not a composite or a qualification gate.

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

### Version 3 junction panel

The version 3 continuity proof adds `junction_supported_fraction`, a
higher-is-better local junction measure that the version 2 panels never
included. It is audited in its own panel, individual and common, and is
deliberately not added to the existing common support or common-all
panels, whose membership and numbers stay exactly as before. A retained
version 2 proof has no junction key: that arm is missing from the
version 3 panel, never a measured zero. Multiplicity and missingness
follow the same rules as the other panels.

On signed snapshot 752953f (2026-12-21 UTC), every pre-existing panel is
byte-identical to the audit without the version 3 panel. The new panel
has no complete arm for the covered stage, because no retained signed
covered-stage continuity proof carries the junction key at this
snapshot; that is missing evidence, not a zero. For the uncovered stage
it has 1,162 complete arms in 134 cases and 4,856 compatible pairs, with
164 strict reversals against final alignment, 179 same-order pairs, 8
pairs tied on alignment only, 3,752 tied on junction support only and
753 tied on both. Mean best-to-worst tie-resolution regret is
39.27–975.99 alignment points, with an alignment spread in 128 cases;
115 cases have at least one junction-optimal tied arm that is also
alignment-best, but only 3 have every such arm alignment-best.
This is a descriptive readback on one scoring truth with nonrandom
missingness, not evidence that the junction metric predicts benchmark
success.

### Case-balanced ordering and selection regret

Each ordering also reports a case-balanced summary. Every case with at
least one compatible pair contributes equally, regardless of the number
of available assemblers. Strict reversals among all compatible pairs
include ties in the denominator; the separate decisive-pair fraction
excludes ties, and only cases with at least one decisive pair contribute.
Incompatible pairs do not enter either fraction. These remain descriptive,
not confidence intervals or adjustments for missingness.

For the same complete panel, selection regret measures the loss in
alignment points relative to the best available truth-aligned assembly
for that case. All metric-optimal arms within the existing absolute tie
tolerance are considered. Best and worst tie-resolution regret are
reported separately; no arbitrary alphabetical tie-breaking or uniform
tie assumption is imposed. Cases with incompatible samples or fewer
than two complete arms do not contribute. A zero regret on a case with
all truth-alignment scores equal is not evidence of discrimination, so
the number of cases with an alignment spread is also reported.

On signed snapshot c81574d2, the common-all panel has 9 comparable cases
per stage (178 covered and 451 uncovered pairs). For the uncovered
panel, mean best-to-worst tie-resolution regret in alignment points is
3.46–3.46 for exact/fitted/held-out/seeded likelihood, 0–3.46 for joint
placement, 0–263.80 for molecule recall and 215.41–417.36 for molecule
precision and assembly supported fraction. This very small, nonrandom
panel does not support a general ranking of metrics.
