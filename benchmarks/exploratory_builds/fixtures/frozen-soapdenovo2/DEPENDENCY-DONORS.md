# SOAPdenovo2 dependency donor evidence (source-only, 2026-12-10)

This is the frozen comparison lineage
`bench/minimal-8458f9e5-soapdenovo2-readlen-20261124` at
`39cfa22fad92157680382d1ea124b70b2e8515b3`, two commits ahead of frozen MiCall
master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` through
`02aff63992d68ba4a9c98e6917ad27bb402a58f1`: the dedicated adapter, then the
full-length paired-read fix. No clinical source is changed and no image,
registry row or pilot is claimed here.

## Tool pin

- Upstream: `https://github.com/aquaskyline/SOAPdenovo2` @
  `7560c0b9d59e253cb0c819eca40d60f8636b4a11` (GPL-3.0, `LICENSE`).
- Adapter commit: `39cfa22fad92157680382d1ea124b70b2e8515b3`.
- Native assembler: `SOAPdenovo-63mer` SHA-256
  `87eed4aa2e2b0944584d57e054f0a0b139ecf5fc39b52f05266d321eda617811`.
- Source patch: `soapdenovo2-nopic.patch` (link-only `-no-pie`; serial make
  required because recursive `-j2` races) SHA-256
  `47a94054ebddcd05012c00015f8f2d805a79357d789f7c34d867769d3288a327`.

The native binary digest is attested in the live image receipts
`image-soapdenovo2-frozen-8458f9e5-02aff639.json` and
`image-soapdenovo2-readlen-39cfa22f.json`; the patch digest is attested in the
same receipts and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json`. Both are
source-archive facts, not reproducible from this git lineage alone.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
