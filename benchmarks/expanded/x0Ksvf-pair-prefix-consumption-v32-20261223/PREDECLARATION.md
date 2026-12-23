# Predeclaration v32: pair-prefix consumption on a real reaching supplementary cohort

Written and hashed BEFORE any v32 binding arm runs. Source reading, clone
and branch setup, digest verification, reachability screening, the baseline
build/test and evidence scripting may run before or after this hash. The
cohort, binaries, arms, reachability expectation, validity gates, decision
rule, interpretation rule and stop rule below may not change after this
hash; any change needs a new corrective predeclaration.

This is a NEW predeclaration. It does not amend v31, v31a, v30, v30a, v29
or v28. The v31 real-cohort endpoint stays exactly as sealed (INVALID, zero
consumption rows); its burned cohort (seeds 25146/25650/25651) is not reused
here. No sealed v23/v27/v28/v29/v30/v31 arm is rerun.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this increment makes no
  RAM, timing, admission or qualification claim.
- Agent: `PtPifdej7HnS4fKp2G3igc-danube` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and delegated
  task place this Ivanka P1 work here; the issue was read at
  `2026-12-23T00:21:06Z` with no contrary host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Own isolated clone
  `/tmp/opencode/PtPif-x0Ksvf-v32-20261223/ivanka`; no shared checkout is
  edited.
- Work branch: `work/x0Ksvf-pair-prefix-consumption-v32-20261223`, started
  at the delivered v31 tip
  `17b0f796fc41f97891d5282c1acb9d74658fbfe2`.
- `origin/main` fetched before this hash:
  `f1b41dd5dacd38753144d8fb3e328dee9e880a1c`. `AGENTS.md` (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it.
- No Rust, Cargo or test source changes. This experiment adds only the
  predeclaration and evidence files and runs the already delivered
  default-off feature; the feature remains default-off.

## Recovery-first: what is read, not repeated

Verified read-only in this clone before this hash:

- v31 `benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v31-20261222/SHA256SUMS`
  sha256
  `574934e37a22a0c7e12094f561266ad17e81194b410abf69b3211c86ef66d3e8`,
  `sha256sum -c` OK over its 9 files; its `decision.tsv` holds only the
  header (zero real-cohort rows).
- v30 `SHA256SUMS` sha256
  `910fb325881f4dd115007716a2dd5d1612781d3acaafbfaa7dff57ba5bc1e1e5`.
- v29 `SHA256SUMS` sha256
  `b47f05879236727380778a803be838b07c3fc0ad6ca4e62e39e0b47ca8e1dfde`.
- Sealed v28 verdict `verdict-v28.json` sha256
  `dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`.
- Sealed v23 verdict `verdict-v23.json` sha256
  `e779de15cb7e9d2cfe1cf5cf5bde06645195dea3ef2f3a47707fe246e031b596`,
  its target FASTA `molecule-25146.fasta` sha256
  `89a1aa721316f11d2ec6803103a314543bdea385576c50dc8a2032cc384d76d8`,
  and its predeclaration sha256
  `c056fa5ad5cbe532408ffde057906b9a0fc69c779df8149d75413da01d7d10eb`.
- v30 predeclaration sha256
  `d4650b6bd8a907cce7ce9ebf5f46c03f4284c8ae14bc51e23dc9d8d8a31e162c`;
  v29 predeclaration sha256
  `ce6e9016a06b836a85c57c34a638ca0fa9cfdbf909a1bf4824a4f30687bde22b`.

## Reachability screen (disclosed, not a v32 arm)

The v31 cohort never reached the supplementary decision, so this experiment
first establishes reachability on the canonical P1 synthetic cohort. With
the ON binary sha256
`37548c0333ea822d5c60ca54c38f7e2fc642aac08a7faddcf73d0d27bcb2cb20`
and the same empty-environment/native-limit invocation as the arms below,
each of the 32 cases of the two 15% mixed-viral families
(`hcv_v3_15pct`, `hcv_hiv_15pct`) was run once. Every case produced exactly
two eligible components; 21 of the 32 cases emitted exactly one
`IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION` row. `reachability.tsv` (sha256
`ba6f7a01509f64904c2e0ffcc93a665def879f69569479d8c3ac2a3a46817949`)
records case, rc, eligible count, consumption row count, and the log and
FASTA digests. The screen is a feasibility observation only: none of its
rows is a v32 endpoint, no case was dropped or added on its outcome after
the fact, and v32 reruns both arms on every case.

## Question and hypothesis

The v31 rule consumes the tolerant pair-prefix multiplicity at the
supplementary selection, but it was never exercised by a real assembler
decision. H32: on the canonical 15% mixed-viral families, where a second
long path is kept as a supplementary candidate, the real pair-prefix
support is fragment-diverse, so the rule preserves every baseline-selected
supplementary path and the OFF and ON FASTAs are byte-identical. A row that
is amplification-dominated and suppressed is a legitimate positive
observation, not a violation; the identity `selected = baseline && !dominated`
and the output correspondence are what the experiment tests.

## Definitions (v30/v31 statistic, unchanged)

`k = 20`, mate-canonical 5' pair prefix, length-aware, `D_hi = 10`,
`dup5 = 5`, 80,000-pair window, supporting pairs assigned by the existing
`Index::member_pair`. For one summary `s`:

- `dominated(s) = s.pairs > 0 && (s.distinct <= 3 || 2 * s.max_multiplicity >= s.pairs)`.
- `selected = baseline && !dominated(s)`, where `baseline` is the unchanged
  result of `single::threshold::supplement` for the same candidate.

Fixed stderr line, emitted only when the feature is enabled:

`IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=<N> pairs=<P> fragments=<U> copies=<M> dominated=<true|false> baseline=<true|false> selected=<true|false>`

## Cohort

The two complete 15% mixed-viral families of the canonical 464-case P1
synthetic cohort, all 16 seeds of each, no seed dropped:
`hcv_v3_15pct` and `hcv_hiv_15pct`, 32 cases. Each is an HXB2-derived
two-truth mixture with declared fractions 0.85/0.15 (HCV target plus a
15% HIV or HCV-subtype-3 second truth) and 10,000 read pairs. Data root:
`/mnt/slow-drive/workspace/ivanka-synthetic-abundance15-464-20261117`;
cohort seal `cohort.json` sha256
`90990f6109553347d37f7754cde63398a4dce57c388f90c2ce4b648530bfdfe4`.
Per-case manifest and read/truth file digests were re-derived from the data
and are pinned in `cohort.tsv` (sha256
`c0ac3ab51ed8c452ad6d6d4441f6011d5bce9bcc1ac6d81965a12b7d7b2b933a`).
No case is regenerated or edited.

## Binaries and arms

Built from this branch tip (no source change) with the pinned toolchain:

| arm | cargo features | sha256 |
|---|---|---|
| `OFF` | none | `5510251943c9a66912789cd4a778270f60c536b5376752b1c7e8e65a705187d6` |
| `ON` | `independent-pair-prefix-consumption-experiment` | `37548c0333ea822d5c60ca54c38f7e2fc642aac08a7faddcf73d0d27bcb2cb20` |

Exactly 64 arms, no retry: for every case in `cohort.tsv` order, `OFF` then
`ON`, each

`--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT`

with an empty child environment, `RLIMIT_AS` 4,000,000,000 bytes,
`RLIMIT_CPU` 2,400 s, `RLIMIT_CORE` 0, a 900 s wall timeout, and at most
eight arms concurrently. Every command and rc is recorded; a non-zero rc
is a validity failure, not a retry.

## Reachability expectation

From the pinned screen, exactly these 21 cases must emit exactly one ON row:
`hcv_v3_15pct-s000,s001,s002,s003,s005,s008,s009,s010,s011,s012,s013,s014,s015`
and `hcv_hiv_15pct-s001,s002,s003,s004,s009,s011,s012,s014`; the other 11
cases must emit none. The exact set is the one in `reachability.tsv`, pinned
by digest, not a post-hoc choice.

## Validity gates

- **G0 recovery and input:** every digest in Recovery-first matches, the
  cohort seal and `cohort.tsv` digests match, and every cohort case's
  manifest digests equal the data.
- **G1 default unchanged:** `cargo fmt --all -- --check` is clean; the default
  unit suite has exactly its 224 pre-change tests, all passing, and the
  unchanged integration suites pass; the deny-set clippy returns 0 without the
  feature.
- **G2 feature build:** `cargo test --locked --features
  independent-pair-prefix-consumption-experiment` passes (the v31 total 274),
  the deny-set clippy returns 0 with the feature and no warning in the
  pair-prefix files, and both release binaries match the table above.
- **G3 reachability and row identity:** every arm rc is 0 and writes its
  FASTA; ON rows occur exactly on the 21 expected cases, one row each, and
  none elsewhere; every row satisfies `selected == (baseline && !dominated)`.
- **G4 bounded diff:** only
  `benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v32-20261223.md`
  and `benchmarks/expanded/x0Ksvf-pair-prefix-consumption-v32-20261223/`
  are added; no source, Cargo, test, gate, cap, threshold, boundary or
  default changes.
- **G5 output correspondence:** for every case, if every ON row has
  `selected=true` then `ON.fasta` equals `OFF.fasta` byte for byte; if a row
  has `selected=false`, `ON.fasta` omits exactly the contig(s) that `OFF.fasta`
  has and no ON contig is absent from OFF.

## Decision, first applicable

1. **INVALID** if G0, G1, G2 or G4 fails, any arm rc is non-zero, a cohort
   input digest differs, or the ON row set differs from the reachability
   expectation (including a case with two rows).
2. **NO-GO** if G3's row identity fails, a row has `baseline=false` and
   `selected=true`, or G5 fails.
3. **INCONCLUSIVE** if zero rows have `baseline=true`.
4. **GO** otherwise.

## Interpretation rule

- **GO:** on this 32-case real cohort the consumption rule reached N>=1 real
  decisions, every decision is exactly `baseline && !dominated`, and the
  assembler outputs changed only where the rule suppressed. If no row is
  dominated, this is a no-false-suppression result on diverse 15%
  supplementary evidence, not a demonstration that the rule catches PCR
  amplification; that distinction is reported explicitly.
- **INCONCLUSIVE:** no baseline-selected row was reached; the cohort cannot
  attribute any decision to consumption.
- **NO-GO:** the rule changed a decision inconsistently or altered output
  without a suppression; record the exact rows and do not retune.
- **INVALID:** the cohort or binary identity failed; no claim.

## Stop rule

One experiment increment on this branch. No code change, no v31 cohort reuse,
no sealed arm rerun, no retry, no threshold or prefix-length change, no gate
consumption, no merge to main or maxloop/next.

## Limits

Native-only HXB2-derived synthetic cases from two mixed-viral families, one
abundance level (15%), no MiCall, no physical sample and no full 464-case P1
campaign. The prefix-component count is a heuristic fragment estimate, not
molecule identity. The 11 non-reaching cases are reported, not dropped. The
cohort is a real sealed P1 cohort but the reachable subset is 21/32, so a
per-case generalization beyond these two families is not claimed. No claim is
made about assembler alignment, MiCall, RAM, timing, qualification, Psi,
admission, promotion or enablement. The feature stays default-off.
