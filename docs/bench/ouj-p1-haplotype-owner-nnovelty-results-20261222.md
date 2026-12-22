# OUJ P1 haplotype-owner round-budget results (2026-12-22)

Owner: `agent-45deUnxAETKy0EF5LoT4aS-exile` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration:
`docs/bench/ouj-p1-haplotype-owner-nnovelty-predecl-20261222.md` at
`8eed77640928d1d844814eda07d78b24c297cef1` (Otto-signed,
`verify-otto-commit` OK; sha256
`f0eaa75ab86006fb03eaaa653b11638237ddc5f18c14dc2435836f126ae96e40`).
Source for every arm: the split commit
`29c65cb0495840a21dc69221611ee99b684a1ae3`, parent
`ef5d5ac7f290eacb3ccac7060f905592eddb8724`. Implementation under test:
`559e97530d6c3f09f743d5a7a58c800375ffae52` on branch
`ouj-p1-haplotype-owner-nnovelty-20261222`.

This document records the predeclared round-budget stage. It reruns nothing
from the sealed A0/A1, ablation or pairwise-union experiments and changes no
gate, RAM rule, roster, denominator, default or MiCall byte.

## What ran

- Fidelity before any arm: the default build of this branch ran once over
  the 52 sealed roster cases and its FASTAs are byte-identical to the sealed
  A0 FASTAs, 52/52 (`evidence/equivalence/compare.out`, 0 mismatches).
- `R_N` (`haplotype-owner-novelty` with the round budget) and `R_NP` (the
  same plus `haplotype-owner-pool`) each ran the sealed 52-case roster
  twice: 208 native runs, empty child environment, ordinary invocation,
  native `--output` FASTA.
- The sealed A0 readback (sha256
  `16c3414ce3df42f044b57fb6c806a84577dc12ba65a349c5144d34e6018151e2`)
  was reused as the baseline, not rerun.

## Decision rule outcome

VOID checks all pass: 208/208 runs exited zero with output, 104/104
repetition pairs are byte-identical, all four controls are valid at A0
(0.9994-1.0000), every qualifying truth is present, and every manifest has
`score_model_revision = 2`.

| arm | components | safety | Rescue (of 3 severe wins) | class |
| --- | --- | --- | --- | --- |
| R_N | N' | **FAIL** | 3 (`equal_strains-s014` +0.1331, `complex_mixture-s000` +0.1325, `minority_30pct-s014` +0.1508) | **mixed** |
| R_NP | N'+P | **FAIL** | 3 (the same three) | **mixed** |

Every gain-owner is also a harm-owner, so the predeclared mapping fires
**rule 2: the round budget is not separable either, and the next question is
the residual-admission or downstream-selection mechanism, not another
count**.

The round budget did what the question asked for the large effects: all
three sealed severe wins are now rescued (N alone rescued one), and the
`complex_mixture-s010` and `-s013` regressions are exactly gone. One harm
remains, the same `complex_mixture-s003` case and `truth_0` as under N.

## Case deltas (changed cases only)

`A0_M` is the sealed default value; deltas are `M_X - M_0`.

| case | A0 M | R_N | R_NP |
| --- | ---: | ---: | ---: |
| equal_strains-s014 | 0.8018 | **+0.1331** | **+0.1331** |
| complex_mixture-s000 | 0.8540 | **+0.1325** | **+0.1325** |
| complex_mixture-s003 | 0.9587 | **-0.0172** | **-0.0172** |
| complex_mixture-s015 | 0.9781 | 0.0000 | +0.0156 |
| minority_30pct-s003 | 0.9904 | +0.0075 | +0.0075 |
| minority_30pct-s004 | 0.9406 | +0.0554 | +0.0554 |
| minority_30pct-s008 | 0.9892 | +0.0073 | +0.0073 |
| minority_30pct-s014 | 0.8435 | **+0.1508** | **+0.1508** |

All other roster cases have exactly zero case delta. Positive target-delta
sums: `R_N` 0.4867, `R_NP` 0.5023. `P` adds only the known
`complex_mixture-s015` +0.0156; it changes no rescue and no harm under the
round budget.

## Safety violations and per-truth changes

- `R_N` and `R_NP` case violation: `complex_mixture-s003` (-0.0172).
  Per-truth violation: `complex_mixture-s003/truth_0` (-0.0511); its
  `truth_1` improves +0.0314, so the case minimum hides a truth swap.
- No other per-truth delta is below -0.02. The smallest is
  `minority_30pct-s008/truth_0` (-0.0021).
- Rescues: `equal_strains-s014/truth_1` +0.1878,
  `complex_mixture-s000/truth_1` +0.1325 (`truth_0` +0.0108),
  `minority_30pct-s014/truth_1` +0.1508.

## Interpretation

H-ROUND is partly supported and the strict predicates are not passed. The
one-contig round budget removes two of the three N-owned case regressions
and converts all three sealed severe wins to rescues, while one case and one
truth still lose: `complex_mixture-s003`, where the single admitted
rearrangement trades `truth_1` up for `truth_0` down. The surviving harm is
therefore not a flood effect; it is what the one permitted admission does to
the later replacement.

Concrete next line of attack: `complex_mixture-s003` is a replacement loss,
and `haplotype-owner-loss-free` (L) is exactly the guard that refuses a pair
excluding the established contig when it loses placed read pairs. The next
arm should be the round budget plus L (`R_NL`) on the same sealed roster and
rule; if it still loses `truth_0`, the next step is to buffer a round's
candidates and admit the exception by owner-novelty quality instead of
first-come order.

## Validity and reproducibility

- Scorer pinned at `ef5d5ac7`: `benchmarks/expanded/score.py` sha256
  `95aad29c...`, `benchmarks/raw_multitruth_alignment.py` sha256
  `59d4ed55...`. Truth was opened only by the scorer after every run.
- The scorer ran under the workspace CI interpreter
  `/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python3`
  (Biopython 1.88, numpy 2.5.4), used read-only.
- The eight-case exploratory screen in the predeclaration reproduces the
  sealed `R_N` FASTAs exactly for all eight cases.

## Gates

`cargo fmt --all -- --check` PASS. `cargo test --release --locked`: default
282+53+13+6, `R_N` 284+53+13+6, `R_NP` 285+53+13+6, all 0 failed. CI clippy
deny set rc 0 for the default, `R_N` and `R_NP`.
`benchmarks/reference_isolation.py` PASS.

## Limits

Native assembly proxy only: no MiCall, no covered/uncovered final metric, no
qualification or QMET! claim. The roster is the sealed one, reused for
attribution, not an independent generalization test. The feature stays
default off in every arm; no merge, enablement, MiCall run, grant or campaign
write was made.

## Evidence

`/tmp/opencode/OUJ-victim-nnovelty-20261222/evidence` (authoritative,
`SHA256SUMS` verified): `predecl.md`, `COMMANDS.txt`, `run_cases.py`,
`score_arms.py`, `runs.json`, 208 per-arm FASTAs and stderr logs,
`readback.json`, `bin/` (exact default, `R_N` and `R_NP` binaries),
`equivalence/` (default fidelity) and `validation/` (fmt, tests, clippy,
reference isolation, score log).
