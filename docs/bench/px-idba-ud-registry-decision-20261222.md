# IDBA-UD registry state after the frozen-pin donor reconstruction (2026-12-22)

Status: **decision record; no registry row is changed.** This record
supersedes the registry edit proposed in PR #1227. All PX arms remain
NONQUALIFYING.

- Parent issue: `V9roZ0y80gjXs7WrOCgNbH-moral`
- PX-A issue: `ufDFoYy9z1HfmToVwZNCyg-quickly`
- Pin-authority issue: `WsnZSSKuTZcpMSKoZwXnRj-passes`
- Host: `marceline-dev`
- Repository: `https://github.com/ottojung/ivanka.git`
- Read at `origin/main` `da4248ab1c45c75ee94f377360f25f337b1db8a1`

## 1. Question

The granted window `PX-A-ADMIT-20261222-01` reconstructed the IDBA-UD donor
and built the committed frozen adapter recipe `ea51b503` against it. PR
#1227 then proposed moving the **committed source registry's** `idba-ud`
row from `source-pinned` to `image-pinned` for that final image. Is that row
lawful in the committed template?

**No.** The committed registry is the CI-portable source-only template; the
project keeps promoted rows and host-private receipt paths out of it
(`a2b90f11`, "Promoted rows and host-private receipt paths now live only in
a private runtime registry outside the repo. The committed registry stays
source-pinned for GitHub CI"). `docs/bench/px-plan-image-authority-20261222.md`
records the same three-layer model: the checked-in plan is the source-only
template; the live pilot registry owns image and pilot identity.

## 2. Evidence re-derived on 2026-12-22

The receipt is `/workspace/ivanka-exploratory-ten-20261121/receipts/
image-idba-ud-final-897e3dd6d718.receipt.json`, sha256
`4b101ce424a979972b7dc2c21beb07796e3448f75683c0a954234695e1660571`
(re-hashed from the live file; it is a regular file under the live
provenance root).

| Fact | Value | Independent check |
| --- | --- | --- |
| Final image ID | `897e3dd6d718af9f427b2c77579874dffe349cf33e6d0bec45871a63effa28a2` | The store's config blob for this ID re-hashes to the ID; its manifest re-hashes to `sha256:f4090a2d836fe388e359033f411384622cc5b0a2f33699aee1134a3dcbb0892d`, equal to the receipt |
| Donor image ID | `04d7620aeb2b1862d84499920c29bf75140cfa1f27e89e87c6cb3dc28a4f8d9c` | Same check; manifest `sha256:9c6a9dee94e5157db2d08deb5b8dcf0b6e7142b93bd97f67c3d276ecdee0143a`, equal to the receipt |
| In-image `idba_ud` | `cf59219b9b27631acb21679cf830d26d4861f7b67eba7c8c0370b6877885d725`, 11,945,624 B, mode 755 | Walked the final image's 38 `rootfs.diff_ids` through `overlay-layers/layers.json` to their overlay dirs; layer 27 contains the file with exactly this hash, size and mode |
| In-image `fq2fa` | `bdea4ad1d91848835b4e6b65f53803ba97467f5fb9a3c1c5ec8af4306294e7f2`, 645,288 B, mode 755 | Same walk; layer 28 |
| Row bindings | `source_commit a1bafe6b`, `adapter_commit ea51b503`, `image_sha256 897e3dd6`, `qualifying false` | Equal to the committed registry pin and the receipt fields |
| Local policy check | PASS: `checked()` returns the row at `image-pinned`; `build_eligible` true, `cohort_eligible` false | On marceline-dev with the live provenance root |
| Hosted-CI condition | `ValueError: no source-bound image proof: idba-ud` | Same registry checked against an empty provenance root; this is exactly the failing PR #1227 Python job |
| Plan regeneration | Byte-identical to `build_plans.json` (`041f14a5...`) | `exploratory_builds.cli validate`: PASS, 10 nonqualifying plans |

## 3. Registry state ledger for IDBA-UD (independent artifacts only)

The four stage names are the documented stages
`source-pinned -> image-pinned -> pilot -> benchmarked`.

| Stage | Where | State | Artifact |
| --- | --- | --- | --- |
| `source-pinned` | Committed template | **current** | `exploratory_candidates.json` `9af4b9da...`: `image_sha256: null`, status `source-pinned` |
| `image-pinned` | Final adapter image | **reached as an artifact only; not admitted** | Receipt `4b101ce4...`, image `897e3dd6...`, manifest `f4090a2d...`. No pilot on this image |
| `pilot` | Live runtime registry | **current for the previously admitted identity** | Live registry `b585f448...`: image `c82de913...`, adapter `0929af1e`, pilot receipt `bb85dd04...` |
| `benchmarked` | Live runtime registry | **not reached** | No nonqualifying benchmark receipt for IDBA-UD |

`image-pinned` is build evidence, not cohort admission. A pilot requires a
genuine paired-FASTQ pilot on the exact image, and `benchmarked` requires a
benchmark receipt. The live row is an already admitted identity:
`px_registry_migration.verify_additive` refuses to change or downgrade it
("previously admitted identity changed" / "previously admitted arm
downgraded"), and 317 of 662 IDBA-UD arms were still pending at the
2026-12-22 ~18:05Z readback (345 indexed; the index moves as arms complete).

## 4. Decision

1. The committed template stays `source-pinned`. PR #1227 is superseded and
   closed; its exact row remains preserved as
   `docs/bench/px-idba-ud-donor-20261222/proposed-registry-row-idba-ud.json`
   (merged in `14dac0b7`).
2. No live registry change and no demotion. IDBA-UD stays `pilot` at
   `c82de913...`/`0929af1e` while its arms are pending.
3. The final image `897e3dd6...` is preserved and receipt-bound, but
   advancing it to `pilot` or `benchmarked` needs a separate canary/pilot
   grant on that exact image and then a separate reviewed activation - not a
   template edit.
4. A CI-portable provenance design for image-pinned template rows would
   change the proof boundary and needs its own reviewed decision. It is not
   authorized by this record.
5. The receipt stays installed under the live provenance root and is
   referenced by digest, never copied into the portable template.

## 5. Non-claims

This is not a canary, pilot, benchmark, qualification, admission or release.
It changes no MiCall, frozen lineage, image, receipt index, STOP, lease,
worker or arm. The donor reconstruction was a new store identity; it did not
reproduce the historical donor image ID.
