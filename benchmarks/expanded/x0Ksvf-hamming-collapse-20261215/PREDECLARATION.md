# PREDECLARATION: coordinate-scoped Hamming-1 UMI collapse with abundance guard

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1, PCR jackpot).
Agent: `O5YOI5SSWYKsJmQ65Rtwiu-layer`.
Host: `marceline-dev` (`hostname` verified; the issue places this work there).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/O5YOI5SS-x0Ksvf-pcr-evidence-20261215/ivanka`; no shared checkout
was edited.

## State when this was hashed

This predeclaration was written and hashed **before any declared case was
generated and before any declared assembler arm ran**. Only source reading,
implementation, unit tests, release builds and hash verification ran.

- Base: `work/x0Ksvf-coordinate-sum-20261214` @ `aedc2567` (newest preserved
  x0Ksvf experiment tip; origin/main `3a1c49e2` fetched).
- Work branch: `work/x0Ksvf-hamming-collapse-20261215`.
- Source commit: `6f29a087` (tree `34aa811c`), Otto-signed, default-off.
- AGENTS.md `552756a8`, Intent 021 `9205af50` read at the base.
- Binaries (sha256): off `6c84df3c`, current `a04a05da`, collapse `dfcf3252`,
  collapse-trace `e4318d03`.

## Why this mechanism

The v4 cap-boundary matrix is a delivered NO-GO and is not repeated. Its B2
dense failure was carried by seed 1082, later adjudicated as a
content-preserving linearization/rotation with identical canonical 31-mer
content, not a cap threshold. v5 gate attribution then found the extension
coordinate gate reproduces every dense ON64 truth loss. Pair identity
(exact read-pair grouping) is a NO-GO because exact read identity both
over-merges colliding fragments and under-merges error-split copies.
Coordinate summing is INCONCLUSIVE: it never admitted a decision the current
rule rejected and only rejected cross-origin evidence. Its post hoc probe of
the sealed trace found that within one placement coordinate, Hamming-1 UMI
merges with a 3x abundance guard were **same-origin only, zero cross-origin**
in every probed variant. The same report's precise next action is to test that
coordinate-scoped collapse under a new predeclaration. This experiment does.

## Hypothesis

**H-COLLAPSE.** Under UMI sequencing errors, copies of one amplified molecule
split into exact-UMI ids that differ by one base. Within one placement
coordinate, collapsing such ids when the larger copy count is at least 3x the
smaller restores the amplified molecule as one unit, so the extension gate
stops treating amplification as independent fragment evidence, while
independent fragments - whose UMIs are not one edit apart at comparable
abundance - stay separate.

Mechanism: default-off `umi-extension-umi-collapse-experiment` (implies the
strand experiment). The loader carries a representative UB:Z token per dense
molecule id. At the extension gate, placements are grouped by coordinate;
within each coordinate, ids are unioned when their tokens are Hamming-1 and
`max(copies) >= 3 * min(copies)`; the component's copies are summed and the
existing rule (two components, different coordinates, disjoint molecules,
each within `COPY_CAP` 64) applies. `umi-collapse-trace` prints only the
`UMICOLLAPSE` merges; it changes no decision. With the feature off the
ordinary gate is byte-for-byte unchanged.

## Case set (fresh seeds 31000-31007)

`generate_case(DATA, "pcr_jackpot", seed, pairs, umi_mode="pcr_jackpot_umi_v1",
umi_pool=POOL, umi_molecules=M)`, fixed 270-base inserts, HXB2-derived truth.

| source | pool | molecules | pairs | seed |
|---|---|---:|---:|---:|
| jackpot-dense | jackpot | 520 | 20000 | 31000 |
| jackpot-low1200 | jackpot | 520 | 1200 | 31001 |
| independent | independent | 520 | 520 | 31002 |
| clonal | clonal | 1 | 2000 | 31003 |
| coordinate-collision | coordinate-collision | 2 | 2000 | 31004 |
| umi-collision | umi-collision | 2 | 2000 | 31005 |
| umi-error | umi-error | 1 | 2000 | 31006 |
| no-umi identity | ordinary | - | 2000 | 31007 |

Every UMI source has an `exact` and an `error10` label variant (14), plus the
raw no-UMI source: **15 variants**. `error10` mutates each pair's UB:Z token
independently with probability 0.10, retrying cross-origin collisions over all
36 one-base variants; truth bytes are copied and verified. Seeds are disjoint
from the preserved x0Ksvf predeclarations (checked in 30990-31010).

## Arms and stopping bounds

Arms: `off`, `current` (strand experiment), `collapse` (this feature) on all
15 variants = 45 runs; `collapse-trace` on 10 declared variants
(jackpot-low1200 exact/error10, independent exact/error10, umi-error
exact/error10, coordinate-collision exact/error10, umi-collision
exact/error10) = 10 runs. **Exactly 55 runs, no retries.**

Each invocation is `--reads1 R1 --reads2 R2 --output OUT` with an empty
environment, 900 s wall, `RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400. Any nonzero
exit or timeout stops the matrix and forces G1 failure. No seed is added after
seeing a result, no cap or ratio is retuned, and no failed arm is rerun.

## Metrics

- Canonical single-truth `score_panel` score and `truth31_union_recovery`
  from `benchmarks/expanded/pcr_jackpot_umi_molecule.py::score_output`.
- Score delta `collapse - current` per variant.
- Merge events from `UMICOLLAPSE at=... keep=... merge=... copies=AxB`,
  joined post hoc to generator molecule labels and classified `same` or
  `cross` origin. The analyzer independently reconstructs the declared merge
  rule from the sealed FASTQ and dense UMI map.
- Byte identity of FASTA outputs between arms where declared.

## Binding decision rule (GO iff G1-G7 all pass)

- **G1 integrity/implementation.** 55/55 runs rc 0 with an output file,
  unique records, read digests equal to the derived manifests, and
  `SEAL.sha256` verifies before truth is opened. No-UMI identity:
  `off == current == collapse == collapse-trace` byte-identical. On the 10
  traced variants `collapse` and `collapse-trace` FASTAs are byte-identical,
  and the traced merge multiset equals the analyzer's independent
  reconstruction.
- **G2 exact-UMI specificity.** Zero merge events on all seven `exact`
  variants (with exact UMIs every merge is cross-origin). Failure:
  `G2-exact-merge`.
- **G3 independent specificity.** Zero merge events on `independent-error10`.
  Failure: `G3-independent-merge`.
- **G4 positive control.** `umi-error-error10` has at least one merge and
  every merge is same-origin. Failure: `G4-no-positive-merge`.
- **G5 abundant-truth effect.** For `jackpot-dense-error10` and
  `jackpot-low1200-error10`, `truth31(collapse) >= truth31(current) - 0.001`;
  and at least one of the two strictly improves by `>= 0.001` truth31 or
  `>= +10` score. Failure: `G5-regression` or `G5-no-improvement`.
- **G6 control non-regression.** For clonal, coordinate-collision and
  umi-collision (exact and error10), `score(collapse) <= score(current) + 50`
  and `truth31(collapse) >= truth31(current) - 0.01`. Failure:
  `G6-control-profit` or `G6-control-regression`.
- **G7 pooled no-profit.** Mean score delta over {independent exact,
  independent error10, jackpot-dense error10, jackpot-low1200 error10,
  umi-error exact, umi-error error10} `>= -10`. Failure: `G7-pooled-mean`.

Any failing gate is a **NO-GO** with its named reason. There is no GO on a
subset, and an inert but specific rule is `G5-no-improvement`, not a GO.

## Scope

Native-only synthetic evidence on one HXB2-derived truth family, fixed
270-base inserts, exact-UMI equality as the declared molecule identity, and a
designed 10% UMI error stress level. No MiCall, container, physical data,
integrated frozen panel, RAM, timing, qualification, Psi, admission, promotion
or default-enablement claim. The feature stays default-off and is not proposed
for integration. No truth or reference is an input to assembly.
