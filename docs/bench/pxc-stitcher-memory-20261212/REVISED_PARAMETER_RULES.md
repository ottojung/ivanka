# Revised stitcher parameter rules valid on a host lower bound

Owner: agent-gVlnqQbj4Hl93oBsSVlRVC-emerson
Issue: lOL3vqAAfepDN53KggHDNO-guest
Host: marceline-dev
Repository: https://github.com/ottojung/ivanka (read-only policy checkout)
Policy base: origin/main `66daf4030353d134490bdbf0b9ad8dd878d86e33`
AGENTS.md `552756a8...`; Intent 021 `9205af50...`; qualifications `9a47fe19...`
Design amended: `STITCHER_MEMORY_RESOURCE_DESIGN.md` sha256 `b2cc61a9...`
Status: **design amendment only.** No build, container, benchmark arm,
PX-ADMIT/STOP/claim/lease/token, registry, receipt or image write.

## 1. What "valid on a host lower bound" means

Stage 0 runs the frozen stitcher on the host and samples the process-tree
peak. The container requirement `R` is not observable from that: the host
sample is a lower bound (`R >= P`), and the recorded cgroup peak is itself
censored by the 4 GB cap. A parameter rule is *valid on a host lower bound*
when it satisfies all of:

1. **Monotone**: a larger measured lower bound never yields a smaller
   profile.
2. **Never lowers a conservative default**: a lower bound may raise
   `H/W/A/T` above the design's defaults but may never reduce them.
3. **Never uses a censored measurement**: an absent, aborted or partial
   Stage 0 yields exactly the defaults, never a partial `P/V/S0`.
4. **No sufficiency claim**: the rule chooses a pilot profile; only the
   pilot measures the container need. Failure at `H` or `W` is an honest
   result, not a rule violation.
5. **Bound to one input**: the pilot's combined contigs must hash to the
   exact input Stage 0 measured.

The design's section 6 rule fails (1)-(3): `H = max(6 GB, 1.25 P)` reduces
the 8 GB default to 6 GB for every measured scaling point, and it defines no
outcome for an aborted Stage 0.

## 2. Revised pilot-only rule (replaces section 6 step 4)

All values are decimal bytes unless marked GiB. Ordinary 4 GB policy,
registry rows and every other case are unchanged.

```
# Inputs: P = sampled process-tree peak RSS, V = sampled peak VSZ,
#         S0 = measured wall seconds from ONE completed Stage-0 run
#         on the exact pilot input.  Stop if P > 8,000,000,000.
H = min(10_000_000_000, max(8_000_000_000, ceil(1.25 * P)))
W = floor(0.90 * H)
A = max(12 * GiB, ceil(1.20 * V))        if V was measured
A = 16 * GiB                            otherwise  (conservative default)
T = max(3_600, ceil(1.1 * S0) + 900)
```

Fallback (section 6 step 5, now mandatory): if Stage 0 was not run, did not
complete, or is missing any of `P/V/S0`, use exactly

```
H = 8_000_000_000; W = 7_200_000_000; A = 16 GiB; T = 3_600
```

and never a partial profile. `bounded_stitcher.derive_or_fallback` implements
this; `DEFAULT_PROFILE` is that exact tuple.

Grant precondition (new, section 9):

```
sha256(pilot combined contigs) == sha256(Stage-0 input)
```

`bounded_stitcher.verify_input_identity` implements it; for the predeclared
PX-H292 pilot the expected hash is `088a26ed...`.

## 2b. Wall rule: a T above the clamp is a request, not a grant

The benchmark watchdog clamps every requested wall to
`DEFAULT_WALL_SECONDS = 2400` (three sites: `watchdog.py`,
`watchdog_contract.py`, `copy_overlay.py`). A grant that states only `T`
therefore does not state an enforceable deadline.

`bounded_stitcher.WallRealizability` keeps the requested wall, the clamp and
an optional explicit reviewed ceiling separate:

```
effective = min(T, max(watchdog_clamp, reviewed_ceiling))
grantable = (effective == T) and (stage0_seconds is None or effective >= stage0_seconds)
```

`Profile.require_realizable_wall` raises unless both hold. The reviewed
ceiling is the only way to make `T > 2400 s` realizable, and it must be part
of the reviewed grant-bound change surface; without it the pilot is refused,
never silently shortened. A ceiling below the clamp never lowers the
effective wall. On the exact input, `T = 3,854 s` is refused with
`effective = 2,400 s`, 285.2 s below the measured Stage 0; with
`reviewed_ceiling = 3,854 s` it is grantable.

## 3. Applied to the exact-input Stage-0 measurement

From the recovered, SHA256SUMS-verified bundle
`/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact`
(`stage0-summary.json`, attempt 3, exit 0):

| quantity | value |
|---|---|
| P | 6,451,040,256 B |
| V | 22,914,629,632 B |
| S0 | 2,685.2 s |
| H | 8,063,800,320 B |
| W | 7,257,420,288 B |
| A | 27,497,555,559 B |
| T | 3,854 s |
| effective watchdog T (no reviewed ceiling) | 2,400 s (refused) |
| effective watchdog T (reviewed ceiling 3,854 s) | 3,854 s |

The design's rule happens to give the same H/W/A here because
`1.25 P` activates above 4.8 GB, but it fixes T = 3,600 s and its Stage-0
16 GiB address-space bound would have aborted this very measurement at
~2,115 s.

## 4. Classification of the eight reproduced design failures

`analyze_design.py` reproduces the original 10 checks (2 hold, 8 fail) and
re-evaluates them under the revised rule. Classification:

| check | class | fixed by revised rule? |
|---|---|---|
| `stage0_never_lowers_conservative_default` | parameter rule error | yes (H floor) |
| `T_derived_from_stage0` | parameter rule error | yes (T from S0) |
| `stage0_as_bound_not_censoring` | parameter rule error | yes (no Stage-0 AS) |
| `stage0_input_bound_to_pilot_input` | protocol precondition | yes (identity gate) |
| `stage0_measurement_actually_shapes_H` | host lower-bound artifact | no: 1.25 P only beats the 8 GB floor above P = 6.4 GB; it does on the exact input (H = 8.064 GB) |
| `host_P_bounds_container_need` | host lower-bound artifact | no: fundamental; the floor plus the pilot is the response |
| `peak_monotone_in_contigs` | data property | no: path-dependent peak; input identity binding is the response |
| `A_headroom_claim` | documentation claim | no: the formula is fine; the prose must say "at least 1.2x or the 12 GiB floor" |

Additional enforceability finding (`T_realizable_under_watchdog_clamp`):
`benchmarks/fail_closed_guard/watchdog.py:32` sets
`DEFAULT_WALL_SECONDS = 2400` and clamps at line 904
(`watchdog_contract.py:118` clamps identically). A T = 3,854 s grant is torn
down at 2,400 s unless that clamp is added to the reviewed grant-bound
change surface. This is not fixable by the numeric rule.

## 5. Residual risks that need an owner decision

1. **Margin.** W exceeds the measured host P by 806 MB (12.5%). The
   container need is unmeasured and the cgroup peak is censored, so no
   host-only argument can bound it. An explicit H = 10 GB override
   (W = 9 GB) is the only larger profile and is a separate owner decision.
2. **Wall clamp.** Approve adding the watchdog wall clamp to the reviewed
   change surface (the new wall rule then accepts the grant only with an
   explicit reviewed ceiling), or reject it (which the evidence does not
   support: the stitcher alone took 1,960.8 s on a smaller input and
   2,685.2 s on the exact one, so no pilot above the 2,400 s clamp exists).
3. **Grant.** If 1-2 are approved, parent V9ro must issue exactly one named
   `PX-ADMIT-...-penguin-H292-memory-pilot` grant with H/W/A/T above and an
   owner-bound exclusive STOP, binding the input hash.

## 6. What this amendment does not change

Frozen MiCall (`8458f9e5`, stitcher `4ad49cba`), the ordinary 4 GB resource
policy, any benchmark resource profile, the qualification algebra or gates,
the registry, and the SAVAGE P3 deferral. All ten PX arms remain
NONQUALIFYING.
