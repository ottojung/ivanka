# Watchdog wall ceiling and grant input binding (proposal)

Owner: agent-0hs6SEkSn6EqC4dhVwB7Ry-rejoiced
Issue: lOL3vqAAfepDN53KggHDNO-guest
Host: marceline-dev
Repository: https://github.com/ottojung/ivanka (isolated clone; branch
`agent/0hs6SEk-wall-ceiling-input-binding-20261213`)
Base: origin/main `2cf3394395004966c23d2949136be73679f0c879`
Policy: AGENTS.md `75d6965d...`; Intent 021 `9205af50...`

Status: **reviewable proposal only.** No deployed guard byte, benchmark
resource profile, admission path, registry row or frozen MiCall source was
changed, and no pilot was requested or run. All ten PX arms remain
NONQUALIFYING; SAVAGE remains P3-deferred.

## Why

The exact-input Stage-0 measurement of the frozen stitcher (attempt 3, exit
0) gives `P = 6,451,040,256 B`, `V = 22,914,629,632 B`, `S0 = 2,685.2 s`.
The revised pilot-only rule derives:

| quantity | value |
|---|---|
| H | 8,063,800,320 B |
| W | 7,257,420,288 B |
| A | 27,497,555,559 B |
| T | 3,854 s |

The watchdog clamps every requested wall to `DEFAULT_WALL_SECONDS = 2400`
(`benchmarks/fail_closed_guard/watchdog.py`), and `durable_deadline` clamps
the launcher's own deadline identically. A `T = 3,854 s` grant would therefore
be torn down 1,454 s before its requested wall, 285 s below the measured
stitcher time alone (1,960.8 s on a smaller input). Raising the numeric rule
cannot fix that; the wall ceiling is operator policy.

## Guard change (reviewable code)

- `watchdog.MAX_WALL_SECONDS = 5400`: absolute reviewed maximum, equal to the
  existing Stage-0 wall allowance. A grant above it is refused, never rounded.
- `watchdog.effective_wall_seconds(wall_seconds, wall_ceiling)`: validates both
  as exact positive integers and returns the smaller. `check_once` uses it, so
  the default invocation still enforces 2,400 s.
- `watchdog_cli --wall-ceiling`: operator-owned setting for the s6 watchdog
  invocation. It defaults to 2,400 s; the arm cannot set it.
- `watchdog_contract.durable_deadline(..., wall_ceiling=...)`: the launcher's
  deadline uses the same cap so it never outlives the observer's wall.

The ordinary path is byte-for-byte behaviourally unchanged: `--wall-seconds`
and `--wall-ceiling` both default to 2,400 s, and a caller cannot exceed
`MAX_WALL_SECONDS` by injection.

The reviewed pin/identity cutover (`DEPLOYED_EXPECTED`, `px_guard_identity.json`,
fixture copies) is deliberately **not** part of this proposal. The pin map
describes the currently deployed guard; inventing a new deployed identity
before the guard owner's reviewed cutover would be a false attestation.

## Profile change (reviewable code)

`bounded_stitcher.py` now mirrors the ceiling and binds the grant:

- `WATCHDOG_WALL_MAX_SECONDS = 5400` (must match the guard maximum).
- `PX_H292_COMBINED_CONTIGS_SHA256 = 088a26ed1d46520cbfae7a5433a316154fd04b265e8b200359309a3eb9e62c61`.
- `Profile.wall_realizable(ceiling)`: true only when the full requested wall
  is enforceable.
- `PilotGrant(profile, input_sha256, watchdog_wall_ceiling)`: `validate()`
  refuses an unrealizable wall or malformed input digest; `bind(path)` hashes
  the exact pilot input and refuses a mismatch before anything runs.
- CLI: `derive --watchdog-wall-ceiling` reports the effective wall and
  `wall_realizable`; `run`/`stage0 --watchdog-wall-ceiling` refuse to start
  when the requested wall exceeds the ceiling.

The ordinary ceiling (2,400 s) makes the exact grant unrealizable, which is
the honest current state. A grant is executable only after the owner raises
the watchdog ceiling to at least 3,854 s.

## Validation

Run from this directory (focused suite, no third-party dependencies):

```
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest test_bounded_stitcher
```

Run from the repository root (canonical suite; the new guard test is
`benchmarks/test_watchdog_wall_ceiling.py`):

```
PYTHONPATH=benchmarks python3 -m unittest benchmarks.test_watchdog_wall_ceiling
```

## Owner decisions unchanged

1. Approve or reject the pilot-only profile
   `H=8,063,800,320 / W=7,257,420,288 / A=27,497,555,559 / T=3,854 s`,
   including the watchdog ceiling above 3,854 s (maximum 5,400 s).
   The W margin over measured host peak is 806,380,032 B; the container/host
   inflation projection is 9,873,097,272 B, so the `H <= 10 GB` cap may itself
   need revisiting.
2. Bind `sha256(pilot combined contigs) == 088a26ed...` as a grant
   precondition. The exact 544-contig input is no longer retained; it must be
   restored or re-measured after assembly.
3. If 1-2 are approved, parent V9ro issues exactly one named
   `PX-ADMIT-...-penguin-H292-memory-pilot` grant with an owner-bound exclusive
   STOP. Do not retry the 4 GB OOM canary.
4. PEHaplo license: unchanged; keep-blocked is the default.
