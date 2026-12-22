# Repository-backed PX native preservation (2026-12-22)

Status: **preservation record; nonqualifying PX**. This package stores the
native artifacts attested by the frozen-ten PX manifest so they survive loss of
the `/workspace` scratch tree. It makes no image, pilot or score claim.

- Board issue: `WsnZSSKuTZcpMSKoZwXnRj-passes`
- Parent: `V9roZ0y80gjXs7WrOCgNbH-moral`
- Frozen MiCall master: `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`
- Frozen-ten attestation: `benchmarks/assembler_bench/px_frozen_ten_attestation.json`
  SHA256 `bd4c0a14ca9d67ef73768b4823bcd4ff7fe2eb0a02188ffdd27fa5e6aab56d76`

## Layout

- `payload/` reproduces the workspace-relative paths the official verifier
  reads (`ivanka-exploratory-ten-20261121/...`) plus the attestation itself.
- `provenance/` keeps the prior preservation `MANIFEST.json`
  (`165e0d1c...`) and `SHA256SUMS` (13/13 OK) that this package supersedes.
- `MANIFEST.json` records every payload file's size and SHA256, the split-part
  digests, the source attestation binding and the official verifier binding.
- `SHA256SUMS` covers every committed file except itself and the two scripts.
- `verify.py` checks the sums, checks the manifest, reassembles split files
  and can rerun the official verifier.

`payload/ivanka-exploratory-ten-20261121/native/tadpole-image/BBTools.tar.gz`
is 132,214,896 bytes, above GitHub's 100 MB per-file limit, so it is stored as
two byte-exact parts (`part-000` 67,108,864 bytes, `part-001` 65,106,032
bytes). Concatenating the parts in order reproduces the original SHA256
`7eaa09de4cdab334fb7ed8d11c0ebb802cd5cab660a30bd48da0b94572b8a6fe`.
Every other file is stored directly.

## Verification

```sh
python3 verify.py
python3 verify.py --micall-checkout /path/to/MiCall.git
```

The second form stages the payload in a temporary directory and runs
`assembler_bench.verify_px_frozen_ten_attestation` against a MiCall git
repository that contains frozen master `8458f9e5`. The expected result is
`ok=true`, 30/30 checks, stdout SHA256
`47451a2232b8a8fa622645772218f48f59e2c0c790eb153d33db0c637aff01b3`.

On 2026-12-22 this package alone reproduced that exact verifier output against
a fresh bare `ottojung/MiCall` clone. The verifier checks ten native digests and,
for each of the ten adapters, that the pin's parent is frozen master and that
`micall/core/benchmark_assembler.py` and `micall/core/denovo.py` match the
attested digests.

## Boundaries

No OCI image, container, pilot, registry, receipt, grant, STOP sentinel, lease
or worker state was written. The frozen plan, attestation and live pilot
registry are unchanged. All ten PX arms remain NONQUALIFYING.
