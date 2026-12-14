# SKESA dependency donor evidence (source-only, 2026-12-10)

This is the frozen comparison lineage
`bench/assembler-skesa-vector-retry-20261213` at
`bb724833fea0fd31706c3a9a9a34abc0549b7db6`, three commits ahead of frozen MiCall
master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553` through
`17a0efa0dcfbbbb0e8b3871d7ec7104aa87f92b0` and
`2fb3cd5af8769f834635b21187738cf90565c349`: the dedicated adapter, the
verified empty-assembly repair, then the bounded vector-detection retry. No
clinical source is changed and no image, registry row or pilot is claimed here.

## Tool pin

- Upstream: `https://github.com/ncbi/SKESA` @
  `34c872e7fd61c758d0d3917acd76507a43edfc64` (NCBI public domain / US
  Government Work; bundled third-party exceptions keep their own terms).
- Adapter commit: `bb724833fea0fd31706c3a9a9a34abc0549b7db6`.
- Native assembler: `skesa` SHA-256
  `d7d97a95add33476e3b84ad8dab48db7278c3833ef8a9df76b08d1bbd78fb85c`.
- Adapter source guards recomputed by the Containerfile:
  `benchmark_assembler.py` SHA-256
  `cd1c6780e5b40fc4d1e9a66194d349c980fdbeef8dad00d4711393eea7294195` and
  `denovo.py` SHA-256
  `c622f0371901de682b5ea6c2486e2ccedc7793421401ca186d5c9d4938a05230`.

The native binary digest is attested in the live image receipt
`image-skesa-frozen-8458f9e5-2fb3cd5a.json` and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json`; it is a
source-archive fact, not reproducible from this git lineage alone. The
attestation names the first frozen adapter `17a0efa0`; the pilot registry and
its superseding-pins note record `2fb3cd5a` (zero-contig) as the later repair
actually deployed. `bb724833` is a further bounded-retry repair with no image
or pilot attestation. The adapter guard digests are the exact Git blobs staged
beside this file.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
