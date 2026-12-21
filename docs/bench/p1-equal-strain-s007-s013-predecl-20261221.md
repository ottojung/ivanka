# OUJ P1 equal-strain s007/s009/s011/s012/s013 source-only predeclaration

Status: predeclared before running any arm named here. No sealed MiCall campaign,
no operator grant, no rerun of any sealed arm, no metric/gate/roster/MiCall/
frozen-data/RAM/default change. Source-only investigation; cheap native local
arms are declared below and require no admission beyond ordinary local execution.

Binding context (read before writing): Antonina issue OUJpy9ordKqiscQcCJ9k9b-victim
([Ivanka P1] Equal-strain and related-mixture haplotype discrimination), founder
decision 2026-12-01 UTC (main 7f3756f2 / PR #677), AGENTS.md and
docs/intents/021-alignment-ram-qualification.md at origin/main 4cbe5cd720ab9e90b9c39cc015038809b98ca091.
Active priority P1 synthetic. No truth or reference may enter assembly.

Coordinator/lane coordination (no duplication): this is a source-only predeclared
investigation for the five severe equal-strain ties. It does not touch the live
P1 464-case front (jshCHOLY4i9mLYkjfdFyPv-cervical) or the PCR line
(x0KsvfS2hPqfj2ZTQlaQW7-cunning).

## Cases (exact)

- equal_strains-s007
- equal_strains-s009
- equal_strains-s011
- equal_strains-s012
- equal_strains-s013

Observed durable state (existing evidence, not rerun): on the measured lineage
line (669c4647 / refreshed tip f6c5e5e, 42ZOnTk 2026-12-11 handoff) these 5 cases
are exact ties versus base cc8c753 on raw_multitruth_exclusive_alignment_v1; the
lineage-sibling retention improved only equal_strains-s001 (4336.55 -> 7825.03)
and left the other 12 panel cases unchanged, 0 regressions. The newest refreshed
source tip is 3e163faa0dfb3506eb77628bca3cbd77833b9ba7 (kwgkylym5YICJvTkgbauIR-
napoleons, 2026-12-21) but has no sealed covered measurement; this predeclaration
targets the same source family.

## Source investigation (why identical outcomes across base and lineage candidate)

Code inspected at 3e163faa (lineage-sibling-refresh-20261221):

- `src/assembler/run/finish/run.rs`: pre-selection `audit::phase_split` produces
  pieces + lineage; `sequence::select` keeps contigs by ranked support/novelty;
  residual/rescue appends; then `reservoir::finish` does seeded retention, a
  final bounded `phase_split`, lineage remap/compose, and write.
- `src/assembler/run/finish/reservoir/finish.rs`: lineage is remapped by exact
  sequence after retention (`lineage::remap`) and composed through the final
  split (`lineage::compose`); sibling retention happens only at write when a
  chosen contig's complementary split piece is still present (`append_novel`).
- `src/assembler/run/native_fragments/extension/phase/split.rs` + `score.rs`:
  phase split cuts only at a discordant junction. `score::profile` counts a
  spanning read pair as directional only when one side is clean (<=10% mismatch,
  MIN_SIDE>=20 observed bases) and the other is dirty (>=25% mismatch).
  `score::discordant` requires spanning>=20, directional>=12, directional>=25%
  of spanning. `pairs::mapped` keeps opposite-orientation placed mates (MAX_GAP
  2000, k-mer index mapping).
- `src/assembler/ranking/selection.rs`: a candidate is redundant when
  `shared * 20 >= valid * 19` (95% 31-mer share vs one retained contig) or
  `short_shadow`, and is dropped when `redundant && unexplained == 0`.
- `src/assembler/ranking/pair_shadow/mod.rs`: `unexplained()` returns 0 unless
  compiled with feature `u-shadow-experiment` (`count_unexplained` is cfg-gated);
  the non-experimental build therefore has no read-pair rescue for redundant
  candidates.
- `src/assembler/ranking/redundancy.rs`: shared = max per-retained-contig k-mer
  overlap (union used only for >=5% self-repeat); short_shadow when candidate is
  <=75% of longest retained length and shared>=85%.

Causal reading for the 5 tied severe equal-strain cases:

1. **Phase-split is blind to low-divergence chimeras (detection/extension
   boundary).** A strain switch inside a contig yields wrong-strain read sides
   whose mismatch rate is ~strain divergence. For close equal strains this is far
   below the 25% dirty-side threshold, so no junction is armed, no split piece is
   produced, and lineage sibling retention has nothing complementary to append.
   This explains identical base/candidate outcomes (no split -> no lineage delta).
2. **Selection redundancy drops near-identical alternative haplotypes with no
   default read-pair rescue (redundancy/selection).** For very close equal
   strains, 31-mer sharing can reach >=95% (a 31-mer is broken only by SNPs in
   its window), making the second strain's contig redundant by `overlap()`. In
   default builds `pair_shadow::unexplained()` is compile-gated off and returns
   0, so the redundant candidate is discarded unconditionally. Even when both
   contigs are present pre-selection, this prevents retaining the second truth.

These are hypotheses grounded in source, not measured causal proofs for each
case. The experiments below are bounded falsifiers.

## Mechanism 1 (redundancy/selection): default-off pair-unexplained rescue

Hypothesis: for at least one of the 5 cases, the missing/losing truth is present
as a candidate contig but is dropped as k-mer-redundant with zero unexplained
read-pair rescue because `u-shadow-experiment` is not active.

Generic Rust-only change under test (experiment arm only): enable the existing
`pair_shadow::count_unexplained` path in the default build (or an equivalent
always-on guard) without using truth/reference data; keep the decision local to
selection redundancy.

Experiment 1 (one bounded falsifiable experiment):
- Arms: A0 = base source 3e163faa (or measured 669c4647), default features.
  A1 = same source + minimal Rust-only change making unexplained-pair rescue
        active for redundant union-shadow candidates (default build).
- Cases: equal_strains-s007,s009,s011,s012,s013 (primary). Negative controls:
  clonal-s000, clonal-s011, discordant_pairs-s000, discordant_pairs-s011
  (must remain byte-identical FASTA or exact-score tie per raw_multitruth).
- Execution: cheap native local assembly only (`cargo build --release --locked`
  and direct binary runs on the 9 named cases). No MiCall, no sealed campaign,
  no admission slot, no full 16-case/464-case replay.
- Metric (post-hoc, not assembly input): `raw_multitruth_exclusive_alignment_v1`
  on retained contigs for the 5 two-truth cases; byte identity for clonal/
  discordant controls.
- Validity gates: both binaries built from named commits/trees; same reads/refs
  per case; no truth/reference in assembly; controls byte-identical; candidate
  contig count per case <= base contig count + 2 (no runaway duplication);
  clonal cases remain 1 contig.
- GO rule: >=1 primary case improves its weaker-truth normalized score by >=0.05
  absolute with no primary-case weaker-truth regression >0.01 and all controls
  passing. Otherwise NO-GO for this mechanism.
- Falsifier: all 5 primary cases identical to A0, or any control/guardrail fails.

## Mechanism 2 (phase-split detection): divergence-relative junction discordance

Hypothesis: for at least one of the 5 cases, a chimeric contig switches strains
but every junction fails `score::discordant` because wrong-strain mismatch is
below the fixed 25% dirty-side threshold; therefore no split/sibling is emitted.

Generic Rust-only change under test (experiment arm only): replace or augment
the fixed dirty-side 25% / clean-side 10% rule with a divergence-relative
contrast test (e.g. dirty side mismatch rate >= k * clean side rate and >= k2 *
local background, with absolute floor) computed only from read-vs-contig
mismatches already observed by phase scoring. No truth/reference.

Experiment 2 (one bounded falsifiable experiment):
- Arms: B0 = base source 3e163faa (or measured 669c4647), current phase score.
  B1 = same source + minimal Rust-only divergence-relative discordance rule in
        `extension/phase/score.rs` (and only necessary plumbing), default path.
- Cases: equal_strains-s007,s009,s011,s012,s013 (primary). Negative controls:
  clonal-s000, clonal-s011, discordant_pairs-s000, discordant_pairs-s011 and
  minority_30pct-s010 (known phase-split-sensitive control from XBEcdd) must not
  regress; minority_30pct-s010 must remain >= its B0 raw score.
- Execution: cheap native local assembly only; no MiCall, no sealed campaign,
  no admission slot, no full replay.
- Metric: raw_multitruth_exclusive_alignment_v1 for the 5 primaries and
  minority_30pct-s010; byte identity / exact tie for clonal+discordant controls.
- Validity gates: same as Experiment 1 plus an explicit guard that B1 does not
  increase total contig count on clonal controls and does not split discordant
  control contigs differently except byte-identical output.
- GO rule: >=1 primary case improves weaker-truth normalized score by >=0.05
  absolute with no primary-case weaker-truth regression >0.01, minority_30pct-s010
  non-regressing, and all controls passing. Otherwise NO-GO.
- Falsifier: no primary improves, or any guardrail/control fails.

## Decision / next step (predeclared)

- If either experiment is GO on cheap native evidence, promote only that
  mechanism to a named follow-up implementation branch and request the normal
  P1 operator grant for covered MiCall comparison; do not claim qualification.
- If both NO-GO, record the negative result and escalate to seeding/extension
  graph construction (candidate generation) as the next source investigation,
  since selection/split detectors would be exonerated for these 5 cases.
- In all cases preserve evidence, hashes, and exact commands; do not rerun
  sealed arms or weaken requirements.
