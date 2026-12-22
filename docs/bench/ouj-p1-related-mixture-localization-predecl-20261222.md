# OUJ P1 related-mixture covered-stage localization predeclaration (2026-12-22)

Owner: `agent-6pnxGbz4AWQrvLXSaN1No8-sober`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Written
against `origin/maxloop/next` `9fec15c1cece31c8cdbbf4d39b8db7380eb635f2`
(fetched 2026-12-22).

Binding documents read at that commit: the 2026-12-01 founder decision on
this issue, `AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`,
`docs/qualifications.md` and `docs/bench/p1-fast-loop-priority-20261128.md`.
P0 is not reopened, no RAM is recovered or optimized, and no MiCall, frozen
data, gate, roster, guard, metric or default is changed by this document.

Status: **predeclaration, committed before any stage is scored.**

## Recovery first (verified, not repeated)

- The A0 covered-representation panel at image
  `8b5167f1067fcf2af297bfd27d34a0798e45ecbfd39735405989c1e01e9d9542`
  (source `49807814f0e7d64b72640804b0910b961ba22238`) decided
  **CONFIRM-CAP** for the five severe equal strains: all five were
  `representation-capped`, controls valid. Its optional A1 (`3e163faa`) was
  never admitted; the A1 image/receipt/grant do not exist.
- A1 is still not admissible on 2026-12-22: `3e163faa` is not an ancestor of
  `origin/maxloop/next` `9fec15c1` (nor of `origin/main` `8c4f32f1`), so no
  current source line contains it, and no image, portable postbuild receipt
  or operator grant exists for it. Substitution after the A0 commit is
  forbidden by the A0 document. Nothing was run.
- The related-mixture half of this issue is not covered by A0's decision:
  A0 classified only equal strains. Its readback showed that for related
  mixtures no Ivanka arm reaches 0.90 in either final MAX view (best
  uncovered 0.8490), that the uncovered view exceeds the covered one in
  most arms (e.g. complex_mixture-s000 0.4080 -> 0.6006,
  minority_30pct-s010 0.4638 -> 0.8490), and it never localized the loss to
  a stage. This predeclaration addresses exactly that uncovered failure
  mode.

## Question and hypothesis

**H-RM:** at the admitted A0 source, the residual related-mixture covered
deficit is created by the same final single-consensus representation stage
as the equal-strain cap, not by Ivanka assembly: for every related-mixture
primary, the pre-stitch assembly representation recovers every qualifying
truth at >= 0.90, the final covered MAX does not, and the final uncovered
MAX does not either (R = 1).

H-RM is falsified by any primary that does not classify
`representation-capped` under the exact rules below.

## Evidence source (preserved, admitted, read-only)

The preserved Ivanka MiCall run at `/workspace/ivanka-claude-20261216/cand-4980781`.
Its campaign files record `candidate_image =
8b5167f1067fcf2af297bfd27d34a0798e45ecbfd39735405989c1e01e9d9542`,
`candidate_source_commit = 49807814f0e7d64b72640804b0910b961ba22238` and
`parallel_contract.budget_sha256 =
8e88d2e46a187d7f31a25691bec56f5ef96dd315a94b637fb64d779e7e7423a1`, i.e. the
same admitted image and budget as A0. No assembly and no MiCall execution is
performed by this experiment; the retained outputs are read only.

## Exact case roster and try selection (fixed before scoring)

Try rule: for each case, among its `syn-a/<case>-try*` and
`syn-b/<case>-try*` directories, select the unique try whose
`*/result/summary.json` lists the case in `cases_succeeded`. If more than one
qualified the rule would take the greatest try number; no case has more than
one. A case is eligible for the related-mixture roster iff such a try exists
with the complete stage set below. This is an availability rule, never a
score-based choice.

Related-mixture primaries (19; all eligible cases of the two families):

| case | selected try |
|---|---|
| complex_mixture-s000 | syn-a/complex_mixture-s000-try1 |
| complex_mixture-s001 | syn-a/complex_mixture-s001-try1 |
| complex_mixture-s004 | syn-a/complex_mixture-s004-try1 |
| complex_mixture-s005 | syn-b/complex_mixture-s005-try1 |
| complex_mixture-s006 | syn-a/complex_mixture-s006-try1 |
| complex_mixture-s008 | syn-a/complex_mixture-s008-try1 |
| complex_mixture-s013 | syn-b/complex_mixture-s013-try1 |
| minority_30pct-s001 | syn-b/minority_30pct-s001-try1 |
| minority_30pct-s002 | syn-a/minority_30pct-s002-try1 |
| minority_30pct-s003 | syn-b/minority_30pct-s003-try1 |
| minority_30pct-s005 | syn-b/minority_30pct-s005-try3 |
| minority_30pct-s006 | syn-a/minority_30pct-s006-try1 |
| minority_30pct-s007 | syn-b/minority_30pct-s007-try11 |
| minority_30pct-s008 | syn-a/minority_30pct-s008-try10 |
| minority_30pct-s009 | syn-b/minority_30pct-s009-try1 |
| minority_30pct-s010 | syn-a/minority_30pct-s010-try18 |
| minority_30pct-s011 | syn-b/minority_30pct-s011-try1 |
| minority_30pct-s013 | syn-b/minority_30pct-s013-try13 |
| minority_30pct-s014 | syn-a/minority_30pct-s014-try1 |

Controls (4): clonal-s000 (syn-a/...-try1), clonal-s011
(syn-b/...-try1), discordant_pairs-s000 (syn-a/...-try1),
discordant_pairs-s011 (syn-b/...-try1).

Unavailable and not substituted: complex_mixture-s002/s003/s007/s009/s010/s011/s012/s014/s015
and minority_30pct-s000/s004/s012/s015 have no complete successful retained
stage set at this source. In particular complex_mixture-s003 from the A0
roster is unavailable here and is reported missing, not replaced.

Inputs per case: reads and hidden truth from
`/workspace/ivanka-synthetic-abundance15-464-20261117/<case>/` (`manifest.json`,
`hidden-truth/haplotypes.fasta`; `score_model_revision = 2`). Truth is opened
only by the post-assembly scorer.

## Stages scored (per selected try)

From `<try>/<case>/result/<case>/`:

1. `assembly`: sequences in `unstitched_contigs.csv` (`contig` column).
2. `stitched`: sequences in `stitched_contigs.csv` (`contig` column).
3. `final_stitch`: sequences in `contigs.csv` (`contig` column).
4. `remap`: sequences in `remap_conseq.csv` (`sequence` column).
5. `assembly_conseq`: `unstitched_conseq.csv` rows with
   `consensus-percent-cutoff == MAX`.
6. `final_covered`: whole-seed MAX rows of `conseq.csv` (the existing
   `benchmarks.uncovered_consensus.whole_seed_rows(uncovered=False)` reader).
7. `final_uncovered`: whole-seed MAX rows of `conseq_all.csv` (the same
   reader with `uncovered=True`).

Raw cross-check: `raw_multitruth_exclusive_alignment_v1` (`score_panel`)
applied to the `assembly` sequences, labelled a **historical CSV proxy**
(native FASTA absent; founder-approved proxy provenance, no count log).

## Metrics and units

For each stage, `benchmarks.expanded.score.score_sequences(manifest,
truth_path, sequences)` gives per-truth `fraction = alignment score / truth
length` (dimensionless, 0-1) over every generating truth with nominal
abundance >= 0.15. `M = min_t fraction` (weakest truth), `S = sum_t
fraction`, `B = max_t fraction`. Raw proxy: `M_raw`, `S_raw`, `B_raw` from
`score_panel` (same 0-1 normalization). `R` = number of distinct HIV1
regions with a `conseq.csv` MAX row of at least 500 nt.

## Validity gates

- Every selected try has `cases_succeeded` containing its case and all eight
  stage files.
- Controls at `final_covered`: `M >= 0.90` and `R <= 1` (A0's control rule).
- Controls at `assembly`: `M >= 0.90`.
- If any control gate fails the experiment is **VOID** (neither CONFIRM nor
  FALSIFIED).

## Per-primary classification (first matching rule wins)

1. `recovered`: `final_covered M >= 0.90`.
2. `metric-effect`: `final_uncovered M >= 0.90`.
3. `representation-capped`: `assembly M >= 0.90` and `final_covered M <
   0.90` and `final_uncovered M < 0.90` and `R = 1`.
4. `upstream-loss`: `assembly M < 0.90` (report the weakest truth and its
   stage values).
5. `mixed`: otherwise.

## Decision rule (fixed now, never relaxed after an outcome)

- VOID if the controls fail.
- **CONFIRM-CAP-RM** iff all 19 primaries are `representation-capped`. Then
  the related-mixture covered metric stays diagnostic and no Rust-only
  covered lane follows from this record.
- Else **OPEN-UPSTREAM-RM** iff any primary is `upstream-loss`. Then report
  the exact cases, weakest truths and the first stage below 0.90; that stage
  is the only recommended location for the next Rust-only experiment. No
  source change is made from this record alone.
- Else **GO-METRIC-RM** iff any primary is `recovered` or `metric-effect`.
  Report the exact depth-cutoff/representation arithmetic; no Rust-only lane
  follows.
- Else **MIXED-RM**, with the exact per-case classes.

The A0-subset rows (complex_mixture-s000, minority_30pct-s010) are reported
separately as descriptive continuity with A0; they do not change the rule.

## Falsifier

H-RM is falsified by any primary classified other than
`representation-capped`; the decision rule above then returns
OPEN-UPSTREAM-RM, GO-METRIC-RM or MIXED-RM. A control failure voids the
comparison rather than supporting either outcome.

## Expected artifact

- This predeclaration committed on a branch from `maxloop/next` before any
  scoring.
- Sealed evidence directory (`/tmp/opencode/6pnxGbz4-ouj-p1-20261222/evidence/`
  with a `/workspace` mirror): `predecl.md`, `COMMANDS.txt`, `inputs.json`
  (selected tries, file SHA-256s, source/image identities), `scores.json`
  (per case, per stage, per truth), `stage-table.tsv`, `classification.json`,
  `SHA256SUMS`.
- A signed results document `docs/bench/ouj-p1-related-mixture-localization-20261222.md`.

## Decision informed

Whether the related-mixture half of OUJ has any Rust-only assembly lane at
the admitted champion source: if representation-capped, it is closed with the
same frozen-stitcher cap as the equal strains; if upstream-loss, the exact
stage and weakest truth name the single next Rust-only experiment; if
metric-effect, the uncovered-view arithmetic is documented and no Rust lane
follows.

## Boundaries

No assembly, no MiCall execution, no container, no grant minted or consumed,
no source change, no threshold/gate/roster/RAM/default/MiCall change, no
truth or reference in any assembly decision (the assembler is not run at
all). Read-only over preserved evidence; the shared measuring loop is not
touched.
