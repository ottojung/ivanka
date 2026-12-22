# Source-only PX image engineering recipes

These files describe engineering recipes, not new cohort measurements or
authority to promote an image. Current image and case evidence is maintained
by the cohort registry and publisher.

The recipes fix or document the exact blockers found in guarded attempts:

- `soapdenovo2-nopic.patch`: the pinned `Makefile` links bundled non-PIC
  `libbam.a` with Debian's default PIE, producing `R_X86_64_32` relocation
  errors. The patch adds a link-only `LINK_FLAGS=-no-pie` to the top-level
  recipes so sub-directory C objects keep their original compilation and C
  linkage.
- `ray-rayplatform-c8d9fe2.json`: the pinned `ray` revision needs `RayPlatform`
  as a sibling source tree. The independent pin
  `c8d9fe2e1347be299f2e74dd8a0fc278b5a02e16` in `sebhtml/RayPlatform` supplies
  the missing headers. The build must also set `HAVE_LIBZ=y` (upstream's
  default is `n`): without zlib Ray opens a gzipped FASTQ, loads zero reads and
  panics. The recipe's gzip read probe is the verification, not mere linkage.
- `tadpole-minimal-jre.json`: a full Debian JRE in one layer over the 5.79 GB
  frozen parent breaches the 8 GiB cumulative cap. The plan uses a pinned
  minimal `jlink` runtime and a trimmed, hash-verified BBTools tree.
- `native-requirements.json`: exact adapter/source pins, license evidence and
  native build requirements for SOAPdenovo2, Unicycler, PenguiN and SAVAGE.

- [IDBA-UD kMax512 review and admission request](idba-ud-kmax512/README.md):
  upstream-prescribed `kMaxShortSequence` 128 -> 512 patch with independent
  build/behavioral evidence, the exact OCI-build admission packet and one
  minimal physical canary plan gated on the parent-owned admission window.

- [Minia frozen-8458f9e5 OCI build admission request](minia-frozen-8458f9e5/README.md):
  exact adapter/donor/recipe inputs for the committed hash-guarded
  `Containerfile.assembler-bench`, the rendered build argv with a read-only
  launcher preflight, the current arm-free-window blocker, and a minimal
  physical canary plan that pins Minia's thread count for a byte-checkable
  output. Without a core pin Minia's parallel run is not byte- or
  contig-stable, so compare the sorted contig lengths and canonical k-mer
  multiset instead.

- [SKESA frozen-8458f9e5 OCI build admission request](skesa-frozen-8458f9e5/README.md):
  exact adapter/donor/recipe inputs for the vector-retry pin `bb724833`, the
  rendered build argv with a read-only launcher preflight, the current
  arm-free-window blocker, and a minimal physical canary plan that records
  both the legitimate zero-contig result and the bounded vector-retry path.

- [Ray frozen-8458f9e5 OCI build admission request](ray-frozen-8458f9e5/README.md):
  exact adapter/sibling-source/donor inputs, the rendered build argv with a
  read-only launcher preflight, the current arm-free-window blocker, and a
  minimal physical canary plan that records two-rank nondeterminism instead
  of asserting a byte hash.

- [SOAPdenovo2 singleton-k-mer experiment](soapdenovo2-singleton-kmer/README.md): a
  source-only native parameter candidate motivated by retained failure-stage evidence.
- [SAVAGE streaming and paired-input orientation](savage-stream-orientation/README.md):
  a versioned candidate with exact source and native development evidence.
- [SAVAGE converter correctness](savage-converter-correctness/README.md):
  separately staged failure propagation and paired-group repairs.
- [SAVAGE streaming splitter](savage-stream-splitter/README.md):
  preserves deterministic patch output while reducing retained FASTQ memory.

Builds and pilots use the guarded `exploratory_runtime.cli`, existing
exclusive worker, CPU/RAM/wall limits, and reference-blind inputs.
[Intent 018](../../intents/018-no-free-space-admission.md) forbids any
available-space admission, stop or retry check. Independent scratch
maintenance and handling actual I/O failures remain.
