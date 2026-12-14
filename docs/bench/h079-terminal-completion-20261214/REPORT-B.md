# H079b REPORT - late terminal completion (after pair joins)

Owner: agent-VRZ83VXpfMMMNCz8YaWfi8-fury (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**GO on the predeclared adopt rule.** All gates pass: G1 all 28 cases
eligible (56/56 arms rc 0), G2 no loss on any case, G3 24 >= 4 strict wins,
G4 sum +416.8499 >= 100. Primary: **24 wins / 0 ties / 0 losses**, sum
+416.8499, min +1.0367, max +99.4614. Controls: +2.075, +11.412, +1.037,
+2.075 (all >= 0).

This is a native development GO only. It is not an integrated frozen-MiCall
measurement and does not qualify or admit the candidate.

## Mechanism

The H079 completion (conservative consensus from at least two distinct
original fragments with a 2:1 majority, entries >= 1000 nt, MAX_POLISH=512
per end, duplicate completion skipped) is called after `output::augment`
instead of before it. `output::finish` keeps only `trim_repeat`, exactly as
base. Reference-blind: only entry sequences, read overhangs and other
entries; no truth, reference, case name or score.

Monotonicity now holds at the pipeline level: `augment` only appends joins,
and completion keeps every pre-existing entry as a substring of its
completed form, so no base entry variant is replaced. The 0 losses match
that prediction; H079's -8.5726 loss was the counterexample that selected
this placement.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo`.
- Source 78cc04b0f8d449cb563f36cf65b961f9b11a2f1b.
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`.
- Candidate binary `01a00b7d339106ca7999f9aa01d0bd4164a431371d5fa7eef4ff237866d491b5`
  (preserved as `bin/ivanka-h079b`), built with
  `cargo build --release --locked --features terminal-polish-experiment`.
- Sealed predeclaration commit `f80c602ac01bab1f3ea36a5c2a28e1db88caacf2`
  (signed), before any panel arm; `evidence/plan-b.json` sha256
  `6fcb2909d3ef3b505ca1c71ad5d7b376ac73714fee7882eef5e3bc81805044d5`
  records every input/truth/manifest and both binary hashes.
- Validation: `cargo fmt --all -- --check` PASS; `cargo test --release
  --locked --features terminal-polish-experiment` PASS (229+51+13+6);
  `python benchmarks/reference_isolation.py` PASS.

## Panel and procedure

Primary (24): s008/s009/s012/s013 in complex_mixture, equal_strains,
minority_30pct, hcv_hiv_15pct, hcv_hiv_30pct, hcv_v3_15pct. Controls (4):
clonal-s005, adapter_tails-s005, ultradeep-s005, strand_bias-s005. Frozen
MiCall trim, then two arms per case under `env -i`, `timeout 2400`,
`prlimit --as=4e9 --cpu=2400`, one arm at a time holding the shared worker
lock, alternating order. Truth was opened only after both arms of a case
were terminal, for posthoc `raw_multitruth_exclusive_alignment_v1`.
All 28 are official 464-cohort cases with disclosed prior use in earlier
H-series experiments; no H079b candidate ran on them before the seal.

## Per-case deltas

| case | base | candidate | delta |
|---|---|---|---|
| complex_mixture-s008 | 9759.630 | 9859.091 | +99.461 |
| complex_mixture-s009 | 9940.613 | 9949.389 | +8.776 |
| complex_mixture-s012 | 9987.070 | 9993.798 | +6.728 |
| complex_mixture-s013 | 9748.418 | 9846.457 | +98.039 |
| equal_strains-s008 | 9907.091 | 9916.434 | +9.343 |
| equal_strains-s009 | 9989.639 | 9996.374 | +6.735 |
| equal_strains-s012 | 9987.062 | 9996.380 | +9.318 |
| equal_strains-s013 | 9978.759 | 9989.642 | +10.883 |
| minority_30pct-s008 | 9990.655 | 9993.250 | +2.596 |
| minority_30pct-s009 | 9972.028 | 9996.890 | +24.862 |
| minority_30pct-s012 | 9978.298 | 9986.046 | +7.748 |
| minority_30pct-s013 | 9982.426 | 9997.413 | +14.987 |
| hcv_hiv_15pct-s008 | 9953.446 | 9969.484 | +16.038 |
| hcv_hiv_15pct-s009 | 9969.076 | 9988.146 | +19.070 |
| hcv_hiv_15pct-s012 | 9981.941 | 9995.866 | +13.924 |
| hcv_hiv_15pct-s013 | 9967.350 | 9993.262 | +25.912 |
| hcv_hiv_30pct-s008 | 9982.924 | 9995.860 | +12.936 |
| hcv_hiv_30pct-s009 | 9982.975 | 9993.814 | +10.839 |
| hcv_hiv_30pct-s012 | 9987.072 | 9993.286 | +6.214 |
| hcv_hiv_30pct-s013 | 9990.153 | 9995.335 | +5.183 |
| hcv_v3_15pct-s008 | 9993.780 | 9994.817 | +1.037 |
| hcv_v3_15pct-s009 | 9996.372 | 9997.927 | +1.555 |
| hcv_v3_15pct-s012 | 9997.408 | 9998.963 | +1.555 |
| hcv_v3_15pct-s013 | 9976.635 | 9979.745 | +3.110 |
| clonal-s005 (control) | 9993.775 | 9995.850 | +2.075 |
| adapter_tails-s005 (control) | 9980.288 | 9991.700 | +11.412 |
| ultradeep-s005 (control) | 9998.963 | 10000.000 | +1.037 |
| strand_bias-s005 (control) | 9995.850 | 9997.925 | +2.075 |

Perfect scores are 10000 per case.

Fired evidence: every one of the 28 cases has at least one entry whose FASTA
body grew (142 entries in total), checked on sequence lines, not headers.
The `len=` label in a header is written when the entry is created and is not
updated by completion, so header lengths are stale after a polish; that is a
cosmetic pre-existing property of the experimental feature and does not
affect scoring, which reads the sequence.

## Evidence

`evidence/arms-b/<case>/{base,h079b}.{fasta,log,json}`, `evidence/plan-b.json`,
`evidence/summary-b.json`, `bin/ivanka-base`, `bin/ivanka-h079b`,
`h079b-late-placement.patch` (sha256
`d3977d950645791897df3dce70176a21193155c6086d79dbc9a259a55232f915`).
