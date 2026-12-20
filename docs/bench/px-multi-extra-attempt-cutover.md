# PX multi-extra-attempt (Intent 025) cutover and rollback

Operator-owned procedure for the v2 retry chain. Attempt 3 keeps the v1
authorization. Attempts 4 and 5 use `<id>.attempt-004.json` /
`<id>.attempt-005.json` and matching `.dispatched.json` markers, each binding
the prior consumed authorization, its marker, its terminal receipt and every
preserved attempt. Five grants are the bound; a sixth is unrepresentable.

No step here has been executed. The PX supervisor, control checkout and live
pool are untouched by the source change.

## Prerequisites

- A reviewed and integrated v2 change on `main`, including
  `benchmarks/assembler_bench/px_retry_authorization.py`,
  `px_cohort_scheduler.py`, `px_supervisor.py`, `px_parallel_supervisor.py`,
  `px_cohort_ingest.py`, `px_attempt_retention.py`, `clean_run.py` and
  `benchmarks/test_px_multi_extra_attempt.py`.
- An idle boundary proven by the ordinary operator checks: no active arms or
  claims, no STOP sentinel owned by another operator, and the supervisor not
  dispatching. The issue history reserves live cutovers for the owner or
  operator; the operator note of 2026-12-10 is "No watchdog/supervisor
  cutover while active". Never stop or drain a running arm.
- The exact guard/control roots still present:
  `/workspace/ivanka-guard-pr597-candidate-b777f349-20261128` and
  `/workspace/ivanka-px-control-cutover`.

## Cutover

1. Integrate the reviewed v2 change on `main`.
2. Update `/workspace/ivanka-px-control-cutover` to the reviewed control
   sources, then verify `px_guard_source.verify_control()` passes. The
   control pin, `benchmarks/assembler_bench/px_control_identity.json` and the
   control checkout must move together: `CONTROL_RETRY_SHA256`, the retry
   entry in the manifest, `CONTROL_IDENTITY_SHA256`, and (because the guard
   source self-hash covers the constant) `CONTROL_GUARD_SOURCE_SHA256`.
3. Repoint `PX_CODE` to the integrated commit and restart only the PX
   supervisor, following the existing operator cutover pattern recorded in
   the 2026-12-20 board handoffs.
4. Mint attempt 4 for `minia-physical-PX-R001` from the new source:

```sh
cd /workspace/micall-frozen-seven-20261117/service-runtime/px-source-<NEW>
PYTHONPATH=$PWD/benchmarks:$PWD \
  /workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python -m \
  assembler_bench.px_retry_cli authorize-next \
  --root /workspace/ivanka-exploratory-ten-20261121 \
  --receipt-id minia-physical-PX-R001
```

The equivalent library call is `px_retry_authorization.authorize_next(root,
arm)` with the canonical identity read from the indexed receipt. The command
mints only; it never dispatches or consumes the grant.

5. Read back `authorizations/minia-physical-PX-R001.attempt-004.json`, its
   marker (must be absent until dispatch), the supervisor status row and the
   receipt index. Do not dispatch by hand.

## Rollback

Repoint `PX_CODE` to `46ac15ae` and restore the control checkout at the next
idle boundary. v2 files remain harmless history; v1 verification is unchanged
once the new source is gone.

## Invariants an operator must not break

- No existing authorization, dispatch marker, receipt or index entry is
  renamed, deleted or rewritten.
- A grant is consumed only by the supervisor's exclusive, fsynced dispatch
  marker written before any process is spawned.
- A missing, unreadable, changed or unproven chain link refuses the next
  grant; no attempt or receipt is invented.
- The fifth harness fault ends the arm: P5 records
  `infrastructure_unavailable` and no sixth grant exists.
