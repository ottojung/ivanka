# QMET! approximate residual explained test (2026-12-21)

Branch `qmet/ppLNcNeN5UAdTOaTy7TtPv-approx-residual`, commit
`3960398ab0458dbecbde329a95de2332213d42f0`, based on
`origin/maxloop/next` `5a451642ad9fd1db506bd2884d889ade766bd77e`.
This is a native assembler proxy, never a QMET! claim: only the measuring
loop's 662-row campaign decides QMET!.

## Change

The residual pass drops a read pair only when both mates occur verbatim in
the contigs that explain the current round. A mate carrying a sequencing
error or unknown end bases is then re-assembled as if it were novel, which
spends work on sequence the contigs already represent.

The new default-off Cargo feature `residual-approx-explained` accepts a mate
when some contig position matches it with at most 2% mismatches (floor of
`len * 2 / 100`; 3 for a 150 nt read). N in the read is a wildcard; N in a
contig is an unknown base and counts as a mismatch, so a mismatch-free seed
window is always an indexed ACGT 31-mer.

Search uses the existing 31-mer start index. At most `limit` positions can
mismatch, so among `limit + 1` disjoint 31-mer windows one must match
exactly; each exact seed hit is verified over the whole needle with early
exit. When the windows cannot be disjoint, or a seed contains N and has no
exact anchor, the filter falls back to scanning every contig position with
the same mismatch predicate, so the answer is exact for the defined test,
never merely heuristic.

Without the feature the dispatch calls the unchanged exact test, so the
default build is byte-identical.

## Validation on the committed tree

- `cargo fmt --check`: pass.
- `cargo test --release --locked --all-targets`: 251 + 51 + 13 + 6 tests
  pass, 0 failed, both with default features and with
  `--features residual-approx-explained`.
- CI clippy deny set (`cargo clippy --locked --all-targets -- -D
  clippy::correctness -D clippy::suspicious -D clippy::perf -D
  clippy::complexity`): exit 0; only non-denied style warnings.
- `benchmarks/reference_isolation.py`: pass.

## Native output-identity and metric comparison

Method: release binaries of `origin/maxloop/next` 5a451642 (base), of this
branch with default features, and of this branch with
`--features residual-approx-explained` run with the ordinary invocation
`ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fasta`.
CPU is child user+sys from `os.wait4`; peak RSS is `ru_maxrss`. Metrics come
from the repository evaluator `benchmarks/known_truth_eval.py`, applied only
after assembly: best global affine alignment of each hidden truth to the
best contig (match +1, mismatch -1, gap open -2, extend -1), summed over
truths, plus exact truth haplotypes recovered. A case whose assembler output
is empty counts 0, since it explains nothing (12 low-depth cases do).

Synthetic inputs: `/workspace/ivanka-synthetic-abundance15-464-20261117`
(29 families x 16 seeds = 464 cases, `normal_pairs` 10000). Only `reads/`
was given to the assembler; `hidden-truth/` was read by the evaluator.

Default build against base: **464/464 outputs byte-identical**, so no
metric can change. The paired CPU ratio median is 1.000 (parallel runs,
noise only).

Feature-enabled build against base: 450/464 outputs byte-identical, 14
changed and all disclosed below.

| measure | base 5a451642 | feature on |
| --- | ---: | ---: |
| summed truth alignment, all 464 | 1,407,554 | 1,445,758 (+2.71%) |
| exact truth haplotypes recovered | 17 | 17 |
| changed cases / 464 | - | 14 |
| changed cases worse by more than 100 | - | 2 |
| changed cases better by more than 100 | - | 4 |
| median per-case truth delta | - | 0 |

The aggregate gain is dominated by one case (`complex_mixture-s009`,
+35,565); the changed-case sum goes 98,086 -> 136,290 and the median case
is unchanged. This is a cost reduction with a mixed, not a demonstrated
uniform, quality change.

Every changed output with its deltas:

| case | FASTA bytes | truth alignment | exact truth haplotypes | CPU s | max RSS MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| complex_mixture-s000 | 20345 -> 22176 | -4079 -> -4404 | 0 -> 0 | 2.78 -> 4.11 | 28 -> 33 |
| complex_mixture-s003 | 19801 -> 21445 | -3850 -> -3877 | 0 -> 0 | 2.25 -> 3.50 | 29 -> 29 |
| complex_mixture-s005 | 21446 -> 31109 | 32034 -> 34168 | 0 -> 0 | 2.31 -> 3.09 | 25 -> 38 |
| complex_mixture-s006 | 19317 -> 28881 | 34248 -> 34748 | 0 -> 0 | 1.55 -> 1.79 | 27 -> 30 |
| complex_mixture-s007 | 20332 -> 20322 | 32508 -> 32508 | 0 -> 0 | 2.17 -> 1.74 | 28 -> 27 |
| complex_mixture-s008 | 29485 -> 29398 | -3943 -> -3950 | 0 -> 0 | 3.25 -> 2.67 | 33 -> 34 |
| complex_mixture-s009 | 21253 -> 21323 | -4108 -> 31457 | 0 -> 0 | 3.46 -> 2.15 | 27 -> 26 |
| complex_mixture-s010 | 19979 -> 27742 | -3930 -> -3930 | 0 -> 0 | 2.97 -> 2.43 | 31 -> 31 |
| complex_mixture-s014 | 28891 -> 19271 | -3780 -> -3786 | 0 -> 0 | 1.54 -> 1.51 | 27 -> 26 |
| homopolymer_slippage-s015 | 9691 -> 12993 | -949 -> -949 | 0 -> 0 | 1.99 -> 2.13 | 19 -> 19 |
| minority_30pct-s004 | 19785 -> 19785 | 18686 -> 18678 | 0 -> 0 | 3.58 -> 2.61 | 24 -> 25 |
| minority_30pct-s008 | 22291 -> 21711 | 16175 -> 16691 | 0 -> 0 | 2.69 -> 2.50 | 26 -> 25 |
| minority_30pct-s014 | 19414 -> 31486 | -1919 -> -1919 | 0 -> 0 | 3.28 -> 2.19 | 26 -> 27 |
| pcr_jackpot-s008 | 374 -> 294 | -9007 -> -9145 | 0 -> 0 | 0.45 -> 0.49 | 19 -> 25 |

## Physical control set

Twelve real physical FASTQ inputs recovered from the campaign's preserved
`physical-inputs` directories (R090, R098, R107, R111, R120, R127, R131,
R142, R152, R169, R184, R198), run with the same ordinary invocation and no
truth. Default build and feature build are both byte-identical to base on
all twelve: 12/12.

| sample | bytes (all three) | CPU s base -> feature on | max RSS MB |
| --- | ---: | ---: | ---: |
| R090 | 386 | 7.82 -> 7.16 | 181 -> 160 |
| R098 | 386 | 9.26 -> 5.30 | 105 -> 80 |
| R107 | 4384 | 170.04 -> 160.10 | 160 -> 156 |
| R111 | 1269 | 14.17 -> 9.99 | 146 -> 140 |
| R120 | 1304 | 20.91 -> 18.66 | 561 -> 559 |
| R127 | 2339 | 11.43 -> 12.18 | 119 -> 116 |
| R131 | 2846 | 16.89 -> 14.30 | 222 -> 219 |
| R142 | 1263 | 11.96 -> 10.11 | 210 -> 203 |
| R152 | 325 | 0.04 -> 0.06 | 17 -> 17 |
| R169 | 330 | 7.79 -> 6.41 | 179 -> 172 |
| R184 | 339 | 26.73 -> 20.92 | 255 -> 244 |
| R198 | 323 | 2.45 -> 1.30 | 40 -> 32 |

## CPU evidence

Retired instructions are not readable on this host (no `perf`), so CPU time
is the proxy. Serial paired run over 20 evenly spaced synthetic cases on an
idle machine, alternating the order: 20.53 s -> 17.67 s (-13.9%), median
per-case ratio 0.863, mean 0.922. Parallel full-cohort runs give a paired
median of 0.904; the twelve physical controls give 0.845. Peak RSS is not
consistently reduced (changed cases move by -1 to +13 MB; physical controls
are equal or lower).

## Limits

- Native assembler proxy only: no MiCall, no 662-row campaign, no P0-P5 or
  QMET! claim.
- CPU time is not retired instructions; the loop measures instructions.
- The synthetic cohort is the current HXB2 v4 development split; the
  physical controls are twelve samples, not the 198-sample cohort.
- The feature is default-off; it becomes default only with native evidence
  as the issue requires, and the merge decision is separate from this
  branch's identity result.
