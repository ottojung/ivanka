# QMET! tandem-homolog-split default (2026-12-21)

Branch `qmet/5rbNIUM9HsrKdBgI4N2th2-tandem-homolog-split`, based on
`origin/maxloop/next` `22dcbf1026dc11727777acc33266547fa0b18f0a`.
This is a native assembler proxy, never a QMET! claim: only the measuring
loop's 662-row campaign decides QMET!.

## Change

`tandem-homolog-split-experiment` was merged default-off at `78f75b00`
("Gate the tandem homolog split behind a default-off experiment"). The
finish pass (`src/assembler/run/finish/tandem.rs`) detects a written contig
that runs from the end of one genome into the start of a second homologous
genome through their shared terminal repeat (or wraps past its own end into
its own start), splits it into the two tandem copies, and drops a piece that
only repeats another written contig. It is reference-blind: only Ivanka's
own output is consulted.

This branch only enables the feature in the default feature set.

## Validation on the committed tree

- `cargo fmt --check`: pass.
- `cargo test --release --locked --all-targets`: 259 + 53 + 13 + 6 tests
  pass, 0 failed, with the feature enabled by default.
- CI clippy deny set (`cargo clippy --locked --all-targets -- -D
  clippy::correctness -D clippy::suspicious -D clippy::perf -D
  clippy::complexity`): exit 0.
- `benchmarks/reference_isolation.py`: PASS.

## Native output-identity and metric comparison

Method: release binaries of `origin/maxloop/next` 22dcbf10 (base) and of
the same tree with `--features tandem-homolog-split-experiment`, run with
the ordinary invocation
`ivanka --reads1 R1.fastq.gz --reads2 R2.fastq.gz --output out.fasta`.
FASTA bytes are compared directly. Metrics come from the repository
evaluator `benchmarks/known_truth_eval.py`, applied only after assembly:
best global affine alignment of each hidden truth to the best contig
(match +1, mismatch -1, gap open -2, extend -1), summed over truths, plus
exact truth haplotypes recovered.

Synthetic inputs: `/workspace/ivanka-synthetic-abundance15-464-20261117`
(29 families x 16 seeds = 464 cases). Only `reads/` was given to the
assembler; `hidden-truth/` was read by the evaluator.

| measure | base 22dcbf10 | feature enabled |
| --- | ---: | ---: |
| outputs byte-identical to base | - | 459 / 464 |
| summed truth alignment | 2,759,825 | 2,769,183 (+0.34%) |
| exact truth haplotypes recovered | 32 | 32 |
| changed cases worse | - | 0 |
| changed cases better | - | 4 |

Every changed output with its deltas:

| case | FASTA bytes | truth alignment | exact truth haplotypes |
| --- | ---: | ---: | ---: |
| complex_mixture-s003 | 49,729 -> 31,881 | -4,080 -> -3,976 (+104) | 0 -> 0 |
| complex_mixture-s010 | 41,951 -> 38,112 | 22,926 -> 28,297 (+5,371) | 0 -> 0 |
| equal_strains-s004 | 20,487 -> 20,767 | 17,041 -> 17,387 (+346) | 0 -> 0 |
| equal_strains-s014 | 23,698 -> 21,985 | 12,230 -> 15,767 (+3,537) | 0 -> 0 |
| minority_30pct-s004 | 42,312 -> 30,182 | -1,969 -> -1,969 (0) | 0 -> 0 |

Sum of changed-case deltas: +9,358. The gain is concentrated in
equal_strains-s014 and complex_mixture-s010; one case changes bytes with no
truth delta. The feature's added finish work was not timed here.

Physical control set: not run. The physical FASTQ inputs are absent on this
host: the only surviving copies are Janise-binned `physical-inputs`
manifests (physical-canary-R042/R066) whose `reads/` directories are empty.
This remains an unmet part of step 3.

## Limits

- Native assembler proxy only: no MiCall, no 662-row campaign, no P0-P5
  or QMET! claim.
- One evaluator and one development cohort; the truth metric does not
  punish extra sequence equally everywhere.
- The feature was measured alone on the current head; the campaign decides
  its QMET! effect.
