# OUJ P1 related-mixture covered-stage localization - 2026-12-22

Owner: `agent-6pnxGbz4AWQrvLXSaN1No8-sober`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. This is a
preserved-evidence readback: no assembly, no MiCall execution, no container,
no grant and no source change.

Predeclaration: `docs/bench/ouj-p1-related-mixture-localization-predecl-20261222.md`
at commit `13f09dd1f68c50bc3a110b63f9750a2b3ed2f1e4` on
`qmet/6pnxGbz4-ouj-p1-native-20261222`, pushed before any stage was scored
(remote readback equal).

## Decision

**OPEN-UPSTREAM-RM** under the predeclared rule. H-RM ("every related-mixture
primary is representation-capped") is **falsified by one primary**:
`complex_mixture-s000` is `upstream-loss` with assembly `M = 0.8735` on
`truth_0`. The other **18/19** primaries are `representation-capped` (assembly
`M = 0.9304-0.9972`, final covered `M = 0.3244-0.8396`, final uncovered
`M = 0.5889-0.8930`, `R = 1` in every case). Controls are valid.

## Exact evidence source

Preserved Ivanka MiCall run `/workspace/ivanka-claude-20261216/cand-4980781`
with `candidate_image =
8b5167f1067fcf2af297bfd27d34a0798e45ecbfd39735405989c1e01e9d9542`,
`candidate_source_commit = 49807814f0e7d64b72640804b0910b961ba22238` and
`budget_sha256 = 8e88d2e46a187d7f31a25691bec56f5ef96dd315a94b637fb64d779e7e7423a1`
- the same admitted image and budget as the A0 covered-representation panel.
The roster is every `complex_mixture`/`minority_30pct` case with a complete
successful retained stage set at that source (19), plus the four A0 controls;
the unique successful try per case was selected by the predeclared
availability rule, never by a score. `complex_mixture-s003` from the A0
roster is unavailable at this source and is reported missing, not replaced.

## Result table

`M` = weakest qualifying truth, covered final-MAX alignment fraction from the
repository scorer; raw = `raw_multitruth_exclusive_alignment_v1` on the
retained native `unstitched_contigs.fasta`.

| case | class | assembly M | final covered M | final uncovered M | R | raw native M |
|---|---|---:|---:|---:|---:|---:|
| complex_mixture-s000 | **upstream-loss** | **0.8735** | 0.6972 | 0.8485 | 1 | **0.7941** |
| complex_mixture-s001 | representation-capped | 0.9948 | 0.5820 | 0.5889 | 1 | 0.9948 |
| complex_mixture-s004 | representation-capped | 0.9944 | 0.8022 | 0.8022 | 1 | 0.9944 |
| complex_mixture-s005 | representation-capped | 0.9384 | 0.8396 | 0.8930 | 1 | 0.9384 |
| complex_mixture-s006 | representation-capped | 0.9952 | 0.6932 | 0.7126 | 1 | 0.9952 |
| complex_mixture-s008 | representation-capped | 0.9304 | 0.7138 | 0.7204 | 1 | 0.9304 |
| complex_mixture-s013 | representation-capped | 0.9916 | 0.8326 | 0.8736 | 1 | 0.9916 |
| minority_30pct-s001 | representation-capped | 0.9799 | 0.7159 | 0.7340 | 1 | 0.9799 |
| minority_30pct-s002 | representation-capped | 0.9954 | 0.7892 | 0.8057 | 1 | 0.9954 |
| minority_30pct-s003 | representation-capped | 0.9899 | 0.6745 | 0.6941 | 1 | 0.9899 |
| minority_30pct-s005 | representation-capped | 0.9944 | 0.4123 | 0.7417 | 1 | 0.9944 |
| minority_30pct-s006 | representation-capped | 0.9955 | 0.7275 | 0.7441 | 1 | 0.9955 |
| minority_30pct-s007 | representation-capped | 0.9966 | 0.6610 | 0.6777 | 1 | 0.9966 |
| minority_30pct-s008 | representation-capped | 0.9543 | 0.7966 | 0.8115 | 1 | 0.9543 |
| minority_30pct-s009 | representation-capped | 0.9940 | 0.7038 | 0.7197 | 1 | 0.9940 |
| minority_30pct-s010 | representation-capped | 0.9925 | 0.6839 | 0.7021 | 1 | 0.9925 |
| minority_30pct-s011 | representation-capped | 0.9952 | 0.4807 | 0.7989 | 1 | 0.9952 |
| minority_30pct-s013 | representation-capped | 0.9972 | 0.3244 | 0.6800 | 1 | 0.9972 |
| minority_30pct-s014 | representation-capped | 0.9937 | 0.8268 | 0.8445 | 1 | 0.9937 |

Controls (final covered `M`, `R`): clonal-s000 0.9265, clonal-s011 0.9848,
discordant_pairs-s000 0.9265, discordant_pairs-s011 0.9836; all `R = 1`, all
assembly `M >= 0.9990`. The predeclared control gates pass.

## The one upstream case, exact

`complex_mixture-s000` (truths at 65% and 25%, two qualifying):

| stage | truth_0 | truth_1 | M |
|---|---:|---:|---:|
| assembly `unstitched_contigs.csv` | **0.8735** | 0.9659 | **0.8735** |
| stitched `stitched_contigs.csv` | 0.9934 | 0.8495 | 0.8495 |
| final stitch `contigs.csv` | 0.9934 | 0.8495 | 0.8495 |
| remap `remap_conseq.csv` | 0.9934 | 0.8495 | 0.8495 |
| final covered MAX | 0.8435 | 0.6972 | 0.6972 |
| final uncovered MAX | 0.9934 | 0.8485 | 0.8485 |
| raw native | **0.7941** | 0.9659 | **0.7941** |

The first stage below 0.90 is **assembly**, and the weakest truth there is
`truth_0` (0.8735; raw 0.7941). At the stitch stage the weaker truth flips to
`truth_1` (0.8495), so this case has two distinct deficits: an assembly-side
loss of `truth_0` and a final-representation loss of `truth_1`. Only the
assembly one is an upstream Rust-only location; the stitch one is the same
frozen representation cap measured in the other 18 cases.

## A0 continuity subset

Of the A0 related-mixture rows available here, `minority_30pct-s010` is
`representation-capped` (assembly 0.9925, final covered 0.6839, final
uncovered 0.7021), while `complex_mixture-s000` is the single
`upstream-loss`. `complex_mixture-s003` could not be read.

## Predeclaration wording correction (disclosed)

The predeclaration said the raw cross-check would be a CSV proxy because
"native FASTA absent". In this preserved run `unstitched_contigs.fasta` was
in fact retained. The predeclared CSV-proxy values are reported as the
decision numbers; descriptively, the native-FASTA raw values are **exactly
equal to the CSV proxy for all 23 cases and all truths** (difference 0.0),
so the proxy choice did not affect any number. This check was made after the
decision and does not change it.

## Interpretation

For related mixtures the covered deficit is overwhelmingly the same
final single-consensus representation cap already confirmed for the equal
strains (18/19), not an assembler loss. The exception is
`complex_mixture-s000` `truth_0`, where the assembly representation itself
is below the 0.90 floor (0.8735 covered, 0.7941 raw). That is the only
location this record recommends for the next Rust-only experiment; this
record makes no source change and predeclares no second experiment.

## Limits

- Preserved admitted source `49807814`, an ancestor of current main, not the
  current `maxloop/next`; no current-source arm was run.
- Historical frozen MiCall outputs and one evaluator revision; `M` is the
  minimum over a best contig per truth and is sensitive to one contig.
- The 19-case roster is an availability rule over the two related-mixture
  families, not all 32 cases; unavailable cases are listed in the
  predeclaration.
- Native proxy only: no new MiCall, no qualification or QMET! claim.

## Evidence

`/tmp/opencode/6pnxGbz4-ouj-p1-20261222/evidence/` with the `/workspace`
mirror `/workspace/6pnxGbz4-ouj-p1-20261222-evidence/`: `predecl.md`,
`pins.json`, `inputs.json`, `scores.json`, `raw-proxy.json`,
`raw-native-descriptive.json`, `classification.json`, `stage-table.tsv`,
`analysis.py`, `analysis.out`, `SHA256SUMS`.
