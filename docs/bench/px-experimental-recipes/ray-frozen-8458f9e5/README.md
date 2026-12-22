# Ray frozen-8458f9e5 OCI build admission request (zlib-corrected)

Source-only PX-A packet for the Ray frozen adapter
(`bench/assembler-ray-frozen-8458f9e5`). It records the exact build inputs,
the required zlib-enabled donor reconstruction, the rendered argv template,
the current admission snapshot and one minimal physical canary plan. It is
not a cohort measurement and grants no authority to promote an image.

- Machine-readable request:
  [`oci-admission-request.json`](oci-admission-request.json), sha256
  `76fde9afc51ade9edaa18b3dcdde7bbe1eba13fea7d4330be1ea9b4262adeceb`.
- This packet supersedes the 2026-12-14 request, whose JSON was
  `18d8accee1d66a8a64d99ea120736af5727295a2874749b8675a1d50de06ea14`.
  The reason is a real contradiction, not a refresh: that packet named the
  existing frozen Ray donor and expected in-image Ray
  `3e93abc5…`, which cannot read gzipped FASTQ.
- Tool source: `https://github.com/sebhtml/ray` @
  `621dfe8454dc96d49f405e413cb759d3f48790b2`, plus the sibling
  `https://github.com/sebhtml/RayPlatform` @
  `c8d9fe2e1347be299f2e74dd8a0fc278b5a02e16`. License **GPL-3.0** for the Ray
  application and LGPL-3.0 for RayPlatform (`LICENSE.txt` at the pin,
  sha256 `fc24be5a…`).
- Adapter commit: `9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88`, exactly one
  commit ahead of clinical master `8458f9e5`.
- Reviewed at Ivanka main `cf24baf2d8043632914c1241f4fec29c4c842a0e`
  (2026-12-22), host `marceline-dev`.
- All PX arms stay NONQUALIFYING. No OCI build, container run, native
  compile, registry promotion or global-worker-lock acquisition happened for
  this packet.

## Why this revision is needed

The merged [source-build contract](../px-a-idba-minia-ray-source-build-native-contract-20261221.md)
(section 8.2) and the [Ray recipe](../px-experimental-recipes/ray-rayplatform-c8d9fe2.json)
require `make MPICXX=mpicxx HAVE_LIBZ=y` and a gzip read probe. Upstream's
Makefile defaults to `HAVE_LIBZ = n`: without zlib, Ray opens a gzipped FASTQ,
loads **zero** reads and then panics with no k-mers.

The preserved donor ELF `3e93abc5…` was built without zlib. Re-checked
read-only on this host: it contains no `libz.so` soname and no
`gzopen`/`gzread`/`inflate` strings, and it needs OpenMPI 4's
`libmpi_cxx.so.40`. The 2026-12-14 packet proposed building the adapter image
FROM the image that carries that ELF and asserting the same ELF in-image. That
would produce a tool image that cannot consume the cohort's gzipped FASTQ.
The historical ELF and its image remain preserved evidence; they are not
admissible as the gz-capable tool image.

## Identity

| Item | Value |
|---|---|
| Adapter branch / commit | `bench/assembler-ray-frozen-8458f9e5` / `9e02a920…` |
| `benchmark_assembler.py` | `482428df56171ce545dd18c1c03147bc8b67fe26f84d4c9689cdb07b70f62e7e` |
| `denovo.py` | `21fb9779eaf0b87b5d630339a6e9f655cc502238ad3722eec28d667b2833c6f5` |
| `Containerfile.assembler-bench` | `0b659e0d725dbd022cdfc49539d2a0a4355c9aec9db2eaa34d7be4c9e76a0934` |
| Ray source / sibling | `621dfe84…` / `c8d9fe2e…` |
| Historical no-zlib Ray ELF | `3e93abc529fc9120cfbf97459049b8d0ac6794bc60918862cf61a85d1b5fbd86` |
| Historical Ray donor image | `ef26acf7212682124adde73329a4395aedf7e7a4d4a06e94a48307a59a353aad` (`sha256:369ff763…`) |
| Historical image receipt | `a4c139b5d462edd822e0346104b5cc53e6453882d41b819371f9514a19213574` |
| Frozen parent image | `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad` (`sha256:52e6bed1…`) |
| Target tag | `localhost/ivanka-exploratory-ray:9e02a9205fc3` (absent; re-check before any build) |

The frozen parent manifest digest was independently re-hashed from the Janise
store snapshot on this host. The historical donor manifest digest is
`sha256:369ff763…`. The live dedicated store is currently binned by Janise;
the verified snapshot is `/workspace/.janise-bin/5af8ef2cfd840de5/item/store`
and contains both images. Establishment requires the restored store.

## What the request asks for

1. Build a Ray ELF from the pinned sources with `HAVE_LIBZ=y`, and verify it
   with a gzip read probe (nonzero sequence reads and a completed FASTA).
2. Reconstruct a donor image `FROM` the frozen parent, install the exact MPI
   runtime the ELF needs in the same guarded build job, copy the attested
   ELF, and verify its SHA-256 in-image. Record the real donor image ID and
   manifest digest; they are never predeclared.
3. Build the frozen adapter recipe `9e02a920` against that donor, with
   `TOOL_IMAGE_ID` and `TOOL_BINARY_SHA256` bound to the recorded values.
4. Record both receipts. No registry row is proposed.

The MPI ABI is part of the contract: the compile environment and the donor
runtime must agree, proven by `ldd` on the ELF and again inside the donor
image. A build that links a library the donor lacks fails closed.

## Render and preflight

The exact argv template is in the JSON packet, rendered with
`exploratory_builds.plan.render` using placeholder 64-hex tokens. The
placeholders are a format check only and are not identities. No read-only
`setup.prepare` preflight can pass before a donor exists: it needs the real
donor digest, image ID and ELF hash. The source registry itself remains
`source-pinned` for Ray.

## Registry policy

No registry entry is proposed. `exploratory_policy.checked()` accepts
`image-pinned`/`pilot` only with a source-bound image receipt whose
`image_sha256`, `adapter_commit` and `source_commit` match the row. No image
built from the committed recipe exists, and the live pilot image carries the
no-zlib ELF. Copying the live pilot receipt into the source registry would
encode a false claim that the committed recipe produced it.

## Minimal physical canary (plan only; gated on parent admission)

Input: first 2,000 original Illumina R001 pair sets, no reference and no
truth. `R1.fastq` `69cf30fc…`, `R2.fastq` `970b3263…`, interleaved
`both_mates.fastq` `99c95ea1…`.

The gzip probe writes the same subset as `.fastq.gz` and runs Ray on it. It
must log a nonzero sequence-read count and complete a FASTA; the plain and
gz runs are compared only at one rank, because two-rank Ray output is not
byte-stable. The adapter end-to-end run uses the plain pair and asserts a
non-empty `Contigs.fasta`. Resource policy: 2,400 s wall / 4,000,000,000 B
sampled RSS. This is not a benchmark: no truth, no score, no qualification,
no promotion.

## Admission snapshot (read-only, 2026-12-22T20:05Z)

Root `STOP` absent; `P1_BOUNDARY_CLAIM` absent;
`fail_closed_guard.pool_status.read` is `admission_ready=true` with
`blocking=[]`, 0 claims and 0 unclaimed active leases; `.global-worker.lock`
(inode 6343237) had no `/proc/locks` holder; watchdog pid 255663 is alive
(`ivanka.watchdog-alive.v1`); `budget-baseline.json` is `8e88d2e4…` with
`active_job: null`; the live pilot registry is `b585f448…`. The watchdog
supports only `pilot`/`copy_overlay`, so a build launcher must run with
`WATCHDOG_ARMED` unset and the independent watchdog stays alive.

A free probe is not a window. This packet takes no lock and creates no STOP.
The parent-owned arm-free exclusive window is the exact blocker, and no
PX-A grant for Ray exists.

## Validation

- `PYTHONPATH=benchmarks python -m unittest
  test_exploratory_builds.TestFrozenBuildLineages.test_ray_admission_request_requires_a_zlib_capable_donor
  test_exploratory_builds.TestFrozenBuildLineages.test_ray_admission_request_binds_the_plan_and_donor`:
  RED on the superseded packet (`AssertionError: '3e93abc5…' == '3e93abc5…'`),
  GREEN after this revision.
- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate`: PASS,
  10 nonqualifying build plans.
- `PYTHONPATH=benchmarks python -c "import px_experimental_recipes as m;
  [m.checked(f) for f in m.FILES]"`: the Ray recipe check requires
  `HAVE_LIBZ=y` and the gzip read probe.

No OCI build, container run, benchmark arm, registry/receipt/grant/STOP/lease/
claim/checkpoint write, MiCall edit or shared-checkout edit is made by this
packet.
