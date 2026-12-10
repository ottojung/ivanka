# VICUNA source infeasibility at the pinned revision (2026-12-10)

Status: `source-only-infeasible`; no image, pilot or benchmark arm exists for
VICUNA, and its frontier is zero. `soapdenovo2` is the registered replacement
and is already a pilot. This note records the exact fatal blockers and the
source facts behind them so the disposition can be audited without repeating
the exploration. It is not a claim that every VICUNA revision is infeasible.

## Pin and tree

- Upstream: `https://github.com/broadinstitute/mvicuna` @
  `437843110f5e6b63087f57ded9b9c93654391451`.
- On 2026-12-10 `git ls-remote` returned the same commit for `HEAD` and
  `refs/heads/master`; the tree hash is
  `6131689bccba514a5c11cbd0d02ac168abf5bd4c` (30 files).
- `README.md` sha256 `66eb7cbb5dd274e4953dc3f37cd77b9c946bfeb0db4d31ce23d1dd429be2a6d3`,
  `mvicuna/src/Parameter.h` sha256
  `aac5a3c5908814cdd8a60ee25693b67d3ac357f521b0e3db4ba20b0904519c8c`,
  `mvicuna/src/main.cpp` sha256
  `6cde7677f7b399023196f686870bcf5a638d108f334819a073f43937c7a31e6c`.

## Fatal blockers

1. **No redistribution grant.** The 30-file tree has no `LICENSE` or
   `COPYING` file, and `README.md` states no license. It also commits two
   prebuilt binaries (`mvicuna/linux64/mvicuna`,
   `mvicuna/MacOSX/mvicuna`), so this is not merely a source licence
   question. Distributing an image would need a founder/operator decision or
   an upstream grant; nobody in PX-B can grant it.
2. **No contig FASTA contract.** At this revision the program is a
   read-processing pipeline, not an assembler: the implemented tasks are
   `DupRm, Trim, PairedReadMerge, SFrqEst` (`Parameter.h:56-57`). The only
   final outputs are FASTQ - `-opfq` (two paired files) and `-osfq`
   (singletons), declared at `Parameter.h:65-66`, parsed at
   `Parameter.h:112-121`, required at `Parameter.h:362-365`, and the only
   files consolidated or renamed at `main.cpp:251-293`. There is no
   contig/consensus FASTA writer anywhere in the tree; FASTA appears only as
   input (`-fa`, `-trm_vecfa`) through `jaz/fasta_file.hpp`. A MiCall adapter
   needs contigs FASTA, so a different revision or an explicit wrapper
   contract decision is required.

## Reproduction

```sh
git clone --filter=blob:none --no-checkout https://github.com/broadinstitute/mvicuna.git
cd mvicuna
git checkout 437843110f5e6b63087f57ded9b9c93654391451
git rev-parse HEAD^{tree}                      # 6131689bccba514a5c11cbd0d02ac168abf5bd4c
git ls-tree -r --name-only HEAD | wc -l        # 30
git ls-tree -r --name-only HEAD | grep -i 'licen\|copying'   # no output
grep -rn 'contig\|consensus\|ofhfa' --include='*.cpp' --include='*.h' mvicuna/src
sed -n '56,57p;65,66p;112,121p;362,365p' mvicuna/src/Parameter.h
sed -n '251,293p' mvicuna/src/main.cpp
```

## Next lawful action

Owner: founder/operator. Decide whether a licence can be established, and if
so whether to re-pin to a revision that writes contig FASTA or to define an
explicit adapter contract around the FASTQ-only pipeline. Until then VICUNA
stays branchless and source-only-infeasible; the registry entry and its
`blocked_reasons` remain the authoritative machine-readable record.
