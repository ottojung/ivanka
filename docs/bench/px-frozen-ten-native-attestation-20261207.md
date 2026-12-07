# PX frozen-ten native attestation (2026-12-07)

Status: **native attestation complete 10/10; no image or pilot claim**. The ten
frozen-`8458f9e5` PX adapters are already integrated: every adapter branch is
live on `ottojung/MiCall`, has direct parent
`8458f9e5d34c39a6694b1fb6a40e055d7ce89553`, and the registry
`benchmarks/assembler_bench/px_frozen_ten_attestation.json` (SHA256
`bd4c0a14ca9d67ef73768b4823bcd4ff7fe2eb0a02188ffdd27fa5e6aab56d76`) is on
`main`. This document records the completed native side of that attestation.

## Verification

Fail-closed verifier, run against the preserved shared-workspace artifacts
(read-only) and an isolated MiCall checkout:

```
python3 benchmarks/assembler_bench/verify_px_frozen_ten_attestation.py \
  --workspace-root /workspace \
  --micall-checkout <isolated MiCall checkout>
```

Result: `ok=true, passed=30, checked=30` (20 adapter module digests + 10
native artifact digests). The output SHA256
`47451a2232b8a8fa622645772218f48f59e2c0c790eb153d33db0c637aff01b3` is
byte-identical (`cmp`) to the three preserved 2026-11-25 verified reports
(`px-exacthead-review-7IMNviv`, `px-integration-9uhZJVs4TtdPE3Qjw4XFjc`,
`px-attest-cleanup-zuRzJJyn`), independently reproducing that native pass from
the preserved files.

| tool | native artifact under the shared workspace | SHA256 |
|---|---|---|
| skesa | `ivanka-exploratory-ten-20261121/skesa-context/skesa` | `d7d97a95add33476e3b84ad8dab48db7278c3833ef8a9df76b08d1bbd78fb85c` |
| idba-ud | `ivanka-exploratory-ten-20261121/idba-context/idba_ud` | `cf59219b9b27631acb21679cf830d26d4861f7b67eba7c8c0370b6877885d725` |
| minia | `ivanka-exploratory-ten-20261121/native/minia-image/minia` | `7903bad733d0a57f4c74b74823810581b15b0031d37c8125d283b7829d7c4023` |
| ray | `ivanka-exploratory-ten-20261121/native/ray-image/Ray` | `3e93abc529fc9120cfbf97459049b8d0ac6794bc60918862cf61a85d1b5fbd86` |
| unicycler | `ivanka-exploratory-ten-20261121/native/unicycler-pinned/cpp_functions.so` | `293f840641afaf17ef8b73858ecc7418553c453958bfece305f658223f2dc668` |
| tadpole | `ivanka-exploratory-ten-20261121/native/tadpole-image/BBTools.tar.gz` | `7eaa09de4cdab334fb7ed8d11c0ebb802cd5cab660a30bd48da0b94572b8a6fe` |
| soapdenovo2 | `ivanka-exploratory-ten-20261121/native/soapdenovo2-image/SOAPdenovo-63mer` | `87eed4aa2e2b0944584d57e054f0a0b139ecf5fc39b52f05266d321eda617811` |
| fermi-lite | `ivanka-exploratory-ten-20261121/fermi-context/fml-asm` | `3d3dfb9f3fb4471e1067a669482f113d8187acb68908f0657a88ff33343ee466` |
| penguin | `ivanka-exploratory-ten-20261121/native/penguin-image/penguin` | `a175c7af8bed75b9add8229b30ee57380eaa4ffb67e351a8f5e91e43584bec0a` |
| savage | `ivanka-exploratory-ten-20261121/native/savage-pinned/ViralQuasispecies` | `199d97b7330df213f0adf99aaebb8f74d59806dfe90379f15dea28f0aa0c6590` |

Additional independent checks: idba helper `fq2fa`
`bdea4ad1d91848835b4e6b65f53803ba97467f5fb9a3c1c5ec8af4306294e7f2`; tadpole
archive member `tadpole.sh`
`2653ea21505d735443b5456b51bc1bab05f75b872f560044f3e255b7299cbff1`; the
frozen-seven manifest `minimal-images.json`
`9db6e1b569b17aed8b7e96abea495b09374e609478834371e2943b16df36884f` equals the
registry binding; all ten receipts exist and reference their native digests.

Live tips: 9/10 equal the attested commits. SAVAGE's branch tip advanced to
`dca93b8037fccf3cb019158523019a873fc45deb` while the attested pin is
`0919ffa97f609b6f0b650ce834f0fc79822f18e5`; both adapter modules are
byte-identical, so the drift is documentation/lowspace-only, not an adapter
change.

No image build, pilot, benchmark or score is claimed. All ten PX arms remain
NONQUALIFYING. The frozen seven images and MiCall clinical base are untouched.
