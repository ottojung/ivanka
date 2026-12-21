# Unicycler: native adapter contract from the preserved attested component and a pinned-source build (2026-12-21)

Status: **native contract verification record; nonqualifying PX**. This record
executes the frozen Unicycler adapter against real tool binaries on the host. It
does not build an OCI image, start a container, run a benchmark arm, or change
any registry, receipt, grant, STOP, lease or MiCall file. It claims no score and
no qualification. Board issue: `OHrwMcIaEYpYiKgEcvVZra-bases`.

Read first at Ivanka `origin/main` (2026-12-21): `AGENTS.md`, the binding
2026-12-01 founder decision, [Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and Intents 011/016/018.

## 1. What this record answers, and what it does not

The Unicycler donor `12ae8f12…` and final `865b3924…` images are lost from the
configured store ([loss note](px-unicycler-image-loss-20261220.md)); a rebuild
or exact restore is window-blocked. One question can still be answered
without an image: **does the pinned Unicycler source explain the behavior of
the attested Unicycler component?** The attested `cpp_functions.so`
(`293f8406…`) survives as an orphan overlay layer, so it can be executed
read-only and compared with a build from the pinned archive on identical
inputs and identical SPAdes.

This is not an image recovery, not a pilot and not a canary. The attested
image identities remain absent; this record does not make them present.

## 2. Cells

| Cell | Unicycler component | SPAdes | Identity |
| --- | --- | --- | --- |
| preserved-native | `cpp_functions.so` `293f8406…` from the orphan overlay layer; equals the lineage donor and existing-image value | 3.15.5 install from the same layer: `spades-core` `26e25faf…` (the lineage `existing_image_evidence.native_binary_sha256`, **not** the lost donor `c3cb44db…`), `spades.py` `7962b7a3…` | Unicycler v0.5.1, SPAdes v3.15.5, NCBI BLAST 2.12.0+ |
| source-built | `cpp_functions.so` built from Unicycler `1429301e…` (archive `62cb5824…`) with GCC 11.4.0, zlib 1.3, glibc 2.39 headers and linux-libre 5.15.49 headers: `86789cbd…` | same preserved SPAdes install | Unicycler v0.5.1 |

Both cells run the committed adapter fixture verbatim
(`benchmarks/exploratory_builds/fixtures/frozen-unicycler/benchmark_assembler.py`,
`3848b444…`, from `ottojung/MiCall` `bench/minimal-8458f9e5-unicycler-20261123`
@ `5ad7874f…`). The adapter runs exactly
`unicycler -1 FIRST -2 SECOND -o WORK/unicycler -t 2` and passes no reference,
truth, target, panel or seed.

The source-built `.so` is deliberately **not** claimed equal to the attested
donor: it also differs from the 2026-12-11 audit build `ac32bb39…`. The
`cpp_functions.so` bytes are toolchain and link-input specific, exactly as the
[source/build audit](px-unicycler-source-build-adapter-audit-20261211.md)
already recorded for the donor. Behavior is compared below instead of bytes.

Because both cells share the same SPAdes install, a difference in this table
can only come from the Unicycler component. The preserved SPAdes is the
earlier attested Debian-layout install, not the lost donor's upstream build;
that limitation is stated rather than hidden. Every Python file in the
preserved Unicycler install is byte-identical to the pinned archive
(`diff -rq`: only `cpp_functions.so` and the archive's build-only
`gene_data/`, `include/`, `src/` differ), so the cells differ in exactly the
compiled component.

## 3. Matrix

Inputs are the original files, never reference or truth. `ok` means the adapter
returned a FASTA; `error` means it propagated a nonzero assembler exit.

| Community | Input (sha256) | Cell | Terminal result | `assembly.fasta` |
| --- | --- | --- | --- | --- |
| fixed-seed 40x synthetic, 2000 pairs, 10,000 bp genome | R1 `7971ef4e…`, R2 `e6152e2b…` | preserved-native | ok | 1 contig, 10,138 B, `421e2a51…` |
| same | same | source-built | ok | 1 contig, 10,138 B, `421e2a51…` (byte-identical) |
| smallest physical cohort sample `63924A-V3-2-V3LOOP_S74` (full pair, too few reads to scaffold) | R1 `296c1488…`, R2 `a98288f3…` | preserved-native | error, exit 1 (`none of the SPAdes graphs were suitable for scaffolding`) | absent |
| same | same | source-built | error, exit 1 (same message) | absent |
| empty mates | `e3b0c442…` / `e3b0c442…` | preserved-native | error, exit 1 (`IndexError` in median read length) | absent |
| 10 bp reads, 100 pairs | R1 `27cabc1e…`, R2 `119a4f75…` | preserved-native | error, exit 1 (SPAdes k=9 error) | absent |

The two adversarial rows exercise the real failure path rather than a mock:
the adapter propagates the assembler's nonzero exit and never writes an empty
FASTA. The zero-contig success path is covered by the committed adapter unit
test with a fake assembler; a real-binary zero-contig success was not obtained
in this environment and is not claimed. A full real cohort pair was also not
completed: the smallest physical sample is too small to scaffold (the row
above), and larger pairs run many SPAdes k-mer passes on the shared host. That
cell is left to a future native run rather than reported unfinished as a
result. The 10,000-pair subset inputs are recorded in the evidence
(`r001_10k` R1 `bfb3e059…`, R2 `b544cbad…`) for a successor.

## 4. Findings

- On the synthetic input the source-built Unicycler component reproduces the
  attested component's output byte for byte. The pinned source, not only the
  surviving binary, explains that measured result.
- On the real-cohort failure both cells fail closed with the same exit status
  and message; on every failing input no cell turns a failure into an empty
  FASTA.
- Every invocation is reference-blind by construction: only the two paired
  FASTQ files are passed.

## 5. Remaining, window-blocked

`frozen_unicycler_lineage.json` still names the lost identities
(`donor_image_id` `12ae8f12…`, `final_image_sha256` `1259ca8e…`). Either an
external pre-purge store backup restores them exactly, or one bounded
arm-free exclusive window rebuilds new identities and the lineage and canary
plan are revised through review. The canary itself also needs a separate
PX-B admission receipt. The rebuild-readiness record was merged as `11817674`
on 2026-12-20; the window is parent-owned
(`V9roZ0y80gjXs7WrOCgNbH-moral`). VICUNA is unchanged and still blocked by
founder questions Q1/Q2.

## 6. Validation

- Focused suite (a714dd45): 104 passed, 201 subtests passed
  (`test_exploratory_builds`, `test_px_canary`, `test_px_frozen_ten_attestation`,
  `test_container_image_identity`, `test_tadpole_donor_preflight`).
- `exploratory_builds.cli validate`: PASS, 10 nonqualifying build plans.
- `benchmarks/reference_isolation.py`: PASS.
- Evidence bundle with `SHA256SUMS`: `COMMANDS.txt`, `environment.txt`,
  per-run `result.json` and assembler logs.

## 7. Non-claims

No image, container, registry entry, receipt, canary, pilot or lineage field was
created or changed. Frozen MiCall source and images are untouched. All PX arms
remain NONQUALIFYING.
