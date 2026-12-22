# PenguiN image-admission packet (2026-12-21)

Owner: `agent-1AhCUAlqt57Q9ZqYFvnCkE-plastic`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `0b7dad913542b10fff61027b6fc9b8071ce34a7b`
(2026-12-21T18:43Z); `AGENTS.md` sha256 `5ff01de0...`; Intent 021 sha256
`9205af50...`.

Status: **packet only.** No image was built, imported, tagged or run. No
registry, config, STOP, lease, token or benchmark arm is changed. All ten PX
assemblers remain NONQUALIFYING.

## 1. The verified PenguiN/plass binary

| field | verified value |
|---|---|
| tool | PenguiN (`penguin`, from plass) |
| source repo | `https://github.com/soedinglab/plass` |
| source commit | `ac83d8fa2fd315738afe675609a3dea05837cfea` (live `ls-remote HEAD` equal, 2026-12-21) |
| source tree | `d805ebf974ece17341ec83f23c3dcfebd5413d33` (fresh checkout) |
| license | **GPL-3.0**; `LICENCE.md` sha256 `589ed823e9a84c56feb95ac58e7cf384626b9cbf4fda2a907bc36e103de1bad2` (GPLv3 text, "Version 3, 29 June 2007") |
| attested native binary sha256 | `a175c7af8bed75b9add8229b30ee57380eaa4ffb67e351a8f5e91e43584bec0a` |
| ELF | x86-64 PIE, BuildID `b3efed9a697dd6d7658f380253c3518dce3f8e82`, not stripped |
| embedded source identity | the ASCII bytes `ac83d8fa2fd315738afe675609a3dea05837cfea` are present in the ELF (raw-byte check) |
| recorded self-report | `PenguiN Version: ac83d8fa2fd315738afe675609a3dea05837cfea` (preserved attestation; the recorded host runtime shim is gone, so no clean host invocation was repeated) |
| image-attested in | `benchmarks/assembler_bench/px_frozen_ten_attestation.json` (`penguin.native_sha256`) and `receipts/image-penguin-frozen-8458f9e5-8e7c55a3.json` (`native_binary_sha256`) |
| preserved copies re-hashed 2026-12-21 | **4/4 equal** `a175c7af...`: PX store overlay layer `52de85fb.../usr/local/bin/penguin`; two janise archive items under `.janise-bin/8eba2c56e58eafb7/item/` (`penguin-pinned/penguin`, `penguin-image/penguin`); one janise store copy under `.janise-bin/ce5aab58ea7164ff/...` |

Native rebuilds do **not** reproduce `a175c7af...`: the historical diagnostic
rebuild was `7d0cd215...` (board record), and two current native build trees
under `/workspace/8rHndJOWiSr4Ftq4pGHAH9-slower-lOL3-20261214/work/plass-build-{A,B}`
hash `61dc4a14c06c05194702b227601fad529f5f376bd8f346c5829a20e5950fd803`.
plass embeds its build path (`kerasify`), so a host-native hash cannot fill
`TOOL_BINARY_SHA256`. The reviewed two-pass in-image bootstrap is therefore
required: sentinel pass A, hash `/usr/local/bin/penguin` twice, then pass B
with the attested value; any mismatch means no canary and no registry change.

## 2. Current registry state (observed 2026-12-21)

Live pilot registry:
`/workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json`,
sha256 `b585f4487de4021157d3ac5482ae5ee22a29b26d5a533bf58e60eecad99ab3e4`.

| registry field (`penguin`) | value |
|---|---|
| status | `pilot` |
| image | `458ff3d095ecf7db1b3622b56dafb9eec0947f2c3e567fcc3da3ea69f7dba924` |
| source commit | `ac83d8fa2fd315738afe675609a3dea05837cfea` |
| adapter commit | `8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257` |
| image receipt | `5ab7651c768aa29da9346cd5fa51a89d5d14ff757fbdff23e16eefbf6e7af7c1` |
| paired pilot receipt | `37d24d30b5e96c9faa51ab7f9f29d8f1e29d4fa5eadc80690c158a7d8881a6bc` |

Live adapter heads (`git ls-remote`, 2026-12-21):
`bench/frozen-8458f9e5-penguin-20261123` = `8e7c55a3...` (the active registry
adapter) and `bench/assembler-penguin` = `051836e9...`. No
`bench/assembler-pehaplo` ref exists.

The active image receipt records: `source_license` GPL-3.0,
`native_binary_sha256` `a175c7af...`, `adapter_commands_sha256`
`85102451...`, `denovo_bridge_sha256` `4dd00768...`, frozen upstream master
`8458f9e5...`, frozen parent image `da795bbd...`, frozen-seven manifest
`9db6e1b5...`, tag `localhost/ivanka-exploratory-penguin:frozen-8458f9e5-8e7c55a3`.

The paired pilot receipt records a physical **success** (PX-R053) and a
synthetic **failure** (PX-H452): native PenguiN produced 1,355 contigs, then
the frozen referenceless stitcher tripped the 3.7e9 userspace sampled-RSS soft
guard (cgroup peak 4,000,051,200 B, exit 137), with no final MAX. That is a
genuine resource failure of the frozen stitcher, not a PenguiN assembler
defect, and it must not be retried as a cohort arm without a new grant.

The 2026-12-08 candidate image `8cb82a4dde7a...` (manifest `c668d233`,
adapter `051836e9`, parent common base `7794b77a`) is **inadmissible and no
longer present**: no overlay-images entry named `8cb82a4d` exists in any of the
14 podman stores found under `/workspace` and `/home/lubko` (2026-12-21). Its
PX-ADMIT token pair from 2026-12-07 was already spent; it must not be reissued.

## 3. Exact admission predicate

From `benchmarks/assembler_bench/px_candidate_admission.py` (sha256
`4ad2d2b86de79de92005008a4d33cd4f2c5523e0a9b2ef4e51bd5c59ba32fdcf` at
`0b7dad91`):

`candidate(active, staged, tool)` requires all of:

- staged row `status == "image-pinned"`;
- staged image differs from the active image;
- staged image receipt `parent_image_sha256 == active image_sha256`;
- staged image receipt `parent_image_receipt_sha256 == active image-evidence sha256`;
- `source_commit` unchanged from the active row;
- adapter branch commit unchanged from the active row.

`prepare(...)` additionally requires an exact owner STOP file, then verifies a
**physical and a synthetic** pilot against the candidate image and exact guarded
argv. It writes `replacement-registry.json` and
`receipts/pilot-penguin-<image16>-dual.json`; it never activates the registry.
Activation/promotion is a separate reviewed exclusive step.

## 4. Why no admission can be executed now

1. **No owner decision is recorded** for the five PenguiN items (section 6).
2. **Memory policy is infeasible under the deployed watchdog.** The exact-input
   Stage-0 measurement (544 contigs `088a26ed...`, reads `48aef198`/`5a7f0cd1`)
   completed in 2,685.2 s with sampled peak RSS 6,451,040,256 B and peak VSZ
   22,914,629,632 B. The derived profile is H = 8,063,800,320 B,
   W = 7,257,420,288 B, A = 27,497,555,559 B, T = 3,854 s. The deployed watchdog
   clamps wall to 2,400 s and RSS to 4,000,000,000 B, so the profile is
   torn down early regardless of the pilot. The 10 GB option (H = 10 GB,
   W = 9 GB) covers H by 126,902,728 B over the projected container need
   (9,873,097,272 B) but W is 873,097,272 B short; W would need
   H >= 10,970,108,080 B, above the 10 GB cap. The peak is path-dependent and
   no H <= 10 GB can be *proven* sufficient from host data.
3. **No reviewed build path for an admissible replacement.** The current plan
   row for `penguin` (`benchmarks/exploratory_builds/build_plans.json`, sha256
   `ffa4d575...`, source registry `9af4b9da...`) pins source `ac83d8fa`,
   adapter `8e7c55a3`, baseline `8458f9e5` and `Containerfile.assembler-bench`,
   with `build_ready: false`, `base_image_digest: null`,
   `tool_binary_sha256: null`, `tool_license: null`, and blockers: no
   build-attested native tool donor image id, no reproducible build of the
   committed frozen recipe, no final image digest attested for that recipe.
   It does not express the overlay build (`FROM` the active image `458ff3d0`)
   that the admission parent predicate requires.
4. **No STOP and no PX-ADMIT token.** The last PenguiN pair was spent in the
   2026-12-08 build; `authorizations/` has none.

## 5. Fresh grant requirements (exact)

1. Owner records the five PenguiN decisions in section 6 (memory, wall
  ceiling, RSS ceiling, A floor, pilot input).
2. A reviewed resource design adds the watchdog wall and RSS ceilings to the
   grant-bound change surface; otherwise no pilot above 2,400 s / 4 GB exists.
3. A reviewed build path builds a source-bound replacement whose parent is the
   active image `458ff3d0`, with adapter `8e7c55a3` and source `ac83d8fa`,
   and an image receipt whose `parent_image_receipt_sha256` is `5ab7651c`.
4. Parent/6OON owner issues named `PX-ADMIT` token(s) for the image build and
   the two canaries/pilots, plus an exact owner-bound exclusive STOP.
5. Boundary: write `P1_BOUNDARY_CLAIM` (`ivanka.prelaunch-build-drain.v1`),
   let claims/containers/leases drain naturally (no preemption of a running
   case), take `.global-worker.lock` exclusively.
6. Build with the two-pass `TOOL_BINARY_SHA256` bootstrap; record real image
   ID/digest/labels and the attested `penguin` hash.
7. Run one physical and one synthetic pilot through the normal guarded
   launcher on the exact new image, under the approved profile and with the
   retained input `088a26ed...` (never substitute `f5e26b51...`). The
   synthetic leg requires the approved stitcher memory profile.
8. Run `px_candidate_admission.prepare` to produce the dual pilot receipt and
   `replacement-registry.json`; then perform registry activation only under a
   separate reviewed exclusive STOP.
9. Publish every authentic measured case through the normal neutral cohort
   path.

## 6. Owner decision form

| decision | options (exact) |
|---|---|
| `penguin-stitcher-memory` | `approve-corrected` (H 8,063,800,320 / W 7,257,420,288 / A 27,497,555,559 / T 3,854 s, only with item 2) · `approve-10GB` (H 10,000,000,000 / W 9,000,000,000; W still needs H >= 10,970,108,080) · `reject` |
| `watchdog-wall-ceiling` | approve a named ceiling >= 3,854 s · `reject` |
| `watchdog-rss-ceiling` | approve >= 8,063,800,320 B (H) and >= 7,257,420,288 B (W) · approve >= 10 GB · `reject` |
| `stitcher-A-floor` | approve `27,497,555,559` B · keep the 16 GiB default (measured VSZ exceeds it) · other explicit value |
| `penguin-pilot-input` | `restore-088a26ed` (file retained in `docs/bench/pxc-penguin-exact-input-20261220/`) · `regenerate-with-retry-cap` (4/20 exact-hash hit rate) · `re-measure-after-assembly` (new identity, fresh Stage-0) · `defer` |

SAVAGE is not part of this packet; it remains P3-deferred in the ordinary
roster under the 2026-12-01 founder decision.
