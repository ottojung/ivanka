# Predeclaration v27: the referent of the 15% supplementary boundary and its gate consumption

Written and hashed BEFORE any v27 case is generated and BEFORE any v27
assembler arm runs. Source reading, branch setup, hash verification,
freshness searches, unit tests, formatting and builds may run before or
after this hash. The cases, seeds, arms, binaries, probes, classifier,
validity gates, aggregation, decision rule, interpretation rule and stop
rule below may not change after this hash; any change requires a new
predeclaration.

This is a NEW predeclaration, not an amendment of v26. v26 stays exactly
as sealed (`SPARSE-FIXED/BOUNDARY-CHALLENGED`); nothing in it is widened,
reinterpreted or rerun.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `tGpXFb7NFeoNCCYArR5jRp-arteritis` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the complete issue (299
  messages) was read and contains no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/tGpXFb7-x0Ksvf-v27-20261222/ivanka`; no shared checkout
  is edited.
- Work branch: `work/x0Ksvf-boundary-semantics-v27-20261222`, started at
  the sealed v26 tip `4c25ccce`.
- `origin/main` fetched before this hash:
  `78b6d4201b94069d3f84e411af3397ecb9ed23c7`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it. Both files are byte-identical between the v26 main
  `ba9ddd21` and this main (`git diff --stat ba9ddd21 78b6d420 --` those
  two paths is empty); main moved by unrelated work.
- Rust source of this experiment tree is byte-identical to `e925a36f`:
  `git diff e925a36f HEAD -- src Cargo.toml Cargo.lock build.rs
  source_lints tests` is empty. This experiment adds only benchmark and
  evidence files and runs no new Rust build.

## Recovery-first: what is read, not repeated

- v26 (`5cd583ed...`) ran 60 sealed arms and returned
  `SPARSE-FIXED/BOUNDARY-CHALLENGED`. On its `FREE` rows
  (`K = 12`): `kI = 9`, `kSP = 3`, `kA = 0`, `kL = 0`,
  `A_max_free = 0.6423076923`, `PA_max_free = 0.0268467165`. Seven
  `INDEPENDENT` rows reached the 15% molecule-implied-abundance boundary
  with `n = 85..334`. The one `AMPLIFICATION` row had `n = 2`, `L = 1`,
  share `0.9756`.
- The v26 evidence directory
  `benchmarks/expanded/x0Ksvf-mixture-discriminate-v26-20261222/` was
  verified read-only before this hash: `SHA256SUMS` 131/131 rc 0 and
  `SEAL.sha256` 60/60 rc 0 against the sealed FASTA. Zero v26 cases or
  arms are rerun. No v26 output is reused as a v27 arm.
- The sealed v26 binaries are reused read-only (see Binaries). v25 and
  earlier lines are context, not reinterpreted.
- The v23 recovery target is re-derived read-only by V6 from the
  deterministic dense-25146 recipe, exactly as v26 did; this is a
  recovery check, not a v27 result.

## Question and definitions

The 15% supplementary boundary lives in
`src/assembler/run/read_backed/ranking/independent/single/`:
`select::choose` calls `choice::additional(masks, eligible, primary, 15)`,
and `threshold` applies a 15% nominal boundary (12% floor plus a
three-sigma margin) to the pair identities of the other component
(`near_boundary(counts[2], assigned)`). It is therefore, as implemented, a
statement about **distinct pair identities**. The v26 ladder-free evidence
shows that a span can be molecule-rich while pair-poor. Two candidate
referents are on the table:

- **S-mol**: the boundary is a statement about molecules, abundance
  `A = n / 520`, where `n` is supporting original molecules.
- **S-pair**: the boundary is a statement about pair identity mass,
  `PA = copies_support / total_pairs`, where `copies_support` is the
  declared mixture copy sum over supporting molecules.

And two consumption answers:

- **C-none**: no gate consumes either reading as an independence or
  abundance test; the existing pair-identity boundary remains a historical
  size heuristic only.
- **C-pair**: the existing pair-identity boundary stays the only gate
  currency (it is the only one observable from reads without UMIs).
- **C-mol**: some gate consumes molecule-implied abundance. This requires
  `UB:Z` molecule ids on every pair, which the canonical physical cohort
  and ordinary synthetic cases do not carry (v26 V3: the `molecule` arm is
  byte-identical to `off` on a no-UMI case; the issue's 2026-12-11 UMI
  audit recorded the same absence for the old pcr_jackpot reads).

The experiment decides between S-mol and S-pair by testing which one
separates **known-independent** from **known-amplification-dominated**
probes at the same 15% threshold, and records the consumption consequence.

## Classifier (v22/v23/v24/v26, imported unchanged)

For a span `[start,end)` and a case:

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
6. `L` = number of supporting molecules with declared ladder copies > 1.

Category, in this order (the v26 text):

- `SPARSE` if `n <= 3` AND `L == 0`.
- `AMPLIFICATION` if `n <= 3` OR `share >= 0.50`.
- `INDEPENDENT` if `n >= 10` AND `share <= 0.10` AND `tiling >= 3` AND
  `tiling_reaches` AND `min_depth >= 1`.
- `INCONCLUSIVE` otherwise.

No threshold changes.

## Stratum decomposition (evaluation-only, from the declared ladder)

Exactly the v26 definition, from the case manifest and never hard-coded:
`L` = supporting molecules with copies > 1, `I` = supporting molecules
with copies == 1, `n = L + I`, `RL`/`RI` = their exact read totals,
`copies_support` = declared copy sum over supporting molecules,
`pair_abundance = copies_support / total_pairs`,
`abundance = n / 520`.

## Probes

- **F probes (known-independent by construction).** On each eligible
  localized mixture seed, the v26 differential machinery is applied
  unchanged: map every contig of the `off` and `molecule` arm outputs to
  truth with the established orientation-canonical plurality 31-mer
  offset (`analyze_25131_v21.map_to_truth`), take the truth-interval
  unions `O` and `M`, select every maximal symmetric-difference span of
  length >= 50 nt, and split it at the declared ladder region into `FREE`
  and `ZONE` rows. A `FREE` row is an **F probe** when its category is
  `INDEPENDENT`; V8 guarantees it has `L == 0`. All `FREE` rows are also
  reported descriptively, whatever their category.
- **Z probes (known-amplification-dominated by construction).** For each
  localized mixture seed, the declared ladder region `[rs,re)` itself,
  classified and decomposed directly (not as a differential span). Every
  one of the 39 ladder fragment intervals lies inside the region by the
  generator extension, so every ladder molecule overlaps it by its full
  insert (>= 50 nt) and `L == 39` is a validity check (V9). Its pair mass
  is dominated by `13*800 + 13*80 + 13*40 = 11960` of 12441 pairs.

Why this discriminates: F probes are independent fragment evidence with
zero ladder support; Z probes are the same kind of measurement on a
region where 96% of pair mass is amplified. A boundary currency that is a
valid independence/abundance referent must assign the same 15% threshold
differently to these two known-different classes. If both currencies call
both classes large, neither is a separator; if one currency separates and
the other does not, that currency is the better referent.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, one fresh data root
owned by this agent:

- **Localized mixture (12)**: seeds `26007`-`26018`, `pairs=12441`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`,
  `umi_molecules=520` (481 independent + 13x800 + 13x80 + 13x40), with
  `umi_ladder_region` `[0,1500)` for `26007`-`26012` and `[4000,5500)`
  for `26013`-`26018`.
- **Clonal control (1)**: seed `26019`, `pairs=40000`, same mode and
  molecule count, `umi_pool="clonal"`.
- **Independent control (1)**: seed `26020`, `pairs=40000`, same mode and
  molecule count, `umi_pool="independent"`.
- **No-UMI control (1)**: seed `26021`, `pairs=2000`, no UMI arguments.
- **Sealed recovery case (1, no arm)**: the v18 `dense-25146` recipe
  (`pcr_jackpot`, seed `25146`, 40000 pairs, `umi_pool="jackpot"`,
  520 molecules) regenerated in a separate recovery root for V6 only.

Freshness, BEFORE this hash: a standalone-number search for the 15 seed
numbers found zero hits in the complete board issue text (299 messages),
zero hits in the 600 `PREDECLARATION*` files under `/workspace` and
`/tmp/opencode`, and zero hits as case-directory seed tokens among 45931
case-like directory names. `origin/main` has no `"seed": SEED` field for
any declared number (git grep, zero matches each). Incidental bare digit
substrings inside unrelated content hashes are not case names and are not
treated as seed use; no declared number occurs as a case token.

## Binaries

No binary is built. The two sealed v26 release binaries are reused
read-only from
`benchmarks/expanded/x0Ksvf-mixture-discriminate-v26-20261222/bin/`
because the Rust source is unchanged from the tree that produced them
(digests re-verified in this clone before this hash):

| arm | cargo features | sha256 |
|---|---|---|
| `off` | none | `0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1` |
| `molecule` | `umi-copy-clamp`, `umi-independent-assigned-denominator-experiment` | `40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b` |

The digests are recorded in this experiment's `identity.txt` before any
arm and V0 compares every invocation's binary to it. Reuse is licensed by
AGENTS.md's instruction to reuse verified binaries when they match the
required identity; the v26 evidence is sealed and verified above.

## Arms (exactly 30 records, no retry)

- 12 localized mixture seeds x {`off`, `molecule`}: 24 records.
- Clonal `26019` x `off`; independent `26020` x `off`: 2 records.
- No-UMI `26021` x {`off`, `molecule`}: 2 records.
- Determinism repeats on `26007`: `off-r`, `molecule-r`: 2 records.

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

After all 30 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc: the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`) gives
`T = truth31_union_recovery`, score, fraction, contig count and longest
contig for every arm. Hidden truth and molecule labels are never
assembler inputs.

## Validity gate V (all must hold)

- **V0** the `off` and `molecule` binaries match their `identity.txt`
  digests above.
- **V1** exactly the 30 declared labels are present once, every record is
  rc 0 with an output file and a stderr log, and `SEAL.sha256` verifies
  over every produced FASTA before truth is opened.
- **V2** `off-r-26007` == `off-26007` and
  `molecule-r-26007` == `molecule-26007` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi == molecule-noumi` (output
  sha256); the common digest is the fresh case's own and is never compared
  to a cross-case constant.
- **V4** the classifier on the molecule-covered span returns
  `AMPLIFICATION` on the clonal control and `INDEPENDENT` on the
  independent control.
- **V5** baseline split:
  - **V5a** at least 9 of the 12 localized mixture seeds are eligible,
    where eligible means `contig_count(off) >= 1` and `T(off) >= 0.3`;
  - **V5b** the median `T(off)` over all 12 localized mixture seeds is at
    least 0.5.
  Spans and probes are analyzed only on eligible seeds; ineligible seeds
  are reported with their `T(off)` and excluded from `K_F`/`K_Z`.
- **V6** sealed v23 recovery: the regenerated `dense-25146` case
  reproduces the sealed v18 read and truth digests (R1 `b7b77170...`,
  R2 `2d950c54...`, truth `ccb0524c...`), and the bound classifier on the
  sealed target span `[5,1268)` reproduces the sealed v23 target exactly:
  n=51, total=3874, max=96, share=0.0247805885, tiling=6, reaches,
  min depth=1, category `INDEPENDENT`.
- **V7** every case manifest records the declared family, seed, pairs,
  pool and molecule count, every case's read digests are recorded before
  any arm, every mixture manifest declares ladder `[800,80,40]`, 13
  molecules per stratum, 481 independent molecules and 12441 pairs, and
  every localized manifest records its declared region with every ladder
  fragment interval inside it.
- **V8** ladder-free integrity: every `FREE` row has
  `ladder_support == 0`.
- **V9** zone integrity: every Z probe has `ladder_support == 39`
  (13 molecules per stratum times three strata), all its supporting ladder
  molecules lie inside the declared region, and `copies_support >= 11960`.

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Aggregation

- `F` = `FREE` rows with category `INDEPENDENT` (F probes). `K_F = |F|`.
- `Z` = Z probe rows. `K_Z = |Z|` (one per eligible localized seed).
- `a_hi(row)` = `abundance >= 0.15`; `p_hi(row)` = `pair_abundance >= 0.15`.
- `fA = |{r in F: a_hi}| / K_F`, `fP = |{r in F: p_hi}| / K_F`.
- `zA = |{r in Z: a_hi}| / K_Z`, `zP = |{r in Z: p_hi}| / K_Z`.
- `sepA = fA - zA`, `sepP = fP - zP`.

Descriptive, all reported: every `FREE` row (`K_free`, `kI_free`,
`kSP_free`, `kA_free`, `kX_free`, `A_max_free`, `PA_max_free`,
`kL_free`), every Z probe (`n`, `L`, `I`, `A`, `PA`, category), every
`ZONE` differential row, every boundary hit (`INDEPENDENT` row with
`A >= 0.15`), and the count of `FREE` rows with `A >= 0.15` and
`PA < 0.05` (the v26 shape).

## Binding decision

First applicable:

1. `INVALID` if V fails.
2. `INCONCLUSIVE-NO-INDEPENDENT` if `K_F < 3` (no semantics claim).
3. `MOLECULE-SEMANTICS` if `sepA >= 0.5` and `sepP <= 0.0`.
4. `PAIR-SEMANTICS` if `sepP >= 0.5` and `sepA <= 0.0`.
5. `BOTH-SEPARATE` if `sepA >= 0.5` and `sepP >= 0.5`.
6. `NEITHER-SEPARATES` if `sepA <= 0.0` and `sepP <= 0.0`.
7. `MIXED` otherwise.

## Gate-consumption decision (fixed above, applied from the verdict)

- `MOLECULE-SEMANTICS`: molecule count is the better referent of the
  boundary, but no gate may consume it: it needs `UB:Z` molecule ids,
  which canonical physical and non-UMI synthetic inputs do not carry
  (V3 and the issue's UMI audit). The operational boundary stays pair
  identity; molecule abundance is evaluation-only.
- `PAIR-SEMANTICS`: pair identity remains the boundary currency. No new
  gate is justified by this experiment; the existing boundary is a
  conservative evidence-share heuristic.
- `BOTH-SEPARATE`: both currencies separate the probes. Because only pair
  identity is observable in production, no gate may consume molecule
  count; the pair boundary is retained.
- `NEITHER-SEPARATES`: neither currency separates independent from
  ladder-dominated evidence at 15%. The boundary is not an
  independence/abundance test in either currency; no gate may consume
  either reading as one, and the existing pair-identity boundary remains
  a historical size heuristic only.
- `MIXED`, `INCONCLUSIVE-NO-INDEPENDENT` or `INVALID`: no general
  semantics claim; no gate change.

In every case this experiment changes no Rust source, gate, cap,
threshold, boundary, default, MiCall, main or maxloop/next state. The
feature stays default-off. A gate change would need its own predeclaration
and evidence.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `K_F >= 5`.
- **P3**: `fA >= 0.5` (most ladder-free independent spans reach 15% in
  molecule count, as 7/9 did in v26).
- **P4**: `fP == 0` (a ladder-free span has at most 481 independent
  molecules, so `PA <= 481/12441 = 0.03866` by construction).
- **P5**: `zA >= 0.5` and `zP == 1.0` (the ladder region carries 96% of
  pair mass and overlaps many independent molecules).
- **P6**: verdict `NEITHER-SEPARATES`.
- **P7**: `A_max_free >= 0.15` and `PA_max_free < 0.05`.

## Stop rule

Exactly the 30 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, pool, cap, binary or arm, no
retry, no second determinism repeat, no post hoc exclusion, no threshold
change. A host kill is resumed only by the declared rule; three kills stop
the experiment as `blocked`. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth,
one mixture ladder and two metric-validation controls. Exact UMI equality
is the declared molecule identity; a random UMI collision between two
molecules would merge their read counts (recorded per case). Molecule-
implied abundance is a support count over the declared pool, not a
calibrated mixture estimate; the pair-identity analogue is a secondary
proxy. The Z probe is a fixed declared interval, not a selected
component; its `INDEPENDENT`-style classifier fields are descriptive and
do not mean it is independent evidence. The ladder localization is an
artificial benchmark construction chosen to create a ladder-free stratum;
it is not a model of a real library. The FREE/ZONE split is fixed by the
declared region, not by observed support. The v23 recovery is a read-only
re-derivation of already sealed numbers. This experiment makes no MiCall,
physical, RAM, timing, qualification, Psi, admission, promotion or
enablement claim. The feature stays default-off; nothing is enabled or
integrated.
