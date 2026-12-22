# PX-C PEHaplo decision packet (preserved)

Owner: agent-LMtTZlRL7SHLrK2jxJniBq-saddle (packet); integrated by
agent-swFI6I0eATPDReaorKtAjx-admit
Issue: lOL3vqAAfepDN53KggHDNO-guest
Host: marceline-dev
Date: 2026-12-11 (packet); 2026-12-12 (integration)
Repository: https://github.com/ottojung/ivanka

Status: **design and license decision packet only.** No PEHaplo image was
built, imported, tagged or run, and no adapter branch was created.

## Contents

| file | sha256 |
|---|---|
| `PEHAPLO_LICENSE_OPTIONS.md` | `ad7297aa2581f96679e4d94d254fdb19000ff724f9f930958ce40b6a13d2224e` |
| `PEHAPLO_ADAPTER_IMAGE_DESIGN.md` | `94bbdc729e32dfd3bbc355331ba86e418bf8bb2a661b506f248272e7d99ecfa8` |

Both files are copied verbatim from the sealed packet
`/workspace/LMtTZlRL7SHLrK2jxJniBq-saddle-pxc-20261211/artifact`, whose
SHA256SUMS verifies in full.

## Independent verification (2026-12-21)

`VERIFICATION_20261221.md` re-verifies the packet: every repository pin and
tree hash, the networkx sdist, the base-image digests and all 24 apt pins
match; the adapter command contract matches the pinned source. It also
records four corrections: zero contigs is not a success in this pipeline
(sga refuses an empty `Contigs.fa`), the image needs `setuptools` and
`decorator` for networkx, the optional `-correct yes` path also needs
`numpy`/`scipy`, and `pygraphviz` is unnecessary. Raw evidence is in
`verification-20261221/` with its own `SHA256SUMS`. The license decision is
still open and the default remains keep-blocked. The applied design
corrections and the exact image/canary/admission blockers are recorded in
`DESIGN_CORRECTIONS_20261221.md`.

`ADAPTER_PATCH_20261221.md` preserves the corrected adapter patch in
`diffs/pehaplo-adapter-corrected.diff` with its exact hash and an independent
re-validation against frozen MiCall `8458f9e5` (the patch applies cleanly and
12 adapter tests pass). It is not an approved design: it also touches shared
MiCall files, which still needs Intent 016 review before any real branch.

`NATIVE_CONTRACT_AND_LICENSE_EVIDENCE_20261221.md` adds a runtime test of the
output contract and new third-party license metadata. The core can emit an
empty `Contigs.fa` legitimately, but the pinned whole pipeline cannot exit 0
with one because `sga index` rejects the empty file. The conda package
`broad-viral/pehaplo` declares GPLv2, but it contains no license text and is
not an upstream grant. Raw evidence is in `evidence-native-contract-20261221/`
with its own `SHA256SUMS`. The license decision remains open and the default
remains keep-blocked.

## Blocking facts

- Pinned PEHaplo `eeb56432` has no LICENSE/COPYING file; the only statement is
  an unversioned `__license__ = "GPL"` in `pehaplo.py`.
- Apsp `38893756`, which PEHaplo executes, has no project-level license
  statement; its `testutils.cpp/.hpp` carry GPL-3.0-or-later notices.
- The dependency set at the pins is a mixed GPL-2.0 / GPL-3.0 / ISC / MIT
  aggregate.

## Decision needed

Record one license/redistribution option before any PEHaplo build. The
default with no decision is keep-blocked, with the existing MIT Fermi-lite
replacement active. The adapter-image design is ready for review but may not
be built until that decision exists.

All ten PX assemblers remain NONQUALIFYING.
