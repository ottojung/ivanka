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
and precision, assembly supported fraction, joint placement fraction, the
version 3 junction supported fraction and the version 3 paired joint
placement fraction are higher-is-better diagnostics, not a composite or a
qualification gate. The component panels below add the remaining
continuity lengths and paired-consistency classes with the same rule:
every direction is declared, and the ambiguity fraction is lower-is-better.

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

### Version 3 paired joint-placement panel

The version 3 paired-consistency proof is retained in its own evidence
slot (`paired_consistency_v3_evidence`), separate from the version 2
support proof. Its `joint_placement_fraction` is read only from that
slot and audited under the panel key `v3_joint_placement_fraction`, so the
version 2 joint-placement panel keeps its exact membership and numbers.
The value is the fraction of distinct sampled read pairs with at least one
joint placement of both mates on the assembly, in [0, 1], higher is
better. The denominator is every distinct pair in the common original
paired-read sample for that assembly and stage, not reads selected by the
assembler; pairs with no placement, one mate only, an incompatible insert
or an impossible orientation stay in the denominator, and an ambiguous
pair with several placements counts once as placed. A pair with ambiguous
bases is in the denominator but never counts as placed. A version 3 proof
with no-read status has null values, so the arm is missing, never a
measured zero; the same holds when the proof or the key is absent, as it
is for every retained version 2 proof. No minimum read support is
introduced. Read-level metric semantics stay covered by the paired
evaluator's own tests and are not re-tested here.

On signed snapshot 752953f (2026-12-21 UTC), every pre-existing panel is
byte-identical to the audit without this panel. The new panel has no
complete arm in either stage because the snapshot retains no version 3
paired-consistency proof (all retained paired proofs are version 2); that
is missing evidence, not a zero. Multiplicity and missingness follow the
same rules as the other panels.

### Continuity and paired component panels

The representative support panels above audit one value per family
(`assembly_supported_fraction` and `joint_placement_fraction`). The
remaining component values are audited in separate panels so the existing
panels keep their exact membership and numbers:

- continuity: `nonredundant_supported_nt`, `longest_supported_segment_nt`
  and `read_word_covered_fraction`, unit nt or fraction, all
  higher-is-better. The first two are the supported lengths the Founder's
  continuity requirement names; the benchmark specification binds
  Continuity to the [v3 revision of
  `longest_supported_segment_nt`](read-metrics-continuity-support.md), so
  leaving it unaudited was the remaining ground-truth gap. Version 3 keeps
  the version 2 definition of that length unchanged. When a stage retains
  only a version 2 proof, its version 2 value is still the one consumed
  here, under the version 2 schema and policy, never relabelled as a
  version 3 claim.
- paired consistency version 2: `unique_placement_fraction` (higher),
  `ambiguous_placement_fraction` (lower) and `mate_concordant_fraction`
  (higher).

Every value comes from the same retained version 2 or version 3 proof as
the representative panel, so a proof without a key is missing evidence,
never a measured zero. The ambiguity fraction is the only lower-is-better
key in this set; the direction is declared in the audit rather than inferred
from the name, and the selection regret applies it.

On signed snapshot 752953f (2026-12-21 UTC), every pre-existing panel is
byte-identical to the audit without these panels. Both new common panels
have 2,273 complete arms in 336 covered cases and 5,685 arms in 352
uncovered cases, with 6,592 and 43,663 compatible pairs respectively. On
the covered panel, strict reversals against final alignment are 420
(`nonredundant_supported_nt`), 226 (`longest_supported_segment_nt`), 399
(`read_word_covered_fraction`), 170 (`unique_placement_fraction`), 13
(`ambiguous_placement_fraction`) and 168 (`mate_concordant_fraction`); mean
best-to-worst tie-resolution regret is 400.01–416.56, 126.10–138.94,
350.68–371.69, 31.78–132.57, 0–2590.26 and 31.78–154.22 alignment points
respectively. On the uncovered panel the corresponding reversals are
4,248, 2,908, 2,631, 2,759, 809 and 2,348, and the regret ranges are
754.06–767.87, 65.22–281.92, 121.19–201.73, 36.36–206.11,
0.023–3759.73 and 36.36–227.70. Every panel has an alignment spread on
every comparable case except the covered component panels, which have 283
of 336.

These are descriptive readbacks on one scoring truth with nonrandom
missingness. The panels overlap heavily (the same arms and pairs), so their
differences are not independent evidence, and the large ambiguity regret
only reflects that a lower-is-better diagnostic can prefer a low-alignment
arm. No metric is ranked, penalised or combined, and no minimum support is
introduced.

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
