# OUJ P1 phase-split native A/B results (2026-12-22)

Owner: `agent-JkcZdTFr726UxXUcS9NgbI-steamer`, host `marceline-dev`.
Issue: `OUJpy9ordKqiscQcCJ9k9b-victim`.

Predeclaration: `docs/bench/ouj-phase-split-native-ab-predecl-20261222.md`
at `e44076c7` (pushed and read back before any arm ran). This document
reports the outcome; no rule was changed after it.

## Reconcile, not repeat

`origin/maxloop/next` `d397869a` has parents `bf1ad4fb` and `263a2578`,
is Otto-signed (`verify-otto-commit` OK, contributor trailers preserved),
and its merged delta is the reviewed branch delta: 36 files, +1370/-53
(identical to `132d64b3..263a2578`). Nothing was re-reviewed, re-run or
re-landed.

## Experiment

Arms: P = `bf1ad4fb` (parent), F = `d397869a` (fix), release binaries
`367a1bd5...` and `8b7f848e...`, one worktree/target/toolchain, ordinary
`env -i` invocation with no seeds or flags. Cases: the covered
predeclaration's exact 12-case roster (`28a9079d...`): five severe equal
strains, two clonal and two discordant controls, three related mixtures.
Metric: `raw_multitruth_exclusive_alignment_v1` post hoc
(`M_raw = min_t praw(t)`, `S_raw`, `B_raw`), truth opened only after
assembly.

## Predeclared outcome: NO-GO

All 12 cases are byte-identical between P and F; every `M_raw`, `S_raw`,
`B_raw` and contig count is equal. Controls are valid (`M_raw`
0.9990-1.0000) and 10/10 determinism reruns are byte-identical. No primary
improved (the five are already 0.9952-0.9967 in `M_raw`, so the +0.05 GO
threshold is arithmetically unreachable there), so the fixed rule returns
**NO-GO**. The merged fix is a no-op on the severe equal-strain front.

## Post-decision descriptive sweep (no decision authority)

All 16 cases of the five target families (80 cases, 160 runs) on the same
binaries. Seven rows changed:

| case | P M_raw | F M_raw | P S_raw | F S_raw | contigs |
|---|---:|---:|---:|---:|---:|
| equal_strains-s001 | 0.9947 | 0.9976 | 1.9937 | 1.9972 | 2 / 2 |
| equal_strains-s003 | 0.9442 | 0.9957 | 1.9429 | 1.9955 | 2 / 2 |
| clonal-s009 | 0.9996 | 0.9996 | 0.9996 | 0.9996 | 1 / 1 |
| complex_mixture-s010 | 0.8962 | 0.8962 | 1.7997 | 1.7997 | 4 / 4 |
| complex_mixture-s011 | 0.9940 | 0.9940 | 1.9921 | 1.9921 | 3 / 3 |
| minority_30pct-s001 | 0.9938 | 0.9958 | 1.9918 | 1.9956 | 2 / 2 |
| minority_30pct-s014 | 0.9728 | **0.5063** | 1.9711 | **1.5045** | 2 / 4 |

Family counts (M_raw improved / regressed / tied): equal_strains 2/0/14,
clonal 0/0/16, discordant_pairs 0/0/16, complex_mixture 0/0/16,
minority_30pct 1/1/14. The abundant truth is preserved in every row
(`B_raw` unchanged). The severe loss is minority_30pct-s014: four splits
replace a 9612 nt parent at 0.9728 on the weaker truth with pieces at
0.5063/0.6940/0.7911; post hoc none of those pieces is cleanly assigned to
one truth (5515 nt piece: 0.5050 truth_0 / 0.5063 truth_1). That is the
phase-split honesty tradeoff, not evidence for keeping a mosaic parent
(Intent 004), and no source change was made to protect it.

Covered `L`, `U` and `R` are not measurable natively and no admitted image
of this source exists; they are reported unavailable, never substituted.
The sealed measuring campaign decides whether the tradeoff is worth it.

## Evidence

Sealed bundle `/tmp/opencode/JkcZdTFr-ouj-p1-20261222/evidence/` (REPORT.md,
COMMANDS.txt, predecl.md, pins.json, inputs.json, scores.json, summary.json,
determinism.json, sweep.json, runs/, sweep/, SHA256SUMS verified) with a
`/workspace` mirror. Native proxy only: no MiCall, no covered views, no
qualification or QMET! claim.

## Limitations

One evaluator revision and one development cohort; `M_raw` is a minimum
over two truths and is sensitive to one best contig per truth. The family
sweep is exploratory, not pre-registered, and cannot reverse the NO-GO. The
branch document's 12 physical controls were not rerun (their read tree is
gone); this experiment used synthetic inputs only.
