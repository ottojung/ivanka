# v32: pair-prefix consumption on a real reaching supplementary cohort

Issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning`, agent
`PtPifdej7HnS4fKp2G3igc-danube` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified). Repository
<https://github.com/ottojung/ivanka.git>, own isolated clone
`/tmp/opencode/PtPif-x0Ksvf-v32-20261223/ivanka`; no shared checkout edited.
Branch `work/x0Ksvf-pair-prefix-consumption-v32-20261223`, started at the
delivered v31 tip `17b0f796`. `origin/main` `f1b41dd5` fetched; `AGENTS.md`
`d2e35146` and Intent 021 `9205af50` read at it.

Binding predeclaration:
`benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v32-20261223.md`
sha256 `8a58e13557ba68f1601c403d0071a8e02d5d23ed238674f0396bd4e8d57d7d84`,
committed at `abd3fce1` before any binding arm. This report summarizes; the
hashed predeclaration governs.

## Recovery-first

Verified read-only, never rerun:

- v31 `SHA256SUMS` sha256
  `574934e37a22a0c7e12094f561266ad17e81194b410abf69b3211c86ef66d3e8`,
  `sha256sum -c` OK over 9 files; its `decision.tsv` is header-only.
- v30 `SHA256SUMS` `910fb325...`; v29 `SHA256SUMS` `b47f0587...`.
- Sealed v28 verdict `dd48b5b5...`; sealed v23 verdict `e779de15...`, its
  target FASTA `89a1aa72...` and predeclaration `c056fa5a...`.
- v30 predeclaration `d4650b6b...`; v29 predeclaration `ce6e9016...`.

The v31 cohort (seeds 25146/25650/25651) is not reused: all three of its
arms produced zero consumption rows. No sealed arm from any experiment was
rerun.

## Reachability screen (disclosed, not an endpoint)

The v31 rule had never produced a real decision row. A single ON run per
case over the two complete 15% mixed-viral families of the canonical 464-case
P1 synthetic cohort (32 cases) found exactly two eligible components in
every case and one `IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION` row in 21 of
32. `reachability.tsv` sha256
`ba6f7a01509f64904c2e0ffcc93a665def879f69569479d8c3ac2a3a46817949`
records the per-case rc, eligible count, row count and log/FASTA digests;
the 32 screen logs are included under `screen/`. The screen is feasibility
only and none of its rows is a v32 endpoint.

## Cohort

Both complete families `hcv_v3_15pct` and `hcv_hiv_15pct`, all 16 seeds
each, 32 cases, no seed dropped. Each is an HXB2-derived two-truth mixture
(HCV target plus a 15% HIV or HCV-subtype-3 second truth), 10,000 read pairs,
from the canonical P1 synthetic cohort at
`/mnt/slow-drive/workspace/ivanka-synthetic-abundance15-464-20261117`
(cohort seal `cohort.json` sha256 `90990f61...`). Per-case manifest and
read/truth digests were re-derived from the data and are pinned in
`cohort.tsv` sha256 `c0ac3ab5...`. No case was regenerated or edited.

## Arms

64 arms, no retry, at most eight concurrent: per case OFF then ON, each with
an empty child environment, `RLIMIT_AS` 4 GB, `RLIMIT_CPU` 2400 s,
`RLIMIT_CORE` 0 and a 900 s wall timeout. All 64 exited 0 and wrote their
FASTA. Binaries built from this branch tip (no source change):

| arm | features | sha256 |
|---|---|---|
| OFF | none | `5510251943c9a66912789cd4a778270f60c536b5376752b1c7e8e65a705187d6` |
| ON | `independent-pair-prefix-consumption-experiment` | `37548c0333ea822d5c60ca54c38f7e2fc642aac08a7faddcf73d0d27bcb2cb20` |

## Result: GO

`decision.tsv` holds the 21 ON rows. Every one is
`dominated=false baseline=true selected=true`, so the rule preserved every
supplementary path the baseline selected:

| case family | cases | ON rows | dominated | baseline true | selected false |
|---|---|---|---|---|---|
| hcv_v3_15pct | 16 | 13 | 0 | 13 | 0 |
| hcv_hiv_15pct | 16 | 8 | 0 | 8 | 0 |

The summary values are 1436-1535 supporting pairs, 1410-1493 prefix
fragments and 1-3 copies of the largest fragment, i.e. nearly every pair is
its own fragment: this is diverse independent fragment evidence, not one
amplified family. `ON.fasta` equals `OFF.fasta` byte for byte on all 32
cases, consistent with no row being suppressed. The reach set reproduces
the pinned screen exactly (21 cases with one row, 11 with none), and the 32
ON FASTAs are byte-identical to the screen FASTAs; the logs differ only in
their elapsed-time line. In the 11 non-reaching cases the second path's
exclusive share sits at the 15% `choice::additional` boundary, so the
supplementary function is never called; this is reported, not retuned.

## Gates

| Gate | Result |
|---|---|
| G0 recovery and cohort digests | all match; `cohort.tsv` `c0ac3ab5`, seal `90990f61` |
| G1 default build | fmt clean; 224 unit tests pass; unchanged integration suites pass; clippy deny set rc 0 |
| G2 feature build | 274 unit tests pass; clippy deny set rc 0; binaries `55102519` / `37548c03` |
| G3 reachability and row identity | 64/64 rc 0; exact pinned reach set; every row `selected == baseline && !dominated` |
| G4 bounded diff | predeclaration and evidence directory only; no source change |
| G5 output correspondence | ON equals OFF on all 32 cases; no suppression to explain |

First-applicable decision: not INVALID (G0-G2, G4 hold, all rc 0, reach set
matches), not NO-GO (row identity and G5 hold), not INCONCLUSIVE (21
baseline-true rows), therefore **GO**.

## Interpretation

On this real sealed P1 cohort the consumption rule reached 21 genuine
supplementary decisions and never falsely suppressed the 15% minor-strain
path: the prefix support is fragment-diverse and the decision is unchanged.
This is a no-false-suppression result. It is **not** a demonstration that
the rule catches PCR amplification: no real row was dominated, so the
suppression branch is witnessed only by the existing unit-test model panel,
not by this cohort. The rule stayed default-off and no gate, cap,
threshold, boundary, default, MiCall, main or maxloop/next state changed.

## Limits

Two mixed-viral families at one abundance level, native-only synthetic
cases, no MiCall, no physical sample and no full 464-case P1 campaign. The
prefix-component count is a heuristic fragment estimate, not molecule
identity. Reachability is 21/32 within the cohort; no per-case
generalization beyond these families is claimed. No claim is made about
assembler alignment, MiCall, RAM, timing, qualification, Psi, admission,
promotion or enablement.
