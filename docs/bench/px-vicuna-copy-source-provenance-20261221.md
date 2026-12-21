# VICUNA copy-source provenance: viral-ngs master at 2015-12-02 (2026-12-21)

Status: research correction. No build, run, image, registry, receipt, grant,
lease or frozen state was touched. VICUNA stays `source-only-infeasible` in the
pilot registry and all PX work stays nonqualifying.

This note supplements the 2026-12-10
[source-infeasibility note](px-source-infeasibility-vicuna-20261210.md) and the
2026-12-11 [license and contract memo](px-vicuna-license-contract-decision-20261211.md).
It corrects one factual statement in the 2026-12-20 follow-up check, which had
concluded that the viral-ngs copy source carried no `LICENSE`.

## Finding

`mvicuna`'s copy commit is `02b403d51293a23f3c2d489c48362f9808a3f530`
(2015-12-02T17:59:59Z, "copy from viral-ngs master branch"). The 2026-12-20
check identified the copy-time viral-ngs tip as
`9ff4806523b6c1e8e764364ab611ca9bb38e38b7`; that tree has no `LICENSE`, so the
check concluded the viral-ngs BSD-3 grant was not an alternative. The tip
identification is not supported:

- `9ff48065` is reachable from viral-ngs `main` but is not on its first-parent
  chain (`git rev-list --first-parent origin/main | grep -c` is 0).
  `e8eff522d9ec5868325d924f103c3e993f1ab9c2` is on that chain (count 1), and
  its first parent `9e2bfac8` is the preceding master tip.
- Both commits have the same author and committer timestamp
  (2015-12-02T17:15:56Z) and the same subject. The GitHub commits API with
  `until=2015-12-02T17:59:59Z` returns five commits with that identical
  timestamp, so its first row is not evidence of the branch tip.
- The copied content settles it. All 28 files under `mvicuna/` at `02b403d`
  have exactly the blob IDs of viral-ngs `tools/binaries/mvicuna/` at
  `e8eff522` (28/28, `diff` of the blob lists empty). `9ff48065` does not
  contain that directory at all.

The master line at copy time was therefore `e8eff522` (tree
`8f88efebdd59b94cbcca3b6608170f18fc2d1a95`), and that tree contains
`LICENSE` blob `11a6bba9a91f361f91004d10db03ee0304b59448` (sha256
`ce154264d9a6501d6628f8dfcbcf98281af53312f723d9e61421bf38fde8922b`), the
Broad BSD-3-style viral-ngs license. The file was added by
`29268009330455830234b0fc2e45c1536bee9129` (2014-09-27, "license") and is
continuously present through `e8eff522`; no other commit in that history
touches it. The 2026-12-11 memo's caveat about a possible BSD-3 grant was thus
right, and the 2026-12-20 correction of it was wrong.

## What changes and what does not

Changes: the viral-ngs BSD-3-style license is again an open
legal-interpretation question for the copied code, not a refuted one.

Unchanged, independently re-verified:

- `mvicuna` never tracked a `LICENSE`, `COPYING` or `NOTICE` file in any of its
  12 reachable commits (31 files ever tracked). Every Broad-authored header
  says "All rights reserved" (copyright 2013).
- The only official upstream VICUNA license record remains Broad's single-user
  academic and non-commercial license: no sublicense or distribution without
  Broad's prior written permission, and no network/server access by anyone
  other than the licensee.
- No `mvicuna` revision writes contig or consensus FASTA. The final outputs at
  every revision are FASTQ only (`-opfq`, `-osfq`).
- The registry record stays `source-only-infeasible` with replacement
  `soapdenovo2`.

## Classification recommendation

Keep VICUNA blocked: no image, adapter or arm. The viral-ngs license covered
the copied files as they were in 2015, but it was not carried into `mvicuna`,
and later `mvicuna` commits modify and add files. Whether it authorizes
redistribution of `mvicuna` is a legal interpretation, not a verified grant.
The official VICUNA terms are single-user and forbid redistribution and
multi-user server access, so a shared benchmark image is not lawful on the
current record without Broad's prior written permission.

The founder questions are unchanged. Q1: may the project use VICUNA under
Broad's single-user academic/non-commercial terms, and how? Q2: may an adapter
emit a non-contig FASTA derived from merged reads? The recorded recommendation
is to keep VICUNA blocked until both are answered, and any VICUNA progress also
needs a founder-approved roster or policy change.

## Exact evidence

| Fact | Value |
| --- | --- |
| mvicuna pin | `437843110f5e6b63087f57ded9b9c93654391451` (2016-06-01), tree `6131689bccba514a5c11cbd0d02ac168abf5bd4c`, 30 files |
| mvicuna copy commit | `02b403d51293a23f3c2d489c48362f9808a3f530`, 2015-12-02T17:59:59Z |
| viral-ngs master at copy time | `e8eff522d9ec5868325d924f103c3e993f1ab9c2`, 2015-12-02T17:15:56Z, tree `8f88efebdd59b94cbcca3b6608170f18fc2d1a95` |
| preceding master tip | `9e2bfac81127247b582ea63d8ba92bda3628837e` |
| copy-source directory | viral-ngs `tools/binaries/mvicuna/`, 28 files, all blob IDs equal to `mvicuna/` at `02b403d` |
| viral-ngs LICENSE | blob `11a6bba9a91f361f91004d10db03ee0304b59448`, sha256 `ce154264d9a6501d6628f8dfcbcf98281af53312f723d9e61421bf38fde8922b` |
| LICENSE origin | `29268009330455830234b0fc2e45c1536bee9129` (2014-09-27), present through `e8eff522` |
| non-tip duplicate | `9ff4806523b6c1e8e764364ab611ca9bb38e38b7`, tree `dcaf4afd7fb78d29650e7a4bda97ccc09de6b3b1` (only `src/`, `tests/`; no LICENSE) |
| Broad license page | `https://www.broadinstitute.org/node/4238` -> `https://www.broadinstitute.org/viral-genomics/viral-genomics-software-license-vicuna` (HTTP 200) |
| Broad download gate | `https://www.broadinstitute.org/node/3788` -> `https://www.broadinstitute.org/viral-genomics/viral-genomics-analysis-software-registration` (HTTP 200) |
| GitHub metadata | `license: null`, default branch `master`, 0 releases, 0 tags |

## Reproduction

```sh
git clone --filter=blob:none https://github.com/broadinstitute/viral-ngs.git
cd viral-ngs
git rev-list --first-parent origin/main | grep -c ^e8eff522   # 1
git rev-list --first-parent origin/main | grep -c ^9ff48065   # 0
git show e8eff522:LICENSE | sha256sum                          # ce154264...
git ls-tree -r e8eff522 tools/binaries/mvicuna \
  | awk '{print $3, $4}' | sed 's# tools/binaries/mvicuna/# #' | sort -k2 \
  > /tmp/viralngs-mvicuna-blobs.txt

git clone --filter=blob:none https://github.com/broadinstitute/mvicuna.git
cd mvicuna
git ls-tree -r 02b403d | awk '{print $3, $4}' | sed 's# mvicuna/# #' | sort -k2 \
  > /tmp/mvicuna-copy-blobs.txt
diff /tmp/mvicuna-copy-blobs.txt /tmp/viralngs-mvicuna-blobs.txt
# only the copy's new top-level README.md differs (081888ad...)
```

## Non-claims

This is a provenance finding from primary Git objects and upstream pages, not
legal advice and not a license grant. It does not authorize a build or run, does
not change the registry classification, and does not claim a benchmark arm.
