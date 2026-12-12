# IDBA-UD dependency donor evidence (source-only, 2026-12-12)

This record describes the exploratory build-plan adapter pin
`bench/assembler-idba-ud-failclosed-Ko9Dluh1TsVNXWSNw5VuZp-20261206`
at `0849c22f82b18a27a8279040645068165dc34930`, the smallest branch head
that carries the reviewed IDBA-UD scaffolding repair on top of the frozen
comparison lineage. It is a nonqualifying PX source record only: no clinical
source is changed by this pin record, and no image, registry row or pilot is
claimed here.

## Lineage

- Frozen comparison pin: `bench/assembler-idba-ud-frozen-8458f9e5` at
  `ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9`, one commit above frozen MiCall
  master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`.
- Conservative native scaffolding fix: `e54c0994` (vendored IDBA source
  patch `5e5155c0…`, no MiCall core change).
- Fail-closed diagnostic and explicit adapter preflight: `08a31094` …
  `0849c22f` (vendored patch `e0db04d4…`; `benchmark_assembler.py`
  `e12f36c7…` at `b2e24e7f`).
- Merged reviewed bench tip: `0929af1e` (PR 25, head `0849c22f`, merged into
  bench base `be49ff8a` only, never master). This pin is the smaller branch
  head with the same staged adapter content; the merged tip additionally
  contains the bench CI-exemption commit and its merge metadata.

## Tool pin

- Upstream: `https://github.com/loneknightpy/idba` @
  `a1bafe6b012912cd9a76926ec75a98aee6213af6` (GPL-2.0-or-later, per the
  pinned README).
- Adapter commit: `0849c22f82b18a27a8279040645068165dc34930`; immediate git
  parent `b2e24e7f04df9b0707e15b32c94768aecb21dcdd`.
- Adapter source guards recomputed by the Containerfile:
  `benchmark_assembler.py` SHA-256
  `e12f36c768891a251b6699067d85380044a2b56d02fd2d67126d4056bfa6ce63` (the
  frozen pin has `fb38bfde…`) and `denovo.py` SHA-256
  `7cfac4f3a4f4033aa39794a7ba479793ea4d75ef79e98f0ddf612509e60b1694`
  (unchanged).
- Native assembler: `idba_ud` SHA-256
  `cf59219b9b27631acb21679cf830d26d4861f7b67eba7c8c0370b6877885d725`;
  helper `fq2fa` SHA-256
  `bdea4ad1d91848835b4e6b65f53803ba97467f5fb9a3c1c5ec8af4306294e7f2`.
  These are the preserved frozen-pin receipts; they do not attest a donor
  binary for the advanced pin.
- Source patch: `kMaxShortSequence` 128 -> 512, SHA-256
  `f501a433b4a15611686d6a226758aa61928ba8fdddbef1b3ae1dfcc3edb56a10`
  (the pinned README prescribes it for >100 bp reads).

The native digests and the source patch are attested in the live image
receipts `image-idba-ud-kmax512-ea51b503-20261123.json` and
`image-idba-ud-overlay-25787095fa9584f6.json` and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json` (which keeps the
original frozen pin, not this repair pin). The first frozen image receipt
(`image-idba-ud-frozen-8458f9e5-ea51b503.json`, native `2d0ca6c8`) was
superseded by the kMax512 receipt (native `cf59219b`). The live pilot registry
points at the later overlay (image `25787095`, native `edf3d1fb`, additional
scaffold/diagnostic patches) whose adapter is still `ea51b503`; the overlay is
recorded as later provenance, not as a replacement for the frozen adapter pin.
All are source-archive facts, not reproducible from this git lineage alone.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
