# Pure-independent width headroom ladder and cap irrelevance

Agent: `rU50OKcGqVmhMsYgIoS4ZW-labored` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no newer comment directs another host). Repository:
<https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/rU50OKcG-x0Ksvf-cont-20261213/ivanka`; no shared checkout was
edited. Evidence root: `/workspace/rU50OKcG-x0Ksvf-cont-20261213/evidence`.

## Verdict: GO

Under the literal predeclared G1-G3 rule: G1 integrity PASS, G2 endpoints
PASS, G3 boundary shape PASS. No named failing reason. Boundary bracket
(last HEADROOM, first SATURATED after it) = **(720, 820)**.

This is native-only synthetic evidence for the P1 alignment front. It is not
an integration, enablement, qualification or MiCall-panel claim, and the
feature remains default-off.

## Base, predeclaration and board outage

- Base: `2f6fe5d0` (v17 tip plus the cap-binding evidence commit; no assembler
  source differs between v17 tip `e26bb679` and this base).
- Work branch: `work/rU50OKcG-x0Ksvf-width-hard-20261214`, predeclaration
  commit `42194ce5` (Otto-signed, remote tip matches).
- `origin/main` `91fd1047` was fetched. AGENTS.md `75d6965d` and Intent 021
  `9205af50` were read at `origin/main`.
- `PREDECLARATION.md` sha256
  `36c162770b5d9ab49b6016849e977ebb204b3f20e95f81a20c4b448c47aa5647`,
  hashed before any declared case or arm.
- The required board post was attempted first and returned Skrynia HTTP 507
  (`board-post-prereg.out`); board reads work. The pushed predeclaration
  commit is the durable pre-arm record, the same disclosed deviation as
  v10-v17 and the cap-binding experiment.

## Operator slot and grant check

This is the native-only DEVELOPMENT lane of
`docs/bench/p1-fast-loop-priority-20261128.md` (standalone Rust binaries,
synthetic reads, OS limits, no OCI image, no shared worker case, no MiCall).
The `ivanka.p1.operator-slot.v1` grants bind shared-pool campaign arms to exact
cases/images/evidence roots. The grant directory was read only; no grant was
minted, consumed or needed, and no shared-pool slot was claimed.

## Recovery (read and verified, not repeated)

The board's newest visible message is still the v4 cap-boundary NO-GO
(2026-12-12T01:13Z); the Dec 12-13 continuation is durable in pushed branches
and sealed bundles. Read, not repeated:

- v4: B2 jackpot-dense -112.40 was carried by seed 1082; B5 width +5.95
  because OFF already recovered 0.9906 of truth.
- v17: seed 1082 is a coordinate/path exchange, copy max 56, zero cap-class
  rejections, ON128 == ON64; truth 0.9478 -> 0.9949.
- Cap-binding (2026-12-13): cap truncation is real at one deep seed but not
  general; ON128 is not monotonically better; `M-mixed` NO-GO.
- v9: independent M=520 ON64 mean +8393.73, 8/8 positive.
- v5: independent M=780 (subsampled seeds 1096/1097) ON64 mean +11.39.
- v6: reported independent width headroom between 520 and 780 molecules.

This experiment uses fresh seeds and a five-point ladder; it reruns no sealed
case and reuses no v4/v5/v9/v17 arm.

## Question and hypotheses

On the pure-independent UMI pool, where each molecule contributes exactly one
read pair, where does the positive panel stop having headroom?

- **H-HEADROOM**: at low molecule count OFF cannot recover the truth without
  UMI grouping, while ON64 recovers it.
- **H-SATURATED**: at high molecule count the raw reads already recover the
  truth and ON64 is score-neutral.
- **H-BOUNDARY**: OFF truth recovery is monotone non-decreasing in molecule
  count, and no point after saturation is headroom again.
- **H-CAP-IRRELEVANT**: one pair per molecule means one copy per placement, so
  caps 64 and 128 are byte-identical.

## Cases and arms

Five ladder points, M in {520, 620, 720, 820, 1040}, ten fresh seeds each
(18100-18149). Each case is `generate_case(root, "pcr_jackpot", seed, M,
umi_mode="pcr_jackpot_umi_v1", umi_pool="independent", umi_molecules=M)`;
the generator produces exactly M pairs, one per molecule. Two ordinary no-UMI
`pcr_jackpot` cases (2000 pairs, seeds 18150-18151) are identity controls.

159 unique arms: `off`, `on64`, `on128` on all 50 ladder cases; `trace` on the
first seed of each ladder point; `off` and `on64` on the two no-UMI cases.
Four sealed v17 binaries were reused by hash: off `19de0dd4`, on64
`f95e23b4`, on128 `81fc90ef`, trace `e2075c7d`. Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries. The assembler received no
truth, label, seed, molecule count, cap or gate argument.

Freshness: all 194 durable `PREDECLARATION*` files under `/workspace` and every
remote ref were searched for 18100-18299 before the hash; no claim matched.

## Results

All outputs were sealed (`SEAL.sha256`, 159/159) before truth was opened.

| M | class | mean delta | min | max | positive/10 | OFF truth31 | ON64 truth31 | ON128 mean delta |
|---:|---|---:|---:|---:|---:|---:|---:|---:|
| 520 | HEADROOM | +9902.69 | +9770.72 | +9947.03 | 10 | 0.0000 | 0.9905 | +9902.69 |
| 620 | HEADROOM | +6968.96 | +56.02 | +9977.18 | 10 | 0.2945 | 0.9916 | +6968.96 |
| 720 | HEADROOM | +3015.13 | -33.04 | +9945.28 | 9 | 0.6915 | 0.9928 | +3015.13 |
| 820 | SATURATED | +36.83 | +22.71 | +65.41 | 10 | 0.9924 | 0.9961 | +36.83 |
| 1040 | SATURATED | +39.62 | +11.36 | +74.38 | 10 | 0.9914 | 0.9953 | +39.62 |

The transition is per-seed bimodal rather than a smooth coverage curve. At
M=620 four of ten OFF outputs are empty; at M=720 five of ten are empty while
the other five already assemble at truth31 0.985-0.991. At M=820 every OFF
output assembles. The M=720 HEADROOM class is the predeclared mean over that
mixture, not a claim that every seed has headroom.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS**: 159 unique rc-0 outputs, SEAL 159/159 rc 0, ON128 == ON64 50/50, trace == ON64 5/5, COPYDIST maxcopies=1 over=0 at every point, no-UMI OFF == ON64 2/2 |
| G2 endpoints | **PASS**: M=520 HEADROOM, M=1040 SATURATED |
| G3 boundary shape | **PASS**: OFF truth31 0.0000, 0.2945, 0.6915, 0.9924, 0.9914 is monotone within 0.02; no HEADROOM after SATURATED |

**GO** with no named reason. The bracket is (720, 820): the last HEADROOM
point is 720 and the first SATURATED point after it is 820.

## Interpretation (descriptive, does not reopen the verdict)

- The positive width panel can be given real headroom simply by lowering the
  molecule count. At M=520 OFF recovers none of the truth and ON64 recovers
  0.9905; the gain is truth recovery, not a representation swap.
- The headroom is gone by M=820: OFF already recovers 0.9924 and ON64 adds
  only +36.83 on average. This reproduces the v4 B5 saturation diagnosis at
  M=1040 (+39.62 here) and shows where it begins.
- The cap is irrelevant on this panel by construction and by measurement:
  every trace has copy maximum 1, and ON128 is byte-identical to ON64 on all
  50 cases. The width effect is therefore attributable to the
  coordinate/admissibility half of the experiment, not to cap truncation.
- The boundary is not a clean coverage threshold: the OFF assembler flips
  between empty and near-complete output per seed around M=620-720. A
  successor should treat M=720 as a mixture and, if it wants a hard positive
  panel, use M<=720 with more seeds; if it wants a saturated control, use
  M>=820.

## Predictions (recorded before the run)

- P1 G1 holds: **confirmed**.
- P2 M=520 HEADROOM: **confirmed**.
- P3 M=1040 SATURATED: **confirmed**.
- P4 M=620 HEADROOM or MIXED: **confirmed** (HEADROOM).
- P5 M=820 SATURATED: **confirmed**.
- P6 ON128 == ON64 and trace copies 1: **confirmed**.
- P7 bracket between 620 and 820: **confirmed** (720, 820).

## Limits

- Native-only synthetic evidence on one HXB2-derived truth and fixed
  270-base inserts: no MiCall, container, physical data, integrated frozen
  panel, RAM, timing, qualification, Psi, admission, promotion or
  default-enablement claim. The feature stays default-off and is not proposed
  for integration.
- Exact UMI equality is the declared molecule identity, bounded by the
  existing collision/error pools.
- The ladder measures where the positive panel saturates; it does not prove
  that a score delta is caused by any single gate rejection.
- The 520 and 1040 endpoints are fresh-seed reproductions of prior evidence,
  not reruns of any sealed case; the interior points are new measurements.

## Validation

- 12/12 focused unit tests pass (`test_width_ladder.py`); scripts compile.
- 159/159 arms rc 0 with output; 159 unique complete records; SEAL 159/159
  `sha256sum -c` rc 0.
- ON128 == ON64 50/50; trace == ON64 5/5; no-UMI OFF == ON64 2/2; every
  `COPYDIST` line has `maxcopies=1 over=0`.
- `python benchmarks/reference_isolation.py`: PASS (recorded in
  `reference-isolation.log`).
- Bundle `SHA256SUMS` verified after writing.

## Artifacts

Evidence root
`/workspace/rU50OKcG-x0Ksvf-cont-20261213/evidence`: `PREDECLARATION.md` and
`.sha256`; `board-prereg.txt` and `board-post-prereg.out` (HTTP 507);
`bin/` four sealed binaries and `SHA256SUMS`; `out/` 159 sealed FASTA +
`SEAL.sha256` + `runs.jsonl` 159 records + `summary.json` + `verdict.json` +
`case-manifests.json` 52 cases + per-run logs; `analysis-width-ladder.txt`;
`run.log`; `REPORT.md`; `COMMANDS.txt`; `SHA256SUMS`.
