# IDBA-UD frozen-pin donor reconstruction (2026-12-22)

Status: **the granted exclusive window `PX-A-ADMIT-20261222-01` reconstructed
the native IDBA-UD donor as a new identity and built the committed frozen
adapter recipe `ea51b503` against it.** The final adapter image contains
exactly the frozen-pin binaries `idba_ud cf59219b…` (11,945,624 B) and
`fq2fa bdea4ad1…` (645,288 B). No canary, pilot, benchmark, registry row,
receipt index, frozen lineage or MiCall file was changed. All PX arms remain
NONQUALIFYING. Option B (accept `edf3d1fb…` and revise the frozen lineage)
was not authorized and was not done.

Issue `ufDFoYy9z1HfmToVwZNCyg-quickly` (PX-A), parent
`V9roZ0y80gjXs7WrOCgNbH-moral`, host `marceline-dev`.

## Grant, window and boundary

| Field | Value |
| --- | --- |
| Grant | `PX-A-ADMIT-20261222-01` (parent owner `agent-dITrI0weJ6iExE3e4PREyb-hurriedly`, recorded 2026-12-22T15:41:39Z) |
| Window | `px-a-idba-donor-reconstruction-20261222T1530Z` |
| Epoch | `idba-donor-reconstruction-20261222T1530Z` |
| Owner token | `idba-donor-reconstruction` |
| Boundary record | `state/boundary-evidence-px-a-idba-donor-reconstruction-20261222T1530Z.json`, sha256 `a13054456966f95c1a72404b7b23176ae3ba65304a4a19a408f8fb92cd2dab7f` (copy in this directory) |
| Root STOP | sha256 `a03c7b490eb63c081ebcde2bc75091fb6e56508e1913f18ce0817331c78cee1a`, armed 16:07:28Z, retired 16:14:37Z through the terminal record path (nonce `fa557feadbad75865ebaf4463a5a0cf2`, audit `stop_terminal_retired`) |
| Admission packet | `/workspace/vAwGhD3xNxrpNg7DHAaLGr-ivanovna-ufDF-20261222/evidence`; packet sha256 (of `SHA256SUMS`) `a13ee3d2d440dbf88743e49376589cec194144b4473671d3ae647150cd2d1a4b` |
| check-only | PASS 45/45 pinned checks before STOP was armed (`raw/check-only-2026-12-22T160728Z.json`, sha256 `b7c0f56c583133d0d266bfa25f8a23531d3d62dd9ad68e8bcb3a4e0e6e39a1ee`) |

Boundary at 16:11:52Z: `active_leases: []`, `lock_probe: "exclusive"` (the
window held `LOCK_EX`), `supervisor_holding_lock: false`, `P1_BOUNDARY_CLAIM`
absent, `budget-baseline.json` `active_job` null, root STOP exactly the owner
token, independent watchdog alive (pid 255663) and not disarmed. No arm was
killed, stopped or edited to obtain the boundary; the PX supervisor drained
naturally after the STOP was armed.

## Historical donor identity re-derived from primary records

The historical donor `36ae5c23a20e86cf1f93ef9e85fe9fee8b89b38c405f133e800aecc86a094a94`
is absent from the live image store. Its preserved config and manifest were
re-read from the read-only `/workspace-old` mount backup and hashed in this
window (`raw/historical-donor-verification.json`):

- config blob sha256 equals the image ID itself; manifest sha256
  `765131c22e133f143c24fd67c6608bbbaa560c6d79cd8ceb1276acf2512e31f1`;
  the config's 28 `rootfs.diff_ids` equal the manifest layers exactly;
- those 28 layers are the exact manifest prefix of the present overlay image
  `25787095…` (`sha256:16290d97…`), which adds exactly one layer;
- the overlay image's `GraphDriver` has 28 LowerDir entries, all present;
- the donor top layer (first LowerDir,
  `store/overlay/6fde19d7…/diff`) contains `idba_ud` `cf59219b…`
  (11,945,624 B) and `fq2fa` `bdea4ad1…` (645,288 B), equal to the
  independently preserved copies and to `idba-context/`;
- the preserved build log `run-idba-ud-1795468546477399865.log`
  (sha256 `479d12d8…`) shows the donor was built `FROM
  localhost/micall:minimal-8458f9e5-ivanka-20261117`, `COPY idba_ud` and
  `COPY fq2fa` into `/usr/local/bin`, `chmod 0755` plus hash guards, and
  produced `36ae5c23…`;
- the frozen receipt `receipts/image-idba-ud-kmax512-ea51b503-20261123.json`
  sha256 `90cd9eb2…` records that donor, these two binaries and the frozen
  parent `da795bbd…`.

## Source provenance

`loneknightpy/idba` at `a1bafe6b012912cd9a76926ec75a98aee6213af6` was cloned
fresh. The committed patch
`docs/bench/px-experimental-recipes/idba-ud-kmax512/idba-kmax512.patch`
(`09f27a8e…`) applies cleanly; the patched
`src/sequence/short_sequence.h` hashes `458342e8…`; `git diff` after applying
reproduces `09f27a8e…` byte-for-byte. The frozen receipt's
`source_patch_sha256 f501a433…` is historical provenance and is not
reproducible from the pin; it is recorded, never claimed derived. The
committed patch is the upstream-prescribed `kMaxShortSequence` 128 -> 512
configuration for >128 bp reads.

## Reconstruction

Donor context (three files, context sha256
`5d0b7856438e952b1af3e7caee711082641880e7efb6c822d57859af6b92a3dd`):

- `Containerfile.donor-idba-reconstruction` (`da782ce6…`): `FROM
  da795bbd…` then hash-guarded `COPY` of the two binaries; the `RUN` verifies
  sha256, byte size and executability inside the build;
- `idba_ud` `cf59219b…` and `fq2fa` `bdea4ad1…`, copied from the preserved
  artifacts.

Donor build log `build/donor-build.log` shows `STEP 1/4: FROM da795bbd…`
and a successful commit. Result:

| Field | Value |
| --- | --- |
| Tag | `localhost/ivanka-exploratory-idba-ud-donor:reconstruction-20261222` |
| Image ID | `04d7620aeb2b1862d84499920c29bf75140cfa1f27e89e87c6cb3dc28a4f8d9c` |
| Manifest digest | `sha256:9c6a9dee94e5157db2d08deb5b8dcf0b6e7142b93bd97f67c3d276ecdee0143a` |
| Receipt | `image-idba-ud-donor-reconstruction-04d7620aeb2b.receipt.json`, sha256 `9a4f47f5268453711e281037b66dcb3970b1ffa18adf037b0e26cea31bbe57a4` |

The historical image ID is **not** reproduced: the donor's config embeds a
creation timestamp, so this is a new identity with the same parent and the
same two tool binaries.

## Final adapter image

The committed frozen recipe
`ottojung/MiCall ea51b503` (`Containerfile.assembler-bench`
`413e3d63…`) was built through the project build launcher
(`assembler_bench.exploratory_runtime.cli --mode build`, source registry row
`source-pinned`), with `TOOL_IMAGE_ID=04d7620a…` and
`TOOL_BINARY_SHA256=cf59219b…`.

| Field | Value |
| --- | --- |
| Tag | `localhost/ivanka-exploratory-idba-ud:ea51b5030edf` |
| Image ID | `897e3dd6d718af9f427b2c77579874dffe349cf33e6d0bec45871a63effa28a2` |
| Manifest digest | `sha256:f4090a2d836fe388e359033f411384622cc5b0a2f33699aee1134a3dcbb0892d` |
| Created | 2026-12-22T16:13:58Z |
| In-image `idba_ud` | `cf59219b…`, 11,945,624 B, mode 755 |
| In-image `fq2fa` | `bdea4ad1…`, 645,288 B, mode 755 |
| Launcher run record | `run-idba-ud-1797956029615809324.json`, sha256 `c021e64b…`; launcher argv sha256 `2eda4580…` |
| Launcher log | `run-idba-ud-1797956029615809324.log`, sha256 `2ef7c0f4…` |
| Peak launcher-tree RSS | 196,399,104 B |
| Receipt | `image-idba-ud-final-897e3dd6d718.receipt.json`, sha256 `4b101ce424a979972b7dc2c21beb07796e3448f75683c0a954234695e1660571` |

### Recorded attempts (not hidden)

1. 16:12:07Z, first launch: `FROM sha256:9c6a9dee…` failed with exit 125,
   `image not known`. Podman 5.8.2 records a manifest digest for a locally
   built image but cannot resolve it as a `FROM` reference. The launcher had
   already reaped the process group, but its post-build orphan cleanup hit a
   transient `podman unshare du` failure and left lease
   `idba-ud-1797955928155928139` active-unreleased.
2. Recovery: `podman ps -a` and `podman ps -a --external` were empty; the
   documented `clean_stopped_build` then returned
   `{"removed_external_build_containers": [], "dedicated_store_bytes_after_cleanup": 12677500928}`
   and the lease was closed with that real proof
   (`raw/build-lease-recovery.json`). Nothing was killed; the process group
   was already stopped with the launcher's teardown proof.
3. 16:13:49Z, second launch: the same donor was consumed by its image ID
   (the manifest digest stays recorded above). Same recipe, same parent,
   same binaries, same adapter. Exit 0.

## Proposed registry transition (not applied)

The grant authorizes no registry change in the window. The evidence supports
exactly one transition, `idba-ud: source-pinned -> image-pinned`:

- `image_sha256`: `897e3dd6d718af9f427b2c77579874dffe349cf33e6d0bec45871a63effa28a2`
- `image_evidence`: the final receipt above (sha256 `4b101ce4…`), installed by
  the parent under the live provenance root
  `/workspace/ivanka-exploratory-ten-20261121/receipts/`;
- proposed row: `proposed-registry-row-idba-ud.json` in this directory.

**Pilot and benchmarked are not reached and are not claimed**: this grant
excludes canaries, pilots and benchmark arms. The parent-owned registry
migration remains a separate step, and the `savage-denovo PX-R040` policy
decision that blocked earlier migrations is unchanged by this window.

## Non-claims

This is not a canary, pilot, benchmark, qualification or release. It does not
claim the historical donor image ID, does not alter the frozen lineage JSON,
does not change any existing image or receipt, and does not introduce PX into
the seven-way acceptance. The reconstructed donor and final image are new
store identities; their receipts say `qualifying: false`, `pilot: false`,
`benchmark: false`.
