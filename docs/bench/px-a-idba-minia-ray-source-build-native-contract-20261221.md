# PX-A IDBA-UD, Minia and Ray: independent source builds and native adapter contracts (2026-12-21)

Status: **native source/contract verification record; nonqualifying PX**.
This record builds IDBA-UD, Minia and Ray from their pinned sources, runs the
current pinned MiCall adapters end-to-end with those binaries on real cohort
pairs, and compares them with the attested donor binaries where the donor can
run on this host. It does not build an OCI image, run a benchmark arm, or
change any registry, receipt, grant or MiCall file.
Board issue: `ufDFoYy9z1HfmToVwZNCyg-quickly`.

Read first at Ivanka `origin/main` (2026-12-21): `AGENTS.md`, the binding
2026-12-01 founder decision preserved on the issue, and
[Intent 021](../intents/021-alignment-ram-qualification.md).

## 1. Scope and reconciliation

This record continues the [SKESA source/contract record](px-a-skesa-source-build-native-contract-20261221.md)
for the other three PX-A tools and does not repeat SKESA. The Minia and Ray
adapter branches were already verified as integrated by
[the three-adapter re-verification](px-a-three-adapter-reverification-20261221.md)
(`c059de10`, an ancestor of current main); no adapter source change is
manufactured here. For IDBA-UD the build plan pins the frozen branch
`ea51b503`, while the live registry was separately observed to pin the
conservative-fix branch tip `0929af1e` (`441d1d9e`, "Merge the observed
idba-ud adapter branch pin"); both are exercised below. The IDBA-UD image
transition remains another agent's in-flight work: no registry row, receipt
or grant is touched.

Plan pins at this main (`benchmarks/exploratory_builds/build_plans.json`)
equal the adapter branch heads re-derived below:
IDBA-UD `ea51b503`, Minia `ff75f0f2`, Ray `9e02a920`.

## 2. Sources, licenses and builds

| Tool | Pinned source | License | Fresh binary sha256 | Attested donor sha256 |
| --- | --- | --- | --- | --- |
| IDBA-UD | `loneknightpy/idba` `a1bafe6b` | GPL-2.0-or-later | `idba_ud` `62cd328d…`, `fq2fa` `df4a7090…` | `cf59219b…` (idba_ud), `bdea4ad1…` (fq2fa) |
| Minia | `GATB/minia` `7b7239c6` + gatb-core `9957029e` | AGPL-3.0 | `f781bf6f…` | `7903bad7…` |
| Ray | `sebhtml/ray` `621dfe84` + RayPlatform `c8d9fe2e` | Ray GPL-3.0, RayPlatform LGPL-3.0 | `f224b892…` (`HAVE_LIBZ=y`) | `3e93abc5…` |

The donor values are the frozen-ten attestation values
(`benchmarks/assembler_bench/px_frozen_ten_attestation.json` and the
per-tool lineage files), re-hashed from the preserved host copies. The fresh
binaries are deliberately not claimed byte-equal to the donors: they link the
host Guix toolchain (GCC 14.3.0 for all three, CMake 3.24.2 for Minia,
OpenMPI 5.0.10 for Ray, zlib 1.3). Equality of *behavior* is measured below.

Toolchain and every build command are in the evidence `COMMANDS.txt` and
`source-pins.txt`:

- **IDBA-UD.** The repository has no generated `configure` and the host has
  no automake output, so the two binaries the adapter uses were built directly
  from the committed source lists: all library translation units into
  `libassembly.a` with `g++ -O3 -std=c++11 -fopenmp -pthread`, then
  `src/release/idba_ud.cpp` and `src/release/fq2fa.cpp` linked against it.
  The README-prescribed `kMaxShortSequence` 128 -> 512 change for reads longer
  than 128 bp is applied as `idba-kmax512.patch` (sha256 `09f27a8e…`; patched
  `short_sequence.h` `458342e8…`), because the cohort reads are 251 bp.
- **Minia.** `cmake -S . -B build` with the GATB submodule checked out at
  `9957029e`; zlib 1.3 and linux headers supplied explicitly. The bundled
  HDF5 needs `-include dirent.h` under glibc 2.41; that is a third-party
  compatibility flag, not a Minia change.
- **Ray.** `make MPICXX=mpicxx HAVE_LIBZ=y` with OpenMPI 5.0.10 and zlib 1.3.
  `HAVE_LIBZ=y` is required, not optional: see section 5.

## 3. Adapters under test

From the read-only `ottojung/MiCall` clone at frozen master `8458f9e5`:

| Tool | Adapter pin | `benchmark_assembler.py` | `denovo.py` |
| --- | --- | --- | --- |
| IDBA-UD | `ea51b503` (plan) | `fb38bfde…` | `7cfac4f3…` |
| IDBA-UD | `0929af1e` (observed live) | `e12f36c7…` | `7cfac4f3…` |
| Minia | `ff75f0f2` | `bb6c492f…` | `bc89e6f1…` |
| Ray | `9e02a920` | `482428df…` | `21fb9779…` |

Each file is executed verbatim; the harness supplies only the assembler path
(and `fq2fa` for IDBA-UD, since the adapter hardcodes `/usr/local/bin`) and
the `WorkDir` context. Focused contract tests at each pin:
IDBA-UD **8 passed** at `ea51b503` and **12 passed** at `0929af1e`, Minia
**10 passed**, Ray **9 passed** (`micall/tests/test_benchmark_assembler.py`).
The `0929af1e` difference is a fail-closed tool preflight; its `denovo.py`
is byte-identical to the plan pin's.

## 4. Native contract matrix

Real cohort pairs from `/workspace/denovo-example-io-1/samples`, passed as
the original gzipped Illumina FASTQ except where a row says plain. Input
digests are in every `result.json` (`r1_sha256`/`r2_sha256`).

### IDBA-UD

| Pair | Input | Binary | Result |
| --- | --- | --- | --- |
| R154 | gz | fresh | `CalledProcessError`, `fq2fa` aborts (`basic_string::substr`) |
| R154 | gz | donor | `CalledProcessError`, same |
| R154 | plain | fresh | ok, 1 contig, `2794fc60…`, 349 B |
| R154 | plain | donor | ok, 1 contig, `2794fc60…`, 349 B |
| R001 | gz | fresh | `CalledProcessError`, `fq2fa` aborts |
| R001 | plain | fresh | ok, 571 contigs, `8d505bd1…`, 243 459 B |
| R001 | plain | donor | ok, 571 contigs, `8d505bd1…`, 243 459 B |
| R154 | plain | fresh, adapter `0929af1e` | ok, 1 contig, `617aa3f1…`, 349 B |
| zero | plain | fresh | `CalledProcessError`, `SequenceReader() istream is invalid` |
| zero | plain | donor | `CalledProcessError`, same |

The R001 rows run with `OMP_NUM_THREADS=1` (their logs record
`number of threads 1`) and are byte-identical between fresh and donor; the
R154 rows use the adapter default of 4 threads. At 4 threads IDBA-UD can
emit the same contig in either orientation: the `0929af1e` cell is the
reverse complement of the `ea51b503` cell (both 306 nt, contig
`contig-100_0`, `2794fc60…` vs `617aa3f1…`).

IDBA's `fq2fa`/`idba_ud` have no gzip reader; both the fresh and the donor
build abort on gzipped input. This is an input contract, not a tool defect:
the live IDBA-UD arms receive staged plain FASTQ
(`outputs/idba-ud-PX-*/scratch/trimmed1.fastq`).

### Minia

| Pair | Binary | Result |
| --- | --- | --- |
| R154 | fresh | ok, empty FASTA `e3b0c442…`, 0 contigs |
| R154 | donor | ok, empty FASTA `e3b0c442…`, 0 contigs |
| R153 | fresh | ok, 1 contig, `a5160c2f…`, 259 B |
| R153 | donor | ok, 1 contig, `a5160c2f…`, 259 B |
| R001 | fresh | ok, 1780 contigs, 213 896 B, `ed6d1978…` |
| R001 | donor | ok, 1780 contigs, 213 904 B, `57196a37…` |
| zero | fresh | `CalledProcessError`, `This dataset has no solid kmers` |
| zero | donor | `CalledProcessError`, same |

R001 is not byte-identical between runs *of the same binary* either: Minia
uses all cores by default and its graph simplification is scheduling
dependent. Re-running the exact adapter argv gives different bytes but the
same 1780 contigs and 97 318 nt total for both binaries. With `-nb-cores 1`
appended to the same command, fresh twice and donor twice are all
byte-identical `8ca0e198…`. The difference is therefore parallelism, not
source provenance.

### Ray

| Pair | Input | Binary | Result |
| --- | --- | --- | --- |
| R154 | gz | fresh (`HAVE_LIBZ=y`) | ok, 2 contigs, `4d6544eb…`, 515 B (twice) |
| R154 | plain | fresh (`HAVE_LIBZ=y`) | ok, 2 contigs, `4d6544eb…`, 515 B |
| R153 | gz | fresh | ok, 1 contig, `a5174801…`, 338 B |
| R154 | gz | fresh (no zlib) | `RuntimeError`: 0 reads loaded, then `no k-mers found` |
| zero | plain | fresh | `RuntimeError`, Ray panics with no k-mers |
| R154 | gz | donor | not run: `libmpi_cxx.so.40` (OpenMPI 4 C++ bindings) is absent from the host's OpenMPI 5 runtime |

Ray compiled without `HAVE_LIBZ` silently reads **zero** reads from
`.fastq.gz` and then panics; with `HAVE_LIBZ=y` the gz and plain runs of the
same pair produce the identical `Contigs.fasta`. The donor Ray cannot be
executed on this host for the recorded MPI-ABI reason, so its behavior is
not claimed; its hash is the attestation value.

## 5. Findings

- No reference, truth, seed or evaluator argument exists in any invocation
  or in the adapter sources; reference blindness is preserved by
  construction.
- Minia's default multi-core output is not byte-reproducible, for the donor
  as much as for the fresh build; at one core the two builds are exactly
  equal. IDBA-UD at four threads can also flip a contig's orientation
  between runs, while its one-thread output is byte-identical.
- Ray's build must enable zlib to consume the original gzipped cohort
  FASTQ; the upstream Makefile default is `HAVE_LIBZ = n`.
- IDBA-UD needs the README-prescribed `kMaxShortSequence` increase for
  251 bp reads, and its readers accept plain FASTQ only, which matches the
  live pipeline's staged trimmed FASTQ.
- Legitimate zero-contig output is demonstrated for Minia (R154 returns the
  empty FASTA and the adapter accepts it). Ray panics instead of writing an
  empty FASTA when no k-mer exists, and IDBA-UD fails before a zero-contig
  FASTA on the adversarial pair; those are recorded as observed failures,
  not as zero-contig successes.

## 6. What this does not change

No OCI image was built and no container ran. No registry, receipt, grant,
STOP sentinel, lease, claim or checkpoint was written, and no MiCall or
shared checkout was edited. All PX arms remain NONQUALIFYING and no gate,
threshold or scoring rule changed. The IDBA-UD image transition and the
registry migrations remain parent/operator-owned.

## 7. Validation

- Focused adapter tests: IDBA-UD 8 at `ea51b503` and 12 at `0929af1e`,
  Minia 10, Ray 9.
- Ivanka at current main: `pytest -q benchmarks/test_exploratory_builds.py
  benchmarks/test_px_frozen_ten_attestation.py
  benchmarks/test_frozen_contract.py` -> 48 passed, 188 subtests passed;
  `benchmarks/test_reference_isolation.py` -> 21 passed, 21 subtests
  passed.
- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate` ->
  PASS, 10 nonqualifying build plans.
- Evidence bundle `/tmp/opencode/bYQK-ufDF-20261221/evidence` with
  `SHA256SUMS` (per-run `result.json` and adapter logs under `runs/`).

## 8. Follow-up code and exact remaining steps (2026-12-21)

Two adapter proposals follow from this record. Neither is pinned in
`build_plans.json`, neither moves a frozen lineage, and no image, registry,
receipt, grant, lease or STOP was written.

### 8.1 Minia: contig sequences are not the stable content

Four default-thread R001 runs (two fresh `f781bf6f`, two donor `7903bad7`)
through the adapter all had 1780 contigs, 97 318 nt, the same sorted
contig-length multiset and the same canonical 31-mer multiset. Every
pairwise exact contig multiset differed, however: 1052-1196 records in
symmetric difference, i.e. 526-598 of the 1780 contigs replaced, and every
byte hash differed. The earlier "same 1780 contigs / 97 318 nt" statement is
about counts, not equal content, and must not be read as byte or sequence
identity.

Proposed adapter commit `3e151b0c` on
`bench/assembler-minia-content-multiset-zKKK-20261221` (parent
`ff75f0f2`) adds `contig_content_multiset()` / `same_contig_content()` for
exact sorted `(length, sequence)` comparison with duplicates preserved, and
`stable_assembly_content()` / `same_stable_assembly()` for sorted lengths
plus the canonical k-mer multiset at the assembler's k (31). Ten focused
tests pass. Exact content equality is only claimed for controlled runs;
parallel runs use the stable identity, which is an empirical invariant, not
a determinism proof.

### 8.2 Ray: zlib is part of the build contract

The preserved donor Ray ELF `3e93abc5…` contains no `libz` soname and no
`gzopen`/`gzread`/`inflate` strings, so gzip support is not demonstrated for
it; it also cannot execute on this host because it needs OpenMPI 4's
`libmpi_cxx.so.40`. The following runs use the zlib-enabled source build
`f224b892…` (OpenMPI 5.0.10, zlib 1.3) or the deliberately no-zlib build
`197beb62…`:

| Pair | Input | Ray build | Result |
| --- | --- | --- | --- |
| R154 | gz | zlib `f224b892` | ok, 2 contigs, 448 nt, `4d6544eb…` |
| R154 | plain | zlib `f224b892` | ok, 2 contigs, 448 nt, `4d6544eb…` |
| R153 | gz | zlib `f224b892` | ok, 1 contig, 306 nt, `a5174801…` |
| R154 | gz | no zlib `197beb62` | `RuntimeError`: zero reads, `HAVE_LIBZ=y` named |

The gz and plain rows are identical, so the zlib build really reads the gzipped
input. The no-zlib row previously surfaced only as a missing FASTA after a
"no k-mers" panic.

Proposed adapter commit `645f32c1` on
`bench/assembler-ray-zlib-guard-zKKK-20261221` (parent `9e02a920`) raises a
`RuntimeError` naming `HAVE_LIBZ=y` when a gzipped input produced a completed
zero-read rank, chained to the original `CalledProcessError` when present.
Plain FASTQ with no reads keeps its generic failure, and successful logs'
bare "has 0 sequence reads" partition lines are not mistaken for the failure
marker. Six focused tests pass. The recipe
`docs/bench/px-experimental-recipes/ray-rayplatform-c8d9fe2.json` now records
the `HAVE_LIBZ=y` make variable and the gzip read probe, enforced by
`benchmarks/px_experimental_recipes.py`.

### 8.3 Remaining steps

1. **Ray tool image (parent/operator).** Rebuild the native Ray donor with
   `make MPICXX=mpicxx HAVE_LIBZ=y` and verify it with the gzip read probe,
   then build the adapter image and record its actual id. The existing donor
   image `ef26acf7…` carries the no-zlib ELF and cannot be admitted as the
   gz-capable tool image. Target tag `localhost/ivanka-exploratory-ray:9e02a9205fc3`
   is absent.
2. **Minia tool image (parent/operator).** The live donor image is
   `d218919d…` with Minia `7903bad7…`; an admitted image from the committed
   recipe is still required before the `ff75f0f2` pin can be consumed, and
   the proposed `3e151b0c` adapter would need its own later admission.
3. **Registry migration (parent/operator).** Rows stay at their current
   pins until a source-bound image receipt exists; a pin-only or
   receipt-less advance fails closed.
4. **Canary assertions.** A parallel Minia canary asserts
   `same_stable_assembly()` (lengths and canonical 31-mers), never a byte
   hash; a Ray gz canary asserts the same FASTA as the plain run, and a
   no-zlib binary must produce the explicit zlib error.
5. **IDBA-UD** is owned by another agent's issue (`Ko9Dluh1TsVNXWSNw5VuZp-ostermann`)
   and is deliberately not changed here.
