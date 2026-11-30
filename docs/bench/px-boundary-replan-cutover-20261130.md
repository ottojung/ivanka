# PX boundary replan: safe cutover note (2026-11-30)

This is a deployment preparation note, not a live change. No deployed file,
receipt, checkpoint, handoff or registry was edited by the agent.

## What the patch changes

`benchmarks/assembler_bench/px_supervisor.py`:

- `balanced_pending` selects by normalized aggregate completion across both
  cohorts first, then per-cohort completion fraction, then the existing
  priority tie-break. A 65/662 Unicycler or a zero-terminal SAVAGE/remap can no
  longer be overtaken by a 140/662 peer with a smaller single-cohort fraction.
- `eligibility_fingerprint` hashes only the small eligibility inputs (registry,
  handoff JSON files, opt-in remap registry). It is checked after each arm.
- On an eligibility change the supervisor **returns `status: "replan"` before
  dispatching another arm**. There is no in-memory queue surgery and no
  checkpoint rewrite: the service restarts, rebuilds the plan from the current
  registry/handoffs and resumes from verified receipts. Revoked or re-pinned
  tools therefore cannot continue old queued arms.
- Only tools with a currently certified handoff are dispatched. A partially
  written or tampered handoff skips just that tool; unrelated runnable tools
  keep going. A stale checkpoint from another plan is treated as a hint and
  ignored, because receipts are the resume authority.
- `px_execution --check-ready` (used by the s6 service before `start()`) now
  accepts any independently runnable tool, including an enabled/authorized
  remap arm, instead of requiring every certified handoff. This matches the
  supervisor's per-tool filtering after every restart. The supervisor also
  permits a remap-only start when no ordinary handoff is certified, and remap
  readiness honors an explicit grant for any named alias (e.g. R002-only).
  An empty ordinary roster no longer aborts plan construction, and a transient
  read/rename race on eligibility inputs yields a stable digest that becomes a
  clean replan once readable, never a crash.
- Bounded remap deferral/backfill and physical-first plan identity are
  preserved.

Tests: supervisor and cohort scheduler 48 passed; retry authorization, disk
admission, remap scheduling and guard source 52 passed. Coverage includes a
persisted checkpoint across a revoked-tool registry transition, a changed image
pin skipping only that tool, and a late handoff returning `replan` after one
arm.

## Observed deployed state (read-only)

- Live code root `/workspace/ivanka-operator-px-cross-cohort-live-20261129T2130Z`
  is at `06213e94` with uncommitted operator work (`launch.py` signal handling
  removed, `test_px_controller_interruption.py` deleted). Do not overwrite.
- `service.run` still pins `877a01d2` and requires a clean tree; it would refuse
  the current dirty checkout. Captain must align the pin and the checkout.
- `/workspace/ivanka-exploratory-ten-20261121`: `STOP` is armed with owner
  `agent-UNZbwJhfujc2BbDNDtWgYq-practices`; watchdog lease is live; 1258 receipts
  are present (the receipt index has advanced past the 1206-terminal snapshot).
  `state/checkpoint.json` holds one completed arm under plan digest
  `122cf99a01dbe143707fa351e27c80e998552a7ae3c585695a56bc04ca6d9128`.
- `/workspace/ivanka-px-control-cutover` is at `dd59cebd` with an older identity
  manifest (`da1eec1b`, `71529dd5`, `8300d37b`) than current main.
- `state/checkpoint-soapdenovo2-migration-plan-20261124.json` remains
  `not_applied`; its gate requires a coordinated between-arm STOP under the
  exclusive worker lock, never while the supervisor is armed. Preserve both
  existing checkpoints and all receipts; write a union file, never edit in place.

## Guard pin delta required at cutover

Current main pins match all reviewed guard sources except `px_supervisor.py`.
With this patch staged, regenerate the control identity manifest and constant:

- `benchmarks/assembler_bench/px_cohort_scheduler.py`:
  `cd151fc985e7387123d8d74839ad3ca9fe86fb9a89e57c1a10346fd88979bb82`
- `benchmarks/assembler_bench/px_supervisor.py`:
  `984a2cdd674c8b629d2e131da614cbce0142e9e63836c3c4ef3d22c2fcc7d0e4`
- `benchmarks/assembler_bench/px_execution.py`:
  `6f6620162ee1322d521cc1c6da1d777773da070e63e11683cc74c8f994ca45e4`
- resulting `px_control_identity.json` SHA-256:
  `b642cd57067f11baf3c8703cbdaa21f3feedc3217682614317311711c3564182`
- `CONTROL_IDENTITY_SHA256` in `px_guard_source.py` must be set to that value.
- `CONTROL_GUARD_SOURCE_SHA256` is unchanged
  (`340eefe8a457d78d664eb9d2a9cdef94dc4595945a41360b65660984311cc86c`).

These were deliberately **not** committed here: `test_px_guard_source.py`
verifies against the deployed control checkout, so updating pins before the
checkout is staged breaks verification. Apply them only in the staged cutover
checkout, then run `verify_control` and `verify-otto-commit`.

## Cutover sequence (captain-owned; coordinate with Aqwmg and eBjGy)

1. Confirm STOP and exclusive worker lock; no arm in flight; record receipt
   index count and checkpoint digest. Do not retire STOP early.
2. Create a fresh checkout of current main plus the tested branch head. Never
   transplant onto the dirty live tree or duplicate a build.
3. In that staged checkout, apply the pin delta above; verify control bytes and
   the signed commit. Confirm watchdog readiness with no capacity query.
4. Preserve checkpoints and receipts. Apply the staged registry/checkpoint
   migration only inside the exclusive-lock window, as a new union checkpoint.
5. Update `service.run` HEAD pin to the verified head, deploy, arm the SAVAGE
   handoff and the bounded coordinator remap grant, then wait for the first real
   terminal receipt readback before declaring success.
6. Rollback: restore the prior service pin and control pins; leave all
   checkpoints and receipts unchanged.
