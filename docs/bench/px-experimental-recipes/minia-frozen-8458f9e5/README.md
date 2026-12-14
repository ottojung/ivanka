# Minia frozen-8458f9e5 OCI build admission request

Source-only PX-A packet for the Minia frozen adapter
(`bench/assembler-minia-frozen-8458f9e5`). It records the exact build inputs,
the rendered admission command, a read-only preflight, the current admission
blocker and one minimal physical canary plan. It is not a cohort
measurement and grants no authority to promote an image.

- Machine-readable request:
  [`oci-admission-request.json`](oci-admission-request.json), sha256
  `08ca884b3dcb0ed0564444b7ee09323068a4fb7146b98dfa2af9cf61cbbeed2b`.
- Tool source: `https://github.com/GATB/minia` @
  `7b7239c69ecc63534a20fc0d0c2de30f0f67e31c`, license **AGPL-3.0**
  (`LICENSE` at the pin).
- Adapter commit: `ff75f0f2dca4b8b26dd8520638e4981d02484fbe`, exactly one
  commit ahead of clinical master `8458f9e5`.
- Reviewed at Ivanka main `7ea97607751fa0e4cfc9bd5d3297dc1820968f65`
  (2026-12-14), host `marceline-dev`.
- All PX arms stay NONQUALIFYING. No OCI build, container run, registry
  promotion or global-worker-lock acquisition happened for this packet.

## Why an admission packet is needed

The live Minia pilot image is real and has a pilot receipt, but it was not
built from the committed hash-guarded recipe. Its build log
`run-minia-1795469757899017110.log` (sha256 `ccc9d9c9…`) is a 14-step
simple-COPY recipe:

```
STEP 1/14: FROM localhost/micall:minimal-8458f9e5-ivanka-20261117
STEP 8/14: COPY benchmark_assembler.py /opt/venv/lib/python3.12/site-packages/micall/core/benchmark_assembler.py
STEP 10/14: COPY minia /usr/local/bin/minia
```

The committed [`Containerfile.assembler-bench`](https://github.com/ottojung/MiCall/blob/ff75f0f2dca4b8b26dd8520638e4981d02484fbe/Containerfile.assembler-bench)
instead takes `ASSEMBLER_TOOL_IMAGE`, removes the old MiCall installation,
copies the current MiCall source and re-syncs the environment with `uv`.
`frozen_minia_lineage.json` records this exactly as
`exact_committed_recipe_match: false`. The adapter code in that image is
exact; the packaging recipe is not.

## Identity

| Item | Value |
|---|---|
| Adapter branch / commit | `bench/assembler-minia-frozen-8458f9e5` / `ff75f0f2…` |
| `benchmark_assembler.py` | `bb6c492f43d6e6a1ac182efdc3c255a98505eeac6273d9a7af6ca7b54ba7fee2` |
| `denovo.py` | `bc89e6f1e6241df7b328e973292961104065f9349c07b5665758f58f6501ef41` |
| `test_benchmark_assembler.py` | `d65048eb061650a10a79966c5945b41aa4dfb1aa331e02bbb787e195c53d39bb` |
| `Containerfile.assembler-bench` | `022e39303cbb45f98143fd198708daa6afda38cb690eb697f69d8a63772ba42c` |
| Native `minia` ELF | `7903bad733d0a57f4c74b74823810581b15b0031d37c8125d283b7829d7c4023` |
| Preserved ELF path | `/workspace/ivanka-exploratory-ten-20261121/native/minia-image/minia` |
| Donor provenance / build log | `91f4f725…` / `ffcbf027…` |
| Donor image (existing frozen image) | `d218919d19ac1e053e15905a222a1f05ae085d6f7e0e0e620817bd06913df08e` |
| Donor image receipt | `32058af051e079eb65c387090370fc223a94ead5b9c2fdc69f127a79479a56cf` |
| Frozen parent image | `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` |
| Target tag | `localhost/ivanka-exploratory-minia:ff75f0f2dca4` (absent) |

The donor is the existing frozen Minia image: it is the only local image that
carries `/usr/local/bin/minia` at `7903bad7…`. A read-only
`podman image exists sha256:d218919d…` returned true, exactly as the IDBA-UD
packet uses the existing `36ae5c23…` frozen image. This is not a
"build-attested donor image": `frozen_minia_lineage.json` records
`donor_image_id: null`. The donor's native binary is attested by the image
receipt and by the frozen-ten verifier; its packaging recipe is the
simple-COPY one above.

## Re-derived facts (not board claims)

- `git ls-remote` at 2026-12-14: the adapter branch head is `ff75f0f2…`;
  `master` is `8458f9e5…`.
- My own MiCall clone at `ff75f0f2…`: the three adapter file hashes above are
  reproduced from the Git objects, and `ff75f0f2`'s parent is `8458f9e5`.
- `sha256sum` of the preserved Minia ELF equals `7903bad7…`; the frozen-ten
  verifier (`verify_px_frozen_ten_attestation.py`, workspace `/workspace`,
  MiCall checkout at the pin) reports **30/30 checks passed**, including
  Minia's native ELF and its two adapter modules.
- `budget-baseline.json` is `e482773a…` with `active_job: null`.

## Render and preflight

The exact argv is in the JSON packet. It was rendered with
`exploratory_builds.plan.render` at main `f564e77c` using
`ASSEMBLER_TOOL_IMAGE=sha256:d218919d…`, `TOOL_IMAGE_ID=d218919d…`,
`TOOL_BINARY_SHA256=7903bad7…`, the adapter checkout and the source registry.
Only `--registry` and the adapter checkout are path-relocatable.

Read-only `setup.prepare` preflight with that argv:

- source registry (Minia row `source-pinned`): **PASS**;
- live pilot registry `57091afd…` (Minia row `pilot`): **REFUSED**
  (`not an admissible bounded nonqualifying job`).

Admission snapshot 2026-12-14T08:31Z: `.global-worker.lock` non-blocking
`LOCK_EX` probe **BLOCKED** (errno 11) by shared `FLOCK` reads of the live
armed parallel supervisor pid 929212 (`--supervise --armed --parallel`,
started 07:35:38Z); three active leases (`penguin-…`, `savage-denovo-…`,
`skesa-…`); canonical `STOP` and `P1_BOUNDARY_CLAIM` absent; non-canonical
`STOP.<token>` sentinels present; `WATCHDOG_ARMED=1` (pid 1477) and the
watchdog supports only `pilot`/`copy_overlay`, so a build is unsupported
while armed. The parent-owned arm-free window is the exact blocker.

## Registry policy

No registry entry is proposed. `exploratory_policy.checked()` accepts
`image-pinned`/`pilot` only with a source-bound image receipt whose
`image_sha256`, `adapter_commit` and `source_commit` match the row. No image
built from the committed recipe exists. The live pilot receipt attests the
simple-COPY image `d218919d…`; copying it into the source registry would
encode a false claim that the committed recipe had produced it.

## Minimal physical canary (plan only; gated on parent admission)

Input: first 2,000 original Illumina R001 pair sets, no reference and no
truth. `R1.fastq` `69cf30fc…`, `R2.fastq` `970b3263…`, interleaved
`both_mates.fastq` `99c95ea1…`. The R1/R2 hashes equal the subset recorded in
the merged IDBA-UD packet, independently re-derived here.

Measured host-side with the preserved donor ELF:

| Run | Result |
|---|---|
| `-nb-cores 1` (4 runs) | `ce0a1845…`, 16 contigs, 2,653 B; 0.53 s, 75,408 KiB max RSS |
| default thread count (2 runs) | `8c5ffd13…`, `55a0e146…` |
| affinity to one CPU, no flag | `1890a2c1…` |

Minia's output depends on usable thread count. The adapter does not pin
cores, so the canary asserts a byte hash only for the direct `-nb-cores 1`
tool check and asserts rc 0 plus 16 contigs for the unmodified adapter
end-to-end run. A byte-identity claim for the adapter would need a core pin
that the frozen adapter does not have.

Resource policy: 2,400 s wall / 4,000,000,000 B sampled RSS. This is not a
benchmark: no truth, no score, no qualification, no promotion.

## Validation

- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate`:
  PASS, 10 nonqualifying build plans.
- `plan.generate` regeneration is byte-identical to the committed
  `build_plans.json` (`ffa4d575…`).
- `PYTHONPATH=benchmarks pytest -q benchmarks/test_exploratory_builds.py`:
  26 passed, 188 subtests passed (including
  `test_minia_admission_request_binds_the_plan_and_donor`, which keeps the
  argv equal to `plan.render` and the donor identity equal to the existing
  frozen image without promoting it to an attested lineage).
- Frozen-ten attestation verifier: 30/30 checks passed.
- Adapter host-side end-to-end run (only `WorkDir` and the binary path
  shimmed): rc 0, 16 contigs.

No OCI build, container run in the dedicated store, benchmark arm,
registry/receipt/grant/STOP/lease/claim/checkpoint write, MiCall edit or
shared-checkout edit is made by this packet.
