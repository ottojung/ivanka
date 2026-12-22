# OUJ P1 residual-owner haplotype pair experiment - 2026-12-22

Owner: `agent-2a64cuUM1G9w8v9EHpqgRk-potent`, host `marceline-dev`
(verified). Repository <https://github.com/ottojung/ivanka.git>. Branch
`qmet/2a64cuUM-ouj-p1-assembly-20261222`, based on the sealed predecessor
`qmet/6pnxGbz4-ouj-p1-native-20261222` `775a9fa9`, whose parent is
`origin/maxloop/next` `9fec15c1`.

Predeclaration: `docs/bench/ouj-p1-residual-owner-predecl-20261222.md` at
commit `83a525998c3ec24fe22ead9769eb8ea8b308eecd`, committed with the
default-off feature before any sealed arm ran.

## Decision

**GO** under the predeclared rule. On `complex_mixture-s000` the assembly
`M` rises from **0.8540** to **0.9866** (+0.1325), all four controls are
byte-identical between arms, the held-out related mixture does not regress,
and every arm is deterministic (2/2 byte-identical repetitions).

## Experiment

`A0` is the same source commit with default features. `A1` is the same
commit with `--features haplotype-owner-experiment`. Both use ordinary
invocation with an empty child environment, 150-nt synthetic paired reads,
and native `--output` FASTA. Truth is opened only by the post-assembly
scorer.

`M` is `min_t fraction` over the qualifying truths (nominal abundance
>= 0.15) from `benchmarks.expanded.score.score_sequences`
(`score_model_revision = 2`; local +1/-1/-2/-1). The raw exclusive
`raw_multitruth_exclusive_alignment_v1` value is reported descriptively.

| case | role | A0 M | A1 M | A0 raw | A1 raw | A1 contigs |
|---|---|---:|---:|---:|---:|---|
| complex_mixture-s000 | primary | 0.8540 | **0.9866** | 0.6717 | **0.9866** | 10138, 9644 |
| clonal-s000 | clonal control | 0.9998 | 0.9998 | 0.9998 | 0.9998 | 9649 |
| clonal-s011 | clonal control | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 10155 |
| discordant_pairs-s000 | phase-negative control | 0.9990 | 0.9990 | 0.9990 | 0.9990 | 9641 |
| discordant_pairs-s011 | phase-negative control | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 10155 |
| complex_mixture-s005 | held-out guard | 0.9953 | 0.9953 | 0.9953 | 0.9953 | 9594, 9634 |

Primary per truth: A0 `truth_0` 0.9888 / `truth_1` 0.8540; A1 `truth_0`
0.9996 / `truth_1` 0.9866. At the sealed `49807814` source the weak truth
was `truth_0`; the identity is source-dependent, so the predeclaration fixed
both truths and the sealed `M` predicate.

All four controls produce byte-identical FASTA in both arms. The held-out
case keeps `M` and the raw score but drops one near-copy contig (9615), so
its contig set is not byte-identical (3 -> 2 contigs); this is disclosed,
and it is the only changed output besides the primary.

## Determinism and default identity

Every arm/case combination was run twice: 12/12 pairs are byte-identical
(FASTA and exit status; stderr digests are in `readback.json`).

The default build of this branch was also compared with a build of the
unmodified base source `775a9fa9`: all six case FASTAs are byte-identical,
so the feature code changes no default behaviour.

## Validation

- `cargo fmt --all -- --check` PASS.
- `cargo test --release --locked` PASS 281 + 53 + 13 + 6, 0 failed.
- `cargo test --release --locked --features haplotype-owner-experiment`
  PASS 283 + 53 + 13 + 6, 0 failed (the two feature-only tests cover
  per-owner residual novelty and residual pool admission; the pair test
  asserts both feature settings).
- `python benchmarks/reference_isolation.py` PASS.
- `verify-otto-commit --repo . 83a52599` OK.

## Interpretation

At the current source the second qualifying haplotype of this related
mixture exists in residual-pass candidates but was previously invisible to
the haplotype-pair reservoir: the union-based novelty rule judged it
redundant against the combined emitted contigs, and the pair search
preferred a pair with slightly larger read-mask union that discarded
established read pairs. With evidence attributed to one owned path
(single-owner novelty, residual entries in the pool, loss-free replacement)
the assembly emits a second contig covering `truth_1` at 0.9866 while the
first stays at 0.9996 on `truth_0`.

## Limits

- Native assembly proxy only: no MiCall, no covered/uncovered final metric,
  no qualification or QMET! claim.
- The primary outcome was observed during exploratory diagnosis before the
  predeclaration and is disclosed there; the controls, held-out case and
  determinism were first run with the feature after the declaration.
- One related-mixture primary and one held-out case; other families are
  not measured here.
- The feature is default off and is not merged or enabled.

## Evidence

`/tmp/opencode/2a64cuUM-ouj-p1-20261222/evidence/` with the `/workspace`
mirror `/workspace/2a64cuUM-ouj-p1-20261222-evidence/`: `REPORT.md`,
`predecl.md`, `COMMANDS.txt`, `score.py`, `readback.json`, `bin/` exact
binaries, `runs/` per-arm FASTA and stderr logs, `SHA256SUMS`.
