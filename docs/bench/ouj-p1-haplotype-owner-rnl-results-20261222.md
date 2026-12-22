# OUJ P1 haplotype-owner R_NL results (2026-12-22)

Owner: `agent-JnCPqKJvWpZoQ293B4pN7R-observer` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration:
`docs/bench/ouj-p1-haplotype-owner-rnl-predecl-20261222.md` at
`802b64b21edcd4e2a9244228122cc7ec7d668430` (Otto-signed,
`verify-otto-commit` OK; pushed before any arm). Arm source:
`a9390af26d6a3cc612b620a62bf1eb4581e83466`. `R_NL` enables
`haplotype-owner-novelty` (one-contig round budget) and
`haplotype-owner-loss-free`.

This document records the predeclared `R_NL` stage. It reruns nothing from
the sealed A0/A1, ablation, pairwise-union or round-budget experiments and
changes no gate, RAM rule, roster, denominator, default or MiCall byte.

## What ran

- Fresh panel: `s016..s031`, the documented stride-16 development block
  (48 targets: all 16 `equal_strains`, `complex_mixture`, `minority_30pct`;
  controls `clonal-s016`, `clonal-s021`, `discordant_pairs-s016`,
  `discordant_pairs-s021`). Every manifest was truth-validated; no input
  file is byte-identical to its `s000..s015` parent.
- `A0` default and `R_NL` each ran the 52 fresh cases twice: 208 native
  runs, empty child environment, ordinary invocation, native FASTA.
- No prior FASTA was reused; the panel is new.

## Decision rule outcome

VOID checks all pass: 208/208 runs exited zero with output, 104/104
repetition pairs are byte-identical, all four controls are valid at A0
(0.9996-1.0000), every qualifying truth is present, and every manifest has
`score_model_revision = 2`.

The severe set, fixed by A0 alone before `R_NL` was scored (three lowest
A0 target cases), was `minority_30pct-s024` (0.8279), `equal_strains-s023`
(0.8356) and `minority_30pct-s019` (0.8396).

| arm | components | safety | Rescue (of 3) | class |
| --- | --- | --- | --- | --- |
| R_NL | N round budget + L | **FAIL** | 1 (`equal_strains-s023` +0.1363) | **harm-owner** |

`Rescue_NL = 1 < 2`, so the predeclared mapping fires **rule 3: the
round-budget rescues do not generalize to the fresh block; the next question
is which admission each sealed rescue needed, not another count**. The arm
is also a harm-owner (per-truth safety), so `R_NQ` - predeclared only for
mapping 2 - is not licensed and was not run.

## Case deltas (changed cases only)

`A0 M` is this panel's default value; deltas are `M_NL - M_0`.

| case | A0 M | delta |
| --- | ---: | ---: |
| complex_mixture-s018 | 0.9498 | +0.0456 |
| complex_mixture-s019 | 0.9821 | **-0.0308** |
| complex_mixture-s028 | 0.9511 | +0.0434 |
| equal_strains-s019 | 0.9963 | +0.0013 |
| equal_strains-s021 | 0.9176 | +0.0365 |
| equal_strains-s023 | 0.8356 | **+0.1363** |
| minority_30pct-s017 | 0.9948 | -0.0007 |
| minority_30pct-s020 | 0.9501 | +0.0079 |
| minority_30pct-s023 | 0.8594 | **+0.1118** |
| minority_30pct-s027 | 0.9608 | -0.0040 |
| minority_30pct-s031 | 0.8967 | **+0.0989** |

All other target cases, and all controls, have exactly zero case delta.
Positive target-delta sum: 0.4816. Three further target cases gain at least
+0.04, so the arm is not inert; it simply does not reproduce the sealed
rescue set.

## Safety violations and per-truth changes

- Case violation: `complex_mixture-s019` (-0.0308), entirely
  `truth_1` (0.9821 -> 0.9514); its `truth_0` changes -0.0051.
- Per-truth violations below -0.02: `complex_mixture-s019/truth_1`
  -0.0308, `minority_30pct-s020/truth_0` -0.0302, `minority_30pct-s027/truth_0`
  -0.0309.
- Severe-set per-truth: `equal_strains-s023` gains +0.1363 on `truth_0`
  and +0.0014 on `truth_1`; `minority_30pct-s024` and
  `minority_30pct-s019` are exactly unchanged.

## Interpretation

H-NL is **not supported** on the fresh block. The one-contig round budget
plus the loss-free guard produced several large wins, including one of the
three severe cases, but it lost truth at three cases and rescued only one
severe case. The sealed round-budget rescue set (`equal_strains-s014`,
`complex_mixture-s000`, `minority_30pct-s014`) did not reproduce at fresh
seeds; this is consistent with the sealed rule 2 warning that the round
budget is not separable, and it does not establish that the earlier sealed
verdicts were wrong on their own roster.

The concrete next question, per the predeclared mapping, is admission
attribution: for each large win and each per-truth loss, trace which
residual admission or replacement produced it (a diagnostic, not a new
arm). Only if that trace names a single mechanism would a further distinct
arm be justified. `P+L` remains the safe but low-rescue fallback from the
sealed pairwise stage.

## Validity and reproducibility

- Scorer pinned at this source: `benchmarks/expanded/score.py` sha256
  `95aad29c...`, `benchmarks/raw_multitruth_alignment.py` sha256
  `59d4ed55...`. Truth was opened only by the scorer after every run.
- The scorer ran under the workspace CI interpreter
  `/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python3`
  (Biopython 1.88, numpy 2.5.4), used read-only.

## Gates

`cargo fmt --all -- --check` PASS. `cargo test --release --locked`: default
282+53+13+6, `R_NL` 284+53+13+6, all 0 failed. CI clippy deny set rc 0 for
the default and `R_NL`. `benchmarks/reference_isolation.py` PASS.

## Limits

Native assembly proxy only: no MiCall, no covered/uncovered final metric, no
qualification or QMET! claim. The panel is a fresh seed block of the same
generator and families, not a fully independent cohort design. The feature
stays default off; no merge, enablement, MiCall run, grant or campaign write
was made.

## Evidence

`/tmp/opencode/JnCP-OUJ-R_NL-20261222/evidence` (authoritative,
`SHA256SUMS` verified): `predecl.md`, `results.md`, `REPORT.md`,
`COMMANDS.txt`, `run_cases.py`, `score_arms.py`, `panel/fresh-panel-cases.json`,
208 per-arm FASTAs and stderr logs, `readback.json`, `bin/` (exact default
and `R_NL` binaries) and `validation/` (fmt, tests, clippy, reference
isolation, score log).
