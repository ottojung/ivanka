# Dense-jackpot cap-64 delta: linearization representation vs content change

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`
Agent: `jHSOjYa3YlYm0Tl1npSBKO-leakage` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/ivanka`; no shared checkout was
edited.
Base: `origin/main` `f5aed9fdffcaa33b6e71a0d79a389e53aa41fbee` fetched;
experiment source `work/x0Ksvf-cap-boundary-20261211` tip
`b78b17df4952137f083ee7e81e422a1f4582ceee` (the v4 NO-GO tip; the cap
features exist only on this experiment line, not on `main`).
Work branch: `work/x0Ksvf-jackpot-representation-20261214` @ `0cdd20d7`
(predeclaration commit, pushed; remote tip matches).
Predeclaration: `PREDECLARATION.md`, sha256
`c8b0c812b9790e6d436067fb184232d2df1996bef38fabcc12de85b0537da7f9`,
hashed and pushed before any declared case was generated or any arm ran.

## Verdict

**H-REP is rejected under the binding predeclared rule** because one non-zero
case (seed 18059) is classified CONTENT (`d_circ = -337.25 <= -100`). The
dense-jackpot response is heterogeneous, not one mechanism.

The specific recorded B2 driver is nevertheless resolved: **the seed-1082
-1798.472 delta is a contig-linearization representation effect, not a loss
of truth content.** Its origin-invariant doubled-contig delta is -30.97,
while its linear delta is -1798.47; OFF and ON64 recover exactly the same
canonical truth 31-mer set (0.947838 both, the same 503 truth 31-mers
missing).

This is native-only synthetic evidence. It is not an integrated MiCall
panel, a qualification, a Psi or RAM result, or a default-enablement
proposal. The feature stays default-off; no gate, cap, threshold or rule was
changed.

## Question

The v4 NO-GO failed B2 on `jackpot-dense` (20000 pairs, 520 molecules, 16
seeds): mean -112.40, 15 deltas exactly 0.00, seed 1082 at -1798.472021.
Prior continuation established at 1082 that the copy cap is non-binding
(maximum per-placement copies 56, label bound 57 < 64), that caps
64/96/128/256 are byte-identical (`cf8754ac...`), that molecule-weighted
support alone is inert, and that the strand admissibility rule is the causal
component of the linear score change. This experiment asks whether the
non-zero cap-64 dense deltas are linearization effects (H-REP) or real
content changes (H-CONTENT), on a fresh multi-seed panel.

## Design (exactly as predeclared)

- 64 fresh dense-jackpot seeds **18000-18063**, plus consumed target 1082 and
  control 1083 (`generate_case(..., 20000, umi_mode=pcr_jackpot_umi_v1,
  umi_pool="jackpot", umi_molecules=520)`).
- Arms: `off` and `on64` (`umi-multimolecule-strand-experiment`) on all 66
  cases; `on128` (`umi-copy-cap-128`) on 1082/1083; `on16`
  (`umi-copy-cap-16`) on 1082 and 18000-18007 (descriptive). 143 arms, empty
  environment, reads-only argv, outputs sealed by sha256 before truth was
  opened.
- Metrics: canonical single-truth `score_panel` (+1/-1/-2/-1 local
  alignment); `d_lin = score(ON) - score(OFF)`;
  `d_circ = score(ON+ON) - score(OFF+OFF)` (origin-invariant);
  `truth31` = canonical truth 31-mer union recovery.
- Non-zero: `|d_lin| > 50`. REPRESENTATION: `truth31(ON) >= truth31(OFF) -
  0.001` and `d_circ >= -50`. CONTENT: `truth31(ON) < truth31(OFF) - 0.005`
  or `d_circ <= -100`. AMBIGUOUS otherwise.

Binaries (release, `CARGO_TARGET_DIR` outside the repository, sha256):
off `0e73a87b`, on64 `420771c3`, on128 `5ad9799e`, on16 `2e746b88`. The
off/on64/on128 digests match the sealed mJaq binaries exactly.

## Results

All 143 arms rc 0, 143 unique records, `SEAL.sha256` 143/143 verified.
Identity: 1082 OFF = `d904e609...` and ON64 = `cf8754ac...` (both match the
sealed prior evidence); on128 = on64 at 1082 and 1083; 1083 `d_lin = 0`.

**Non-zero cases (5 of 66; 4 of 64 fresh):**

| seed | fresh | d_lin | d_circ | truth31 OFF -> ON | class |
|---|:--:|---:|---:|---|---|
| 18032 | yes | +1972.73 | -34.08 | 0.947816 -> 0.947816 | REPRESENTATION |
| 18036 | yes | +3331.61 | +736.11 | 0.947838 -> 0.998859 | REPRESENTATION (content gain) |
| 18055 | yes | +3101.38 | +649.39 | 0.948034 -> 0.999793 | REPRESENTATION (content gain) |
| 18059 | yes | -2794.97 | -337.25 | 0.946638 -> 0.948088 | **CONTENT** |
| 1082 | no | -1798.47 | -30.97 | 0.947838 -> 0.947838 | REPRESENTATION |

Fresh non-zero rate: 4/64 = 6.25%, Wilson 95% [2.46%, 15.00%]. The v4 dense
panel observed 1/16 = 6.25%; this panel is consistent with it. 58 of the 61
zero-delta cases have byte-identical OFF and ON64 FASTA; the other 3
(18011, 18039, 1083) have different contigs with identical score, truth31
and `d_circ`.

**Metric controls on the sealed 1082 OFF contig (G2):**

| control | d_lin | d_circ |
|---|---:|---:|
| rotate by 3190 | -563.70 | **0.00** |
| rotate by 6381 | -3294.45 | **0.00** |
| delete 1000 nt at [2000:3000] | -1462.94 | **-1578.57** |

The doubled-contig metric is exactly rotation-invariant and detects a real
1000 nt content loss, which is what makes the 1082 `d_circ = -30.97`
interpretable.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS**: 143/143 rc 0, unique records, SEAL 143/143, sealed 1082 identity, on128 = on64, 1083 delta 0 |
| G2 metric controls | **PASS**: rotations `d_circ` 0.00/0.00; deletion `d_circ` -1578.57 <= -900 |
| G3 power | **PASS**: 4 >= 2 fresh non-zero seeds |
| G4 representation | **FAIL**: seed 18059 is CONTENT (`d_circ -337.25`) |

**Literal verdict: H-REP-REJECTED.**

## Interpretation

- The recorded B2 single-seed anomaly at 1082 is a linearization artifact:
  the ON assembly is the same truth content as OFF, re-linearized at a
  different origin (plus a 30 nt junction difference). Its linear -1798.47
  is not a content regression.
- Dense-jackpot non-zero deltas are not all representation. Seed 18059 is a
  real content/arrangement change (ON is 432 nt longer; truth31 slightly
  higher, but the origin-invariant score is 337 lower). Seeds 18036/18055
  are real content gains (ON ~450-530 nt longer, truth31 +5%).
- Therefore a dense-jackpot mean over 16 seeds can mix representation
  artifacts with genuine content changes of both signs. A negative mean
  alone does not identify a mechanism; the doubled-contig and truth31
  diagnostics separate them per case.

## Predeclaration defect disclosed

The classification rule defines REPRESENTATION as "no content loss and
`d_circ >= -50`", so the two content **gains** (18036, 18055) are literally
labelled REPRESENTATION even though the H-REP prose says "the same truth
31-mer content". The binding verdict is unaffected (18059 is CONTENT under
the rule, and the gains would also violate the prose). Descriptively the 5
non-zero cases are: 2 representation (1082, 18032), 2 content gains (18036,
18055), 1 content/arrangement loss (18059).

## Limits

Native-only synthetic evidence on one HXB2-derived truth and fixed insert
geometry; exact UMI equality is the declared molecule identity. The
doubled-contig score is an origin-invariant representation, not a circular
assembly proof; it can still be affected by arrangement changes, which is
why it is paired with truth31 and per-case classification. 64 seeds bound
the non-zero rate only loosely (Wilson interval above). No MiCall,
container, physical data, integrated frozen panel, RAM, timing,
qualification, Psi, admission, promotion or default-enablement claim.

## Precise next action

Seed 18059 is the first genuinely negative dense-jackpot content case on a
fresh seed. A new predeclaration should trace it (per-decision gate records
at both admissibility gates, contig-to-truth mapping) and test whether its
432 nt insertion is an admissibility-rule path effect or an assembler
repeat artifact. Seed 1082 should not be re-investigated as a regression:
it is resolved as representation.

## Artifacts

Evidence root `/workspace/jHSOjYa3-x0Ksvf-jackpot-20261214/evidence`:
`PREDECLARATION.md` + `.sha256`, `board-prereg.txt` and
`board-post-prereg.out` (Skrynia HTTP 507), `COMMANDS.txt`, `scripts/`
(`run_representation.py`, `gen_case.py`, `analyze_nonzero.py`,
`describe_nonzero.py`), `bin/` 4 binaries, `out/` 143 sealed FASTA +
`SEAL.sha256` + `runs.jsonl` + `summary.json` + `verdict.json` +
`case-manifests.json` (66 cases) + `analysis-nonzero.txt` +
`describe-nonzero.txt` + per-run logs; `REPORT.md`; `SHA256SUMS`.
Regenerable case reads are retired in `RETIRED.txt` after their manifest
digests were recorded.
