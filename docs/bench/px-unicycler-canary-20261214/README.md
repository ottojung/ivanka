# Unicycler canary admission request

Status: **the adapter image is attested; the two canaries have not run.**
The Unicycler adapter image `865b3924…` / `sha256:1259ca8e…` was built on
2026-12-13 from the upstream-SPAdes donor `12ae8f12…` / `sha256:871c90d2…`
and is recorded in `frozen_unicycler_lineage.json`. The canary plan in
`frozen_unicycler_canary_plan.json` binds that identity, but the image is not
named by the private pilot registry, so no pilot can be admitted for it.

`oci-canary-admission-request.json` records:

- the exact derived canary argv for one physical and one synthetic case,
  built from the frozen cohort with the ordinary PX launcher;
- the image identities independently re-derived from the OCI layer store
  (`spades-core` `c3cb44db…`, `spades.py` `66626872…`, Unicycler
  `cpp_functions.so` `293f8406…`; the donor's 34 layers are the exact suffix
  of the final image's 39);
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
supervisor. The request is not an admission and grants no promotion.

Non-claims: no benchmark arm ran for this image, no pilot, handoff, registry
entry or canary receipt was written, the image is not a benchmark image, and
all PX arms remain nonqualifying. Frozen MiCall source, images and evidence
are unchanged.
