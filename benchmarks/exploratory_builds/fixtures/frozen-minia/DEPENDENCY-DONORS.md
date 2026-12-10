# Minia dependency donor evidence (source-only, 2026-12-10)

This is the frozen comparison lineage `bench/assembler-minia-frozen-8458f9e5`
at `ff75f0f2dca4b8b26dd8520638e4981d02484fbe`, exactly one commit ahead of
frozen MiCall master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`: the dedicated
adapter only. No clinical source is changed and no image, registry row or pilot
is claimed here.

## Tool pin

- Upstream: `https://github.com/GATB/minia` @
  `7b7239c69ecc63534a20fc0d0c2de30f0f67e31c` (AGPL-3.0).
- Adapter commit: `ff75f0f2dca4b8b26dd8520638e4981d02484fbe`.
- Native assembler: `minia` SHA-256
  `7903bad733d0a57f4c74b74823810581b15b0031d37c8125d283b7829d7c4023`.
- Adapter source guards recomputed by the Containerfile:
  `benchmark_assembler.py` SHA-256
  `bb6c492f43d6e6a1ac182efdc3c255a98505eeac6273d9a7af6ca7b54ba7fee2` and
  `denovo.py` SHA-256
  `bc89e6f1e6241df7b328e973292961104065f9349c07b5665758f58f6501ef41`.

The native binary digest is attested in the live image receipt
`image-minia-frozen-8458f9e5-ff75f0f2.json` and in
`benchmarks/assembler_bench/px_frozen_ten_attestation.json`; the receipt also
binds the donor provenance `91f4f725bd0821f6babbb78dd3d5a6a25aa080dca8e0c26335dda92b87b7a35b`
and donor build log `ffcbf027a311a16ad2104de57e5ab1557e961ab074dd4ba3a345d53eac081829`.
All are source-archive facts, not reproducible from this git lineage alone.

## Donor image

- Donor image id: **not attested in source**. The immutable native-tool donor
  image used by the live pilot is recorded only in the private receipts; no
  image may be built from this lineage until that id and the final image digest
  are independently attested.
