# Read-backed reservoir development champion — 2026-12-06

Development promotion only, not P1 qualification, a new P0 pass, cohort
adoption, or a production release. Retain Alpha.8 and all prior receipts.

Exact measured Rust source: `81ef654f46936cfe0263ac24ef96121147d17a61`
(PR #960, incorporating PR #955). Direct-CLI artifact SHA256:
`6d515e87b286410690363beef3a3462c55b46d81da1803cf207241939f492a84`.
Frozen MiCall portable overlay SHA256:
`06d03121f3b8495319e95ab754c634b255a3e69442ecab3363e5c7b2ad1dff7b`.

The candidate preserves a bounded pre-pruning path reservoir and tests
paired-read support when the normal path selector emits one contig.
Candidate pairs must have comparable lengths, high read-covered breadth,
at least 90% union of placeable pairs and at least 10% exclusive support
for each path. Replacing an established path requires at least 25% net
gain in explained pairs unless the pair passes the explicit mosaic-split
rule. This heuristic was motivated by a diagnosed loss in PR #955;
the present fixed roster is development evidence, not an independent
validation cohort. No reference, truth, or expected genome length
enters the assembler. The reservoir does not create new sequence.

## Fixed native regression screen

All 758 inputs completed: 464 original synthetic, 96 calibrated
replacement and 198 physical. All 198 physical and all 96 replacement
FASTA files are byte-identical to the pair-cover champion. Of 144
multi-truth inputs, 15 improved, 129 were unchanged and none regressed.
Mean exclusive raw alignment 9178.425227858364 -> 9693.370518810047
(+5.610388%). Across the whole roster, 743/758 outputs are byte-identical.
The previous PR #955 regression was restored to the champion output.

## Frozen MiCall evidence

Actual integrated scores, rederived from terminal-bound raw outputs
under the founder's hybrid scoring policy. Whole-container sampled RSS
is shown in bytes for comparable observations, not a formal RAM gate.

| Input | Prior formal champion raw | PR955 raw | PR960 raw | Prior formal champion RSS | PR960 RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| complex_mixture-s004 | 4982.396189 | 9975.135532 | 9975.135532 | 451153920 | 485085184 |
| equal_strains-s008 | 4924.226697 | 9907.090961 | 9907.090961 | 370216960 | 376336384 |
| minority_30pct-s014 | unavailable | 4666.804209 | 4986.589643 | unavailable | 371343360 |

The first two paired improvements approximately double the previous
formal integrated raw score; their sampled RSS rises 7.52% and 1.65%.
The regression case restores the previous native score in an integrated
run, but has no matching formal champion observation in the selected
readback. No full integrated roster, P1 floor, RAM dominance, or new
physical pipeline equivalence is claimed. Some complex/equal mixtures
remain below their rival floors. The P0 measured checkpoint is preserved.

## Evidence

- Fixed native screen: `/workspace/ivanka-development-20261206T0302Z/reservoir-safe-screen.jsonl`;
  SHA256 `2f65f24dfea9c2967d797b7ec1486daa924e060cf55952879dbc2d80335dfb5b`.
- Reverified integrated raw evidence:
  `/workspace/ivanka-development-20261206T0339Z/integrated-raw-results.json`;
  SHA256 `2ac61b350855b532943c575337f3258f386b2a1d59e027c3fb078b7f4f8ab620`.
- Integrated publication request
  `6913af5a5f2c81dfd5feb39e187d9e154784b4af4e918ef7b99bd4302bfbeb06`.
  Actual signed publication remains separately verified, not inferred
  from registration or promotion.
- Exact Rust source: 189 local Rust tests, formatting, canonical Clippy,
  21 reference-isolation tests, and both exact-source GitHub CI checks passed.

Promote this coherent Rust implementation while preserving the prior
formal selected-candidate campaign identity. New formal measurements
require an exact source/image binding; never combine the two candidates
within one qualification matrix.
