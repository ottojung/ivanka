# PenguiN attestation overlay on the active pilot image (2026-12-22)

Status: **reviewed build-path packet only.** No image was built, tagged or
imported; no pilot, canary or benchmark arm ran; no PX-ADMIT token or STOP was
requested, armed or retired; no registry, live config, lease, worker or runtime
state was changed. All PX arms remain NONQUALIFYING.

Issue: `lOL3vqAAfepDN53KggHDNO-guest` (PX-C). Parent:
`V9roZ0y80gjXs7WrOCgNbH-moral`. Host: `marceline-dev`.
Repository: `https://github.com/ottojung/ivanka`.

This packet supplies the *reviewed overlay build path* that the
2026-12-22T18:14:37Z PX-C admission request listed as a missing precondition.
The parent's 2026-12-22T18:06:17Z decision recorded no owner value for the six
PX-C decisions, and its 2026-12-22T18:40:52Z decision denied admission with the
five PenguiN owner values as the single unmet precondition while explicitly
listing the overlay path as a separate, dependent gate. This packet does not
decide any owner value.

## 1. Why an overlay instead of another native rebuild

`plass` embeds its build path (`kerasify`), so a native rebuild of `penguin`
cannot reproduce the attested binary digest `a175c7af...`. The active pilot
image already contains the attested binary and the exact adapter code:

| inherited fact | value |
| --- | --- |
| parent image ID (OCI config digest) | `458ff3d095ecf7db1b3622b56dafb9eec0947f2c3e567fcc3da3ea69f7dba924` |
| parent manifest digest | `sha256:17e26881dbdd37d962b5b9d69aa223b716e7d4f473588b60fc5a8ee82154375c` |
| parent image tag | `localhost/ivanka-exploratory-penguin:frozen-8458f9e5-8e7c55a3` |
| parent image receipt | `5ab7651c768aa29da9346cd5fa51a89d5d14ff757fbdff23e16eefbf6e7af7c1` |
| parent live registry | `b585f4487de4021157d3ac5482ae5ee22a29b26d5a533bf58e60eecad99ab3e4` |
| inherited penguin binary | `a175c7af8bed75b9add8229b30ee57380eaa4ffb67e351a8f5e91e43584bec0a` |
| adapter branch / commit | `bench/frozen-8458f9e5-penguin-20261123` / `8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257` |
| adapter commands hash | `85102451b3e10f312c31fb2a6c64b7020bac28fa5e255c9007b4e0a61f6395e1` |
| adapter de novo bridge | `4dd00768d2954345d1e52aeda04ab09b6d3b9a8ad30903c396833ed81ad86def` |
| tool source | `https://github.com/soedinglab/plass` `ac83d8fa2fd315738afe675609a3dea05837cfea` |
| tool licence | GPL-3.0, `LICENCE.md` `589ed823e9a84c56feb95ac58e7cf384626b9cbf4fda2a907bc36e103de1bad2` |
| frozen parent image | `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` |
| frozen seven manifest | `9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f` |
| frozen upstream master | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |

The overlay therefore starts `FROM` the exact parent and adds one verification
layer: it hashes the inherited `penguin`, the imported adapter command file and
the imported de novo bridge, and proves the pinned source commit is embedded in
the ELF. It installs nothing, copies nothing and needs no network. The
`MICALL_DENOVO_ASSEMBLER` inherited environment is deliberately left unchanged:
the adapter calls `benchmark_assembler.assemble` directly and does not read the
selector, so changing it would be an unmeasured behavioural change.

The two-pass `TOOL_BINARY_SHA256` bootstrap is not needed or used here. That
bootstrap exists to attest a *newly built* path-dependent binary; this overlay
inherits the already-attested binary and proves its digest instead.

## 2. Pinned plan

`benchmarks/exploratory_builds/penguin_overlay_plan.json` is generated and
byte-checked from three committed records:

- `benchmarks/assembler_bench/exploratory_candidates.json` (adapter and source
  pins, frozen baseline);
- `benchmarks/exploratory_builds/frozen_penguin_lineage.json` (adapter branch,
  staged adapter blobs, parent image and receipt);
- `benchmarks/exploratory_builds/recipe_audit.json` (attested binary and the two
  adapter hashes).

The module refuses to load the pins unless all three agree. The parent image,
manifest and receipt are recorded expectations observed on 2026-12-22; the
eventual boundary re-verifies the live registry and receipt by exact SHA256
(`verify-parent`), so a changed live identity fails closed instead of silently
rebinding.

Plan file sha256:
`d5f1c62c53d01e961356650e9f586d792e0d094aa90a57f991a15b752558a342`.
Containerfile sha256:
`4374018016500b43d9bf717933dd968581b6527db9899eec839857c49e021ab0`.

## 3. Exact build command

The command template is produced by:

```sh
cd /path/to/ivanka
PYTHONPATH=benchmarks python3 -m exploratory_builds.penguin_overlay render \
  --registry-path "$PWD/benchmarks/assembler_bench/exploratory_candidates.json" \
  --build-context "$PWD/docs/bench/px-penguin-overlay-20261222"
```

It renders (placeholders shown, no live path is claimed):

```text
python -m assembler_bench.exploratory_runtime.cli \
  --registry {REGISTRY_PATH} \
  --baseline /workspace/ivanka-exploratory-ten-20261121/budget-baseline.json \
  --tool penguin --mode build -- \
  podman build --pull=never --network=none \
    --file {OVERLAY_CONTAINERFILE} \
    --tag {IMAGE_TAG} \
    --build-arg PARENT_IMAGE={PARENT_IMAGE_REF} \
    --build-arg MICALL_BASE_COMMIT=8458f9e5d34c39a6694b1fb6a40e055d7ce89553 \
    --build-arg MICALL_SOURCE_COMMIT=8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257 \
    --build-arg TOOL_SOURCE_COMMIT=ac83d8fa2fd315738afe675609a3dea05837cfea \
    --build-arg TOOL_BINARY_SHA256=a175c7af8bed75b9add8229b30ee57380eaa4ffb67e351a8f5e91e43584bec0a \
    --build-arg ADAPTER_COMMANDS_SHA256=85102451b3e10f312c31fb2a6c64b7020bac28fa5e255c9007b4e0a61f6395e1 \
    --build-arg ADAPTER_DENOVO_SHA256=4dd00768d2954345d1e52aeda04ab09b6d3b9a8ad30903c396833ed81ad86def \
    --build-arg PARENT_IMAGE_SHA256=458ff3d095ecf7db1b3622b56dafb9eec0947f2c3e567fcc3da3ea69f7dba924 \
    --build-arg PARENT_IMAGE_RECEIPT_SHA256=5ab7651c768aa29da9346cd5fa51a89d5d14ff757fbdff23e16eefbf6e7af7c1 \
    {BUILD_CONTEXT}
```

`{PARENT_IMAGE_REF}` is
`localhost/ivanka-exploratory-penguin:frozen-8458f9e5-8e7c55a3@sha256:17e26881dbdd37d962b5b9d69aa223b716e7d4f473588b60fc5a8ee82154375c`.
`{IMAGE_TAG}` is
`localhost/ivanka-exploratory-penguin:overlay-458ff3d095ec-8e7c55a3`.

The eventual execution still needs the exclusive boundary, a named PX-ADMIT
grant and an owner-bound STOP. This packet does not provide or request them.

## 4. Receipt contract

The post-build readback is an
`ivanka.exploratory.penguin-overlay-observation.v1` with the new image ID and
manifest digest, the parent image ID and manifest digest, the exact labels, the
three in-image hashes, the ELF source-commit proof, and the successful
`exploratory_runtime` launcher receipt and argv digests. The module verifies it
and emits an `ivanka.exploratory.image.receipt.v1` carrying at least:

- `parent_image_sha256` = `458ff3d0...`;
- `parent_image_receipt_sha256` = `5ab7651c...`;
- `source_commit` = `ac83d8fa...`, `adapter_commit` = `8e7c55a3...`;
- `native_binary_sha256` = `a175c7af...` and the matching in-image hash;
- the frozen parent, seven manifest and upstream master;
- `qualifying` false, `pilot` false, `benchmark` false,
  `seven_way_psi_release_inclusion` false.

`px_candidate_admission.candidate` then accepts the staged row only when the
row is `image-pinned`, the image differs from the active one, both parent fields
match, and the source and adapter pins are unchanged. The existing admission
code is not modified by this packet.

Example (after an admitted build and readback only):

```sh
PYTHONPATH=benchmarks python3 -m exploratory_builds.penguin_overlay receipt \
  --observation /path/to/observation.json \
  --output /path/to/receipts/image-penguin-overlay-<image16>.json
```

A receipt is never written for an unverified image; the CLI refuses to
overwrite an existing file.

## 5. Rollback

- The active registry is never activated or rewritten by this path.
- The parent image `458ff3d0...` and its receipt `5ab7651c...` are read-only;
  never remove, retag or rewrite them.
- On failure or abandonment, remove only the new local tag after proving no
  container, lease or registry row references it. The parent and its layers
  stay.
- Keep the build log and any verified observation under the agent evidence
  directory. Do not manufacture a receipt from a partial build.
- The eventual PX-ADMIT and STOP belong to the grant owner; this path neither
  arms nor retires them.

## 6. Validation performed

```sh
PYTHONPATH=benchmarks python3 -m unittest test_penguin_overlay
# 16 tests OK
PYTHONPATH=benchmarks python3 -m unittest \
  test_exploratory_builds test_px_candidate_pilots \
  test_px_version_archive test_px_cohort_finalization
# 66 tests OK
ruff check --select E4,E9,F,B006,B018,B023 \
  benchmarks/exploratory_builds/penguin_overlay.py \
  benchmarks/test_penguin_overlay.py
# All checks passed
git diff --check
```

Read-only check against the live parent registry and receipt (no write, no
container, no token):

```sh
PYTHONPATH=benchmarks python3 -m exploratory_builds.penguin_overlay verify-parent \
  --registry /workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json \
  --receipt /workspace/ivanka-exploratory-ten-20261121/receipts/image-penguin-frozen-8458f9e5-8e7c55a3.json
# parent 458ff3d0 / manifest 17e26881 / receipt 5ab7651c / registry b585f448
# adapter 8e7c55a3 / source ac83d8fa / binary a175c7af
```

No live registry, receipt, image, container, STOP, lease, token or worker was
read for modification or changed.

## 7. Remaining gates

1. Owner records `penguin-stitcher-memory`, `watchdog-wall-ceiling`,
   `watchdog-rss-ceiling`, `stitcher-A-floor` and `penguin-pilot-input`
   (plus `pehaplo-license` for PEHaplo). No value is inferred here.
2. A reviewed resource design makes the watchdog ceilings grant-bound.
3. PX parent issues the named PX-ADMIT tokens and an owner-bound STOP.
4. Exclusive boundary, admitted overlay build, image receipt and readback.
5. Physical and synthetic pilots on `088a26ed...` under the approved profile.
6. `px_candidate_admission.prepare`, then a separate reviewed registry
   activation.

SAVAGE remains in the ordinary P3-deferred roster. PEHaplo remains blocked by
default on its licence decision and toolchain design.
