# SKESA frozen-8458f9e5 OCI build admission request

Source-only PX-A packet for the SKESA frozen adapter
(`bench/assembler-skesa-vector-retry-20261213`). It records the exact build
inputs, the rendered admission command, a read-only preflight, the current
admission blocker and one minimal physical canary plan. It is not a cohort
measurement and grants no authority to promote an image.

- Machine-readable request:
  [`oci-admission-request.json`](oci-admission-request.json), sha256
  `339d3ff9556dbcb045ad2382f4998b3f3fffb0840cfdc23b86d50301927cdf2b`.
- Tool source: `https://github.com/ncbi/SKESA` @
  `34c872e7fd61c758d0d3917acd76507a43edfc64`, NCBI public domain
  (US Government Work) with bundled third-party exceptions
  (`LICENSE` at the pin).
- Adapter commit: `bb724833fea0fd31706c3a9a9a34abc0549b7db6`, three commits
  ahead of clinical master `8458f9e5` (immediate parent `2fb3cd5a`, the
  pilot-bound zero-contig adapter).
- Reviewed at Ivanka main `47341aa` (2026-12-14), host `marceline-dev`.
- All PX arms stay NONQUALIFYING. No OCI build, container run, registry
  promotion or global-worker-lock acquisition happened for this packet.

## Why an admission packet is needed

The live SKESA pilot image is real and has a pilot receipt, but it was not
built from the committed hash-guarded recipe. Its build log
`run-skesa-1795466384722895715.log` (sha256 `328d44d9…`) is the simple-COPY
recipe:

```
FROM localhost/micall:minimal-8458f9e5-ivanka-20261117
COPY benchmark_assembler.py /opt/venv/lib/python3.12/site-packages/micall/core/benchmark_assembler.py
COPY skesa /usr/local/bin/skesa
```

The committed
[`Containerfile.assembler-bench`](https://github.com/ottojung/MiCall/blob/bb724833fea0fd31706c3a9a9a34abc0549b7db6/Containerfile.assembler-bench)
instead takes `ASSEMBLER_TOOL_IMAGE`, removes the old MiCall installation,
copies the current MiCall source and re-syncs the environment with `uv`.
`frozen_skesa_lineage.json` records this exactly as
`exact_committed_recipe_match: false`. The adapter code in that image is
exact for the old pin; the packaging recipe is not.

The vector-retry pin `bb724833` adds one bounded retry when the pinned SKESA
CLI exits 1 without FASTA and its last line is exactly
`Reads are too short for selected minimal kmer length`. The retry appends
`--vector_percent 1.0` and records both lines in the same log. Every other
failure stays fatal, and the zero-contig path is unchanged.

## Identity

| Item | Value |
|---|---|
| Adapter branch / commit | `bench/assembler-skesa-vector-retry-20261213` / `bb724833…` |
| `benchmark_assembler.py` | `cd1c6780e5b40fc4d1e9a66194d349c980fdbeef8dad00d4711393eea7294195` |
| `denovo.py` | `c622f0371901de682b5ea6c2486e2ccedc7793421401ca186d5c9d4938a05230` |
| `Containerfile.assembler-bench` | `701e0e8c2ba8259f0ab27ce2071c3600dbc9acf0a1b42035607ffada54c29083` |
| `test_benchmark_assembler.py` | `0c2ad60927efc5b9aa6ac354e0ef8067fa4bf95420a55fcb73b5d75f4ff6e068` |
| `test_skesa_vector_fallback.py` | `81f927f5e7bf69f1ca9d36a9af1a6f5862792ae8ff913fcb0f4c83f5b8bb9d5a` |
| Native `skesa` ELF | `d7d97a95add33476e3b84ad8dab48db7278c3833ef8a9df76b08d1bbd78fb85c` |
| Preserved ELF path | `/workspace/ivanka-exploratory-ten-20261121/skesa-context/skesa` |
| Donor image (existing frozen image) | `ed0770eec1d6e7ca9318a447e4f7fbe1cd12b98ea38b50ec766893b8d388392e` |
| Donor image receipt | `752b2a6d2dee4cf4a86ea722adc49b9dbd14f5a5aedb6bb193b4650dc2d063be` |
| Donor build log | `run-skesa-1795466384722895715.log` `328d44d9…` |
| Frozen parent image | `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` |
| Target tag | `localhost/ivanka-exploratory-skesa:bb724833fea0` (absent) |

The donor is the existing frozen zero-contig SKESA image: it is the local
image whose receipt attests `/usr/local/bin/skesa` at `d7d97a95…`. A read-only
`podman image exists sha256:ed0770ee…` returned true. This is not a
"build-attested donor image": `frozen_skesa_lineage.json` records
`donor_image_id: null` and `final_image_sha256: null`.

## Re-derived facts (not board claims)

- `git ls-remote` at 2026-12-14: `ncbi/SKESA` HEAD is `34c872e7…`.
- My own MiCall clone at `bb724833…`: the three adapter file hashes above and
  both test hashes are reproduced from the Git objects; the parent is
  `2fb3cd5a…` and the merge base with clinical master is `8458f9e5…`.
- `sha256sum` of the preserved SKESA ELF equals `d7d97a95…`; the receipt
  `752b2a6d…` records the same native binary for the donor image.
- `budget-baseline.json` is `e482773a…` with `active_job: null`.

## Render and preflight

The exact argv is in the JSON packet. It was rendered with
`exploratory_builds.plan.render` at main `47341aa` using
`ASSEMBLER_TOOL_IMAGE=sha256:ed0770ee…`, `TOOL_IMAGE_ID=ed0770ee…`,
`TOOL_BINARY_SHA256=d7d97a95…`, the adapter checkout and the source registry.
Only `--registry` and the adapter checkout are path-relocatable.

Read-only `setup.prepare` preflight with that argv:

- source registry (SKESA row `source-pinned`): **PASS**;
- live pilot registry `57091afd…` (SKESA row `pilot`): **REFUSED**
  (`ValueError: not an admissible bounded nonqualifying job`).

## Admission snapshot (read-only, 2026-12-14T17:08Z)

- `.global-worker.lock` (inode 6343237) non-blocking `LOCK_EX` probe:
  **BLOCKED**, errno 11.
- The lock is `FLOCK` advisory READ-held six times by live PX supervisor
  pid 2371771 (`python3 -m assembler_bench.px_execution --supervise --armed
  --parallel`); `WATCHDOG_ARMED=1` is in its environment.
- Watchdog pid 1477 also has `WATCHDOG_ARMED=1`. It supports only
  `pilot`/`copy_overlay`, so a build is unsupported while armed.
- Canonical `STOP` absent; `P1_BOUNDARY_CLAIM` absent; 70 non-canonical
  `STOP.<token>` entries; `budget-baseline.json` `active_job` is null.

The parent-owned arm-free window is the exact blocker.

## Registry policy

No registry entry is proposed. `exploratory_policy.checked()` accepts
`image-pinned`/`pilot` only with a source-bound image receipt whose
`image_sha256`, `adapter_commit` and `source_commit` match the row. No image
built from the committed recipe exists for `bb724833`. The live pilot receipt
attests the simple-COPY image `ed0770ee…` at adapter `2fb3cd5a…`; a pin-only
advance is refused with `no source-bound image proof: skesa`.

## Minimal physical canary (plan only for the image; measured host-side)

The host-side adapter runs used the exact frozen adapter module at
`bb724833`, with only the module-level `ASSEMBLER` path substituted (as
`/usr/local/bin` would be inside the image), and no reference or truth.

1. **Zero-contig case.** First 2,000 original Illumina R001 pair sets
   (`R1` `69cf30fc…`, `R2` `970b3263…`, interleaved `99c95ea1…`; preserved in
   the evidence bundle). Two adapter runs at `--cores 2` both returned rc 0
   and an empty FASTA `e3b0c442…` (0 contigs, 22,184 KiB child max RSS,
   about 0.5 s). The raw binary behaves identically with its default
   `min_contig` (all 25 graph contigs are shorter than the 200 bp output
   threshold); the same run with `--min_contig 1` writes 25 contigs /
   3,940 B, which confirms this is the length filter and not a failure.
2. **Vector-retry case.** Full PX-R154 sample `E102376-V3-1-V3LOOP_S7`
   (`R1` `d7b5c489…`, `R2` `d263567c…`). Two adapter runs both returned
   rc 0, one contig, 283 B, `ef38aac8…`, with the two recorded `RETRY`
   lines, 21,684 KiB child max RSS. This exercises the new bounded retry.

Resource policy from the registry: 4,000,000,000 B sampled RSS and 2,400 s
wall. The in-image canary remains gated on the parent admission receipt.

## Not done

No OCI build, container run in the dedicated store, registry/receipt/grant/
lease/STOP/claim/checkpoint write, or MiCall edit. No qualification or
promotion claim.

## Next

Parent V9ro-owned arm-free admission window only: stop the PX supervisor,
hold `.global-worker.lock` `LOCK_EX` for exactly one SKESA build, prove
`lease.require_clear`, no canonical `STOP`/`P1_BOUNDARY_CLAIM`, unset
`WATCHDOG_ARMED`, run the unchanged rendered argv, record the real image ID
and an `ivanka.exploratory.image.receipt.v1`, restart the pool. Registry
promotion stays separate after a genuine `completed_nonqualifying_cohort`
receipt. The issue stays OPEN.
