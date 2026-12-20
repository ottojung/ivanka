# Unicycler attested images lost; rebuild readiness 2026-12-20

Status: recovery determination and rebuild readiness. No image, registry,
receipt or lineage was changed. All PX work stays nonqualifying.

## Loss

The two images attested by `frozen_unicycler_lineage.json` and bound by
`frozen_unicycler_canary_plan.json` are absent from the configured
exploratory store
(`CONTAINERS_STORAGE_CONF=/workspace/ivanka-exploratory-ten-20261121/storage.conf`,
graphroot `/workspace/ivanka-exploratory-podman-20261121/store`) as of
2026-12-20:

- donor `12ae8f120ff98bce3f9006b86da34886435a1f1ffa37ff9c00b1bb9337b8fbf4`,
  manifest `sha256:871c90d2df4fce89b3afb53d73331faa14f62139052198f783237d86283d48c5`;
- final `865b392466ab70814368c27bcc6ebec4db2b89497f80f833b3645b4df8529da3`,
  manifest `sha256:1259ca8e1c5e2dfbe1cf3145ab857ab43c0b49a63e9c06737f0ae4a3a97ed710`.

They were recorded present on 2026-12-14. Three layer blobs are gone from
every store, backup and snapshot enumerated on the host. The donor's 35 layers
are an exact prefix of the final image's 40, so the same three losses leave
32/35 donor and 37/40 final layer directories; the compressed digests of 13 of
the final 40 layers (donor: 8 of 35) are no longer recorded, so the final
manifest cannot be re-derived from its surviving layers. **Exact restoration
needs an external backup of the store from between 2026-12-13T22:46Z and the
purge.** Do not read the attested IDs as currently present.

## Rebuild inputs verified 2026-12-20

Against `origin/main e859b041` (the lineage and canary plan are unchanged:

`38c86a57…` and `0754eac1…`):

- SPAdes archive `9848b69a3a6bab4621eb82b71cac6ed96b111c4109c754e283596e9fa3184b1b`
  and Unicycler archive `62cb582468f18b3597e818990f4a6d15e58d3115300695eb92f776b5f549512e`
  are present in `dependency-evidence-cache-20261125/` and byte-identical to
  their lineage pins;
- donor parent `da795bbdbfbdd3c735c59d0ee008dae1781c68268b24298235e6b2cfe50a23ad`
  is present;
- MiCall adapter lineage `5ad7874fe193043fa378063efc123018bff546da` (parent
  exactly `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`) reproduces the four
  `staged_file_sha256` values: `Containerfile.assembler-bench` `d3c59d9c…`,
  `benchmark_assembler.py` `3848b444…` and `test_benchmark_assembler.py`
  `0fb24ae4…` at `5ad7874f`, and `DEPENDENCY-DONORS.md` `22e25210…` at its
  donor-evidence child `c16a2f1189ec2056e7c1fd027cd2dddb7cf5c278`; all four
  also match the committed fixture
  `benchmarks/exploratory_builds/fixtures/frozen-unicycler/`;
- the committed donor recipe `6f6c74af…` consumes exactly those two archives
  and that parent.

Acceptance values for a rebuild: `spades-core` `c3cb44db…`, `spades.py`
`66626872…`, `cpp_functions.so` `293f8406…`.

## Blocker: admission

A new-identity rebuild (exact IDs are not reproducible: the config embeds the
build timestamp and the layers embed build-time mtimes and unpinned apt
packages; the lineage records `core_hash_is_build_environment_specific`) needs
the one global exclusive worker lock. On 2026-12-20 it was continuously held
shared by live P1 runners and the armed PX supervisor: 0 of 1198
non-blocking exclusive probes over 60 s succeeded, while shared acquisition
succeeded. No canonical `STOP`, no `P1_BOUNDARY_CLAIM` and no
build/window/exclusive grant exists; the authorization files (56 at the
check) are ordinary PX retry/dispatch records.

The binding founder decision gives P1 the next worker boundary, so a PX
build must not seize a gap. The window is parent-owned
(`V9roZ0y80gjXs7WrOCgNbH-moral`).

Owner decision: either provide the external backup (exact restore), or grant
one bounded arm-free exclusive window for a new attested identity, after
which the lineage and canary plan need a reviewed revision with the new IDs
and the registry migration runs through `px_registry_migration`.
