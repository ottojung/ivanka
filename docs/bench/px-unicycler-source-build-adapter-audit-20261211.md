# Unicycler: pinned-source build, adapter and per-tool recipe audit

Status: **source/build audit delivered; no image or pilot**. No container,
image, registry, lease or receipt was touched, and no benchmark arm was run.
This is PX backfill evidence for the nonqualifying assembler group; it claims
no score and no qualification. Context was read at `origin/main`
`fc325e9542cd86a3a77f5fbcb248f25f5ff3b9c6` (2026-12-11), including `AGENTS.md`
and [Intent 021](../intents/021-alignment-ram-qualification.md); the branch is
based on `acbd9c8b0ad992326ccbba6559d23510afe7a413`, which changes none of
`AGENTS.md`, Intent 021, or the Unicycler fixture files.

## 1. Source pin and license

- `https://github.com/rrwick/Unicycler` @
  `1429301eb24df9162f3c9386e8522f942594ae42` (`HEAD` = `master` on
  2026-12-11), tree `8061e591e4d90cc47821e5d5d8029975ec0ce425`,
  851 tracked files, version `0.5.1`.
- The GitHub archive `Unicycler-1429301….tar.gz` has SHA-256
  `62cb582468f18b3597e818990f4a6d15e58d3115300695eb92f776b5f549512e`
  and extracts byte-identically to the git checkout (`diff -r`, only `.git`
  differs).
- License: GPL-3.0-or-later, `LICENSE` SHA-256
  `8ceb4b9ee5adedde47b31e975c1d90c73ad27b6b165a1dcd80c7c545eb65b903`.
- Runtime dependencies are external programs, not Python wheels:
  `spades.py`, `makeblastdb`, `tblastn` (`setup.py`). `--no_rotate` removes
  the BLAST dependency; short-read mode is otherwise a SPAdes optimiser.

## 2. Native component build

`cpp_functions.so` is the only compiled Unicycler artifact. Built twice from
the pristine pin on marceline-dev with GCC 11.4.0 (glibc 2.39 headers,
linux-libre 5.15.49 kernel headers, zlib 1.3): both builds are
`ac32bb39a2fcab2885c6ed024be2b30e4c42a81dbe8afb648d33e7a577fd3901`
with zero warnings. The attested donor artifact is
`293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668`.

The two hashes differ, and the reason is known: the donor layer was built
inside a Debian 12 bookworm image (gcc 12.2, glibc 2.36), whose toolchain is
not present on this host. The pinned source tree and the installed Python
payload are byte-identical to the donor (only the donor's compiled `.so` is
extra), so the difference is toolchain-scoped, not source-scoped. Exact
reproduction would require the donor image's compiler/sysroot. Note the
lineage field named `native_binary_sha256` is this Unicycler `.so`, not
SPAdes core; the SPAdes core pin is a separate, still-null field.

## 3. Adapter contract

`ottojung/MiCall`, branch `bench/minimal-8458f9e5-unicycler-20261123` @
`5ad7874fe193043fa378063efc123018bff546da`, a direct child of frozen
clinical master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`:

- `micall/core/benchmark_assembler.py`
  `3848b4442b5015057fce79c5cfc8ecc761d1713fb7c59834929e6a147883bdc0`
- `micall/core/denovo.py`
  `7294ebb59cd0504d47e179afdf04e4c8bb7c272dbbbdcabdd8ac8b07191b7c39`
- `micall/tests/test_benchmark_assembler.py`
  `0fb24ae4fb6fc4ab1428faed576ea703b8b90f06a1aa599414020e48edd60f8b`
  (all equal `frozen_unicycler_lineage.json`)

The adapter runs exactly `unicycler -1 FIRST -2 SECOND -o WORK/unicycler -t 2`
and passes no reference, truth, target or seed. It returns
`WORK/unicycler/assembly.fasta`; a nonzero exit propagates, exit 0 without
the FASTA raises `RuntimeError`, and an empty FASTA is accepted as the
legitimate zero-contig result.

## 4. Deterministic real-binary smoke

450 paired 100 bp reads from a fixed-seed genome (seed `20261211`, 1%
uniform substitutions; smoke input, not a benchmark truth). The attested
donor install and the pinned-source install ran with the same source-built
SPAdes v3.15.5 (`spades-core` `2d01b2ba…`), `--no_rotate --keep 0 -t 2`.

| Case | Flags | Exit | `assembly.fasta` | `assembly.gfa` |
|---|---|---|---|---|
| default | none | 0 | empty (zero contigs) | empty |
| kmer | `--kmers 21,33,55` | 0 | `b5bcd1f3…` (3978 bp contig) | `2ef58d9f…` |
| min-contig | `--kmers 21,33,55 --min_fasta_length 5000` | 0 | empty (filtered) | `2ef58d9f…` |
| empty reads | none | 1 | absent | absent |
| 10 bp reads | none | 1 | absent | absent |

Donor and source installs produced **byte-identical** FASTA and GFA for every
case, donor repeats were bit-identical, and the normalized logs (ANSI,
install paths and timestamps removed) are identical for all five cases. The
empty-read failure is an uncaught `IndexError` in median read-length
calculation and the too-short failure is SPAdes's coverage-model error; both
are reproduced exactly. The default and min-contig rows cover the required
legitimate zero-contig path; the kmer row covers a real non-empty assembly.

## 5. Per-tool recipe audit

The committed fixture
`benchmarks/exploratory_builds/fixtures/frozen-unicycler/Containerfile.assembler-bench`
(`d3c59d9c…`) starts from a prebuilt donor image and installs only MiCall. It
does **not** install or attest Unicycler's `cpp_functions.so`, does not attest
`spades-core`, and `frozen_unicycler_lineage.json` records
`exact_committed_recipe_match: false` and `spades_core_sha256: null` for the
pilot that was actually built.

The corrected readiness recipe
`px-source-readiness-20261126/Dockerfile.assembler-bench.unicycler.corrected`
does pin `TOOL_BINARY_SHA256`, `SPADES_SOURCE_COMMIT` and a fail-closed
`SPADES_CORE_SHA256`, and verifies both with `sha256sum -c`. Its toolchain is
installed by network `apt-get`, so it is readiness evidence rather than a
reproducible build receipt. The Unicycler-side hash is now independently
attested above; the SPAdes core hash remains to be recorded in the lineage
from a pinned-source build.

## 6. Remaining work

Record an attested `spades_core_sha256` and the adapter recipe's final image
digest in the lineage, then run the single physical and single synthetic
canary once a global admission receipt exists. Tadpole is the next PX-B tool
in this group; VICUNA is untouched here and its license-contract branch
`work/pxb-vicuna-license-contract-20261211 @ ffc3c120` is handled separately.
