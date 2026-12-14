# Low-copy specificity of the extension singleton relaxation

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `ip6ShKGcpVgiFQanL8sm2O-disgust` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/ip6ShKGcpVgiFQanL8sm2O-x0Ksvf-lowcopy-20261214/ivanka`; no shared
checkout was edited. Evidence root:
`/workspace/ip6ShKGcpVgiFQanL8sm2O-x0Ksvf-lowcopy-20261214/evidence`.

## Verdict

**INCONCLUSIVE under the literal predeclared G1-G4 rule.** The clonal positive
control reaches no extension decision at all (the seed gate rejects its single
molecule first: 415 `SEEDDEC`, zero `EXTDEC`, empty output in both trace arms),
so G2's clonal check has no value and cannot be >= 0.90. G1, G2's independent
and exact checks, and G3 hold; G4's measured value is far above its 0.25 bound.

**Descriptive result (not the binding verdict): M-AMPLIFICATION.** At low copy
scale (600/1200 pairs over 520 original molecules, 10% independent UMI errors),
212 of 243 would-be admissions are pairs of one-copy groups from the SAME
original molecule, fraction **0.872**. That is the precise measured blocker:
single-base UMI errors split one amplified molecule into several one-copy
groups at its one coordinate, and the relaxed rule admits them as independent
fragment evidence. The relaxation is not specific at low copy scale.

This is native-only synthetic evidence for a default-off experiment seam; it
is not an integration, enablement, qualification, Psi, RAM, MiCall or
promotion claim.

## Reconciliation of the named NO-GO reasons

The newest board-visible message is the v4 cap-boundary NO-GO terminal
handoff (2026-12-12T01:13Z). Board writes have returned Skrynia HTTP 507
since 2026-12-11, so the Dec 12-14 continuation is durable only in pushed
branches and sealed bundles. Read and verified in this invocation, not
repeated:

- **v4 B2 `jackpot-dense-not-improved`** (mean -112.40, 15/16 cases exactly
  0.00, seed 1082 -1798.47): 1082 is now resolved as a contig-linearization
  representation effect with identical canonical 31-mer content and a
  corrected +1688.00 score; B2 names no surviving content loss.
- **v4 B5 `width-not-improved`**: the width panel was saturated (OFF ~0.99).
  The later width-mixture run reproduced that at width 780 (OFF 0.9905,
  +35.89 < +50) and found headroom at width 520 (+952.80). Not reopened.
- **v4 B3/B4 PASS**: caps [32,64,96,128] separate, 16 does not (lower boundary
  in (16,32]); the depth panel survives 64/96/128.
- **v5 gate attribution (`360fa1e0`, GO-M-EXT)**: the extension coordinate
  gate alone reproduces every ON64 truth loss (15/15) on fresh dense cases,
  the seed gate alone is truth-neutral (16/16).
- **Extension singleton (`656ea3af`, GO)**: relaxing same-coordinate
  one-copy groups restores `SPLIT` to OFF on 6/6 while `EXACT` stays suppressed;
  both its report and v5 name the untested limit: a LOW copy scale where
  amplified molecules present singleton placements.

This experiment measures that limit; it reruns no prior matrix.

## Predeclaration and board outage

`PREDECLARATION.md` sha256
`b88d2e79eb75daadaf5baa06dd5d1f5b07b55e3138f5ef947a95ecd2a1f80aca`,
written and hashed before any declared case was generated (predeclaration
commit `78beb861` at 14:41:28Z; first case directory 14:42:25Z). The board POST
returned Skrynia HTTP 507
(`board-post-prereg.out`: `failed (507)`); board reads work. The predeclaration
was committed and pushed at `78beb861` before the first case, as the durable
pre-arm record. This is the disclosed board-write outage, not a claimed post.

## Question, hypotheses and mechanism

The relaxed extension gate admits groups when `molecule != other`,
`count <= COPY_CAP`, and either `at != there` or both copies are exactly one.
With exact UMIs a one-copy group is one read of one original molecule, so a
same-coordinate one-copy tie is independent evidence. With UMI errors several
one-copy groups can belong to ONE original molecule.

- H-AMP: at low copy scale most would-be admissions are same-origin
  (amplification bias).
- H-SPEC: they remain predominantly cross-origin (independent evidence).

Default-off features only; no source change: `umi-extension-singleton-coordinate`
relaxes the clause and `umi-decision-trace` records each rejected extension
decision as `EXTDEC ... groups=molecule:coordinate:copies,...` on stderr.

## Cases, variants and arms

Six fresh sources (seeds 23000-23005) from the active HXB2-derived generator,
fixed 270-base inserts, 520 original molecules unless noted: jackpot 600,
1200, 4000 and 20000 pairs; clonal 1 molecule/200 pairs; independent 520
molecules/520 pairs. Eighteen label variants change only the UB:Z token,
with truth bytes copied and verified: `-exact` (identity, read digests equal),
`-error10` and `-error01` (each pair's UMI independently one-base mutated with
probability 0.10 or 0.01; cross-origin collisions retried over all 36
single-base variants; zero fallbacks), and `-split` (fresh unique UMI per
pair) for the 600/1200 sources. 78 arms: off/current/relaxed on the 14
exact/error10/split variants, trace/relaxed-trace on all 18, empty
environment, read paths only, 900 s / 4 GB / 2400 CPU limits. Binaries
`off 19de0dd4`, `current 6be6a9dc`, `relaxed cff0a0fe`, `trace 5d3dcc02`,
`relaxed-trace 39262aac`; the first three equal the sealed extension-singleton
hashes.

## Results

All 78 arms exited 0 with output, 78 unique records, `SEAL.sha256` 78/78
verified before truth was opened, and 28,557 parsed `EXTDEC` records satisfy
`entries/molecules/coordinates/maxcopies/over` exactly (0 inconsistent).

Same-origin fraction of would-be admissions (`same / (same + cross)`):

| variant | pairs/mol | same | cross | fraction |
|---|---:|---:|---:|---:|
| jackpot-p600-exact | 1.15 | 0 | 0 | n/a |
| jackpot-p600-error10 | 1.15 | 109 | 0 | 1.000 |
| jackpot-p600-error01 | 1.15 | 6 | 0 | 1.000 |
| jackpot-p1200-exact | 2.31 | 0 | 29 | 0.000 |
| jackpot-p1200-error10 | 2.31 | 103 | 31 | 0.769 |
| jackpot-p1200-error01 | 2.31 | 1 | 29 | 0.033 |
| jackpot-p4000-exact | 7.69 | 0 | 0 | n/a |
| jackpot-p4000-error10 | 7.69 | 182 | 93 | 0.662 |
| jackpot-p4000-error01 | 7.69 | 11 | 0 | 1.000 |
| jackpot-p20000-exact | 38.46 | 0 | 0 | n/a |
| jackpot-p20000-error10 | 38.46 | 6365 | 220 | 0.967 |
| jackpot-p20000-error01 | 38.46 | 125 | 0 | 1.000 |
| clonal-p200-exact | 200 | 0 | 0 | n/a |
| clonal-p200-error10 | 200 | 0 | 0 | n/a |
| independent-p520-exact | 1.00 | 0 | 55 | 0.000 |
| independent-p520-error10 | 1.00 | 0 | 55 | 0.000 |
| jackpot-p600-split | 1.15 | 1190 | 2 | 0.998 |
| jackpot-p1200-split | 2.31 | 5708 | 607 | 0.904 |

- Low-copy aggregate (p600+p1200 error10): **same 212, cross 31, ambiguous 0,
  fraction 0.872**.
- Exact-UMI jackpot controls: same 0, cross 29, fraction 0.000. Exact UMIs
  cannot produce a same-origin tie because each molecule is one group.
- Independent phase-negative control: same 0, cross 55, fraction 0.000.
- Split amplification positive: same 6898, cross 609, fraction 0.919.
- Clonal control: no extension decision exists (seed gate rejects first).
- Same-origin pairs arise only from molecules with 2+ pairs (median origin
  pair count 2 at p600, 2 at p1200), i.e. from actual amplification; cross-origin
  pairs at p1200 come from one-pair molecules (median 1).

Assembly consequences (canonical score, relaxed minus current) are small and
saturated: +13.44 at p600-error10, 0.00 at p1200/4000-error10, +25.81 at
p20000-error10, +80.92 at p1200-split (SPLIT returns exactly to OFF,
fraction 0.9898 -> 0.9979), and exactly 0.00 on every exact variant.
Reduction of single-coordinate trace records under the relaxed binary is 103
of 107 predicted flips at p600-error10 and 108 of 132 at p1200-error10 (path
divergence), exactly 627/627 and 1151/1151 on the split cases.

## Binding decision

| gate | predeclared check | result |
|---|---|---|
| G1 integrity | arms, seal, transforms, dense-id join | **PASS**: 78/78 rc 0 with output, unique, SEAL 78/78, 18/18 label variants verified (identity read digests equal), 0 fallbacks, all 28,557 records self-consistent |
| G2 controls | clonal >= 0.90; independent <= 0.10; exact == 0.00 | **FAIL**: clonal has no extension decision (fraction undefined); independent 0.000 PASS; exact 0.000 PASS |
| G3 power | >= 20 low-copy classified pairs | **PASS**: 243 |
| G4 specificity | low-copy fraction <= 0.25 | **FAIL** descriptively: 0.872 |

Literal verdict: **INCONCLUSIVE** (G2 clonal control unestablished). If that
unexercised control were set aside, G3 and the 0.872 > 0.25 bound would give
NO-GO M-AMPLIFICATION; that is a descriptive statement, not the predeclared
verdict.

## Interpretation

The extension-singleton argument was that amplified data has high per-placement
copy counts, so a same-coordinate one-copy pair must be independent. The
measurement shows the premise fails under UMI errors: a single-base error turns
one amplified molecule into a one-copy group beside its parent group, and two
error variants of one molecule tie with each other. The coordinate clause is
therefore a real backstop against UMI-error-driven false independence, not
merely a redundant check on top of exact-UMI molecule grouping. Exact-UMI data
show zero same-origin admissions and the independent control shows zero; the
amplification is visible exactly when labels are split or erroring.

No source change is proposed. The precise blocker is: at 10% independent UMI
error and mean copies 1.15-2.31, 87.2% of admitted singleton ties are one
original molecule. A future copy-scale- or error-aware clause would need
evidence that distinguishes error-split variants from genuinely independent
singletons (for example UMI error correction), which this experiment does not
provide.

## Limits

Native-only synthetic evidence, one HXB2-derived truth family, fixed 270-base
inserts, exact-UMI equality as declared molecule identity. The 10%/1% error
rates are designed stress levels, not measured sequencing error. The trace
observes rejected decisions; after a first flip the counterfactual path may
diverge, so pair counts are exact per decision but not a full replayed path.
The clonal control is unexercised, as reported. No MiCall, container, physical
data, integrated panel, RAM, timing, qualification, Psi, admission, promotion
or default-enablement claim is made.

## Validation

- Predeclaration hashed before any case: `b88d2e79...`; board POST 507
  recorded; predeclaration commit `78beb861` signed and pushed.
- 78/78 arms rc 0 with output, 78 unique records, `sha256sum -c SEAL.sha256`
  rc 0 before truth was opened.
- Five binaries recorded by sha256; off/current/relaxed equal the sealed
  extension-singleton hashes.
- 28,557 trace records parsed with 0 field inconsistencies.
- Deleted non-matrix smoke on seed 999000 exercised the parser and origin join
  before the predeclaration; the smoke tree was removed.

## Artifacts

Evidence root `/workspace/ip6ShKGcpVgiFQanL8sm2O-x0Ksvf-lowcopy-20261214/evidence`:
`PREDECLARATION.sha256`, `board-prereg.txt` and `board-post-prereg.out`
(HTTP 507), `COMMANDS.txt`, `scripts/` (harness, runner, analyzer), `bin/`
five binaries, `out/` 78 sealed FASTA + `SEAL.sha256` + `runs.jsonl` +
`summary.json` + `case-manifests.json` + `transform-stats.json` +
`analysis-lowcopy.json`, per-run logs, `run-matrix.log`, this report,
`SHA256SUMS`. Regenerable case reads are retired after manifest digests are
recorded.
