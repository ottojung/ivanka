# VICUNA executable plan at the pin: what is verified, and the founder-only blocker (2026-12-15)

Status: **plan only - no build, run, image, canary or registry change**. The
machine-readable plan is [plan.json](plan.json); the prose decision record is
the 2026-12-11 [license and contract memo](../px-vicuna-license-contract-decision-20261211.md)
and the 2026-12-10 [source-infeasibility note](../px-source-infeasibility-vicuna-20261210.md).
This note does not rewrite either; it adds the checks that were still missing
before an executable plan could exist, and it repeats no authorization.

## 1. Re-verified source identity (read-only, 2026-12-15)

`git ls-remote` still returns `437843110f5e6b63087f57ded9b9c93654391451` for
both `HEAD` and `refs/heads/master` of `https://github.com/broadinstitute/mvicuna`.
The checkout has tree `6131689bccba514a5c11cbd0d02ac168abf5bd4c` and 30 files.
The GitHub archive tarball still hashes to
`83bc56848a000e0fbaa3e934205d9b888ecf8c32612a98b54159efd11e284933`, and
extracting it is byte-identical to the checkout (`diff -r` empty). The key file
hashes in plan.json match the memo exactly, including both committed prebuilt
binaries.

## 2. New result: no revision of this upstream has a contig writer

The 2026-12-10 note established that the pinned revision is a read-processing
pipeline whose only final outputs are FASTQ. The 2026-12-11 memo left open a
re-pin to another VICUNA revision as option D. That option can now be closed
for this upstream:

- All 12 commits reachable from every ref (master, initial-rework and the
  three pull refs) were searched, not only the pin. Across all of them there
  is exactly one FASTA-output token: the `std::ofstream& ofhfa` parameter in
  `mvicuna/src/Trim.h`. No revision contains a `.fa` or `.fasta` output
  literal, and no revision ever tracked a file named after a consensus or
  contig writer.
- The bioconda `mvicuna` recipe ships exactly this commit (version 1.0,
  build 11, same source sha256), so there is no alternative packaged
  distribution either.

A re-pin within mvicuna therefore cannot produce contigs. Only a
Broad-authorized different distribution, a Broad-authorized contig-emitting
revision, or an explicit wrapper contract decision (Q2) can.

## 3. Build plan (executable once Q1 allows a build)

The source has no external dependencies: only the C/C++ standard library,
`omp.h`, and the bundled `jaz`/`xny` headers. `mvicuna/src/makefile` runs
`g++ -std=c++0x -O3 *.cpp -o ../bin/mvicuna`; its `OMP=-fopenmp` variable is
defined but unused, so that command builds a serial binary. The recommended
command is `g++ -std=c++11 -O3 -fopenmp *.cpp -o ../bin/mvicuna`, which is
what `CMakeLists.txt` does when OpenMP is found. A tool-only image stage needs
only `g++` and `make`; the adapter image then follows the frozen-parent
pattern used by the other PX tools. No binary hash is recorded because
nothing was built.

## 4. Validation plan (executable once Q1 allows a run)

1. `mvicuna -h` exits 0 and prints `Parameters` (the bioconda smoke test).
2. A minimal paired FASTQ run writes only the required FASTQ outputs
   (`-opfq` two files, `-osfq` one file) and no FASTA/contig file.
3. A missing required output makes the tool exit nonzero; the adapter must
   propagate that failure and never write an empty FASTA.
4. The adapter forwards no `-fa` or `-trm_vecfa` input (reference-like).
5. `python benchmarks/reference_isolation.py` passes.

## 5. The founder-only blocker, exactly

**Q1.** *May this project use VICUNA under Broad's single-user, academic,
non-commercial license, and if so how?* Until this is answered, even a local
build or run is not authorized, so no binary hash, smoke result or canary can
be produced. The options are in plan.json and the memo; keeping VICUNA
blocked is the recorded recommendation.

**Q2.** *If VICUNA is ever unblocked, should the adapter be allowed to emit a
non-contig FASTA derived from merged reads?* Answering no means the adapter
must fail closed because the pin writes no contigs. Answering yes with
disclosure means the method is labelled a read preprocessor, and MiCall would
genotype merged reads as if they were contigs - a scientific choice only the
founder can accept.

Even a yes to both does not make VICUNA a benchmark candidate automatically:
the registry validator requires exactly ten candidates and a blocked set of
exactly `vicuna` and `pehaplo`, so the roster or policy must be changed by the
owner before `source-pinned -> image-pinned -> pilot -> benchmarked` can be
recorded. The `soapdenovo2` replacement remains the registered licensed tool
and needs no change.

## 6. What was not done

No source build, container, image, pilot, canary, registry, receipt, grant,
STOP, lease or frozen-MiCall state was touched. No worker lock was taken; the
armed PX supervisor holds it. This is a plan with verified inputs, not a
measurement.
