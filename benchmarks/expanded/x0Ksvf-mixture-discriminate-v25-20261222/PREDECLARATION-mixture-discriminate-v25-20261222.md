# Predeclaration v25: known-stratum discrimination on the amplification-ladder panel

Written and hashed BEFORE any v25 case is generated and BEFORE any v25
assembler arm runs. Source reading, branch setup, hash verification,
freshness searches, unit tests, formatting and builds may run before or
after this hash. The cases, seeds, arms, binaries, span selection,
stratum decomposition, validity gates, decision rule, interpretation rule
and stop rule below may not change after this hash; any change requires a
new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `2mZajxTexhIrSGKx1sNXEq-teach` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; all 292 board messages
  were read and contain no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/2mZaj-x0Ksvf-v25-20261222/ivanka`; no shared checkout is
  edited.
- Work branch: `work/x0Ksvf-mixture-discriminate-v25-20261222`, started at
  the reviewed experimental tip `e925a36f0f067bf241dac5e40127e92d1c1270df`.
- `origin/main` fetched before this hash:
  `cf24baf2`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it. Intents 024 and 025 are context.

## Recovery-first: what is read, not repeated

- v22 (`c058d482...`) was `INVALID` on its whole-truth control span; its
  target metrics are descriptive only and are not rescued here.
- v23 (`c056fa5a...`) returned `TARGET-INDEPENDENT` on the sealed 25146
  target `[5,1268)`: 51 molecules, total 3874, max 96, share
  `0.0247805885`, tiling 6 reaching, minimum depth 1; native
  `51/975/29`; clonal control `AMPLIFICATION`, independent control
  `INDEPENDENT`. It was reviewed and integrated at `e925a36f`.
- v24 (`25f3831c...`) ran 54 arms on 24 fresh dense-jackpot seeds and
  returned `INCONCLUSIVE-NO-COMPONENT`: only `K = 3` eligible differential
  spans (>= 50 nt), every one a single-molecule overhang with `n = 1` and
  `share = 1.0` (`kI = 0`, `kA = 3`, `A_max = 0`), below its predeclared
  `K >= 5` minimum. Its handoff names a mixture-pool panel as the next
  candidate question.
- No v1-v24 case or arm is rerun here. The sealed v23 numbers above are
  re-derived read-only by validity gate V6 from the deterministic v18 case
  recipe; that is a recovery check, not a v25 result.

## Question

The amplification-ladder mixture pool is, by construction, a mixture of
amplification bias and independent fragment evidence: 13 molecules carry
800 read pairs each, 13 carry 80, 13 carry 40, and the remaining 481
molecules carry one pair each. On fresh mixture cases, for every
truth-covered differential component between the uncapped assembly and the
cap-64+assigned molecule assembly:

1. is the span's support carried by ladder (amplified) molecules,
   independent molecules, or both;
2. does the unchanged molecule classifier's category match that known
   stratum composition, in particular does an `AMPLIFICATION` label ever
   occur on a span with no ladder molecule at all (the classifier's
   `n <= 3` rule then confuses sparse independent support with
   amplification);
3. does any `INDEPENDENT`-labelled span reach the existing 15%
   supplementary boundary in molecule-implied abundance `n/520`?

This is a discrimination, not a repair claim. No threshold, gate, cap,
boundary or production default changes from the verdict.

## Classifier (bound, identical to v22/v23/v24)

For a component span `[start,end)` and a case:

1. Supporting molecules are the evaluation-only generator molecules whose
   fragment interval `[fragment_start, fragment_start+fragment_insert)`
   overlaps `[start,end)` by at least 50 nt.
2. `reads(m)` is the number of R1 reads carrying molecule `m`'s exact
   `UB:Z` token.
3. `n` = supporting molecules; `total` = sum of their reads; `max` =
   largest; `share = max/total` (1.0 when total is 0).
4. `tiling` = greedy interval cover from `start`, one molecule per step,
   always taking the furthest right endpoint among intervals starting at
   or before the current position, stopping when it cannot advance;
   `tiling_reaches` = it reaches `end`.
5. `min_depth` = minimum number of supporting fragment intervals covering
   any position of the span.

Category, in this order: `AMPLIFICATION` if `n <= 3` or `share >= 0.50`;
`INDEPENDENT` if `n >= 10` and `share <= 0.10` and `tiling >= 3` and
`tiling_reaches` and `min_depth >= 1`; `INCONCLUSIVE` otherwise.

The classifier implementation is imported unchanged from
`benchmarks/expanded/molecule_discriminate_v22.py` (`classify`). No
threshold of it is changed.

## Stratum decomposition (evaluation-only, from the generator's declared ladder)

The mixture schedule assigns molecule indices `0..38` to the ladder: index
`i < 13*3` belongs to stratum `i // 13` with copies
`UMI_MIXTURE_LADDER[i // 13]` (`800`, `80`, `40`); every other molecule is
independent with one pair. The decomposition is derived from the case
manifest (`umi_mixture_ladder`, `umi_mixture_stratum_molecules`,
`umi_independent_molecules`), never hard-coded, and is checked against the
declared pair total.

For a span:

- `L` = supporting molecules with copies > 1; `I` = supporting molecules
  with copies == 1; `n = L + I`.
- `RL` = sum of `reads(m)` over `L`; `RI` = sum over `I`.
- `copies_support` = sum of `copies(m)` over supporting molecules;
  `pair_abundance = copies_support / total_pairs` is a secondary,
  pair-identity analogue of the boundary (the primary `abundance = n/520`
  stays the v24 definition).
- `amp_support` = `L >= 1`.
- `sparse_amp_label` = the classifier category is `AMPLIFICATION` and
  `L == 0`.
- `ind_with_ladder` = the category is `INDEPENDENT` and `L >= 1`.
- `boundary_hit` = the category is `INDEPENDENT` and `n/520 >= 0.15`.

## Sample selection: differential components

For a mixture seed, map every contig of an arm output to truth with the
established orientation-canonical plurality 31-mer offset
(`analyze_25131_v21.map_to_truth`) and take the union of the mapped truth
intervals: `O` for the `off` arm, `M` for the `molecule` arm. An
**eligible span** is a maximal interval of the symmetric difference
`O xor M` whose length is at least 50 nt (the classifier's own overlap
constant). Its direction is `OFF-ONLY` (`O` covers it, `M` does not) or
`MOLECULE-ONLY` (`M` covers it, `O` does not). Every eligible span of every
declared mixture seed is classified and decomposed; there is no post hoc
exclusion. Spans shorter than 50 nt are not classified because molecule
support is defined by a 50-nt overlap.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, one fresh data root
owned by this agent:

- **Mixture ladder (24)**: seeds `25800`-`25823`, `pairs=12441`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **Clonal control (1)**: seed `25824`, `pairs=40000`, same mode and
  molecule count, `umi_pool="clonal"`.
- **Independent control (1)**: seed `25825`, `pairs=40000`, same mode and
  molecule count, `umi_pool="independent"`.
- **No-UMI control (1)**: seed `25826`, `pairs=2000`, no UMI arguments.
- **Sealed recovery case (1, no arm)**: the v18 `dense-25146` recipe
  (`pcr_jackpot`, seed `25146`, 40000 pairs, `umi_pool="jackpot"`,
  520 molecules) regenerated in a separate recovery root for V6 only.

Freshness, BEFORE this hash: a token search for all 27 seed numbers found
zero hits in the complete board issue text (description plus all 292
messages), zero hits in the 434 `PREDECLARATION*.md` files under
`/workspace` and `/tmp/opencode`, zero hits as case-directory seed tokens,
and zero `"seed": SEED`/seed-token fields in `origin/main`. Bare digit
substrings inside unrelated large data files are not case names and are
not counted as hits.

## Binaries

Three release binaries built from this predeclaration commit's tree
(benchmark-only files on top of `e925a36f`; no Rust source change), with
`CARGO_INCREMENTAL=0` and an owned target directory outside the repository:

| arm | cargo features |
|---|---|
| `off` | none |
| `clamp` | `umi-copy-clamp` |
| `molecule` | `umi-copy-clamp`, `umi-independent-assigned-denominator-experiment` |

Their sha256 digests are recorded in `identity.txt` immediately after the
build and before any arm; V0 compares every invocation's binary to that
record. The tree contains no uncommitted Rust change.

## Arms (exactly 60 records, no retry)

- 24 mixture seeds x {`off`, `molecule`}: 48 records.
- `clamp` on mixture seeds `25800`-`25805`: 6 records.
- Clonal `25824` x `off`; independent `25825` x `off`: 2 records.
- No-UMI `25826` x {`off`, `molecule`}: 2 records.
- Determinism repeats on `25800`: `off-r`, `molecule-r`: 2 records.

Every invocation is exactly
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty
child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, a
900 s wall timeout and no retry. At most four arms run concurrently. A run
record (rc, output sha256, bytes, stderr log sha256, elapsed) is written
after each arm. On a host kill only digest-verified completed records are
skipped when the identical command is relaunched; after three kills the
experiment stops as `blocked`. Native local arms: no worker, grant or
global STOP is used or minted. The assembler receives no truth, label,
seed, molecule count, cap or gate argument.

## Sealing and scoring

After all 60 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc: the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`) gives
`T = truth31_union_recovery`, score, fraction, contig count and longest
contig for every arm. Hidden truth and molecule labels are never
assembler inputs.

## Validity gate V (all must hold)

- **V0** the three binaries match their `identity.txt` digests.
- **V1** exactly the 60 declared labels are present once, every record is
  rc 0 with an output file and a stderr log, and `SEAL.sha256` verifies
  over every produced FASTA before truth is opened.
- **V2** `off-r-25800` == `off-25800` and
  `molecule-r-25800` == `molecule-25800` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi == molecule-noumi` (output
  sha256); the common digest is the fresh case's own and is never
  compared to a cross-case constant.
- **V4** the classifier on the molecule-covered span returns
  `AMPLIFICATION` on the clonal control and `INDEPENDENT` on the
  independent control.
- **V5** informative baseline: `T(off) >= 0.3` and at least one contig on
  all 24 mixture seeds. The 0.3 mixture floor follows the sealed v21
  predeclaration, which used 0.3 for mixture cases because the uncapped
  assembly is expected to be degraded by the ladder; it is a
  non-degeneracy floor, not a quality win.
- **V6** sealed v23 recovery: the regenerated `dense-25146` case reproduces
  the sealed v18 read and truth digests (R1 `b7b77170...`, R2
  `2d950c54...`, truth `ccb0524c...`), and the bound classifier on the
  sealed target span `[5,1268)` reproduces the sealed v23 target exactly:
  n=51, total=3874, max=96, share=0.0247805885, tiling=6, reaches,
  min depth=1, category `INDEPENDENT`.
- **V7** every case manifest records the declared family, seed, pairs,
  pool and molecule count, every case's read digests are recorded before
  any arm, and every mixture manifest declares ladder `[800,80,40]`, 13
  molecules per stratum, 481 independent molecules and 12441 pairs.
- **V8** clamp wiring on the six clamp seeds: the multiset of
  orientation-canonical clamp contig sequences is a subset of the
  orientation-canonical molecule contig multiset (the molecule arm can
  only retain or add what clamp produced).

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Aggregation and binding decision

Let `K` be the number of eligible spans and, over them, `kA`, `kI`, `kX`
the classifier counts, `kS` the number of `sparse_amp_label` spans, `kIL`
the number of `ind_with_ladder` spans, `kL` the number with `L >= 1`,
`kPureI` the number with `L == 0`, `A_max` the maximum `n/520` over
`INDEPENDENT` spans (0 when none) and `PA_max` the maximum `pair_abundance`
over `INDEPENDENT` spans (0 when none).

First applicable rule:

1. **INVALID** if any V fails.
2. **SPARSE-AMPLIFICATION-LABEL** if `kS >= 1`. The `n <= 3` branch of the
   classifier called a span `AMPLIFICATION` although no ladder molecule
   supports it; the `AMPLIFICATION` category is then not
   amplification-specific at low `n`, and v24's single-molecule overhangs
   cannot be read as amplification without an independent witness. This
   fires at `K = 1`, so the design is informative at low `K`.
3. **BOUNDARY-CHALLENGED** if `A_max >= 0.15`. An `INDEPENDENT`-labelled
   span reaches the 15% supplementary boundary in molecule-implied
   abundance; `PA_max` is reported to show whether the pair-identity
   analogue agrees. This fires at `K = 1` and makes no gate change.
4. **LOW-K** if `K < 5`: no class claim, the per-span table is reported.
5. **AMPLIFICATION-CONFIRMED** if `5*kA >= K` and `kS == 0`: at least a
   fifth of spans are amplification-labelled and every one of them has
   ladder support.
6. **INDEPENDENT-CONFIRMED** if `kA == 0` and `5*kI >= 4*K`: no span is
   amplification-labelled and at least 80% are independent.
7. **MIXED** otherwise.

`verdict_flags` records every condition that fired, not only the first.

## Interpretation rule (bound)

- **SPARSE-AMPLIFICATION-LABEL**: the low-`n` heuristics and the real
  amplification signal are not separated by the current category; a later
  experiment needs an explicit sparse category or a molecule-count floor
  before any `AMPLIFICATION` reading of a single-molecule span. No gate,
  cap, threshold, boundary or default change is made here.
- **BOUNDARY-CHALLENGED**: molecule independence does not imply staying
  below 15% molecule-implied abundance on this panel; the boundary's own
  semantics (pair identities versus molecule counts) is a new question
  needing its own predeclaration. `PA_max` is descriptive.
- **LOW-K**: fewer than five eligible spans; no generalization claim.
- **AMPLIFICATION-CONFIRMED**: on the known ladder panel the differential
  components are amplification-supported and the classifier tracks them;
  the v23 independent target remains a separate, non-general reading.
  No gate, cap, threshold, boundary or default change is justified.
- **INDEPENDENT-CONFIRMED**: the differential components are
  independent-molecule-supported without amplification labels, so the
  v23 reading generalizes to this panel; no boundary change is implied.
- **MIXED**: neither strong claim holds; the per-span distribution is
  reported with no generalization claim.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `K >= 5`; sealed mixture panels from v10/v16/v21 show uncapped
  versus clamped mean `T` differences of roughly 0.10 to 0.47, so 24 fresh
  mixture seeds should produce multiple >= 50 nt differential spans.
- **P3**: most spans have `L >= 1` and are classified `AMPLIFICATION`;
  the 800-copy stratum dominates read share wherever it overlaps.
- **P4**: at least one span has both `L >= 1` and `I >= 10`.
- **P5**: any `INDEPENDENT` span sits away from the ladder; whether it
  reaches 15% molecule-implied abundance is uncertain (a 78-molecule span
  would).

## Stop rule

Exactly the 60 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, pool, cap, binary or arm, no
retry, no second determinism repeat, no post hoc exclusion, no threshold
change. A host kill is resumed only by the declared rule; three kills stop
the experiment as `blocked`. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, one
mixture-ladder panel and two metric-validation controls. Exact UMI equality
is the declared molecule identity; a random UMI collision between two
molecules would merge their read counts (recorded per case). Molecule-
implied abundance is a support count over the declared pool, not a
calibrated mixture estimate, and the pair-identity analogue is a secondary
proxy. The v23 recovery is a read-only re-derivation of already sealed
numbers. This experiment makes no MiCall, physical, RAM, timing,
qualification, Psi, admission, promotion or enablement claim. The feature
stays default-off; nothing is enabled or integrated.
