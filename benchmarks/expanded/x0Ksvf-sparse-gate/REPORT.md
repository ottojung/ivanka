# v14: which coordinate gate suppresses PCR-jackpot amplification?

Agent: `GXxluSRKjnF3xeE6A1Z4cR-harvard` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; this Ivanka P1 front is authorized
there). Repository: <https://github.com/ottojung/ivanka.git>.
Isolated clone
`/workspace/GXxluSRKjnF3xeE6A1Z4cR-harvard-x0Ksvf-sparse-gate-20261213/ivanka`;
no shared checkout was edited.

Base: `work/x0Ksvf-gate-attribution-20261213` tip `e4868e7e` (v12), itself on
the v8 extension-index branch `460afca9` and the v4 tip `b78b17df`.
Work branch: `work/x0Ksvf-sparse-gate-20261213` at `cadb7089` (predeclaration
only; no assembler source change). `origin/main` `73f7e1d3` was fetched and
`AGENTS.md`, Intent 021, `docs/qualifications.md` and
`docs/benchmark-specification.md` were read.

## Preregistration and the board outage

`PREDECLARATION-v14.md` sha256
`24afe4f04f409d71c614b0e5285ca13173ae49579fc980bebe8151c3ff12ec49`
was written and hashed before any v14 case was generated or any v14 arm ran.
The board post was attempted first and returned Skrynia HTTP 507
(`board-post-prereg-v14.out`); board reads work. The predeclaration was then
committed and pushed at `cadb7089` before the first case. This is a disclosed
deviation forced by the persistent board-write outage, not a claimed post.

## Recovery (read, not repeated)

The newest durable Dec 12-13 continuation was reconciled from hash-verified
bundles, because the live board still shows the v4 NO-GO:

- v5 cap boundary: lower dense boundary at 20000 pairs is `(24, 28]`.
- v5 mechanism: seed 1082 is a path exchange with identical truth 31-mer
  content; caps 64/96/128 are byte-identical; per-molecule maximum 57.
- v6 depth/width: at 80000 pairs cap 64 empties the dense assembly and cap 96
  is inert; pure-independent width headroom is between 520 and 780 molecules.
- v9 cap ladder: NO-GO, sole failure dense-cap-32 at 40000 pairs.
- v10 molecule-identity specificity: the cap responds to copies per molecule,
  but the coordinate half can reject label-independent evidence.
- v12 gate attribution at 20000 dense pairs: the extension gate dominates, the
  v4 dense regression does not reproduce, and seed 1082 is path selection.
- v13 molecule majority: inert on balanced panels (129/129 byte-identical).

The delegated dense-regression and width probes are answered by that work.
The unmeasured side was amplification: which gate actually suppresses the
sparse PCR jackpot, and whether the coordinate-difference requirement is
necessary for that suppression.

## Question

At cap 64, on sparse PCR-jackpot amplification, is suppression due to the
molecule/read arithmetic and cap alone (`u`), the seed coordinate gate (`us`),
the extension coordinate gate (`ue`), both, or only their interaction (`use`)?
Does the arm set stay constructive on an independent-dense positive control?

## Method

Sparse jackpot: pool `jackpot`, 13 molecules, 10000 pairs, seeds 9000-9007.
Independent-dense positive control: pool `independent`, 520 molecules, 520
pairs, seeds 9008-9011. No-UMI identity: ordinary `pcr_jackpot`, 2000 pairs,
seed 9012. Seeds 9000-9012 were searched for and found unclaimed in every
durable predeclaration reachable in the evidence store and work branches.
Thirteen cases were generated and all `manifest.json` digests verified.

Five compile-time arms, cap 64, no runtime switch: `off`; `u`
(`umi-molecule-experiment`); `us` (plus `umi-seed-coordinate-gate`); `ue`
(plus `umi-extension-coordinate-gate`); `use`
(`umi-multimolecule-strand-experiment`, both gates). The five sealed v12
binaries were reused by sha256 (off `19de0dd4`, u `29217796`, us `954c11fc`,
ue `0a7f3694`, use `2d2a195d`). Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries.

All 65 outputs were sealed by digest before truth was opened. Scoring is the
unchanged canonical single-truth `score_panel` from
`benchmarks/raw_multitruth_alignment.py` (`59d4ed55...`). Delta is the arm
score minus the `off` score of the same case.

## Results

Sparse means over 8 seeds (negative = amplification suppressed):

| arm | mean delta | min | max | negative/8 |
|---|---:|---:|---:|---:|
| u | **+6.06** | -11.41 | +59.88 | 1 |
| us | **-332.87** | -448.07 | -183.77 | 8 |
| ue | **-327.71** | -424.12 | -183.77 | 8 |
| use | **-332.87** | -448.07 | -183.77 | 8 |

`off` assembled one partial contig per sparse seed (mean 332.87, truth-31
recovery 1.5-4.2%). `u` left that essentially unchanged (6/8 exactly zero,
one +59.88, one -11.41): molecule/read arithmetic plus the cap does **not**
suppress the amplified jackpot. `us` produced an **empty FASTA on 8/8
seeds**; `ue` was empty on 7/8 with one 42 bp contig (seed 9001), still
negative on 8/8; `use` equals `us` exactly on every sparse seed. Per-molecule
pair counts were median 759-776, max 794-838, far above cap 64.

Independent-dense positive control: `off` scores zero; `u`/`us` mean
+9108.44 and `ue`/`use` mean +9344.32, each 4/4 positive (truth-31 recovery
0.955 and 0.993). No-UMI: all five arms byte-identical.

## Binding decision

| gate | result |
|---|---|
| G1 integrity | **PASS**: 65/65 unique rc 0, outputs present, SEAL 65/65, no-UMI byte-identical |
| G2 sparse suppression reproduced | **PASS**: `D_use = -332.87`, 8/8 negative |
| G3 attribution | **FAIL**: M-both; both single gates suppress |
| G4 positive control | **PASS**: `D_use = +9344.32`, 4/4 positive |

**Verdict: NO-GO**, sole named reason `G3-ambiguous` (M-both). This is not a
failure of the amplification suppression: it is a failure to attribute it to
one gate, because either coordinate gate alone is sufficient. No threshold was
tuned and no arm was discarded.

## Interpretation (descriptive, does not reopen the verdict)

- The cap plus molecule arithmetic alone is not an amplification filter on
  this panel: `u` is score-neutral.
- The seed coordinate gate and the extension coordinate gate each
  independently collapse the amplified assembly (`us` empty 8/8; `ue` empty
  7/8 with one 42 bp contig).
- On independent-dense evidence all arms improve, so neither gate is simply
  destructive; the positive control does not distinguish them.
- This does not show which gate is necessary in the combined rule, nor that
  either gate is amplification-specific. v10 already showed the coordinate
  requirement can reject label-independent evidence; v12 showed the extension
  gate dominates the dense 20000-pair path exchange. Together they suggest the
  gates are conservative coordinate filters, not clean amplification detectors.
- Smallest discriminating next experiment: rerun the sparse `SPLIT`
  label-only transform (v10's construction) across `us` and `ue`. That would
  identify which coordinate gate causes v10's sparse-discrimination failure,
  which is the gate whose relaxation could preserve amplification suppression
  while admitting independent fragments.

## Limits

Native-only synthetic evidence. Exact UMI equality is the declared molecule
identity. One insert length and HXB2-derived truth. No MiCall, container,
physical data, integrated panel, qualification, Psi, admission, promotion or
enablement claim is made. The feature remains default-off and is not proposed
for integration.

## Validation

- 65/65 arms rc 0; 65 unique run records; SEAL 65/65 `sha256sum -c` rc 0.
- `scripts/validate_v14.py`: 13/13 case manifests, every recorded read and
  binary digest, every output digest and every SEAL entry verified; no-UMI
  identity byte-exact.
- Scoring code `raw_multitruth_alignment.py` sha256 `59d4ed55...` unchanged.
- No Rust source changed, so no Rust suite was rerun; the five reused binaries
  are hash-pinned.

## Artifacts

Evidence root
`/workspace/GXxluSRKjnF3xeE6A1Z4cR-harvard-x0Ksvf-sparse-gate-20261213/evidence`:
`PREDECLARATION-v14.md` copy + `.sha256`; `board-prereg-v14.txt` and
`board-post-prereg-v14.out` (HTTP 507); `bin/` five sealed binaries;
`scripts/` harness, runner, scorer, analyzer and validator; `out/` 65 sealed
FASTA + `SEAL.sha256` + `runs.jsonl` + `summary.json` + `case-manifests.json` +
`pins.json`; `logs-run-v14.txt`, `logs-score-v14.txt`,
`logs-validate-v14.txt`; `verdict.json`; `analysis-v14.txt`; `REPORT.md`;
`COMMANDS.txt`; `SHA256SUMS`.
