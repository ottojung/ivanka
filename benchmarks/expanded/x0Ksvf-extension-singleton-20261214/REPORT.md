# Extension same-coordinate singleton admissibility

Agent: `L43e9vxkRTRDuxqnSxN33k-nominally` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there). Repository: <https://github.com/ottojung/ivanka.git>, isolated
clone `/workspace/L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214/ivanka`; no
shared checkout was edited. Evidence root:
`/workspace/L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214/evidence`.

## Verdict: GO under the binding R1-R7 rule

H-SINGLETON is supported on this panel and H-NOT-SPECIFIC is not: admitting
two distinct molecules at one coordinate when each was observed exactly once
restores the label-independent `SPLIT` assembly to its OFF score on 6 of 6
seeds, while the amplified `EXACT` case stays byte-identically suppressed.
The mechanism is confirmed for the extension coordinate gate. This is
native-only synthetic evidence for a default-off experiment seam; it is not
an integration, enablement or qualification claim.

## Predeclaration and board outage

`PREDECLARATION.md` sha256
`ea4371e2e42a03fd75487f1f2cd5a04c81ac2863bc321afdb41a51739cb08735`,
written and hashed at 2026-12-14T08:10:16Z before any declared case was
generated or any declared arm ran (first arm output 08:14:05Z). The board post
returned Skrynia HTTP 507 (`evidence/board-post-prereg.out`); board reads
work. The predeclaration was committed and pushed at `f4d7d7e6` before the
first case, as the durable pre-arm record. This is the disclosed board-write
outage, not a claimed post.

## Base and branch

- Base: `729ba110` (latest pushed x0Ksvf experiment tip; source under `src/`,
  `Cargo.toml` and the scoring modules identical to the v17 tip `e26bb679`).
- Work branch: `work/x0Ksvf-extension-singleton-20261214` at `f4d7d7e6`
  (two Otto-signed commits: `8ccdabff` feature and tests, `f4d7d7e6`
  predeclaration), pushed; remote tip matches.
- `origin/main` `f564e77c` was fetched. AGENTS.md `75d6965d` and Intent 021
  `9205af50` were read at it.

## Reconciliation (read, not repeated)

The newest board-visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z). The Dec 12-14 continuation is durable only in pushed
branches because board writes return 507. Seed 1082 was already investigated
by v11 (extension path exchange, copy max 56), v12 (extension gate dominates
at the corrected index), v17 (per-decision trace: no cap-class rejection;
single-molecule and single-coordinate classes; ON128 = ON64; +1688.00 at the
corrected index with truth 0.9478 -> 0.9949), the cap-binding matrix (ON128
byte-identical to ON64 at a binding dense target; cap truncation real but not
general on deep panels) and the B2 dense follow-up (`0602ced1`, NO-GO
G3/G5/G7). v15 established that under `SPLIT` labels the extension coordinate
gate - not the seed gate - is the only single gate that suppresses, because it
requires distinct coordinates in addition to distinct molecules. This
experiment follows that finding by changing the rule itself, which no prior
branch did.

## Hypothesis and mechanism

H-SINGLETON: the extension gate's coordinate-distinctness clause
misclassifies unamplified independent evidence as amplification. A coordinate
tie between two molecules each observed once is two independent fragments at
one placement geometry, not one repeated placement. The competing
H-NOT-SPECIFIC is that the coordinate clause carries the amplification
specificity, so relaxing it would also admit amplified evidence.

Default-off cargo feature `umi-extension-singleton-coordinate` (implies
`umi-multimolecule-strand-experiment`). In
`extension_helpers/choose/molecule/admissible/gate.rs` the pair test becomes

    molecule != other && count <= COPY_CAP
        && (at != there || (copies == 1 && count == 1))

only when the feature is enabled. The copy cap, the distinct-molecule
requirement, every other gate, ranking, output format and default are
unchanged. No reads are duplicated or synthesized.

## Binaries and arms

Release binaries from this working tree (`CARGO_TARGET_DIR` outside the
repository, `CARGO_INCREMENTAL=0`, `cargo build --release --locked`):

| arm | features | sha256 |
|---|---|---|
| off | none | `19de0dd4` |
| current | `umi-multimolecule-strand-experiment` | `6be6a9dc` |
| relaxed | `umi-extension-singleton-coordinate` | `cff0a0fe` |

`off` reproduces the sealed v17 OFF binary exactly. Every invocation was
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400. 84 arms over 28 cases.

## Cases

Fresh seeds 21000-21051 (all searched in every remote ref and in the live
board text; no match): sparse jackpot 21000-21005 as `EXACT` and as `SPLIT`
(10000 pairs, 13 molecules; `SPLIT` relabels only the UB:Z token, one fresh
unique UMI per pair, hidden truth copied byte-identically - verified per
case); independent-dense M=520 21010-21012; clonal 21020-21022;
dense jackpot M=520/20000 pairs 21030-21032; UMI collision 21040-21041; UMI
error 21042-21043; consumed target control 1082 (read/truth/label digests
matched the pinned v11 manifest); no-UMI identity 21050-21051.

## Results

Pool mean deltas against OFF on the same case (canonical single-truth
`score_panel`):

| pool | current | relaxed |
|---|---:|---:|
| SPLIT (6) | -374.67 | **0.00** |
| EXACT (6) | -374.67 | -374.67 |
| independent-dense (3) | +9921.09 | +9921.09 |
| clonal (3) | -155.16 | -155.16 |
| dense jackpot (3) | -36.54 | -36.54 |
| UMI collision (2) | -155.24 | -155.24 |
| UMI error (2) | -155.71 | -155.71 |
| target 1082 | +1688.00 | +1688.00 |
| no-UMI identity (2) | 0.00 | 0.00 |

Per-case detail is in `evidence/out/analysis-singleton.txt`. The relaxed arm
recovers the exact OFF scores on all six `SPLIT` seeds (357.33, 398.38,
331.13, 435.73, 398.63, 326.80; truth31 0.0297-0.0406), where the current rule
emitted an empty FASTA on all six. On `EXACT` the relaxed output is
byte-identical to the current output on 6/6. On every other pool it is
byte-identical to the current output on all cases. Seed 1082 is +1688.00 in
both arms, so the original v4 -1798.47 remains the pre-fix contig-origin
representation effect recorded by v17; this rule neither restores nor worsens
it.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| R1 integrity | **PASS**: 84 unique rc-0 records with output, SEAL 84/84, SPLIT transforms verified, identity byte-identical 2/2 |
| R2 SPLIT recovery | **PASS**: mean(relaxed - current) +374.67 >= 100, 6/6 non-negative, mean(relaxed - off) 0.00 >= -50 |
| R3 EXACT suppression | **PASS**: mean(relaxed - off) -374.67 <= -100, mean(relaxed - current) 0.00 <= 50 |
| R4 independent | **PASS**: mean(relaxed - current) 0.00 >= -10, mean(relaxed - off) +9921.09 >= 50 |
| R5 clonal | **PASS**: mean(relaxed - off) -155.16 <= 0 |
| R6 dense | **PASS**: mean(relaxed - current) 0.00 >= -50 |
| R7 collision/error | **PASS**: both mean(relaxed - current) 0.00 >= -50 |

Predictions: P1-P7 confirmed; P8 confirmed descriptively (seed 1082 is
+1688.00 in both arms, not the original -1798.47).

## Interpretation

The coordinate-distinctness clause is not required for amplification
specificity at this copy scale: with exact UMIs, a pair of singleton molecules
at one coordinate occurs in label-independent data but not in the amplified
jackpot, because amplification makes per-(molecule, coordinate) copy counts
far exceed one. The relaxed rule therefore separates the two on this panel
without any cap change. This does not show the rule is universally safe: the
copy scale matters, and a low-amplification jackpot (few copies per molecule)
could present singleton placements. That regime is untested here and is the
natural adversarial follow-up.

## Validation

- `cargo fmt --all -- --check` rc 0.
- `cargo test --locked --all-targets`: 221+51+13+6 passed, 0 failed.
- `cargo test --locked --all-targets --features umi-extension-singleton-coordinate`:
  237+51+13+6 passed, 0 failed.
- `cargo clippy --locked --all-targets -- -D clippy::correctness -D clippy::suspicious -D clippy::perf -D clippy::complexity`
  rc 0 for default and for the feature.
- `python benchmarks/reference_isolation.py`: PASS.
- 84/84 arms rc 0 with output, 84 unique records, SEAL 84/84
  `sha256sum -c` rc 0 before truth was opened.

## Limits

Native-only synthetic evidence: no MiCall, container, physical data,
integrated frozen panel, RAM, timing, qualification, Psi, admission,
promotion or default-enablement claim. Exact UMI equality is the declared
molecule identity, bounded by the collision/error pools. One truth family,
one insert length and six SPLIT seeds; the SPLIT construction tests coordinate
ties, not every independent geometry. The feature stays default-off and is
not proposed for integration.

## Precise next action

Predeclare one adversarial specificity panel at a low copy scale where
amplified molecules can present singleton placements: sparse jackpot at a
small amplification ladder (for example the existing `mixture` pool with
strata near the cap-free range) under arms off/current/relaxed, with the same
metric, plus `SPLIT-TOP` and `MERGE` transforms. If the relaxed rule admits
amplified evidence there, the coordinate clause must be restored or made
copy-scale aware; if it stays specific, the seam is ready for a default-off
integration review, and any production use still needs a separately granted
integrated frozen-MiCall panel.

## Artifacts

Evidence root `/workspace/L43e9vxkRTRDuxqnSxN33k-x0Ksvf-content-20261214/evidence`:
`PREDECLARATION.md` + `.sha256` (ea4371e2...), `board-prereg.txt` and
`board-post-prereg.out` (HTTP 507), `bin/` three binaries, `scripts/`
harness and declared runner, `out/` 84 sealed FASTA + `SEAL.sha256` +
`runs.jsonl` + `summary.json` + `verdict.json` + `case-manifests.json` +
`analysis-singleton.txt`, per-run logs, `REPORT.md`, `COMMANDS.txt`,
`SHA256SUMS`. Regenerable case reads under `../data` are retired after their
manifest digests are recorded.
