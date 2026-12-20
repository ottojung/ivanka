# PX retry-preservation backport (2026-12-20)

## Why

The live PX supervisor (`/workspace/micall-frozen-seven-20261117/service-runtime/
px-source-33007a63-retention`, commit `33007a63`) defers every retryable
infrastructure arm with

```
retry preservation needs exact arm proof or idle boundary
```

There is no idle boundary in the continuously busy shared pool, so those arms
never drain. A read-only replay of the real
`px_parallel_supervisor.prepare_parallel_retry` against the live root showed
22 pending arms and three distinct permanent refusals:

1. `_bound_report` cannot bind the closed attempt (missing/ambiguous launcher
   report, unverified pilot cleanup, or a watchdog reason the retry path does
   not accept), and the legacy interrupted-retirement proof covers only
   `binding_unavailable` (14 arms).
2. The attempt is already archived while a later receipt-less dispatch left
   bytes in the canonical output, so `_preserve_attempt` raises
   `attempt output already preserved` (5 arms).
3. An authorized extra attempt (`attempt == MAX_INFRA_ATTEMPTS` with an
   unconsumed one-shot authorization) is forced through the exclusive
   maintenance path and returns `deferred` in parallel mode (3 arms).

## What

This branch is based on the deployed retention lineage `33007a63` and
backports the already-reviewed retry-preservation content of main:

- `5ec5561` fresh exact-CID absence probe for retry preservation
- `f4dbc3e` interrupted preservation marker recovery
- `b3b8837`, `02ce970` terminal-seal launcher-CID proof
- `2a29c9c` watchdog retry reasons and stale markers
- `2a94432`, `cc02c10` quarantine of a later unrecorded attempt
- `0792447`, `7c05c5b` exact arm-store mount/absence proof
- `faa083b` preservation proof from the attempt archive
- `d026bb5`, `8ae62b1` authorized extra attempt in parallel and serial
  quarantine

It is a content backport, not a cherry-pick of the main history, and keeps
this lineage's own `maintenance_requested` (no `boundary_present` guard API)
and dispatch scheduling. `benchmarks/fail_closed_guard/` is byte-identical to
the live watchdog source `a391f63`, so spawn-capability identity is unchanged.

## Validation

- Four focused main test modules (39 tests) fail 22/39 on `33007a63` and pass
  39/39 here.
- Every `benchmarks/test_px_*.py` module: red baseline has 27 bad results;
  this branch has only the 5 pre-existing `benchmarks.podman_full_micall`
  import errors of the lineage, all also present in the baseline.
- Read-only live-root replay with every mutation stubbed: `prepare_parallel_retry`
  refuses 19/22 and no-ops the other three (which then defer in `_run_arm`) on
  `33007a63`; all 22 are preserved (marker create, archive move, or quarantine)
  on this branch.

## Deployment (PX owner, at an arm-free boundary)

1. Create a new checkout of this branch at
   `/workspace/micall-frozen-seven-20261117/service-runtime/px-source-<sha>`.
   Verify its HEAD equals the reviewed commit and the tree is clean.
2. Confirm no PX containers, claims or active PX leases, and that the watchdog
   is unchanged (`a391f63`). Save byte copies of both run files.
3. Update `PX_CODE` and the exact `git rev-parse` pin in both
   `/run/s6/legacy-services/px-cohort-supervisor/run` and
   `/etc/services.d/px-cohort-supervisor/run`.
4. Restart the `px-cohort-supervisor` s6 service and confirm the supervisor
   starts from the new pin and dispatches a preserved retry.
5. Rollback is restoring the two run-file copies and restarting the service.

Do not take this window while P1 or PX arms are active; do not change the
watchdog, registry, receipts or frozen MiCall as part of this deployment.
