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

## Blocking facts

- Pinned PEHaplo `eeb56432` has no LICENSE/COPYING file; the only statement is
  an unversioned `__license__ = "GPL"` in `pehaplo.py`.
- Apsp `38893756`, which PEHaplo executes, has no license statement at all.
- The dependency set at the pins is a mixed GPL-2.0 / GPL-3.0 / ISC / MIT
  aggregate.

## Decision needed

Record one license/redistribution option before any PEHaplo build. The
default with no decision is keep-blocked, with the existing MIT Fermi-lite
replacement active. The adapter-image design is ready for review but may not
be built until that decision exists.

All ten PX assemblers remain NONQUALIFYING.
