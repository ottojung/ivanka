# v23: molecule-multiplicity discrimination for the 25146 c1-style split-off component

Agent `1PssTjNHIqChFl17EgvmU8-firing`, host `marceline-dev` (verified),
issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic), repository
<https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/1PssTj-x0Ksvf-pcr-discriminate-20261222/ivanka`. No shared
checkout was edited.

Branch `work/x0Ksvf-amp-discriminate-v22-20261222`:
`f3f6cd2a` predeclared v22 and added the native molecule summary,
`c4396eac` predeclared v23 with covered control spans. `origin/main`
`8c4f32f1a12dde6298f24a1c2f618a91970cb330` was fetched and AGENTS.md and
Intent 021 read.

## Binding predeclarations

- v22: `benchmarks/expanded/PREDECLARATION-molecule-discriminate-v22-20261222.md`
  sha256 `c058d482bcf1659bde9d875b27f6aa394ae9aff64dbc9b0df440d9ce7c154d1d`,
  board-posted 2026-12-22T15:18:54Z before any v22 arm. Its binding verdict
  was `INVALID`: the independent control classified the whole truth span,
  whose extreme ends no fragment covers, so `min_molecule_depth` was 0 and
  the greedy tiling could not reach the end despite `n=520`,
  `share=0.00192`. Its target metrics are descriptive only and are not
  rescued.
- v23: `benchmarks/expanded/PREDECLARATION-molecule-discriminate-v23-20261222.md`
  sha256 `c056fa5ad5cbe532408ffde057906b9a0fc69c779df8149d75413da01d7d10eb`,
  board-posted 2026-12-22T15:29:14Z before any v23 arm. It keeps the same
  target, classifier and thresholds and changes only the control span to
  the span the control's molecules cover.

## Recovery-first

The v18/v19/v20/v21 temporary roots no longer exist, but their pushed
branches carry the manifests, seals and source. Regenerating the sealed
v18 `dense-25146` recipe (pcr_jackpot, seed 25146, 40000 pairs,
`umi_pool=jackpot`, 520 molecules) with the v18 tree reproduced every
sealed digest: R1 `b7b77170...`, R2 `2d950c54...`, truth `ccb0524c...`,
case manifest `0190208d0627998c845d131f40bd9b826eec0fb14f295973fb6d6b5f8d618610`.
The v18 release binaries reproduced their sealed identities (off
`6c84df3c...`, clamp `f8ec3028...`) and the sealed 25146 outputs: off
`3d5cf78119d6daf4e8de2213f174a9786f8f466cd5371a0dd0d9458f630b67f4`
(one 9681-nt contig spanning truth `[5,9686)`), clamp
`89a1aa721316f11d2ec6803103a314543bdea385576c50dc8a2032cc384d76d8`
(one 8410-nt contig spanning truth `[1268,9678)`). These are recovery
checks against existing seals, not new results. Zero v1-v21 cases or arms
were rerun for a result.

## Target

Truth `[5,1268)`, the left region covered by the sealed off contig and not
by the sealed clamp contig. The off contig's first 1284 nt map to
`[5,1289)`, overlapping clamp by 21 nt. This is the c1-style split-off
component already explained by the 02:03Z diagnosis and by v20's binding
`H0-CONFIRMED-46` (a path exchange, not a repair).

## Classifier (bound)

Supporting molecules are the evaluation-only generator molecules whose
fragment interval overlaps the span by at least 50 nt; reads per molecule
are exact `UB:Z` R1 counts. `AMPLIFICATION` if `n <= 3` or
`share = max/total >= 0.50`; `INDEPENDENT` if `n >= 10`, `share <= 0.10`,
greedy tiling `>= 3` reaches the span end and minimum molecule depth
`>= 1`; else `INCONCLUSIVE`. The native classifier is the assembler's own
`IVANKA_COMPONENT_MOLECULE_SUPPORT` line with the same `n`/`share` bounds.

## Actual measurements

Three declared arms, no retry, all rc 0 with outputs written before truth
was opened. `molecule` binary
`04bc8536fff9a678408702ff3ec6c9b2bd8d221e3ec40812919a7a9b041f76dc`
(features `umi-copy-clamp`,
`umi-independent-assigned-denominator-experiment`).

| case | n | total reads | max | share | tiling | reaches | min depth | category |
|---|---|---|---|---|---|---|---|---|
| target 25146 `[5,1268)` | 51 | 3874 | 96 | 0.02478 | 6 | yes | 1 | **INDEPENDENT** |
| clonal control 25650 | 1 | 40000 | 40000 | 1.0 | 1 | yes | 1 | **AMPLIFICATION** |
| independent control 25651 | 520 | 520 | 1 | 0.00192 | 39 | yes | 1 | **INDEPENDENT** |

The native target line is
`IVANKA_COMPONENT_MOLECULE_SUPPORT component=1 molecules=51 identities=975 max_identities=29`,
i.e. 29/975 = 0.02974 identity share, category `INDEPENDENT`. The target
FASTA is byte-identical to the sealed v18 clamp output
(`89a1aa72...`), so the code increment changed no assembled base or
contig.

## Binding verdict

`TARGET-INDEPENDENT`. V0-V5 all pass. For this c1-style split-off
component, the amplification-bias explanation is refuted and independent
fragment evidence is supported under exact-UMI molecule identity, with the
declared limits. The target's 51 molecules against the primary's much
larger support also mean its molecule-estimated abundance stays below the
existing 15% supplementary boundary, so this verdict does not justify
lowering that boundary or changing any gate, cap or default; the v20 H0
path-exchange reading stands as the conservative assembler behavior.

## Code increment and validation

`single/molecule.rs` summarizes a supplementary component's molecule
multiplicity and `single/classify.rs` prints it behind the existing
`umi-independent-assigned-denominator-experiment` feature. Focused unit
tests cover copies of one molecule versus independent molecules.

- `cargo test --locked --bin ivanka`: 223 passed, 0 failed.
- `cargo test --locked --bin ivanka --features umi-independent-assigned-denominator-experiment`:
  227 passed, 0 failed.
- `cargo fmt --all -- --check`: rc 0.
- `python3 benchmarks/reference_isolation.py`: PASS.
- Target output `89a1aa72...` equals the sealed v18 clamp digest.
- Verdict JSON `e779de15cb7e9d2cfe1cf5cf5bde06645195dea3ef2f3a47707fe246e031b596`.

## Limits

Native-only HXB2 synthetic, one dense insert length, one target case and
two metric-validation controls; exact UMI equality is the declared
molecule identity; the target span is derived from sealed assemblies. No
MiCall, RAM, timing, Psi, admission, promotion, enablement or qualification
claim is made. The feature stays default-off.
