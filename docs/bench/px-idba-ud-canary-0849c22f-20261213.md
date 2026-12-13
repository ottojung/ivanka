# IDBA-UD repair-pin canary (2026-12-13)

Status: **bounded local canary only; no image, pilot or registry promotion.**
This record proves that the reviewed IDBA-UD repair adapter, when it is the
adapter inside the image, runs the patched native tool instead of crashing.
It does not make the exploratory IDBA-UD candidate qualifying, publish an
image or advance the live registry. Board issue:
`Ko9Dluh1TsVNXWSNw5VuZp-ostermann`.

Read first at Ivanka `origin/main` `c89468b`: `AGENTS.md`, the binding
2026-12-01 founder decision preserved on the issue,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), Intents 011/016/018 and
[measurable PX version history](px-measured-version-history.md).

## 1. Re-derived identity (not board claims)

`git ls-remote` against `https://github.com/ottojung/MiCall.git` on
2026-12-13:

| Ref | Commit |
| --- | --- |
| `master` (clinical base, unchanged) | `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` |
| `bench/assembler-idba-ud-frozen-8458f9e5` (frozen comparison pin) | `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9` |
| `bench/assembler-idba-ud-failclosed-Ko9Dluh1TsVNXWSNw5VuZp-20261206` (repair pin) | `0849c22f82b18a27a8279040645068165dc34930` |
| `bench/assembler-idba-ud-conservative-fix-Ko9Dluh1TsVNXWSNw5VuZp-20261129` (merged bench tip) | `0929af1eeb297f30c9775d084dfc7e89abbd5598` |
| `refs/pull/25/head` | `0849c22f82b18a27a8279040645068165dc34930` |

`master` is an ancestor of the repair pin, and the frozen comparison pin is an
ancestor of it. `0929af1e` differs from `0849c22f` only by the bench CI
workflow (`git diff --stat`: `.github/workflows/build-and-test.yml`, 8 lines
removed on the fail-closed head), so the fail-closed head is the smallest
branch head carrying the repair. No MiCall ref was changed by this work.

## 2. Ivanka source record

Commit `ea52d357` on `audit/idba-ud-adapter-pin-20261213-Y4Y6` (a clean
cherry-pick of `09dcbe71` onto current main `c89468b`) advances the
nonqualifying exploratory IDBA-UD pin from `ea51b503` to `0849c22f` and
regenerates the committed plan, lineage record, staged fixtures, recipe audit,
branch-ref observation and `EXPECTED` test table together. It deliberately
leaves `px_frozen_ten_attestation.json` at `ea51b503`: that verifier requires
each pin's parent to be frozen master, and the repair is provenance there, not
a replacement.

The branch is **not merged**. The live registry is still bound to the
`ea51b503` image receipt, so a pin-only advance makes
`exploratory_policy.checked()` fail closed:

```
registry-live-copy.json PASS
registry-pin-0849c22f-copy.json ValueError no source-bound image proof: idba-ud
```

Merging it while PX is running the old image would stop IDBA-UD work without
a replacement receipt. The source record therefore waits for the image and
registry transition below.

## 3. Canary construction

The canary was built in a private `/tmp` podman store. The live PX store was
read only: its layer directories and image metadata were used to materialize
the 28 layers of the frozen parent image
`36ae5c23a20e86cf1f93ef9e85fe9fee8b89b38c405f133e800aecc86a094a94` (the
image already used by PX). That rootfs was imported as a local parent
(`d20bd7b0`, squashed layer `sha256:ad21ddee...`, tagged with the frozen
parent name), then the preserved overlay recipe
`c51acd04...` was built on it.

| Input | SHA-256 |
| --- | --- |
| Adapter at `0849c22f` | `e12f36c768891a251b6699067d85380044a2b56d02fd2d67126d4056bfa6ce63` |
| Adapter at the frozen pin `ea51b503` | `fb38bfded362ec773e9a09252216b16fb8ba63cf99060a9b79573b533eccd750` |
| `denovo.py` | `7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694` |
| Patched `idba_ud` (`edf3d1fb`) | `edf3d1fb071b8710ffc17d2e3cbc637fd3103912485d42ed95403e2df8b5f971` |
| `fq2fa` | `bdea4ad1d91848835b4e6b65f53803ba97467f5fb9a3c1c5ec8af4306294e7f2` |

The patched binary is the top layer of overlay image `25787095`; its receipt
records the conservative `5e5155c0`, fail-closed `e0db04d4` and kMax512
`52673198` patches. The canary image is
`6ba04fc0c1077127795d0610d14b5611b8db0a7bf5fb43bb404bf91526507388`
(`sha256:42b90be38dd6a8f8ca07143072016ab286aa9793064a7a09c14498615e9ba3e2`).
The exact parent layer chain, recipe digest and all input digests are in the
evidence bundle's `provenance.json`.

This is a canary recipe, not the canonical committed recipe
`413e3d63...`: the canonical recipe reinstalls all of MiCall with `uv sync`
and builds the BLAST database, which is a heavy build that needs a
coordinator grant. The canary recipe only replaces the adapter, `denovo.py`
and the two tool binaries over the same frozen parent, with hash guards.

## 4. Canary result

Input: the committed nonclinical invalid-insert fixture from MiCall
`0849c22f` (`tests/fixtures/idba_ud_invalid_insert`, manifest-verified,
`clinical_data=false`, `live_registry_mutation=false`). One run per image,
`--network=none`, no reference or truth input.

| Image | In-image adapter | Native `idba_ud` | Result |
| --- | --- | --- | --- |
| Repair canary `6ba04fc0` | `e12f36c7` | `edf3d1fb` (repair) | exit 0; all k-mer stages completed; final `error: library level 0 has an invalid insert distance; skipping scaffolding for this level (fail closed, no scaffold produced)`; `contig.fa` = `contig-100.fa`, 8181 bytes, `ba7dc9c0b2414eff9b47b9dd4c10542cae4c62fd454b9496301cc91716a0e562` |
| Frozen parent `d20bd7b0` | `fb38bfde` | `cf59219b` (baseline) | `CalledProcessError: ... idba_ud ... died with <Signals.SIGSEGV: 11>` at the same invalid-insert path; no `contig.fa` |

The negative control shows the fixture really reaches the crash path; the
repair canary shows the fixed adapter in the image consumes the patched tool
and fails closed with a diagnostic instead of crashing. It is one bounded
canary, not a benchmark arm, and no score is claimed.

## 5. Not proven, and the exact blocker

- The live registry
  `/workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json`
  is still `57091afd`, with IDBA-UD `status=pilot`, image `25787095` and
  adapter `ea51b503`. Registry consumption of the repair is **not** proven.
- No new attested image exists. The canonical recipe needs a real tool donor
  image id and a full build; the only store containing the frozen parent is
  the live PX store, which is running active IDBA-UD and other PX arms.
- Consuming the repair still needs an explicit founder exception to the
  MiCall freeze plus a coordinator grant, capacity, PX STOP ownership and a
  worker lock. None is held here.

Next lawful action, in order: founder exception and coordinator grant; then a
canonical build from `0849c22f` with an attested donor, a new immutable image
receipt, paired R004/PX-H037 pilots, a measured-version transition and the
registry/`raw_csv_contract` update; only then merge the pin record. If the
founder declines the exception, the pin stays frozen, this canary remains
provenance only, and the issue stays open.
