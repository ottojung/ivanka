# Unicycler canary admission request

Status: **the adapter image is attested, but it is no longer present; the
two canaries have not run.** The Unicycler adapter image `865b3924…` /
`sha256:1259ca8e…` was built on 2026-12-13 from the upstream-SPAdes donor
`12ae8f12…` / `sha256:871c90d2…` and is recorded in
`frozen_unicycler_lineage.json`. The configured store no longer holds either
image (verified 2026-12-21, see the
[image loss note](../px-unicycler-image-loss-20261220.md)), so `px_canary
check` fails closed and a window must rebuild a new attested identity. The
canary plan in `frozen_unicycler_canary_plan.json` binds the historical
identity, but the image is not named by the private pilot registry, so no
pilot can be admitted for it.

`oci-canary-admission-request.json` records:

- the exact derived canary argv for one physical and one synthetic case,
  built from the frozen cohort with the ordinary PX launcher. Case selection
  follows the replacement contract, not manifest order: the physical case is
  the first canonical one with a verifiable failed receipt on the image being
  replaced, and the synthetic case is the first canonical one with no receipt
  or attempt record. Both are re-derived from the live pool at admission time
  by `assembler_bench.px_canary`; the recorded synthetic case is observational;
- the image identities independently re-derived from the OCI layer store
  (`spades-core` `c3cb44db…`, `spades.py` `66626872…`, Unicycler
  `cpp_functions.so` `293f8406…`; the donor's 35 layers are an exact prefix
  of the final image's 40);
- the current admission state: the live armed PX supervisor holds shared
  locks on the one global worker lock, there is no STOP or boundary claim,
  and no grant names a window;
- one real admission attempt and its exact failure,
  `BlockingIOError(11, 'Resource temporarily unavailable')` at
  `benchmarks/assembler_bench/exploratory_runtime/launch.py:28`, with no
  side effects;
- the single next action that would unblock execution.

That action is parent-owned: V9roZ0y80gjXs7WrOCgNbH-moral must provide one
bounded arm-free exclusive worker window (a canonical STOP drain plus a named
PX-B window grant), or dispatch these exact canaries through the armed PX
supervisor. Because the attested images are lost, the window must first
rebuild the donor and adapter as a new identity and revise this lineage and
canary plan; exact restoration needs an external store backup. The request is
not an admission and grants no promotion.

## Final-image native smoke (2026-12-14)

The attested final image was smoke-tested without admission: under a shared
`flock` on the live `.global-worker.lock` (the armed supervisor holds shared
locks; exclusive was BUSY and no STOP or boundary claim existed), a
no-network 4 GB container ran the fixed adapter argv on the first 2000 paired
reads of the physical canary case PX-R001 (`101802AMIDI-MidHCV_S94`, R1
`680e9daf…`, R2 `95717103…`):

```sh
unicycler -1 /reads/R1.fastq -2 /reads/R2.fastq -o /results/unicycler -t 2
```

It exited 0 in 41 s and produced one 1,231 bp contig; `assembly.fasta`
sha256 `fd9c30d05d5a27b96ea8e13e24dd1abe6aa14f133af45e157ee527c7cd538ff4`
is byte-identical to the donor smoke recorded in the donor README. Inside the
image, `unicycler --version` is v0.5.1, `spades.py --version` is v3.15.5,
`spades-core` is `c3cb44db…`, `spades.py` is `66626872…`, `cpp_functions.so`
is `293f8406…`, and the installed adapter
`/opt/venv/lib/python3.12/site-packages/micall/core/benchmark_assembler.py`
is `3848b444…` (the frozen pin). This is a tool smoke, not a canary or a
benchmark arm: no lease, receipt, registry or pool state was written.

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
image id and digest in the dedicated store, and prints the two cases under the
replacement contract (prior failed physical, first untouched synthetic).
`run` takes the same plan plus `--registry`, `--baseline` and `--results` and
delegates each case to `exploratory_runtime.launch.operate`, which owns the
exclusive worker lock and every guard. Without an admitted window it refuses
at the lock and writes no canary receipt; with one it records the launcher
state, raw argv digest, case hashes and selection reason per cohort. A
canary receipt is execution evidence, not a `px_candidate_pilots` record:
registry migration still requires the pilot records and staging that
mechanism verifies.

Non-claims: no benchmark arm ran for this image, no pilot, handoff, registry
entry or canary receipt was written, the image is not a benchmark image, and
all PX arms remain nonqualifying. Frozen MiCall source, images and evidence
are unchanged.
