# PX-A three-adapter integration re-verification (2026-12-21)

Status: **source verification record; nonqualifying PX**. This record
re-checks the three PX-A adapters outside the in-flight IDBA-UD image
transition (SKESA, Minia, Ray) against the frozen ten-adapter baseline. No
adapter source change was pending, so none was manufactured; the record
documents the verified integration and the exact admission state instead.
Board issue: `ufDFoYy9z1HfmToVwZNCyg-quickly`.

Read first at Ivanka `origin/main` `ff6ecc18` (2026-12-21): `AGENTS.md`, the
binding 2026-12-01 founder decision preserved on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016/018.

## 1. The three adapters are already integrated in main

Each adapter has its frozen lineage, build-plan row, plan-only OCI
admission packet and focused test merged in main:

| Adapter | Merged main commits |
| --- | --- |
| SKESA | `48be5f6c`, `f564e77c`, `5bbdd739` |
| Minia | `35f9918b`, `2af362ea` |
| Ray | `5a28724e`, `7934b00b` |

`git merge-base --is-ancestor` confirms every commit is in `ff6ecc18`. The
remaining unmerged `px-a/*` branches are admission/audit work, and
`audit/idba-*` belongs to IDBA-UD; no unmerged adapter-code branch exists
for these three.

## 2. Re-derived identities

`git ls-remote --heads https://github.com/ottojung/MiCall.git` on
2026-12-21, compared with main's build-plan pins and the frozen-ten
attestation. Frozen clinical master is
`8458f9e5d34c39a6694b1fb6a40e055d7ce89553`.

| Tool | Plan pin = live branch head | Branch | Attestation pin |
| --- | --- | --- | --- |
| SKESA | `bb724833fea0fd31706c3a9a9a34abc0549b7db6` | `bench/assembler-skesa-vector-retry-20261213` | `17a0efa0dcfbbbb0e8b3871d7ec7104aa87f92b0` |
| Minia | `ff75f0f2dca4b8b26dd8520638e4981d02484fbe` | `bench/assembler-minia-frozen-8458f9e5` | `ff75f0f2dca4b8b26dd8520638e4981d02484fbe` |
| Ray | `9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88` | `bench/assembler-ray-frozen-8458f9e5` | `9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88` |

Per-pin re-derivation from Git objects: each plan pin is a merge-free,
single-parent descendant of the frozen master (SKESA 3 commits, Minia 1,
Ray 1), every touched path is adapter-owned (`assembler-bench/`,
`Containerfile.assembler-bench`, `micall/core/benchmark_assembler.py`,
`micall/core/denovo.py`, `micall/tests/`), zero other `micall/` paths are
touched, the staged fixture digests reproduce from the pinned bytes, and
each attestation pin has exactly one parent, the frozen master.

## 3. Registry and image state (read-only)

Live registry `private-frozen-ten-pilot-registry-20gib-20261124.json` is
still `57091afdad30603a71997846bdc9f72eccf9866a8a4c935cd6985c94fbc4b639`;
all ten rows are `pilot`. No row was migrated.

| Tool | Live row adapter | Image (Id / digest) |
| --- | --- | --- |
| SKESA | `2fb3cd5a` (frozen comparison adapter) | `ed0770ee` / `sha256:d889dbb2` |
| Minia | `ff75f0f2` (= plan pin) | `d218919d` / `sha256:4ae76789` |
| Ray | `9e02a920` (= plan pin) | `ef26acf7` / `sha256:369ff763` |

SKESA is the one identity gap: main plans the vector-retry head
`bb724833`, while the registry row and the only pilot image are bound to
`2fb3cd5a`. A pin-only advance fails closed in `exploratory_policy.checked`
(`no source-bound image proof: skesa`), so consuming `bb724833` needs a new
admitted image built from the committed recipe.

## 4. Admission note

No PX-A build or pilot admission was available, so none was attempted:

- Root `STOP`, `P1_BOUNDARY_CLAIM` and any build window are absent;
  `budget-baseline.json` has `active_job: null`.
- `.global-worker.lock` (inode 6343237) was free in 26 of 30 one-second
  samples but taken in 4 by the armed PX supervisor (pid 3711102,
  `--supervise --armed --parallel`) and P1 runners. A momentary free probe
  is not a stable exclusive window.
- The watchdog (pid 4740) has `WATCHDOG_ARMED=1`; a build is unsupported
  while armed because the watchdog handles only `pilot`/`copy_overlay`.
- The lease journal showed 0 active leases and the dedicated store 0 running
  containers at the snapshot, but the armed supervisor can spawn at any
  moment and P1 arms have priority.
- The only live grant is the IDBA-UD measured image-version transition
  `px-transition-idba-c82de913-20261221T0930Z` (granted 09:31Z). Its window
  owner reported at 10:07Z that establishment failed on a packet lease-gate
  defect and continuous P1 arms. Image-store and registry writes are
  reserved to that transition, so none were made here.

IDBA-UD adapters, images, registry row and transition packet were not
touched. All PX arms remain NONQUALIFYING; no gate, threshold or scoring rule
changed.

## 5. Validation

- `python3 -m assembler_bench.verify_px_frozen_ten_attestation
  --workspace-root /workspace --micall-checkout <MiCall clone>`: ok=true,
  30/30, stdout sha256
  `47451a2232b8a8fa622645772218f48f59e2c0c790eb153d33db0c637aff01b3`.
- `python3 -m unittest test_exploratory_builds
  test_px_frozen_ten_attestation test_frozen_contract`: 48 tests OK.
- `python3 -m exploratory_builds.cli validate`: PASS, 10 nonqualifying
  build plans.

No OCI build, container run, benchmark arm, registry/receipt/grant/STOP/
lease/claim/checkpoint write, MiCall edit or shared-checkout edit is made by
this record.
