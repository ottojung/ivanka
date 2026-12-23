# Predeclaration v31: assembler-side consumption of the tolerant pair-prefix multiplicity, default-off

Written and hashed BEFORE any v31 implementation is written and BEFORE any
v31 measurement runs. Source reading, clone and branch setup, digest
verification, case generation for input identity, the baseline build/test and
unit-test design may run before or after this hash. The predicate, thresholds,
feature name, cohort, arms, endpoints, validity gates, decision rule and stop
rule below may not change after this hash; any change needs a new corrective
predeclaration.

This is a NEW predeclaration. It does not amend v30, v30a, v29 or v28. The
sealed v28 result stays exactly as sealed (`ENDPOINT-SEPARATES`), the v29
production diagnostic stays as delivered (GO at `9b59a3b8`), and the v30
tolerant diagnostic stays as delivered (GO at `6ede644a`).

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this increment makes no RAM,
  timing, admission or qualification claim.
- Agent: `LdpSdFW6Fz5CAtLqUDG8jl-powerless` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and delegated
  task place this Ivanka P1 work here; the newest board page was read with no
  contrary host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Own isolated clone
  `/tmp/opencode/LdpSdF-x0Ksvf-consume-v31-20261222/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-pair-prefix-consumption-v31-20261222`, started at
  the delivered v30 tip `6ede644a712806eac1130b2559e73caff6cd6e37`.
- `origin/main` fetched before this hash:
  `07734d2926b7c4809bda589282f4f8375cce13c8`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it.

## Recovery-first: what is read, not repeated

Verified read-only in this clone before this hash:

- v30 `benchmarks/expanded/x0Ksvf-pair-prefix-tolerant-v30-20261222/SHA256SUMS`
  sha256
  `910fb325881f4dd115007716a2dd5d1612781d3acaafbfaa7dff57ba5bc1e1e5`,
  `sha256sum -c` OK over its 9 files.
- v29 `SHA256SUMS` sha256
  `b47f05879236727380778a803be838b07c3fc0ad6ca4e62e39e0b47ca8e1dfde`,
  `sha256sum -c` OK over its 11 files.
- Sealed v28 verdict `verdict-v28.json` sha256
  `dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`.
- Sealed v23 verdict `verdict-v23.json` sha256
  `e779de15cb7e9d2cfe1cf5cf5bde06645195dea3ef2f3a47707fe246e031b596`,
  its target FASTA `molecule-25146.fasta` sha256
  `89a1aa721316f11d2ec6803103a314543bdea385576c50dc8a2032cc384d76d8`,
  and its binding predeclaration sha256
  `c056fa5ad5cbe532408ffde057906b9a0fc69c779df8149d75413da01d7d10eb`.

Zero v27/v28 cases are regenerated. No sealed assembler arm is rerun. No
burned row is used to choose a threshold or a fixture. The v23 sealed result
is context: it classified the 25146 split-off component `INDEPENDENT`, the
clonal control `AMPLIFICATION` and the independent control `INDEPENDENT`
under exact-UMI molecule identity. This increment does not reinterpret it.

## Question and hypothesis

The v30 tolerant pair-prefix summary estimates how many original fragments
support one supplementary component without a UMI, molecule label, truth
span or reference: `fragments = distinct` radius-1 components and
`copies = max_multiplicity`. H31: consuming that estimate at the existing
supplementary-component decision removes a component whose support is one
PCR-amplified fragment family, while leaving genuinely diverse components
and the sealed 25146 split-off component selected exactly as before.

## Definitions and exact predicate

The v30 statistic is reused unchanged: `k = 20`, mate-canonical 5' pair
prefix, length-aware, `D_hi = 10`, `dup5 = 5`, 80,000-pair window, supporting
pairs assigned by the existing `Index::member_pair`. For one summary `s`:

- `dominated(s) = s.pairs > 0 && (s.distinct <= 3 || 2 * s.max_multiplicity >= s.pairs)`.
- `share = s.max_multiplicity / s.pairs` when `s.pairs > 0` (the predicate is
  the integer form of `s.distinct <= 3 || share >= 0.50`).
- `selected = baseline && !dominated(s)`, where `baseline` is the unchanged
  result of `single::threshold::supplement` for the same candidate.

The two thresholds are exactly the sealed v22 amplification classifier's
`n <= 3` or `share >= 0.50`, applied to prefix fragments instead of exact-UMI
molecules. They are not tuned on any v31 row. The rule is conservative: a
component with at most three fragments is dominated even when no single
family has half the pairs, and a component with four or more fragments is
dominated when one family holds at least half. This is a heuristic
amplification discriminator, not a proof of molecule count.

## Consumption site and fixed report line

The rule enters supplementary-component **selection** in
`single::supplement`, immediately after the unchanged
`threshold::supplement`. It can only remove a candidate the baseline already
accepted; it never adds one, changes a contig sequence, or affects the primary
component, `choice::additional` ranking, any gate, cap, existing threshold,
boundary, default, MiCall, main or maxloop/next state.

The fixed stderr line, emitted only when the feature is enabled:

`IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=<N> pairs=<P> fragments=<U> copies=<M> dominated=<true|false> baseline=<true|false> selected=<true|false>`

## Cohort identity (exact digests)

Three real generated HXB2 cases, one per role, generated deterministically by
the v18 tree commit
`48f7a9024acd6d21d828053a07364e31928f824d` with
`benchmarks.expanded.synthetic.generate_case(root, "pcr_jackpot", seed, 40000,
umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool=pool, umi_molecules=520)`:

| role | case directory | R1.fastq.gz | R2.fastq.gz | haplotypes.fasta | molecule-labels.json | manifest.json |
|---|---|---|---|---|---|---|
| T target | `pcr_jackpot-jackpot-m520-s25146` | `b7b7717041ad464205fff153fb14b9edebbe7c89277abdef94b46181d45a2250` | `2d950c5413f9e5b4622d8a86ad046e0ff86fe4273185414261dcbc59c162222d` | `ccb0524c9b019bf23264121b4ad47003c28ed12a34f6eca383c0564160473679` | `4520e842da9c5be277e68457683a98e3fb540d32eb3d99a00ef4d48538df82ad` | `0190208d0627998c845d131f40bd9b826eec0fb14f295973fb6d6b5f8d618610` |
| C clonal control | `pcr_jackpot-clonal-m520-s25650` | `2cc811c5d75b1ed14bb8f9fb073b76ae45e911222405df71e8c07156953c3c95` | `e34e350d8f82620fd6b3b009e1ae7ef4ab5517764cb3f908763700069f239538` | `807fe938194e2748b374c8678e40028001ed23ad2455a279417865f36a758a56` | `ecae8376024c9f751cf0b064da039093d3cb8327b7b6d9b0951484f9216b6c1b` | `85b17b226cd0df3ace641a2d68247b7032c63198909ab8361bad1c888f133ab1` |
| I independent control | `pcr_jackpot-independent-m520-s25651` | `1bdecfac4076a98c4c0385fab741f1b69695c8a579c7953aedbe2649e54b517c` | `78f554d87170961fb1de28cfd62d15e5922f07be870e9e65d43f6a371a1bb2d1` | `f250a0fa202590d85b5dca73b6a0decaff0aedf3d29f42efaee25e00cab57c18` | `38a5ac0fd857198623cf0517231a3023fb1aa82b650b5813a1eb5a92e422ec52` | `cef218c7192e4e718d7f274b8c26cb5fb38871ba78bdf3ff8ef6b1d5e047c36e` |

The T row reproduces the sealed v18 `dense-25146` manifest exactly
(`case manifest 0190208d...` is the sealed digest). C has `umi_molecule_count
= 1` and I has `520`, as in the sealed v22 predeclaration. Case generation was
an input-identity step only; no assembler arm had run when this hash was
written.

## A/B arms

Exactly three new arms, no retry, each
`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT` with an empty child
environment and the existing native resource limits:

1. `ON-T` consumption binary on T;
2. `ON-C` consumption binary on C;
3. `ON-I` consumption binary on I.

The paired baseline is the in-run unchanged `baseline` field on the same
arm, not a separate run: the feature computes the historical decision and the
consumed decision from the same reads, prints both, and applies only the
consumed one. No sealed arm is rerun, and no off arm is launched. The model
arms are the sealed v30 panel summaries evaluated by the pure predicate in
unit tests; they are not assembler runs.

## Model panel expectations (fixed from the sealed v30 values)

`Summary::from_components(pairs, components)` with the declared components:

- A jackpot model `(860, [840] + 20 x [1])`: dominated true.
- B diverse `(50, 50 x [1])`: dominated false.
- C repeats `(200, [200])`: dominated true.
- D low depth `(9, [9])`: dominated true.
- Boundary `(10, [5,2,2,1])`: dominated true (share exactly 0.50).
- Just below `(11, [5,2,2,2])`: dominated false.
- Three fragments `(100, [98,1,1])`: dominated true (the declared
  conservative cost of the `n <= 3` bound).
- Four balanced `(100, [25,25,25,25])`: dominated false.
- Empty `(0, [])`: dominated false.

## Deterministic tests (12 new; expected feature total 262 + 12 = 274)

`decision.rs`: T1 jackpot_model_is_dominated; T2 diverse_haplotypes_are_not_dominated;
T3 repeats_are_dominated; T4 empty_is_not_dominated; T5
exact_half_share_is_dominated; T6 just_below_half_share_is_not_dominated; T7
three_fragments_are_dominated; T8 four_balanced_fragments_are_not_dominated.

`selection.rs`: T9 baseline_false_is_never_selected; T10
baseline_true_and_dominated_is_suppressed; T11
baseline_true_and_diverse_is_kept; T12 report_line_is_fixed.

Existing v29/v30 tests stay in the same feature build because consumption
implies tolerant implies exact; no sealed row is regenerated or invented.

## Implementation scope (exact inventory)

- `Cargo.toml`: one new feature
  `independent-pair-prefix-consumption-experiment = ["independent-pair-prefix-tolerant-experiment"]`.
- `src/assembler/run/read_backed/ranking/independent/single/pair_prefix/mod.rs`:
  cfg the consumption module.
- `.../pair_prefix/consume.rs`: predicate, decision, report line and the
  `selected` entry point.
- `.../single/mod.rs`: two cfg-gated lines around the unchanged threshold call.
- `.../single/tests/mod.rs`: cfg module.
- `.../single/tests/consume_tests/{mod.rs,decision.rs,selection.rs}`: the
  twelve tests.
- `benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v31-20261222.md`.
- `benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v31-20261222/`:
  `REPORT.md`, `decision.tsv`, `COMMANDS.txt`, the three arm logs and FASTAs,
  and `SHA256SUMS`.

No Python source changes are planned, so the ruff condition is vacuous unless
a runner script is added; if one is added it is listed by a corrective
predeclaration and must pass ruff.

## Validity gates and fixed decision rule

- **G0 recovery input:** the v30 and v29 `SHA256SUMS` digests above match and
  verify; the sealed v28, v23 and v30-predeclaration digests match; every
  cohort input digest in the table matches.
- **G1 default unchanged:** `cargo fmt --all -- --check` is clean;
  `cargo test --locked` has exactly the 224 pre-change tests, all passing, and
  the new tests are feature-gated.
- **G2 consumption feature build:** `cargo test --locked --features
  independent-pair-prefix-consumption-experiment` passes 274 tests; the CI
  clippy deny set returns 0 with and without the feature and no warning in the
  new files.
- **G3 model panel:** every expectation above holds.
- **G4 bounded diff:** only the files listed above change; no existing
  constant, gate, cap, threshold, boundary or default is edited.
- **G5 real cohort:** every case emits at least one consumption row; on C
  every row has `dominated=true`, at least one row has `baseline=true`, and
  every row with `baseline=true` has `selected=false`; on I and T every row
  has `dominated=false` and `selected==baseline`.

Decision, first applicable:

1. **INVALID** if G0, G1, G2 or G4 fails, or a cohort input digest differs,
   or any cohort case emits zero consumption rows.
2. **NO-GO** if G3 fails; or any C row has `dominated=false`; or a C row with
   `baseline=true` has `selected=true`; or any I/T row has `dominated=true` or
   `selected!=baseline`.
3. **INCONCLUSIVE** if no C row has `baseline=true`.
4. **GO** otherwise.

## Interpretation rule

- **GO:** on this three-case real cohort the consumption predicate is inert on
  the independent control and the sealed 25146 split-off target, and it
  removes the clonal control's amplification-dominated supplementary
  selection. This supports a default-off assembler-side use of the v30
  statistic; it authorizes no gate, cap, threshold, boundary or default
  change and no P1-pass claim.
- **INCONCLUSIVE:** the baseline already rejected the clonal candidate, so
  this cohort cannot attribute any change to consumption; record it and do
  not retune.
- **NO-GO:** the rule either fails to suppress the jackpot or suppresses a
  diverse component; record the exact rows and do not rescue by retuning.
- **INVALID:** the cohort or recovery identity failed; no claim.

## Stop rule

One implementation increment on this branch. No v27/v28 case regeneration, no
sealed arm rerun, no retry, no threshold or prefix-length change, no radius
above 1, no gate consumption, no merge to main or maxloop/next. A failure is
recorded, not rescued by retuning on burned rows.

## Limits

Three native-only HXB2 synthetic cases, one insert-length family, no MiCall,
no physical sample and no full 464-case P1 campaign. The prefix-component count
is a heuristic fragment estimate, not a molecule identity: it can merge
distinct fragments through single-linkage chaining and can split one fragment
through errors to non-ACGT bytes. The clonal control is the only declared
amplification model in the cohort; the deterministic panel covers diverse,
repeat, low-depth and boundary summaries. No claim is made about assembler
alignment, MiCall, RAM, timing, qualification, Psi, admission, promotion or
enablement. The feature stays default-off.
