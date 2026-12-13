# v11: mate-overlap decidability and internal copy distribution at the seed-1082 dense cap-64 regression

Agent: `uh3ksyOAnGyYnqERuF5mKF-battle`. Host: `marceline-dev`
(verified by `hostname`; this issue places the P1 work there). Repository:
<https://github.com/ottojung/ivanka.git>. Isolated clone:
`/workspace/uh3ksyOAnGyYnqERuF5mKF-x0Ksvf-jackpot-mechanism-20261213/ivanka`.
No shared checkout was edited.

Base: `work/x0Ksvf-cap-boundary-20261211` lineage, `d6d9fec7` (v8 copy trace on
the v4 tip `b78b17df`). Code commit `a4904ed1` (Otto-signed) adds the
mate-decidability and full copy-distribution traces. Predeclaration commit
`593aa26a` on `work/x0Ksvf-mate-decidable-20261213` (pushed; remote tip
matches). `origin/main` `5d98ac6f` was fetched and AGENTS.md and Intent 021
were read before the work.

## Verdict: GO, mechanism EXT (extension-gate path exchange)

Binding A1-A7 rule, applied exactly as predeclared:

| condition | result | measured |
|---|---|---|
| A1 identity | PASS | 25/25 arms rc 0 with output; trace = on64 on the target and six dense controls; no-UMI off = on64 byte-exact; target on128 = on64 |
| A2 target regression | PASS | delta(on64) = -1798.472021474293 (rule <= -100) |
| A3 cap not binding | PASS | internal COPYDIST max 56 <= 64; solid-seed cap class 0; extension cap class 0; on128 = on64 |
| A4 path exchange | PASS | contigs differ, canonical 31-mer sets equal, not orientation-equal |
| A5 mate-decidability | **NOT SUPPORTED** | u(1082) = 0.0148; max fresh control u = 0.01605; difference -0.00125 (rule needs >= +0.05) |
| A6 extension-gate class | PASS | 4 extension rejections with a structural class (all single-molecule), cap 0 |
| A7 fresh controls | PASS | six dense on64 deltas exactly 0.00; COPYDIST maxima 56-62 |

H_CAP is refuted, H_MATE is refuted, H_EXT is supported. No correction is
implemented: the regression is not a cap artifact. The feature stays
default-off and is not proposed for integration or enablement.

## Predeclaration

`PREDECLARATION-v11.md` sha256
`d14c5c841bddb119d9e7ab3e1b597e256a5e2926a0da57f7147da88561a380ab`, hashed
and committed at `593aa26a` **before any v11 case was generated and before any
v11 arm ran**. Fresh seeds 16000-16006 were verified absent from every remote
branch tip in the relevant predeclaration/experiment files. The rule was not
changed after outcomes were seen.

## Cases and arms

Every dense case is `generate_case(root, "pcr_jackpot", seed, 20000,
umi_mode="pcr_jackpot_umi_v1", umi_pool="jackpot", umi_molecules=520)` with
fixed 270-base inserts. The no-UMI case is `generate_case(root, "pcr_jackpot",
16006, 2000)`.

Four release binaries were built from exactly `a4904ed1`: off (no feature),
on64 (`umi-multimolecule-strand-experiment`), on128 (`umi-copy-cap-128`) and
trace (`umi-copy-trace`). Declared arms: target 1082 off/on64/trace/on128;
fresh dense 16000-16005 off/on64/trace; no-UMI 16006 off/on64. 24 declared
unique arms.

**Disclosed deviation:** 25 arms ran. The per-case loop also ran the trace arm
on the no-UMI identity case. That extra arm is trace = on64 = off and enters
no A2-A7 observable; A1 holds with or without it (trace = on64 on the target
and all six dense controls; no-UMI off = on64). No arm was rerun; `runs.jsonl`
has 25 unique records, all rc 0.

Every invocation was exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, RLIMIT_AS 4e9, RLIMIT_CPU 2400 s and no retries.

## Key measurements

### Internal per-placement copy distribution (new evidence)

`COPYDIST` dumps the assembler's own `(molecule, coordinate)` copy map, not
label geometry. At seed 1082: **20800 placements, maximum 56 copies, zero
placements above cap 64**. Fresh controls have maxima 56-62. The cap cannot
bind on any placement at this seed, so the regression cannot be cap
truncation.

### Mate-overlap decidability (new evidence)

`INSERTTRACE` records whether each read pair's fragment insert is decidable
from mate overlap. Seed 1082: 296/20000 undecided (1.48%). Fresh controls:
1.165%-1.605%. The target is inside the control range, so mate-overlap
undecidability is not elevated and cannot explain the regression.

### Gate rejections

Seed gate at seed 1082 (solid records, reads >= 15): 705 total, max group
copies 56, cap 0, single-molecule 685, single-coordinate 20, multi 0.
Extension gate: 4 rejections, all single-molecule, cap 0. No rejected decision
is cap-driven.

### Contig-level delta

OFF is one 9572-nt contig; ON64 is one 9602-nt contig. Both recover the same
9140 truth 31-mers and span the same truth interval 503..9642. ON64 is a
cyclic rotation of OFF (offset 7368 in OFF+OFF). The score loss
(8247.986785050589 -> 6449.514763576296) is a traversal/rotation difference,
not lost sequence or evidence.

### Controls

Six fresh dense seeds: ON64 delta exactly 0.00 on all six. No-UMI identity:
off = on64 = 468.92831206556696 byte-exact. Cap curve at seed 1082: on64 =
on128 = trace = 6449.514763576296.

## Interpretation

The v4 dense regression is a repeat-traversal path exchange at the extension
gate, consistent with the v5 readback's independent path-exchange and
extension attribution. This increment adds the two internal measurements v5
could not make: the copy cap is non-binding by the assembler's own placement
counts, and mate-overlap decidability is normal. The extension gate still
makes different choices (four structural rejections) and the resulting contig
is a rotation of the OFF contig. The known overhang-index defect at the base
is not corrected here.

## Limits

- Native-only synthetic evidence: no MiCall, physical data, integrated frozen
  panel, qualification, Psi, admission, promotion or enablement claim.
- One truth, one insert length, one target regression seed; no universal
  amplification threshold is claimed.
- The rule is measured as implemented at the pinned source; the known
  extension overhang-index defect remains.
- A GO states the predeclared mechanism classification, not release fitness.

## Artifacts

`/workspace/uh3ksyOAnGyYnqERuF5mKF-x0Ksvf-jackpot-mechanism-20261213/evidence`:
`PREDECLARATION-v11.md` (+ `.sha256`, also in the repo), `REPORT.md`,
`COMMANDS.txt`, `analysis-v11.txt`, `bin/` (4 sealed binaries),
`out-v11/` (25 sealed FASTA + `SEAL.sha256` + `summary.json` + `runs.jsonl` +
`case-manifests.json` + per-arm logs), `SHA256SUMS`.

Source: branch `work/x0Ksvf-mate-decidable-20261213` at `593aa26a`
(predeclaration) on `a4904ed1` (code), pushed non-force.
