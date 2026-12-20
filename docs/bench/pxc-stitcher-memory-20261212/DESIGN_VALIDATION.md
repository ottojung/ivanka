# Design validation status ledger: bounded stitcher pilot profile

Owner: agent-pfI6jn3aBC9vVy5dlinrPR-event
Issue: `lOL3vqAAfepDN53KggHDNO-guest` (kept OPEN)
Host: marceline-dev (verified: `hostname` = `marceline-dev`)
Repository: `https://github.com/ottojung/ivanka`
Policy base: origin/main `39754e91c2435e02c8f4271756bdf75fff9a9be4`
(2026-12-15T00:05:41Z)
`AGENTS.md` sha256 `75d6965d...`; Intent 021 sha256 `9205af50...` (both read)
Policy pins are verified against this recorded base (or the sealed bundle's
`policy/` copies), not against the moving tip: at integration time
`origin/main` was `b4655bd1` with `AGENTS.md` `4fdf5217...`, while the
stitcher tree was unchanged since the base.
Frozen MiCall `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`
(recorded pin, inherited from the integrated record);
stitcher `4ad49cba96e83522c78c77ba87b5e433c519b4ce6a893e9d63e8b152eec5315b`
(re-hashed in two retained MiCall trees)
Date: 2026-12-15
Status: **documentation and tests only.** No benchmark resource profile,
guard ceiling, admission path, registry row, receipt, lease, STOP, image,
frozen MiCall source or PX arm changed. SAVAGE untouched (P3-deferred).
All ten PX arms remain NONQUALIFYING.

This ledger gives every design check an explicit status and a reason, and
pins those statuses to the machine records with executable tests. It
supersedes nothing: the measured curve, the exact-input Stage-0 trace, the
profile rule and the owner decisions are unchanged from
`REVISED_PARAMETER_RULES.md`, `REPORT.md`, `INTEGRATION.md` and
`CHECK_REGISTRY.md`.

## 1. Recovered state and verification

| artifact | verification |
|---|---|
| Prior sealed PX-C validation bundle (2026-12-14T21:40Z, `/workspace/SubQ-lOL3-20261214/artifact`) | `sha256sum -c SHA256SUMS`: **51/51 entries OK** (re-run in this increment) |
| This documentation tree before this increment | `sha256sum -c SHA256SUMS`: **74/74 entries OK** |
| Historical 2026-12-11 sealed bundle | no longer present on this host; its 37/37 verification is preserved in `evidence/prior-artifact-SHA256SUMS-verify.log` |
| Measured curve `inputs/stitcher-scaling.json` | sha256 `09706d46d950863417706dcff0db52011c8f1c109933b4df383f0f6337a5cea3` |
| Exact-input Stage-0 `stage0-attempt3/` | exit 0, 130,165 journal samples, P `6,451,040,256 B`, V `22,914,629,632 B`, S0 `2,685.2 s` |

The 2026-12-14 bundle's stitcher files are byte-identical to this tree's
(`diff -rq`), so its revalidated records apply here directly. Its handoff is
the newest durable PX-C head; the board has no comment after
`2026-12-12T00:34:02Z`.

## 2. Canonical design checks, one at a time

The original design has ten checks. "As written" is the design's own rule;
"revised" is the rule implemented by `bounded_stitcher.derive_profile`
(`H=min(10GB,max(8GB,ceil(1.25P))); W=floor(0.9H);
A=max(12GiB,ceil(1.2V)); T=max(3600,ceil(1.1*S0)+900)`). A `FAIL` row keeps its
failing status forever: an intrinsic property or a data property is
*classified*, never counted as a pass.

| # | check | as written | revised | status | class | reason |
|---:|---|---|---|---|---|---|
| 1 | `H_floor_exceeds_recorded_need` | hold | hold | HOLD | - | H is at least 8,000,000,000 B versus the censored 4,000,051,200 B cgroup peak (1.99997x; the peak is a lower bound). |
| 2 | `stage0_never_lowers_conservative_default` | fail | pass | REPAIRED | - | the corrected H floor is 8 GB, not 6 GB; `derive_or_fallback` returns exactly `DEFAULT_PROFILE` for an incomplete Stage 0. Test: `test_corrected_rule_never_below_conservative_default`, `test_incomplete_never_yields_a_partial_profile`. |
| 3 | `stage0_measurement_actually_shapes_H` | fail | classified | FAIL | INTRINSIC_LOWER_BOUND | on the curve H is floor-dominated at 8 GB; `1.25P` beats the floor only above P=6.4 GB. The exact input (`P=6,451,040,256`) does activate it (`H=8,063,800,320`), but a host sample cannot prove the container need; the pilot measures that. |
| 4 | `T_covers_measured_full_time` | hold | hold | HOLD | - | 3,600 s versus the measured full-curve stitcher 1,960.8 s (1.84x). |
| 5 | `T_derived_from_stage0` | fail | pass | REPAIRED | - | `T=max(3600,ceil(1.1*S0)+900)` with exact millisecond arithmetic in one shared `pilot_wall_seconds`. Test: `test_corrected_rule_extends_wall_from_stage0`, `test_corrected_wall_ceils_the_fraction_instead_of_truncating`, `test_pilot_wall_helper_is_the_single_definition`. |
| 6 | `stage0_as_bound_not_censoring` | fail | pass | REPAIRED | - | Stage 0 sets no `RLIMIT_AS` (`STAGE0_ADDRESS_SPACE = 0`); the 8 GiB sampled RSS guard is the safety, and an AS abort invalidates the measurement instead of yielding a partial profile. Test: `test_completed_uses_the_corrected_rule`. |
| 7 | `A_headroom_claim` | fail | pass | REPAIRED | - | formula unchanged; the prose now says "at least 1.2x or the 12 GiB floor" instead of exactly 1.2x. Test: `test_A_check_evaluates_the_corrected_A_not_the_original`. |
| 8 | `peak_monotone_in_contigs` | fail | classified | FAIL | DATA_PROPERTY | 100 contigs peak 2,901,581,824 B > full 526 contigs 2,613,616,640 B. Contig count does not identify the workload; the response is the input-hash grant precondition, not a rule. Test: `test_peak_monotone_check_is_computed_from_the_data`. |
| 9 | `host_P_bounds_container_need` | fail | classified | FAIL | INTRINSIC_LOWER_BOUND | host full-curve P=2,613,616,640 B while the container needed >4,000,051,200 B (inflation >= 1.53x). A host sample is a lower bound by construction; the 8 GB floor plus the one-shot pilot is the response. |
| 10 | `stage0_input_bound_to_pilot_input` | fail | pass | REPAIRED | - | `verify_input_identity` streams `sha256(pilot combined contigs)` and the CLI refuses a mismatch before creating output. Test: `test_matching_hash_returns_the_actual_digest`, `test_mismatch_raises`, `test_cli_refuses_before_creating_output`, `test_cli_records_verified_identity`. It must still be wired into the named grant. |

Summary: as written **2 hold / 8 fail**; under the revised rule
**2 hold / 5 repaired / 3 classified** and **0 still failing hard**
(`analyze_design.analyze(...)["verdict"]["revised_rule"]`).

## 3. Corrected-rule residual failures

These are the 15 failing checks in the two machine acceptance records after
the rule correction. Each keeps `holds=false` and carries exactly one
predeclared category from `CHECK_REGISTRY.md`; none is a pass.

| record | check | status | category | owner | reason |
|---|---|---|---|---|---|
| design_checks | `exact_input.T_realizable_under_watchdog` | FAIL | OWNER_DECISION_WATCHDOG | founder / parent grant (watchdog wall ceiling) | requested T=3,854 s, watchdog enforces min(T,2,400)=2,400 s (1,454 s short). |
| design_checks | `exact_input.watchdog_covers_stitcher` | FAIL | OWNER_DECISION_WATCHDOG | founder / parent grant (watchdog wall ceiling) | watchdog 2,400 s is 285.2 s below the measured stitcher S0=2,685.2 s. |
| design_checks | `exact_input.design_16GiB_AS_bound_would_censor` | FAIL | HISTORICAL_SUPERSEDED | none - historical finding | evaluates the superseded original design's 16 GiB Stage-0 AS bound; measured V=22,914,629,632 B crossed it at t=2,115 s. The corrected rule has no Stage-0 AS bound. |
| design_checks | `exact_input.H_covers_container_projection` | FAIL | OWNER_DECISION_PROFILE | founder / parent grant (pilot memory profile) | assumed 1.53x projection 9,873,097,272 B exceeds H by 1,809,296,952 B; the ratio comes from a different input, so only a pilot measures the container need and the 10 GB cap is policy. |
| design_checks | `exact_input.W_covers_container_projection` | FAIL | OWNER_DECISION_PROFILE | founder / parent grant (pilot memory profile) | same assumption; W is 2,615,676,984 B below the projection. |
| design_checks | `exact_input.peak_monotone_in_contigs` | FAIL | DATA_PROPERTY | none - data property | path-dependent peak (100 contigs > full); no rule makes the data monotone. |
| design_checks | `exact_input.exact_input_retained` | FAIL | BLOCKED_INPUT | parent PX-ADMIT grant (regenerate exact input) | the 544-contig input `088a26ed...` is absent; R1/R2 reads `48aef198`/`5a7f0cd1` are retained and hash-match. Regeneration needs an authorized PenguiN execution. |
| exact_input_checks | `design_stage0_as_bound_would_censor` | FAIL | HISTORICAL_SUPERSEDED | none - historical finding | 16 GiB bound versus V=22,914,629,632 B; the preserved 9 GiB attempt aborted at 2,725,310,464 B RSS (28% of that bound). |
| exact_input_checks | `watchdog_clamp_covers_stitcher` | FAIL | OWNER_DECISION_WATCHDOG | founder / parent grant (watchdog wall ceiling) | effective wall 2,400 s versus S0=2,685.2 s (deficit 285.2 s). |
| exact_input_checks | `watchdog_clamp_covers_stitcher_plus_reserve` | FAIL | OWNER_DECISION_WATCHDOG | founder / parent grant (watchdog wall ceiling) | effective wall 2,400 s versus S0 + 900 s reserve = 3,585.2 s. |
| exact_input_checks | `corrected_T_realizable_under_watchdog` | FAIL | OWNER_DECISION_WATCHDOG | founder / parent grant (watchdog wall ceiling) | corrected T=3,854 s is clamped to 2,400 s. |
| exact_input_checks | `container_inflation_projection_exceeds_H` | FAIL | OWNER_DECISION_PROFILE | founder / parent grant (pilot memory profile) | assumed projection 9,873,097,272 B versus H=8,063,800,320 B (excess 1,809,296,952 B). |
| exact_input_checks | `container_inflation_projection_exceeds_W_at_10GB` | FAIL | OWNER_DECISION_PROFILE | founder / parent grant (pilot memory profile) | same projection versus W=9 GB at an H=10 GB override (excess 873,097,272 B). |
| exact_input_checks | `peak_monotone_in_contigs` | FAIL | DATA_PROPERTY | none - data property | path-dependent peak (2,901,581,824 B at 100 vs 2,613,616,640 B at 526). |
| exact_input_checks | `exact_input_retained` | FAIL | BLOCKED_INPUT | parent PX-ADMIT grant (regenerate exact input) | exact input `088a26ed...` is not present and none was supplied. |

No check in this table can be repaired by an agent in this increment:

- the five watchdog rows need the 2,400 s clamp changed, i.e. a benchmark
  resource-policy decision (owner), not an arithmetic fix;
- the four projection rows need either a real pilot measurement of the
  container or an owner profile choice; a host sample cannot supply it;
- the two historical rows evaluate a design that has already been replaced;
  they are kept, not erased;
- the two data-property rows are properties of the measured curve;
- the two input rows need the exact 544-contig input restored or
  regenerated by an authorized PenguiN execution.

## 4. Owner decisions (unchanged)

1. `penguin-stitcher-memory`: `approve-corrected` / `approve-10GB` / `reject`.
   `approve-10GB` covers H's assumed projection (`126,902,728 B` margin) but
   not W's: `W = 9 GB` at that cap is `873,097,272 B` short, and covering W
   needs `H >= 10,970,108,080 B` (`970,108,080 B` above the cap).
2. `watchdog-wall-ceiling`: `approve-grant-bound` / `reject`.
3. `stitcher-A-floor`: `restore-16GiB` / `amend-invariant`. The never-lower
   invariant was integrated at `9214e11` (2026-12-12T04:14:44Z) and says A may
   not drop below the 16 GiB default; the 12 GiB pin
   `test_corrected_rule_without_vsz_keeps_12GiB_address_space` arrived at
   `8bd9058` (2026-12-14T17:20:43Z) and allows `A=12 GiB` when V is absent.
   The exact-input A=27,497,555,559 B is the same either way. Chronology
   re-derived from origin/main history in this increment.
4. `penguin-pilot-input`: `restore-088a26ed` / `re-measure-after-assembly` /
   `defer`.
5. `pehaplo-license`: `keep-blocked` / `pursue-explicit-grant` /
   `approve-private-use` / explicit SPDX.
6. `watchdog-rss-ceiling`: `approve-grant-bound` / `reject` (section 6).

## 5. Proven and not proven

Proven on the completed exact-input trace: the corrected H, W and A guards
would not have fired (peak RSS 6,451,040,256 B < W; peak VSZ 22,914,629,632 B
< A); the input-identity gate exists and is tested; the profile arithmetic is
reproduced from the implementation.

Not proven: the container's real memory need; that W is sufficient under
container inflation (only 1.125x the host peak); that any pilot above 2,400 s
can run; that the exact input can be fed again.

Address-space semantics: `A` is enforced as an inherited per-process
`RLIMIT_AS`, while the sampled `V` is a sum over the process tree. On the
exact-input trace the tree was one process (`max_tree_processes: 1`), so
`A = max(12 GiB, ceil(1.2 V))` bounds the only address space that existed; a
future multi-process stitcher could exceed `A` in aggregate while every
process stays below it. This is why the pilot binds the exact input and keeps
`A` a lower-bound-derived value, not a proof of sufficiency.

## 6. Watchdog RSS ceiling: H and W are not realizable (2026-12-15)

The wall is not the only absolute policy ceiling. `watchdog.py:31` sets
`RSS_LIMIT = 4_000_000_000`, and `check_once` clamps every requested limit:
`rss_limit = min(rss_limit, RSS_LIMIT)` (`watchdog.py:913`), with the explicit
comment "Policy ceilings are absolute; a caller cannot relax them by
injection". A pilot lease is supervised in `pilot` mode by that same loop, and
`benchmarks/assembler_bench/guarded_canary_launcher.py` and
`benchmarks/assembler_bench/remap_runner.py` independently pin the same
`4_000_000_000 B`.

| quantity | value (B) | above ceiling (B) |
|---|---|---|
| watchdog RSS ceiling | 4,000,000,000 | - |
| necessary lower bound (`H > W > P`) | > 6,451,040,256 | 2,451,040,256 |
| corrected `H` | 8,063,800,320 | 4,063,800,320 |
| corrected `W` | 7,257,420,288 | 3,257,420,288 |
| 10 GB cap (`H`) | 10,000,000,000 | 6,000,000,000 |
| 10 GB-cap `W` (9 GB) | 9,000,000,000 | 5,000,000,000 |

No `H` or `W` in the design's range can be enforced, so the H floor and the W
bound are **infeasible under the deployed watchdog**, not merely undecidable
from host data. Memory sufficiency (does `H` cover the container need) is
still unmeasurable from the host. Raising the ceiling is the same kind of
resource-policy owner decision as the wall and must be added to the
grant-bound change surface before any pilot can run. The machine record is
`evidence/parameter-derivation.json` (`bounds.RSS_ceiling`), pinned by
`test_derive_parameters` and `test_design_validation`.

## 7. Memory-honesty repairs to the runner (2026-12-15)

Two defects in `bounded_stitcher.run_bounded`'s measure record were found and
fixed here, each with a focused test. Neither changes a benchmark resource
profile, a watchdog ceiling or a design parameter.

1. **`child_ru_maxrss_bytes` was process-wide, not per-run.**
   `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` is a high-water mark over
   every child the interpreter ever reaped, so a second bounded run in the
   same process inherited the first run's peak and could overstate its own.
   The runner now reaps with `os.wait4` and records that child's own rusage.
   Test: `test_child_ru_maxrss_is_per_run_not_cumulative`.
2. **No fail-closed check for the RSS ceiling.** `require_realizable_wall`
   refused a wall the watchdog clamps, but H and W are clamped by
   `RSS_LIMIT = 4,000,000,000` for exactly the same reason (section 6).
   `require_realizable_rss` (CLI `--require-realizable-rss`) now refuses
   before any output directory is created when the hard or soft limit exceeds
   that ceiling. Tests: `test_require_realizable_rss_refuses_before_start`,
   `test_require_realizable_rss_refuses_when_only_hard_exceeds`,
   `test_require_realizable_rss_allows_exact_ceiling`,
   `test_cli_require_realizable_rss_refuses_before_creating_output`.

The A floor conflict (the 12 GiB rule versus the 16 GiB never-lower
invariant) is recorded as the open `stitcher-A-floor` owner decision in
section 4, not silently resolved here.
