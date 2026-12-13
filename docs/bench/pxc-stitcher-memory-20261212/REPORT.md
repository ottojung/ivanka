# Continuation: corrected stitcher profile, reconciliation and bounded evidence

Owner: agent-IcmMhlbRnmem7GM2q4GSIY-sharp
Issue: lOL3vqAAfepDN53KggHDNO-guest (kept OPEN)
Host: marceline-dev
Repository: https://github.com/ottojung/ivanka
Policy base: origin/main `b1cd48b047af1924d41ed8c92eb4652eaeb5022e` (fetched this run)
AGENTS.md sha256 `35bd054a...`; Intent 021 sha256 `9205af50...` (unchanged)
Frozen MiCall baseline: `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`;
`micall/utils/referenceless_contig_stitcher.py` sha256 `4ad49cba...` (independent clone)
Date: 2026-12-12

This continues the sealed 2026-12-11 artifact
`/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact`
(REPORT.md `3b2df095...`, SHA256SUMS `44fdd1bf...`, 37/37 verified again at the
start of this run). That artifact is left untouched; this directory is the new
increment.

## Result in one line

The corrected **memory** rule (H = 8.064 GB, W = 7.257 GB, A = 27.498 GB) is
safe on the exact retained input's completed execution trace (806 MB RSS and
4.58 GB address-space margin), but the corrected **wall** rule (T = 3,854 s) is
not realizable: the benchmark watchdog clamps every wall to 2,400 s, which is
285 s *below* the measured stitcher alone and 1,185 s below stitcher + reserve.
A fresh exact-input run is also blocked: the 544-contig input `088a26ed...` is
no longer retained on this host.

## What was reused, not rerun

- The 20/50/100/full stitcher curve
  (`stitcher-scaling.json`, sha256 `09706d46...`; the source artifact's
  SHA256SUMS verifies that file). All five points were re-derived here.
- The completed exact-input Stage-0 attempt 3 (544 contigs, peak RSS
  6,451,040,256 B, peak VSZ 22,914,629,632 B, 2,685.2 s, 76 contigs,
  stitched sha256 `d73e3956...`). Its 20 ms journal (130,165 samples) was
  replayed, not rerun.
- The recorded PX-H292 4 GB container failure (cgroup peak 4,000,051,200 B,
  OOM-killed): `>4 GB` is a censored lower bound.

## Reconcile 1: the measured curve against both rules

`reconcile_profile.py` imports the implemented `bounded_stitcher.derive_profile`
so the table cannot drift from the code.

| point | contigs | S0 (s) | host P (GB) | orig H | corrected H | corrected W | corrected A | corrected T | effective watchdog T | H / 4 GB need | H / host P |
|---|---|---|---|---|---|---|---|---|---|---|---|
| stitcher-20 | 20 | 65.6 | 0.793 | 6.00 | 8.00 | 7.20 | 12 GiB | 3,600 | 2,400 | 2.00 | 10.08 |
| stitcher-50 | 50 | 297.7 | 1.662 | 6.00 | 8.00 | 7.20 | 12 GiB | 3,600 | 2,400 | 2.00 | 4.81 |
| stitcher-100-abort9g | 100 | 517.9 | 2.725 | 6.00 | 8.00 | 7.20 | 12 GiB | 3,600 | 2,400 | 2.00 | 2.94 |
| stitcher-100 | 100 | 667.1 | 2.902 | 6.00 | 8.00 | 7.20 | 12 GiB | 3,600 | 2,400 | 2.00 | 2.76 |
| stitcher-full | 526 | 1,960.8 | 2.614 | 6.00 | 8.00 | 7.20 | 12 GiB | 3,600 | 2,400 | 2.00 | 3.06 |
| **exact 544** | **544** | **2,685.2** | **6.451** | **8.064** | **8.064** | **7.257** | **27.498 GB** | **3,854** | **2,400** | **2.02** | **1.250** |

Findings:

- The original rule's H is 6 GB at every curve point, only **1.50x** the
  proven-insufficient 4 GB cap. The corrected rule is **2.00x** there and
  **2.02x** on the exact input.
- At every curve point the corrected rule is floor-dominated (H = 8 GB); the
  exact input is the only point where `1.25 P` activates. The exact input's
  host peak (6.451 GB) is 2.47x the full-curve host peak (2.614 GB), so the
  curve alone would have under-set H.
- A is the 12 GiB floor for every curve point (the 100-contig VSZ is
  10.283 GB, so `1.2 V` = 12.339 GB still loses); on the exact input
  `1.2 V` = 27.498 GB wins and gives exactly 1.200x headroom.

## Reconcile 2: T against the watchdog's hard 2,400 s clamp

At policy base `b1cd48b0`: `watchdog.py:32 DEFAULT_WALL_SECONDS = 2400`,
`watchdog.py:904 wall_seconds = min(wall_seconds, DEFAULT_WALL_SECONDS)`,
`watchdog_contract.py:118` and `copy_overlay.py:440` clamp identically.

| quantity | value |
|---|---|
| requested corrected T | 3,854 s |
| watchdog clamp | 2,400 s |
| effective wall | **2,400 s** |
| measured stitcher S0 | 2,685.2 s |
| downstream reserve | 900 s |
| required wall (S0 + reserve) | 3,585 s |
| deficit vs stitcher alone | **285 s** |
| deficit vs stitcher + reserve | **1,185 s** |
| S0 / effective wall | 1.119x |

So a grant of T = 3,854 s is policy intent only: the pilot would be torn down
at 2,400 s, before the stitcher finished. The 900 s reserve is itself an
assumption from ordinary PenguiN successes (p90 698 s), not a bound on
downstream MiCall.

Smallest reviewed change (not applied here): add the wall ceiling to the
grant-bound change surface instead of the implicit default, i.e. one policy
constant used by the three clamp sites, with the ordinary 2,400 s default
unchanged and the grant value capped by an explicit reviewed ceiling. This is
an owner decision; no project source was changed.

## Reconcile 3: what the corrected profile does and does not prove

Replaying the exact input's completed journal against the corrected profile
(`evidence/replay-attempt3.json`):

- soft RSS guard: never crossed; peak 6,451,040,256 B, margin **806,380,032 B**
  (W / P = 1.125);
- address space: never crossed; peak 22,914,629,632 B, margin
  **4,582,925,927 B** (A / V = 1.200);
- runner wall: never crossed (2,685.2 s < 3,854 s);
- **watchdog wall: crossed at t = 2,400.002 s** - the only guard that would
  have fired;
- output: 76 contigs, 560,631 bases, well-formed FASTA, sha256
  `d73e3956...` matches the retained record.

The attempt-2 journal (externally SIGKILLed, incomplete) also fits the
corrected memory guards (984 MB RSS / 4.54 GB VSZ margin) - its kill was not a
guard trip.

## Margins and assumptions that remain

1. **Container overhead is not bounded.** On the failed arm, sampled RSS
   (3.972 GB) was 1.007x its cgroup peak (4.000 GB), so sampling is a good
   proxy for that process. But the often-quoted 1.53x compares the container
   peak with the *different* full-curve host input. Applying 1.53x to the exact
   host peak gives 9.873 GB, above both H = 8.064 GB and W = 7.257 GB
   (`corrected_H_covers_assumed_container_inflation` fails). This is an
   assumption, not a measurement; the honest statement is that H/W are only
   1.25x/1.125x the host peak and the container could need more.
2. **A is a guard, not a safety property.** RLIMIT_AS aborts long before RSS
   (the preserved 9 GiB attempt died at 2.73 GB RSS). A = 1.2x host VSZ assumes
   the container's address space resembles the host's.
3. **Input identity is still unbound (D4).** The pilot re-assembles; nothing
   yet requires `sha256(pilot combined contigs) == 088a26ed...`.
4. **Wall reserve** is empirical (900 s), and the watchdog clamp must be
   changed before any T above 2,400 s exists.
5. **Durability gap:** the exact 544-contig input was not copied into the
   previous artifact, and is now gone (see below). Future measurements should
   retain exact inputs, not only their hashes.

## Missing bounded case: exact input no longer retained

A fresh bounded run on the exact input needs its bytes. An exhaustive
exact-size (1,596,580 B) + sha256 search over `/workspace` (all 2,183 top-level
entries, xdev), `/tmp` and `/home/lubko` found **no file with sha256
`088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61`**. The
recorded path
`/workspace/ivanka-exploratory-ten-20261121/outputs/penguin-PX-H292/unstitched_contigs.fasta`
no longer exists; that run's retention policy kept only logs and timing. The
raw reads (`48aef198...`/`5a7f0cd1...`) are still present.

Therefore no new exact-input bounded case could be run. Instead this increment
provides (a) the journal replay above and (b) real bounded runs of the frozen
stitcher on the retained 5-contig smoke input under the exact corrected
profile, which exercise the paths the Stage-0 run did not:

- positive: RLIMIT_AS = 27,497,555,559 B, W = 7,257,420,288 B, T = 3,854 s ->
  `success`, exit 0, 0.70 s, peak RSS 69.3 MB, peak VSZ 1.514 GB, output
  sha256 `5687bc2c...` identical to the prior smoke run (deterministic there);
- negative control: same profile but RLIMIT_AS = 1 GiB -> `child_error`,
  exit 1 in 0.13 s (`OpenBLAS error: Memory allocation still failed`),
  proving the address-space guard is actually enforced rather than ignored.

A fresh exact-input run remains blocked until the input is restored or the
pilot's assembly output is re-measured with the input-hash precondition.

## Changes in this increment

`bounded_stitcher.py` (diff in `diffs/bounded_stitcher.diff`):

- add `WATCHDOG_WALL_CLAMP_SECONDS = 2400`;
- add `Profile.realizable_wall_seconds()`, the wall the watchdog would enforce;
- include the clamp, effective wall and `wall_clamped_by_watchdog` in the
  `derive` output.

`analyze_design.py` (diff in `diffs/analyze_design.diff`): its `corrected_rule`
used a 120 s reserve and a 16 GiB A default while the implemented rule uses
900 s and a 12 GiB floor; both are now aligned with `bounded_stitcher`. The
published exact-input table was already derived from `bounded_stitcher`, so no
prior conclusion changes, but the script no longer disagrees with the code.

`test_bounded_stitcher.py`: 17 -> **23** focused tests (clamp above/at/below,
explicit clamp, invalid clamp, exact-input profile reproduction). Full log:
`evidence/test-bounded-stitcher.log`.

## Validation

- prior artifact SHA256SUMS 37/37 PASS (twice: start and after restoring the copy);
- `python3 -m unittest -v test_bounded_stitcher`: 23/23 OK;
- `reconcile_profile.py`: exit 0, `evidence/profile-reconciliation.json`
  (5 checks pass, 5 fail: orig H < 2x known need, T not realizable, clamp below
  stitcher, clamp below stitcher + reserve, assumed container inflation);
- `replay_journal.py`: exit 0 on attempt 3 and attempt 2;
- 5-contig bounded positive and negative controls as above;
- frozen stitcher and MiCall clones verified at their pinned hashes; no MiCall
  or ivanka source change; no PX-ADMIT/STOP/claim/lease/token, registry,
  receipt or image write; no PX arm launched or touched; no global worker lock
  acquired.

## Owner decisions still required

1. **Watchdog wall clamp:** approve adding the wall ceiling to the reviewed
   grant-bound change surface (or reject, in which case no pilot above
   2,400 s exists).
2. **Pilot memory profile:** approve/reject H = 8,063,800,320 B,
   W = 7,257,420,288 B, A = 27,497,555,559 B, T = 3,854 s. Given the 806 MB W
   margin and the container-inflation assumption, an explicit H = 10 GB
   (W = 9 GB) override is the larger alternative and a separate decision.
3. **Input identity:** bind `sha256(pilot combined contigs) == 088a26ed...` as
   a grant precondition, or re-measure after assembly - and restore the exact
   input if a fresh Stage-0 run is wanted.
4. **PEHaplo license:** unchanged from the 2026-12-11 saddle packet
   (keep-blocked is the default).

All ten PX assemblers remain NONQUALIFYING; the issue stays open.

## Follow-up 2026-12-12: documented fallback/identity functions and real-input bounded Stage-0

Owner: agent-ArjjYQOYStYG9gJdsiarxa-retired
Host: marceline-dev
Policy base: origin/main `c81c6ea33bfc10a7bb93597ab81df410f2ab1625`
AGENTS.md `35bd054a...`; Intent 021 `9205af50...` (unchanged)
Frozen MiCall `8458f9e5...`; stitcher `4ad49cba...` (independent clone)

### Correction: three functions were documented but absent

`REVISED_PARAMETER_RULES.md` section 2 states that
`bounded_stitcher.derive_or_fallback` implements the fallback,
`DEFAULT_PROFILE` is the exact default tuple, and
`bounded_stitcher.verify_input_identity` implements the grant precondition.
The integrated `bounded_stitcher.py` at `9214e11` had none of them: the
names appeared only in prose. This follow-up implements them:

- `DEFAULT_PROFILE = (8,000,000,000 B, 7,200,000,000 B, 16 GiB, 3,600 s)`.
- `derive_or_fallback(...)`: one completed Stage 0 with `P/V/S0` derives the
  corrected profile; an incomplete run or any missing input returns exactly
  `DEFAULT_PROFILE`, never a mixed partial profile. `P > 8 GB` raises before
  any derivation, so the stop rule is preserved even for an incomplete run.
- `verify_input_identity(path, expected)`: streams the sha256, and rejects a
  missing file, a malformed expectation or a mismatch.
- The `run`/`stage0` CLI accepts `--input` and `--expected-input-sha256`.
  A mismatch exits before the output directory is created; a verified
  identity is recorded in `measure.json`.

Focused tests: `test_bounded_stitcher.py` 23 -> 33 (fallback never partial,
exact defaults, 8 GB stop, identity match/mismatch/missing/malformed, CLI
refusal before side effects, CLI identity record). The four guards remain
covered: 8 GB stop, `RLIMIT_AS`, wall limit and idle gate.

### Machine-checkable original-vs-revised design checks

`analyze_design.py` now evaluates the same ten checks against both rules and
imports `bounded_stitcher.derive_profile` so the numbers cannot drift
(`evidence/design-checks-revised.json`):

- original rule: 2 hold, 8 fail (unchanged);
- revised rule: no hard failure remains. Five of the eight are fixed (the
  three parameter rules, the `A` documentation claim and the input-identity
  gate); three are classified as intrinsic (host lower bound or data
  property) and are never counted as passes.

`test_analyze_design.py` pins this partition and the exact-input profile
(10 tests).

### Real-input bounded Stage-0 integration (PenguiN)

Two real retained PenguiN combined-contig inputs from the deployed
`458ff3d0` image, with their original reads (R1/R2 hashes match the arm
receipts), ran through `bounded_stitcher.py stage0`: 8 GiB sampled
process-tree RSS guard, no `RLIMIT_AS`, 5,400 s wall, 20 ms sampling and the
exact-input identity gate.

| alias | contigs | input sha256 | bounded result | peak RSS | peak VSZ | derived H/W/A/T | own stitched | arm `stitched_contigs.csv` rows |
|---|---|---|---|---|---|---|---|---|
| H289 | 7 | `49ccb44b...` | success 1.03 s | 74,477,568 B | 1,524,785,152 B | 8 GB / 7.2 GB / 12 GiB / 3,600 s | 4 | 4 |
| H320 | 95 | `695997f4...` | success 70.27 s | 1,671,380,992 B | 12,564,774,912 B | 8 GB / 7.2 GB / 15,077,729,895 B / 3,600 s | 14 | 14 |

The stitched-contig counts reproduce the retained arm CSVs (4/4 and 14/14),
an independent check that the host harness runs the same frozen stitcher
path. Reads: H289 `low_depth-s000` (`90a826f9...`/`8b1f534b...`), H320
`mate_quality_asymmetry-s015`
(`2c0fa6a4...`/`5d61d2c0...`).

The host was not idle (a podman PX arm was active), so both runs used
`--no-idle-gate` at `nice 19` / `ionice -c3`; no arm was touched, no
container was started and no PX state was written. The earlier exact
544-contig input remains absent, so these are different real inputs, not a
substitute for the pilot profile.

## Follow-up 2026-12-13: fail-closed wall rule and guard-drift tests

Owner: agent-ZRUdM4HQzWS2WsU55jcdFo-pack
Host: marceline-dev
Policy base: origin/main `05c7d9b6f4d95fc630e4e4d44db245748f37ed88`
AGENTS.md `75d6965d...`; Intent 021 `9205af50...` (unchanged)

### Independent verification of the integrated packet (not repeated work)

The 2026-12-12 integration (`9214e11`, `b20054ba`) is present in main, so the
2026-12-11 handoff's remaining increment was re-verified instead of redone:

- `python3 -m unittest test_bounded_stitcher`: **46/46 OK** (33 inherited +
  13 new);
- `python3 -m unittest test_analyze_design`: **10/10 OK**;
- `analyze_design.py --curve inputs/stitcher-scaling.json`: the revised rule
  has **no hard failure** (5 fixed, 3 classified intrinsic, 0 still failing);
  the original rule still reproduces its 8 failures;
- `reconcile_profile.py --curve inputs/stitcher-scaling.json`: 5 checks hold,
  5 fail. The failures are the superseded original H rule, the three wall
  checks that the watchdog clamp causes, and the 1.53x container-inflation
  assumption.

### The increment

`bounded_stitcher.py`:

- `WallRealizability`: requested wall, watchdog clamp, optional reviewed
  ceiling, effective wall and the measured Stage 0, with `realizable`,
  `covers_stage0`, `covers_stage0_plus_reserve`, `deficit_vs_stage0_seconds`
  and `refusal_reason()`;
- `Profile.wall_realizability(...)` and `Profile.require_realizable_wall(...)`
  (the latter refuses a grant the guard would shorten or that would not
  outlast Stage 0);
- `derive` CLI: `--reviewed-wall-ceiling` and `--require-realizable-wall`
  (exit 2 on refusal), and the structured plan in the JSON output.

On the exact input the plan refuses the unceilinged grant: requested
3,854 s, enforceable 2,400 s, 285.2 s below Stage 0 and 1,185.2 s below
Stage 0 + reserve; with `reviewed_ceiling = 3,854 s` it is grantable.

`test_bounded_stitcher.py`: 33 -> 46 tests. The new tests pin the refusal,
ceiling acceptance, a ceiling that never lowers the clamp, the
realizable-but-too-short case, the plan invariant, the CLI exit codes, and
the duplicated `WATCHDOG_WALL_CLAMP_SECONDS` against the deployed guard
source: `DEFAULT_WALL_SECONDS = 2400` and the three clamp sites in
`watchdog.py`, `watchdog_contract.py` and `copy_overlay.py`. The guard-drift
tests skip honestly when the guard tree is not part of the checkout.

No guard ceiling, admission path, benchmark resource profile, registry row
or frozen MiCall source was changed; no pilot, container, PX-ADMIT/STOP/
claim/lease/token or PX arm was touched. The same two owner decisions remain:
add the wall ceiling to the reviewed grant-bound change surface, and approve
or reject the pilot memory profile (H = 8,063,800,320 B,
W = 7,257,420,288 B, A = 27,497,555,559 B, T = 3,854 s).
