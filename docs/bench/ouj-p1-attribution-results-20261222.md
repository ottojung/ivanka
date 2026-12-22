# OUJ P1 haplotype-owner attribution results (2026-12-22)

Owner: `agent-VhZRTQE2gQhN8jm9BtJG5L-quebec` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>. Branch
`ouj-p1-attribution-20261222`, based on the sealed `R_NL` branch head
`340cc4472fb25f32e1fa894e118824a5d6d7946d`; experiment source
`a9390af26d6a3cc612b620a62bf1eb4581e83466`.

Protocol: `docs/bench/ouj-p1-attribution-protocol-20261222.md`, fixed
before the traces were read.

## Verdict

**No single named mechanism is responsible.** In the sealed `R_NL` round
the one-contig residual round budget (`N`) produced all six large wins
(+0.0365 to +0.1363) and the `minority_30pct-s020`/`-s027` per-truth losses,
while the loss-free replacement guard (`L`) directly changed the outcome in
two cases - it caused the `complex_mixture-s019/truth_1` -0.0308 loss and
switched the `complex_mixture-s031` pair - and two further cases are
`N`+`L` interactions. The attribution does not isolate one mechanism, so
the conditional further arm is **not** licensed and none was predeclared or
run.

## Recovery and validity

- The sealed evidence `/tmp/opencode/JnCP-OUJ-R_NL-20261222/evidence` was
  verified (`SHA256SUMS` 437/437 OK), not rerun.
- The fresh `s016..s031` panel was regenerated deterministically from this
  source; all 52 case manifest digests equal the sealed
  `panel/fresh-panel-cases.json` (52/52).
- The diagnostic trace build changes no behavior: 26/26 diagnostic runs
  (13 changed cases x `A0`,`R_NL`) produced FASTA byte-identical to the
  sealed runs, under the ordinary empty child environment.
- Binding documents were read at the fetched `origin/main` `07734d29`
  (`AGENTS.md`, `docs/intents/021-alignment-ram-qualification.md`) and the
  issue's 2026-12-01 founder decision. The prior handoff quoted `d001a5b7`;
  main has advanced since, and the current files were read instead.

## Method

The sealed stderr decision lines were diffed; every qualifying truth was
scored against every final contig with the pinned local evaluator to name the
responsible contig; and one diagnostic build logged the rescue search's
per-call pool identities, mask histogram and per-candidate `union`,
`smaller`, `novel`, `lost`, `novel_ok`, `split_ok` and `lost_replacement`.
Attribution rules were fixed in the protocol: residual changes are `N`
(L has no residual path), an `R_NL` pair rejected by `lost_replacement` is
`L`, an `A0` replacement pair with `lost > 0` is `L` if its sequences are
still in the `R_NL` pool and `N+L` interaction if not.

## Attribution table

Each delta is the sealed per-truth fraction change; the contig columns are
the per-truth best contig (score). All rows with a non-zero per-truth delta
are listed.

| case/truth | delta | A0 responsible contig | R_NL responsible contig | attribution |
| --- | ---: | --- | --- | --- |
| complex_mixture-s018/truth_0 | +0.0498 | `>ivanka_reservoir_2 len=9624` (9155) | `>ivanka_2 len=9633` (9635) | N: r1 round cap (2->1) and r2 per-owner (0->1); L counterfactual (A0 pair lost=99, R_NL never entered rescue) |
| complex_mixture-s018/truth_1 | +0.0430 | `>ivanka_reservoir_3 len=9633` (9181) | `>ivanka_8 len=9610` (9595) | N: r1 round cap (2->1) and r2 per-owner (0->1); L counterfactual (A0 pair lost=99, R_NL never entered rescue) |
| complex_mixture-s019/truth_0 | -0.0051 | `>ivanka_reservoir_2 len=9658` (9577) | `>ivanka_novel len=9664` (9528) | L direct: identical rescue pool; A0 (2,9) lost=87 emitted, R_NL vetoes (2,8),(2,9); N residual change does not reach the pool |
| complex_mixture-s019/truth_1 | -0.0308 | `>ivanka_reservoir_9 len=10151` (9513) | `>ivanka_2 len=9679` (9215) | L direct: identical rescue pool; A0 (2,9) lost=87 emitted, R_NL vetoes (2,8),(2,9); N residual change does not reach the pool |
| complex_mixture-s028/truth_1 | +0.0434 | `>ivanka_novel len=9585` (9163) | `>ivanka_novel len=9581` (9581) | N: per-owner r1 and r2 (0->1 each) |
| complex_mixture-s031/truth_0 | +0.0104 | `>ivanka_reservoir_3 len=9646` (9428) | `>ivanka_2 len=9646` (9528) | L direct: identical rescue pool; A0 (3,7) lost=194 emitted, R_NL vetoes (3,6),(3,7) and emits (0,7) |
| equal_strains-s019/truth_0 | +0.0035 | `>ivanka_2 len=9597` (9595) | `>ivanka_2 len=10020` (9629) | N: per-owner r1 (0->1); no rescue call in either arm |
| equal_strains-s019/truth_1 | -0.0019 | `>ivanka_1 len=9690` (9693) | `>ivanka_1 len=9690` (9675) | N: per-owner r1 (0->1); no rescue call in either arm |
| equal_strains-s021/truth_1 | +0.0365 | `>ivanka_1 len=9626` (8845) | `>ivanka_2 len=9594` (9197) | N: per-owner r1 (0->1); A0 rescue call emitted nothing, R_NL none |
| equal_strains-s023/truth_0 | +0.1363 | `>ivanka_2 len=9153` (8104) | `>ivanka_novel len=9686` (9426) | N: per-owner r1 (0->1); L vetoed a non-admissible pair (no output effect) |
| equal_strains-s023/truth_1 | +0.0014 | `>ivanka_1 len=9660` (9660) | `>ivanka_novel len=9674` (9674) | N: per-owner r1 (0->1); L vetoed a non-admissible pair (no output effect) |
| equal_strains-s031/truth_1 | +0.0066 | `>ivanka_novel len=9646` (9528) | `>ivanka_novel len=9646` (9592) | N: per-owner r1 (0->1); rescue pools identical, no emission or veto |
| minority_30pct-s017/truth_0 | -0.0049 | `>ivanka_5 len=9584` (9645) | `>ivanka_5 len=9584` (9598) | N: per-owner r1 and r2 (0->1 each); A0 residual-graph emission removed |
| minority_30pct-s017/truth_1 | +0.0034 | `>ivanka_residual_graph len=9544` (9601) | `>ivanka_7 len=9619` (9634) | N: per-owner r1 and r2 (0->1 each); A0 residual-graph emission removed |
| minority_30pct-s020/truth_0 | -0.0302 | `>ivanka_8 len=9639` (9652) | `>ivanka_11 len=10125` (9360) | N: per-owner r1 (0->1); A0 rescue call removed |
| minority_30pct-s020/truth_1 | +0.0079 | `>ivanka_novel len=10125` (9175) | `>ivanka_12 len=9650` (9251) | N: per-owner r1 (0->1); A0 rescue call removed |
| minority_30pct-s023/truth_0 | +0.1118 | `>ivanka_split_1 len=9685` (8334) | `>ivanka_novel len=9672` (9418) | N: per-owner r1 (0->1); L vetoed a non-admissible pair (no output effect) |
| minority_30pct-s027/truth_0 | -0.0309 | `>ivanka_reservoir_5 len=9626` (9521) | `>ivanka_10 len=9606` (9223) | N: per-owner r1 and r2 (0->1 each); L counterfactual (A0 pair lost=160, R_NL never entered rescue) |
| minority_30pct-s031/truth_0 | +0.0601 | `>ivanka_reservoir_3 len=9641` (9102) | `>ivanka_1 len=10148` (9684) | N: per-owner r1 (0->1); L would not veto the A0 pair (lost=0) |
| minority_30pct-s031/truth_1 | +0.0989 | `>ivanka_reservoir_3 len=9641` (8671) | `>ivanka_5 len=9638` (9627) | N: per-owner r1 (0->1); L would not veto the A0 pair (lost=0) |

## Reading the three focus cases and the top wins

- `complex_mixture-s019` (-0.0308): the rescue pool is identical in both
  arms (10/10 sequence digests shared). `A0` emitted the replacement pair
  `(2,9)` with `lost=87`; in `R_NL` both `(2,8)` and `(2,9)` are rejected by
  `lost_replacement`, and the default-rule winner was exactly `(2,9)`.
  This is a direct `L` veto, and the truth_1 best contig falls from
  `ivanka_reservoir_9` (9513) to `ivanka_2` (9215).
- `minority_30pct-s027` (-0.0309 on truth_0): `A0` emitted `(5,7)` with
  `lost=160`; in `R_NL` the rescue stage is never entered because `N`
  changed the preceding contig set. `L` would have vetoed the `A0` pair,
  but it never got to act: this is an `N`-caused loss with an `L`
  counterfactual.
- `minority_30pct-s020` (-0.0302 on truth_0, +0.0079 on truth_1): `N`
  admitted one residual contig, the `A0` rescue call disappeared, and the
  truth_0 best contig changed from `ivanka_8` (9652) to `ivanka_11`
  (9360). Pure `N`.
- Top wins: `equal_strains-s023` (+0.1363), `minority_30pct-s023`
  (+0.1118), `minority_30pct-s031` (+0.0989), `complex_mixture-s018`
  (+0.0456), `complex_mixture-s028` (+0.0434) and `equal_strains-s021`
  (+0.0365) are all `N`-attributed: each is a per-owner residual admission
  (0->1) - `s018` also has the round cap (2->1) - whose contig reaches the
  final output through the novel path or the independent selection.

## What each part of N did

`N` contains two rules: per-owner redundancy (a contig needs 200 kmers absent
from *each* existing contig) and the one-contig round cap. The sealed counts
separate them:

- **Round cap** (A0 admitted 2 in a round, `R_NL` 1): only
  `complex_mixture-s018`, `-s019` and `-s031` round 1.
- **Per-owner rule** (A0 admitted 0, `R_NL` 1): every other changed round,
  including all six large wins. The cap can only reduce admissions, so an
  increase is necessarily the per-owner rule.

So most of the `R_NL` gain and loss comes from per-owner residual novelty,
not from the one-contig round budget that the arm was named for.

## L's exact role

`L` changed the actual output in exactly two traced cases:

- `complex_mixture-s019`: default winner `(2,9)` (`lost=87`, novel) emitted
  in `A0`; both candidates vetoed in `R_NL`, no pair emitted.
- `complex_mixture-s031`: default winner `(3,7)` (`lost=194`, novel)
  emitted in `A0`; vetoed in `R_NL`, which emitted `(0,7)` (`lost=0`).

In `complex_mixture-s018` and `minority_30pct-s027`, `L` would have vetoed
the `A0` pair but `N` had already removed the rescue call. In
`equal_strains-s023` and `minority_30pct-s023`, `L` vetoed pairs that were
not admissible even under the default rule (`novel_ok=false`,
`split_ok=false`), so those vetoes changed no output.

## No further arm

The predeclared mapping asked for admission attribution and reserved a
further distinct arm only if attribution isolated a single named mechanism.
It did not: `N` (mostly per-owner novelty) owns all large wins, `L` owns one
per-truth loss and one case-neutral pair switch, and two cases are
interactions. No arm was predeclared or executed. `P+L` remains the safe
low-rescue fallback from the sealed pairwise stage.

## Gates

On `ouj-p1-attribution-20261222` with the trace build:

- `cargo fmt --all -- --check` PASS.
- `cargo test --release --locked`: 282 + 53 + 13 + 6, 0 failed.
- `cargo test --release --locked --features haplotype-owner-novelty,haplotype-owner-loss-free`:
  284 + 53 + 13 + 6, 0 failed.
- CI clippy deny set (`correctness`, `suspicious`, `perf`, `complexity`):
  rc 0 for both feature settings.
- `python3 benchmarks/reference_isolation.py` PASS.

The feature stays default off; no merge, enablement, MiCall run, grant or
campaign write was made.

## Limits

- Native assembly proxy only: no MiCall, covered/uncovered final metric,
  qualification or QMET! claim.
- 13 of the 52 panel cases have any per-truth change; all 13 were traced,
  but this is one fresh seed block of the same generator and families.
- The trace attributes decisions, not read-level causality inside a
  contig. A residual contig's later trimming or tandem split can still
  change which final sequence carries a truth.

## Evidence

`/tmp/opencode/VhZRTQE2-OUJ-P1-attribution-20261222/evidence/` contains this
report, the protocol, the analysis scripts, the 26 traced stderr logs,
`diag-runs/runs.json` (sealed vs diagnostic FASTA digests, all identical),
the gate logs, the exact trace binaries and `SHA256SUMS`.
