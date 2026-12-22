# OUJ P1 haplotype-owner generalization experiment - 2026-12-22

Owner: `agent-WeACrv6NMC6XUwMsFUSdVQ-myxo` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified). Repository <https://github.com/ottojung/ivanka.git>.
Branch `ouj-p1-haplotype-owner-generalization-20261222`, started from
`origin/maxloop/next` `ef5d5ac7f290eacb3ccac7060f905592eddb8724`.

Predeclaration: `docs/bench/ouj-p1-haplotype-owner-generalization-predecl-20261222.md`
at commit `c81dc9dacb85fd303b95bf8f25a9894486d88174`, Otto-signed and pushed
before any feature-on arm ran.

## Decision

**NO-GO** under the predeclared rule. The `haplotype-owner-experiment`
feature stays default off, and no enablement change is proposed.

The feature does generalize partially: it raises the per-truth minimum on
three severe cases - equal_strains-s014 +0.1331, complex_mixture-s000
+0.1325 and minority_30pct-s014 +0.1508 - and improves four more cases
marginally. But it also lowers four cases by more than 0.01, lowers four
individual qualifying truths by more than 0.02, and misses the breadth,
depth and weak-rescue thresholds. A feature that trades one haplotype for
another is not safe as a default.

## Experiment

`A0` = `ef5d5ac7` with default features; `A1` = the same commit with
`--features haplotype-owner-experiment`. Ordinary invocation, empty child
environment, 150-nt synthetic paired reads, native `--output` FASTA, no
seeds. Each arm/case ran twice (208 runs total, 52 cases = 48 held-out
targets + 4 fresh controls). None of the cases appeared in the prior
decision roster.

The evaluator is the repository scorer at `ef5d5ac7`
(`benchmarks.expanded.score.score_sequences`, `score_model_revision = 2`,
`M = min_t fraction` over truths with nominal abundance >= 0.15). Truth was
opened only after all assembly runs finished.

## Changed cases

Only rows with a nonzero `M` delta are shown; the other 36 targets and all
four controls have delta 0. Full per-truth readback: `readback.json` in the
evidence bundle.

| case | A0 M | A1 M | delta | per truth (A0 -> A1) |
|---|---:|---:|---:|---|
| equal_strains-s014 | 0.8018 | 0.9349 | +0.1331 | truth_0 0.9349->0.9349; truth_1 0.8018->0.9649 |
| complex_mixture-s000 | 0.8540 | 0.9866 | +0.1325 | truth_0 0.9888->0.9996; truth_1 0.8540->0.9866 |
| complex_mixture-s003 | 0.9587 | 0.9415 | -0.0172 | truth_0 0.9926->0.9415; truth_1 0.9587->0.9954 |
| complex_mixture-s007 | 0.9965 | 0.9811 | -0.0154 | truth_0 0.9998->0.9877; truth_1 0.9965->0.9811 |
| complex_mixture-s010 | 0.8989 | 0.8725 | -0.0265 | truth_0 0.9035->0.9035; truth_1 0.8989->0.8725 |
| complex_mixture-s013 | 0.9310 | 0.9036 | -0.0274 | truth_0 0.9993->0.9993; truth_1 0.9310->0.9036 |
| complex_mixture-s015 | 0.9781 | 0.9938 | +0.0156 | truth_0 0.9823->0.9979; truth_1 0.9781->0.9938 |
| minority_30pct-s003 | 0.9904 | 0.9978 | +0.0075 | truth_0 0.9999->0.9999; truth_1 0.9904->0.9978 |
| minority_30pct-s004 | 0.9406 | 0.9457 | +0.0051 | truth_0 0.9993->0.9514; truth_1 0.9406->0.9457 |
| minority_30pct-s008 | 0.9892 | 0.9965 | +0.0073 | truth_0 0.9985->0.9965; truth_1 0.9892->0.9990 |
| minority_30pct-s010 | 0.9943 | 0.9929 | -0.0014 | truth_0 0.9943->0.9995; truth_1 0.9947->0.9929 |
| minority_30pct-s014 | 0.8435 | 0.9943 | +0.1508 | truth_0 0.9982->0.9982; truth_1 0.8435->0.9943 |

Nineteen of 52 cases produce different FASTA between the arms (33 are
byte-identical). The largest structural change is complex_mixture-s010,
whose contigs go from five (9177, 9110, 1542, 9645, 7055) to two
(9177, 2762), with the weak truth falling 0.8989 -> 0.8725.

## Gate evaluation

- G1 safety - **FAIL**. Case deltas below -0.01: complex_mixture-s003
  -0.0172, complex_mixture-s007 -0.0154, complex_mixture-s010 -0.0265,
  complex_mixture-s013 -0.0274. Per-truth deltas below -0.02:
  complex_mixture-s003 truth_0 -0.0511, complex_mixture-s010 truth_1 -0.0265,
  complex_mixture-s013 truth_1 -0.0274, minority_30pct-s004 truth_0 -0.0479.
- G2 breadth - **FAIL**. Four improved targets (equal_strains 1,
  complex_mixture 2, minority_30pct 1) against 12 required, with at least 2
  per family required.
- G3 depth - **FAIL**. Sum of positive target deltas 0.4520 against 0.60
  required (sum of negative deltas -0.0878).
- G4 weak rescue - **FAIL**. Three weak cases improved against 5 required;
  the severe-to-0.90 half passes (3 of the 5 severe cases reach 0.90:
  equal_strains-s014, complex_mixture-s000, minority_30pct-s014).

The four controls are valid at A0 (0.9994-1.0000) and unchanged at A1.

## Determinism

Every arm/case ran twice: 104/104 repetition pairs are byte-identical
(FASTA and exit status). No run exited nonzero.

## Validation at the predeclaration commit

- `cargo fmt --all -- --check`: PASS.
- `cargo test --release --locked`: 282 + 53 + 13 + 6 passed, 0 failed.
- `cargo test --release --locked --features haplotype-owner-experiment`:
  284 + 53 + 13 + 6 passed, 0 failed.
- CI clippy deny set (`-D correctness -D suspicious -D perf -D complexity`):
  rc 0 under both feature settings.
- `python3 benchmarks/reference_isolation.py`: PASS.
- `verify-otto-commit --repo . c81dc9da`: OK.

## Interpretation

The residual-owner mechanism is real but not uniformly safe. It recovers a
missing second haplotype when residual evidence is being suppressed by the
union-novelty rule (three severe cases, +0.13 to +0.15), yet on other
mixtures it admits or replaces contigs in a way that loses the previously
established haplotype. The equal-strain family changed in only 1 of 16
cases, so this experiment provides no evidence of broad equal-strain
benefit.

The feature remains an opt-in experiment; the default stays off. A future
proposal would need a mechanism that preserves the established haplotype
while admitting residual evidence, and a fresh predeclared test.

## Limits

- Native assembly proxy only: no MiCall, no covered/uncovered final metric,
  no qualification or QMET! claim.
- One source commit and one synthetic cohort; the A0 arm was read
  exploratorily before the declaration (disclosed there), never A1.
- The feature is not enabled or merged by this document.

## Evidence

`/tmp/opencode/OUJ-WeACrv6N-20261222/evidence/` (authoritative) with a
`/workspace` mirror when the shared store keeps it: `REPORT.md`,
`predecl.md`, `COMMANDS.txt`, `score.py`, `run_arms.py`, `runs.jsonl`,
`readback.json`, per-arm FASTAs and stderr logs, exact binaries,
`SEAL-before-arms.txt`, validation logs and `SHA256SUMS`.
