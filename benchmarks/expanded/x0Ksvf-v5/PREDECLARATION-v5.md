# Predeclaration v5: seed-1082 cap-64 mechanism discrimination

Written and hashed BEFORE any v5 case is generated and BEFORE any v5
assembler arm is run. Read-only analysis of the already sealed v4 outputs and
of the regenerated v4 reads was used to design this experiment; no new arm was
run. Implementation of the runner and case transforms may proceed after this
hash. The hypotheses, cases, arms, metrics, gates and stop rule below may not
change after the hash; any change requires a new predeclaration.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: PVj2krLDkhzVzRi82goJBy-polished
- Host: marceline-dev (verified by `hostname`; the issue places the work here)
- Repository: https://github.com/ottojung/ivanka.git
- Working clone: `/workspace/PVj2krLDkhzVzRi82goJBy-x0Ksvf-amp-vs-independent-20261213/ivanka`
- Branch: `work/x0Ksvf-amp-vs-independent-20261213`, started from
  `work/x0Ksvf-cap-boundary-20261211` at
  `b78b17df4952137f083ee7e81e422a1f4582ceee` (the v4 branch tip).
- No shared checkout is edited. No MiCall, container, grant, lease or slot is
  used. The feature stays default-off; nothing is proposed for integration.

## Relation to the sealed v1-v4 experiments

v4 (`PREDECLARATION-v4.md` sha256
`a8b868891c871342a0be3ce02fc267f9b72308cd17216d437716a14ce1bdccc9`) ended
NO-GO. Its only primary-panel failure was the 16-seed cap-64 dense-jackpot mean
`-112.40`, caused by exactly one seed: seed 1082, delta `-1798.47`
(OFF 8248.0 -> ON64 6449.5). Fifteen seeds were exactly `0.00`. v4 itself
recorded that seed 1082's per-molecule pair-count upper bound is median 38 /
max 57 (below cap 64), that same-start molecule duplicates are unremarkable,
and that assembler placement geometry was the unresolved candidate.

No v4 threshold is retuned and no v4 case is rescored under the v4 rule. The
v4 sealed outputs are used only as byte-identity replay references (G1). This
is a new predeclared experiment.

## Question

For the single seed 1082 cap-64 dense-jackpot delta, which mechanism is
responsible?

- H-R (representation): the ON64 and OFF contigs are rotations of the same
  circular assembly, and the canonical (linear-truth) delta is a contig-origin
  artifact, not evidence loss.
- H-A (amplification/copy-count): the cap rejects a placement because one
  molecule contributes more than 64 read placements there; splitting that
  molecule's copies across UMIs removes the delta.
- H-B (independent-fragment evidence): the cap rejects a placement backed by
  multiple distinct molecules at distinct coordinates; the delta persists when
  every pair is its own molecule.

Pre-hash observation that motivates H-R (read-only, truth used only post hoc
as in any scorer): the OFF and ON64 contigs share a 7830 bp exact block and
ON64 is approximately OFF rotated at offset 7368. Best rotation scores found
by a coarse search were OFF 8989.26 and ON64 8958.29 (delta -30.97), against
the canonical OFF 8247.99 / ON64 6449.51 (delta -1798.47). The 520 UMIs of the
case are a perfect one-to-one match to the 520 generator molecule labels (no
UMI collision or split).

## Cases

All cases are regenerated deterministically from the v4 generator and the
same seeds; the v4 data root was retired as regenerable. Read digests are
verified against the v4 `case-manifests.json` before use where the case is a
v4 case.

1. `EXACT`: `jackpot-dense` seed 1082, 20000 pairs, 520 molecules, fixed 270
   insert (`pcr_jackpot-jackpot-m520-s1082`). All four file digests must equal
   the v4 case-manifest entry.
2. `SPLIT`: byte-identical reads to EXACT except each pair's `UB:Z` token on
   both mates is replaced by a unique deterministic 12 nt UMI (pair index
   encoded in base 4 with an `AC` prefix). Sequences and qualities unchanged.
3. `SPLIT-TOP`: EXACT with only the pairs of the single UMI having the largest
   pair count (ties: lexicographically smallest UMI) alternating between two
   new UMIs. All other pairs unchanged.
4. `POS-DENSE`: `independent-dense` seed 1082, 520 pairs, 520 molecules
   (`pcr_jackpot-independent-m520-s1082`); v4 replay reference.
5. `NEG-CLONAL`: `clonal` seed 1082, 10000 pairs, 1 molecule
   (`pcr_jackpot-clonal-m1-s1082`); v4 replay reference.
6. `NEG-ZERO`: `jackpot-dense` seed 1081 (`pcr_jackpot-jackpot-m520-s1081`),
   a v4 zero-delta seed.
7. `POS-WIDTH-HARD`: `independent-width` seeds 1096 and 1097, 1040 molecules,
   subsampled by keeping pairs with `index % 4 != 3` (780 molecules/pairs),
   so OFF is not saturated as it was at 1040 in v4.
8. `NEG-WIDTH-HARD`: `jackpot-width` seeds 1096 and 1097, 40000 pairs, 1040
   molecules, subsampled by keeping pairs with `index % 4 != 3` (30000 pairs).

Subsampling keeps both mates of a pair and preserves each pair's UMI.

## Arms

The seven binaries are the sealed v4 binaries built from the same source tip
`b78b17df` (no source change is made by this experiment):

| arm | binary | sha256 |
|---|---|---|
| OFF | `ivanka-off` | `3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd` |
| ON16 | `ivanka-on16` | `18b7da7c12cbe70b73308a9abea26873568f0fa8e65020e30bbd7d93dff661e7` |
| ON32 | `ivanka-on32` | `a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7` |
| ON64 | `ivanka-on64` | `bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83` |
| ON96 | `ivanka-on96` | `5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664` |
| ON128 | `ivanka-on128` | `f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694` |

Case x arm matrix (23 arms):

- EXACT: OFF, ON16, ON32, ON64, ON96, ON128 (6).
- SPLIT: OFF, ON64 (2).
- SPLIT-TOP: OFF, ON64 (2).
- POS-DENSE: OFF, ON64 (2).
- NEG-CLONAL: OFF, ON64 (2).
- NEG-ZERO: OFF, ON64 (2).
- POS-WIDTH-HARD (2 seeds): OFF, ON64 (4).
- NEG-WIDTH-HARD (2 seeds): OFF, ON64 (4).

Every invocation uses an empty environment and argv exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm-output>.fasta`. No seeds, cap, insert, truth, audit or label
argument. Truth stays sealed until every output is sealed by digest.

## Metrics (fixed above)

- Canonical score S: the v4 canonical single-truth `score_panel` (unchanged),
  `10000 * best distinct contig local-alignment points / truth length`.
  Canonical delta = S_ON - S_OFF.
- Rotation-normalized score R: for a contig c of length n, search
  k = 0,10,20,... < n with `score_panel([c[k:]+c[:k]])`; take the smallest
  k0 attaining the maximum; then search k in [k0-9, k0+9] modulo n at step 1
  and take the maximum (ties: smallest k). R = that maximum. Rotation delta =
  R_ON - R_OFF. The same rule is applied to every arm, including OFF.
- Content Jaccard J: canonical 31-mer sets of all contigs of two arms;
  J = |A and B| / |A or B|.
- Distinct-molecule support: for each 500 bp window of the OFF contig
  (starts every 250 bp), the number of distinct `UB:Z` UMIs among reads
  carrying at least one exact 31-mer in that window. Report min/median/max.

## Gates (binding)

- G1 replay identity: EXACT's R1, R2, truth and molecule-label sha256 equal
  the v4 case-manifest entry; EXACT OFF and ON64 FASTA sha256 equal the v4
  sealed `out-v4/off` and `out-v4/on64` outputs.
- G2 control replays: NEG-CLONAL canonical delta <= -100; NEG-ZERO canonical
  delta >= -50; POS-DENSE canonical delta >= +50.
- G3 arms: every arm exits rc 0 and writes a nonempty FASTA.
- G4 representation: EXACT rotation delta at cap 64 >= -50.
- G5 cap staircase: report EXACT rotation and canonical deltas for each cap
  {16,32,64,96,128}; descriptive, and the cap at which the canonical delta
  first becomes >= -50 is named.
- G6 copy causality: SPLIT canonical delta >= -50 AND SPLIT-TOP canonical
  delta >= -50.
- G7 support: EXACT OFF-contig distinct-molecule support median >= 4.
- G8 width probe: POS-WIDTH-HARD mean canonical delta >= +50 with no case
  negative and both cases positive; NEG-WIDTH-HARD mean canonical delta
  >= -50.

## GO / NO-GO rule (binding)

- B1 = G1 and G3. If B1 fails: stop, report the precise finding, do not tune
  thresholds or rerun under this predeclaration.
- B2 = G2.
- B3 = G8.
- B4 primary mechanism, evaluated in order:
  - if G4 holds: mechanism = `representation` (H-R);
  - else if G6 holds: mechanism = `amplification-copy-count` (H-A);
  - else: mechanism = `independent-fragment-evidence` (H-B).
- G7 is reported descriptively with the mechanism; it does not override B4.
- Final GO iff B1 AND B2 AND B3 AND B4 is H-R or H-A. Otherwise NO-GO with
  each failing condition named. An H-B mechanism is always NO-GO.

## Falsifiable predictions (recorded before the run)

- P1: G4 holds (H-R), because the ON64 and OFF contigs already share most of
  their sequence and their best rotations score within ~31 points.
- P2: the canonical delta is already >= -50 at ON96 or ON128 if the cap value
  64 is the cause; if ON96 still shows the ON64 contig, the two-entry
  admissibility rule (not the cap value) causes the origin change.
- P3: SPLIT canonical delta >= -50 (copy-count causality) if the cap is the
  cause.
- P4: POS-WIDTH-HARD is independent-improved at 780 molecules.
- P5: NEG-CLONAL is suppressed and NEG-ZERO is within -50.

## Explicit limits

- Native-only synthetic experiment: no MiCall, no container, no physical data,
  no qualification or enablement claim. The feature stays default-off.
- The rotation-normalized score is a diagnostic defined here; it is not the
  canonical v4 metric and does not reopen v4.
- Rotation search selects the best origin post hoc using truth, as all
  scoring here does; it is applied symmetrically to every arm.
- Exact UMI equality is molecule identity in these pools (520/520 one-to-one
  in EXACT); SPLIT and SPLIT-TOP deliberately violate that identity as causal
  perturbations, not as claims about real data.
- Pair-count upper bounds are not assembler placement copies; the extension
  gate counts read placements, so one pair can contribute two copies.
- The width-hard cases are subsampled from predeclared pools; they test the
  rule at reduced coverage, not a biological amplification rate.
