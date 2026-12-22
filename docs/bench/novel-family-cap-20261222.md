# Novel-family cap 3 -> 5 on the residual-admission line

Date: 2026-12-22 UTC. Base: `origin/maxloop/next` `527adccf`. Branch:
`agent/eSSmhk-T2y9-novel-cap5-20261222`.

- `4bb6342d` bounded residual admission: rank fresh residual contigs by
  read support, admit at most one per round, and call a candidate redundant
  only when a single existing path covers it at >=95%. Union coverage is
  not representation: a mosaic family can contain every k-mer of a genuine
  haplotype while no one path represents it.
- `62ab1a92` raises `MAX_NOVEL` from 3 to 5 in the read-backed novel-path
  collector.

Both changes are reference-blind: no case name, truth, reference or score
enters any decision. The `haplotype-owner-experiment` feature stays
default-off.

## Sealed full-cohort evidence (predecessor bundle)

`/tmp/opencode/8zckk-T2y9-20261222/artifact`, `SHA256SUMS` 16819 entries
(`sha256sum -c` exit 0); `PREDECLARATION.md` sha256 `89a15e00...`; arms
`b10e6404` (residual line) and `316664fa` (cap 5), both ancestry-checked;
independent review in `artifact/review-sealed.json`.

On all 464 frozen synthetic cases, sealed predeclaration verdict GO (all
eight predicates): R0 `a9a92361` -> R1 -> R3. Mean per-case minimum
0.870983 -> 0.873437 -> 0.873547; cases below 0.90 81 -> 78 -> 78. R3 vs
R1: exactly one metric change, `complex_mixture-s003` 0.9415 -> 0.9926,
zero regressions, 463 exactly unchanged. R3 vs R0: 7 improved, 1 regressed
(`minority_30pct-s010`, -0.0014), 19 changed FASTA.

## Re-verification on the current base

Sealed own predeclaration `PREDECLARATION.md` sha256
`638d0b891cf3a67e3e8013a152bca034831565484bbd44394cd5e8b26161b0bc` (plus
`PREDECLARATION-AMENDMENT.md` for scoring-environment faults only; no
assembly was rerun). Arms: base `527adccf` binary `728e0782...`, cap branch
`62ab1a92` binary `7370bbcf...`; both release builds, 464 x 2 assemblies
exit 0 (max wall 7.4 s), every case scored with the unchanged evaluator
`59d4ed55...`.

- Base outputs are byte-identical to the sealed R0 outputs on 464/464
  cases, and cap outputs are byte-identical to the sealed R3 outputs on
  464/464 cases.
- Mean per-case minimum 0.870983 -> 0.873547; sum 404.136331 -> 405.326013;
  below 0.90: 81 -> 78. These reproduce the sealed R0 -> R3 table exactly.
- Target `complex_mixture-s003`: 0.9587 -> 0.9926. Residual win
  `equal_strains-s014`: 0.6489 -> 0.9349. The one regression remains
  `minority_30pct-s010`: 0.9943 -> 0.9929.
- 19 cases change output FASTA; all 19 cap repeats and the `s003` base
  repeat are byte-identical.

Verdict under the sealed own predicates: **NO-GO**, solely on the stricter
per-truth predicate G2b against the *base* (the sealed predecessor's G2b was
against R1, not R0). One truth drops by more than 0.005:
`minority_30pct-s008` truth_0 0.9985 -> 0.9921 (-0.0064), while that case's
minimum *improves* 0.9892 -> 0.9918. All other predicates pass (execution,
no new sub-0.90, no minimum drop > 0.005, target, residual win, net,
base output identity, determinism). Against R1, the cap portion has zero
per-truth regressions; this trade belongs to the residual-admission change.

## Validation

`cargo fmt --all -- --check` clean; `cargo test --locked --all-targets`
291 + 53 + 13 + 6 pass; the CI clippy set passes; `reference_isolation.py`
PASS. The sealed predecessor commits did not pass fmt or the test build as
sealed; this branch carries the test-import, unused-import and formatting
fixes, which are test-only or no-op for the release binary.

## Limits

Native proxy only: no MiCall, no integrated campaign, no QA0/QA+/QMET!
claim, no RAM or instruction metric. Five is a bounded probe, not an
optimality derivation. The residual line overlaps the in-progress
`haplotype-owner-experiment` direction of `docs/bench/ouj-p1-residual-owner-predecl-20261222.md`;
that work is feature-gated and separate, and this branch does not touch it.
No frozen data, gate, roster, threshold, MiCall, image or shared checkout is
changed. The parent issue stays open.
