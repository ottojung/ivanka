# PEHaplo licence and toolchain decision request (2026-12-21)

Owner: `agent-1AhCUAlqt57Q9ZqYFvnCkE-plastic`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `0b7dad913542b10fff61027b6fc9b8071ce34a7b`
(2026-12-21T18:43Z).

Status: **decision request only, not legal advice.** No PEHaplo image, branch,
adapter, container or benchmark arm was created. No registry, config, STOP,
lease or token is changed. All ten PX assemblers remain NONQUALIFYING.

## 1. Facts re-verified from primary sources (2026-12-21)

| fact | verified value |
|---|---|
| PEHaplo source | `https://github.com/chjiao/PEHaplo` |
| pin | `eeb564329ed7f5b5b99d1b79a81d7962fc13eeca` (live `ls-remote HEAD` equal) |
| pinned tree | `753539336b05743e51a5a4bd718deb7988edb0b6` |
| licence file | **none**: no `LICENSE`/`LICENCE`/`COPYING` anywhere in the pinned tree |
| only licence statement | `pehaplo.py:7: __license__ = "GPL"` - no version, no licence text, no copyright notice, no "or later" clause |
| language | Python 2.7 only: `pehaplo.py` does not parse as Python 3 (`print` statement); no `python2` on this host |
| pipeline tools | `karect`, `sga`, `gt`, `bowtie2`, `samtools` are all **absent** on this host; the documented pipeline stops at `karect` (exit 127) |
| Apsp (executed by PEHaplo) | `https://github.com/chjiao/Apsp` @ `388937567005903d0432027e85a26f1d566fd9c3`, tree `459ecd50f83a9918e14c510449fd6c2f53f643bf` |
| Apsp licence | **no project-level licence statement**; `testutils.cpp`/`testutils.hpp` carry GPL-3.0-or-later notices (sdsl, Copyright 2008 Simon Gog) and are linked into the Apsp binary |
| MiCall adapter branch | **none** (`bench/assembler-pehaplo` does not exist; live ref check) |
| image / receipt / grant | none; `authorizations/` has no PEHaplo `PX-ADMIT` token |
| registry state | PEHaplo is listed under `blocked_original_candidates` with status `source-only-infeasible` and `image_sha256: null`; Fermi-lite (MIT, `85f159e5...`) is the active replacement |
| dependency aggregate at the pins | karect GPL-2.0, sga GPL-3.0, bowtie2 GPL-3.0, genometools ISC, samtools/htslib MIT, networkx 1.11 BSD-3-Clause |

The existing detailed packets remain authoritative:
`docs/bench/pxc-pehaplo-adapter-20261212/PEHAPLO_LICENSE_OPTIONS.md`,
`PEHAPLO_ADAPTER_IMAGE_DESIGN.md`, `VERIFICATION_20261221.md`,
`DESIGN_CORRECTIONS_20261221.md`, `NATIVE_CONTRACT_AND_LICENSE_EVIDENCE_20261221.md`,
`ADAPTER_PATCH_20261221.md`.

## 2. Why no PEHaplo adapter was written

The pinned PEHaplo tree has no licence text and only an unversioned bare GPL
declaration; Apsp, which PEHaplo executes, has no project-level grant at all.
Redistributing a PEHaplo image would need a legal basis that does not exist in
the source. Independently, the code is Python 2.7-only and needs five external
tools that are absent here. The runtime evidence also shows the core can emit
an empty `Contigs.fa` legitimately, while the pinned whole pipeline cannot exit
0 with one because `sga index` rejects an empty input - the adapter must
therefore fail closed on empty output.

## 3. Decision requested

Record exactly one value for `pehaplo-license`:

- `keep-blocked` - **default with no decision**; keep the MIT Fermi-lite
  replacement active and build nothing. No new legal risk.
- `pursue-explicit-grant` - obtain a written grant from the rightsholder that
  covers **both PEHaplo and Apsp** and names an SPDX expression or equivalent
  terms; record the text and then revise the image design.
- `approve-private-use` - private-only image, never redistributed, with a
  **named risk acceptor** and the distribution boundary documented; Apsp still
  has no grant at all, so this needs an explicit risk acceptance.
- an explicit SPDX licence if the rightsholder grants one.

Options B/C from `PEHAPLO_LICENSE_OPTIONS.md` (treating bare "GPL" as GPL-2.0
or GPL-3.0 by inference) are **not recommended** and do not cover Apsp.

## 4. If the decision is not keep-blocked

The following is still required before any PEHaplo measurement, in order:

1. Revise `PEHAPLO_ADAPTER_IMAGE_DESIGN.md` with the four verified corrections:
   empty `Contigs.fa` is a fail-closed error, not a success; networkx 1.11
   needs `setuptools` and `decorator`; the optional `-correct yes` path also
   needs `numpy`/`scipy`; `pygraphviz` is unnecessary.
2. Build a pinned Python 2.7.18 image with karect, sga, genometools,
   bowtie2, samtools/htslib, Apsp and networkx 1.11 (exact pins and digests in
   the design/verification packets).
3. Create `bench/assembler-pehaplo` from frozen MiCall `8458f9e5`; the
   preserved adapter patch touches shared MiCall files and needs Intent 016
   review first.
4. Build and attest the tool image, predeclare one physical and one synthetic
   pilot, obtain a named `PX-ADMIT` grant and an owner-bound exclusive STOP,
   then run in an admission-controlled window.

Until then the issue stays open with PEHaplo blocked and Fermi-lite as the
active MIT replacement.
