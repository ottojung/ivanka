# Ray frozen-8458f9e5 OCI build admission request

Source-only PX-A packet for the Ray frozen adapter
(`bench/assembler-ray-frozen-8458f9e5`). It records the exact build inputs,
the rendered admission command, a read-only preflight, the current admission
blocker and one minimal physical canary plan. It is not a cohort
measurement and grants no authority to promote an image.

- Machine-readable request:
  [`oci-admission-request.json`](oci-admission-request.json), sha256
  `18d8accee1d66a8a64d99ea120736af5727295a2874749b8675a1d50de06ea14`.
- Tool source: `https://github.com/sebhtml/ray` @
  `621dfe8454dc96d49f405e413cb759d3f48790b2`, plus the sibling
  `https://github.com/sebhtml/RayPlatform` @
  `c8d9fe2e1347be299f2e74dd8a0fc278b5a02e16`. License **GPL-3.0** for the Ray
  application and LGPL-3.0 for RayPlatform (`LICENSE.txt` at the pin,
  sha256 `fc24be5a…`).
- Adapter commit: `9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88`, exactly one
  commit ahead of clinical master `8458f9e5`.
- Reviewed at Ivanka main `63d3982f548673481e0c0af141ea4f5276d7c151`
  (2026-12-14), host `marceline-dev`.
- All PX arms stay NONQUALIFYING. No OCI build, container run, registry
  promotion or global-worker-lock acquisition happened for this packet.

## Why an admission packet is needed

This packet supplies Ray's OCI-build admission request. Ray already has a
live nonqualifying pilot, but that pilot image was not built from the
committed hash-guarded recipe. The image receipt
`image-ray-frozen-8458f9e5-9e02a920.json` (sha256 `a4c139b5…`) and the
recorded build log `run-ray-1795546123734249374.log` (sha256
`3486d69f…`) show a 16-step simple recipe:

```
STEP 1/16: FROM localhost/micall:minimal-8458f9e5-ivanka-20261117
STEP 8/16: RUN apt-get update && apt-get install openmpi-bin libopenmpi3
STEP 10/16: COPY Ray /usr/local/bin/Ray
```

The committed
[`Containerfile.assembler-bench`](https://github.com/ottojung/MiCall/blob/9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88/Containerfile.assembler-bench)
instead takes `ASSEMBLER_TOOL_IMAGE`, removes the old MiCall installation,
copies the current MiCall source and re-syncs the environment with `uv`.
`frozen_ray_lineage.json` records this exactly as
`exact_committed_recipe_match: false` with `donor_image_id: null`.

## Identity

| Item | Value |
|---|---|
| Adapter branch / commit | `bench/assembler-ray-frozen-8458f9e5` / `9e02a920…` |
| `benchmark_assembler.py` | `482428df56171ce545dd18c1c03147bc8b67fe26f84d4c9689cdb07b70f62e7e` |
| `denovo.py` | `21fb9779eaf0b87b5d630339a6e9f655cc502238ad3722eec28d667b2833c6f5` |
| `test_benchmark_assembler.py` | `100dc6c737cc89d846a1c822d05c14b2b6b4e45e496ec61be134779d08628ae7` |
| `Containerfile.assembler-bench` | `0b659e0d725dbd022cdfc49539d2a0a4355c9aec9db2eaa34d7be4c9e76a0934` |
| Native `Ray` ELF | `3e93abc529fc9120cfbf97459049b8d0ac6794bc60918862cf61a85d1b5fbd86` |
| Preserved ELF path | `/workspace/ivanka-exploratory-ten-20261121/native/ray-image/Ray` (retired by storage GC); surviving copy `/workspace/.janise-bin/8eba2c56e58eafb7/item/ray-image/Ray`, same sha256 |
| Donor image (existing frozen image) | `ef26acf7212682124adde73329a4395aedf7e7a4d4a06e94a48307a59a353aad` |
| Donor image manifest digest | `sha256:369ff76387362a18c85f26a07b31723f583efd7a9997fba877b7054670824823` |
| Donor image receipt | `a4c139b5d462edd822e0346104b5cc53e6453882d41b819371f9514a19213574` |
| Existing pilot receipt | `1c8d41e529da25bb3ab6eb2ae50829f8884977a37e9bde5ca3ead8798ae1559a` |
| Frozen parent image | `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` |
| Target tag | `localhost/ivanka-exploratory-ray:9e02a9205fc3` (absent) |

The donor is the existing frozen Ray image. It is the only local image that
carries `/usr/local/bin/Ray` at `3e93abc5…` and an MPI runtime (OpenMPI
4.1.4) that the preserved ELF can load. The image receipt attests the pinned
Ray and RayPlatform source. This is not a "build-attested donor image":
`frozen_ray_lineage.json` records `donor_image_id: null`, because the image
was not produced by the committed MiCall recipe.

## Re-derived facts (not board claims)

- `git ls-remote` at 2026-12-14: `ray` HEAD/master is `621dfe84…`,
  `RayPlatform` HEAD/master is `c8d9fe2e…` (also tag `v2.0.1`), the adapter
  branch head is `9e02a920…` and `master` is `8458f9e5…`.
- My own MiCall clone at `9e02a920…`: the four adapter file hashes above are
  reproduced from the checkout, and `9e02a920…`'s parent is `8458f9e5…`.
- `sha256sum` of the preserved Ray ELF equals `3e93abc5…`; the frozen-ten
  verifier (`verify_px_frozen_ten_attestation.py`, workspace `/workspace`,
  MiCall checkout at the pin) reports **30/30 checks passed**, including
  Ray's native ELF and its two adapter modules.
- The donor image exists in the dedicated PX store
  (`podman --root /workspace/ivanka-exploratory-podman-20261121/store
  --runroot … image exists sha256:ef26acf7…` = true, read-only); the target
  tag does not exist.
- `budget-baseline.json` is `e482773a…` with `active_job: null`.

## Render and preflight

The exact argv is in the JSON packet. It was rendered with
`exploratory_builds.plan.render` at main `63d3982f` using
`ASSEMBLER_TOOL_IMAGE=sha256:ef26acf7…`, `TOOL_IMAGE_ID=ef26acf7…`,
`TOOL_BINARY_SHA256=3e93abc5…`, the adapter checkout and the source registry.
Only `--registry` and the adapter checkout are path-relocatable.

Read-only `setup.prepare` preflight with that argv:

- source registry (Ray row `source-pinned`): **PASS**;
- live pilot registry `57091afd…` (Ray row `pilot`): **REFUSED**
  (`not an admissible bounded nonqualifying job`).

Admission snapshot 2026-12-14T13:25Z: `.global-worker.lock` (inode 6343237)
is `FLOCK` advisory **READ**-held by the live armed parallel supervisor pid
2371771 (`--supervise --armed --parallel`); the pool is live with PX
containers Up (the exact set changes as arms finish: penguin, savage-denovo
and unicycler were observed); canonical `STOP` and `P1_BOUNDARY_CLAIM` are
absent; 70 non-canonical `STOP*` entries are unreconciled;
`WATCHDOG_ARMED=1` (pid 1477) and the watchdog supports only
`pilot`/`copy_overlay`, so a build is unsupported while armed;
`budget-baseline.json` has `active_job: null`. The parent-owned arm-free
window is the exact blocker.

## Registry policy

No registry entry is proposed. `exploratory_policy.checked()` accepts
`image-pinned`/`pilot` only with a source-bound image receipt whose
`image_sha256`, `adapter_commit` and `source_commit` match the row. No image
built from the committed recipe exists. The live pilot receipt is bound to
the existing image `ef26acf7…`, but that image was produced by the
simple-COPY/apt recipe above, and `frozen_ray_lineage.json` records
`exact_committed_recipe_match: false`. Copying it into the source registry
would encode a false claim that the committed recipe had produced it.

## Minimal physical canary (plan only; gated on parent admission)

Input: first 2,000 original Illumina R001 pair sets, no reference and no
truth. `R1.fastq` `69cf30fc…`, `R2.fastq` `970b3263…`, interleaved
`both_mates.fastq` `99c95ea1…` (independently re-derived from the original
gzipped files; the hashes equal the subset recorded in the merged Minia and
IDBA-UD packets).

The frozen adapter runs

```
mpiexec -n 2 Ray -k31 -p R1.fastq R2.fastq -o <outdir>
```

and requires `Contigs.fasta`. Two-rank Ray output is **not byte-stable**:
the 2026-12-11/12 board handoffs record 1-rank native==donor
byte-identical `39b9dcba…` (4120 contigs) but 2-rank donor contig counts
4122/4123 and 4123/4115 across repeats. The canary therefore asserts rc 0
and a non-empty FASTA, not a byte hash. The preserved donor ELF needs
`libmpi_cxx.so.40` and `libmpi.so.40` (plus `libstdc++.so.6`, `libm.so.6`,
`libgcc_s.so.1`, `libc.so.6`) and declares no `RPATH`/`RUNPATH`. The donor
layer supplies Debian `libopenmpi3`/`openmpi-bin` `4.1.4-3+b1`
(`libmpi_cxx.so.40.30.1` sha256 `222f8da9...`). The host Guix OpenMPI is
`5.0.10`: it has `libmpi.so.40` but no `libmpi_cxx` (the C++ bindings were
removed in OpenMPI 5), so the donor ELF cannot load on the bare host. The
exact fix is to run Ray under the donor layer's OpenMPI 4 runtime (`mpiexec`
plus its `LD_LIBRARY_PATH`), as the canary plan does inside the built image;
a host-native comparison requires the fresh OpenMPI-5 build instead. A
bare-host byte check is not claimed.

Resource policy: 2,400 s wall / 4,000,000,000 B sampled RSS. This is not a
benchmark: no truth, no score, no qualification, no promotion.

## Validation

- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate`:
  PASS, 10 nonqualifying build plans.
- `plan.generate` regeneration is byte-identical to the committed
  `build_plans.json` (`ffa4d575…`).
- `PYTHONPATH=benchmarks pytest -q benchmarks/test_exploratory_builds.py`:
  includes `test_ray_admission_request_binds_the_plan_and_donor`, which
  keeps the argv equal to `plan.render` and the donor identity equal to the
  existing frozen image without promoting it to an attested lineage.
- Frozen-ten attestation verifier: 30/30 checks passed.

No OCI build, container run in the dedicated store, benchmark arm,
registry/receipt/grant/STOP/lease/claim/checkpoint write, MiCall edit or
shared-checkout edit is made by this packet.
