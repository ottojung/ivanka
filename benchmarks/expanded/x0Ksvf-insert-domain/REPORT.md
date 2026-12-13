# v16: broadened insert geometry and the extension coordinate gate

Agent: `59zL0tP2TlLK0Ygu2x0rvz-days` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; this issue places the Ivanka P1
work there). Repository: <https://github.com/ottojung/ivanka.git>, isolated
clone `/workspace/59zL0tP2TlLK0Ygu2x0rvz-x0Ksvf-jackpot-20261213/ivanka`; no
shared checkout was edited.

Base: `work/x0Ksvf-split-gate-20261213` tip `4014d75c` (v15). Work branch:
`work/x0Ksvf-insert-domain-20261213` at `13657b7e` (`b70dc16e` predeclaration,
`13657b7e` evidence; no assembler source change). `origin/main` `5d98ac6f` was fetched and `AGENTS.md`
and Intent 021 were read.

## Recovery

The live board's newest visible message is still the v4 NO-GO handoff
(2026-12-12T01:13Z). Board writes have returned Skrynia HTTP 507 since
2026-12-11, so the Dec 12-13 continuation exists only in pushed branches and
sealed bundles. The v11 bundle was verified directly by me (`SHA256SUMS` rc 0,
`SEAL` 25/25, 25 unique rc-0 records, remote tip `def82b0c`): at dense seed
1082 the internal placement maximum is 56 (< cap 64), mate-overlap
undecidability is normal, and ON64 is a rotation of OFF with the same 9140
truth 31-mers. v5/v12 classify that event as a representation/path-selection
effect with a non-binding cap, so another dense score matrix would repeat
consumed evidence. The durable continuation's open question is v15's: under
`SPLIT` labels (every pair its own molecule, cap non-binding), the extension
coordinate gate still suppresses. v15 named the smallest discriminating next
experiment as this one, and it was executed unchanged.

## Preregistration and the board outage

`PREDECLARATION-v16.md` sha256
`782327916c31389ef4612ec2a1f3184deabc34ffe12127f4ff4bdf4f91c592ef`
was written and hashed, the board post was attempted once, and it was pushed
at `b70dc16e` before any v16 case was generated or any v16 arm ran. The board post returned
Skrynia HTTP 507 (`board-post-prereg-v16.out`); board reads work. This is the
same disclosed deviation as v10/v14/v15, not a claimed post.

## Question and hypothesis

Hold the reads byte-identical and relabel only the `UB:Z` token so every pair
is its own molecule. Then every `(molecule, coordinate)` placement has at most
two copies (the two mates), far below cap 64. Does the extension coordinate
gate (`ue`) still suppress when inserts are drawn from 180-284 instead of a
fixed 270?

- **H-GEOM**: broadened inserts create coordinate diversity, so `ue(SPLIT)` is
  permissive while `ue(EXACT)` still suppresses. Then the v15 SPLIT
  suppression is fixed-geometry coordinate degeneracy.
- **H-COORD**: `ue(SPLIT)` still suppresses. The coordinate requirement rejects
  label-independent evidence regardless of insert geometry.

## Cases, arms and binaries

Sparse PCR jackpot, 13 molecules, 10000 pairs, seeds `9400-9407`, generated
with `umi_insert_range=(180, 284)`; `SPLIT` derived by UMI-header-only
relabeling; no-UMI identity control seed `9408`. Four compile-time arms
(`off`, `u`, `ue`, `use`) at cap 64, 68 arms total, reusing the sealed v12
binaries by sha256 from the hash-verified v15 evidence. Every invocation was
exactly `--reads1 R1 --reads2 R2 --output OUT` with an empty environment,
900 s wall, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400 and no retries.

## Results

Mean delta over 8 seeds (negative = suppression; EXACT is the amplified
reference, SPLIT makes every pair a distinct molecule):

| arm | EXACT mean | EXACT neg/empty | SPLIT mean | SPLIT neg/empty |
|---|---:|---:|---:|---:|
| u | 0.00 | 0/8, 0/8 | **-0.26** | 1/8, 0/8 |
| ue | **-406.05** | 8/8, 8/8 | **-310.63** | 8/8, 4/8 |
| use | **-406.05** | 8/8, 8/8 | **-318.38** | 8/8, 5/8 |

Per-seed SPLIT `ue` deltas: -320.65, -494.83, -281.15, -102.71, -399.67,
-256.25, -546.15, -83.67. Under SPLIT the pair-copy scale is exactly one pair
per molecule (10000 molecules, max 1), so the cap cannot bind.

## Binding decision

| gate | result |
|---|---|
| G1 integrity | **PASS**: 68/68 unique rc 0, outputs present, SEAL 68/68, no-UMI byte-identical, off SPLIT == EXACT 8/8, all 8 SPLIT transforms verified |
| G2 reproduction | **PASS**: `use(EXACT)` suppresses (-406.05, 8/8) |
| G3 geometry class | **PASS**: `M-coordinate` (`ue(EXACT)` suppresses; `ue(SPLIT)` still suppresses) |
| G4 cap non-binding | **PASS**: `u(SPLIT)` is -0.26, not suppressed |

**Verdict: GO**, mechanism `M-coordinate`, no named reason. Predictions: P1
(G1), P2 (use EXACT suppresses), P4 (u SPLIT non-suppressed) and P5 (off
identity) confirmed; **P3 (M-geometry) FALSIFIED** - the opposite class was
observed.

## Interpretation (descriptive, does not reopen the verdict)

- Broadening inserts from a fixed 270 to 180-284 does not restore the
  assembly under `SPLIT`: `ue` remains strongly suppressive (-310.63 vs
  -325.14 at fixed 270), 8/8 negative, 4/8 empty. H-GEOM is falsified; the
  extension coordinate gate's rejection of label-independent evidence is not
  fixed-insert coordinate degeneracy.
- The cap-plus-arithmetic arm stays inert (`u(SPLIT)` -0.26, one seed -2.07),
  so the suppression is the coordinate requirement, not amplification
  arithmetic, consistent with v15.
- `ue` and `use` are nearly identical on SPLIT (-310.63 vs -318.38), so the
  seed gate adds little once the extension gate rejects; this is consistent
  with v12/v15.
- This is a conservative coordinate filter, not a clean amplification
  detector: it suppresses a panel that has no amplification. Whether that is
  acceptable is a product decision, not a claim of this experiment. The
  feature remains default-off.

## Limits

Native-only synthetic evidence; exact UMI equality is the declared molecule
identity. The broadened insert range is a declared synthetic geometry, not a
claim about real library insert distributions. No MiCall, container, physical
data, integrated panel, qualification, Psi, admission, promotion or
enablement claim is made. The feature remains default-off and is not proposed
for integration.

## Validation

- 68/68 arms rc 0; 68 unique run records; SEAL 68/68 `sha256sum -c` rc 0.
- `scripts/validate_v16.py`: 16 source pins and 4 binary pins, 17 case
  manifests (including `umi_insert_range` `[180, 284]`), every SPLIT
  transform, all 68 run records, SEAL, identity controls, SPLIT copy scale
  and canonical scorer hash verified; 0 failures.
- `scripts/analyze_v16.py` re-verifies SEAL, identity and every SPLIT case
  independently and applies the predeclared G1-G4 rule.
- No Rust source changed, so no Rust suite was rerun; the four reused
  binaries are hash-pinned.

## Artifacts

Evidence root
`/workspace/59zL0tP2TlLK0Ygu2x0rvz-x0Ksvf-jackpot-20261213/evidence`:
`PREDECLARATION-v16.md` + `.sha256`; `board-prereg-v16.txt` and
`board-post-prereg-v16.out` (HTTP 507); `bin/` four sealed binaries;
`pins.json`; `scripts/` harness, runner, analyzer and validator;
`out/` 68 sealed FASTA + `SEAL.sha256` + `runs.jsonl` + `summary.json` +
`case-manifests.json` + `validity.json` + per-run logs; `analysis-v16.txt`;
`verdict.json`; `REPORT.md`; `COMMANDS.txt`; `SHA256SUMS`.
