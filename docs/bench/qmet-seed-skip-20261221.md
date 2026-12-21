# QMET! seed-skip increment (2026-12-21)

Branch `qmet/g590XLgvYu8ZJzlxpKiCzo-seed-skip`, first commit
`05e095a0edacd401c9413988b4e7d1594a9a2494`, based on
`origin/maxloop/next` `98c2fba8557ab417894719dfbc385f399a943210`.
This is a native assembler proxy, never a QMET! claim: only the measuring
loop's 662-row campaign decides QMET!.

## Change

The high-depth rescue pass (`src/assembler/run_seed/assembly/deep.rs`) used
to re-extend every high-count seed that was not already attempted, even
when its canonical 31-mer already lay inside an accepted contig. Extension
is deterministic, so such a seed mostly re-walks sequence that is already
represented, consuming the bounded rescue budget. `keep::represented`
checks exact canonical 31-mer coverage of the accepted contigs, and the
rescue skips a seed when it is covered. The contig list grows during the
pass, so contigs accepted by the rescue itself are checked as well.

The primary pass is deliberately unchanged. Its own skip was measured
(below) but it changes the frozen contract fixture outputs, so it is left
for a separate decision instead of being folded into this increment.

## Validation on the committed tree

- `cargo fmt --all -- --check`: pass.
- `cargo test --release --locked --all-targets`: 245 + 51 + 13 + 6 tests
  pass, 0 failed. The contract fixtures are byte-identical.
- CI clippy deny set (`cargo clippy --locked --all-targets -- -D
  clippy::correctness -D clippy::suspicious -D clippy::perf -D
  clippy::complexity`): pass.
- `benchmarks/reference_isolation.py`: pass. The script is absent from
  `maxloop/next`; the copy from `origin/main` was run against this tree
  and removed afterwards.

## Native output-identity and metric comparison

Method: build `origin/maxloop/next` 98c2fba8 and this branch as release
binaries, run both with the ordinary invocation
`ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fasta`,
and compare FASTA bytes. Metrics come from the repository evaluator
`benchmarks/known_truth_eval.py`, applied only after assembly: best
global affine alignment of each hidden truth to the best contig
(match +1, mismatch -1, gap open -2, extend -1), summed over truths,
plus exact truth haplotypes recovered.

Synthetic inputs: the canonical HXB2 v4 development cohort at
`/workspace/ivanka-synthetic-abundance15-464-20261117` (29 families x 16
seeds = 464 cases, `normal_pairs` 10000, quality profile
`e0f68077...`, manifest `cohort.json`). Only `reads/` was given to the
assembler; `hidden-truth/` was read by the evaluator after each run.

Aggregate over 464 cases:

| measure | base 98c2fba8 | branch 05e095a0 |
| --- | ---: | ---: |
| outputs byte-identical to base | - | 423 / 464 |
| summed truth alignment | 1,392,991 | 1,407,554 (+1.05%) |
| exact truth haplotypes recovered | 17 | 17 |
| cases worse by more than 100 alignment points | - | 6 |
| cases better by more than 100 alignment points | - | 7 |

The median per-case truth-alignment delta is 0. The change is a cost
improvement with neutral aggregate output quality, not a demonstrated
quality gain.

Every changed output (41 cases) with its deltas:

| case | FASTA bytes | truth alignment | exact truth haplotypes | user CPU s |
| --- | ---: | ---: | ---: | ---: |
| adapter_tails-s000 | 6024 -> 5608 | 2347 -> -2459 | 0 -> 0 | 1.09 -> 1.09 |
| adapter_tails-s001 | 5223 -> 5223 | 685 -> 685 | 0 -> 0 | 0.81 -> 1.01 |
| adapter_tails-s002 | 5778 -> 5778 | 1817 -> 1817 | 0 -> 0 | 1.14 -> 0.87 |
| adapter_tails-s003 | 3423 -> 2786 | -2843 -> -4117 | 0 -> 0 | 1.11 -> 0.98 |
| adapter_tails-s004 | 3676 -> 3676 | -2337 -> -2337 | 0 -> 0 | 1.19 -> 0.75 |
| adapter_tails-s005 | 6288 -> 6288 | -2013 -> -2013 | 0 -> 0 | 1.27 -> 1.07 |
| adapter_tails-s006 | 5716 -> 4258 | -2395 -> -1182 | 0 -> 0 | 1.06 -> 0.81 |
| adapter_tails-s011 | 9527 -> 9527 | 9326 -> 9326 | 0 -> 0 | 1.16 -> 1.05 |
| adapter_tails-s013 | 5916 -> 5317 | -2258 -> 952 | 0 -> 0 | 1.23 -> 1.01 |
| adapter_tails-s014 | 4814 -> 4458 | -101 -> -3534 | 0 -> 0 | 1.11 -> 0.91 |
| adapter_tails-s015 | 6000 -> 6000 | 2275 -> 2275 | 0 -> 0 | 1.02 -> 0.98 |
| complex_mixture-s000 | 20774 -> 20345 | -4140 -> -4079 | 0 -> 0 | 4.53 -> 3.55 |
| complex_mixture-s001 | 19832 -> 19832 | 32434 -> 32402 | 0 -> 0 | 2.18 -> 1.96 |
| complex_mixture-s005 | 21446 -> 21446 | 32034 -> 32034 | 0 -> 0 | 3.77 -> 2.86 |
| complex_mixture-s006 | 19317 -> 19317 | 34248 -> 34248 | 0 -> 0 | 3.26 -> 2.40 |
| complex_mixture-s007 | 20342 -> 20332 | 32508 -> 32508 | 0 -> 0 | 3.45 -> 2.84 |
| complex_mixture-s008 | 29485 -> 29485 | -3943 -> -3943 | 0 -> 0 | 6.13 -> 4.81 |
| complex_mixture-s010 | 23646 -> 19979 | 26614 -> -3930 | 0 -> 0 | 3.40 -> 3.95 |
| complex_mixture-s011 | 28887 -> 19283 | -3789 -> -3789 | 0 -> 0 | 2.04 -> 1.84 |
| complex_mixture-s012 | 28963 -> 19306 | 36641 -> 34451 | 0 -> 0 | 2.35 -> 1.82 |
| complex_mixture-s013 | 20798 -> 22567 | -3935 -> 29187 | 0 -> 0 | 9.96 -> 9.18 |
| complex_mixture-s014 | 19281 -> 28891 | -3786 -> -3780 | 0 -> 0 | 3.22 -> 2.38 |
| equal_strains-s000 | 19272 -> 19272 | -1887 -> -1887 | 0 -> 0 | 3.72 -> 2.98 |
| equal_strains-s001 | 19303 -> 19303 | 19204 -> 19204 | 0 -> 0 | 3.49 -> 2.75 |
| equal_strains-s002 | 19352 -> 19352 | -1927 -> -1927 | 0 -> 0 | 2.77 -> 2.54 |
| equal_strains-s003 | 20818 -> 19361 | -1898 -> -1952 | 0 -> 0 | 3.01 -> 2.74 |
| equal_strains-s005 | 19303 -> 19303 | 19213 -> 19213 | 0 -> 0 | 2.74 -> 2.16 |
| equal_strains-s006 | 19370 -> 19370 | 19274 -> 19274 | 0 -> 0 | 3.37 -> 2.14 |
| equal_strains-s007 | 19347 -> 19347 | -1836 -> -1836 | 0 -> 0 | 2.33 -> 2.27 |
| equal_strains-s008 | 36195 -> 36437 | -2123 -> 17324 | 0 -> 0 | 4.51 -> 3.76 |
| equal_strains-s010 | 20841 -> 20841 | 17606 -> -2037 | 0 -> 0 | 3.82 -> 3.15 |
| equal_strains-s012 | 19324 -> 19324 | 19232 -> 19232 | 0 -> 0 | 2.97 -> 2.02 |
| equal_strains-s013 | 19319 -> 19319 | 19235 -> 19235 | 0 -> 0 | 2.67 -> 1.90 |
| equal_strains-s014 | 20303 -> 20303 | -2063 -> -2063 | 0 -> 0 | 4.71 -> 3.91 |
| minority_30pct-s001 | 20249 -> 20248 | -1919 -> -1923 | 0 -> 0 | 3.62 -> 2.51 |
| minority_30pct-s002 | 19356 -> 19356 | 19262 -> 19262 | 0 -> 0 | 2.76 -> 1.94 |
| minority_30pct-s006 | 19372 -> 19372 | 19280 -> 19280 | 0 -> 0 | 2.46 -> 2.04 |
| minority_30pct-s007 | 20334 -> 19345 | 18274 -> 19242 | 0 -> 0 | 3.09 -> 1.91 |
| minority_30pct-s008 | 21691 -> 22291 | -2230 -> 16175 | 0 -> 0 | 4.85 -> 4.24 |
| minority_30pct-s009 | 19289 -> 19289 | -1925 -> -1925 | 0 -> 0 | 1.70 -> 1.52 |
| minority_30pct-s010 | 20767 -> 19834 | -2018 -> -1907 | 0 -> 0 | 3.68 -> 3.22 |

Physical control set: five real physical FASTQ inputs recovered from the
campaign's preserved `physical-inputs` directories (R152, R198, R098,
R142, R120), run with the same ordinary invocation and no truth.

| sample | base bytes | branch bytes | identical | elapsed s base -> branch |
| --- | ---: | ---: | --- | ---: |
| R152 | 325 | 325 | yes | 0.0 -> 0.0 |
| R198 | 323 | 323 | yes | 1.5 -> 1.1 |
| R098 | 386 | 386 | yes | 5.9 -> 4.5 |
| R142 | 1299 | 1263 | no (36 nt shorter) | 10.9 -> 8.8 |
| R120 | 1304 | 1304 | yes | 12.9 -> 10.9 |

## CPU evidence

Retired instructions are not readable on this host (no `perf`), so CPU time
is the proxy. A serial paired run over 20 evenly spaced synthetic cases
measured 17.23 s -> 13.80 s of child CPU (median per-case ratio 0.818,
mean 0.826). The five physical controls fell 15-27% each where the base
was measurable. Across the 464-case parallel runs the paired median ratio
was 0.87 for this branch; the same binary re-measured 0.78 in another
parallel run, so only the serial numbers are quoted as the estimate.
The deep rescue's novel contigs dropped from 1,043 to 37 over the cohort,
which is where the extension work disappears.

## Measured alternative not included: skip in the primary pass

Skipping represented seeds in the primary pass as well was measured with
the same harness. It changes far more: 402/464 outputs, summed truth
alignment 1,392,991 -> 2,727,019 (+96%), exact truth haplotypes 17 -> 32,
104 cases worse and 220 better by more than 100, user CPU sum
937.7 s -> 802.8 s (-14%). It also changes the frozen contract fixture
outputs (9 contract tests fail), so merging it would require updating
those expectations. That is a deliberate product decision, not part of
this increment; the data is recorded here so it can be made with evidence.

## Limits

- Native assembler proxy only: no MiCall, no 662-row campaign, no P0-P5
  or QMET! claim.
- CPU time is not retired instructions; the loop measures instructions.
- The synthetic cohort is the current HXB2 v4 development split; the
  physical controls are five samples, not the 198-sample cohort.
