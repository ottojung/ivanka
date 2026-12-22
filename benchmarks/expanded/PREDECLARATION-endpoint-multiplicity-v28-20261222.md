# Predeclaration v28: UMI-free pair-identity multiplicity as an amplification discriminator on the sealed v27 probes

Written and hashed BEFORE any v28 case is regenerated and BEFORE any v28
measurement runs. Source reading, branch setup, hash verification, freshness
checks and tests may run before or after this hash. The cases, prefix
lengths, thresholds, statistics, validity gates, aggregation, decision rule,
interpretation and stop rule below may not change after this hash; any
change requires a new predeclaration.

This is a NEW predeclaration. It does not amend v27. v27 stays exactly as
sealed (`NEITHER-SEPARATES`); nothing in it is widened, reinterpreted or
rerun. No assembler arm runs in v28.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this experiment makes no
  RAM, timing, admission or qualification claim.
- Agent: `IPkc6U1ct0r6yIOwFNyP0I-garment` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The delegated task and
  the issue place this Ivanka P1 work here; no host-placement direction in
  the issue restricts it.
- Repository: <https://github.com/ottojung/ivanka.git>. Own isolated
  worktree `/tmp/opencode/IPkc6U-x0Ksvf-v28-20261222/ivanka` of the
  isolated clone `/tmp/opencode/tGpXFb7-x0Ksvf-v27-20261222/ivanka`; no
  shared checkout is edited.
- Work branch: `work/x0Ksvf-endpoint-v28-20261222`, started at the sealed
  v27 tip `d0353f27`.
- `origin/main` fetched before this hash:
  `07734d2926b7c4809bda589282f4f8375cce13c8`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it.
- No Rust source changes. This experiment adds only benchmark, test and
  evidence files and runs no assembler and no Rust build.

## Recovery-first: what is read, not repeated

- v27 is sealed at `d0353f27` with verdict `NEITHER-SEPARATES`. Its
  evidence directory `benchmarks/expanded/x0Ksvf-boundary-semantics-v27-20261222/`
  was verified read-only before this hash: `SEAL.sha256`
  `a7d1b496b36565e716d6183de116eaf7a6e9cf0049d16708cbeed7091fb7583d`
  over 30/30 FASTA, `SHA256SUMS`
  `9869d727e751af6ec0d0380190871ddf312ff0b8e6dfbfebe763396e76a45e69`
  over 67 files. Its binding predeclaration is `22bbbd01...` at `2516fa63`.
- The sealed inputs read by v28 are `verdict-v27.json` (sha256
  `9c6080fe31ed2db432d0d7ad4a36808ee8bd1f1c56b3d9dea80a06bb43006219`)
  and `cases-manifests.json` (sha256
  `c72b6e081ff3b2ff16847ddf285bbb7b597dd9e305e4fc03125d18524048b91e`).
- Zero v27 arms are rerun. No assembler executes. The v27 case data root is
  no longer present; v28 regenerates the exact declared cases
  deterministically from the same generator at the same commit and accepts
  them only if every read and truth digest equals the sealed manifest
  (V1). This is an input recovery check, not a v27 result.

## Question

v27 found that the 15% supplementary boundary separates neither molecule
count (`A = n/520`) nor declared pair abundance
(`PA = copies_support/total_pairs`) between known-independent F probes and
known-amplification-dominated Z probes: `sepA = -0.57143`,
`sepP = -1.0`, verdict `NEITHER-SEPARATES`. It also recorded, descriptively,
that five of the ten Z probes were labelled `INDEPENDENT` by the unchanged
v26 classifier even though 39 ladder molecules and 96% of pair mass
dominate them.

v28 asks a different question on exactly the same sealed rows: does the
production-observable, UMI-free pair-identity multiplicity - how many read
pairs share the same two 5' read prefixes - separate those F probes from
those Z probes, and does it flag the amplification-dominated rows that the
classifier called `INDEPENDENT`? Unlike molecule count, this statistic needs
no `UB:Z` tag and no truth at measurement time; unlike the declared pair
abundance, it is computed from the observed reads rather than from the
declared mixture schedule.

## Definitions

For one read pair, with `R1` and `R2` the read sequences as written:

- `prefix_k(R)` = the first `k` bases of `R`.
- endpoint key at prefix length `k`:
  `key_k = (min(prefix_k(R1), prefix_k(R2)), max(prefix_k(R1), prefix_k(R2)))`.
  The lexicographic ordering makes the key invariant to the generator's
  per-pair mate-strand swap; it does not depend on any reference, truth,
  UMI or quality value.
- supporting pairs of a span `[start,end)`: the pairs whose
  evaluation-only fragment interval
  `[fragment_start, fragment_start+fragment_insert]` from the sealed case's
  `hidden-truth/molecule-labels.json` overlap `[start,end)` by at least 50
  nt. This is exactly the v27 classifier's overlap rule, applied to pairs
  instead of molecules.
- multiplicity of a key = number of supporting pairs with that key.
- `D_k(span)` = the maximum multiplicity at prefix length `k`.
- `dup5_k(span)` = the fraction of supporting pairs whose key multiplicity
  is at least 5.
- `distinct_k(span)` = the number of distinct keys among supporting pairs.
- Primary statistic: `k = 20` and `D_hi = 10`. A row is
  **endpoint-AMPLIFIED** if `D_20 >= 10`, else **endpoint-INDEPENDENT**.
- `fE` = fraction of F probes endpoint-AMPLIFIED; `zE` = fraction of Z
  probes endpoint-AMPLIFIED; `sepE = zE - fE` (positive means the statistic
  calls amplification-dominated rows amplified more often than
  known-independent rows).
- Descriptive only: the same quantities at `k` in `{12, 16, 25}`, the top
  key share, and the per-row `D_k`, `dup5_k`, `distinct_k`.

## Rows

Exactly the sealed v27 rows, read from `verdict-v27.json` and unchanged:

- **F probes (7):** the `FREE` rows with category `INDEPENDENT`. Each is
  ladder-free by v27 V8.
- **Z probes (10):** the declared ladder region of each eligible localized
  mixture seed. Each has `ladder_support = 39` and `copies_support >= 11960`
  by v27 V9.

No row is added, dropped or reclassified by v28. The five Z probes that v27
labelled `INDEPENDENT` (seeds `26013`, `26014`, `26015`, `26016`, `26018`)
are reported separately as the repair subset.

## Cases

One at a time, in a v28-owned scratch root, deleted immediately after its
analysis; the same declared parameters as v27:

- The 10 eligible localized mixture seeds `26007`, `26008`, `26009`,
  `26010`, `26012`, `26013`, `26014`, `26015`, `26016`, `26018` with
  `pairs=12441`, `umi_mode=PCR_JACKPOT_UMI_MODE`, `umi_pool="mixture"`,
  `umi_molecules=520`, and ladder regions `[0,1500)` for `26007`-`26010`,
  `26012` and `[4000,5500)` for `26013`-`26016`, `26018`.
- Controls: clonal `26019` and independent `26020`, `pairs=40000`, same
  mode and molecule count, `umi_pool="clonal"` / `"independent"`.

The v27 ineligible seeds `26011` and `26017` are not regenerated because they
contribute no F or Z row. Seeds are deliberately reused: the sealed spans are
defined on exactly these cases, and V1 pins their bytes. A fresh seed would
break the readback link. No case is kept after analysis.

## Validity gate V (all must hold)

- **V0 sealed inputs:** the v27 `SEAL.sha256` verifies over 30/30 FASTA,
  `SHA256SUMS` verifies over its files, and `verdict-v27.json` and
  `cases-manifests.json` match the two pinned digests above.
- **V1 case identity:** for every one of the 12 regenerated cases, the
  manifest's `sha256` entries for `reads/R1.fastq.gz`, `reads/R2.fastq.gz`,
  `hidden-truth/haplotypes.fasta` and `hidden-truth/molecule-labels.json`
  equal the sealed `cases-manifests.json` entries exactly.
- **V2 row replay:** for every one of the 17 sealed rows (7 F, 10 Z),
  re-running the unchanged v27 classifier and support breakdown on the
  regenerated case reproduces the sealed row exactly: `molecules`,
  `total_reads`, `max_molecule_reads`, `max_molecule_share`,
  `greedy_tiling`, `tiling_reaches`, `min_molecule_depth`, `category`,
  `ladder_support`, `independent_support`, `ladder_reads`,
  `independent_reads`, `copies_support`, `pair_abundance`, `abundance`
  (integers exact; floats within `1e-12`).
- **V3 UMI identity:** every regenerated case has zero UMI collisions
  (matches the sealed `umi_collisions = 0`).
- **V4 stratum structure:** in every mixture case the first 39 molecules'
  fragment intervals lie inside the declared ladder region, and the F rows
  have `ladder_support == 0` while the Z rows have `ladder_support == 39`.
- **V5 read pairing:** R1 and R2 carry the same number of records with
  matching names for every case.
- **V6 controls:** the clonal control is endpoint-AMPLIFIED (`D_20 >= 10`)
  and the independent control is endpoint-INDEPENDENT (`D_20 < 10`).

If V fails the verdict is **INVALID** with the named failing gate and no
other claim is made.

## Aggregation and binding decision

First applicable:

1. `INVALID` if V fails.
2. `ENDPOINT-SEPARATES` if `zE == 1.0` and `fE == 0.0`.
3. `ENDPOINT-PARTIAL` if `sepE >= 0.5`.
4. `ENDPOINT-NOT-SEPARATES` if `sepE <= 0.0`.
5. `ENDPOINT-MIXED` otherwise.

The repair subset is reported descriptively: how many of the five
v27-`INDEPENDENT` Z probes are endpoint-AMPLIFIED. It does not change the
binding decision.

## Interpretation rule (fixed above, applied from the verdict)

- `ENDPOINT-SEPARATES`: UMI-free pair-prefix multiplicity distinguishes
  amplification-dominated from independent evidence on these rows, and the
  `INDEPENDENT` category's false positives on ladder-dominated spans are
  repaired by a duplicate-aware reading. This is evidence for a future
  assembler-side proposal; it authorizes no gate change by itself.
- `ENDPOINT-PARTIAL` or `ENDPOINT-MIXED`: some rows separate and some do
  not; no general claim, and the per-row margins define what a successor
  would need to fix.
- `ENDPOINT-NOT-SEPARATES` or `INVALID`: no claim. The 15% boundary's
  failure is not repaired by this statistic on this evidence.

In every case this experiment changes no Rust source, gate, cap, threshold,
boundary, default, MiCall, main or maxloop/next state. The feature stays
default-off.

## Predictions recorded before the run

- **P1**: V holds.
- **P2**: `fE == 0` (every F probe has `D_20 <= 4`).
- **P3**: `zE == 1` (every Z probe has `D_20 >= 100`).
- **P4**: verdict `ENDPOINT-SEPARATES`.
- **P5**: all five v27-`INDEPENDENT` Z probes are endpoint-AMPLIFIED.
- **P6**: clonal control `D_20 >= 1000`; independent control `D_20 <= 5`.
- **P7** (descriptive): the same complete separation holds at
  `k = 12, 16, 25` with `D_hi = 10`.

## Stop rule

Exactly the 12 declared case regenerations, each analyzed once and deleted.
No assembler arm, no retry, no second case, no seed shopping or replacement,
no extra prefix length or threshold in the binding rule, no post hoc
exclusion, no threshold change. A generation or readback failure is
recorded as INVALID, not rescued by a different seed.

## Limits

Native-only HXB2 synthetic data, one insert length and one pair depth. Read
pair prefix identity is a proxy for exact original-fragment identity:
sequencing errors split one molecule's copies across keys (it under-counts)
and two independent molecules with identical fragment coordinates merge
(it over-counts). The statistic is measured with truth-based span
assignment, exactly like the v27 classifier; a production implementation
would need its own read-level clustering and its own predeclaration. The Z
probe is a declared interval, not a selected component. No claim is made
about the assembler's actual pair-identity accounting, about any gate, or
about MiCall, physical, RAM, timing, qualification, Psi, admission,
promotion or enablement. The feature stays default-off; nothing is enabled
or integrated.
