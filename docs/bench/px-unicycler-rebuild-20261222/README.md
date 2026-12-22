# Unicycler donor and adapter rebuild - PX-B maintenance window 2026-12-22

Status: the donor and the final adapter image were rebuilt as **new
identities** in the granted exclusive window `px-b-maintenance-20261222T1530Z`
(grant `PX-B-ADMIT-20261222-01`, decision `PX-B-SYNTHETIC-CANARY-20261222`).
All PX arms remain nonqualifying. No registry row, pilot, canary, receipt
index or checkpoint was changed.

## Window

- Owner `pxb-maintenance`; executor agent `cMp7FCkDMYqqZMUxfiiKdb-danube`
  (SubQ Savant 1.4 Free); host marceline-dev.
- Root `STOP` `pxb-maintenance` armed 2026-12-22T16:36:40Z (16 bytes,
  sha256 `640e0084...`). Natural drain, no arm killed, stopped or edited.
- Boundary reached 2026-12-22T16:47:54Z holding `.global-worker.lock`
  `LOCK_EX`; boundary record
  `boundary-record.json` = `state/boundary-evidence-px-b-maintenance-20261222T1530Z.json`
  sha256 `46514cf4...`. `active_leases` empty, `P1_BOUNDARY_CLAIM` absent,
  `budget-baseline.json` `active_job` null.
- Packet `/workspace/U7gqfRsEin3TDkN4hIll89-preaching-PXB-20261222/evidence`
  (`SHA256SUMS` 18/18, packet sha256 `0c66b800...`); fresh check-only 25/25
  PASS at arm time on current main `00571839`.
- STOP retired at 2026-12-22T17:11:07Z through the terminal path (nonce
  `21b99098704507d6af8cb418a8bc254e`, audit `stop_terminal_retired`,
  outcome success).

## Source inputs (re-verified in the packet)

- SPAdes archive `9848b69a...` and Unicycler archive `62cb5824...` read
  from the Janise bin `/workspace/.janise-bin/38e62e6862c9a774/item`
  (read-only, not purged); an independent SPAdes copy also hashes
  `9848b69a...`.
- Frozen parent `da795bbd...` = `sha256:52e6bed1...`.
- Adapter `5ad7874f...` on `bench/minimal-8458f9e5-unicycler-20261123`;
  staged blobs `Containerfile.assembler-bench d3c59d9c...`,
  `benchmark_assembler.py 3848b444...`, `denovo.py 7294ebb5...`,
  `test_benchmark_assembler.py 0fb24ae4...`.
- Donor recipe `Containerfile.donor-spades-896694ce` `6f6c74af...`
  (unmodified).

## Built identities

Donor (two-pass, `podman build --pull=never` under the window lock):

| | |
| --- | --- |
| pass 1 | image `9566d4b7...`, manifest `sha256:fa0f9e61...` |
| pass 2 | image `4e919a9073f06476045c800a978b3dfcdceeab34ed9d0001b4a19f4d7b2e35ec`, manifest `sha256:7ec66971d71fedd923a6a9563aefaa8f92e08e4fcf7bbf6f6df4724cb85e374c`, tag `localhost/ivanka-exploratory-unicycler-donor:rebuild-20261222-896694ce` |
| acceptance | spades-core `c3cb44db...` OK, spades.py `66626872...`, cpp_functions.so `293f8406...` |

Final adapter image (through `assembler_bench.exploratory_runtime.cli
--mode build`):

| | |
| --- | --- |
| image | `27f4b951d862304352f1ac786b8f40b5ad8e077228ad98d7bdc98a076510eacb` |
| manifest | `sha256:0b7319edc1f1439b21c6cd9cd72b72954bdbf0009852a7bada26e30998c74c36` |
| tag | `localhost/ivanka-exploratory-unicycler:5ad7874fe193-spades896694ce` |
| in-image | spades.py `66626872...`, spades-core `c3cb44db...`, cpp_functions.so `293f8406...` at `/usr/local/lib/python3.11/dist-packages/unicycler/cpp_functions.so` |
| launcher | `run-unicycler-1797959363993225033.json`, argv sha256 `63e4c4ab...`, peak RSS 196,968,448 B |

The launcher's build finished exit 0 but a transient `podman unshare du`
failure left its lease `unicycler-1797959363993225033` active with a null CID.
It was reconciled with a real cleanup proof
(`build-lease-recovery.json`: no containers, no external build containers,
dedicated store 14,931,988,480 B) after proving the build process group gone.

## Not done (and why)

- Tadpole canary pair: the plan revision
  `work/pxb-tadpole-canary-reuse-plan-20261222-v2 @ d77c7d48` is pushed but
  not independently reviewed or merged, so it is not in this window.
- Unicycler canary pair: no revised canary plan carrying the new identities
  was reviewed before establishment, so it is not in this window.
- Registry migration, pilot and benchmark: parent-owned separate steps, not
  in this grant.
- Lineage promotion: `frozen_unicycler_lineage.json` is deliberately
  unchanged here. Its bytes are bound by the canary admission request
  (`digest_inputs.lineage_sha256`), so promoting the rebuilt identities must
  revise the lineage, the canary plan and that request together, then be
  reviewed - not edited piecemeal.
- VICUNA: outside this grant (founder Q1/Q2).

## Verification

- `image-unicycler-donor-4e919a9073f0.receipt.json`
  sha256 `f589fbb77762620c367d643ef007fbdcff45a5278cac57f256aa7a7f5b310c6a`
- `image-unicycler-final-27f4b951d862.receipt.json`
  sha256 `a30e950c263fe02d9aa82e57fdc649ac55891a637fccba258d59a55dfeda0067`
- `window-attestation.json`
  sha256 `ef5f9e5aaa619bfa2b23f61d95aba6648af85864c0f2e08b2999b2038afb202b`
