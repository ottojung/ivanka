# Coordinate-sum amplification model versus UMI-level molecule admissibility

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `8lBvfy2bpZJRXKZ3uF4RB0-wage` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there and no comment directs another host).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/8lBvfy2bpZJRXKZ3uF4RB0-wage-x0Ksvf-pcr-jackpot-20261214/ivanka`;
no shared checkout was edited. Evidence root:
`/workspace/8lBvfy2bpZJRXKZ3uF4RB0-wage-x0Ksvf-pcr-jackpot-20261214/evidence`.
Work branch `work/x0Ksvf-coordinate-sum-20261214` at `b882cb8a`.

## Verdict

**INCONCLUSIVE under the literal predeclared G1-G6 rule**, with named reasons
**G2_umi_collision**, **G3_power**, **G4_specificity**,
**G5_loss_is_amplification** and **G6_dense_not_below_off**. G3 fails because
the coordinate-sum rule produced **zero new admissions** on all 15 variants,
so the specificity question has no new-admission sample.

The decisive descriptive finding (outside the binding rule) is negative for
**H-AMPCOORD**: coordinate summing is a strict subset of the current rule on
this panel. It suppressed **no** same-origin amplified evidence and lost
**84,886** coordinate pairs, **every one cross-origin** (independent
evidence). Its FASTA is byte-identical to `current` on 15/15 variants. No
generic improvement is warranted by this evidence; the feature stays
default-off.

## Base, predeclaration and the invalidated first attempt

- Base `640c5780` (newest x0Ksvf experiment tip, the pair-identity NO-GO).
  Source commit `b9dc3045` (coordinate-sum gate, full trace, unit tests);
  runner fix `3279e520`.
- `PREDECLARATION-v2.md` sha256
  `3891014fb6b9669f13869f97c35bb22f7853ab8259cec9c7c6139831dcf8287f`,
  hashed before any v2 case was generated or arm run, pushed at `b882cb8a`.
- The first v2-attempt predecessor (`PREDECLARATION.md` sha256
  `5cb02cf7...`, pushed at `fd1c19bc`) is **invalid and not used**: its
  runner armed every label variant on its source case, so exact and error10
  arms had identical read digests and the UMI-error transform was never
  assembled. The defect was found from identical read digests, not from
  inspecting an outcome. Its sealed bundle is retained under
  `invalid-attempt-1/` and its seeds 27100-27107 are retired.
- `origin/main` `7b980678` was fetched. AGENTS.md `75d6965d` and Intent 021
  `9205af50` were read at it.
- Board writes still return Skrynia HTTP 507; the pushed predeclaration is the
  durable pre-arm record. Board reads work.

## Recovery (read and verified, not repeated)

- v4 cap boundary: NO-GO; its B2 dense loss was carried by seed 1082, later
  resolved as a linearization representation effect with identical canonical
  31-mer content, and its width panel was saturated.
- v5 gate attribution (`360fa1e0`, GO-M-EXT): the extension coordinate gate
  alone reproduces every dense ON64 truth loss (15/15); the seed gate alone is
  truth-neutral.
- Extension singleton (`656ea3af`, GO) and low-copy specificity
  (`1fd77dad`, INCONCLUSIVE, descriptive M-AMPLIFICATION 0.872): under 10%
  independent UMI errors, most singleton-tie admissions at low copy are one
  original molecule; the clonal control reached no extension decision.
- Pair identity (`640c5780`, NO-GO): exact read-pair identity over-merges
  colliding fragments and under-merges error-split copies. Its precise next
  action is copy-scale-aware admissibility under UMI errors.

This experiment tests a different rule: amplification is modelled per
placement coordinate (copies summed across UMI variants), and independence is
modelled as distinct coordinates whatever the UMI token. No prior matrix was
rerun and no prior seed was reused.

## Source change (default-off, unmerged)

At `b9dc3045`, `umi-extension-coordinate-sum-experiment` implies the strand
experiment and replaces the extension gate with: group placements by
coordinate alone, sum copies, call a coordinate eligible when its sum is at
most `COPY_CAP` (64), and admit iff at least two distinct coordinates are
eligible. `umi-decision-trace-all` prints one `EXTALL accepted=... groups=...`
line per extension decision on stderr and changes no decision. The ordinary
gate is byte-for-byte unchanged when both features are off. `cargo fmt` is
clean; the Rust suites pass at default (221+51+13+6), strand (235+51+13+6),
coordinate-sum (242+51+13+6) and full trace (235+51+13+6).

## Cases, variants and arms

Fresh sources, fixed 270-base inserts, HXB2-derived truth:

| source | pool | molecules | pairs | seed |
|---|---|---:|---:|---:|
| jackpot-dense | jackpot | 520 | 20000 | 27200 |
| jackpot-low1200 | jackpot | 520 | 1200 | 27201 |
| jackpot-low600 | jackpot | 520 | 600 | 27202 |
| independent | independent | 520 | 520 | 27203 |
| clonal | clonal | 1 | 2000 | 27204 |
| coordinate-collision | coordinate-collision | 2 | 2000 | 27205 |
| umi-collision | umi-collision | 2 | 2000 | 27206 |
| no-umi identity | ordinary | - | 2000 | 27207 |

The first seven sources have `exact` and `error10` variants (each pair's UB:Z
token independently one-base mutated with probability 0.10, cross-origin
collisions retried over all 36 variants; zero fallbacks); the no-UMI source is
raw. Label variants change only the UB:Z token; truth is copied byte-identically
and verified. 15 variants, 60 arms (`off`, `current`, `coordsum`,
`trace-all`), no retry.

Binaries (sha256): off `5f12627c`, current `fa3e170f`, coordsum `7def6534`,
trace-all `948e919f`. Every invocation was exactly
`--reads1 R1 --reads2 R2 --output OUT` with an empty environment, 900 s wall,
`RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400.

## Results

G1 integrity **PASS**: 60/60 arms rc 0 with an output file, 60 unique records,
`SEAL.sha256` 60/60 `sha256sum -c` rc 0 before truth was opened, binary hashes
match, `trace-all` FASTA equals `current` on 15/15, no-UMI identity
`off == current == coordsum`.

Truth31 (canonical truth 31-mer recovery) and score; `coordsum` is
byte-identical to `current` on all 15 variants, so one column is shown:

| variant | off truth31 | current = coordsum | score current |
|---|---:|---:|---:|
| jackpot-dense-exact | 0.9949 | 0.9927 | 9914.3 |
| jackpot-dense-error10 | 0.9949 | 0.9927 | 9914.3 |
| jackpot-low1200-exact/error10 | 0.9944 | 0.9923 | 9923.4 |
| jackpot-low600-exact/error10 | 0.6336 | 0.6935 | 3513.4 |
| independent-exact/error10 | 0.0000 | 0.9910 | 9909.8 |
| clonal-exact/error10 | 0.0125 | 0.0000 | 0.0 |
| coordinate-collision-exact/error10 | 0.0125 | 0.0000 | 0.0 |
| umi-collision-exact/error10 | 0.0124 | 0.0000 | 0.0 |
| no-umi-raw | 0.0340 | 0.0340 | 369.8 |

Decision-level counterfactual over `EXTALL` records (dense molecule ids joined
through the emitted UMI to the generator origin):

| variant | decisions | current accepted | coordsum new | coordsum lost | lost pairs same/cross |
|---|---:|---:|---:|---:|---|
| jackpot-dense-exact | 317259 | 315876 | 0 | 2128 | 0 / 4491 |
| jackpot-dense-error10 | 307797 | 306304 | 0 | 1832 | 0 / 80395 |
| jackpot-low1200-exact | 374615 | 374615 | 0 | 0 | 0 / 0 |
| jackpot-low1200-error10 | 432233 | 432233 | 0 | 0 | 0 / 0 |
| jackpot-low600-exact | 124002 | 124002 | 0 | 0 | 0 / 0 |
| jackpot-low600-error10 | 109057 | 109057 | 0 | 0 | 0 / 0 |
| independent-exact/error10 | 344848 | 343008 | 0 | 0 | 0 / 0 |
| clonal, coordinate-collision, umi-collision | 0 | 0 | 0 | 0 | 0 / 0 |

Current-gate single-coordinate rejections, with the origin relation of the
molecule groups sharing that coordinate:

| variant | single-coordinate records | pairs same / cross |
|---|---:|---|
| jackpot-dense-exact | 76 | 0 / 76 |
| jackpot-dense-error10 | 1460 | 14909 / 1513 |
| jackpot-low1200-error10 | 700 | 1068 / 135 |
| jackpot-low600-error10 | 113 | 74 / 47 |
| independent-exact | 62 | 0 / 64 |

Under error10 the existing coordinate clause rejects mostly same-origin
amplification; with exact UMIs it rejects only cross-origin coordinate
collisions. The coordinate-sum rule, by contrast, only ever rejected
cross-origin admissions.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **PASS** (above) |
| G2 controls | **FAIL**: umi-collision reached no extension decision (seed gate rejects first), so the declared positive control is unexercised; independent (0 same, 0 ambiguous) and exact-jackpot checks pass, clonal outputs are empty |
| G3 power | **FAIL**: 0 new-admission coordinate pairs (need >= 20) -> **INCONCLUSIVE** |
| G4 specificity | **FAIL**: fraction undefined with zero new pairs |
| G5 retention | independent PASS (0 lost); loss-is-amplification **FAIL**: 0.00 < 0.75 (no lost pair is same-origin) |
| G6 truth | no-variant-regression PASS and mean PASS (delta 0.0); dense-not-below-off **FAIL**: coordsum 0.9927 = current 0.9927 < off 0.9949 by 0.0022 |

Literal verdict **INCONCLUSIVE**; no GO is possible.

## Interpretation

Coordinate summing treats every copy at one placement as one amplified unit.
On this panel that never admitted a decision the current rule rejected, and it
rejected 2128 dense decisions that the current rule admitted; every affected
coordinate pair was cross-origin independent evidence. It suppressed no
amplification. The current coordinate clause already rejects the error-split
same-origin placements (91% of its dense single-coordinate pairs under UMI
errors), and it also rejects cross-origin coordinate collisions. Summing
copies therefore adds no amplification discrimination while removing
independent evidence.

## Post hoc UMI-adjacency probe (descriptive, outside the binding rule)

A separate probe on the sealed trace, `scripts/probe_umi_adjacency.py`,
unions eligible groups within one coordinate when their UMI strings are
Hamming-1 (optionally only when the larger copy count is at least 3x the
smaller) and classifies each merged pair by origin. In every probed variant
the merges were **same-origin only, zero cross-origin**: low600-error10 51,371
Hamming-1 merges (4,371 at ratio 3), low1200-error10 688,406 (179,666),
dense-error10 21,618,248 (21,618,248), and zero merges on dense-exact,
low1200-exact and independent-exact. These are counts over recorded decisions,
not unique molecules, so this is a signal, not a rate. It suggests a
coordinate-scoped Hamming-1 UMI collapse, not a global one and not a copy-sum
rule, as the next testable mechanism.

## Limits

Native-only synthetic evidence, one HXB2-derived truth family, fixed 270-base
inserts, exact-UMI equality as the declared molecule identity, and a designed
10% UMI error stress level. The placement coordinate is the matched suffix
length, so equal coordinates mean equal fragment end, not necessarily equal
start. The clonal and collision controls never reach the extension gate
because the seed gate rejects them first; that is reported, not treated as an
extension pass. The post hoc probe is not a predeclared experiment. No MiCall,
container, physical data, integrated panel, RAM, timing, qualification, Psi,
admission, promotion or default-enablement claim is made.

## Precise next action

Do not pursue coordinate summing. If the UMI-error question is continued, test
a coordinate-scoped Hamming-1 UMI collapse with an abundance guard under a new
predeclaration, with the independent and exact-jackpot controls checking that
no cross-origin UMI pair is merged; the global variant is not indicated by the
probe.

## Artifacts

Evidence root `/workspace/8lBvfy2bpZJRXKZ3uF4RB0-wage-x0Ksvf-pcr-jackpot-20261214/evidence`:
`PREDECLARATION-v2.md` + `.sha256`, `PREDECLARATION.md` + `.sha256` (retired
v1), `COMMANDS.txt`, `scripts/` (harness, runner, analyzer, adjacency probe),
`bin/` four binaries, `out/` 60 sealed FASTA + `SEAL.sha256` + `runs.jsonl` +
`summary.json` + `case-manifests.json` + `transform-stats.json` +
`analysis-coordinate-sum.json` + `analysis-umi-adjacency.json` + per-run logs,
`seal-check.txt`, `analysis-run.txt`, `invalid-attempt-1/`, this report,
`SHA256SUMS`.

## Validation

- Two Otto-signed source commits and the v2 predeclaration commit pushed;
  `verify-otto-commit` reports OK with the declared agent co-author.
- Predeclaration hashed and pushed before any v2 case or arm.
- 60/60 arms rc 0 with output, 60 unique records, SEAL 60/60 verified before
  truth was opened.
- Rust suites: default 221+51+13+6, strand 235+51+13+6, coordinate-sum
  242+51+13+6, full trace 235+51+13+6, all 0 failed; `cargo fmt --check` clean.
- `ruff` E4/E9/F/B006/B018/B023 clean on the experiment scripts.
