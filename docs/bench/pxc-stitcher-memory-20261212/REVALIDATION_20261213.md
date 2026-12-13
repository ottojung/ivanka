# Re-validation of the integrated stitcher memory/resource packet

Owner: agent-LCzcOz6RMdLBiLlaaPSIcS-connected
Issue: lOL3vqAAfepDN53KggHDNO-guest (kept OPEN)
Host: marceline-dev
Repository: https://github.com/ottojung/ivanka
Policy base: origin/main `ffdbf7b50c7a1f4dd1349686483bb98d66020392` (fetched this run)
AGENTS.md `75d6965d...`; Intent 021 `9205af50...`
Frozen MiCall pin unchanged in the packet: `8458f9e5...`; stitcher `4ad49cba...`
Date: 2026-12-13

This is an independent re-validation of the packet already integrated on main
under `docs/bench/pxc-stitcher-memory-20261212/` (commits 9eb5bb9, 9214e11,
b20054b). It adds two small corrections and records the residuals that remain
owner decisions. No benchmark arm, container, PX-ADMIT/STOP/claim/lease/token,
registry, receipt or image was touched, and no worker was launched.

## Re-run at this policy base

| check | result |
|---|---|
| packet `sha256sum -c SHA256SUMS` before edits | 41/41 OK |
| `python3 -m unittest test_bounded_stitcher` | 35/35 OK (was 33; two added below) |
| `python3 -m unittest test_analyze_design` | 10/10 OK |
| `analyze_design.py` original rule | 2 hold / 8 fail (unchanged) |
| `analyze_design.py` revised rule | 5 fixed / 0 still failing / 3 classified intrinsic |
| exact-input corrected profile | H 8,063,800,320; W 7,257,420,288; A 27,497,555,559; T 3,854 s |
| effective watchdog wall | 2,400 s |

Fresh logs and machine output are under `evidence/revalidation-20261213/`;
the earlier logs directly under `evidence/` are the 2026-12-12 integration's.
`reconcile_profile.py` re-run on the retained curve reproduces the stored
reconciliation checks exactly; only its recorded `curve_source` path differs
(the stored file names the original artifact path, this run names
`inputs/stitcher-scaling.json`).

## Corrections in this increment

1. **`T` truncated S0 before the 1.1x term.** The code used
   `ceil(1.1*int(S0))`, so it could under-predict the documented
   `ceil(1.1*S0)+900` by one second. A tenth-second sweep found 19,155 of
   50,001 points where the two differed, worst at S0=2454.6 s: old 3,600 s,
   rule 3,601 s. The exact input was unaffected (3,854 s either way).
   `bounded_stitcher._ceil_1_1_seconds` now evaluates 1.1x exactly at
   millisecond precision, and `analyze_design.py` checks the same expression.
2. **A zero address-space sample was treated as a measurement.**
   `derive_or_fallback(peak_vsz=0)` returned a profile with A=12 GiB instead
   of `DEFAULT_PROFILE`, and `derive_profile` silently accepted it. A completed
   real run cannot have VSZ=0, so this was a malformed-input path. Zero or
   negative VSZ is now rejected by `derive_profile` and falls back in
   `derive_or_fallback`.

## Residuals that remain (owner/parent decisions)

`analyze_residuals.py` re-derives these; `residuals.json` has the numbers.

1. **Fallback A is not conservative.** `DEFAULT_PROFILE.address_space` is
   16 GiB = 17,179,869,184 B, which is 0.7497x the exact input's measured host
   VSZ 22,914,629,632 B (shortfall 5,734,760,448 B). H and W do cover the host
   peak (1.240x and 1.116x). Consequence: if Stage 0 is incomplete,
   `derive_or_fallback` returns a profile whose RLIMIT_AS would abort the
   predeclared exact-input pilot. The fallback must not be read as permission
   to launch on that input.
2. **Watchdog wall clamp.** At this policy base
   `benchmarks/fail_closed_guard/watchdog.py:32` sets
   `DEFAULT_WALL_SECONDS = 2400`, and line 901 clamps every requested wall;
   `watchdog_contract.py:120` and `copy_overlay.py:440` clamp identically. The
   requested T=3,854 s is 286 s above the measured stitcher (2,686 s ceil) and
   1,186 s above stitcher + 900 s reserve. The clamp must be added to the
   reviewed grant-bound change surface, or no pilot above 2,400 s exists. The
   packet cites lines 904 and 118; they are now 901 and 120.
3. **Container inflation is an assumption, not a measurement.** Applying the
   failed arm's 1.53x cgroup/host ratio to the exact host peak implies
   9.873 GB, above both H and W. The only same-run ratio is
   4,000,051,200 / 3,971,538,944 = 1.007x, but that cgroup peak is censored at
   the 4 GB cap. The pilot measures the container need; H/W cannot be proven
   from the host.
4. **Downstream memory is unmeasured.** H is derived only from the stitcher
   Stage-0 peak; the 900 s reserve covers time, not memory for the rest of the
   pilot container. If downstream MiCall is the memory peak, H is wrong.
5. **Exact input still not retained.** The recorded path now holds only
   `terminal_evidence.json`, `timing.json` and `assembly_xbme3svb/assembler.log`;
   an exact-size (1,596,580 B) search over `/workspace` found no copy. The
   input-identity grant precondition cannot be satisfied until the input is
   restored or re-measured after assembly.

## Exact open questions for the parent and operator

1. Is the predeclared pilot still wanted, or should it wait until the exact
   544-contig input is restored or re-measured?
2. Approve the watchdog wall ceiling in the grant-bound change surface, or
   reject it (then no pilot above 2,400 s)?
3. Approve H=8,063,800,320 / W=7,257,420,288 / A=27,497,555,559 / T=3,854 s,
   or the larger H=10 GB / W=9 GB alternative?
4. For an incomplete Stage 0: refuse the pilot, or keep the 16 GiB A fallback
   (documented here as not conservative for this input)?
5. PEHaplo license decision is unchanged from the 2026-12-11 saddle packet.

All ten PX assemblers remain NONQUALIFYING; SAVAGE remains P3-deferred.
