# v5: cap headroom on a wide amplification-ladder panel

Agent: `wLef0lnVX4A98e3KY9coAp-quand` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work on marceline-dev and no newer comment directs another host). Repository:
<https://github.com/ottojung/ivanka.git>, isolated working root
`/workspace/wLef0lnVX4A98e3KY9coAp-quand-x0Ksvf-v5-20261214` with its own
clone; no shared checkout was edited. Evidence root:
`/workspace/wLef0lnVX4A98e3KY9coAp-quand-x0Ksvf-v5-20261214/evidence`.

## Verdict: NO-GO

Under the literal predeclared B1-B5 rule: B1 PASS, B2 **FAIL**, B3 PASS,
B4 PASS, B5 PASS. Named failing reason: **`mixture-width-not-improved`**
(mixture-780 ON64 mean delta `+35.89`, below the fixed `+50` independent-
improved margin; 5 of 8 seeds positive, 3 negative).

This is native-only synthetic evidence for the P1 alignment front. It is not
an integration, enablement, qualification or MiCall-panel claim. The feature
stays default-off and is not proposed for integration.

## Predeclaration and board outage

`PREDECLARATION-v5-width-mixture.md` sha256
`163dd84b9484953d1c9e4266a44dbad7af938da5d83e8360f9b22909ef4245d5`,
written and hashed before any declared case was generated or any arm ran. The
board post was attempted first and returned Skrynia HTTP 507
(`board-post-prereg.out`), the same write outage disclosed by the Dec 12-14
continuations; board reads work. The pushed predeclaration commit
`d4bd2a23` (Otto-signed, `verify-otto-commit` OK, remote tip confirmed by
`ls-remote` before the matrix) is the durable pre-arm record.

## Recovery (read and verified, not repeated)

The board's newest visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z); the Dec 12-14 continuation is durable in pushed branches
and sealed bundles because board writes return Skrynia HTTP 507.

- **v4** (`a8b86889...`): NO-GO. Its two named mechanisms were the seed-1082
  dense-jackpot regression and the saturated width probe.
- **Seed 1082 is closed**, not repeated: the durable 2026-12-14 decomposition
  (`c2a2bfa5...`) proves the -1798.47 equals `-(1742)*10000/9686` from a
  two-block junction move with identical unique truth content, identical
  missing region and identical support; corrected v17 scores +1688.00. This
  v5 therefore chose the WIDTH mechanism.
- **Unexecuted width-v1** (`3f6b81cf...`, later `ba781fff...`): its branch
  `work/x0Ksvf-width-headroom-20261212` contains only the predeclaration and a
  hash-recording fix. No case and no arm ever ran. Its design is exactly the
  harder positive panel the v4 width probe lacked, so it is completed here
  under a new hash, new base and fresh seeds. Its seeds 2048-2055 are excluded
  because its durable predeclaration claims them.
- **Pure-independent width ladder** (`36c16277...`): GO, bracket (720,820),
  cap irrelevant (ON128 == ON64, copy maximum 1). It shows a pure-independent
  panel has headroom at M<=720 but cannot exercise the cap.
- **Cap-binding** (`e34922d1...`): NO-GO `M-mixed`; cap truncation is real at
  one deep seed but not general and cap 128 is not monotonically better.
- **B2 dense loss matrix** (`2871f52a...`): NO-GO G3/G5/G7 on a saturated
  dense panel with cap non-binding.

No earlier matrix was rerun or rescored.

## Cases and arms

Fresh seeds 21260-21267 (8 per pool). Freshness: every durable
`PREDECLARATION*`/handoff/report file under `/workspace` reachable at search
time and every origin ref name was searched; no record claims them. Fixed
270-base inserts; HXB2-derived truth from the active generator.

| pool | generator | independent molecules | ladder pairs | pairs | molecules |
|---|---|---:|---:|---:|---:|
| mixture-520 | mixture | 520 | 11960 | 12480 | 559 |
| mixture-780 | mixture | 780 | 11960 | 12740 | 819 |
| mixture-1040 | mixture | 1040 | 11960 | 13000 | 1079 |
| amplified-only | mixture | 0 | 11960 | 11960 | 39 |
| independent-780 | independent | 780 | 0 | 780 | 780 |
| independent-1040 | independent | 1040 | 0 | 1040 | 1040 |

The mixture ladder is 13 molecules x 800 pairs, 13 x 80, 13 x 40, plus the
declared independent molecules at one pair each, deterministically shuffled.

129 unique arms: OFF and ON16/ON64/ON96/ON128 on all 8 mixture-780 cases
(40); OFF and ON64 on every other pool (80); I1 BASE vs OFF at seed 21260 on
one case of each of {mixture-780, independent-1040, amplified-only} (3); I2
BASE vs OFF vs ON64 on two ordinary no-UMI 2000-pair cases (6).

Six binaries were built from source on this host with
`cargo build --release --locked` and recorded by sha256:

| arm | source | features | sha256 |
|---|---|---|---|
| base | `d3fb50a5` | none | `d94d9f55ae2d1d8a45a3c1643083df90f128f2a07317f0db4f6050612da53295` |
| off | `d4bd2a23` | none | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| on16 | `d4bd2a23` | `umi-copy-cap-16` | `40b1f4563152dc26e27acbc96bea40ddd7e69c386599871637f6444209c46e7f` |
| on64 | `d4bd2a23` | `umi-multimolecule-strand-experiment` | `f95e23b46de524164dfdfffb24a220a3331bdf8279b5702f899dccc928ed55d4` |
| on96 | `d4bd2a23` | `umi-copy-cap-96` | `c20d81c287cb3785d2998b8ee3287bedba42bf7ade81e909d91ee11ac5bda696` |
| on128 | `d4bd2a23` | `umi-copy-cap-128` | `81fc90ef26076e92a61b1922e73aff6d797bb0036ba394cbbdc2f2ff3bb8f20f` |

The OFF/ON64/ON128 hashes exactly equal the sealed v17 binaries reused by the
earlier experiments, independently confirming the source identity; cap 64 is
the default of the strand experiment (there is no `umi-copy-cap-64` feature).

Every invocation was exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment; the assembler received no truth, label, seed, molecule
count, cap or gate argument.

## Interruption and resume

The first matrix launch was SIGKILLed by the backend after all 129 arm records
had been written and sealed. I verified every record independently before
resuming: 129/129 unique `(arm, case)` keys, all rc 0 with output present, all
129 output digests match, SEAL 129/129 `sha256sum -c` rc 0. The identical
command then resumed from those records with zero arms repeated and completed
the scoring phase. No post, commit or other external action was duplicated.

## Results

All outputs were sealed (`SEAL.sha256`, 129/129) before truth was opened by
the scorer.

| pool | mean delta | range | OFF fraction | ON64 fraction |
|---|---:|---:|---:|---:|
| mixture-520 | +952.80 | +44.52..+4407.39 | 0.8964 | 0.9917 |
| mixture-780 (primary) | +35.89 | -39.35..+100.45 | 0.9905 | 0.9941 |
| mixture-1040 | +22.40 | -25.98..+63.16 | 0.9940 | 0.9963 |
| amplified-only | -647.28 | -1067.62..-372.60 | 0.0647 | 0.0000 |
| independent-780 | +2523.62 | +7.23..+9943.05 | 0.7423 | 0.9947 |
| independent-1040 | +49.08 | +10.32..+98.37 | 0.9908 | 0.9957 |

`fraction` is the canonical per-truth alignment fraction (raw points / truth
length) from `score_panel`.

### Primary cap curve on mixture-780 (descriptive)

| cap | 16 | 64 | 96 | 128 |
|---|---:|---:|---:|---:|
| mean delta | +35.89 | +35.89 | +48.06 | +48.06 |

Cap 16 is byte-for-byte identical to cap 64 on the mean, and cap 96 to cap
128. Per seed, caps {16,64} differ from {96,128} only on seeds 21260, 21263 and
21267 (the 40/80-copy strata are too small to matter elsewhere). The copy
distribution has median 1 and maximum 800 in every mixture pool; on the pure
independent pools the maximum is exactly 1.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| B1 identity + exits | **PASS**: I1 3/3 byte-identical (BASE == OFF); I2 2/2 (BASE == OFF == ON64); 129/129 arms rc 0 |
| B2 mixture-780 improved | **FAIL**: mean +35.89 < +50 and 3 negative seeds -> `mixture-width-not-improved` |
| B3 mixture-1040 no regression | **PASS**: +22.40 >= -50 |
| B4 amplified-only suppressed | **PASS**: mean -647.28 <= -100 and 8/8 deltas <= 0 |
| B5 independent-1040 no regression | **PASS**: +49.08 >= -50 |

## Predictions

- P1 (B2 holds): **falsified** (mean +35.89, 3 negative seeds).
- P2 (mixture-520 >= mixture-780): **confirmed** (+952.80).
- P3 (mixture-1040 < +50 and >= -50): **confirmed** (+22.40).
- P4 (amplified-only suppressed): **confirmed**.
- P5 (cap curve flat within +/-50): **confirmed** (spread 12.17).
- P6 (independent-1040 non-negative, independent-780 improved or flat):
  **confirmed**.

## Interpretation (descriptive, does not reopen the verdict)

- The mixture panel is still nearly saturated at width 780: OFF already
  recovers 0.9905 of the truth, so the ON change can add only +35.89. This
  reproduces the v4 B5 saturation diagnosis even with amplification bias
  present; the ladder's 11960 pairs are fixed while the independent component
  scales, so width 780 already has ample coverage.
- The cap level itself contributes almost nothing: caps 16 and 64 are
  identical on the mean and caps 96 and 128 are identical. As on the
  pure-independent ladder, the ON-vs-OFF effect on this panel comes from the
  coordinate/admissibility half of the experiment, not from copy truncation.
- The descriptive width-520 point (+952.80, all seeds positive) is where the
  mixture actually has headroom; width is the controlling variable. A future
  experiment that wants a hard positive mixture panel should predeclare the
  lower width, not reuse 780.
- Amplified-only is fully emptied by ON64 (fraction 0.0647 -> 0.0000): the
  negative control behaves as designed (no independent evidence to rescue),
  but this is a total loss, not a calibrated improvement.

## Limits

- Native-only synthetic evidence on one HXB2-derived truth and one fixed
  270-base insert model: no MiCall, container, physical data, RAM, timing,
  qualification, Psi, admission, promotion or default-enablement claim.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- The amplification ladder is a designed mixture, not a biological
  amplification rate; widths scale only the independent component.
- The score is an isolated raw contig-to-truth alignment, not the end-to-end
  MiCall objective (Intent 004).
- Cap 128 is a diagnostic cap, not a proposed production value.

## Validation

- Predeclaration hashed before any case: `163dd84b...`; board POST 507
  recorded; predeclaration commit `d4bd2a23` signed and pushed.
- Focused Python tests 16/16 OK
  (`benchmarks.test_pcr_jackpot_umi_cap_width`, `benchmarks.test_pcr_jackpot_umi`);
  `cargo fmt --all -- --check` rc 0.
- Canonical Rust suite 221+51+13+6 passed, 0 failed
  (`logs/cargo-test-default.log`, rc 0).
- 129/129 unique arms rc 0; SEAL 129/129 `sha256sum -c` rc 0; I1 3/3, I2 2/2.
- Six binary hashes recorded; OFF/ON64/ON128 equal the sealed v17 hashes.
- Bundle `SHA256SUMS` verified after writing.

## Artifacts

`PREDECLARATION-v5-width-mixture.md` (in the repository at `d4bd2a23`);
`board-prereg.txt`; `board-post-prereg.out`/`.err` (HTTP 507); `bin/` six
binaries; `out/` 129 sealed FASTA + `SEAL.sha256` + `runs.jsonl` 129 unique +
`summary.json` + `case-manifests.json` 50 cases + per-run logs; `run-matrix.log`;
`analysis-v5.txt`; `COMMANDS.txt`; `RETIRED.txt`; `SHA256SUMS`; this report.
