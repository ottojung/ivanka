# IDBA-UD repair donor and OCI admission request (2026-12-13)

Status: **source-only, unexecuted.** This directory is a preparation artifact
for a granted exclusive build window. It is not an image, an image receipt, a
pilot or a registry change, and it changes no lineage file or live registry.
All PX arms remain NONQUALIFYING. Board issue:
`Ko9Dluh1TsVNXWSNw5VuZp-ostermann`.

## 1. Already complete, not repeated here

The crash diagnosis and the source repair are done and reviewed:

- Mechanism: `AddPairs()` returns before `set_library_info()` when the insert
  estimate is unusable, and `Scaffold()` then reads `sd(level)` out of bounds.
- Native repair: vendored IDBA patches `5e5155c0…` (conservative skip) and
  `e0db04d4…` (accessor guard and diagnostic) in the MiCall bench lineage.
  PR 25 was merged into its bench base only (`0929af1e`), never master.
- Adapter repair: explicit `fq2fa`/`idba_ud` preflight, adapter `e12f36c7…`
  at MiCall `0849c22f…`.
- Ivanka source record: branch `audit/idba-ud-adapter-pin-20261213-Y4Y6`
  (`f0bfd9e`, content commit `ea52d35`), which advances the nonqualifying pin
  and records a bounded canary. It is not merged.
- Live receipts: 557 IDBA-UD case receipts on image `25787095` were re-derived
  on 2026-12-13; 13 are resource or measurement failures and none records an
  invalid-insert crash or SIGSEGV.

This packet starts from the remaining gap: no image carries the repaired
adapter, and the repaired native binary has no attested donor.

## 2. Why an OCI admission request

| Fact | Value (re-derived) |
| --- | --- |
| Live registry | `private-frozen-ten-pilot-registry-20gib-20261124.json`, sha256 `57091afd…` |
| IDBA-UD row | `status=pilot`, image `25787095…`, adapter `ea51b503…` (`fb38bfde…`) |
| Overlay receipt | `image-idba-ud-overlay-25787095fa9584f6.json`, sha256 `8141b660…` |
| Overlay native binary | `edf3d1fb…`, helper `bdea4ad1…`, parent `36ae5c23…` |
| Overlay patch record | kMax512 `52673198…`, conservative `5e5155c0…`, fail-closed `e0db04d4…` |
| Images carrying adapter `e12f36c7…` | none (0 hits across the receipt root) |
| Canonical build plan at the source record | `522b0213…`, source registry `b808c6cc…` |

The live overlay is a COPY packaging of the adapter over the frozen parent,
not the committed hash-guarded `Containerfile.assembler-bench`; its receipt
records no donor image ID. The canonical recipe requires a donor image that
already provides `/usr/local/bin/idba_ud` with the exact `TOOL_BINARY_SHA256`
and `/usr/local/bin/fq2fa`, then reinstalls MiCall from the adapter commit.

A pin-only advance is not enough: `exploratory_policy.checked()` fails closed
with `ValueError: no source-bound image proof: idba-ud` because the registry
row is bound to the old image receipt.

**Important:** the committed plan at the source record still carries
`attested_binary_sha256 = cf59219b…`, which is the frozen-pin binary *without*
the scaffolding repair. Building with that binary would reintroduce the native
crash. The donor stage below exists to produce a repaired binary, and the
adapter stage must pass its measured hash as `TOOL_BINARY_SHA256`.

## 3. Exact source identity

| Input | Pin | sha256 |
| --- | --- | --- |
| IDBA source | `loneknightpy/idba` `a1bafe6b012912cd9a76926ec75a98aee6213af6` | archive `e74b6404…` |
| kMax512 patch | `docs/bench/px-experimental-recipes/idba-ud-kmax512/idba-kmax512.patch` (Ivanka branch `px-a/idba-ud-kmax512-review-20261212`) | `09f27a8e…` |
| Conservative patch | MiCall `0849c22f` `patches/idba-a1bafe6b-conservative-scaffold-fix.patch` | `5e5155c0…` |
| Fail-closed patch | MiCall `0849c22f` `patches/idba-a1bafe6b-failclosed-diagnostic.patch` | `e0db04d4…` |
| Patched `src/sequence/short_sequence.h` | after all three patches | `458342e8…` |

The archive is regenerated deterministically with:

```sh
git -C <clean a1bafe6b checkout> archive --format=tar \
  --prefix=idba-a1bafe6b/ a1bafe6b | gzip -n > idba-a1bafe6b.tar.gz
sha256sum idba-a1bafe6b.tar.gz   # e74b6404f1735f44b18581ace4a47b0d220c1563463997049f0aa6eb0b0b9aa7
```

The overlay receipt records kMax512 `52673198…`; the reviewed reproducible
form of the same one-line `128 -> 512` change is `09f27a8e…`. The frozen
lineage's `f501a433…` is not reproducible from preserved material. No claim is
made that any of those three patch texts is byte-identical; the post-patch
source is what determines behavior.

## 4. Donor stage (first requested action)

`Containerfile.donor-idba` starts from the existing frozen parent
`36ae5c23…` (the toolchain image already used by PX), verifies the source
archive, applies the three patches, verifies the patched header hash, builds
`idba_ud` and `fq2fa` with `build-idba.sh`, installs both, and prints their
hashes. It is a donor only; it is never a MiCall source.

Context preparation:

```sh
ctx=<window-scratch>/idba-repair-donor-context
mkdir -p "$ctx"
cp idba-a1bafe6b.tar.gz "$ctx/"
cp -a patches "$ctx/"
cp build-idba.sh "$ctx/"
cp Containerfile.donor-idba "$ctx/Containerfile"
```

Build (window only, under the granted exclusive lock):

```sh
podman build --pull=never --file "$ctx/Containerfile" \
  --build-arg FROZEN_PARENT_IMAGE=sha256:36ae5c23a20e86cf1f93ef9e85fe9fee8b89b38c405f133e800aecc86a094a94 \
  --build-arg IDBA_SOURCE_ARCHIVE_SHA256=e74b6404f1735f44b18581ace4a47b0d220c1563463997049f0aa6eb0b0b9aa7 \
  --build-arg IDBA_PATCHED_SHORT_SEQUENCE_SHA256=458342e84078c0233954dec1fcf6d6cfec447c96b9ba76f1bbfbe8f9398527d6 \
  --tag localhost/ivanka-exploratory-idba-ud-donor:repair-20261213 "$ctx"
podman image inspect --format '{{.Id}} {{.Digest}}' \
  localhost/ivanka-exploratory-idba-ud-donor:repair-20261213
```

The window records the donor image ID and manifest digest, plus the produced
`idba_ud` and `fq2fa` hashes. `edf3d1fb…` is the historical repaired binary;
equality is expected but not required. The donor is accepted only if the
repaired binary passes the canary in section 6 and valid-library output is
byte-identical to the frozen `cf59219b…` donor.

## 5. Adapter image stage

Rendered from the committed plan at `audit/idba-ud-adapter-pin-20261213-Y4Y6`
(`build_plans.json` `522b0213…`); only `--registry` and the adapter checkout
are path-relocatable, and every digest-bearing token is pinned:

```sh
python -m assembler_bench.exploratory_runtime.cli \
  --registry {REGISTRY_PATH} \
  --baseline /workspace/ivanka-exploratory-ten-20261121/budget-baseline.json \
  --tool idba-ud --mode build -- \
  podman build --pull=never \
    --file {ADAPTER_CHECKOUT}/Containerfile.assembler-bench \
    --tag localhost/ivanka-exploratory-idba-ud:0849c22f82b1 \
    --build-arg ASSEMBLER_TOOL_IMAGE=sha256:{DONOR_MANIFEST} \
    --build-arg MICALL_BASE_COMMIT=8458f9e5d34c39a6694b1fb6a40e055d7ce89553 \
    --build-arg MICALL_SOURCE_COMMIT=0849c22f82b18a27a8279040645068165dc34930 \
    --build-arg TOOL_IMAGE_ID={DONOR_IMAGE_ID} \
    --build-arg MICALL_ADAPTER_SHA256=e12f36c768891a251b6699067d85380044a2b56d02fd2d67126d4056bfa6ce63 \
    --build-arg MICALL_DENOVO_SHA256=7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694 \
    --build-arg CONTAINERFILE_SHA256=413e3d63f152d034b77bb8d893ec986fd41fee1ee870e1ba3fd30252ed919a07 \
    --build-arg DEPENDENCY_DONORS_SHA256=7e73bdd054b38bd5e17925cbe76473052221bc12d28999ca11761ebde044ff88 \
    --build-arg TOOL_BINARY_SHA256={MEASURED_REPAIRED_IDBA_UD} \
    {ADAPTER_CHECKOUT}
```

The adapter checkout is MiCall `0849c22f`; the target tag is currently free
(registry row and lineage record both carry no final image digest).

## 6. Canary and pilots

Before any registry change, inside the new image with `--network=none`:

1. Invalid-insert fixture (`tests/fixtures/idba_ud_invalid_insert` at
   `0849c22f`, nonclinical): the adapter must exit 0, print the fail-closed
   diagnostic, and leave `contig.fa` equal to `contig-100.fa`
   (`204252a3…`). A SIGSEGV or a nonzero exit is a failure.
2. Valid-library control: output must be byte-identical to the frozen donor
   run (no repaired-path change on valid libraries).
3. After the registry transition only, the ordinary bounded PX-R004 and
   PX-H037 arms under the parent's STOP ownership.

## 7. Host validation performed for this packet (2026-12-13)

Built from a clean `a1bafe6b` clone with host GCC 15.2.0 (`-O2 -fopenmp
-pthread`, one thread for runs). These hashes are host diagnostic builds, not
the donor identity:

| Check | Result |
| --- | --- |
| Three patches apply to clean `a1bafe6b` | all clean |
| Pristine `idba_ud` | `aa3faca6…` |
| Patched `idba_ud` | `ca5acfab…` |
| Patched `fq2fa` | `ea79504e…` |
| Invalid-insert input (`R1 fe2c34…`, `R2 e65ea0…`, merged `7273c36…`) | pristine exit 139 SIGSEGV after `invalid insert distance`; patched exit 0 with the fail-closed diagnostic, `contig.fa == contig-100.fa` `204252a3…` |
| Valid-library input (merged `38068fed…`) | both exit 0; every non-align output byte-identical (`contig.fa 77640df9…`, `scaffold.fa 74562cdd…`, `graph-*.fa`, `kmer`, `local-contig-*.fa`, `begin`, `end`) |

The patched invalid-insert `contig.fa` hash independently matches the
2026-12-13 repair canary evidence (`204252a3…`).

## 8. Admission state at request time

No coordinator grant is held. A read-only probe on 2026-12-13 found the PX
supervisor running (`s6-supervise px-cohort-supervisor`, pid 458; watchdog pid
1585), no canonical `STOP`, nine non-canonical `STOP.<token>` sentinels
awaiting reconciliation, `budget-baseline.json` (`e482773a…`) with
`active_job = null`, and no `/proc/locks` holder of `.global-worker.lock`
(inode 6343237) at the probe instant. A build is admitted only with an
explicit grant, an arm-free boundary, exclusive `.global-worker.lock`,
reconciled STOP sentinels, a clear lease, an unarmed watchdog for build mode,
and a null active job. None of that is claimed here.

## 9. What a granted window must produce, in order

1. Donor image ID and manifest digest, `idba_ud` and `fq2fa` hashes, and the
   donor build log.
2. Adapter image ID and manifest digest, plus an
   `ivanka.exploratory.image.receipt.v1` recording the adapter `0849c22f`,
   the donor identity, the repaired binary hash and `qualifying=false`.
3. Canary results from section 6.
4. Parent-owned: registry transition together with the pin record, a measured
   version entry and `raw_csv_contract.py`; then PX-R004/PX-H037.

## 10. Non-claims

No image, container, canary, arm, registry, receipt, lineage, lock, STOP,
lease or frozen-MiCall state was created or changed in preparing this packet.
No donor exists yet, no binary or image digest is predeclared, and no
qualification is claimed.
