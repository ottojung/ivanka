# VICUNA: source/license and MiCall contig-FASTA contract decision

Status: **blocked pending a founder/legal decision**. No build, canary,
campaign, container or image was started for this note. The issue stays
OPEN. This memo supplements, and does not rewrite, the 2026-12-10
[VICUNA source-infeasibility note](px-source-infeasibility-vicuna-20261210.md)
and the 2026-11-22 [licensed replacements note](px-licensed-source-replacements-20261122.md).

Context read at origin/main `91039e8a323d0a10498a348dfdab54088b7b8155`
(2026-12-11): `AGENTS.md`, [Intent 021](../intents/021-alignment-ram-qualification.md),
the [benchmark specification](../benchmark-specification.md), and the newest
board handoffs. The 2026-12-01 founder decision makes P0 passed for ordering;
this note is PX backfill evidence only and claims no benchmark arm.

## 1. Source pin is verified

- Upstream: `https://github.com/broadinstitute/mvicuna` @
  `437843110f5e6b63087f57ded9b9c93654391451` (commit date 2016-06-01,
  "changed makefile compiler to g++ from broad-specific path").
- On 2026-12-11 `git ls-remote` returned the same commit for `HEAD` and
  `refs/heads/master`; `HEAD^{tree}` is
  `6131689bccba514a5c11cbd0d02ac168abf5bd4c` with **30** files.
- The GitHub archive tarball
  `https://github.com/broadinstitute/mvicuna/archive/4378431....tar.gz`
  has SHA-256 `83bc56848a000e0fbaa3e934205d9b888ecf8c32612a98b54159efd11e284933`.
  This is independently the `source.sha256` in the bioconda `mvicuna`
  recipe, and extracting the tarball is byte-identical to the git checkout
  (`diff -r` empty).
- Key tree hashes: `README.md`
  `66eb7cbb5dd274e4953dc3f37cd77b9c946bfeb0db4d31ce23d1dd429be2a6d3`,
  `mvicuna/src/Parameter.h`
  `aac5a3c5908814cdd8a60ee25693b67d3ac357f521b0e3db4ba20b0904519c8c`,
  `mvicuna/src/main.cpp`
  `6cde7677f7b399023196f686870bcf5a638d108f334819a073f43937c7a31e6c`.
  The committed prebuilt binaries are
  `mvicuna/linux64/mvicuna` `f6bdf94554affc50bbfc4883f72c9ceb3b669162fb4b2921ffd50bfc4c7d3c44`
  and `mvicuna/MacOSX/mvicuna` `3725e0ebc726b38ed17f152ff2f3aef1360796b9826ea9c97fdca79c1d7884bc`.
- The GitHub API reports `license: null`, `default_branch: master`,
  `archived: false`.

## 2. License and redistribution terms

### What the pinned tree itself says

- There is no `LICENSE` or `COPYING` file anywhere in the 30-file tree or
  its history, and `README.md` states no license.
- Every Broad-authored source file carries the same header: "Copyright:
  The Broad Institute ... copyright (2013) by the Broad Institute. All
  rights are reserved." and "supplied without any warranty".
- The `jaz/*` helper headers are third-party Boost Software License code
  and say "See accompanying LICENSE", but that LICENSE is absent from the
  tree.

### The upstream license record

The bioconda `mvicuna` recipe gives the license as
`https://www.broadinstitute.org/node/4238`. On 2026-12-11 that page was
fetched; its title is **"Viral Genomics Software License: VICUNA"** and it
contains the **Broad Institute Software License Agreement, single-user
license for academic and non-commercial research purposes only**. The
material terms are:

- **2.1 Grant**: a single-user, non-exclusive, non-transferable license
  "solely for academic and noncommercial research purposes" to download,
  execute and display the program, and to create bug fixes and modify it
  as necessary.
- **2.2 No sublicensing or additional rights**: "In no event shall
  LICENSEE sublicense or distribute the PROGRAM, in whole or in part,
  without prior written permission from BROAD." The licensee also agrees
  "not to put the PROGRAM on a network, server, or other similar
  technology that may be accessed by any individual other than the
  LICENSEE."
- **2.3 Limitations**: no commercial use; no rewriting in another language
  or adapting to circumvent the license; no reverse engineering.
- **3 Consideration**: a written evaluation is owed to Broad; Broad gets
  a royalty-free license to bug fixes/modifications; publications must
  cite VICUNA (the README credits Yang et al. 2012, BMC Genomics 13:475).
- **4 Ownership**: Broad retains title. The Broad copyright notice must be
  retained on all copies, with the attribution "The VICUNA program was
  made available through the generosity of Genome Sequencing and Analysis
  Program at the Broad Institute, Inc." No Broad trademark use except
  attribution.
- Governing law: Massachusetts (8.7).

The page covers the VICUNA program. `mvicuna` is the modularized VICUNA
from Broad; the pinned tree's reserved-rights headers are consistent with
the license's no-grant posture. This memo treats the Broad VICUNA terms as
the only upstream license record for the pin, with the caveat that the
page describes the program distributed from broadinstitute.org rather than
the GitHub tree.

### The viral-ngs lineage is not a clean alternative grant

`mvicuna` was copied from `broadinstitute/viral-ngs` in 2015 (commit
`02b403d`). At the 2015-12-02 viral-ngs commit the repository's `LICENSE`
was a BSD-3-clause-style Broad license. But the published mvicuna tree does
not carry that LICENSE, and its own headers say all rights reserved. We do
**not** treat the viral-ngs license as an auditable redistribution grant
for this pin; relying on it would be a legal interpretation, not a fact.

### Answer to "redistribute or build locally?"

**The built image may not be redistributed on the current evidence.** It
must not be pushed to a registry or shared as an OCI image, and it must
not be published through the benchmark-data branch. A local build/run is
permitted only if the project qualifies for the Broad single-user,
academic, non-commercial terms; that is a founder/legal decision, not an
agent decision. If used, the required notice is the Broad copyright notice
plus the VICUNA attribution above and the VICUNA citation.

## 3. MiCall contig-FASTA output contract

The current minimal adapter contract was read from the fork
`https://github.com/ottojung/MiCall.git`, branch
`bench/minimal-8458f9e5-unicycler-20261123` at
`5ad7874fe193043fa378063efc123018bff546da` (a direct child of frozen
master `8458f9e5`). The files are `micall/core/benchmark_assembler.py`
(`3848b444...bdc0`), `micall/core/denovo.py` (`7294ebb5...7c39`) and
`micall/tests/test_benchmark_assembler.py` (`0fb24ae4...f8b`).

### Generic contract (verified from that source and tests)

- **Entry point**: `assemble(first: Path, second: Path, seeds: Path | None)
  -> Path`. `denovo.run_subprocess()` calls it; `denovo.denovo(fastq1,
  fastq2, fasta, merged_contigs_csv=None)` copies the returned file to the
  caller's `fasta` path.
- **Work area and names**: the adapter makes a fresh `assembly_*` work
  directory under `WorkDir`, removes stale `assembly_*` directories, and
  writes `assembler.log` (stdout and stderr, `env=None`). The returned
  FASTA has an assembler-specific name inside that directory. The
  MiCall-facing file is the caller's `fasta`, whose default is
  `unstitched_contigs.fasta`; MiCall then derives
  `combined_contigs.fasta` and `stitched_contigs.fasta`. Retained
  benchmark-native names are `unstitched_contigs.fasta`,
  `scratch/unstitched_contigs.fasta`, `scratch_unstitched_contigs.fasta`,
  or `assembly_<name>/contigs.fasta`; the retention allowlist for a native
  arm directory is `contigs.fasta`, `seeds.fasta`, `assembler.log`.
- **FASTA shape**: one or more records of `>header` followed by sequence
  lines. MiCall parses with Biopython `SeqIO.parse(..., "fasta")` and keys
  genotype maps by `record.name` (the first whitespace token), so record
  names must be unique. Use uppercase `A/C/G/T/N` only, with no sequence
  before the first header and no whitespace inside a sequence. The
  benchmark reader uppercases sequence text and raises `ValueError` on
  sequence before a header.
- **Legitimate zero-contig behavior**: an existing empty FASTA file (zero
  records) is valid success. The adapter test asserts `""` content and
  `count_fasta_sequences(...) == 0`; MiCall's `fasta_to_csv` then yields
  an empty CSV and `csv_to_fasta` handles `NoContigsInCSV` by touching an
  empty merged FASTA.
- **Failure surfacing**: a nonzero assembler exit propagates as
  `CalledProcessError` (`check=True`); an exit-0 run without the expected
  FASTA raises `RuntimeError`; a malformed FASTA fails in Biopython or the
  benchmark reader. A failure must never be rewritten as an empty FASTA.
  (The historical frozen IVA adapter touches an empty file on a known
  failure; that is not the minimal-adapter contract and must not be copied.)
- **Reference blindness**: the `seeds` argument exists, but the adapter
  test forbids forwarding `--reference`, `--ref`, `--contigs`, `--targets`,
  `hxb2`, `--genome` or any reference-derived path. For VICUNA, `-fa` and
  `-trm_vecfa` are reference-like inputs and must not be supplied.

### VICUNA at the pinned revision

VICUNA cannot satisfy that contract at
`437843110f5e6b63087f57ded9b9c93654391451`:

- The implemented tasks are `DupRm, Trim, PairedReadMerge, SFrqEst`
  (`Parameter.h:56-57`); this is a read-processing pipeline, not an
  assembler.
- The only final outputs are FASTQ: `-opfq` (exactly two paired files,
  required) and `-osfq` (singleton, required) (`Parameter.h:65-66`,
  `112-121`, `362-365`). `main.cpp:251-293` only renames or appends FASTQ.
- There is no contig or consensus FASTA writer anywhere in the tree;
  FASTA is input only (`-fa`, `-trm_vecfa`). The README's description of
  consensus output is not implemented at this pin, and the `main.cpp:200`
  comment about "a fasta file recording merged pairs" contradicts
  `Parameter.h:48-49`, which declares that output as FASTQ.
- **Therefore no VICUNA contig-FASTA file name or shape can be defined
  honestly at this pin.** A wrapper that converts merged reads to FASTA
  would satisfy the file-level shape but violate the semantic contract:
  those are reads, not contigs, and MiCall would genotype them as contigs.
  A wrapper that assembles the merged reads with another tool would change
  the method identity and would not be a VICUNA adapter.
- **Zero-contig behavior** is not applicable until a real contig producer
  exists. If one is authorized later, an empty FASTA is valid only when no
  contigs were produced; a missing file remains a failure.
- **Failure behavior**: `mvicuna` calls `abording()` (nonzero exit) when
  required outputs are missing (`xutil.h:79`, `Parameter.h:362-365`), so
  an adapter must let that failure propagate.

## 4. Decision and exact founder questions

**Recommendation: keep VICUNA blocked** (no image, no adapter, no arm)
until both questions below are answered.

**Q1 (license).** May this project use VICUNA under Broad's single-user,
academic, non-commercial license, and if so how?

- A. Keep blocked; do not build or redistribute. *(Recommended.)*
- B. Build a private, local-only image: never pushed, never published,
  with the Broad notice, VICUNA attribution and citation, and only if
  founder/legal confirms the project is academic, non-commercial and
  single-user. This still does not solve the contig-FASTA gap.
- C. Seek Broad's prior written permission for redistribution (and, if
  needed, for a contig-emitting revision).
- D. Re-pin to a different VICUNA distribution with a clear license and
  contig output. No such candidate has been identified in this
  repository's history.

**Q2 (contig contract).** If VICUNA is ever unblocked, should the adapter
be allowed to emit a non-contig FASTA derived from merged reads?

- No. *(Recommended.)* It would mislabel reads as contigs and corrupt
  MiCall's genotype/stitching inputs.
- Yes, only with an explicit method label and disclosure that it is a read
  preprocessor, not an assembler.

No authorization is invented here. Until a founder decision exists, the
registry's `source-only-infeasible` record remains the authoritative
machine-readable state and is not modified by this memo.

## 5. Evidence paths and hashes

External bundle (agent scratch): `/tmp/opencode/pxb-vicuna-20261211/evidence/`
with `SHA256SUMS`. Principal entries:

| Path | SHA-256 |
| --- | --- |
| `mvicuna-pin.txt` (git ls-remote, commit, tree) | see bundle |
| `mvicuna-file-manifest.sha256` (all 30 files) | see bundle |
| `mvicuna-source-tarball.sha256` | `83bc5684...e284933` |
| `tarball-vs-checkout.diff` (empty) | see bundle |
| `broad-vicuna-license.html` | `5fa64f2e980593fb5a7455ca1d8485def1c4ad1a18c6899bbad6caef2d938dcb` |
| `broad-vicuna-license.txt` (extracted terms) | `e275548fc9d42475b8461d9704b415543e43478605b085df654df39a8ef9bb8f` |
| `bioconda-mvicuna-meta.yaml` | `f46292f9961e1796f46fbe29b27076f46915c3d0fec36af6b91a85e72558f6d2` |
| `github-api-mvicuna.json` | `1bd1d3eab6a9381e39c5489e7fec9acc4085fc74a88ce757c14be0705b58e99a` |
| `vicuna-output-contract.txt` | see bundle |
| `micall-adapter-contract/benchmark_assembler.py` | `3848b4442b5015057fce79c5cfc8ecc761d1713fb7c59834929e6a147883bdc0` |
| `micall-adapter-contract/denovo.py` | `7294ebb59cd0504d47e179afdf04e4c8bb7c272dbbbdcabdd8ac8b07191b7c39` |
| `micall-adapter-contract/test_benchmark_assembler.py` | `0fb24ae4fb6fc4ab1428faed576ea703b8b90f06a1aa599414020e48edd60f8b` |

Repository context hashes at `91039e8a`:
`AGENTS.md` `552756a8...7e0d`,
`docs/intents/021-alignment-ram-qualification.md` `9205af50...a747`,
`docs/benchmark-specification.md` `2b8d4c5f...b2b`,
`benchmarks/assembler_bench/exploratory_candidates.json` `c4c11f7a...9f4`.

## 6. Reproduction

```sh
git clone https://github.com/broadinstitute/mvicuna.git
cd mvicuna && git checkout 437843110f5e6b63087f57ded9b9c93654391451
git rev-parse HEAD^{tree}                 # 6131689b...
git ls-tree -r --name-only HEAD | wc -l   # 30
git ls-tree -r --name-only HEAD | grep -i 'licen\|copying'   # none

curl -L https://github.com/broadinstitute/mvicuna/archive/4378431....tar.gz \
  | sha256sum                            # 83bc5684...
curl -L https://www.broadinstitute.org/node/4238   # Broad VICUNA license

# adapter contract (read-only)
git clone https://github.com/ottojung/MiCall.git
cd MiCall && git show 5ad7874fe193043fa378063efc123018bff546da:micall/core/benchmark_assembler.py
git show 5ad7874fe193043fa378063efc123018bff546da:micall/tests/test_benchmark_assembler.py
```

## 7. What was not done

No source build, canary, campaign, container, image, registry entry,
receipt, STOP, lease, grant, pool or frozen-MiCall state was touched. The
only repository change is this memo on an agent branch.
