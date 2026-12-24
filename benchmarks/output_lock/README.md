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
keep the job short. The eight mixture families (minority 5% and 30%,
complex mixture, equal strains, and the HCV-HIV and HCV-V3 mixtures at 15%
and 30%) get 20 more seeds at 2,000 pairs, and discordant pairs 20 more
seeds at 500 pairs (see "How strong the lock is").
Last, it writes the whole 464-case synthetic benchmark cohort (16 seeds of
every family at 10,000 normal pairs). The generator rebuilds it byte for
byte: all 928 read files match the digests in the cohort's `cohort.json` on
the benchmark host. It is the one generated set on which special-case
stages change the output (see "Which stages the corpus reaches").

`lock.py` runs a release `ivanka` binary on every case with no options (the
way MiCall runs it), on the plain copies, and with eight option sets on the
2,000-pair seed-0 cases: `--unphased-snv-audit`, `--seeds`, `--seeds` with
`--mas-anchor`, `--mas-anchor`, `--max-contigs 1` and `3`, and
`--max-pairs 400` and `120`. `manifest.tsv` records the SHA-256 of every
input file, and the exit code and the SHA-256 of every output file of all
2,052 runs. A changed input digest means the generator changed, and the check
stops before comparing outputs.

```sh
cargo build --release
python -m benchmarks.output_lock.lock --binary target/release/ivanka
```

## Benchmark cohorts on MiCall's own inputs (`micall_host.py`)

MiCall does not hand Ivanka the raw reads. Frozen MiCall
(`micall/core/benchmark_assembler.py`) runs it on its trimmed reads, and
adds `--seeds` with the contigs of its V3 amplicon merge when there are
any. With `--seeds`, Ivanka takes its seeded path (native fragments) and
skips the read-backed pipeline. 135 of the 198 physical samples and 32 of
the 464 synthetic cases get seeds.

`micall_host.py` replays this exactly. For each case it runs the frozen
MiCall image with a stand-in `/usr/local/bin/ivanka` that keeps the files
and options MiCall passes and then stops MiCall, runs the binary under test
on them, and compares input digests, exit code and output digest with
`micall-host-manifest.tsv` (digests only). With the beta.1 build, all 198
physical outputs and all 347 synthetic outputs that the beta.1 measuring
campaign kept are byte for byte the FASTA MiCall got in that campaign. It
takes about four hours with three jobs.

```sh
CONTAINERS_STORAGE_CONF=... python -m benchmarks.output_lock.micall_host \
  --binary target/release/ivanka --physical-spec PHYSICAL_SPEC.json \
  --synthetic-cohort COHORT_DIR --scratch DIR
```

`host.py` runs the binary on the same cases' raw reads with no options and
compares with `host-manifest.tsv`. It is quicker, but it is not how MiCall
runs Ivanka, so it guards the raw-read behaviour only.

## Which stages the corpus reaches

Ivanka prints an `IVANKA_*` line on standard error each time a stage makes
a decision. Counting those lines with the beta.1 build shows which stages
can change the output on which inputs:

| Inputs | Cases | Special-case stages that fire |
| --- | --- | --- |
| 198 physical samples, MiCall's inputs | 198 | seeded-path fragment stages on 135; novel path and novel append on 9; tandem split and drop, fusion repeat and residual graph on 1 each |
| 464-case benchmark cohort, MiCall's inputs | 464 | 28 of them; nine fire on no generated input below (tandem split and drop, collinear split, collapsed-repeat split, mosaic split, reservoir pair and three primary-choice rules) |
| Earlier corpus and seeded retest, raw reads | 1,853 | 11 |

Six stages never fire on any input: late alternate, late append, shadow,
residual-fragment emission, rescue append and phase variant. Each sits
behind a cargo feature that is off by default, so the default build does
not contain them.

## How strong the lock is

A mutation audit, run in December 2026 on the beta.1 build tree, changed one
token at a time (a comparison, an operator, a constant) at 400 randomly
sampled places in `src/` and rebuilt. 6 changes did not build. Each of the
other 394 was run against the lock as it grew:

| Step | Changes caught | Still uncaught |
| --- | --- | --- |
| The first lock (526 runs, raw generated reads) | 153 | 241 |
| Adding the 464-case benchmark cohort | 43 | 198 |
| Seeded retest: seeds 2 to 21 of every family, 500 and 2,000 pairs (1,000 cases) | 1 | 197 |
| Second seeded retest: seeds 22 to 41 of every family, 500 and 2,000 pairs (1,160 cases) | 7 | 190 |
| Third seeded retest: seeds 42 to 61 of every family, 500 and 2,000 pairs (1,160 cases) | 8 | 182 |
| Fourth seeded retest: seeds 62 to 81 of every family, 500 and 2,000 pairs (1,160 cases) | 1 | 181 |

The cohort's catches came from complex mixtures (29), equal strains (5),
coverage holes (4), clonal (3) and 30% minorities (2) at 10,000 pairs. The
one seeded catch was a 500-pair discordant-pairs case, so the lock also
holds seeds 2 to 21 of that family at 500 pairs. The second seeded retest
caught 7 more, all at 2,000 pairs: four with complex mixtures (seeds 24 and
27), one each with equal strains (seed 29), homopolymer slippage (seed 37)
and ultradeep reads (seed 26). Each catch was confirmed by running the
reference build and the changed build on that case again. So the lock
took seeds 2 to 41 of every mixture family, homopolymer slippage and
ultradeep at 2,000 pairs. The third seeded retest, on seeds 42 to 61, caught
8 more: three with complex mixtures (seeds 45 and 57) and two with 30%
minorities (seed 58) at 2,000 pairs, one each with coverage holes (seed 49)
and amplicon hotspots (seed 47) at 2,000 pairs, and one with discordant
pairs at 500 pairs (seed 42). So the lock now holds seeds 2 to 61 of every
mixture family and of coverage holes and amplicon hotspots at 2,000 pairs,
and of discordant pairs at 500 pairs. The fourth seeded retest, on seeds 62
to 81, caught one more, with a 500-pair overlapping mates case (seed 73), so
the lock also holds seeds 2 to 81 of overlapping mates at 500 pairs (2,052
runs in all). A fifth seeded retest, on seeds 82 to 101, checks that no
family or size is still missing.

The 181 changes that no input catches are recorded below as unobservable
code (168 on lines the corpus executes): 105 in
`src/assembler/run/read_backed`, 22 in `run/native_fragments`, 10 in
`reads`, 9 in `extension_helpers`, 8 each in `ranking` and `run_seed`, 7 in
`ranking_score`, 5 each in `run/finish` and `setup`, and 1 each in
`extension` and `run/seeds.rs`. Each touches a decision whose
outcome is the same on every input the project knows.

## When milestone 1 is done

Intent 027 asks for tests that break on any semantic change to the
assembler's output. The lock meets that in two parts.

1. **Every benchmark input is locked.** The CI lock holds the whole
   464-case synthetic cohort, the realistic cases up to 300-fold and the
   generated corpus; the MiCall-input lock holds the 198 physical samples
   and the cohort as MiCall runs Ivanka on them. So any change to the
   output on any input the benchmark scores fails a check, with no
   sampling involved.
2. **Changes beyond the benchmark are audited.** A mutation audit of at
   least 400 sampled single-token changes runs against the CI lock (a
   MiCall-input run per change would take hours, so the audit uses the
   generated inputs, whose seeded runs exercise the seeded path). Every
   change that no locked run catches is retested on a seeded set of at
   least 1,000 more generated cases. A change that some new case catches
   adds that case's family and size to the corpus, and the audit is rerun.
   A change that still changes no output anywhere touches a decision that
   does not reach the output on any input known to the project. It is
   recorded below as unobservable code, which the simpler core of
   milestone 4 removes or replaces: code whose effect no known input can
   show cannot be tuned or justified by the benchmark.

The milestone is done when both parts hold on main's build and the
retest has found no new catching case.

## Intended changes

When a change to the output is intended, rerun either check with `--update`
and commit the new manifest with the change.
