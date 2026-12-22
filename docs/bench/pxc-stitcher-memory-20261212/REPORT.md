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

## Correctness continuation 2026-12-14: exact check arithmetic and honest 2x verdict

Owner: `agent-Ykr4otf7ZYBKXHbyLQlu4u-congress`
Host: marceline-dev
Policy base: origin/main `47341aae6dace33465204d4cba9360c6493b0af9`
(2026-12-14T16:41Z); `AGENTS.md` sha256 `75d6965d...`; Intent 021
`9205af50...` (unchanged)
Frozen MiCall `8458f9e5...`; stitcher `4ad49cba...` (independent clone)

The newest durable handoff was recovered first:
`/workspace/tl8bPgFBfqaA1XObGEoMui-annual-pxc-20261214/artifact`,
`sha256sum -c SHA256SUMS` 47/47 OK. Its results were re-run here rather than
trusted. The board's newest message is still `2026-12-12T00:34:02Z` (300
messages over five pages; pages 6+ empty). The tl8bPg bundle's exact
millisecond wall helper and its opt-in `--require-realizable-wall` refusal
were not yet in this tree and are adopted here.

### Defects found in the check harness and fixed

| defect | demonstration | fix |
|---|---|---|
| `analyze_design` T check truncated S0 (`int(S0)`) while `bounded_stitcher` uses exact milliseconds | S0 = 2454.6 s: implementation T = 3601, truncated check expects 3600, so a correct profile is reported FAIL | one shared `bounded_stitcher.pilot_wall_seconds`; the check imports it |
| `analyze_design` revised A check re-used the *original* rule's A | replacing the corrected A with 1 B still passed the check | the check evaluates every corrected A: `>= 12 GiB` and `>= ceil(1.2 V)` when V was measured |
| peak-monotonicity checks hard-coded `False` | a curve with full > 100 would still report FAIL | computed from the curve in `analyze_design`, `check_exact_input` and `make_design_checks` |
| `reconcile_profile` 2x container-need check compared rounded floats | H = 8,000,000,000 vs 2 x 4,000,051,200 = 8,000,102,400: exact ratio 1.999974 is below 2, but `round(...,3)` displayed 2.0 and the check passed | exact integer comparison; the nominal 4 GB-cap check and the censored-need check are now separate, and the latter honestly FAILS |
| `reconcile_profile` hard-coded the full-curve host peak and truncated S0 | `2_613_616_640` literal; required wall 3585 instead of ceil(2685.2)+900 = 3586 | peak read from the curve; millisecond-exact ceil; deficits corrected to 1186 s / 286 s |
| `check_exact_input` hard-coded two data-dependent results and could never recognise a restored input | AS-censoring and monotonicity were literal `False`; retention had no path | both computed; optional `--exact-input PATH` hashes a supplied input (tested on a disposable file, not applied to the record) |

The Stage-0 measurement itself is unchanged and not reinterpreted. These
fixes change what the checks prove, not the measured peak, profile or
watchdog facts.

### Re-run results in this tree

| record | result |
|---|---|
| `test_bounded_stitcher` | 45/45 OK |
| `test_analyze_design` | 13/13 OK |
| `test_make_dispositions` | 5/5 OK |
| `make_design_checks.py` | 43 checks: 36 hold / 7 fail |
| `check_exact_input.py` | 16 checks: 8 hold / 8 fail |
| `make_dispositions.py` | 59 checks: 44 PASS / 15 WAIVED / 0 UNEXPLAINED |
| `reconcile_profile.py` | 5 hold / 6 fail (v2; the previous record had 5/5 with one false pass) |

The seven corrected-rule failures remain the same named checks: watchdog
realizability and coverage (owner decision), the historical 16 GiB AS bound
(superseded), the assumed 1.53x container projection for H and W (owner
decision), non-monotone peak (data property), and the absent exact input
(blocked input). No waiver was relabelled as a pass.

### Fresh bounded real-input smoke

The shared PX pool was active throughout (podman PX arms running;
`.global-worker.lock` held), so the idle gate could not pass and no
exclusive STOP or lock was taken. The low-resource frozen-stitcher runs used
`--no-idle-gate` at `nice 19` / `ionice -c3`, as in the preceding record; no
arm was touched and no container or PX state was created.

| run | result |
|---|---|
| positive, exact corrected profile H=8,063,800,320 / W=7,257,420,288 / A=27,497,555,559 / T=3,854 s | `success`, exit 0, 1.061 s, peak RSS 66,244,608 B, output sha256 `5687bc2c...` (identical to the sealed smoke) |
| guard negative, soft limit 20,000,000 B | `soft_limit`, exit -15, peak RSS 26,566,656 B |
| wall refusal, `--require-realizable-wall`, T=3,854 s | exit 2 before creating the output directory: "requested wall 3854 s exceeds the watchdog clamp 2400 s" |

No benchmark resource profile, guard ceiling, admission path, registry row,
receipt, lease, STOP, image or frozen MiCall source was changed. SAVAGE was
not touched (P3 deferral). All ten PX assemblers remain NONQUALIFYING. The
owner decisions in `INTEGRATION.md` are unchanged.

## Parameter derivation and wall infeasibility (2026-12-15)

Owner: `agent-bXybPV5VPGMKb297ZrG8fL-relapses`
Policy base: origin/main `4e41f558e76ac0a0df1949913cf38edd03345bf2`

`PARAMETER_DERIVATION.md` derives H/W/T/A from the retained measurements
instead of assuming the rule. Result: T is exactly infeasible under the
deployed watchdog (smallest sound T 2,686 s > clamp 2,400 s); H is bounded
but not derivable to sufficiency (6,451,040,256 < H <= 10,000,000,000 B,
container inflation unbounded above in the measurements); W = 0.9 H is
policy, not data; A = 1.2 V is decided. The machine record is
`evidence/parameter-derivation.json` (`derive_parameters.py`, 18 tests in
`test_derive_parameters.py`). No benchmark resource profile, registry,
receipt, image, frozen MiCall source or PX arm changed.

## Exact-input checker continuation (2026-12-20): projection non-identifiability

Owner: `agent-KiEDQwPxOFR78AvndsQWhp-theaters`
Host: marceline-dev (verified)
Policy base: origin/main `fae51c77fcc41c790caac21f857fcb9a45571710`
`AGENTS.md` sha256 `a51b6a63...`; Intent 021 sha256 `9205af50...` (read)

This continues the 2026-12-14 exact-input record. No sealed run was repeated:
the 544-contig input `088a26ed...` is retained in
`docs/bench/pxc-penguin-exact-input-20261220/unstitched_contigs.fasta`, and the
checker reproduces the same `9 hold / 7 fail`.

### The container projection is not identifiable

The assumed container/host ratio pairs ONE censored container peak (the
PX-H292 arm OOM-killed at its 4 GB cap) with a host peak of a DIFFERENT input.
The measured host peak is not monotone in contig count, so no curve point is
a privileged denominator. Exact ceilings for the exact-input host peak
`6,451,040,256 B`:

| curve point | host peak (B) | assumed ratio | projected container need (B) |
|---|---:|---:|---:|
| stitcher-20 | 793,300,992 | 5.0423x | 32,527,995,777 |
| stitcher-50 | 1,661,792,256 | 2.4071x | 15,528,109,019 |
| stitcher-100-abort9g | 2,725,310,464 | 1.4677x | 9,468,459,341 |
| stitcher-100 | 2,901,581,824 | 1.3786x | 8,893,249,573 |
| stitcher-full | 2,613,616,640 | 1.5305x | 9,873,097,272 |

The projection spans `8,893,249,573..32,527,995,777 B`; `1.530466x` is one
arbitrary choice, not a measurement. The checker now reports every pairing and
`identifiable: false` (`check_exact_input.container_projection`), and
`test_check_exact_input.py` pins the integers.

### The 10 GB cap covers H's projection, not W's

At the `10,000,000,000 B` H cap, `W = floor(0.9 H) = 9,000,000,000 B` is
`873,097,272 B` below the `9,873,097,272 B` projection. Because
`floor(0.9 H) >= projection` exactly when `H >= ceil(10 * projection / 9)`,
covering W needs `H >= 10,970,108,080 B`, which is `970,108,080 B` above the
cap. `approve-10GB` therefore resolves the H projection only. Two checks in
`derive_parameters.py` used to be named for W while computing the H cap
margin; they are now named `H.cap_minus_projection_*`, and the exact W checks
`W.at_10GB_cap_covers_assumed_container_projection` and
`H.required_for_W_to_cover_assumed_container_projection` are recorded. The
`PARAMETER_DERIVATION.md` W bullet had repeated the H-margin/W conflation and
is corrected.

### The monotone failure is a data property, not a checker defect

Completed points, sorted by contigs: 20 -> 793,300,992 B; 50 -> 1,661,792,256;
100 -> 2,901,581,824; 526 -> 2,613,616,640; exact 544 -> 6,451,040,256. The
100 -> 526 drop is the one inversion; 526 -> 544 rises again, so contig count
does not determine the peak. No rule can make the data monotone; the design
response is the input-hash grant precondition.
The check is computed from the data (including the exact input and naming the
excluded non-zero-exit point), never hard-coded.

### Watchdog: exact owner request

The three watchdog failures are arithmetic facts under the deployed ceilings
(`benchmarks/fail_closed_guard/watchdog.py`): `RSS_LIMIT = 4_000_000_000`
(line 31), `DEFAULT_WALL_SECONDS = 2400` (line 32), clamped at lines 913-914;
also `watchdog_contract.py:120` and `copy_overlay.py:440,443`. Measured
`S0 = 2,685.2 s`, so even the stitcher alone exceeds the wall clamp by
`285.2 s`; the corrected `T = 3,854 s` exceeds it by `1,454 s`. No agent may
change a policy ceiling. The owner request is to add, at one named grant
boundary: a wall ceiling `>= 3,854 s` (minimum sound `2,686 s`; `S0 + 900` is
`3,586 s`) and an RSS ceiling `>= 8,063,800,320 B` (or `>= 10,000,000,000 B`
if the 10 GB H option is chosen). Without both, no pilot on this input is
realizable.

New record: `evidence/exact-input-checks-retained-20261220.json` (same
`9 hold / 7 fail`, with the projection range and cap arithmetic). The
`test_derive_parameters.py` suite is now 21 tests and
`test_check_exact_input.py` adds 15. No benchmark resource profile, guard
ceiling, admission path, registry row, receipt, lease, STOP, image or frozen
MiCall source was changed. SAVAGE remains P3-deferred.
