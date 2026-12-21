# OUJ P1 equal-strain s007-s013 experiment results (2026-12-21)

Owner: agent jlFA5boAJZ6jpTxml3lvxy-cheer. Host marceline-dev. Repository
https://github.com/ottojung/ivanka.git. This runs the predeclaration in
`p1-equal-strain-s007-s013-predecl-20261221.md` (commit 9ef70b18, sha256
`db078f21cab05c33be57760731a057656ce997125a138477ff889be5d9567b1a`) without
changing its cases, arms, metric, validity gates or GO rule. Native direct
runs only: no sealed campaign, no operator grant, no MiCall, no truth or
reference in assembly.

## Verdict

- Experiment 1 (pair-unexplained rescue, A1): **NO-GO**. All five primaries
  are exact score ties with A0; the predeclared falsifier is met. A1 also
  fails the contract test `seeds::golden::supplied_seed_is_extended_with_its_original_reads`
  (extra contig `ivanka_2 len=471` where the golden output has one contig).
- Experiment 2 (divergence-relative discordance, B1): **NO-GO**. No primary
  improves. Weaker-truth fractions: s009 -0.0236, s011 -0.3621, s013 -0.0042,
  s007 and s012 identical. This violates "no primary regression > 0.01".
  minority_30pct-s010 is unchanged (4995.87); all controls tie exactly; the
  canonical Rust suite passes.
- H2 (phase-split discordance is blind to low-divergence strain switches):
  **not supported** on the predeclared GO rule. It is not positively refuted,
  because of the saturation caveat below.

## Saturation caveat

At both predeclared bases the five primaries already recover both truths on
`raw_multitruth_exclusive_alignment_v1`, weakest-truth fractions 0.995-0.999
(A0 at 3e163faa: 9986.01, 9973.03, 9976.13, 9975.14, 9979.26; at the plan's
alternate base 669c4647: 9988.09, 9989.12, 9988.59, 9989.14, 9977.21). The
maximum possible GO gain is below 0.005, far under the +0.05 threshold, so
this experiment cannot discriminate the mechanism. The severe equal-strain
failures that motivated the issue are not reproduced by the current raw P1
metric at these tips; they belong to the covered MiCall score or to older raw
states. Testing them needs a covered comparison under the normal P1 grant.

Outside the predeclared decision: minority_30pct-s010 scores 9704.26
(truth_1 0.9447) at 669c4647 but 4995.87 (truth_1 0.0) at 3e163faa.

## Measurements

| case | A0 3e163faa | A1 | B1 | A0 669c4647 |
|---|---|---|---|---|
| equal_strains-s007 | 9986.01 | 9986.01 | 9986.01 | 9988.09 |
| equal_strains-s009 | 9973.03 | 9973.03 | 9736.70 | 9989.12 |
| equal_strains-s011 | 9976.13 | 9976.13 | 6777.40 | 9988.59 |
| equal_strains-s012 | 9975.14 | 9975.14 | 9975.14 | 9989.14 |
| equal_strains-s013 | 9979.26 | 9979.26 | 9958.50 | 9977.21 |
| minority_30pct-s010 | 4995.87 | - | 4995.87 | 9704.26 |

Controls (clonal-s000/s011, discordant_pairs-s000/s011) are exact score ties
for A1 and B1 against A0 at the same base, with one contig each; A1 differs in
FASTA bytes on the two s011 controls but not in score, B1 is byte-identical.

## Evidence and validation

Full bundle: `/workspace/jlFA5boAJZ6jpTxml3lvxy-cheer-ouj-p1-20261221/evidence/`
(REPORT.md, identity.txt, COMMANDS.txt, panel-summary.md, controls.json,
mechanism1.patch, mechanism2.patch, per-arm FASTA/scores/logs, test logs,
SHA256SUMS). The two mechanisms are local experimental commits only; the
patches are the artifact and are not proposed for main. `cargo fmt --check`
is clean on both arms; B1 passes `cargo test --locked`, A1 fails only the
contract test above.
