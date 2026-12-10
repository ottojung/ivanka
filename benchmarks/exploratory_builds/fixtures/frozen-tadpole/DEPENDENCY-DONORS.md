# Tadpole dependency donor evidence (source-only, 2026-12-10)

This is the frozen comparison lineage `bench/minimal-8458f9e5-tadpole-headers-20261124`
at `3fd7f695c378875fd7b3b80ca263601a66476c2f`, three commits ahead of frozen
MiCall master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` through
`baaaa082c1c1eb62b203baf80b14031facde4b40` and
`3bada6131be34aa4305940ebced6e7f97e68868f`. No clinical source is changed
and no image, registry row or pilot is claimed here.

## Tool pin

- Upstream: `https://github.com/bbushnell/BBTools` @
  `fb1a2727b7b4994ecae0ddc362d4ed8148307b20` (LBNL/Regents BSD-like
  3-clause; upstream README states free for unlimited use).
- Adapter commit: `3fd7f695c378875fd7b3b80ca263601a66476c2f`.
- BBTools source archive: `BBTools.tar.gz` SHA-256
  `7eaa09de4cdab334fb7ed8d11c0ebb802cd5cab660a30bd48da0b94572b8a6fe`.
- Assembly script member:
  `BBTools-fb1a2727b7b4994ecae0ddc362d4ed8148307b20/tadpole.sh` SHA-256
  `2653ea21505d735443b5456b51bc1bab05f75b872f560044f3e255b7299cbff1`.

The archive and script digests are attested in the live image receipt
`image-tadpole-frozen-8458f9e5-baaaa082.json` and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json`; they are not
reproduced by this source-only git lineage. Tadpole is a Java program, so the
donor is a source archive plus script, not an ELF binary.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
