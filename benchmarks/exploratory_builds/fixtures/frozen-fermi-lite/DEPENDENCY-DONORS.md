# Fermi-lite dependency donor evidence (source-only, 2026-12-10)

This is the frozen comparison lineage
`bench/frozen-8458f9e5-fermi-lite-20261123` at
`7947c2a201cf942ca11e76faf0f3a23a900c0d5c`, exactly one commit ahead of frozen
MiCall master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`. No clinical source is
changed and no image, registry row or pilot is claimed here.

## Tool pin

- Upstream: `https://github.com/lh3/fermi-lite` @
  `85f159e5a2e15a4c4fb41cdfce91ba0c9b68d2e1` (MIT, `LICENSE.txt`).
- Adapter commit: `7947c2a201cf942ca11e76faf0f3a23a900c0d5c`.
- Native assembler: `fml-asm` SHA-256
  `3d3dfb9f3fb4471e1067a669482f113d8187acb68908f0657a88ff33343ee466`.

The native binary digest is attested in the live image receipt
`image-fermi-lite-frozen-8458f9e5-7947c2a2.json` and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json`. It is a
source-archive fact, not reproducible from this git lineage alone.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
