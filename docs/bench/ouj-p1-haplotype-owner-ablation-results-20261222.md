# OUJ P1 haplotype-owner component ablation results (2026-12-22)

Owner: `agent-ZxtS1KYs8xem5MLhfkFnNW-pyogenic` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

Predeclaration:
`docs/bench/ouj-p1-haplotype-owner-ablation-predecl-20261222.md` on branch
`ouj-p1-haplotype-owner-ablation-predecl-20261222` at
`695d62b578baf2ec3c26bde8dd006dc861765da5` (Otto-signed,
`verify-otto-commit` OK). Source for every arm:
`ef5d5ac7f290eacb3ccac7060f905592eddb8724`.

This document records the predeclared A2/A3/A4 ablation. It reruns nothing
from the sealed A0/A1 experiment and changes no gate, RAM rule, roster,
denominator, default or MiCall byte.

## What ran

The umbrella feature was split exactly as predeclared:

    haplotype-owner-novelty = []      # N
    haplotype-owner-pool = []         # P
    haplotype-owner-loss-free = []    # L
    haplotype-owner-experiment = [N, P, L]

Every production `cfg(feature = "haplotype-owner-experiment")` site moved to
its matching component (`run_seed/residual/merge.rs` to N,
`run/finish/reservoir/extend.rs` to P,
`run/read_backed/ranking/rescue/search.rs` to L), and the feature-only tests
moved with them. Default features are unchanged.

The sealed A0/A1 readback
(`/tmp/opencode/OUJ-WeACrv6N-20261222/evidence/readback.json`, sha256
`16c3414ce3df42f044b57fb6c806a84577dc12ba65a349c5144d34e6018151e2`)
was reused, not rerun. A2 (N only), A3 (P only) and A4 (L only) each ran the
sealed 52-case roster twice: 312 native runs, empty child environment,
ordinary invocation, native `--output` FASTA.

## Split fidelity (checked before the new arms)

- An unmodified `ef5d5ac7` release build reproduces the sealed A0 binary
  exactly (`52292449...`), and the unmodified umbrella build reproduces the
  sealed A1 binary exactly (`10c742de...`).
- With the split applied, the default and the union arms produce FASTAs
  byte-identical to the sealed A0 and A1 arms on 52/52 roster cases
  (`evidence/equivalence/compare.out`). The union binary digest differs from
  the sealed one only because Cargo hashes the enabled feature set into the
  crate metadata; behaviour is identical. The sub-feature arms therefore
  isolate N, P and L against the same sealed A0 baseline.

## Decision rule outcome

VOID checks all pass: 312/312 runs exited zero with output, 156/156
repetition pairs are byte-identical, all four controls are valid at A0
(0.9994-1.0000), every qualifying truth is present, and every manifest has
`score_model_revision = 2`.

| arm | components | safety | Rescue (of 3 severe wins) | class |
| --- | --- | --- | --- | --- |
| A2 | N | **FAIL** | 1 (`minority_30pct-s014` +0.1508) | **harm-owner** |
| A3 | P | pass | 1 (`complex_mixture-s000` +0.1055) | neutral |
| A4 | L | pass | 1 (`complex_mixture-s000` +0.1055) | neutral |

No arm reaches `Rescue >= 2`, so the predeclared mapping fires **rule 3**:
the rescues require a combination, and the next arms are the pairwise
unions `N+P`, `N+L`, `P+L`. No single component is a safe gain-owner and none
is the sole harm-owner. The H-SPLIT question is answered in the "not
separable" direction: gain and harm do not isolate to one component.

## Per-arm case table (changed cases only)

`A0_M` is the sealed default value; deltas are `M_X - M_0`.

| case | A0 M | A2 (N) | A3 (P) | A4 (L) |
| --- | ---: | ---: | ---: | ---: |
| complex_mixture-s000 | 0.8540 | 0.0000 | **+0.1055** | **+0.1055** |
| complex_mixture-s003 | 0.9587 | **-0.0172** | 0.0000 | 0.0000 |
| complex_mixture-s007 | 0.9965 | 0.0000 | 0.0000 | -0.0004 |
| complex_mixture-s010 | 0.8989 | **-0.0265** | 0.0000 | 0.0000 |
| complex_mixture-s013 | 0.9310 | **-0.0274** | 0.0000 | 0.0000 |
| complex_mixture-s015 | 0.9781 | 0.0000 | 0.0000 | +0.0156 |
| minority_30pct-s003 | 0.9904 | +0.0075 | 0.0000 | 0.0000 |
| minority_30pct-s004 | 0.9406 | +0.0051 | 0.0000 | 0.0000 |
| minority_30pct-s008 | 0.9892 | +0.0073 | 0.0000 | 0.0000 |
| minority_30pct-s010 | 0.9943 | -0.0014 | 0.0000 | 0.0000 |
| minority_30pct-s014 | 0.8435 | **+0.1508** | 0.0000 | 0.0000 |

All other roster cases are exactly unchanged. `equal_strains-s014`
(A1 +0.1331) is reproduced by no single component (all three exactly
0.0000), so that rescue is a combination effect.

Safety violations: A2 fails on cases `complex_mixture-s003` (-0.0172),
`-s010` (-0.0265), `-s013` (-0.0274), and on per-truth fractions
`complex_mixture-s003/truth_0` (-0.0511), `complex_mixture-s010/truth_1`
(-0.0265), `complex_mixture-s013/truth_1` (-0.0274),
`minority_30pct-s004/truth_0` (-0.0479). A3 and A4 have no safety
violation. Positive target-delta sums: A2 0.1706, A3 0.1055, A4 0.1211.

## Validity and reproducibility

- Scorer pinned at `ef5d5ac7`: `benchmarks/expanded/score.py` sha256
  `95aad29c...`, `benchmarks/raw_multitruth_alignment.py` sha256
  `59d4ed55...`. Truth was opened only by the scorer after every run.
- Independent check: rescoring the sealed A0/A1 FASTAs with this scorer
  reproduces the sealed `readback.json` M and per-truth values exactly
  (104/104 arms/cases, 0 mismatches).
- `cargo fmt --all -- --check` PASS. `cargo test --release --locked`:
  default 282+53+13+6, N 283+53+13+6, P 283+53+13+6, L 282+53+13+6,
  union 284+53+13+6, all 0 failed. CI clippy deny set rc 0 for default, each
  component and the union. `benchmarks/reference_isolation.py` PASS.

## Limits

Native assembly proxy only: no MiCall, no covered/uncovered final metric, no
qualification or QMET! claim. The roster is the sealed one, reused for
attribution, not an independent generalization test. The feature stays
default off in every arm; no merge, enablement, MiCall run, grant or campaign
write was made.

## Evidence

`/tmp/opencode/ZxtS1KYs-ouj-p1-ablation-20261222/evidence` (authoritative,
`SHA256SUMS` verified): `predecl.md`, `COMMANDS.txt`, `run_arms.py`,
`score_ablation.py`, `runs.jsonl`, 312 per-arm FASTAs and stderr logs,
`readback.json`, `bin/` (exact A2/A3/A4 binaries), `equivalence/` (split
fidelity check) and `validation/` (fmt, tests, clippy, reference isolation).
The split source is committed on this branch; `split.patch` in the evidence
is its exact diff from `ef5d5ac7`.
