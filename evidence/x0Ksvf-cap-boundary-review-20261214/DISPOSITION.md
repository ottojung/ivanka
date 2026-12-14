# Review disposition: cap-boundary branch (x0Ksvf)

Date: 2026-12-14. Agent: `lJcexo0ua7UsLpUFjkX8y0-grows` (P1 review owner).
Host: marceline-dev (`hostname` verified; the issue body and every durable
comment place this work on marceline-dev). Repository:
https://github.com/ottojung/ivanka.git. Isolated clone:
`/tmp/opencode/lJcexo-x0Ksvf-cap-review-20261214/ivanka`; no shared checkout
edited.

Reviewed branch: `work/x0Ksvf-cap-boundary-20261211` at
`b78b17df4952137f083ee7e81e422a1f4582ceee` (remote tip re-checked with
`git ls-remote`; 3 commits on `b2374b84`).

## Verdict: NO INTEGRATION

Nothing in the 3 commits is independently defensible on current `main`. The
predecessor's NO-GO for the cap-boundary hypothesis is verified and is not
relabelled a win. The feature remains experiment-only, default-off, and is not
proposed for integration or enablement.

## Evidence verification (independent, at the exact branch tip)

Evidence bundle root (the `/workspace/...` path in the predecessor handoff no
longer exists; the durable copy is in the workspace mount backup):
`/workspace-old/mount-backup/workspace/ekQ7GrZpTFKQcKvR1YKcNu-glances-x0Ksvf-cap-boundary-20261211/evidence`

- `sha256sum -c SHA256SUMS`: 1348/1348 OK, rc 0.
- `sha256sum -c SEAL.sha256` in `out-v4/`: 655/655 OK, rc 0.
- `runs.jsonl`: 655 records, 655 unique `(arm, name)` keys, 0 duplicates,
  0 nonzero `rc`; arm counts base 11 / off 162 / on64 162 / on16 64 / on32 64 /
  on96 96 / on128 96; every run digest equals its SEAL entry; 655 FASTA on disk
  all match SEAL (`verify_runs.py`).
- `PREDECLARATION-v4.md` sha256
  `a8b868891c871342a0be3ce02fc267f9b72308cd17216d437716a14ce1bdccc9`, equal
  to the 17:42Z board-posted hash and to `summary.json.predeclaration_sha256`.
- All 8 base file hashes named in the predeclaration match `b2374b84`
  (AGENTS.md `552756a8`, Intent 021 `9205af50`, Cargo.toml `ccb157c4`,
  synthetic.py `4e1b380b`, cap runner `c259319e`, molecule runner `c557560a`,
  support.rs `42e8a1a0`, admissible.rs `3a0ec523`).
- `out-v4/case-manifests.json`: 162 cases = 160 UMI cases (8 core pools x 16
  seeds, plus 8 depth and 8 width seeds per dense pool) + 2 no-UMI identity
  inputs; every manifest has `truth_is_evaluation_only: true`.
- `bin/` binaries match the hashes recorded in `summary.json`.

### Independent B1-B5 re-derivation

`verify_v4.py` implements the binding rule from `PREDECLARATION-v4.md` directly
against `out-v4/summary.json` (it does not import the evidence analysis
script). Result: B1 true, B2 false (`jackpot-dense`), B3 true, B4 true,
B5 false; GO false with named reasons
`[primary-panel-no-go, width-panel-not-surviving-at-64]`; core separating caps
`[32, 64, 96, 128]`; depth `[64, 96, 128]`; width `[]`. This reproduces the
summary fields exactly (`REPRODUCES_SUMMARY: True`).

Primary cap-64 dense-jackpot mean is -112.40 (1 negative / 15 exactly zero / 0
positive; seed 1082 at -1798.47). Under the predeclared mean rule this is a
genuine NO-GO, not a threshold to tune. Later cap-lineage branches (v5-v9,
cap-binding, width-headroom and others) remain unmerged experiment branches;
the v9 cap-ladder report (2026-12-13) explicitly records that the v4 NO-GO is
unchanged and not reopened.

## Commit review (infrastructure separate from the hypothesis)

`verify-otto-commit --repo . 65475961 2b064719 b78b17df`: OK for all three
(Otto Jung author and committer, production signing fingerprint, contributor
trailers preserved: ekQ7GrZp... for 65475961 and b78b17df, 1ZBUqcw... for
2b064719).

- `65475961` adds `umi-copy-cap-16` / `umi-copy-cap-96` experiment features
  (both imply `umi-multimolecule-strand-experiment`) plus the v4 boundary
  runner and tests. The features are default-off compile-time sweep knobs.
- `2b064719` restricts the v4 sweep loop to the predeclared 8-pool set; without
  it the runner would raise `KeyError` on the disjoint-seed depth/width pools.
- `b78b17df` removes two unused imports from the v4 runner; no behavior change.

Source validation at `b78b17df` (this review): `cargo fmt --all -- --check`
rc 0; `cargo test --locked --all-targets` 221 + 51 + 13 + 6 passed, 0 failed;
focused `umi-copy-cap-16` and `umi-copy-cap-96` gate tests pass; the 13
Python boundary-runner unittests pass (with `PYTHONPATH=benchmarks`).

## Why nothing is integrated

1. The Rust changes are `cfg!(feature = ...)` sweep variants of
   `COPY_CAP` that depend on the `umi-multimolecule-strand-experiment` feature
   tree. Current `main` has no `umi-*` features at all, so `65475961` cannot
   be cherry-picked or applied alone; it would need the whole unintegrated UMI
   experiment lineage.
2. The runner, the sweep `KeyError` fix and the lint cleanup only serve the
   completed v4 matrix. With the hypothesis NO-GO there is no production or
   reusable-infrastructure value on `main`.
3. The cap-boundary hypothesis is NO-GO under its own binding rule; later
   lineage experiments have their own predeclarations and none is merged.
   Integrating default-off dead experiment code would manufacture apparent
   progress from a negative result.
4. MiCall is untouched; no frozen data, image, gate, qualification or live
   state is changed by this disposition.

## Artifact paths

- Reviewed branch: `work/x0Ksvf-cap-boundary-20261211` @ `b78b17df`.
- Evidence bundle: path above (SHA256SUMS 1348/1348; SEAL 655/655).
- This disposition: `evidence/x0Ksvf-cap-boundary-review-20261214/` on branch
  `work/x0Ksvf-cap-boundary-review-20261214` (with `verify_v4.py`,
  `verify_runs.py`, `COMMANDS.txt`).
- Board: disposition comment on issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.

## Remaining work / decision

No further work on this branch. Do not repeat the v4 matrix or the 3-commit
review. The issue can stay OPEN until this disposition is accepted. Any future
cap work belongs to the later lineage's own predeclarations, not to a relabel
of this branch.
