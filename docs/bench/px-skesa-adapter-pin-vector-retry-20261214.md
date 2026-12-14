# SKESA adapter-pin admissibility: bounded vector-detection retry (2026-12-14)

Status: **source-record decision only; nonqualifying PX**. This document
advances the Ivanka exploratory build-plan adapter pin from the frozen
comparison adapter to the smallest branch head that carries the bounded
vector-detection retry. It does **not** promote the live registry, build or
pilot an image, or change MiCall, the frozen seven images, the common clinical
base, grants, receipts or the PX supervisor. Board issue:
`ufDFoYy9z1HfmToVwZNCyg-quickly`.

Read first at Ivanka `origin/main` `d9bd097e` (2026-12-14): `AGENTS.md`, the
binding 2026-12-01 founder decision preserved on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016.

## 1. Re-derived refs (not board claims)

`git ls-remote --heads` against `https://github.com/ottojung/MiCall.git` on
2026-12-14:

| Ref | Commit |
| --- | --- |
| `master` (clinical base) | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| `bench/assembler-skesa-zero-contig-20261123` (previous pin) | `2fb3cd5af8769f834635b21187738cf90565c349` |
| `bench/assembler-skesa-vector-retry-20261213` (new pin) | `bb724833fea0fd31706c3a9a9a34abc0549b7db6` |
| `bench/assembler-skesa-frozen-8458f9e5` (first frozen adapter) | `17a0efa0dcfbbbb0e8b3871d7ec7104aa87f92b0` |
| `bench/assembler-skesa` (superseded donor lineage) | `dcf57bf112d185fc0c9f2744da6ea79c1c22225b` |

Ancestry (`git merge-base`): `merge-base(bb724833, master)` is `8458f9e5`;
`bb724833` is exactly three commits ahead (`8458f9e5`, `17a0efa0`,
`2fb3cd5a`, `bb724833`) and its immediate parent is `2fb3cd5a`.
`bb724833` is Otto-signed (`verify-otto-commit` OK, co-author
`agent-AMbynKpPSobYb6z0ygkoLW-regularly`).

## 2. What the repair changes

| File at the pin | `2fb3cd5a` (previous) | `bb724833` (new) |
| --- | --- | --- |
| `micall/core/benchmark_assembler.py` | `3a6061f8…` | `cd1c6780…` |
| `micall/core/denovo.py` | `c622f037…` | `c622f037…` (unchanged) |
| `Containerfile.assembler-bench` | `701e0e8c…` | `701e0e8c…` (unchanged) |
| `micall/tests/test_skesa_vector_fallback.py` | absent | `81f927f5…` (added) |

The adapter retries exactly once with `--vector_percent 1.0` when the pinned
SKESA CLI exits 1 without a FASTA and its last log line is
`Reads are too short for selected minimal kmer length`, recording both
attempts in `assembler.log`. The verified zero-contig path is unchanged, and
every other failure stays fatal.

## 3. Real-input evidence

The live PX root has two SKESA receipts that failed exactly this way at the
previous pin (`outputs/skesa-PX-R153`, `outputs/skesa-PX-R154`; failure reason
`error`, adapter `2fb3cd5a`, image `ed0770ee`). Their recorded input hashes
match these original Illumina pairs byte for byte:

| Alias | Sample | R1 sha256 | R2 sha256 |
| --- | --- | --- | --- |
| `PX-R153` | `E102373-V3-3-V3LOOP_S87` | `4bdd4908…` | `95cbf15b…` |
| `PX-R154` | `E102376-V3-1-V3LOOP_S7` | `0f5d218c…` | `9b17e8a9…` |

Host-side, with the attested donor `skesa` (`d7d97a95…`, SKESA 2.5.1) and
the unmodified adapters:

| Pair | Adapter `2fb3cd5a` | Adapter `bb724833` | Raw SKESA `--vector_percent 1.0` |
| --- | --- | --- | --- |
| `PX-R153` | `CalledProcessError` | rc 0, empty FASTA `e3b0c442…` | rc 0, empty FASTA |
| `PX-R154` | `CalledProcessError` | rc 0, 1 contig, `ef38aac8…` | rc 0, `ef38aac8…` (byte-identical) |

The retry lines are present in both new-adapter logs. Empty output after the
retry is a legitimate zero-contig result, not a fabricated success: SKESA
reports `Contigs out: 0`.

## 4. Admissibility decision

**Admissible for the nonqualifying exploratory source record: `bb724833`.**
Reasons, with the exact policy basis:

1. `adapter_branch_refs.json` records pins by `git ls-remote --heads; exact
   adapter commit equality`. `bb724833` is exactly the vector-retry branch
   head, and `2fb3cd5a` remains recorded as the frozen comparison pin.
2. Intent 016 makes the ten PX assemblers experimental and nonqualifying
   until separately built and admitted. The exploratory plan is a source-only
   template (`build_ready=false`, `qualifying=false`, `nonqualifying=true`,
   `reference_blind=true`), so this record cannot change any qualification.
3. The frozen-ten attestation keeps `2fb3cd5a`: its verifier requires each
   pin's parent to be frozen master, and later repairs are provenance there,
   not replacements.
4. The live registry `skesa` row is pilot/image-bound to `ed0770ee` at
   adapter `2fb3cd5a`. A pin-only advance therefore fails closed in
   `exploratory_policy.checked()` with no source-bound image proof; consuming
   this pin needs a new admitted image receipt, coordinator admission and a
   worker lock.

## 5. Validation

- `PYTHONPATH=benchmarks python -m exploratory_builds.cli validate`:
  PASS, 10 nonqualifying build plans.
- `PYTHONPATH=benchmarks pytest -q benchmarks/test_exploratory_builds.py`:
  24 passed, 188 subtests passed.
- MiCall checkout at `bb724833`: `pytest -q
  micall/tests/test_benchmark_assembler.py
  micall/tests/test_skesa_vector_fallback.py`: 19 passed.

No OCI build, container run, benchmark arm, registry/receipt/grant/STOP/lease/
claim/checkpoint write, MiCall edit or shared-checkout edit is made by this
record.
