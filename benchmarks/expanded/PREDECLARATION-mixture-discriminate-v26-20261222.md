# Predeclaration v26: sparse-label separation and boundary reachability on the amplification-ladder panel

Written and hashed BEFORE any v26 case is generated and BEFORE any v26
assembler arm runs. Source reading, branch setup, hash verification,
freshness searches, unit tests, formatting and builds may run before or
after this hash. The cases, seeds, arms, binaries, classifier, span
selection, stratum decomposition, validity gates, decision rules,
interpretation rules and stop rule below may not change after this hash;
any change requires a new predeclaration.

This is a NEW predeclaration, not an amendment of v25. v25 stays exactly
as sealed (`INVALID`, V5-baseline); nothing in it is widened, reinterpreted
or rerun.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `DdKgrPYzqhOkMSvZy2iQkl-wealthy` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the complete issue (296
  messages) was read and contains no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/DdKgr-x0Ksvf-v26-20261222/ivanka`, worktree
  `/tmp/opencode/DdKgr-x0Ksvf-v26-20261222/v26-work`; no shared checkout is
  edited.
- Work branch: `work/x0Ksvf-mixture-discriminate-v26-20261222`, started at
  the reviewed experimental tip
  `e925a36f0f067bf241dac5e40127e92d1c1270df`.
- `origin/main` fetched before this hash:
  `ba9ddd21cb3eeff5c948f0ecc656662ae5bc6c12`. `AGENTS.md` (sha256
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
- v24 (`25f3831c...`) returned `INCONCLUSIVE-NO-COMPONENT`: `K = 3`, all
  single-molecule overhangs.
- v25 (`64707483...`) ran 60 sealed arms on the 24-seed mixture-ladder
  panel. Its binding verdict is `INVALID` (V5-baseline): mixture seed
  `25810` had `T(off) = 0.240990057995029` against the per-seed 0.3 floor.
  Descriptively only, `K = 29` spans were all `MOLECULE-ONLY`; 12 of 13
  `AMPLIFICATION` labels were `n <= 3` spans with ZERO ladder support, no
  span reached `INDEPENDENT`, and `A_max = 0`. The v25 verdict is not
  reinterpreted or rescued here.
- No v1-v25 case or arm is rerun. The sealed v23 numbers above are
  re-derived read-only by validity gate V6 from the deterministic v18 case
  recipe; that is a recovery check, not a v26 result.

## Questions

The v25 design had three defects. v26 fixes each one in the design, before
any case is generated:

- **Q1 baseline.** Instead of requiring `T(off) >= 0.3` on every mixture
  seed, split the baseline into a per-seed eligibility floor, a
  per-panel fraction and a panel median (V5). Spans are analyzed only on
  eligible seeds; every seed's `T(off)` is still reported.
- **Q2 sparse label.** Add an explicit `SPARSE` category before the
  `n <= 3` branch may read `AMPLIFICATION`, so a span with zero
  ladder-supported molecules can never be labelled as amplification. The
  v22 thresholds are otherwise unchanged.
- **Q3 boundary reachability.** Use a mixture design in which the
  amplification ladder is confined to a declared truth region, and analyze
  the ladder-free part of every differential component separately. A
  ladder-free span has `L = 0` by construction, so a large one can reach
  `INDEPENDENT` and the 15% molecule-implied-abundance boundary can
  actually be exercised.

This is a discrimination, not a repair claim. No threshold, gate, cap,
boundary or production default changes from the verdict.

## Classifier v26 (bound)

For a component span `[start,end)` and a case, the v22/v23/v24 classifier
is evaluated unchanged:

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
6. `L` = number of supporting molecules with declared ladder copies > 1
   (stratum decomposition below).

Category v26, in this order:

- `SPARSE` if `n <= 3` AND `L == 0`.
- `AMPLIFICATION` if `n <= 3` OR `share >= 0.50` (the v22 rule, now reached
  at `n <= 3` only with `L >= 1`).
- `INDEPENDENT` if `n >= 10` AND `share <= 0.10` AND `tiling >= 3` AND
  `tiling_reaches` AND `min_depth >= 1`.
- `INCONCLUSIVE` otherwise.

The only change from v22 is the `SPARSE` branch. No threshold is changed.
The v22 implementation is imported for steps 1-5 and the category is
re-derived here from those fields and `L`.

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
- `sparse_label` = the category is `SPARSE`.
- `amp_without_ladder` = the category is `AMPLIFICATION` and `L == 0`.
- `ind_with_ladder` = the category is `INDEPENDENT` and `L >= 1`.
- `boundary_hit` = the category is `INDEPENDENT` and `n/520 >= 0.15`.

## Benchmark-only generator extension

The v26 runner generates its localized mixture cases with one new
benchmark-only keyword of `benchmarks/expanded/synthetic.py`
`generate_case`: `umi_ladder_region=None`.

- Default `None` is byte-identical to the current generator: no RNG call,
  no manifest key, no changed read or truth byte.
- It requires UMI mode and `umi_pool == "mixture"`; otherwise it is a
  `ValueError`.
- A value is a pair of integers `(start,end)` with `0 <= start` and
  `start + FRAGMENT <= end`.
- After the ordinary reusable fragment coordinates are drawn, the first
  `UMI_MIXTURE_STRATUM_MOLECULES * len(UMI_MIXTURE_LADDER)` entries (exactly
  the ladder molecule indices of `_mixture_schedule`) have their start
  redrawn uniformly from `[start, end - insert]` with their existing
  insert, so every ladder fragment interval lies inside `[start,end)`.
  Independent molecule fragments are untouched.
- The manifest records `"umi_ladder_region": [start,end]` only when the
  keyword is used.

This is benchmark generation only. It changes no Rust source, production
assembly path, gate, threshold, default, MiCall, main or maxloop/next state.

## Sample selection: differential components

For a mixture seed, map every contig of an arm output to truth with the
established orientation-canonical plurality 31-mer offset
(`analyze_25131_v21.map_to_truth`) and take the union of the mapped truth
intervals: `O` for the `off` arm, `M` for the `molecule` arm. An
**eligible differential span** is a maximal interval of the symmetric
difference `O xor M` whose length is at least 50 nt (the classifier's own
overlap constant). Its direction is `OFF-ONLY` (`O` covers it, `M` does
not) or `MOLECULE-ONLY` (`M` covers it, `O` does not). Every eligible span
of every eligible mixture seed is reported; there is no post hoc
exclusion.

For a localized seed with declared ladder region `[rs,re)`:

- `Z = [rs,re)` is the ladder zone. Every ladder fragment interval lies
  inside `Z` by the generator extension, so a span disjoint from `Z` has
  `L = 0` exactly.
- Each eligible differential span is split into its maximal intersections
  with `Z` and with the complement of `Z`; each intersection of length
  >= 50 nt becomes a row with `kind = "ZONE"` or `kind = "FREE"`.
- `FREE` rows are the boundary-reachability stratum. `ZONE` rows are
  reported descriptively and keep their ordinary ladder decomposition.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, one fresh data root
owned by this agent:

- **Standard mixture (12)**: seeds `25900`-`25911`, `pairs=12441`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40).
- **Localized mixture (12)**: seeds
  `25912,25913,25914,25915,25916,25918,25919,25920,25921,25922,25923,25924`,
  same pairs/mode/molecules, with `umi_ladder_region`:
  - `25912`-`25916` and `25918`: `[0,1500)`;
  - `25919`-`25924`: `[4000,5500)`.
- **Clonal control (1)**: seed `25925`, `pairs=40000`, same mode and
  molecule count, `umi_pool="clonal"`.
- **Independent control (1)**: seed `25926`, `pairs=40000`, same mode and
  molecule count, `umi_pool="independent"`.
- **No-UMI control (1)**: seed `25927`, `pairs=2000`, no UMI arguments.
- **Sealed recovery case (1, no arm)**: the v18 `dense-25146` recipe
  (`pcr_jackpot`, seed `25146`, 40000 pairs, `umi_pool="jackpot"`,
  520 molecules) regenerated in a separate recovery root for V6 only.

Freshness, BEFORE this hash: a standalone-number search for the 27
declared seed numbers found zero hits in the complete board issue text
(296 messages), zero hits in the 370 `PREDECLARATION*.md` files under
`/workspace` and `/tmp/opencode`, and zero hits as case-directory seed
tokens. A bare `25917` digit substring occurs inside unrelated content-hash
directory names below `/workspace/.janise-bin` and image overlay stores;
`25917` is therefore simply not used, and no declared seed has such a
collision. `origin/main` has no `"seed": SEED` field for any declared
number.

## Binaries

Three release binaries built from the experiment tree whose Rust source
(`src`, `Cargo.toml`, `Cargo.lock`, `build.rs`, `source_lints`, `tests`) is
byte-identical to `e925a36f` (verified by `git diff e925a36f -- <those
paths>` being empty; the branch adds only benchmark/evidence files), with
`CARGO_INCREMENTAL=0` and the registered per-agent target directory outside
the repository:

| arm | cargo features |
|---|---|
| `off` | none |
| `clamp` | `umi-copy-clamp` |
| `molecule` | `umi-copy-clamp`, `umi-independent-assigned-denominator-experiment` |

Their sha256 digests are recorded in `identity.txt` immediately after the
build and before any arm; V0 compares every invocation's binary to that
record. The `off` and `molecule` arms are expected to reproduce the v25
sealed binary digests because the Rust tree is unchanged; the actual
digests, not the expectation, are what V0 binds.

## Arms (exactly 60 records, no retry)

- 24 mixture seeds (12 standard + 12 localized) x {`off`, `molecule`}:
  48 records.
- `clamp` on standard mixture seeds `25900`-`25905`: 6 records.
- Clonal `25925` x `off`; independent `25926` x `off`: 2 records.
- No-UMI `25927` x {`off`, `molecule`}: 2 records.
- Determinism repeats on `25900`: `off-r`, `molecule-r`: 2 records.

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
- **V2** `off-r-25900` == `off-25900` and
  `molecule-r-25900` == `molecule-25900` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi == molecule-noumi` (output
  sha256); the common digest is the fresh case's own and is never
  compared to a cross-case constant.
- **V4** the classifier on the molecule-covered span returns
  `AMPLIFICATION` on the clonal control and `INDEPENDENT` on the
  independent control.
- **V5** split baseline:
  - **V5a** at least 20 of 24 mixture seeds are eligible, where eligible
    means `contig_count(off) >= 1` and `T(off) >= 0.3`;
  - **V5b** at least 9 of 12 standard and at least 9 of 12 localized
    mixture seeds are eligible;
  - **V5c** the median `T(off)` over all 24 mixture seeds is at least 0.5.

  Justification, fixed before the run: 0.3 is the historical mixture
  non-degeneracy floor used by v21 and v25. Applying it per seed let one
  degraded seed invalidate every other span in v25. The fraction keeps the
  control falsifiable (a collapsed `off` arm fails all three clauses) and
  the stratification prevents one panel from carrying the other; the
  median keeps a panel-level informativeness requirement. Spans are
  analyzed only on eligible seeds; ineligible seeds are reported with their
  `T(off)` and excluded from `K`.
- **V6** sealed v23 recovery: the regenerated `dense-25146` case reproduces
  the sealed v18 read and truth digests (R1 `b7b77170...`, R2
  `2d950c54...`, truth `ccb0524c...`), and the bound classifier on the
  sealed target span `[5,1268)` reproduces the sealed v23 target exactly:
  n=51, total=3874, max=96, share=0.0247805885, tiling=6, reaches,
  min depth=1, category `INDEPENDENT`.
- **V7** every case manifest records the declared family, seed, pairs,
  pool and molecule count, every case's read digests are recorded before
  any arm, every mixture manifest declares ladder `[800,80,40]`, 13
  molecules per stratum, 481 independent molecules and 12441 pairs, and
  every localized manifest records its declared region with every ladder
  fragment interval inside it.
- **V8** clamp wiring on the six clamp seeds: the multiset of
  orientation-canonical clamp contig sequences is a subset of the
  orientation-canonical molecule contig multiset.
- **V9** ladder-free integrity: every `FREE` span row has
  `ladder_support == 0`.

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Aggregation

Let `K` be the number of eligible differential span rows and `kA`, `kI`,
`kX`, `kSP` the v26 category counts, `kA_bad` the number of
`AMPLIFICATION` rows with `L == 0`, `kIL` the number of
`INDEPENDENT` rows with `L >= 1`, `kL` the number with `L >= 1`,
`kPureI` the number with `L == 0`, `A_max` the maximum `n/520` over
`INDEPENDENT` rows (0 when none) and `PA_max` the maximum
`pair_abundance` over them.

The same counts are reported separately for `kind = FREE`
(`K_free`, `kA_free`, `kI_free`, `kX_free`, `kSP_free`,
`A_max_free`, `PA_max_free`, `kL_free`) and for `kind = ZONE`
(`K_zone`, `kA_zone`, `kI_zone`, `kX_zone`, `kSP_zone`, `A_max_zone`).

`boundary_hit` rows are listed individually.

## Binding decisions

Two co-primary verdicts are recorded; neither is silently dropped if the
other is stronger.

**Verdict-S (sparse-label separation), first applicable:**

1. `SPARSE-MISLABEL` if `kA_bad >= 1`: at least one zero-ladder span is
   still read as amplification.
2. `SPARSE-FIXED` if `kSP >= 1`: sparse spans exist and every zero-ladder
   `n <= 3` span is now `SPARSE`, not `AMPLIFICATION`.
3. `SPARSE-NOT-EXERCISED` otherwise: no `n <= 3`, `L == 0` span occurred.

**Verdict-B (boundary reachability on ladder-free differential spans),
first applicable:**

1. `BOUNDARY-CHALLENGED` if `A_max_free >= 0.15`: an
   `INDEPENDENT` ladder-free span reaches the existing 15%
   molecule-implied-abundance boundary.
2. `INDEPENDENT-BELOW-BOUNDARY` if `kI_free >= 1`: ladder-free
   independent spans exist and all stay below 15%.
3. `NO-INDEPENDENT-SPAN` otherwise: no ladder-free span reached
   `INDEPENDENT`.

Overall `verdict` is `INVALID` if V fails, otherwise
`"<Verdict-S>/<Verdict-B>"`. `verdict_flags` records every condition that
fired, not only the first.

## Interpretation rule (bound)

- **SPARSE-FIXED**: the `n <= 3` branch no longer calls zero-ladder support
  amplification; a single-molecule span is `SPARSE`, not evidence of
  amplification. No gate, cap, threshold, boundary or default change is
  made.
- **SPARSE-MISLABEL**: the sparse branch did not separate the labels; a
  successor needs a different support definition, not a threshold change.
- **SPARSE-NOT-EXERCISED**: the panel produced no sparse span; no
  separation claim.
- **BOUNDARY-CHALLENGED**: molecule independence does not imply staying
  below 15% molecule-implied abundance; the boundary's own semantics
  (pair identities versus molecule counts) is a new question needing its
  own predeclaration. `PA_max_free` is descriptive. No gate change.
- **INDEPENDENT-BELOW-BOUNDARY**: ladder-free independent support
  generalizes on this panel and stays below the boundary; no boundary
  change is implied.
- **NO-INDEPENDENT-SPAN**: no ladder-free differential span reached
  `INDEPENDENT` even though the classifier is reachable (V4). The exact
  `K_free` lengths and categories are reported; the next question is a
  span/depth design question, not threshold tuning.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `kSP >= 1` on the standard mixture panel: v25 had 12 zero-ladder
  `n <= 3` amplification labels.
- **P3**: at least one `FREE` span is >= 1400 nt on the localized panel,
  since v25's large molecule-only spans were thousands of nt and the
  ladder zone is only 1500 nt.
- **P4**: if P3 holds, `A_max_free >= 0.15`: a 1400 nt ladder-free span has
  roughly 78 supporting independent molecules out of 520.
- **P5**: `kA_bad == 0`.

## Stop rule

Exactly the 60 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, pool, cap, binary or arm, no
retry, no second determinism repeat, no post hoc exclusion, no threshold
change. A host kill is resumed only by the declared rule; three kills stop
the experiment as `blocked`. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, one
mixture ladder and two metric-validation controls. Exact UMI equality is
the declared molecule identity; a random UMI collision between two
molecules would merge their read counts (recorded per case). Molecule-
implied abundance is a support count over the declared pool, not a
calibrated mixture estimate, and the pair-identity analogue is a secondary
proxy. The ladder localization is an artificial benchmark construction
chosen to make a ladder-free stratum; it is not a model of a real library.
The FREE/ZONE split is fixed by the declared region, not by observed
support. The v23 recovery is a read-only re-derivation of already sealed
numbers. This experiment makes no MiCall, physical, RAM, timing,
qualification, Psi, admission, promotion or enablement claim. The feature
stays default-off; nothing is enabled or integrated.
