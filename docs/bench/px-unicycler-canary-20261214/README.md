# Unicycler canary admission request

Status: **the rebuilt Unicycler donor and adapter images are attested and
present in the dedicated store; the two canaries have not run.** The final
adapter is `27f4b951…` / `sha256:0b7319ed…` and its donor is `4e919a90…` /
`sha256:7ec66971…`, rebuilt on 2026-12-22 in the granted PX-B maintenance
window `px-b-maintenance-20261222T1530Z` (see the
[rebuild record](../px-unicycler-rebuild-20261222/README.md) and its
attestation `ef5f9e5a…`). The historical adapter `865b3924…` /
`sha256:1259ca8e…` and donor `12ae8f12…` / `sha256:871c90d2…` were lost from
the configured store and survive only as history (see the
[image loss note](../px-unicycler-image-loss-20261220.md)). No registry row,
pilot, canary receipt or checkpoint was written for the rebuilt identities;
the private pilot registry still names the older Unicycler pilot image, so no
pilot can be admitted for this one.

`frozen_unicycler_lineage.json` and `frozen_unicycler_canary_plan.json` bind
the rebuilt identities. The plan now opts into
`synthetic_case_selection: "canonical_reuse"`: every one of the 464 synthetic
cases already carries a Unicycler receipt, so the default `first_untouched`
contract cannot select a synthetic canary. The reuse policy selects the first
canonical synthetic case in source-identity order, records its prior receipt,
and never consults an outcome, score or truth. It is canary-only and changes
no pilot or migration semantics; the pilot path still requires
`first_untouched_synthetic`.

`oci-canary-admission-request.json` records:

- the exact derived canary argv template for one physical and one synthetic
  case, built from the frozen cohort with the ordinary PX launcher. The
  recorded cases are the 2026-12-14 observational derivation
  (`PX-R001` prior failed, `PX-H413`); `assembler_bench.px_canary`
  re-derives both from the live pool at admission time under the plan's
  declared policy, never by score, truth or contig content;
- the image identities independently re-derived from the OCI layer store
  (`spades-core` `c3cb44db…`, `spades.py` `66626872…`, Unicycler
  `cpp_functions.so` `293f8406…`; the donor's 35 layers are an exact prefix
  of the final image's 40);
- the admission snapshot at 2026-12-22T19:29:16Z: one non-blocking
  `LOCK_EX` probe of the global worker lock acquired and released
  immediately, no canonical STOP, no boundary claim, zero claims, no
  PX-B admit token live;
- the 2026-12-14 admission attempt and its exact failure,
  `BlockingIOError(11, 'Resource temporarily unavailable')` at
  `benchmarks/assembler_bench/exploratory_runtime/launch.py:28`, kept as
  explicit history with no side effects and not repeated for the rebuilt
  identity;
- digest inputs equal to the actual committed bytes: canary plan
  `60f67b54…`, lineage `e5e08d02…`, adapter `5ad7874f…`, donor
  `4e919a90…` / `sha256:7ec66971…`, final `27f4b951…` / `sha256:0b7319ed…`;
- the single next action that would unblock execution.

That action is parent-owned: V9roZ0y80gjXs7WrOCgNbH-moral must grant one
**new** bounded arm-free exclusive canary window (the one-shot
`PX-B-ADMIT-20261222-01` is consumed, and the established
`px-b-canary-20261222T1930Z` window under `PX-B-ADMIT-20261222-02` ran the
Tadpole pair only with Unicycler explicitly excluded), or dispatch these
exact canaries through the armed PX supervisor. The request is not an
admission and grants no promotion.

## Executable canary

`assembler_bench.px_canary` derives this packet from the committed plan and
the live pool instead of reconstructing it by hand:

```sh
PYTHONPATH=benchmarks python3 -m assembler_bench.px_canary check \
  --plan benchmarks/exploratory_builds/frozen_unicycler_canary_plan.json \
  --lineage benchmarks/exploratory_builds/frozen_unicycler_lineage.json \
  --storage-conf /workspace/ivanka-exploratory-ten-20261121/storage.conf \
  --root /workspace/ivanka-exploratory-ten-20261121 \
  --registry /workspace/ivanka-exploratory-ten-20261121/private-frozen-ten-pilot-registry-20gib-20261124.json
```

`check` is read-only: it binds the plan to the lineage, verifies the attested
image id and digest in the dedicated store, and prints the two cases under
the declared policy. `run` takes the same plan plus `--registry`,
`--baseline` and `--results` and delegates each case to
`exploratory_runtime.launch.operate`, which owns the exclusive worker lock
and every guard. Without an admitted window it refuses at the lock and
writes no canary receipt; with one it records the launcher state, raw argv
digest, case hashes and selection reason per cohort. A canary receipt is
execution evidence, not a `px_candidate_pilots` record: registry migration
still requires the pilot records and staging that mechanism verifies.

## Historical native smoke (2026-12-14)

On the lost final image `865b3924…`, under a shared `flock` on the live
`.global-worker.lock`, a no-network 4 GB container ran the fixed adapter
argv on the first 2000 paired reads of PX-R001 and exited 0 in 41 s with one
1,231 bp contig (`assembly.fasta` `fd9c30d0…`, byte-identical to the donor
smoke). It is a tool smoke on a different identity, not a canary, benchmark
arm or evidence about the rebuilt image.

Non-claims: no benchmark arm ran for these images, no pilot, handoff,
registry entry or canary receipt was written, the images are not benchmark
images, and all PX arms remain nonqualifying. Frozen MiCall source, images
and evidence are unchanged.
