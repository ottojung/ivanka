# PEHaplo native output contract and license evidence (2026-12-21)

Owner: `agent-HM0OxFLOuN01Z2gSHl8tNt-hairy`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `2ebfb90581e0addf2b4b75b34d2458a2b9dd8aa3`
`AGENTS.md` sha256 `5ff01de0...`; Intent 021 `9205af50...`

Status: **evidence only.** No PEHaplo OCI image was built, imported, tagged
or run. No MiCall adapter branch was pushed. No benchmark arm, container,
PX-ADMIT grant, STOP, claim, lease, token, registry row, receipt or image was
written. Frozen MiCall is untouched. SAVAGE is untouched (P3-deferred). All
ten PX assemblers remain NONQUALIFYING.

## 1. Current state of the three PX-C originals

| tool | current state | evidence |
|---|---|---|
| PenguiN | adapter branch exists (`bench/assembler-penguin`) and merged Ivanka packages record its pilot input and stitcher-memory design | `VERIFICATION_20261221.md`, `docs/bench/pxc-penguin-exact-input-20261220` |
| SAVAGE de novo | adapter branch and verified adaptive pilot image exist; P3-deferred by binding founder decision, with no SAVAGE work in this run | `VERIFICATION_20261221.md`, issue description |
| PEHaplo | **no** `bench/assembler-pehaplo` branch, no image, no pilot, no arm; blocked on the owner license/redistribution decision | live `git ls-remote`; deployed registry `blocked_original_candidates` |

The PX work graph reports `PX` complete (`px_and_remap_complete`), so there is
no ordinary pending PX arm for PEHaplo to slot into. Its first execution
would be a new pilot, not a canary, and it cannot start without an image,
adapter, grant and STOP.

## 2. License evidence

The upstream facts are unchanged:

- `chjiao/PEHaplo` at `eeb56432` has no LICENSE/COPYING/NOTICE file. The only
  statement is `__license__ = "GPL"` in `pehaplo.py`, with no version or text.
- A history audit of every commit on both live branches (`master` and `py3`)
  found no LICENSE/COPYING/NOTICE file at any commit. The bare GPL metadata
  is the only license statement in the project's history.
- GitHub's license field remains `null`.
- `chjiao/Apsp` has no project license text; its `testutils.cpp/.hpp` carry
  GPL-3.0-or-later notices and are linked into the shipped `Apsp` binary.

One new piece of third-party evidence was found. The conda package
`broad-viral/pehaplo` version `v0.1_dev05` (Broad Institute, Sabeti Lab)
declares `GPLv2` in both `info/index.json` and `info/about.json`. Its recipe
builds from `broadinstitute/PEHaplo` tag `v0.1_dev05`; the downloaded source
tarball matches the recipe's recorded SHA256 exactly. Neither the conda
package nor that source tarball contains a GPL text or a named copyright
holder grant.

Interpretation: this is evidence that a major redistributor understood
PEHaplo to be GPLv2. It is **not** an upstream license text and not an
explicit grant from the copyright holder. The policy default therefore
remains **keep-blocked** with Fermi-lite as the active MIT replacement. An
owner may use this evidence when choosing `pursue-explicit-grant` or
`approve-private-use`, but no agent may make that legal decision.

## 3. Native output contract

Environment: Python 2.7.18, networkx 1.11, decorator 4.3.0, PEHaplo
`eeb56432`, and Apsp `38893756` compiled from the pinned source with GCC 15.2.0.
The exact identities are in `pins.txt`.

### 3.1 Processed test data: reproducible success

The PEHaplo quick-start on `processed_test_data/Plus_strand_reads.fa` and
`pair_end_connections.txt` (overlap 180, read length 250, insert 600, stage-1
210) exited 0 and produced 14 contigs, 91,275 bytes,
`Contigs.fa` sha256 `74844b1b...`.

A second run with the conda Apsp binary (different build,
sha256 `ac76eaf9...`) produced byte-identical `Contigs.fa`. The pinned source
therefore runs and the result is insensitive to the two Apsp builds tested.

### 3.2 Empty input: swallowed Apsp failure

With zero reads and zero pair records, Apsp segfaulted on the empty sequence
set. `apsp_overlap_clique.py` nonetheless exited 0 and wrote an empty
`Contigs.fa` (and empty `PEG_nodes_sequences.fa`). An empty output from this
path is therefore a swallowed failure, not a zero-contig assembly.

### 3.3 Tiny non-empty input: legitimate empty core output

With two 100-nt reads, no pair records, overlap 20, read length 100, insert
600 and stage-1 20, Apsp ran successfully on a two-node graph. The core exited
0 with one node in `PEG_nodes_sequences.fa` but an empty `Contigs.fa`, because
no assembled contig reached the 600-nt fragment length. Empty core output is
therefore also possible legitimately; emptiness alone does not identify which
case occurred.

### 3.4 Whole pipeline: empty output cannot be a successful exit

`sga` 0.10.15 `index` on an empty FASTA exits 1 with `input file is empty`.
The pinned `pehaplo.py:98-104` runs `sga index Contigs.fa` and
`sga rmdup ...` through `subprocess.check_call` and then moves
`Contigs.rmdup.fa` over `Contigs.fa`. A zero-contig assembly therefore makes
the whole pipeline exit nonzero before the adapter can observe success.

Consequence for the adapter: exit 0 plus a non-empty `Contigs.fa` is a
success; exit 0 plus an empty `Contigs.fa` must remain a failure for this
pinned whole pipeline; nonzero exit fails closed; `PEG_nodes_sequences.fa`
must never be substituted. This preserves the issue's legitimate-zero-contigs
requirement at the core level without publishing a swallowed whole-pipeline
failure. A future PEHaplo version that handles an empty contig set would need
a new review of this rule.

## 4. What would unblock the next step

Exactly one owner decision comes first:

- `pehaplo-license: keep-blocked` (current default), or
- `pursue-explicit-grant` (a written grant covering PEHaplo **and** Apsp),
- `approve-private-use` (named risk acceptor and a documented
  never-redistributed boundary), or
- an explicit SPDX grant.

If the decision is not keep-blocked, the next steps are the existing design
revision, the dedicated `ottojung/MiCall` branch, an attested tool image, a
predeclared physical and synthetic pilot, a named PX-ADMIT grant and an
owner-bound STOP inside an exclusive worker window.

## 5. What was not run

No image build/import/tag, container, pilot, canary, benchmark arm, PX grant,
STOP, lease, registry, receipt, token or image write; no frozen-MiCall edit;
no SAVAGE work; no sealed experiment rerun.

## 6. Evidence index

`evidence-native-contract-20261221/` is sealed by its `SHA256SUMS`:
`apsp-build.log`, `pins.txt`, `core-processed-pinned-apsp.log`,
`core-processed-result.txt`, `core-empty-input.log`,
`core-empty-result.txt`, `core-tiny-nonempty.log`, `core-tiny-result.txt`,
`sga-0.10.15-empty-index.log`, `conda-pehaplo-metadata.json`.
