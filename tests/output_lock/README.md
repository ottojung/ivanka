# Output lock

Intent 027 milestone 1: tests that break on any semantic change to the
assembler's output, added before the core is refactored.

`generate.py` writes a corpus with the synthetic benchmark generator
(`benchmarks/expanded/synthetic.py`): all 29 active families, seeds 0 and 1,
at 250, 500, 1,000, 2,000 and 4,000 read pairs, plus one 90,000-pair
ultradeep case (more than 65,535 oriented reads, which uses the wide read
index). Three cases also get plain, uncompressed FASTQ copies, and every
2,000-pair seed-0 case gets four read-derived seeds.

The test runs the release `ivanka` binary on every case with no options
(the way MiCall runs it), on the plain copies, and with eight option sets
on the 2,000-pair seed-0 cases: `--unphased-snv-audit`, `--seeds`,
`--seeds` with `--mas-anchor`, `--mas-anchor`, `--max-contigs 1` and `3`,
and `--max-pairs 400` and `120`. `manifest.tsv` records the SHA-256 of every
input file, and the exit code and the SHA-256 of every output file of every
run. The test fails when any of them differs. The produced outputs are kept
in `target/tmp/output-lock-actual/` for inspection.

Run it with:

```sh
cargo test --release --test output_lock
```

The test is ignored in debug builds, which are about five times slower; CI
runs it in its own release step. It needs `python3` (set
`IVANKA_LOCK_PYTHON` to use another interpreter).

When a change to the output is intended, regenerate the manifest and commit
it with the change:

```sh
IVANKA_OUTPUT_LOCK_UPDATE=1 cargo test --release --test output_lock
```

A changed input digest means the corpus generator changed; the test then
stops before comparing any output.
