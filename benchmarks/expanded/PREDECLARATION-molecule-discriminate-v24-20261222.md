# Predeclaration v24: fresh-seed generalization of the molecule-multiplicity discrimination

Written and hashed BEFORE any v24 case is generated and BEFORE any v24
assembler arm runs. Source reading, branch setup, hash verification,
freshness searches, unit tests, formatting and builds may run before or
after this hash. The cases, seeds, arms, binaries, classifier, span
selection, aggregation, validity gates, decision rule, interpretation rule
and stop rule below may not change after this hash; any change requires a
new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `B1BoqwklbVx4FZLmjPG95V-tragedy` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the newest board comments
  contain no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/tmp/opencode/B1Boq-x0Ksvf-v24-20261222/ivanka`; no shared checkout is
  edited.
- Work branch: `work/x0Ksvf-amp-discriminate-v24-20261222`, started at the
  reviewed experimental tip `e925a36f0f067bf241dac5e40127e92d1c1270df`.
- `origin/main` fetched before this hash:
  `e549f1d379611dd4d768259b76a0ca23a054db48`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it. Intents 024 and 025 are context.

## Recovery-first: what is read, not repeated

- v22 (`PREDECLARATION-molecule-discriminate-v22-20261222.md`, sha256
  `c058d482bcf1659bde9d875b27f6aa394ae9aff64dbc9b0df440d9ce7c154d1d`)
  was `INVALID`: its independent control classified the whole truth span,
  whose extreme ends no fragment covers, so minimum molecule depth was 0.
  Its target metrics are descriptive only and are not rescued here.
- v23 (`PREDECLARATION-molecule-discriminate-v23-20261222.md`, sha256
  `c056fa5ad5cbe532408ffde057906b9a0fc69c779df8149d75413da01d7d10eb`)
  kept the target, classifier and thresholds and changed only the control
  span to the molecule-covered span. Its binding verdict was
  `TARGET-INDEPENDENT` (V0-V5 pass): the 25146 target `[5,1268)` had 51
  supporting molecules, total 3874 reads, maximum 96, share 0.0247805885,
  greedy tiling 6 reaching the span end, minimum depth 1; the native line
  was `molecules=51 identities=975 max_identities=29` (share 0.0297435897);
  the clonal control was `AMPLIFICATION` (n=1, share 1.0) and the
  independent control `INDEPENDENT` (n=520, share 0.001923, tiling 39).
  It was independently reviewed and integrated at `e925a36f`. The known
  non-blocking metadata defect (verdict JSON binds the v22 hash; V0/V1
  asserted constants) is not altered here.
- v24 does not rerun any v1-v23 case or arm. The sealed v23 numbers above
  are re-derived read-only by validity gate V6 from the deterministic v18
  case recipe; that is a recovery check, not a v24 result.
- The failed 18:27Z dispatch left no durable v24 artifact; its uncommitted
  local edits in another agent's clone are not used, not counted and not
  altered.

## Question and hypotheses

For every truth-covered differential component between the uncapped
assembly and the cap-64+assigned assembly on a fresh dense-jackpot seed
block, is the component's support independent fragment evidence or
amplification bias, and does its molecule-implied abundance stay below the
existing 15% supplementary boundary?

- **H-ind**: the components are supported by many molecules with low
  per-molecule share, multi-molecule tiling and positive minimum depth, and
  their molecule-implied abundance is below 15%.
- **H-amp**: the components are supported by few molecules or one dominant
  molecule, so appending them would treat amplification as independent
  evidence.
- **H-above**: an independent component reaches 15% molecule-implied
  abundance, so the boundary rather than independence decides.

This is a discrimination, not a repair claim. No threshold, gate, cap,
boundary or production default changes from the verdict.

## Classifier (bound, identical to v22/v23)

For a component span `[start,end)` and a case:

1. Supporting molecules are the evaluation-only generator molecules whose
   fragment interval `[fragment_start, fragment_start+fragment_insert)`
   overlaps `[start,end)` by at least 50 nt.
2. `reads(m)` is the number of R1 reads carrying molecule `m`'s exact
   `UB:Z` token.
3. `n` = supporting molecules; `total` = sum of their reads; `max` =
   largest; `share = max/total` (1.0 when total is 0).
4. `tiling` = greedy interval cover from `start`, one molecule per step,
   always taking the furthest right endpoint among intervals starting at or
   before the current position, stopping when it cannot advance;
   `tiling_reaches` = it reaches `end`.
5. `min_depth` = minimum number of supporting fragment intervals covering
   any position of the span.

Category, in this order: `AMPLIFICATION` if `n <= 3` or `share >= 0.50`;
`INDEPENDENT` if `n >= 10` and `share <= 0.10` and `tiling >= 3` and
`tiling_reaches` and `min_depth >= 1`; `INCONCLUSIVE` otherwise.

Molecule-implied abundance of a span is `n / 520` (the declared dense-pool
molecule count).

## Sample selection: differential components

For a dense seed, map every contig of an arm output to truth with the
established orientation-canonical plurality 31-mer offset
(`analyze_25131_v21.map_to_truth`) and take the union of the mapped truth
intervals: `O` for the `off` arm, `M` for the `molecule` arm. An
**eligible span** is a maximal interval of the symmetric difference
`O` xor `M` whose length is at least 50 nt (the classifier's own overlap
constant). Its direction is `OFF-ONLY` (`O` covers it, `M` does not) or
`MOLECULE-ONLY` (`M` covers it, `O` does not). Every eligible span of
every declared dense seed is classified; there is no post hoc exclusion.
Spans shorter than 50 nt are not classified because molecule support is
defined by a 50-nt overlap.

## Cases

`benchmarks/expanded/synthetic.py` `generate_case`, one fresh data root
owned by this agent:

- **Dense jackpot (24)**: seeds `25700`-`25723`, `pairs=40000`,
  `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="jackpot"`,
  `umi_molecules=520`.
- **Clonal control (1)**: seed `25724`, same pairs/mode/molecules,
  `umi_pool="clonal"`.
- **Independent control (1)**: seed `25725`, same pairs/mode/molecules,
  `umi_pool="independent"`.
- **No-UMI control (1)**: seed `25726`, `pairs=2000`, no UMI arguments.
- **Sealed recovery case (1, no arm)**: the v18 `dense-25146` recipe
  (`pcr_jackpot`, seed `25146`, 40000 pairs, `umi_pool="jackpot"`,
  520 molecules) regenerated in a separate recovery root for V6 only.

Freshness, BEFORE this hash: a standalone-number search for all 27 seed
numbers found zero hits in the complete current board issue text, zero
hits in the 161 `PREDECLARATION-*.md` files under `/workspace` and
`/tmp/opencode`, zero hits as `[-_]s?SEED[-_.]` case-directory tokens, and
zero `"seed": SEED` fields in `origin/main`.

## Binaries

Two release binaries built from this predeclaration commit's tree
(benchmark-only files on top of `e925a36f`; no Rust source change), with
`CARGO_TARGET_DIR` the registered per-agent cache and `CARGO_INCREMENTAL=0`:

| arm | cargo features |
|---|---|
| `off` | none |
| `molecule` | `umi-copy-clamp`, `umi-independent-assigned-denominator-experiment` |

Their sha256 digests are recorded in `identity.txt` immediately after the
build and before any arm; V0 compares every invocation's binary to that
record. The tree contains no uncommitted Rust change.

## Arms (exactly 54 records, no retry)

- 24 dense seeds x {`off`, `molecule`}: 48 records.
- Clonal `25724` x `off`; independent `25725` x `off`: 2 records.
- No-UMI `25726` x {`off`, `molecule`}: 2 records.
- Determinism repeats on `25700`: `off-r`, `molecule-r`: 2 records.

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

After all 54 records every produced FASTA is hashed into `SEAL.sha256`,
and the seal is verified before any hidden truth is opened. Truth is then
opened post hoc: the unchanged canonical single-truth `score_output`
(`benchmarks/expanded/pcr_jackpot_umi_molecule.py`) gives
`T = truth31_union_recovery`, score, fraction, contig count and longest
contig for every arm. Hidden truth and molecule labels are never assembler
inputs.

## Validity gate V (all must hold)

- **V0** both binaries match their `identity.txt` digests.
- **V1** exactly the 54 declared labels are present once, every record is
  rc 0 with an output file and a stderr log, and `SEAL.sha256` verifies
  over every produced FASTA before truth is opened.
- **V2** `off-r-25700` == `off-25700` and
  `molecule-r-25700` == `molecule-25700` (output sha256).
- **V3** no-UMI mutual identity: `off-noumi == molecule-noumi`
  (output sha256); the common digest is the fresh case's own and is never
  compared to a cross-case constant.
- **V4** the classifier on the molecule-covered span returns
  `AMPLIFICATION` on the clonal control and `INDEPENDENT` on the
  independent control.
- **V5** informative baseline: `T(off) >= 0.5` on all 24 dense seeds.
- **V6** sealed v23 recovery: the regenerated `dense-25146` case reproduces
  the sealed v18 read and truth digests (R1 `b7b77170...`, R2
  `2d950c54...`, truth `ccb0524c...`), and the bound classifier on the
  sealed target span `[5,1268)` reproduces the sealed v23 target exactly:
  n=51, total=3874, max=96, share=0.0247805885, tiling=6, reaches,
  min depth=1, category `INDEPENDENT`.
- **V7** every case manifest records the declared family, seed, pairs,
  pool and molecule count, and every case's read digests are recorded
  before any arm.

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Aggregation and binding decision

`K` = number of eligible spans; `kI`, `kA`, `kX` = spans classified
`INDEPENDENT`, `AMPLIFICATION`, `INCONCLUSIVE`; `A_max` = maximum
molecule-implied abundance `n/520` over the `INDEPENDENT` spans (0 when
none). First applicable rule:

1. **INVALID** if any V fails.
2. **INCONCLUSIVE-NO-COMPONENT** if `K < 5`.
3. **AMPLIFICATION-OBSERVED** if `5*kA >= K` (at least 20% of spans).
4. **BOUNDARY-CHALLENGED** if `A_max >= 0.15`.
5. **BOUNDARY-CONSISTENT** if `kA == 0` and `5*kI >= 4*K` (at least 80%
   independent).
6. **MIXED** otherwise.

## Interpretation rule (bound)

- **BOUNDARY-CONSISTENT**: the v23 `INDEPENDENT` reading generalizes to
  the fresh differential components, and molecule independence does not
  imply supplementary eligibility: every `INDEPENDENT` component's
  molecule-implied abundance is below the existing 15% boundary. No gate,
  cap, threshold, boundary or default change is justified; the feature
  stays default-off.
- **AMPLIFICATION-OBSERVED**: at least a fifth of the differential
  components are amplification-driven, so the v23 verdict does not
  generalize as a class. The per-span distribution is reported and any
  follow-up needs a new predeclaration.
- **BOUNDARY-CHALLENGED**: at least one `INDEPENDENT` component reaches
  15% molecule-implied abundance. The boundary interaction is a new
  question needing its own predeclaration; no gate changes here.
- **MIXED**: neither strong claim holds; the per-span distribution is
  reported with no generalization claim.
- **INCONCLUSIVE-NO-COMPONENT**: fewer than five eligible spans; no
  discrimination claim.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `K >= 5`; the sealed v21 dense panel differed between uncapped and
  clamped output on all 96 seeds, with a median FASTA byte difference of 36
  and 35 seeds at 50 bytes or more, so 24 fresh seeds should yield several
  eligible spans.
- **P3**: most spans are `INDEPENDENT` and `A_max < 0.15`, matching the v23
  target (51/520 = 9.8%) and the dense molecule depth.
- **P4**: any `AMPLIFICATION` span is short or near an assembly edge, where
  few molecules overlap.

## Stop rule

Exactly the 54 declared records and the declared cases: no early stop, no
seed shopping or replacement, no extra seed, pool, cap, binary or arm, no
retry, no second determinism repeat, no post hoc exclusion, no threshold
change. A host kill is resumed only by the declared rule; three kills stop
the experiment as `blocked`. A failure is recorded, not rescued.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth, one
fresh dense panel and two metric-validation controls. Exact UMI equality is
the declared molecule identity; matching is a structural count, not proof
of fragment truth. Molecule-implied abundance is a support count over the
declared pool, not a calibrated mixture estimate. The v23 recovery is a
read-only re-derivation of already sealed numbers. This experiment makes no
MiCall, physical, RAM, timing, qualification, Psi, admission, promotion or
enablement claim. The feature stays default-off; nothing is enabled or
integrated.
