# IDBA-UD invalid-insert scaffolding crash: diagnosis and bounded repair

Status: **repair source-validated; no OCI build, no live-registry change.**
Owner work for Antonina issue `Ko9Dluh1TsVNXWSNw5VuZp-ostermann`, on
`marceline-dev`. IDBA-UD is a nonqualifying PX assembler; nothing here is a
qualification or promotion claim.

## Symptom

On genuine benchmark input the native `idba_ud` prints

```
distance mean -nan sd -nan
invalid insert distance
```

and then dies with `SIGSEGV` (shell exit 139). The preserved PX logs show the
same trigger on many real samples (for example PX-R079, R080, R083, R092, R093,
R150); the current live image survives only because its native binary already
carries a scaffold repair.

## Root cause

`src/release/idba_ud.cpp`:

- `AddPairs()` calls `EstimateDistance()` and, when the result is invalid
  (`median < 0`, NaN, or `sd > 2*median`), returns early **before**
  `scaffold_graph.set_library_info(...)`.
- `Scaffold()` then loops over every read level and evaluates
  `scaffold_graph.sd(level)` (line 526) unconditionally. `sd_[level]` indexes an
  empty `std::vector<double>`, i.e. a null data pointer.

AddressSanitizer on the unmodified source confirms the exact site:

```
==ERROR: AddressSanitizer: SEGV on unknown address 0x000000000000
The signal is caused by a READ memory access.
    #0 ... in Scaffold(int, int) src/release/idba_ud.cpp:526
    #1 ... in main src/release/idba_ud.cpp:283
SUMMARY: AddressSanitizer: SEGV src/release/idba_ud.cpp:526 in Scaffold(int, int)
```

## Repair

`idba-ud-scaffold-invalid-insert.patch` changes only
`src/release/idba_ud.cpp`:

- `AddPairs` returns `bool`: `false` on the invalid distance, `true` after
  `set_library_info`.
- `Scaffold` records each level's validity, and for an invalid level prints
  `error: library level N has an invalid insert distance; skipping scaffolding
  for this level (fail closed, no scaffold produced)` and `continue`s before any
  stats read, edge build or filter.

It does not fabricate library statistics, does not modify the
`ScaffoldGraph` accessors, and does not convert an error into a success: the
level is reported and skipped, the contigs written earlier are preserved.
Apply on top of `a1bafe6b` plus the committed kMax512 patch:

```sh
patch -p1 < idba-kmax512.patch
patch -p1 < idba-ud-scaffold-invalid-insert.patch
```

## Genuine-input reproduction and A/B

Input: the preserved merged paired reads of real PX sample PX-R080,

```
/workspace/ivanka-exploratory-ten-20261121/outputs/idba-ud-PX-R080/scratch/assembly_57t6aik0/idba-reads.fa
sha256 6e4dd551e3b151074177c4c746a764e1e0a08299182d79e9123c5da7eff52997
```

Invocation (the frozen adapter's exact argv, `benchmark_assembler.py`):

```sh
OMP_NUM_THREADS=1 idba_ud -r idba-reads.fa -o OUT
```

| Binary | Source | Result |
| --- | --- | --- |
| `cf59219b...` (donor image `36ae5c23`) | `a1bafe6b` + kMax512 | **SIGSEGV, exit 139** |
| `271eee4c...` (independent rebuild) | `a1bafe6b` + kMax512 | reproduces the donor build exactly |
| `a52512b9...` (independent rebuild) | `a1bafe6b` + kMax512 + this patch | **exit 0**, fail-closed message, `contig.fa` written |

The repaired `contig.fa` (`d5fe86da...`) and `contig-100.fa` (`3c874303...`) are
byte-identical to the preserved live-image outputs in the same PX-R080 run
directory, so the from-source repair reproduces the deployed behavior exactly.

`verify_genuine_input.sh PRISTINE_BIN FIXED_BIN INPUT_FA WORKDIR [LIVE_CONTIG_FA]`
re-runs this A/B and optionally checks the live-output comparison.

## Regression tests

- `test_source_invariants.py IDBA_SOURCE_ROOT` (offline): `AddPairs` returns
  bool; `false`/`true` are placed correctly; `set_library_info` precedes
  `return true`; `vector<bool> valid_library` gates `sd(level)`; exactly one
  `AddPairs` call; no fabricated zero stats; the raw accessors stay unmodified.
- `regression_valid_library_stats.cpp` (bounded native harness): valid-library
  accessors return their exact registered values, the `BuildEdges` /
  `FilterEdges` / `ParseEdges` path still works, and multi-library stats do not
  overwrite each other. Build against the real header plus
  `scaffold_graph.cpp`, `math.cpp` and the sequence sources; no clinical data.

## Boundaries and what was not done

- No OCI image build, no container run in the dedicated store, no change to the
  live registry, receipts, STOP/lease/grant, frozen-seven, or MiCall.
- MiCall is frozen and read-only; the repair is in the external IDBA-UD source
  only, not in `micall/core/denovo.py`.
- The preserved shared checkout was not edited; builds and runs are in isolated
  copies under `/tmp/opencode`.
- The same early-return pattern also exists in `idba.cpp`, `idba_hybrid.cpp`
  and `tools/scaffold.cpp`; this bounded repair covers only `idba_ud`, the tool
  the benchmark adapter runs.

## Go/no-go

- **GO** to carry this patch into a new-identity IDBA-UD image rebuild once a
  coordinator-owned arm-free admission window exists (exclusive worker lock,
  no armed watchdog) and to rebenchmark PX-R080 plus the other invalid-insert
  samples.
- **NO-GO** for any registry promotion from this document alone: it needs a
  real image receipt and a completed nonqualifying cohort receipt.

## Provenance

- Upstream source: `loneknightpy/idba` `a1bafe6b012912cd9a76926ec75a98aee6213af6`.
- kMax512 patch: `docs/bench/px-experimental-recipes/idba-ud-kmax512/`.
- Live image `25787095...`, native binary `edf3d1fb...`, adapter
  `ea51b503...` (the pin stays the frozen comparison lineage).
- Build recipe and evidence for this increment are recorded in the
  accompanying `/tmp/opencode` bundle with `SHA256SUMS`.
