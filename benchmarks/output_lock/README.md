# Output lock

Intent 027 milestone 1: checks that break on any semantic change to the
assembler's output, added before the core is refactored. They live outside
the Ivanka build tree (`src`, `Cargo.toml`, `Cargo.lock`, `build.rs`,
`source_lints`, `tests`), so adding or updating them never changes a
measured build.

## Generated corpus (`lock.py`, run by CI)

`generate.py` writes a corpus with the synthetic benchmark generator
(`benchmarks/expanded/synthetic.py`): all 29 active families, seeds 0 and 1,
at 250, 500, 1,000, 2,000 and 4,000 read pairs, plus one 90,000-pair
ultradeep case (more than 65,535 oriented reads, which uses the wide read
index). Three cases also get plain, uncompressed FASTQ copies, and every
2,000-pair seed-0 case gets four read-derived seeds. It also writes the
242 realistic cohort cases up to 300-fold (`benchmarks/realistic`: 2x251
and 2x301 reads with indels, contamination and within-patient diversity,
eleven designs at 5x to 300x); the 1000x and 3000x cases are left out to
keep the job short.

`lock.py` runs a release `ivanka` binary on every case with no options (the
way MiCall runs it), on the plain copies, and with eight option sets on the
2,000-pair seed-0 cases: `--unphased-snv-audit`, `--seeds`, `--seeds` with
`--mas-anchor`, `--mas-anchor`, `--max-contigs 1` and `3`, and
`--max-pairs 400` and `120`. `manifest.tsv` records the SHA-256 of every
input file, and the exit code and the SHA-256 of every output file of all
768 runs. A changed input digest means the generator changed, and the check
stops before comparing outputs.

```sh
cargo build --release
python -m benchmarks.output_lock.lock --binary target/release/ivanka
```

## Benchmark cohorts on the host (`host.py`)

`host.py` runs the same binary, as MiCall runs it, on the 198 physical
samples and the 464-case synthetic cohort kept on the benchmark host, and
compares exit codes and output digests with `host-manifest.tsv`, which holds
digests only, never reads or sequences.

```sh
python -m benchmarks.output_lock.host --binary target/release/ivanka \
  --physical-spec PHYSICAL_SPEC.json --synthetic-cohort COHORT_DIR
```

## Intended changes

When a change to the output is intended, rerun either check with `--update`
and commit the new manifest with the change.
