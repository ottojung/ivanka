# PEHaplo adapter packet: independent verification (2026-12-21)

Owner: `agent-4YZ69csYaZJNC8mfYzmh6h-bruit`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `b7a2ab64c3e8ad9904542505147fe70d5c0c9a19`
`AGENTS.md` sha256 `a51b6a63...`; Intent 021 `9205af50...`;
Intent 016 `12b3414a...`; Intent 018 `7fbc30ab...`; Intent 025 `eae6f724...`
Date: 2026-12-21
Status: **verification record only.** No PEHaplo image was built, imported,
tagged or run. No benchmark arm, container, PX-ADMIT grant, STOP, claim,
lease, token, registry row, receipt or image was written. Frozen MiCall is
untouched. SAVAGE is untouched (P3-deferred). All ten PX assemblers remain
NONQUALIFYING.

## Determination

PEHaplo is the only one of the three PX-C originals without an adapter
integration. Live `git ls-remote --heads https://github.com/ottojung/MiCall`
lists `bench/assembler-penguin` (`051836e9...`) and `bench/assembler-savage`
(`2a9da407...`) but has **no `bench/assembler-pehaplo`**. PenguiN also has
merged Ivanka packages (`docs/bench/pxc-penguin-exact-input-20261220`,
`docs/bench/pxc-stitcher-memory-20261212`). PEHaplo's next lawful increment
is therefore to verify the staged packet and the blocker, because the
license/redistribution decision is owner-held and no build may precede it.

## 1. License blocker (unchanged, independently re-verified)

| fact | evidence |
|---|---|
| PEHaplo `eeb56432` tree `75353933...` has no LICENSE/COPYING/NOTICE file | `verification-20261221/license-audit.txt` |
| The only license statement is `pehaplo.py:7 __license__ = "GPL"` (no version, text or copyright notice) | same |
| GitHub API license field for `chjiao/PEHaplo` is `null`; `default_branch` is `master` and equals the pinned commit, so no newer upstream grant exists | same; `pins-ls-remote.txt` |
| Apsp `38893756` tree `459ecd50...` has no LICENSE/COPYING file and no statement in its main sources | same |
| Apsp `testutils.cpp` / `testutils.hpp` are GPL-3.0-or-later (sdsl, Copyright 2008 Simon Gog) and are linked into the `Apsp` binary | `verification-20261221/license-audit.txt`, `makefile` objects list |
| GitHub API license field for `chjiao/Apsp` is `null`; `default_branch` = pinned commit | same |

The packet's statement that Apsp has "no license statement at all" is
imprecise for the whole tree: it is correct for the files the packet
enumerated (`Apsp.cpp`, `Ctree.cpp/.h`, `Tools.cpp/.h`,
`converter_fasta_to_plain.cpp`, `makefile`) but `testutils.cpp/.hpp` carry
GPL-3.0-or-later notices. This does not remove the blocker; it adds a known
GPL-3.0 component to the aggregate.

No owner decision was recorded up to 2026-12-21. The complete board was
searched; the newest PEHaplo entry (2026-12-20) still lists
`pehaplo-license` as an open decision. The default remains **keep-blocked**,
with Fermi-lite (MIT) as the active replacement.

## 2. Predeclared identities verified

| claim in `PEHAPLO_ADAPTER_IMAGE_DESIGN.md` | result |
|---|---|
| 8 repository pins resolve and their trees match the table | **8/8 match** (`source-tree-pins.txt`) |
| networkx 1.11 sdist sha256 `0d0e70e1...` | **exact match** (`networkx-1.11.sha256`) |
| `debian:buster-slim` index `bb3dc79f...`, amd64 `32220ea4...` | **both exact match** (`debian-base-image-digests.txt`) |
| 24 apt package versions from snapshot `20240311T000000Z` buster main | **24/24 exact**; per-package `.deb` SHA256 and size recorded in `debian-buster-apt-pins.tsv` |

## 3. Adapter command/output contract verified against source

`verification-20261221/adapter-contract.txt`:

- Every flag in the design command exists: `-f1 -f2 -l -l1 -r -F -std -n
  -correct` (`pehaplo.py:18-28`). `-correct` is a string and `no` skips the
  bowtie2/samtools correction path (`pehaplo.py:107`).
- `apsp_overlap_clique.py` takes six positional values and invokes
  `Apsp sequences.txt -p 4 -m <overlap> -o 2` (`:311-323`).
- `Contigs.fa` is opened with mode `w` unconditionally (`:336`), and contigs
  are written only when longer than or equal to `Fragment_len` (`:461-463`,
  and the unassembled-node path at `:502`).
- PEHaplo is Python 2 (`print "..."`), so the Python 2.7 requirement is real.
- The default path's only third-party Python module is `networkx`
  (`apsp_overlap_clique.py`, `lib/Graph_assemble.py`,
  `lib/Graph_simplify.py`, `tools/Seperate_strand_single_pair.py`).

## 4. Corrections and build-readiness findings

These are findings for the next design revision. They do not unblock or
re-block the license decision, and no image was built to test them.

1. **Zero contigs is not a legitimate success in this pipeline.** The design
   says an empty `Contigs.fa` is a legitimate zero-contig success. But
   `pehaplo.py:98-104` unconditionally runs `sga index Contigs.fa`, and sga
   v0.10.15 refuses an empty input file (`index.cpp:351-356`:
   `"input file is empty"` then `exit(EXIT_FAILURE)`). With zero contigs the
   pipeline therefore exits nonzero before the adapter can observe success.
   The adapter contract should say: exit 0 implies a non-empty `Contigs.fa`;
   a zero-contig assembly is recorded as the tool's failure, not published as
   an empty success. (`dependency-audit.txt`)
2. **The image's Python dependency set is incomplete.**
   `networkx-1.11/setup.py:16` imports `setuptools` unconditionally and
   declares `install_requires = ['decorator>=3.4.0']`; networkx imports
   `decorator` at run time (`networkx/utils/decorators.py:7`). The design
   installs neither `python-setuptools` nor `decorator`, so the networkx
   install step would fail. Buster snapshot versions are available:
   `python-setuptools 40.8.0-1`, `python-decorator 4.3.0-1.1`.
3. **The optional `-correct yes` path needs more than bowtie2/samtools.**
   `tools/identify_misjoin_contigs.py` imports `numpy` and `scipy.stats`.
   The design installs bowtie2 and samtools for that path but not
   `python-numpy 1:1.16.2-1` / `python-scipy 1.1.0-7`. Either add them or state
   that the correction path is unsupported. The adapter itself uses
   `-correct no`.
4. **`pygraphviz` is not needed.** It is imported only by `lib/Gen_graph.py`,
   which nothing imports (`git grep Gen_graph` has no importer). Do not add it
   to the image.

## 5. What this does not change

The PEHaplo image remains blocked on the owner license decision. The design
is technically closer to build-ready (all pins verified, three dependency
gaps and one output-contract error identified), but no build, pilot or
registry promotion can proceed until the owner records one of the options in
`PEHAPLO_LICENSE_OPTIONS.md`.

Next exact step: owner records `pehaplo-license: keep-blocked` (default) or
`pursue-explicit-grant` / `approve-private-use`; if the decision is not
keep-blocked, revise the design with findings 1-4 and then build under a
dedicated `ottojung/MiCall` branch `bench/assembler-pehaplo` per Intent 016.

## 6. What was NOT run

No image build, import, tag or container; no benchmark arm or pilot; no
PX-ADMIT/STOP/claim/lease/token; no registry, receipt or image write; no
frozen-MiCall edit; no SAVAGE work; no sealed experiment rerun; no MiCall
source change.

## 7. Evidence files

All under `verification-20261221/`, sealed by its `SHA256SUMS`:
`pins-ls-remote.txt`, `source-tree-pins.txt`, `networkx-1.11.sha256`,
`debian-base-image-digests.txt`, `debian-buster-apt-pins.tsv`,
`license-audit.txt`, `adapter-contract.txt`, `dependency-audit.txt`.
