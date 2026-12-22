# PX plan/image pin authority after the rebase verification (2026-12-22)

Status: **authority record; nonqualifying PX**. No adapter, image, registry,
retry grant, lease or worker change is made by this record.
Board issue: `WsnZSSKuTZcpMSKoZwXnRj-passes`; parent
`V9roZ0y80gjXs7WrOCgNbH-moral`. Host: `marceline-dev`.

Read first at Ivanka `origin/main` `b15ec31a` (2026-12-22): `AGENTS.md`,
[Intent 021](../intents/021-alignment-ram-qualification.md) and
[frozen MiCall base](frozen-micall-base.md). Frozen MiCall master is
`8458f9e5d34c39a6694b1fb6a40e055d7ce89553`.

## 1. The three pin layers

The two reported gaps are not one kind of inconsistency. Three records pin
adapters, each for a different purpose:

| Layer | Artifact | What it is authoritative for |
| --- | --- | --- |
| Frozen attestation | `benchmarks/assembler_bench/px_frozen_ten_attestation.json` `bd4c0a14` | source pins derived directly from frozen master; each pin's parent must equal `8458f9e5` |
| Checked-in source plan | `benchmarks/assembler_bench/exploratory_candidates.json` `9af4b9da` -> `benchmarks/exploratory_builds/build_plans.json` `ffa4d575` | the source-only template for the next admitted build; no image or binary digest |
| Live pilot registry | `private-frozen-ten-pilot-registry-20gib-20261124.json` `b585f448` | which OCI image and genuine paired-FASTQ pilot actually exist; receipts are bound to the row adapter pin |

The frozen-seven manifest stays `9db6e1b5...`. The live registry passes
`exploratory_policy.checked` with all ten rows `pilot`.

## 2. SKESA: image `2fb3cd5a` vs plan `bb724833`

All three pins are single-parent descendants of frozen master:

| Layer | Pin | Parent | Ahead of frozen | `benchmark_assembler.py` |
| --- | --- | --- | --- | --- |
| Frozen attestation | `17a0efa0` | `8458f9e5` | 1 | `0f686597...` |
| Image + pilot | `2fb3cd5a` | `17a0efa0` | 2 | `3a6061f8...` |
| Checked-in plan | `bb724833` | `2fb3cd5a` | 3 | `cd1c6780...` |

`micall/core/denovo.py` is `c622f037...` at all three pins. The live registry
row is adapter `2fb3cd5a`, image
`ed0770eec1d6e7ca9318a447e4f7fbe1cd12b98ea38b50ec766893b8d388392e` (OCI
`sha256:d889dbb2267561aa34c77fb5edaa12ffbe9243111e953728471c90dad87cb7ab`,
tag `localhost/ivanka-exploratory-skesa:frozen-8458f9e5-zero-contig`). Its
image receipt is `752b2a6d...` and pilot receipt `9a650fa0...`.

**Determination.** The live registry is authoritative for the existing image
and pilot identity. The checked-in plan is authoritative for the next build
source: `bb724833` adds the bounded vector-detection retry, demonstrated on
real inputs `PX-R153`/`PX-R154` where `2fb3cd5a` raised
`CalledProcessError`. The frozen attestation stays at `17a0efa0` by design.
No correction is lawful now: a pin-only registry advance fails closed in
`exploratory_policy.checked` ("no source-bound image proof: skesa"); the only
lawful advance is a new admitted OCI image at `bb724833` plus coordinator
admission. Reverting the plan would discard the demonstrated repair. This is
the same conclusion recorded in
[the adapter-pin record](px-skesa-adapter-pin-vector-retry-20261214.md) and
[the SKESA source/contract record](px-a-skesa-source-build-native-contract-20261221.md);
nothing was re-integrated.

## 3. IDBA-UD: image `0929af1e` vs plan `ea51b503`

| Layer | Pin | Parents | Ahead of frozen | `benchmark_assembler.py` |
| --- | --- | --- | --- | --- |
| Frozen attestation | `ea51b503` | `8458f9e5` | 1 | `fb38bfde...` |
| Checked-in plan | `ea51b503` | `8458f9e5` | 1 | `fb38bfde...` |
| Image + pilot | `0929af1e` | `513203fb`, `0849c22f` (merge) | 10 | `e12f36c7...` |

`micall/core/denovo.py` is `7cfac4f3...` at all pins. The live registry row is
adapter `0929af1e`, image
`c82de9139b54114f410db771bbc787476d01c03032f67451228e1128a55c9dd5` (OCI
`sha256:f4031d9f83afa28fdec06ebfe68a9dff9c9b31e2f95c0fd7211862a3266de146`,
tag `localhost/ivanka-exploratory-idba-ud:0929af1eeb29`). Its image receipt is
`650c1638...` and pilot receipt `bb85dd04...`. The image at the plan pin is
also preserved: `25787095` / OCI `sha256:16290d97...`, tag
`ea51b503-kmax512-scaffold-fix-20261130`.

**Determination.** The frozen attestation and plan are authoritative for the
attested frozen lineage: `ea51b503` is a direct single-parent child of frozen
master. The live registry is authoritative for the current pilot: the
2026-12-21 identity migration replaced `25787095`/`ea51b503` with
`c82de913`/`0929af1e` after the fail-closed IDBA-UD tool preflight fix. No
correction is lawful now: `0929af1e` is a merge commit touching non-adapter
paths (`.github/workflows/build-and-test.yml`, `docs/`, `patches/`, `tests/`),
so adopting it in the frozen plan would violate the adapter-only lineage
contract and the attestation parent rule; reverting the live registry is
reserved to the in-flight IDBA transition grant. Both identities are kept.
The exact evidence, options, consequences and recommendation are recorded in
[the IDBA-UD identity decision packet](px-idba-ud-identity-decision-20261222.md).

## 4. Native attestation artifacts

The eleven attested native files (228 MiB, including the IDBA helper) were
copied outside scratch to
`/workspace/uiexpfKfjSNbEotIKqhU1w-hoofs-wszn-20261222/evidence/native-preservation/`
with a `MANIFEST.json` binding the attestation `bd4c0a14...` and a
`SHA256SUMS` that verifies 13/13. The official verifier reproduces
`ok=true` 30/30 with stdout SHA256
`47451a2232b8a8fa622645772218f48f59e2c0c790eb153d33db0c637aff01b3`.

That copy is now itself preserved in this repository on branch
`evidence/wsnz-plan-image-authority-20261222`, under
`benchmarks/assembler_bench/px_native_preservation_20261222/` (see its
`README.md` and `MANIFEST.json`). The package stores the exact bytes, splits
only the 132 MB `BBTools.tar.gz` into two byte-exact parts below GitHub's
per-file limit, binds the attestation and the official verifier stdout digest,
and ships `verify.py`, which reassembles the payload and reproduces the
verifier output. A repository-backed copy is durable against Janise binning
`/workspace`; the digest pins make any loss detectable either way.

## 5. Admission

At read time root `STOP` and `P1_BOUNDARY_CLAIM` were absent and
`budget-baseline.json` had `active_job: null`; the global worker lock was
momentarily free on 3/3 one-second probes. The watchdog is armed
(`WATCHDOG_ARMED=1`) and the PX cohort supervisor is running, so this is not a
stable exclusive window and no build is supported. No OCI build, container
run, registry/receipt/grant/STOP/lease/checkpoint write was made.

## 6. Validation

- Official frozen-ten verifier: 30/30, stdout SHA256 `47451a22...` (exact).
- `test_exploratory_builds test_px_frozen_ten_attestation test_frozen_contract`:
  51 tests OK.
- `exploratory_builds.cli validate`: PASS, 10 nonqualifying plans; byte-identical
  regeneration at `ffa4d575...`.
- Live registry `checked()`: PASS at `b585f448...`.
- Native preservation `sha256sum -c`: 13/13 OK.
- MiCall master and all five relevant pins (three SKESA, two IDBA-UD) equal the recorded branch heads.

All ten PX arms remain NONQUALIFYING; no gate, threshold, roster or scoring
rule changed.
