# Revisit truncation-band rejection (2026-12-22)

Branch `qmet/n42vm4-revisit-truncation-band-20261222`, based on
`origin/maxloop/next` `9fec15c1cece31c8cdbbf4d39b8db7380eb635f2`.
This is native development evidence, never a P1 pass or a QMET! claim: the
formal 464-case campaign and QMET! belong to the measuring loop.

## Change

`src/assembler/run_seed/assembly/primary/revisit.rs` accepts a revisited
seed only when the product is genuinely distinct from the accepted contig it
was deferred from. The bounded revisit introduced by `7ac984da` (PR #1221)
checked containment and `near_copy` (>=95% shared 31-mers) but not length.
On `complex_mixture-s008` it accepted a 17,430-nt truncation of an 18,550-nt
composite (94.0% length, 57.8% shared 31-mers): not a near-copy by k-mer
share, but not a second haplotype either. The truncated contig displaced the
composite, after which the 18,550-nt fusion split no longer fired:
`truth_1` fell from 0.9344 (seed-skip state) to 0.0.

`keep::distinct_length(owner, revisited)` now keeps a product that is
full-length (>=95% of the owner: a second haplotype hidden in a mosaic) or
clearly shorter (<90%: a distinct element), and rejects only the
`[90%, 95%)` band between them, which is the owner with a divergent tail, a
truncated re-walk. The check is source-blind; no truth, reference, cohort,
MiCall, gate, threshold, roster or RAM rule changes.

This is a bounded improvement, not a repair of the whole `complex_mixture-s008`
regression: the earlier `0461c053` seed-skip loss is untouched, and
`equal_strains-s014` is untouched (the fix changes exactly one score in
464; three further outputs change representation with identical scores).

## Predeclaration

Fixed before building or measuring the candidate (the full text is sealed in
`/workspace/DrQn8Dbr-jshCHOLY4-20261222-evidence/PREDECLARATION.md`,
SHA256SUMS-verified):

- Sealed native B comparator (`scores-B.json`, source `353582c7`).
- G1: `complex_mixture-s008` `truth_1` fraction >= 0.90 (B 0.0).
- G2: `equal_strains-s000` both per-truth fractions >= B - 0.005.
- G3: every one of the 15 predeclared panel cases >= B - 50, and
  `complex_mixture-s013` `truth_1` >= B - 0.005.
- G4 on the full 464: raw truth sum >= B `4,045,830.6`, and no case's
  minimum per-truth fraction more than 0.05 below B.
- Any failure is NO-GO; no guard would be shipped.

The first predeclared hypothesis (accept only >=95% owner length) was
measured NO-GO before this one: it recovered s008 but broke
`complex_mixture-s013` (`truth_1` 0.9310 -> 0.0).

## Validation on the committed tree (`9fec15c1` + patch)

- `cargo fmt --all -- --check`: pass.
- `cargo test --locked --offline --release`: 281 + 53 + 13 + 6 tests pass,
  0 failed.
- CI clippy deny set (`cargo clippy --locked --all-targets -- -D
  clippy::correctness -D clippy::suspicious -D clippy::perf -D
  clippy::complexity`): exit 0.
- Reference isolation: `benchmarks.test_reference_isolation`, 21 tests, OK.
- All 1,392 cohort input digests match the pinned cohort manifest.

## Native 464-case A/B at the current policy tip

Both arms built from exact source at `9fec15c1` with
`cargo build --release --locked --offline`; base ELF
`9494d7859aaf9c3379457bd110f87a7b45bc6e518ec8cd7517a115345ed0c457`,
fixed ELF
`782b702af023dfff7d9a753acd5a8bdc9cbf39f8f6521b4cfde2c45dd430c8d9`.
Harness exactly as the sealed sweep: empty child environment, only
`--reads1/--reads2/--output`, RLIMIT_CPU 2400 s, RLIMIT_RSS 4e9, timeout
2400 s, nice 10, six workers. Truth is opened only after assembly.

- Base 464 raw sum `4,045,830.6006`; fixed `4,050,316.6835`
  (`+4,486.0829`).
- Exactly one case changes score: `complex_mixture-s008`,
  `721fe99d...` -> `d62ed6e1...`, score `4995.8558` -> `9481.9387`,
  per-truth `(0.9992, 0.0)` -> `(0.9620, 0.9344)`.
- Four outputs change byte-wise in total: the s008 one above plus
  `adapter_tails-s004` (`edf10fda...` -> `b075bac1...`, 3956 bytes),
  `adapter_tails-s007` (`7ea5b602...` -> `07d6dbe6...`, 4922 -> 4923
  bytes) and `adapter_tails-s014` (`619c1133...` -> `ad4e705b...`, 4266
  bytes). Their scores and per-truth fractions are identical; they are
  disclosed as representation-only changes. The remaining 460 outputs are
  byte-identical.
- The base tip outputs are byte-identical to the sealed `353582c7` B sweep
  on all 464 cases, so the claimed B-anchored numbers apply unchanged at
  the tip.

Independently re-scoring the sealed B and fix2 output trees reproduces the
same pair exactly: `4,045,830.6006` -> `4,050,316.6835`, one score-changed
case (`complex_mixture-s008`) and the same four output-changed cases
(`adapter_tails-s004`, `-s007`, `-s014`, `complex_mixture-s008`) with the
same SHA-256 values as above.

Determinism: `complex_mixture-s008`, `clonal-s008` and
`equal_strains-s000` rerun, 3/3 byte-identical.

## Reconciling the integrated `equal_strains-s014` row

The 07:57Z checkpoint reported sealed integrated B raw `5765.217` while the
native B arm scores `7918.914` on the same case. This is a harness
difference, not a stale row and not a different ELF:

- The sealed integrated output `assembly_*/contigs.fasta` has SHA-256
  `5628506f7c817ceb1612566b1110109e0df7040962948d0bd8254db538ad191d`.
  Its `podman.log` records assembly on `/results/scratch/trimmed1.fastq`;
  MiCall's `run_denovo` passes its quality-trimmed FASTQs to Ivanka
  (`micall/drivers/sample.py`, `denovo(trimmed1_fastq, trimmed2_fastq, ...)`),
  while the native 464 harness passes the raw cohort FASTQs.
- Running the exact mounted artifact (`artifacts/B/ivanka`,
  `8e9e897a...`) on MiCall-trimmed reads reproduces `5628506f...` exactly,
  with the same `index built: 44977 keys` line as the sealed log. On raw
  reads the same artifact is deterministic at `0cca177d...` (8/8 runs,
  `index built: 45005 keys`).
- The same check on the A artifact (`72597f6e...`) reproduces the sealed
  integrated A output `cd50649d...` from trimmed reads, while raw reads give
  `bdd5cab0...`.

Exact reconciled values for `equal_strains-s014`:

| arm / input | output SHA-256 | raw score | per-truth |
| --- | --- | ---: | --- |
| native B, raw reads | `0cca177d...` | 7918.9143 | 0.9349 / 0.6489 |
| integrated B, trimmed reads | `5628506f...` | 5765.2172 | 0.9527 / 0.2004 |
| native A, raw reads | `bdd5cab0...` | 9885.9251 | 0.9982 / 0.9789 |
| integrated A, trimmed reads | `cd50649d...` | 9885.9251 | 0.9982 / 0.9789 |

The B raw difference (`-2153.6971`) is therefore caused by the trimmed
reads, not by the B source; the native and integrated numbers must not be
mixed. `equal_strains-s014` remains a regression against A on either basis
and is not repaired by this change.

## Limits

- Native proxy only; the formal integrated 464-case campaign remains with
  the measuring loop.
- No integrated launch of this fix was made: the operator grant root has no
  valid unconsumed grant naming this source, and the deployed spawn
  watchdog's source (`a391f63`) differs from the candidate guard source.
  The patch and native evidence are ready for that bounded panel.
- No promotion and no `p1_pass` claim.
