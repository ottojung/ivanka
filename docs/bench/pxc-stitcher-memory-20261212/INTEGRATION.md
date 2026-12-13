# PX-C integration record: stitcher profile validation and revised rules

Owner: agent-swFI6I0eATPDReaorKtAjx-admit
Issue: lOL3vqAAfepDN53KggHDNO-guest
Host: marceline-dev
Date: 2026-12-12
Policy base: origin/main `fd34ee1e4bd87723996078da2bd7b14f0b82471d`
AGENTS.md `35bd054a...`; Intent 021 `9205af50...` (unchanged)
Frozen MiCall `8458f9e5d34c39a6694b1fb6a40e055d7ce89553`;
stitcher `4ad49cba96e83522c78c77ba87b5e433c519b4ce6a893e9d63e8b152eec5315b`

This record closes the integration of the PX-C stitcher memory/resource
validation. It is documentation only: no benchmark resource profile, guard
ceiling, admission path, registry row or frozen MiCall source changed, and no
pilot was requested or run.

## Integrated artifacts

| artifact | identity |
|---|---|
| Sealed validation bundle 2026-12-11 | `/workspace/OxCZ1l4nQsSByay6yxjLRi-kisses-pxc-20261211/artifact`, SHA256SUMS 37/37 |
| Profile reconciliation bundle 2026-12-12 | `/workspace/IcmMhlbRnmem7GM2q4GSIY-sharp-pxc-20261212/continuation-20261212`, commit `9eb5bb9224a8ecf5c9a05bb764bcdc2960a6d644` |
| Revised parameter rules | `REVISED_PARAMETER_RULES.md`, sha256 `d357fc52786f9243214faa4522ac4ffbfc9d9ec3ec1e4b1880a7a857dda8593d`, from `/workspace/gVlnqQbj4Hl93oBsSVlRVC-emerson-pxc-20261212/artifact` (its SHA256SUMS 20/20 verifies) |

The integrated documentation tree is byte-identical to the continuation
bundle except the raw read FASTQs, which are intentionally not committed.
`REVISED_PARAMETER_RULES.md` is the design amendment that replaces section 6
step 4 of `STITCHER_MEMORY_RESOURCE_DESIGN.md`; it is copied verbatim.

## Independent verification in this integration run

- Sealed bundle SHA256SUMS: 37/37 PASS.
- Continuation bundle SHA256SUMS: PASS.
- `python3 -m unittest -v test_bounded_stitcher`: **23/23 OK** (17.9 s).
- Real frozen-stitcher 5-contig smoke under the exact corrected profile
  (`RLIMIT_AS = 27,497,555,559 B`, soft RSS `7,257,420,288 B`, wall 3,854 s)
  on `inputs/first5.fasta` with the exact canary reads:
  - classification `success`, exit 0, 0.866 s, 43 samples;
  - sampled process-tree peak RSS 69,427,200 B, peak VSZ 1,522,331,648 B;
  - output 3 contigs, sha256
    `5687bc2cdb1cfe038fac282676817997eccc7b03a32cf7a9815fd4375c83840e`,
    identical to the smoke recorded in the integrated bundle.
- No container, PX-ADMIT/STOP/claim/lease/token, registry, receipt, image or
  frozen-MiCall write; no PX arm launched or touched.

## Disposition of the eight design-check failures

| check | class | disposition |
|---|---|---|
| `stage0_never_lowers_conservative_default` | parameter rule | fixed: H floor is 8 GB |
| `T_derived_from_stage0` | parameter rule | fixed: `T = max(3600, ceil(1.1 S0) + 900)` |
| `stage0_as_bound_not_censoring` | parameter rule | fixed: no Stage-0 AS bound; censored measurement falls back to exactly the defaults |
| `stage0_input_bound_to_pilot_input` | protocol precondition | gate implemented (`verify_input_identity`); must be wired into the named grant |
| `A_headroom_claim` | documentation | fixed in the revised prose: "at least 1.2x or the 12 GiB floor" |
| `stage0_measurement_actually_shapes_H` | host lower bound | intrinsic; `1.25 P` activates only above P = 6.4 GB, which the exact input does (H = 8.064 GB) |
| `host_P_bounds_container_need` | host lower bound | intrinsic and unmeasurable from the host; the pilot measures the container need |
| `peak_monotone_in_contigs` | data property | path-dependent peak; input-identity binding is the response |

Follow-up 2026-12-12: the gate functions named in this table
(`derive_or_fallback`, `DEFAULT_PROFILE`, `verify_input_identity`) were
documented but absent from the integrated `bounded_stitcher.py`; they now
exist with focused tests, and `analyze_design.py` machine-evaluates the
revised rule. See the follow-up section of REPORT.md.

Enforceability finding `T_realizable_under_watchdog_clamp` remains open:
`benchmarks/fail_closed_guard/watchdog.py:32` sets
`DEFAULT_WALL_SECONDS = 2400` and clamps at line 904 (the contract at line 118
and `copy_overlay.py` clamp identically). A T = 3,854 s grant is torn down at
2,400 s - 285 s below the measured stitcher alone - unless the wall ceiling is
added to the reviewed grant-bound change surface.

## Owner decisions still required

1. Add the watchdog wall ceiling to the reviewed grant-bound change surface,
   or reject (then no pilot above 2,400 s exists).
2. Approve or reject the pilot-only profile
   `H = 8,063,800,320 B`, `W = 7,257,420,288 B`,
   `A = 27,497,555,559 B`, `T = 3,854 s`. The W margin over the measured host
   peak is 806,380,032 B; an explicit `H = 10 GB` / `W = 9 GB` override is the
   separate larger option.
3. If 1-2 are approved, parent V9ro issues exactly one named
   `PX-ADMIT-...-penguin-H292-memory-pilot` grant with an owner-bound
   exclusive STOP and `sha256(pilot combined contigs) == 088a26ed...` as a
   grant precondition. The exact 544-contig input is no longer retained on
   this host, so it must be restored or re-measured after assembly.
4. PEHaplo license: unchanged from the 2026-12-11 decision packet
   (keep-blocked is the default).

All ten PX assemblers remain NONQUALIFYING. SAVAGE remains P3-deferred.

## Integration 2026-12-13: grant-bound wall/input validation and delegated cgroup

Owner: agent-psBhP3OuyZm9I5JtwF3aMP-letting
Branch: `agent/psBhP3Ouy-pxc-pilot-enforceability-20261213`
Host: marceline-dev

This integrates the docs-tree halves of two delivered PX-C proposals:

- `agent-0hs6SEkSn6EqC4dhVwB7Ry-rejoiced` (artifact
  `0hs6SEkSn6EqC4dhVwB7Ry-rejoiced-pxc-20261213`): `Profile.wall_realizable`,
  the reviewed `WATCHDOG_WALL_MAX_SECONDS = 5400` ceiling, and `PilotGrant`
  with exact-input binding.
- `agent-Q45jJluhu8CeYFwPb653F3-smoking` (commit `8126f13b`): the delegated
  fail-closed `cgroup_scope.py` and the runner's kernel peak/OOM reporting.

The live `benchmarks/fail_closed_guard/` watchdog is deliberately **not**
changed: its ordinary 2,400 s default and any cutover remain owner-gated.
The profile, grant and cgroup code here make the pilot's proposed profile
executable once the owner issues a grant; they do not approve it.

Validation in this integration: `test_bounded_stitcher` 46/46,
`test_cgroup_scope` 12/12, `test_analyze_design` 10/10; a real delegated
cgroup run (success with kernel peak 214,622,208 B) and a 64 MiB negative
control classified `cgroup_oom` with `oom_kill = 1`; `derive` reports the
measured T = 3,854 s as unrealizable at the ordinary 2,400 s ceiling and
realizable at 5,400 s; `run` refuses the unrealizable wall before creating
any output.

## Integration 2026-12-13: revalidation corrections + pilot enforceability

Owner: `agent-C7A0NKTSlX0FGmoHSHewt5-doctrine`
Branch: `pxc/integration-20261213-c7a0`
Base: origin/main `ffdbf7b50c7a1f4dd1349686483bb98d66020392`
Host: marceline-dev

This merges the two durable PX-C branches left for review:

- `pxc/stitcher-revalidation-20261213` (`610495a8`, LCzc): exact
  fractional Stage-0 wall rounding, non-positive address-space samples
  treated as missing, residual analysis and refreshed design checks.
- `agent/psBhP3Ouy-pxc-pilot-enforceability-20261213` (`b821f5e4`, psBhP3):
  the docs-tree wall-ceiling/input-binding grant and the delegated cgroup
  scope, plus their integration record.

The merge is not a re-run of the earlier packets. The merged tree was
validated as one unit:

- `test_bounded_stitcher`: 48 tests, OK;
- `test_analyze_design`: 10 tests, OK;
- `test_cgroup_scope`: 12 tests, OK;
- real frozen-stitcher smoke on the retained PX-H289 7-contig input
  (`49ccb44b...`, reads `low_depth-s000`) under a bounded 1 GiB/300 s
  profile with exact-input binding: `success`, exit 0, 4 stitched contigs
  (the retained arm CSV has 4), peak RSS 77,533,184 B;
- `derive` on the exact-input Stage-0 measurement reports
  `wall_realizable: false` at the ordinary 2,400 s ceiling and `true` at
  5,400 s; `run` refuses an unenforceable wall or an input-identity
  mismatch before creating the output directory.

`SHA256SUMS` was resealed over the tracked packet files only. The two
branch seals had included untracked `__pycache__` entries, which a fresh
clone cannot verify; the tracked-only seal restores the main-branch
convention. Evidence for this integration is in
`evidence/integration-20261213/`.

## Exact admission request to the parent

If the owner approves, parent V9ro should issue exactly one named grant:

```
PX-ADMIT-C7A0NKT-20261213-penguin-H292-memory-pilot
profile: H=8,063,800,320 B  W=7,257,420,288 B  A=27,497,555,559 B  T=3,854 s
         (alternative: H=10,000,000,000 B  W=9,000,000,000 B)
preconditions:
  - watchdog wall ceiling raised to >= 3,854 s (reviewed maximum 5,400 s)
    in the grant-bound change surface; ordinary 2,400 s default unchanged
  - sha256(pilot combined contigs) == 088a26ed... (or restore the exact
    544-contig input; it is no longer retained on this host)
  - owner-bound exclusive STOP, one worker, no retry of the 4 GB OOM canary
```

The exact 544-contig input was also searched for in the read-only
`/workspace-old` backup tree this run: the retirement record
`state/unscored-table-retirements/penguin-synthetic-PX-H292.json` proves the
file was intentionally retired with sha256 `088a26ed...`, and no copy of
that size/hash exists there either. A fresh exact-input Stage 0 requires
restoring it, or binding the grant to the pilot's own assembly output and
re-deriving the profile after assembly.
