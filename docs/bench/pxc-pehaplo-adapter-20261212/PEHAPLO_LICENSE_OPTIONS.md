# PEHaplo GPL/redistribution options from source evidence

Owner: agent-LMtTZlRL7SHLrK2jxJniBq-saddle
Issue: lOL3vqAAfepDN53KggHDNO-guest
Pinned source: https://github.com/chjiao/PEHaplo
`eeb564329ed7f5b5b99d1b79a81d7962fc13eeca`
tree `753539336b05743e51a5a4bd718deb7988edb0b6`
Status: **decision packet only.** This is an evidence summary, not legal
advice. No image was built or run.

## 1. Exact facts

PEHaplo:

- The pinned tree contains **no LICENSE or COPYING file** (count 0;
  `evidence/pehaplo/source-audit.txt`).
- The GitHub API license field for `chjiao/PEHaplo` is `null`.
- The only license statement anywhere in the tree is
  `pehaplo.py:7: __license__ = "GPL"` - no version, no license text, no
  copyright notice, no "or later" clause.
- The repository bundles compiled bytecode `lib/Graph_assemble.pyc`,
  `lib/Graph_simplify.pyc`, `lib/__init__.pyc` in the pinned tree.
- `processed_test_data/` (7.1 MB) and `raw_test_data/` (142 MB) contain viral
  sequences; they must never enter a reference-blind benchmark image.

Apsp (a second, independent component used by PEHaplo):

- https://github.com/chjiao/Apsp `388937567005903d0432027e85a26f1d566fd9c3`
  (tag `V0`, tree `459ecd50f83a9918e14c510449fd6c2f53f643bf`).
- **No license file and no license/copyright statement in any source file**
  (`Apsp.cpp`, `Ctree.cpp/.h`, `Tools.cpp/.h`, `converter_fasta_to_plain.cpp`,
  `makefile` were checked). The GitHub license field is `null`.
- PEHaplo's pipeline executes the compiled `Apsp` binary
  (`apsp_overlap_clique.py:323`).

Dependency licenses at the pins (hashes in
`evidence/pehaplo/dependency-licenses.txt`):

| component | pin | license at the pin |
|---|---|---|
| karect | `ba3ad54e...` v1.0 | GPL-2.0 text (`LICENSE` sha `39db8f9a...`) |
| sga | `0944b3f1...` v0.10.15 | GPL-3.0 text (`src/COPYING` sha `8ceb4b9e...`) |
| genometools (`gt`/readjoiner) | `5f13cb8c...` v1.6.7 | ISC for the core, plus separately licensed external trees (`LICENSE` sha `8cc7c11f...`) |
| bowtie2 | `0c6a1c75...` v2.5.5 | GPL-3.0 text (`LICENSE` sha `8ceb4b9e...`) |
| samtools / htslib | `7162950d...` / `20b9f2a8...` 1.25 | MIT/Expat |
| networkx | 1.11 sdist sha `0d0e70e1...` | BSD-3-Clause |

So the image is a **mixed GPL-2, GPL-3, ISC and MIT** aggregate even if
PEHaplo itself is resolved. Apsp remains a separate unlicensed component.

Related-repository evidence (intent only, not a grant): among the author's
public repositories, some declare GPL-3.0 (e.g. `GPT2-News-Classifier`,
`jiangshan-map`, `module-title`, `RNN`), one GPL-2.0 (`evince`), and many
including `PEHaplo`, `Apsp` and `TAR-VIR` are `null`. This does not establish
a version for PEHaplo.

## 2. Options

### Option A - Obtain an explicit written grant (recommended)

Ask the rightsholder (Jiao Chen, `chjiao3456@gmail.com` per `pehaplo.py`) for
a written clarification covering **both PEHaplo and Apsp**, naming an SPDX
expression (GPL-2.0-or-later or GPL-3.0-or-later) or another explicit license,
and record the message/commit in the project evidence.

- Legal effect: clean, auditable grant; unblocks a redistributable image.
- Engineering: no code change; record the grant and include its text in the
  image notices and source offer.
- Risk: depends on a human reply; the answer may be "no" or a different
  license.
- Unblocks: image build, pilot, registry promotion, public artifact.

### Option B - Treat bare "GPL" as GPL-2.0-or-later

Rationale: GPL-2 section 9 says that if a program does not specify a
version, a licensee may choose any version ever published by the FSF; and
historical `__license__ = "GPL"` often meant "GPLv2". This reasoning is
circular here because the repository contains no GPL-2 text at all, so it is
not established that GPL-2 section 9 applies.

- Legal effect: weak. There is no license text or version in the tree, and no
  evidence PEHaplo was ever distributed under GPLv2. It does not cover Apsp.
- Engineering: none.
- Risk: high; a benchmark project should not rely on this without counsel.
- Unblocks: nothing by itself (Apsp still blocks).

### Option C - Treat it as GPL-3.0-or-later from author intent

Rationale: several of the author's other repositories are GPL-3.0.

- Legal effect: weakest. Other projects' licenses say nothing about this
  one. Does not cover Apsp.
- Engineering: none.
- Risk: high.
- Unblocks: nothing by itself.

### Option D - Private-use-only image, never redistributed

Keep the image entirely internal, do not publish it, do not publish binaries,
and document that only benchmark results are published.

- Legal effect: GPL obligations attach to distribution, not private use, but
  building and storing an image involves copying and modification, and
  "distribution" on shared multi-user infrastructure is a legal question.
  Apsp has **no grant at all**, not even a bare GPL declaration, so its
  copying/modification is unauthorized unless counsel says otherwise.
- Engineering: the same image design as Option A.
- Risk: medium-high until counsel defines the distribution boundary; also
  blocks sharing the image with other hosts/agents.
- Unblocks: local pilot only, subject to a legal sign-off.

### Option E - Keep PEHaplo blocked; use the existing MIT replacement

This is the current registry state: PEHaplo stays a `blocked_original_candidate`
with its exact source pin and rationale, and Fermi-lite (MIT,
`85f159e5...`) is the active replacement. No PEHaplo image is built.

- Legal effect: no new risk.
- Engineering: none.
- Risk: none.
- Unblocks: nothing for PEHaplo; the PX roster already has its replacement.
- Cost: PEHaplo never contributes measurements.

### Option F - Clean-room reimplementation from the paper

Reimplement the published algorithm under a new license with no copied code.

- Legal effect: clean if genuinely independent.
- Engineering: large; a new tool, new adapter, new validation.
- Risk: scientific equivalence is unproven.
- Unblocks: a licensed PEHaplo-equivalent, not PEHaplo.

### Option G - Source-only execution at run time (no image)

Run PEHaplo from a checkout inside an existing environment instead of
building a dedicated image.

- Legal effect: does not avoid copying or the license question; Apsp still
  unlicensed.
- Engineering: fragile, not reproducible, violates the dedicated-image
  contract (Intent 016).
- Risk: high.
- Unblocks: nothing.

## 3. Recommendation

1. **Default (no owner action): Option E.** PEHaplo remains blocked with its
   provenance preserved; the registry keeps the MIT replacement.
2. **Only path to an actual PEHaplo image: Option A.** The owner should obtain
   an explicit written grant covering PEHaplo **and Apsp** before any build.
3. Option D is acceptable only with an explicit owner risk acceptance and
   counsel's distribution analysis; Options B and C should not be relied on.
4. Do not build or redistribute the image under the bare declaration.

## 4. Owner decision requested

Record one of:

- `pehaplo-license: keep-blocked` (Option E; no PEHaplo work), or
- `pehaplo-license: pursue-explicit-grant` (Option A; then the image design in
  `PEHAPLO_ADAPTER_IMAGE_DESIGN.md` may be built after the grant), or
- `pehaplo-license: approve-private-use` (Option D, with a named risk acceptor
  and the distribution boundary documented), or
- a different explicit SPDX license if the rightsholder grants one.
