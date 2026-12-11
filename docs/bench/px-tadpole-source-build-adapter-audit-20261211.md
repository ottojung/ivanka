# Tadpole (BBTools): pinned-source build, adapter and per-tool recipe audit

Status: **source/build audit delivered; no image or pilot**. No container,
image, registry, lease or receipt was touched, and no benchmark arm was run.
This is PX backfill evidence for the nonqualifying assembler group; it claims
no score and no qualification. Context was read at `origin/main`
`8cc057693faf12159ed73149d8538090175d4b2d` (2026-12-11), including
`AGENTS.md` and [Intent 021](../intents/021-alignment-ram-qualification.md).

## 1. Source pin and license

- `https://github.com/bbushnell/BBTools` @
  `fb1a2727b7b4994ecae0ddc362d4ed8148307b20`, commit date
  `2026-11-20T13:08:25-08:00`, tree
  `0e9ccbeda482220fbeeb0dc62d2218e46ee9ce88`, 12,983 tracked files.
  The pin is **not** the current tip: on 2026-12-11 `git ls-remote` reported
  `HEAD` = `refs/heads/master` = `1e0bccd042aa861f53e1708f39917a27758d3057`.
  The pin was verified independently by cloning and checking out the exact
  commit and by fetching the GitHub archive for that commit.
- The GitHub archive
  `BBTools-fb1a2727b7b4994ecae0ddc362d4ed8148307b20.tar.gz`
  (132,214,896 bytes) has SHA-256
  `7eaa09de4cdab334fb7ed8d11c0ebb802cd5cab660a30bd48da0b94572b8a6fe`
  and extracts byte-identically to the git checkout (`diff -r`, only `.git`
  differs). That archive hash equals
  `frozen_tadpole_lineage.json`'s `tool_archive_sha256`, so the lineage pin is
  independently reproduced.
- `tadpole.sh` SHA-256
  `2653ea21505d735443b5456b51bc1bab05f75b872f560044f3e255b7299cbff1`
  (equal to the lineage's `tool_script_sha256`).
- License: LBNL/Regents BSD-style 3-clause plus an "Enhancements" grant
  clause, `license.txt` SHA-256
  `11f4fc988122fdec706a717ea200d80eb6a6548cfa81f70751d7016575aa4926`.
  `README.md` says "BBTools is free for unlimited use"; no SPDX identifier is
  declared. Version per README: **40.06**.
- Runtime: pure Java (`README.md`: Java 8+, Java 25+ recommended). The
  executable is the JVM plus `current/` classes; there is no Tadpole ELF.

## 2. Clean build

Built from the pristine pin on marceline-dev with OpenJDK **21.0.2**
(`javac` 21.0.2) over the production source set `current/**/*.java`
(3,767 files):

- **0 errors, 9 warnings**, producing **7,400** `.class` files. Warnings are
  4 `sun.misc.Unsafe` proprietary-API notices, 4 `strictfp`-no-longer-required
  notices and 1 incubating `jdk.incubator.vector` notice.
- A second independent compile is **byte-identical**: the sorted
  `(path, sha256)` manifest hashes to
  `c0410243573ef5b77ebad7a6bfb488da6e20a532bc90ec75c545820033b7c58e`
  for both builds.
- Compiling *every* tracked `*.java` additionally pulls the `dev/fll52lab`
  copies and fails with exactly 6 `duplicate class: cardinality.*` errors.
  The runtime uses `current/`, so the production source set is authoritative.
- The 7,401 committed `.class` files are **stale** against source: 5 tracked
  classes are no longer produced and 4 new anonymous classes are produced.
  A source build, not the committed classes, is authoritative.
- Secondary native component: `jni/*.c` is unrelated to the Tadpole path.
  The repo ships `.c` but not the `javac -h` headers; after generating the
  four headers from the compiled classes, `make -f jni/makefile.linux CC=cc`
  succeeds and yields `libbbtoolsjni.so` SHA-256
  `31bd3d5c73ff3e390184973269c74e5b3a11d3aeccc84f433f67c7dee352f57f`
  (7 compiler warnings). Tadpole does not load it.
- Packaging requirement found by running, not assumed: a runnable install
  needs `current/` classes **plus** `resources/` (93 MiB) **plus**
  `networks/` (2.1 MiB) and the launcher scripts. Without `networks/`,
  Tadpole aborts with
  `IllegalArgumentException: Unreadable assembly network: ?tadpole_contig_rescue.bbnet`.

## 3. Adapter contract

`ottojung/MiCall`, branch `bench/minimal-8458f9e5-tadpole-headers-20261124` @
`3fd7f695c378875fd7b3b80ca263601a66476c2f`, parent
`3bada6131be34aa4305940ebced6e7f97e68868f`, grandparent
`baaaa082c1c1eb62b203baf80b14031facde4b40`, whose parent is exactly the
frozen clinical master `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`:

- `micall/core/benchmark_assembler.py`
  `906d9ccde8671a28593140ac65be38d88685458f54d9c78857ce58ccc30a34f3`
- `micall/tests/test_benchmark_assembler.py`
  `8570b5edecb6c429f77afef0ae0f96145f2727201bbc7b7c2a2c82e25b915644`
- `micall/core/denovo.py`
  `1dd29e4aea4b7c2c8cbbd0356452365f29c99bddbaf7f18b735d7924f6ae03e9`
- `Containerfile.assembler-bench` (from the commit tree)
  `2b2bacd918f482b204cdb563e7f1c6120974f71fc37e9da5008072558bdbbe8e`

All four equal `frozen_tadpole_lineage.json`'s staged/receipt hashes, and the
checked-in fixture under
`benchmarks/exploratory_builds/fixtures/frozen-tadpole/` hashes identically.

The adapter runs exactly
`tadpole.sh in=FIRST,SECOND out=WORK/tadpole-contigs.fa mode=contig k=62`,
passes no reference, truth, target, panel, HXB2 or seed (the test asserts
banned tokens and that `seeds` is ignored), and uses
`subprocess.run(check=True, cwd=work, env=None, stdout=log,
stderr=STDOUT)`. A nonzero exit propagates; exit 0 without the expected FASTA
raises `RuntimeError`; an empty FASTA is accepted as the legitimate
zero-contig result. `_sanitize_headers` rewrites every `>` line to
`>contig_N` while keeping sequence bytes, because BBTools emits comma
annotations MiCall's BLAST parser cannot consume. The pinned source rejects
the legacy `mode=assemble` with `AssertionError: Unknown mode assemble`.

## 4. Deterministic real-binary smoke

1,000 paired 100 bp reads (fixed seed `20261211`) from a 5,000 bp pseudo-random
genome at ~40x with 0.5 % uniform substitutions, plus low-coverage, 20 bp,
empty and gapped variants. This is a tool-behavior smoke, **not** a benchmark
truth or cohort case. The donor install is byte-identical to the pin, so the
comparison is the committed classes versus a fresh source build of the same
tree; both ran on the same OpenJDK 21 with `-Xmx2g`.

| Case | Flags | Exit | Contigs | `contigs.fa` SHA-256 |
|---|---|---|---|---|
| default | `mode=contig k=62` | 0 | 1 | `79aa1713…` (4,806 bp) |
| default, `t=1` | `mode=contig k=62 t=1` | 0 | 1 | `79aa1713…` |
| k31 | `mode=contig k=31` | 0 | 1 | `5574289f…` |
| k151 | `mode=contig k=151` | 0 | 0 | empty (`e3b0c442…`) |
| low coverage | `mode=contig k=62` | 0 | 0 | empty (`e3b0c442…`) |
| 20 bp reads | `mode=contig k=62` | 0 | 0 | empty (`e3b0c442…`) |
| empty reads | `mode=contig k=62` | 0 | 0 | empty (`e3b0c442…`) |
| legacy mode | `mode=assemble k=62` | 1 | absent | absent |

For **every** row, donor and source installs have identical exit codes,
identical `contigs.fa` bytes and identical normalized logs (install paths,
memory-detection values and throughput removed; all algorithmic messages,
counts, metrics and error strings kept). Donor repeats of `default` and `k31`
are bit-identical to the first run. `k > read length`, low coverage, short
reads and empty input all exercise the legitimate zero-contig success path
(exit 0, empty FASTA), which is exactly what the adapter's empty-FASTA
contract must accept; the legacy mode exercises a clean failure.

Header sanitization on the real default output: raw
`>contig_0,len=4806,cov=12.0,gc=0.496,class=long/medium/unanchored,min=2,max=23,hh=0.517,caga=0.498`
becomes `>contig_0`, sequence preserved 4,806 → 4,806 bp (sanitized SHA-256
`6b84d83a5fa7d99cc9bd7950ec85c678343b9477b0ff4aad2913bc94bcbf0e88`).

## 5. Per-tool recipe audit

- The committed fixture `Containerfile.assembler-bench`
  (`2b2bacd9…`) starts `FROM $ASSEMBLER_TOOL_IMAGE`, removes the old MiCall
  install, reinstalls MiCall from source and sets
  `MICALL_DENOVO_ASSEMBLER=tadpole`. It does not install or attest BBTools
  itself; it relies entirely on the donor image and labels
  `org.ottojung.micall.native-tool-image`.
- `frozen_tadpole_lineage.json` records `exact_committed_recipe_match:
  false`, with the reason that the actual build log builds from
  `localhost/micall:minimal-8458f9e5-ivanka-20261117` and copies the adapter
  rather than using the committed hash-guarded recipe. `donor_image_id` and
  `final_image_sha256` are both `null`. The adapter code is exact (hashes
  above); the packaging is not attested.
- The lineage field `native_binary_sha256` equals `tool_archive_sha256`
  (`7eaa09de…`). For this Java tool the "native binary" evidence is the source
  archive, not a compiled ELF; the field name is misleading and should not be
  read as a binary pin.
- `docs/bench/px-experimental-recipes/tadpole-minimal-jre.json` is
  `source-only-plan-not-built`. Its `root_cause` (a full Debian JRE layer
  copy-up breaches the historical 8 GiB PX cap) is a packaging diagnosis, and
  its `resource_contract.min_free_bytes = 34359738368` is superseded by
  [Intent 018](../intents/018-no-free-space-admission.md): it must not be used
  as an admission gate. Its plan to trim the BBTools tree must include
  `networks/`, as the smoke above shows.

## 6. Remaining work

Record the attested source-build identity and the final image digest in the
lineage, then build the minimal-JRE tool image (`current/` + `resources/` +
`networks/` + launcher scripts) and run the single physical and single
synthetic canary only after a global admission receipt exists. VICUNA is
untouched here; its license-contract branch
`work/pxb-vicuna-license-contract-20261211 @ ffc3c120` is handled separately.
