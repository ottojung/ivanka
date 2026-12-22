# OUJ P1 haplotype-owner attribution protocol (2026-12-22)

Owner: `agent-VhZRTQE2gQhN8jm9BtJG5L-quebec` (SubQ Savant 1.4 Free), host
`marceline-dev` (verified with `hostname`). Repository
<https://github.com/ottojung/ivanka.git>.

This protocol is fixed before any diagnostic trace is read. It is a
diagnostic of the already sealed `R_NL` round, not a new arm: it changes no
feature, threshold, gate, default, roster or decision rule, and it makes no
claim beyond attribution of the sealed per-truth deltas.

## Question

For every case and truth whose `R_NL - A0` fraction is non-zero on the fresh
`s016..s031` panel, which step of the haplotype-owner path produced the
change:

- **N** - the one-contig residual round budget
  (`haplotype-owner-novelty`, `run_seed/residual/merge.rs`), or
- **L** - the loss-free replacement guard
  (`haplotype-owner-loss-free`, `read_backed/ranking/rescue/search.rs`),
  or
- **both / interaction** - N changed the rescue input pool and L then acted
  on the changed pool.

## Fixed sources

1. Sealed R_NL evidence `/tmp/opencode/JnCP-OUJ-R_NL-20261222/evidence`
   (`SHA256SUMS` 437/437 verified): `readback.json`, per-arm FASTA and
   stderr for `A0` and `R_NL`, repeat 1 (repeat 2 is byte-identical, sealed).
2. The fresh panel regenerated deterministically from this source at
   `340cc447`; all 52 case manifest digests equal the sealed
   `panel/fresh-panel-cases.json` (52/52 verified before scoring).
3. The pinned evaluator `benchmarks.expanded.score.score_sequences` and
   `benchmarks.reference_panel.best_panel_alignment`, run with the workspace
   CI interpreter, opened truth only for post-assembly scoring.

## Method

- **Step diff.** Extract every decision line from the sealed `A0` and
  `R_NL` stderr (`IVANKA_RESIDUAL`, `IVANKA_RESERVOIR_PAIR`,
  `IVANKA_PAIR_COVER`, `IVANKA_MOSAIC_SPLIT`, `IVANKA_RESIDUAL_GRAPH`,
  `IVANKA_COLLINEAR_*`, `IVANKA_NOVEL_PATH`, `IVANKA_NOVEL_APPEND`,
  `IVANKA_TANDEM_*`, `IVANKA_READ_BACKED_SELECTION`) and diff them.
- **Truth mapping.** For each qualifying truth, score every final contig of
  each arm with the pinned local aligner and record the best contig and its
  score. The per-truth delta is the difference of those best scores divided
  by truth length; the responsible contig is the arm's argmax.
- **Provenance.** A final contig's FASTA header names the emitting step
  (`ivanka_reservoir_i`, `ivanka_novel`, `ivanka_i`, `ivanka_split_i`, ...).
- **Instrumented rescue trace.** One diagnostic build of the same source
  adds `eprintln!` trace lines at `search::choose`: the per-call pool identity
  (index, length, FNV-1a digest of each sequence), `total`, `placed`,
  `baseline`, the mask histogram, and for every length/coverage-eligible
  pair `a,b` the values `union`, `smaller`, `novel`, `lost`, `novel_ok`,
  `split_ok` and `lost_replacement`. The logged `lost_replacement` is
  exactly the guard's existing predicate. The trace build runs both feature
  settings with the ordinary empty child environment (no environment
  variable tunes the assembler) on the same sealed panel inputs; every
  diagnostic FASTA must be byte-identical to its sealed `A0`/`R_NL` FASTA,
  otherwise the trace is invalid.

## Fixed attribution rules

1. Any difference in `IVANKA_RESIDUAL added=` between the arms is attributed
   to **N**: L has no code path in residual admission.
2. An `R_NL` pair that the trace rejects with `lost_replacement=1` is
   attributed to **L**.
3. An `A0`-emitted replacement pair (`IVANKA_RESERVOIR_PAIR components=a,b`,
   `a != 0`) whose trace record has `lost > 0` is a pair L would veto; it is
   attributed to **L** when its two sequence digests are also present in the
   `R_NL` pool, and to **N+L interaction** when they are not.
4. A responsible contig emitted by a residual-derived append
   (`ivanka_novel`, or an `ivanka_i` whose source line is an
   `IVANKA_NOVEL_PATH`) is attributed to **N** when its length is a
   round-budget admission (the `added` count in the round differs).
5. Anything not covered by rules 1-4 is reported as **unattributed** with
   the observed evidence, never guessed.

## Decision output

A per-case/per-truth table with the sealed delta, the responsible contig in
each arm, the step difference, and the N/L/both label. The conclusion states
plainly whether exactly one named mechanism is responsible for all large
wins and per-truth losses, or not.

## Non-goals

No new arm, no feature enablement, no merge, no MiCall, no benchmark
campaign, no retuning after the traces are seen. The feature stays default
off and the issue stays OPEN for the P1 goal.
