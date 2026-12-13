# v15: which coordinate gate rejects label-independent sparse evidence?

Agent: `QrnulHjUYLf7yvieLlMRYa-giving` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; this Ivanka P1 front is authorized
there). Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
`/workspace/QrnulHjUYLf7yvieLlMRYa-giving-x0Ksvf-split-gate-20261213/ivanka`;
no shared checkout was edited.

Base: `work/x0Ksvf-sparse-gate-20261213` tip `8e0a91ba` (v14), itself on the
v12 gate-attribution tip `e4868e7e`, the v8 extension-index tip `460afca9`
and the v4 tip `b78b17df`. Work branch: `work/x0Ksvf-split-gate-20261213` at
`49e2ed5c` (predeclaration only; no assembler source change). `origin/main`
`73f7e1d3` was fetched and `AGENTS.md`, Intent 021,
`docs/qualifications.md` and `docs/benchmark-specification.md` were read.

## Preregistration and the board outage

`PREDECLARATION-v15.md` sha256
`45704bff80640f7d5a998f1ff5f2cf2c648eaaea1378e1cdf78b61baee23bffc`
was written and hashed before any v15 case was generated or any v15 arm ran.
The board post was attempted first and returned Skrynia HTTP 507
(`board-post-prereg-v15.out`); board reads work. The predeclaration was then
committed (Otto-signed, `verify-otto-commit` OK) and pushed at `49e2ed5c`
before the first case. This is a disclosed deviation forced by the persistent
board-write outage, not a claimed post.

## Recovery (read, not repeated)

The immediate predecessor v14 (`GXxluSRKjnF3xeE6A1Z4cR-harvard`) delivered a
hash-verified NO-GO with sole named reason `G3-ambiguous`: with exact UMIs,
cap plus molecule arithmetic alone does not suppress the sparse jackpot
assembly, while either coordinate gate alone does. Its one named smallest
discriminating next experiment is this study. No v14 case, arm or output was
rerun or rescored.

Earlier context was read from hash-verified bundles, not repeated: v10 found
that the cap responds to copies per molecule but the coordinate requirement
can reject label-independent evidence, with sparse `SPLIT` seed 13020
assembling empty; v10's limits noted its base had the pre-v8 extension
overhang-index defect, fixed at `532702ca`. v12 found the extension gate
dominates the dense 20000-pair path exchange; v13 found molecule majority
inert on balanced panels.

## Question and hypothesis

Hold the reads byte-identical and relabel only the `UB:Z` UMI header token so
every pair becomes its own molecule (`SPLIT`, v10's construction). Then every
`(molecule, coordinate)` placement has exactly one copy, so the cap cannot
bind. Any remaining suppression is caused by a coordinate gate. Hypothesis:
exactly one of the seed gate (`us`) or the extension gate (`ue`) is the
label-independent rejector.

## Method

Sparse PCR jackpot, 13 molecules, 10000 pairs, fresh seeds `9100-9107`,
generated with `benchmarks.expanded.synthetic.generate_case` under
`PCR_JACKPOT_UMI_MODE`. Each seed has an `EXACT` case and a `SPLIT` case
derived by the v10 transform: pair `i` gets the canonical 12-nt base-4
encoding of `i`, skipping every original or already used UMI, applied to both
mates; read names, sequences and qualities are unchanged and hidden truth is
copied byte-identically. The transform was independently verified per case
(`UB:Z`-only difference, 10000 fresh unique UMIs). No-UMI identity control:
ordinary `pcr_jackpot`, 2000 pairs, seed `9108`. All seeds were searched for
in 148 durable predeclarations, every origin-branch predeclaration and the
live issue; none is claimed.

Five compile-time arms at cap 64, no runtime switch: `off`; `u`
(`umi-molecule-experiment`); `us` (plus `umi-seed-coordinate-gate`); `ue`
(plus `umi-extension-coordinate-gate`); `use`
(`umi-multimolecule-strand-experiment`, both gates). The five sealed v12
binaries were reused by sha256 (off `19de0dd4`, u `29217796`, us `954c11fc`,
ue `0a7f3694`, use `2d2a195d`); `git diff e4868e7e 8e0a91ba` over `src/`,
`synthetic.py` and the scorer is empty. Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries. 85 arms total.

All 85 outputs were sealed by digest before truth was opened. Scoring is the
unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`). Delta is the arm
score minus the `off` score of the same case.

## Results

Mean delta over 8 sparse seeds (negative = suppression; EXACT is the amplified
reference, SPLIT makes every pair a distinct molecule):

| arm | EXACT mean | EXACT neg | SPLIT mean | SPLIT neg | SPLIT empty |
|---|---:|---:|---:|---:|---:|
| u | 0.00 | 0/8 | **0.00** | 0/8 | 0/8 |
| us | -350.06 | 8/8 | **0.00** | 0/8 | 0/8 |
| ue | -341.75 | 8/8 | **-325.14** | 8/8 | 6/8 |
| use | -350.06 | 8/8 | **-341.49** | 8/8 | 7/8 |

Under `SPLIT` the per-molecule copy scale is exactly one pair per molecule
(10000 molecules, median 1, max 1), so cap 64 cannot bind. `off` is unchanged
between transforms on 8/8 seeds (byte-identical). `u(SPLIT)` and `us(SPLIT)`
are score-neutral on 8/8, and their contigs are identical to `off` up to
reverse complement on 8/8 (byte-identical 3/8 and 2/8 respectively). The
extension-gate arm is the only single gate that still suppresses under
`SPLIT` (8/8 negative, 6/8 empty), and `use(SPLIT)` suppresses likewise.

Per-seed SPLIT means: `us` exactly 0.00 on every seed; `ue` -371.67, -316.53,
-256.04, -389.04, -352.49, -338.02, -349.91, -227.39; `use` -371.67, -316.53,
-256.04, -389.04, -352.49, -338.02, -349.91, -358.22.

## Binding decision

| gate | result |
|---|---|
| G1 integrity | **PASS**: 85/85 unique rc 0, outputs present, SEAL 85/85, no-UMI byte-identical, off SPLIT == EXACT 8/8, all 8 SPLIT transforms verified |
| G2 reproduction | **PASS**: `use` suppresses under EXACT (-350.06, 8/8) and under SPLIT (-341.49, 8/8) |
| G3 attribution | **PASS**: only `ue` suppresses under SPLIT (-325.14, 8/8); `us` is not suppressed (0.00) -> `M-ext` |
| G4 cap non-binding | **PASS**: `u(SPLIT)` is 0.00, not suppressed |

**Verdict: GO**, mechanism `M-ext`, no named reason. Predictions: P1
(u SPLIT neutral), P2 (use SPLIT suppresses) and P4 (off identity) confirmed;
P3 (M-seed, seed gate as rejector) falsified, the opposite gate is implicated.

## Interpretation (descriptive, does not reopen the verdict)

- Once every pair is a distinct molecule, the seed coordinate gate has no
  effect at all: `us` reproduces `off` up to contig orientation, score-neutral
  on 8/8. The seed gate is not what rejects label-independent sparse
  evidence.
- The extension coordinate gate still collapses the assembly with unique
  labels and a non-binding cap (6/8 empty, 8/8 negative). Its coordinate is
  the per-read matched suffix length, so the rejection is the
  coordinate-difference requirement itself, not amplification arithmetic.
- This locates v10's sparse `SPLIT` failure at the extension gate on the
  current base. It does not show the extension gate is amplification-specific:
  under SPLIT there is no amplification to suppress, and v14 showed the
  extension gate is constructive on independent-dense evidence. It is a
  conservative coordinate filter whose behavior depends on coordinate
  diversity.
- The cap-plus-arithmetic arm is inert under SPLIT (`u` = `off` up to
  orientation), consistent with the cap being non-binding, and it is also
  inert under EXACT on this panel, consistent with v14.

## Smallest discriminating next experiment

One bounded probe: repeat the SPLIT-label extension comparison on a
broadened-insert sparse jackpot panel (`umi_insert_range` 180-284, the
mate-overlap-decidable domain already implemented by the generator), arms
`off`, `ue`, `use` at cap 64, 8 fresh seeds, with the same metric and sealing.
If `ue(SPLIT)` becomes permissive there while `ue(EXACT)` still suppresses,
the extension gate's sparse rejection is coordinate degeneracy of the fixed
270-nt fragment geometry, not absence of independent fragment evidence. If it
stays suppressive, the more direct follow-up is a diagnostic build that counts
extension admissibility rejections by reason (single coordinate versus cap);
that needs its own predeclaration because it changes source.

## Limits

Native-only synthetic evidence. Exact UMI equality is the declared molecule
identity. One insert length and HXB2-derived truth. No MiCall, container,
physical data, integrated panel, qualification, Psi, admission, promotion or
enablement claim is made. The feature remains default-off and is not proposed
for integration.

## Validation

- 85/85 arms rc 0; 85 unique run records; SEAL 85/85 `sha256sum -c` rc 0.
- `scripts/validate_v15.py`: 16 source pins and 5 binary pins, all 17 case
  manifests and every SPLIT transform, all 85 run records, SEAL, identity
  controls, SPLIT copy scale and canonical scorer hash verified; 0 failures.
- `scripts/split_analyze.py` re-verifies SEAL, identity and every SPLIT case
  independently and applies the predeclared G1-G4 rule.
- No Rust source changed, so no Rust suite was rerun; the five reused
  binaries are hash-pinned.

## Artifacts

Evidence root
`/workspace/QrnulHjUYLf7yvieLlMRYa-giving-x0Ksvf-split-gate-20261213/evidence`:
`PREDECLARATION-v15.md` copy + `.sha256`; `board-prereg-v15.txt` and
`board-post-prereg-v15.out` (HTTP 507); `bin/` five sealed binaries;
`pins.json`; `scripts/` harness, runner, analyzer and validator; `out/` 85
sealed FASTA + `SEAL.sha256` + `runs.jsonl` + `summary.json` +
`case-manifests.json` + `validity.json` + per-run logs; `analysis-v15.txt`;
`verdict.json`; `REPORT.md`; `COMMANDS.txt`; `SHA256SUMS`.
