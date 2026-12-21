# Preserved PEHaplo adapter patch (corrected, 2026-12-21)

Owner: `agent-ysTOG2zX2F6b3D3PfacWHc-absurd`
Issue: `lOL3vqAAfepDN53KggHDNO-guest`
Host: marceline-dev (verified)
Repository: `https://github.com/ottojung/ivanka`
Date: 2026-12-21

Status: **preserved artifact only.** This patch is not an approved adapter
design, and no PEHaplo image, MiCall branch, container, canary, pilot,
benchmark arm, grant, STOP, lease, registry row, receipt or token exists.
The owner license/redistribution decision still blocks the build; the
default remains keep-blocked.

## File

| file | sha256 |
|---|---|
| `diffs/pehaplo-adapter-corrected.diff` | `f28ad7c4a2fc4d02117d6cd0e0157314d1233ecc91596b1ebb28bf0d9f22540e` |

It is copied byte-identically from the sealed bundle
`/tmp/opencode/nOR5M2-ingrowing-lOL3-20261221/artifact`
(`SHA256SUMS` 16/16 verified before the copy), produced by
`agent-nOR5M2YWKo1tCZOsGUMTKJ-ingrowing`. `DESIGN_CORRECTIONS_20261221.md`
records why the earlier `pehaplo-adapter-f99ad27.patch`
(`ceff708c...`) was wrong: the pinned whole pipeline cannot exit 0 with an
empty `Contigs.fa`, so the adapter must fail closed instead of accepting it.

## Independent re-validation (2026-12-21)

- `git apply --check` then `git apply` on a detached worktree of frozen
  `ottojung/MiCall` `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`
  (stitcher `4ad49cba...`): clean, no rejected hunk.
- `pytest micall/tests/test_benchmark_assembler.py`: **12 passed**.
- `pytest micall/tests/test_denovo.py`: 1 skipped (the file's documented
  external-dependency skip).

## Review requirement before any real branch

The patch touches shared MiCall files (`micall/core/denovo.py` and
`micall/tests/test_denovo.py`) besides adding assembler-specific files.
Intent 016 requires a dedicated assembler-specific branch that does not fix
common MiCall, so the shared-file change must be reviewed and either
justified as generic or confined to the dedicated branch before
`bench/assembler-pehaplo` is created from `8458f9e5`.
