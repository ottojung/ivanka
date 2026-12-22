# OUJ P1 haplotype-owner pairwise-union results (2026-12-22)

Owner: `agent-exUbDhJAyU5A0ocllIJ8tl-phoenix` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration:
`docs/bench/ouj-p1-haplotype-owner-pairwise-unions-predecl-20261222.md` at
`b4fd05e0` (Otto-signed, `verify-otto-commit` OK; sha256
`d7fa00f2e2a5cddef67385475749b7cd4a303f642a47ba7be73fa7e0586a0a5b`).
Source for every arm: the split commit
`29c65cb0495840a21dc69221611ee99b684a1ae3`, parent
`ef5d5ac7f290eacb3ccac7060f905592eddb8724`.

This document records the predeclared pairwise-union stage (rule 3 of the
ablation). It reruns nothing from the sealed A0/A1 experiment and changes no
gate, RAM rule, roster, denominator, default or MiCall byte.

## What ran

- Split fidelity before any new arm: the default and the full union from the
  split commit ran once over the 52 sealed roster cases; their FASTAs are
  byte-identical to the sealed A0 (`off`) and A1 (`on`) arms, 52/52 each
  (`evidence/equivalence/compare.out`, 0 mismatches).
- `U_NP` (N+P), `U_NL` (N+L) and `U_PL` (P+L) each ran the sealed 52-case
  roster twice: 312 native runs, empty child environment, ordinary
  invocation, native `--output` FASTA.
- The sealed A0 readback (sha256
  `16c3414ce3df42f044b57fb6c806a84577dc12ba65a349c5144d34e6018151e2`)
  was reused as the baseline, not rerun.

## Decision rule outcome

VOID checks all pass: 312/312 runs exited zero with output, 156/156
repetition pairs are byte-identical, all four controls are valid at A0
(0.9994-1.0000), every qualifying truth is present, and every manifest has
`score_model_revision = 2`.

| arm | components | safety | Rescue (of 3 severe wins) | class |
| --- | --- | --- | --- | --- |
| U_NP | N+P | **FAIL** | 2 (`equal_strains-s014` +0.1331, `minority_30pct-s014` +0.1508) | **mixed** |
| U_NL | N+L | **FAIL** | 2 (`complex_mixture-s000` +0.1055, `minority_30pct-s014` +0.1508) | **mixed** |
| U_PL | P+L | pass | 1 (`complex_mixture-s000` +0.1055) | neutral |

Both gain-owners are also harm-owners, so the predeclared mapping fires
**rule 2: the bundle is not separable at the pairwise level**. `U_PL` is the
only safe pair, but it reaches only one rescue, exactly as P alone and L
alone do. The H-PAIR question is answered in the "no safe pair" direction:
no pairwise union separates gain from harm.

## Rescue ownership

`A0_M` is the sealed default value; deltas are `M_X - M_0`. Single-component
columns are the sealed ablation arms.

| severe win | A0 M | A1 (N+P+L) | A2 (N) | A3 (P) | A4 (L) | U_NP | U_NL | U_PL |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| equal_strains-s014 | 0.8018 | +0.1331 | 0.0000 | 0.0000 | 0.0000 | **+0.1331** | 0.0000 | 0.0000 |
| complex_mixture-s000 | 0.8540 | +0.1325 | 0.0000 | +0.1055 | +0.1055 | -0.0037 | **+0.1055** | **+0.1055** |
| minority_30pct-s014 | 0.8435 | +0.1508 | +0.1508 | 0.0000 | 0.0000 | **+0.1508** | **+0.1508** | 0.0000 |

Attribution:

- `minority_30pct-s014` is **N-owned**: every arm containing N rescues it
  (+0.1508) and no arm without N does.
- `equal_strains-s014` is an **N x P interaction**: only `U_NP` rescues it;
  N alone, P alone, `U_NL` and `U_PL` are all exactly unchanged.
- `complex_mixture-s000` is **P- or L-owned**, and **N cancels it only in the
  presence of P**: P alone, L alone, `U_NL` and `U_PL` all give +0.1055,
  while `U_NP` gives -0.0037. The `U_NP` case value hides a truth swap:
  `truth_1` improves 0.8540 -> 0.9866 (+0.1326) while `truth_0` regresses
  0.9888 -> 0.8503 (-0.1385), so the minimum barely moves.

## Case deltas (changed cases only)

| case | A0 M | U_NP | U_NL | U_PL |
| --- | ---: | ---: | ---: | ---: |
| equal_strains-s014 | 0.8018 | **+0.1331** | 0.0000 | 0.0000 |
| complex_mixture-s000 | 0.8540 | -0.0037 | **+0.1055** | **+0.1055** |
| complex_mixture-s003 | 0.9587 | **-0.0172** | **-0.0172** | 0.0000 |
| complex_mixture-s007 | 0.9965 | 0.0000 | **-0.0154** | -0.0004 |
| complex_mixture-s010 | 0.8989 | **-0.0265** | **-0.0265** | 0.0000 |
| complex_mixture-s013 | 0.9310 | **-0.0274** | **-0.0274** | 0.0000 |
| complex_mixture-s015 | 0.9781 | +0.0156 | +0.0156 | +0.0156 |
| minority_30pct-s003 | 0.9904 | +0.0075 | +0.0075 | 0.0000 |
| minority_30pct-s004 | 0.9406 | +0.0051 | +0.0051 | 0.0000 |
| minority_30pct-s008 | 0.9892 | +0.0073 | +0.0073 | 0.0000 |
| minority_30pct-s010 | 0.9943 | -0.0014 | -0.0014 | 0.0000 |
| minority_30pct-s014 | 0.8435 | **+0.1508** | **+0.1508** | 0.0000 |

All other roster cases have exactly zero case delta. Changed FASTAs versus
A0: `U_NP` 19/52, `U_NL` 19/52, `U_PL` 3/52 (many changes are score-neutral).

## Safety violations and per-truth changes

- `U_NP` case violations: `complex_mixture-s003` (-0.0172), `-s010`
  (-0.0265), `-s013` (-0.0274). Per-truth: `complex_mixture-s000/truth_0`
  (-0.1385), `complex_mixture-s003/truth_0` (-0.0511),
  `complex_mixture-s010/truth_1` (-0.0265),
  `complex_mixture-s013/truth_1` (-0.0274),
  `minority_30pct-s004/truth_0` (-0.0479).
- `U_NL` case violations: `complex_mixture-s003` (-0.0172), `-s007`
  (-0.0154), `-s010` (-0.0265), `-s013` (-0.0274). Per-truth:
  `complex_mixture-s003/truth_0` (-0.0511),
  `complex_mixture-s010/truth_1` (-0.0265),
  `complex_mixture-s013/truth_1` (-0.0274),
  `minority_30pct-s004/truth_0` (-0.0479).
- `U_PL` has no safety violation.

The `complex_mixture-s003/-s010/-s013` case regressions and the
`minority_30pct-s004/truth_0` regression appear in every arm containing N and
in no arm without N: the harm is **N-owned**, matching A2. The
`complex_mixture-s007` regression appears only in `U_NL` (N x L). The
`complex_mixture-s000/truth_0` regression appears only in `U_NP` (N x P).
Positive target-delta sums: `U_NP` 0.3194, `U_NL` 0.2918, `U_PL` 0.1211.

## Interpretation

The three rescues have three different owners: N for `minority_30pct-s014`,
N+P for `equal_strains-s014`, and P or L for `complex_mixture-s000`. The
regressions are dominated by N, and adding P or L does not remove them. No
pair is a safe gain-owner. The next question is a redesign of the N novelty
admission that retains the N rescues (`minority_30pct-s014` and, with P,
`equal_strains-s014`) while removing the N-owned `complex_mixture`
regressions; `P+L` is the safe fallback but reproduces only the rescue that P
alone and L alone already have.

## Validity and reproducibility

- Scorer pinned at `ef5d5ac7`: `benchmarks/expanded/score.py` sha256
  `95aad29c...`, `benchmarks/raw_multitruth_alignment.py` sha256
  `59d4ed55...`. Truth was opened only by the scorer after every run.
- The scorer ran under the workspace CI interpreter
  `/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python3`
  (Biopython 1.88, numpy 2.5.4), used read-only; the system `python3` lacks
  Biopython.
- Split fidelity: 52/52 default versus sealed A0 and 52/52 union versus
  sealed A1, byte-identical.

## Gates

`cargo fmt --all -- --check` PASS. `cargo test --release --locked`: default
282+53+13+6, `U_NP` 284+53+13+6, `U_NL` 283+53+13+6, `U_PL` 283+53+13+6,
all 0 failed. CI clippy deny set rc 0 for the default and each pairwise
union. `benchmarks/reference_isolation.py` PASS.

## Limits

Native assembly proxy only: no MiCall, no covered/uncovered final metric, no
qualification or QMET! claim. The roster is the sealed one, reused for
attribution, not an independent generalization test. The feature stays
default off in every arm; no merge, enablement, MiCall run, grant or campaign
write was made.

## Evidence

`/tmp/opencode/OUJ-victim-pairwise-unions-20261222/evidence` (authoritative,
`SHA256SUMS` verified): `predecl.md`, `COMMANDS.txt`, `run_cases.py`,
`run_unions.py`, `compare_equiv.py`, `score_unions.py`, `runs.jsonl`, 312
per-arm FASTAs and stderr logs, `readback.json` (sha256
`4d37a111faa2394af91beaf5be75a054404184cba7ab743254586787ac561d1c`),
`bin/` (exact default, union and pairwise binaries), `equivalence/` (split
fidelity) and `validation/` (fmt, tests, clippy, reference isolation, run and
score logs).
