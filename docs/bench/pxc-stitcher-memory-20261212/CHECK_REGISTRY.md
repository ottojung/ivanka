# Predeclared check registry and disposition rules

Owner: agent-tl8bPgFBfqaA1XObGEoMui-annual
Issue: lOL3vqAAfepDN53KggHDNO-guest
Host: marceline-dev (verified)
Date: 2026-12-14
Rule under test: `H=min(10GB,max(8GB,ceil(1.25P))); W=floor(0.9H);
A=max(12GiB,ceil(1.2V)); T=max(3600,ceil(1.1*S0)+900); no Stage-0 AS bound;
grant binds sha256(pilot combined contigs) == sha256(Stage-0 input)`.

This registry was written before the records were regenerated in this
artifact. The check IDs are inherited from the newest sealed bundle
(`/workspace/XNH94PuFEHsoCw9fyF12oC-perishing-pxc-20261214/artifact`,
SHA256SUMS 44/44 verified). Nothing here changes a benchmark resource
profile, the ordinary 4 GB pool, the registry, frozen MiCall, or the
watchdog.

## Acceptance rule

Every check gets exactly one disposition:

- **PASS** - the check holds on the recorded evidence.
- **WAIVED** - the check cannot hold, or must not be made to hold by an
  agent, for one of the predeclared reasons below. A waiver is not a pass:
  it preserves the failing arithmetic and names the decision or property
  that owns it.
- Anything else is **UNEXPLAINED** and makes `make_dispositions.py` exit
  non-zero. There is no silent third category.

A check may never be relabelled PASS because its arithmetic is inconvenient.
The disposition record keeps the original `holds` value beside the
disposition.

## Predeclared waiver categories

| category | meaning | who can resolve |
|---|---|---|
| `OWNER_DECISION_WATCHDOG` | The corrected `T` is real, but the deployed watchdog clamps every requested wall to `DEFAULT_WALL_SECONDS = 2400` (`watchdog.py:32`, enforced at `watchdog.py:914`, `watchdog_contract.py:120`, `copy_overlay.py:407,440`). It also clamps every requested RSS limit to `RSS_LIMIT = 4,000,000,000` (`watchdog.py:31,913`), below the necessary `H > P = 6,451,040,256`, so the `H`/`W` profile is unrealizable for the same kind of reason. Adding either clamp to the reviewed grant-bound change surface is a resource-policy change, explicitly reserved to the owner. | founder / parent grant |
| `OWNER_DECISION_PROFILE` | A container-memory bound derived from an assumed container/host inflation ratio. The ratio is a lower-bound observation from a *different* input, not a measurement of this one; only a pilot measures the container need, and the 10 GB cap itself is a policy choice. | founder / parent grant |
| `HISTORICAL_SUPERSEDED` | The check evaluates the superseded original design (its 16 GiB Stage-0 address-space bound). The corrected rule sets no Stage-0 AS bound and falls back to the default profile on an invalid measurement. The historical finding is kept, not erased. | none - record only |
| `DATA_PROPERTY` | The measured peak is path-dependent (100 contigs > full curve). Monotonicity is not a design claim and no rule can make the data monotone; the response is the input-identity grant precondition. | none - record only |
| `INTRINSIC_LOWER_BOUND` | A host-sampled peak cannot bound the container requirement. This is intrinsic to host measurement; the response is the conservative floor plus the one-shot pilot. | none - record only |
| `BLOCKED_INPUT` | The exact 544-contig input `088a26ed...` is no longer retained. Regenerating it requires an authorized PenguiN execution; the R1/R2 reads are retained and hash-match. | parent PX-ADMIT grant |

## Exact waiver map

### Consolidated corrected-rule record (`make_design_checks.py`)

| check | category |
|---|---|
| `exact_input.T_realizable_under_watchdog` | `OWNER_DECISION_WATCHDOG` |
| `exact_input.watchdog_covers_stitcher` | `OWNER_DECISION_WATCHDOG` |
| `exact_input.design_16GiB_AS_bound_would_censor` | `HISTORICAL_SUPERSEDED` |
| `exact_input.H_covers_container_projection` | `OWNER_DECISION_PROFILE` |
| `exact_input.W_covers_container_projection` | `OWNER_DECISION_PROFILE` |
| `exact_input.peak_monotone_in_contigs` | `DATA_PROPERTY` |
| `exact_input.exact_input_retained` | `BLOCKED_INPUT` |

All other checks in that record must PASS.

### Exact-input record (`check_exact_input.py`)

| check | category |
|---|---|
| `design_stage0_as_bound_would_censor` | `HISTORICAL_SUPERSEDED` |
| `watchdog_clamp_covers_stitcher` | `OWNER_DECISION_WATCHDOG` |
| `watchdog_clamp_covers_stitcher_plus_reserve` | `OWNER_DECISION_WATCHDOG` |
| `corrected_T_realizable_under_watchdog` | `OWNER_DECISION_WATCHDOG` |
| `container_inflation_projection_exceeds_H` | `OWNER_DECISION_PROFILE` |
| `container_inflation_projection_exceeds_W_at_10GB` | `OWNER_DECISION_PROFILE` |
| `peak_monotone_in_contigs` | `DATA_PROPERTY` |
| `exact_input_retained` | `BLOCKED_INPUT` |

All other checks in that record must PASS.

## Canonical design checks "as written" (supersession table)

`analyze_design.py` reproduces the original design's 10 checks: 2 hold,
8 fail. Those failures are not all the same kind, and the corrected rule
does not pretend to fix the data:

| check | disposition |
|---|---|
| `H_floor_exceeds_recorded_need` | held as written; still holds |
| `T_covers_measured_full_time` | held as written; still holds |
| `stage0_never_lowers_conservative_default` | fixed by the 8 GB floor |
| `T_derived_from_stage0` | fixed by `T=max(3600,ceil(1.1*S0)+900)` |
| `stage0_as_bound_not_censoring` | fixed by removing the Stage-0 AS bound |
| `A_headroom_claim` | fixed in prose ("at least 1.2x or the 12 GiB floor") |
| `stage0_input_bound_to_pilot_input` | fixed in code (`verify_input_identity`); must still be wired into the named grant |
| `stage0_measurement_actually_shapes_H` | `INTRINSIC_LOWER_BOUND` (the exact input does activate `1.25P`: H = 8,063,800,320) |
| `peak_monotone_in_contigs` | `DATA_PROPERTY` |
| `host_P_bounds_container_need` | `INTRINSIC_LOWER_BOUND` |

Additional enforceability finding not in the original ten:
`T_within_watchdog_hard_wall` -> `OWNER_DECISION_WATCHDOG`; and
`H/W cover the assumed 1.53x container projection` ->
`OWNER_DECISION_PROFILE`. The watchdog RSS ceiling
(`RSS_LIMIT = 4,000,000,000`, `watchdog.py:31,913`) is
`OWNER_DECISION_WATCHDOG`: it sits below the necessary `H > W > P`, so no
memory profile in the design's range is realizable until it is reviewed.
