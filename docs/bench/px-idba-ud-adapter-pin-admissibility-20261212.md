# IDBA-UD adapter-pin admissibility (2026-12-12)

Status: **source-record decision only; nonqualifying PX**. This document
advances the Ivanka exploratory build-plan adapter pin from the frozen
comparison adapter to the smallest reviewed repair head that consumes the
IDBA-UD scaffolding fix. It does **not** promote the live registry, build or
pilot an image, or change MiCall, the frozen seven images, the common clinical
base, grants, receipts or the PX supervisor. Board issue:
`Ko9Dluh1TsVNXWSNw5VuZp-ostermann`.

Read first at Ivanka `origin/main` `b20054b` (2026-12-12): `AGENTS.md`, the
binding 2026-12-01 founder decision preserved on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016.

Refresh 2026-12-13 on `origin/main` `2cf3394`: the MiCall refs and staged
digests below were re-derived unchanged, the live registry is still
`57091afd`, and the plan was regenerated above main's Unicycler tag change;
the focused suite passes. The admissibility decision is unchanged.

## 1. Re-derived refs (not board claims)

`git ls-remote` against `https://github.com/ottojung/MiCall.git` on
2026-12-12:

| Ref | Commit |
| --- | --- |
| `master` (clinical base) | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| `bench/assembler-idba-ud-frozen-8458f9e5` (previous pin) | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` |
| `bench/assembler-idba-ud-failclosed-Ko9Dluh1TsVNXWSNw5VuZp-20261206` (new pin) | `0849c22f82b18a27a8279040645068165dc34930` |
| `bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129` (merged tip) | `0929af1eeb297f30c9775d084dfc7e89abbd5598` |
| `bench/assembler-idba-ud` (superseded donor lineage) | `f9d1a147184ef932a5f0cda4f0eac4a9045b3c5b` |

`refs/pull/25/head` is `0849c22f`. The anonymous GitHub API reports PR 25 as
`state=closed, draft=true, merged=true` at `2026-12-09T10:28:55Z`,
`merge_commit_sha=0929af1e`, base
`bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129`
at `be49ff8a`, head `0849c22f`, 5 commits, 14 files, +3766/-1016, zero
reviews. It was merged into its **bench base only, never master**.

Ancestry (`git merge-base`): `ea51b503` is an ancestor of both `0849c22f`
(7 commits) and `0929af1e` (9 commits); `merge-base(0929af1e, master)` is
`8458f9e5`. `0849c22f` and `0929af1e` are Otto-signed (`Good EDDSA`,
`08AF2726387BD4A4C87DF1821BEDDF96D7B1BA2B`).

## 2. What the repair changes

| File at the pin | `ea51b503` (previous) | `0849c22f` (new) |
| --- | --- | --- |
| `micall/core/benchmark_assembler.py` | `fb38bfde…` | `e12f36c7…` |
| `micall/core/denovo.py` | `7cfac4f3…` | `7cfac4f3…` (unchanged) |
| `Containerfile.assembler-bench` | `413e3d63…` | `413e3d63…` (unchanged) |

The adapter delta is `b2e24e7f` ("Fail closed with explicit IDBA-UD tool
preflight"), reached through the conservative native fix `e54c0994`
(vendored IDBA patch `5e5155c0…`, no MiCall core change) and the fail-closed
diagnostic patch `e0db04d4…`. The native crash repair is carried by the
vendored patches and the donor `idba_ud` binary, not by the adapter file
itself. `0849c22f` is the smallest branch head containing all of it:
`0929af1e` has byte-identical staged adapter/denovo/test/Containerfile content
but adds the bench CI-exemption commit `513203fb` and merge metadata.

## 3. Admissibility decision

**Admissible for the nonqualifying exploratory source record: `0849c22f`.**
Reasons, with the exact policy basis:

1. `adapter_branch_refs.json` records pins by `git ls-remote --heads; exact
   adapter commit equality`. `0849c22f` is exactly the failclosed branch head,
   and `ea51b503` remains recorded as the frozen comparison pin.
2. Intent 016 (2026-11-21 expansion note) makes the ten PX assemblers
   experimental and nonqualifying until separately built and admitted. The
   exploratory plan is a source-only template (`build_ready=false`,
   `qualifying=false`, `nonqualifying=true`, `reference_blind=true`), so this
   record cannot change any qualification.
3. [Measured PX image history](px-measured-version-history.md) explicitly
   allows a repair to change image identity through an explicit, reviewed
   version transition while preserving old receipts. Pinning the reviewed
   repair source is the prerequisite for that transition; it is not the
   transition.
4. `0929af1e` is rejected as the pin because it is not smaller: it adds the
   unrelated CI commit and merge metadata while the staged scientific files
   are identical. `ea51b503` is rejected because its adapter is still
   `fb38bfde`, so it does not consume the reviewed repair. `f9d1a147` is
   rejected because its lineage has a different common baseline
   (`eeca0381`) and is recorded as superseded.

**Not admissible, and deliberately unchanged:**

- `px_frozen_ten_attestation.json` keeps `ea51b503`: its verifier requires
  each adapter's parent to equal frozen master `8458f9e5`, so a repair pin
  would fail it. Repairs are provenance there, not replacements.
- The live registry
  `/workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json`
  (`sha256 57091afd`) keeps its IDBA-UD row `status=pilot`,
  `image_sha256=25787095…`, adapter `ea51b503`. Its image receipt is bound to
  `ea51b503`, so a pin-only advance fails closed:
  `ValueError: no source-bound image proof: idba-ud` (reproduced for both
  `0849c22f` and `0929af1e` on read-only copies; the unmodified copy passes).
- `raw_csv_contract.py`, receipts, the frozen seven images and the common
  clinical base are untouched.

## 4. Policy tension (recorded, not hidden)

`AGENTS.md` says MiCall is frozen and that a MiCall patch must never be
proposed as a benchmark fix; [the frozen base](frozen-micall-base.md) forbids
changing MiCall source or per-assembler adapters; Intent 011 forbids MiCall
source changes to repair a benchmark failure, including in the fork. This pin
consumes an already-merged MiCall adapter change, `e12f36c7`. The record is
therefore a **source-only proposal for the nonqualifying PX plan**, not an
authorization to deploy it. Consuming it in a live image, pilot or registry
row requires an explicit founder exception to the MiCall freeze plus a
coordinator grant, capacity, PX STOP ownership and a worker lock. No such
authority is held here.

## 5. Exact promotion surface (parent-owned)

1. New attested IDBA-UD image from `0849c22f` with a real donor image id,
   `Containerfile.assembler-bench`, adapter `e12f36c7`, denovo `7cfac4f3`,
   and the patched `idba_ud`.
2. New immutable image and paired R004/PX-H037 pilot receipts.
3. Live registry `adapter_branch_commits.idba-ud` advanced only together with
   that receipt (preserve the old `25787095` receipts), plus
   `raw_csv_contract.py` for the new image id, a measured-version transition
   and re-registered version.
4. Re-run the bounded pilots. Never rewrite historical receipts or the
   frozen seven.

If the founder declines the exception, the pin record stays as a documented
source proposal and the issue stays open; no image, pilot or registry action
is lawful.
