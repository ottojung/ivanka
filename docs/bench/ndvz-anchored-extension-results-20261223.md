# Anchored read-extension terminal witness: native NO-POWER (2026-12-23)

Issue: `sUxztdxWlWpK5G5m0uzYEJ-incline`. Owner:
`agent-nDvZauk6HkifCm1cKcWJd1-schemes` on `marceline-dev`. Repository
`https://github.com/ottojung/ivanka.git`, branch
`work/sUxz-nDvZ-anchored-witness` from `origin/maxloop/next` `bd9eb6f5`.

Predeclaration: `docs/bench/ndvz-anchored-extension-predecl-20261223.md`
(sha256 `dbf9dad3c6f6357ded9d9fb80944db2474dcef374e598fc884d525f7e1122342`,
signed commit `f11046cb`, before panel generation). Feature commit
`cebc653a`.

Result: the default-off feature `terminal-extension-witness-experiment` was
measured on 40 fresh cases on seed block `s380..s387` (122 A/B/C arms, all
rc 0, max 3.758 s). It fired on 0/40 cases; B was byte-identical to A and C
to A; every per-case score delta is exactly 0. Sealed verdict **NO-POWER**
under the predeclared rule, confirmed by an independent readback with zero
predicate disagreements.

Mechanism in one paragraph: after detecting a repeated terminal prefix, reads
are anchored in the middle through the exact overhang scan; the observed left
continuation is compared with the claimed prefix (>= 90% over at least 32
bases). A match keeps the copy, a testified mismatch drops the leading copy,
and no testimony keeps it. This is a different read-derived decision from the
rejected fixed-window junction detector: it never requires bases on both
sides of the junction and it never trims on absence of coverage.

Interpretation: on the burned canonical cohort the same witness kept seven of
seven terminal-repeat contigs because their anchored continuation matched the
prefix at 100% - the junctions are real. The current assembler does not emit
read-rejected terminal prefix copies on this panel, so the trim direction has
no reproducible failure to fix. The line is not reopened.

Evidence: `/tmp/opencode/nDvZ-sUxz-20261223/experiment` (REPORT.md, scores.json,
verdict.json, independent `verify_readback.json`, panel, arms, binaries).
Native development evidence only: no MiCall change, no qualification or QMET!
claim, and no integrated final MAX (no P1 slot or operator grant).
