# PX-A SKESA: independent source build and native adapter contract (2026-12-21)

Status: **native source/contract verification record; nonqualifying PX**.
This record builds SKESA from its pinned source, runs the current pinned
SKESA adapter end-to-end with that binary on real cohort pairs, and compares
it with the attested donor binary. It does not build an OCI image, run a
benchmark arm, or change any registry, receipt, grant or MiCall file.
Board issue: `ufDFoYy9z1HfmToVwZNCyg-quickly`.

Read first at Ivanka `origin/main` (2026-12-21): `AGENTS.md`, the binding
2026-12-01 founder decision preserved on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016/018.

## 1. Reconciliation with the 2026-12-21T10:31Z handoff

That handoff landed `c059de10` ("Record PX-A three-adapter re-verification at
current main"). It is an ancestor of current `origin/main`, so nothing from
it is re-integrated here and its digest re-verification is not repeated.
Its one open identity gap remains: main plans the SKESA adapter pin
`bb724833`, while the live registry row and the only pilot image are bound
to `2fb3cd5a` (`ed0770ee`). A pin-only advance fails closed, so consuming
the pin needs an admitted image, which stays parent/operator-owned.

The earlier [adapter-pin record](px-skesa-adapter-pin-vector-retry-20261214.md)
already exercised the vector-detection retry on the real pairs, but only
with the attested donor binary. This record supplies the missing
independent evidence: the same unmodified adapters driven by a freshly built
SKESA from the pinned source, compared cell by cell against the donor.

## 2. Source and build

| Fact | Value |
| --- | --- |
| Source | `https://github.com/ncbi/SKESA` at `34c872e7fd61c758d0d3917acd76507a43edfc64` (clone HEAD re-checked) |
| License | NCBI public domain (US Government Work), bundled third-party exceptions; `LICENSE` sha256 `91640e41f46e5ba706b63cef2457f3bbf613af6f5e26c46fd87a1c127b5fb823` |
| Recipe | `Makefile.nongs` (the `NO_NGS` mode named by the MiCall adapter README) |
| Compiler | GCC 14.3.0 (`g++ (GCC) 14.3.0`) |
| Boost | 1.83.0 (`BOOST_LIB_VERSION "1_83"`) |
| zlib | 1.3 |
| Kernel headers | linux-libre-headers 6.12.17 |
| Fresh binary | `skesa` sha256 `016b4cbc0317d673fff4ebcffd2ce6042db9892274ae4890ec0668c041598ac1` |
| Attested donor | `skesa` sha256 `d7d97a95add33476e3b84ad8dab48db7278c3833ef8a9df76b08d1bbd78fb85c` (preserved host copy; the frozen-ten attestation's donor value) |

The fresh binary is deliberately not claimed byte-equal to the donor: the
donor was built by the image recipe, this one links the host toolchain.
Equality of *behavior* is measured below instead.

The exact build command, with every `-I`/`-L` path, is in the evidence
`COMMANDS.txt`. SKESA receives only paired reads: there is no reference,
truth, seed or evaluator argument in any invocation.

## 3. Adapter under test

`ottojung/MiCall` `bench/assembler-skesa-vector-retry-20261213` head
`bb724833fea0fd31706c3a9a9a34abc0549b7db6`, the branch main records as the
SKESA pin:

- `micall/core/benchmark_assembler.py` sha256 `cd1c6780e5b40fc4d1e9a66194d349c980fdbeef8dad00d4711393eea7294195`
- `micall/core/denovo.py` sha256 `c622f0371901de682b5ea6c2486e2ccedc7793421401ca186d5c9d4938a05230`

The previous adapter `2fb3cd5a` (`benchmark_assembler.py` sha256
`3a6061f8…`) is loaded from the same fork for comparison. Both files are
executed verbatim; the harness supplies only the assembler path (the
adapter hardcodes `/usr/local/bin/skesa`) and the `WorkDir` context.

Focused contract tests at `bb724833`: `pytest -q
micall/tests/test_benchmark_assembler.py
micall/tests/test_skesa_vector_fallback.py` -> **19 passed**.

## 4. Native contract matrix

Real cohort pairs, passed as the original gzipped Illumina FASTQ files from
`/workspace/denovo-example-io-1/samples`. The recorded input digests equal
the live receipts' `input_sha256`, so the pairs are the exact arm inputs.

| Pair | Sample | R1 sha256 | R2 sha256 |
| --- | --- | --- | --- |
| PX-R153 | `E102373-V3-3-V3LOOP_S87` | `4bdd4908…` | `95cbf15b…` |
| PX-R154 | `E102376-V3-1-V3LOOP_S7` | `0f5d218c…` | `9b17e8a9…` |
| PX-R001 | `101802AMIDI-MidHCV_S94` | (canonical physical sample 1) | |
| PX-R152 | `E102373-V3-2-V3LOOP_S86` | `b326063f…` | `941a5bbf…` |

PX-R152 is identified from the live arm log's `Total mates: 866 Paired
reads: 433` by the unique sample whose R1 holds 433 reads; the read-count
model was first confirmed on PX-R154 (248 pairs).

Each cell is one adapter invocation. `retry` counts the adapter's own
`RETRY:` log lines (two per retried attempt).

| Pair | Binary | Adapter `2fb3cd5a` | Adapter `bb724833` |
| --- | --- | --- | --- |
| PX-R153 | donor | `CalledProcessError` (last line `Reads are too short…`) | ok, empty FASTA `e3b0c442…`, 0 contigs, retry 1 |
| PX-R153 | fresh | `CalledProcessError` (same) | ok, empty FASTA `e3b0c442…`, 0 contigs, retry 1 |
| PX-R154 | donor | `CalledProcessError` (same) | ok, 1 contig, `ef38aac8…`, 283 B, retry 1 |
| PX-R154 | fresh | `CalledProcessError` (same) | ok, 1 contig, `ef38aac8…`, 283 B, retry 1 |
| PX-R001 | donor | ok, 124 contigs, `a14b9909…`, 36,277 B | ok, 124 contigs, `a14b9909…`, 36,277 B |
| PX-R001 | fresh | ok, 124 contigs, `a14b9909…`, 36,277 B | ok, 124 contigs, `a14b9909…`, 36,277 B |
| PX-R152 | donor | ok, empty FASTA `e3b0c442…`, 0 contigs | ok, empty FASTA `e3b0c442…`, 0 contigs |
| PX-R152 | fresh | ok, empty FASTA `e3b0c442…`, 0 contigs | ok, empty FASTA `e3b0c442…`, 0 contigs |

An adversarial pair of ten random 150 bp read pairs (`zero_m1.fastq`
`a889d928…`, `zero_m2.fastq` `91ac230e…`) exercises the retry bound: every
binary/adapter combination still fails, and `bb724833` retries exactly once
and then re-raises the second identical `Reads are too short…` failure
instead of looping.

## 5. Findings

- The fresh source build reproduces the attested donor's behavior in every
  successful cell: R001 `a14b9909…` (124 contigs), R154 `ef38aac8…`
  (1 contig), R153 empty `e3b0c442…`. The pinned source, not just the donor
  image, therefore explains the measured output.
- The retry fires exactly once, only for the exact terminal diagnostic
  `Reads are too short for selected minimal kmer length`, and is recorded in
  the same `assembler.log`; a repeated failure after the retry stays fatal.
- The R153 result is a legitimate zero-contig outcome: after the retry SKESA
  exits 0 and reports `Contigs out: 0`, and the adapter returns the empty
  FASTA. The separate native exit-1 `Was not able to assemble anything`
  acceptance is demonstrated on PX-R152: both adapters and both binaries
  return the empty FASTA `e3b0c442…` with no retry, so the adapter's
  `NO_CONTIGS` branch is verified against a real binary, not only mocks.
- No reference-derived input exists anywhere in these invocations, so the
  reference-blindness boundary is trivially preserved.

## 6. What this does not change

No OCI image was built and no container ran. No registry, receipt, grant,
STOP sentinel, lease, claim or checkpoint was written, and no MiCall or
shared checkout was edited. The SKESA live row stays `pilot` at adapter
`2fb3cd5a` / image `ed0770ee`; the pin gap, the admitted-image build and the
registry migration remain parent/operator-owned. All PX arms remain
NONQUALIFYING and no gate, threshold or scoring rule changed.

## 7. Validation

- `pytest -q micall/tests/test_benchmark_assembler.py
  micall/tests/test_skesa_vector_fallback.py` at `bb724833`: 19 passed.
- Ivanka at current main: `pytest -q benchmarks/test_exploratory_builds.py
  benchmarks/test_px_frozen_ten_attestation.py
  benchmarks/test_frozen_contract.py` -> 48 passed, 188 subtests passed.
- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate` ->
  PASS, 10 nonqualifying build plans.
- Evidence bundle `/workspace/T7eRouUa90U9K39cxYJB5j-ufDF-20261221/evidence`
  with `SHA256SUMS` (per-run `result.json` and adapter logs under
  `runs/`).

## 8. Remaining steps (exact)

This record verifies source and native behavior only. The pin gap described
in section 1 is unchanged and none of these steps is performed here:

1. **Admitted image build (parent/operator).** Build
   `Containerfile.assembler-bench` from
   `bench/assembler-skesa-vector-retry-20261213` at
   `bb724833fea0fd31706c3a9a9a34abc0549b7db6` with the admitted native
   SKESA donor image and its attested `skesa` binary. The donor binary value
   in the frozen-ten attestation is `d7d97a95add33476e3b84ad8dab48db7278c3833ef8a9df76b08d1bbd78fb85c`;
   the fresh source build above is behaviorally equal but is not that donor.
2. **Image receipt.** Record the actual new image id with
   `adapter_commit=bb724833…`, `source_commit=34c872e7…`, the SKESA binary
   hash and the frozen parent, in the `ivanka.exploratory.image.receipt.v1`
   shape. A receipt is required before any registry row may name the image.
3. **Registry migration (parent/operator).** The live row is still `pilot`
   at adapter `2fb3cd5a` / image `ed0770ee`. Only after step 2 may it move to
   `image-pinned`; a pin-only advance fails closed and must not be attempted.
4. **Canary.** One physical and one synthetic bounded canary against the new
   image, recording the legitimate zero-contig outcomes (`bb724833` accepts
   both the retry path and the native `NO_CONTIGS` exit) before any cohort
   expansion. The minimal canary stays a pilot, not a benchmark.

All four steps are outside this nonqualifying PX record; no registry,
receipt, grant, lease or image is written by it.
