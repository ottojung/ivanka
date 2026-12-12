# Predeclaration v7: cap causality on the recurring dense-jackpot ON64 path effect

Written and hashed BEFORE any v7 case is generated or any v7 assembler arm is
run. Implementation edits, unit tests, formatting and builds may run after this
hash; if they reveal an implementation bug, the bug may be fixed before the
first case run, but the hypotheses, seeds, caps, metric, controls and decision
rule below may not change. Any such change requires a new predeclaration.

## Relation to the sealed experiments

- v4 (`a8b86889...`, branch `work/x0Ksvf-cap-boundary-20261211` @ `b78b17df`):
  NO-GO. The sole primary dense-panel failure was jackpot-dense seed 1082
  (OFF 8247.986785 -> ON64 6449.514764, delta -1798.472021); 15/16 seeds were
  exactly 0.00.
- v5 dense-regression (`b570fbe8...`, agent XxhoSDwHpomkgvuzqcsOxs-mother):
  GO-H2. On seed 1082 caps 64/96/128/1024 are byte-identical, the ON64 contig
  is a content-preserving 2-block rearrangement of OFF, and the result is
  read-pair-order invariant.
- v5 mechanism trace (`da752c90...`, agent GB4Vr24OqO9S8oeQ0B9axK-matrena):
  GO. On seed 1082 the seed gate rejected 705 solid k-mers (685 single
  molecule, 20 one coordinate, 0 cap overflow; max copies 56); the extension
  trace had no cap overflow.
- v6 (`8a3bf069...`, agent nFYEETvhNtomfifURuBT5Q-advisable): 96 fresh
  dense-jackpot seeds 1116-1211. k = #{D_64 <= -50} = 2 (seeds 1169 and 1206),
  plus 2 positive outliers (1163 +3271.71, 1191 +2014.05); all other seeds
  0.00. 16 seeds had ON64 != OFF and every one had ON96 == ON64, so no
  observed cap binding in (64, 96]. Binding outcome `inconclusive`; secondary
  attribution `rule-level`.

The v6 matrix is NOT rerun or rescored here. v6 already distinguishes "unique
to seed 1082" from "recurs": the effect recurs with mixed sign at a few
percent per dense seed and is not cap-64-bound at 96. What v6 did not measure
is whether cap 64 is causal at a cap high enough that it cannot bind at all
(1024, where the observed dense per-placement copy scale is 38-58), or
whether the ON64 output is run-to-run deterministic on the recurring seeds.
Those two questions are the subject of this experiment.

## Identity

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: INtDils1DPdLTlRg2oYmzR-manage
- Host: marceline-dev (verified by `hostname`; the issue places this work there)
- Repository: https://github.com/ottojung/ivanka.git
- Experiment base: `b78b17df4952137f083ee7e81e422a1f4582ceee`, the sealed v4
  branch tip. The v7 runner is stacked on the v6 runner commit
  `0e441bbaca7c8029211264257426c049326dd8e6` (itself on `b78b17df`).
- New branch: `work/x0Ksvf-cap-causality-20261212`. Nothing is merged to main.
- origin/main fetched for this work: `813dd110aec8d3cd8982ad4f5b0595d9390886bb`;
  AGENTS.md `35bd054a4e69d199aaca0ff89d6ed1bd74341129aa20ac47bdc85b6c66a11bfe`
  and docs/intents/021-alignment-ram-qualification.md
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`
  were read there. At the experiment base `b78b17df`, AGENTS.md is
  `552756a8...`, Intent 021 is `9205af50...`, synthetic.py is `4e1b380b...`,
  pcr_jackpot_umi_cap.py is `c259319e...` and pcr_jackpot_umi_molecule.py is
  `c557560a...`.

## Question and hypotheses

Question: on the dense-jackpot seeds where ON64 already changes the final
contig, is the change caused by the numerical cap 64, or is it a cap-independent
path-selection outcome of the identity-gated admissibility rule?

- **H_cap, cap-64 mechanism.** The ON64 effect is caused by cap-64 copy
  binding. Prediction: at least one effect seed has ON1024 materially
  different from ON64 (|D_1024 - D_64| >= 50, necessarily different bytes).
- **H_path, cap-independent path effect.** The ON64 effect is a path-selection
  outcome that does not depend on the numerical cap once it is above the
  observed copy scale. Prediction: ON64 == ON1024 byte-identically on every
  effect seed.

The seed-specific hypothesis ("only seed 1082") is already refuted by v6's
four fresh non-zero seeds; v6 is reconciled, not repeated. Selecting the
effect seeds on a non-zero D_64 is disclosed and biases toward H_cap, so a
cap-independent outcome is the conservative result.

## Case cells

Jackpot-dense pool = `generate_case(data_root, "pcr_jackpot", seed, 20000,
umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot", umi_molecules=520)`, fixed
270-base inserts (the v4/v5/v6 spec).

| cell set | seeds | arms |
|---|---|---|
| effect panel E | 1082, 1163, 1169, 1191, 1206 | BASE on 1082; OFF, ON32, ON64, ON64-repeat, ON96, ON1024 on every E seed |
| zero control Z | 1072 | OFF, ON64, ON1024 |
| fresh panel F | 1212-1227 (16) | OFF, ON64; ON1024 on any F seed with ON64 != OFF |
| conditional | any E seed with ON64 != ON1024 | ON128 |

E contains every dense-jackpot seed with a recorded non-zero D_64: 1082 from
v4/v5 and the four v6 outliers, both signs (two negative, two positive).
Seeds 900-1211 and 1400-1407 are excluded; 1212-1227 are fresh for the
dense-jackpot pool. The fresh panel is descriptive (see power), not the
binding discriminator.

## Binaries and execution

Compile-time cap builds, sealed and hash-verified before use; no runtime cap,
seed, audit or environment argument. Full SHA256 values:

- BASE (pristine main `d3fb50a5`): `7211e21ae4d0185420283f8ffa963178e0afc5ce0af327abd1ed8ff02eec3258`
- OFF (branch tip `b78b17df`, feature off): `3013ed382266dad413b12f3aeaab0d59c8e9886b9271872566d7daddd8d9d7bd`
- ON32: `a2c211b97e9e01f4115791ebbea2d31d60549b753de2a0f641aa25648baeccb7`
- ON64: `bcc07bd548273aee3f1aa0dc6568acd3404743dc08763730e909750ba82aab83`
- ON96: `5b6ce6571a7e45f3e9ff78b936177aeebb5b730d6807c0d92af998ebe4391664`
- ON128: `f1a7a41b5a2c04e58243cf97c29a9d4f1794b4eb2a86eee5a79fe26ad28a4694`
- ON1024: `f8352ef2a1051fe6b8bfc15b2a8d8bb9e8dd0075dc5ddca99a41e71d47730010`

Every invocation is exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm>.fasta`, with an empty environment. At most 2 arms run
concurrently; no retries; a non-zero exit or missing output scores 0.

## Sealing, scoring and fixed analysis

After every run, all FASTA outputs are hashed into SEAL.sha256. Only then is
hidden truth opened, post hoc, by the canonical single-truth `score_panel`
(`score_output`, the v4 scorer). Per case:
S = 10000 * (best distinct contig local-alignment points) / truth length, and
D_c = S_ONc - S_OFF on the same case. Truth and labels are never assembler
inputs.

Fixed statistics per seed: D_32, D_64, D_96, D_1024, ON64-repeat identity,
ON64/ON96/ON1024 digests, contig counts and lengths.

## Controls (all must hold)

- C1 case identity: for every E seed the regenerated R1, R2, truth and label
  digests equal the sealed v6 case-manifests; for 1072 they equal the sealed v4
  case-manifests.
- C2 reproduction: 1082 OFF and ON64 outputs are byte-identical to the sealed
  v4 outputs `d904e609...` and `cf8754ac...`, |D_64(1082) + 1798.472021| < 1e-3,
  and BASE(1082) == OFF(1082) byte-identically (v4 I1).
- C3 every arm exits rc 0 and every output is sealed before truth is opened.
- C4 cap wiring: 1072 ON64 == ON1024 byte-identically (v5's wiring control).
- C5 determinism: for every E seed, ON64-repeat == ON64 byte-identically.

If C1-C5 fail: `control-failed:<C>`, no hypothesis is claimed, and the exact
finding is reported.

## Decision rule (binding, fixed above)

Primary cap-causality outcome:
- `cap-64-mechanism` iff some E seed has ON64 != ON1024 AND
  |D_1024 - D_64| >= 50.
- `cap-independent` iff every E seed has ON64 == ON1024 byte-identically.
- `cap-effect-immaterial` otherwise (some seed differs, none materially);
  report each differing seed and its delta.

Secondary fresh recurrence (descriptive only):
- k_F = #{fresh seed with D_64 <= -50}; `fresh-effect-observed` iff k_F >= 1,
  `fresh-effect-not-observed` iff k_F = 0.
- For every fresh seed with ON64 != OFF, ON1024 is run and its cap identity is
  reported; a material difference there would be added to the cap-causality
  report as a new observation, not fold back into the binding E outcome.

Power (exact, stated before the run): the E cap test is a byte-identity test,
not a sampling test. Under H_cap with a material effect and a deterministic
binary, ON1024 must differ; there is no sampling miss. The only false-positive
route is nondeterminism, controlled by C5. The fresh panel at 16 seeds has
P(k_F >= 1) = 49.4% at the v6 point estimate 4/96 = 4.17%, 64.4% at 6.25% and
14.8% at 1%; a zero fresh count is therefore weak evidence and is reported as
such.

## Falsifiable predictions recorded before the run

- P1: `cap-independent` (ON64 == ON1024 on all five E seeds).
- P2: C5 holds (the ON64 output is deterministic).
- P3: C1-C4 hold, including the exact -1798.472021 reproduction.
- P4: at most one fresh seed has D_64 <= -50 (k_F <= 1).

## Explicit limits

- Native-only: no integrated frozen-MiCall panel, no physical data, no
  qualification, promotion or default-enablement claim. The feature stays
  default-off and is not proposed for integration.
- One pool, one depth, one insert length, one truth model.
- Exact UMI equality is assumed to be molecule identity, as bounded by v1-v4.
- E is selected on a non-zero D_64; only within-seed cap comparisons are
  unbiased. The fresh panel is small and descriptive.
- ON1024 cannot bind on these fixed-insert cases if the label-derived
  per-molecule pair bound is below 64 (v5: max 56-57 on seed 1082); the cap
  test is nevertheless operational because it compares sealed bytes, not a
  derived bound.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

`cargo fmt`/focused Python suite for the new runner; generation and the sealed
matrix via a bounded v7 runner importing the sealed v4 harness (phases
generate -> run -> seal -> score); reference isolation; SHA256SUMS over the
evidence bundle; Otto-signed commit on branch
`work/x0Ksvf-cap-causality-20261212`.
