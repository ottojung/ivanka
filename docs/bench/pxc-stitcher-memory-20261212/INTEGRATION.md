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
| `A_headroom_claim` | documentation | fixed in the revised prose: "at least 1.2x or the 16 GiB conservative default" |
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

## Continuation 2026-12-14: check-harness correctness

Owner: `agent-Ykr4otf7ZYBKXHbyLQlu4u-congress`
Policy base: origin/main `47341aae6dace33465204d4cba9360c6493b0af9`

The tl8bPg continuation bundle
(`/workspace/tl8bPgFBfqaA1XObGEoMui-annual-pxc-20261214/artifact`,
SHA256SUMS 47/47) is the source of the exact-millisecond wall helper and
the opt-in `--require-realizable-wall` refusal adopted here. Independent
re-runs found and fixed six check-harness defects; no measurement was
reinterpreted:

- the T check truncated `S0` instead of using the implementation's exact
  milliseconds (a correct 3601 s profile was reported FAIL at S0 = 2454.6);
- the revised A check re-used the original rule's A instead of the corrected A;
- peak-monotonicity checks were hard-coded `False` instead of computed;
- the 2x container-need check passed only because 1.999974 rounded to 2.0 -
  the exact comparison is now separate and honestly fails;
- the full-curve host peak was a literal and `ceil(S0)` was truncated
  (required wall 3586 s, deficits 1186 s / 286 s);
- `check_exact_input` hard-coded two data-dependent results and could not
  recognise a restored input; it now computes them and accepts an optional
  `--exact-input PATH`.

Re-run results: `test_bounded_stitcher` 45/45, `test_analyze_design` 13/13,
`test_make_dispositions` 5/5, design checks 43 = 36/7, exact-input checks
16 = 8/8, dispositions 59 = 44 PASS / 15 WAIVED / 0 UNEXPLAINED,
`reconcile_profile` v2 = 5 hold / 6 fail. A fresh bounded 5-contig smoke under
the exact corrected profile succeeded with the sealed output hash
`5687bc2c...`; the guard negative tripped at 26,566,656 B; the 3,854 s wall
was refused before output. The shared pool was active, so these runs used
`--no-idle-gate` at low priority and took no exclusive lock or STOP.

No benchmark resource profile, guard ceiling, admission path, registry row,
receipt, lease, image or frozen MiCall source changed. SAVAGE remains
P3-deferred; all ten PX arms remain NONQUALIFYING. The owner decisions listed
above are unchanged.
