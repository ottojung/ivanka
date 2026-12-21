# Tadpole donor image lost; the window must rebuild it (2026-12-21)

Status: recovery determination. No image, registry, receipt, lineage or
frozen-MiCall state was changed. All PX work stays nonqualifying.

## Loss

The donor image recorded by
[`donor-attestation.json`](px-tadpole-donor-20261212/donor-attestation.json)
is absent from the configured exploratory store
(`CONTAINERS_STORAGE_CONF=/workspace/ivanka-exploratory-ten-20261121/storage.conf`,
graphroot `/workspace/ivanka-exploratory-podman-20261121/store`) as of
2026-12-21:

- image ID `2f20c908b01303adbded6cb605389e8bedb8aceca7dec3a5fb03e00698e5671d`;
- manifest `sha256:322049b56d9ea6fb0d7f2973916bb2e4c2c3abb011ebb9fdbfde5cfd84f07a61`;
- tag `localhost/ivanka-exploratory-tadpole-donor:bbtools-7eaa09de`.

`podman image exists` exits 1 for the ID, the manifest digest and the tag.
The same probe over every overlay image store found on the host (13 stores,
186 image entries: the configured store and its alternate roots, the podman
default store, the qt/reuse-probe/restore stores under `/workspace`, and
`/home/lubko/.local/share/containers/storage`) finds no entry named by either
digest, and no file named `2f20c908…` or `322049b5…` exists under
`/workspace`, `/home`, `/var` or `/run`.

Present controls in the same store: the frozen parent
`da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`
(`sha256:52e6bed1…`) and the measured pilot
`c736c0c3607002a0198db0bdd9eb36fe2ec7af0b450b4debd2380d3affc8b65e`
(`sha256:dd2a544a…`, tag `…:frozen-8458f9e5`). The final plan tag
`localhost/ivanka-exploratory-tadpole:3fd7f695c378` is also absent; it was
never built.

The attestation is a measurement record of the donor build
(2026-12-13T21:54Z) and native smoke (2026-12-14), not a statement that the
image is currently present. Do not read its IDs as present.

## What still verifies

- The cached BBTools archive
  `/workspace/ivanka-exploratory-ten-20261121/native/tadpole-image/BBTools.tar.gz`
  is `sha256:7eaa09de…`, equal to the lineage pin; `verify_tadpole_donor.py
  --archive` passes 13/13 checks (parent, source commit, archive, script,
  class manifest, both runtime data trees, measured JRE identity).
- `frozen_tadpole_lineage.json` still records `donor_image_id` and
  `final_image_sha256` as null, so the loss contradicts no lineage field: the
  historical donor was never a lineage identity.
- The measured pilot and its retained receipt are unchanged and remain the
  only Tadpole execution evidence.

## No exact restore

The donor config embeds its creation timestamp
(`2026-12-13T21:54:05.888759742Z`) and the layers embed build-time mtimes and
the then-current Debian package state, so rebuilding the recipe cannot
reproduce the recorded image ID. There is no external copy of the image on
this host. A rebuild is a new identity to attest, not a restoration.

## Window work

The parent-owned exclusive window (`V9roZ0y80gjXs7WrOCgNbH-moral`) now has
to rebuild the donor before the final adapter image:

0. build the donor from `Containerfile.donor-bbtools` with the pinned
   archive, then record its new image ID, manifest digest and JRE package
   record;
1. render the committed plan with the new donor digest and ID, build the
   free tag `localhost/ivanka-exploratory-tadpole:3fd7f695c378`, and record
   `final_image_sha256`;
2. attest `donor_image_id` and `final_image_sha256` in
   `frozen_tadpole_lineage.json`;
3. run one physical and one synthetic canary, then migrate the registry
   through `px_registry_migration`.

The exact donor and final commands are in the
[donor README](px-tadpole-donor-20261212/README.md).

## Blocker: admission

On 2026-12-21 `.global-worker.lock` (inode 6343237) admits a shared probe but
refuses a non-blocking exclusive probe with
`BlockingIOError(11, 'Resource temporarily unavailable')`; live P1 runners
hold it shared. There is no canonical `STOP`, no `P1_BOUNDARY_CLAIM` and no
build/window grant. The binding founder decision gives P1 the next worker
boundary, so this front cannot self-grant a build window.

Owner decision: grant one bounded arm-free exclusive window for the donor and
final rebuild, or provide an external copy of the donor image.
