# IDBA-UD `kMaxShortSequence` 128 -> 512 and OCI admission request

Source-only PX-A packet for the IDBA-UD frozen adapter
(`bench/assembler-idba-ud-frozen-8458f9e5`). It records an independently
reviewed upstream-prescribed patch, its behavioral evidence, the exact
OCI-build admission request, and one minimal physical canary plan. It is not
a cohort measurement and grants no authority to promote an image.

- Patch: [`idba-kmax512.patch`](idba-kmax512.patch), sha256
  `09f27a8e431fe00cbeaf4ee6a0f74b176d0134394072784394dc21a0ed68a13a`.
- Machine-readable request:
  [`oci-admission-request.json`](oci-admission-request.json).
- Tool source: `https://github.com/loneknightpy/idba` @
  `a1bafe6b012912cd9a76926ec75a98aee6213af6` (GPL-2.0-or-later).
- Adapter commit: `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9`.
- Reviewed at Ivanka main `3dda3a3ad60c4da6ab34f436d05023bf388d413d`
  (2026-12-12); render provenance refreshed at main
  `b4655bd1b5fd86378a5e56c23a1649b8902c6c9a` (2026-12-15), host
  `marceline-dev`. The packet is bound by
  `test_idba_admission_request_binds_the_plan_and_donor`.
- All PX arms stay NONQUALIFYING. No build, container run, registry
  promotion or global-worker-lock acquisition happened for this packet.

## Why the patch

`fq2fa --merge` yields 251 bp records for the original R001 Illumina pairs
(and 202 bp for 101+101 bp pairs). `ShortSequence::kMaxShortSequence` is 128
at the pin, so the unpatched binary aborts on the first such record:

```
terminate called after throwing an instance of 'std::logic_error'
  what():  ShortSequence: Sequence is too long.
```

The pinned `README.md` (`## Comments`) explicitly prescribes changing this
constant to support longer reads, so this is upstream configuration, not a
local algorithm change.

## Review of the patch

Static checks at the pin (my own clone, HEAD `a1bafe6b...`):

| check | result |
|---|---|
| `git diff` after apply vs patch file | byte-identical |
| change | 1 file, 1 insertion, 1 deletion |
| pre/post git blobs | `59bf08c` / `53c1fe0` |
| patched file | `458342e84078c0233954dec1fcf6d6cfec447c96b9ba76f1bbfbe8f9398527d6` |
| `kMaxShortSequence`/`kNumBytes` references | 10, all inside `short_sequence.h` |
| `kNumBytes` at 512 | `(512+3)/4+2 = 130` = 2 size bytes + 128 base bytes = exactly 512 bases |
| length field | 16-bit, so 512 is representable |
| length guard | all three `Assign` overloads still throw above `max_size()` |

Independent native builds (GCC 14.3.0, `-O3 -fopenmp -pthread`, no debug
info) reproduce the predecessor hashes exactly:

| build | sha256 |
|---|---|
| unpatched | `f756ebc72f0be2147e71137e6c9a9a55edae62ceb92dc94eb76d318388a55eb1` |
| patched | `4d40e0aa9b55b2a3bcec7d890841c483373efde640ca4c49e69a7383097c9426` |

Behavioral tests (`OMP_NUM_THREADS=1`, because IDBA-UD is
multithreaded-nondeterministic):

| test | result |
|---|---|
| 3 valid paired libraries of 100/128 bp records, 2k-20k records | both builds rc 0; `contig.fa` byte-identical; all non-align outputs identical; 13,332 align records semantically identical |
| align record files | differ only in the 3 uninitialized struct padding bytes after `bool is_reverse`; zero field differences |
| real 251 bp merged input, 2,000 records | unpatched rc -6 at the limit; patched rc 0, 6 contigs `15954133...`, byte-identical to the attested donor `cf59219b...` |
| ASan/UBSan boundary test | lengths 1..512 round-trip, 513 throws, no sanitizer report |

The align-file byte differences are an upstream serialization artifact:
`WriteHashAlignerRecords` writes the whole 36-byte `HashAlignerRecord`
struct including padding.

**Pre-existing upstream defect (not introduced or fixed by this patch):** if
insert-size estimation is invalid, `AddPairs()` returns before
`set_library_info()`, and the next `scaffold_graph.sd(level)` reads an empty
vector. Degenerate inputs (no contigs, or unrelated mates) then SIGSEGV after
`invalid insert distance`, identically in the patched and unpatched builds
when both reach the path. Fixing that would require a separate upstream guard;
it is deliberately not bundled because it would change the native binary hash
and break donor attribution.

The patch has three recorded identities, and they are not interchangeable.
The committed git-format patch is `09f27a8e...`: applying it at the pin and
running `git diff` reproduces it byte-for-byte. The later overlay receipt
`image-idba-ud-overlay-25787095fa9584f6.json` records
`patches.kmax512 = 52673198...`, which is exactly the same one-line change
serialized as a plain labelled `diff -u` (`--label
a/src/sequence/short_sequence.h --label b/src/sequence/short_sequence.h`).
The frozen kMax512 receipt records `source_patch_sha256 = f501a433...`, which
is **not reproducible** from the pin: no tested serialization reproduces it
(`git diff`, `git diff --no-prefix`, `git diff -U0` through `-U10`, plain
`diff -u`, labelled `diff -u` with `-U0` through `-U10`, CRLF, or no trailing
newline).
That receipt value is therefore historical provenance only. No claim is made
otherwise.

## Admission request

Rendered with `exploratory_builds.plan.render` at main `b4655bd1...`;
`exploratory_candidates.json` is `9af4b9da...` and `build_plans.json` is
`ffa4d575...`. Both inputs changed since the predecessor render at
`f5306f3f`, but the rendered argv is byte-identical to the predecessor
`a23857eb` render except the two relocatable paths (re-verified 2026-12-15).
The exact argv is in the JSON packet. Only `--registry` and the MiCall
adapter checkout are path-relocatable; every digest-bearing token is pinned:
donor image `sha256:36ae5c23...`, tool binary `cf59219b...`, helper
`bdea4ad1...`, adapter `ea51b503...` (`benchmark_assembler.py` `fb38bfde...`,
`denovo.py` `7cfac4f3...`), `Containerfile.assembler-bench` `413e3d63...`,
dependency donors `4c43127e...`, MiCall base `8458f9e5...`.

Read-only launcher preflight with the exact argv:

- source registry (row `source-pinned`): `setup.prepare(...)` **PASS**;
- live pilot registry (`57091afd...`, row `pilot` at `25787095...`):
  **REFUSED** (`not an admissible bounded nonqualifying job`).

Admission snapshot 2026-12-15T06:55Z: `.global-worker.lock` non-blocking
`LOCK_EX` probe **BLOCKED** (errno 11) by the live armed parallel supervisor
(pid 469, started 06:43Z); canonical `STOP` and `P1_BOUNDARY_CLAIM` absent; 70
non-canonical `STOP.*` entries remain unreconciled; watchdog pid 1553 has
`WATCHDOG_ARMED=1` and supports only `pilot`/`copy_overlay`, so a build is
unsupported while armed; every live registry row for the four PX-A tools is
`pilot`; `budget-baseline.json` `active_job` is null; no parent grant exists.
The parent-owned arm-free window is therefore the exact blocker.

## Minimal physical canary (plan only; gated on the parent admission receipt)

Runs only after the parent admission receipt is recorded and the exclusive
lock is held by exactly the canary process, with leases clear, no canonical
`STOP`, no `P1_BOUNDARY_CLAIM`, watchdog unarmed, and `active_job` null.

Input: first 2,000 original Illumina R001 pairs (no reference, no truth),
`R1.fastq` `69cf30fc...`, `R2.fastq` `970b3263...` (preserved in the evidence
bundle). Inside the built image with `--network=none`:

```sh
OMP_NUM_THREADS=1 fq2fa --merge --filter /canary/R1.fastq /canary/R2.fastq /canary-out/merged.fa
OMP_NUM_THREADS=1 idba_ud -r /canary-out/merged.fa -o /canary-out/idba-out
sha256sum /canary-out/idba-out/contig.fa /usr/local/bin/idba_ud /usr/local/bin/fq2fa
```

Expected (measured host-side with the preserved donor binary at one thread,
2.8 s): `merged.fa` `b27858be...`; `contig.fa`
`035dfee599e8cd6aaf975217d0ff20c6b8b6fb3d054ce93c50fdba63dfbad7ab`
(10 contigs, 4,154 B); in-image binaries `cf59219b...` and `bdea4ad1...`.
Resource policy: 2,400 s wall / 4,000,000,000 B sampled RSS. This is not a
benchmark: no truth, no score, no qualification, no promotion.
