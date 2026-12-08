# Released-claim retirement for never-bound parallel leases

**Source-only change. No live claim, lease, STOP, service, registry or
container is changed by this document or its code, and no deployment is
claimed.**

## Observed failure

PX admission on the shared worker root was stalled by one legacy parallel
claim whose lease had already been released:

- claim `dc68bc82329f6ef4669e9e1125bf693500c63592a5dbfffa42476ef308b217d4.json`
  (request `px:idba-ud-synthetic-PX-H289`, lease
  `idba-ud-1796595043641028443`);
- the lease was acquired as a pilot with a cidfile and **never bound to a
  CID**; it was released by its owner with a recorded proof
  (`cidfile_exists`, `ps_lease_match` and `podman_graphroot_match` all false,
  `cid`/`pid` null, reason `provably_unbound_stale_pilot_lease`);
- the recorded controller PID and its kernel fingerprint are absent, the
  cidfile is absent and the pinned container inventory is empty;
- `resource_pool.active_claims` raises `GuardExceeded("binding_unavailable")`
  for that claim, so every parallel arm fails before dispatch and the
  supervisor restarts.

The exact bound-CID recovery cannot act here: it requires an active event
with a CID and refuses `parallel_recovery_unbound_cid`. The draft
prospective-spawn protocol explicitly leaves this legacy refusal unchanged.
Retiring the claim is a live state mutation and was not authorized by the
issue or the board.

## What this change adds

`fail_closed_guard.parallel_retirement.retire_released` archives one claim
only after all of the following hold, under the shared worker barrier and the
serialized pool lock:

1. The claim's exact digest and unique lease/owner identity are unchanged.
2. Every active journal event for the lease is a pilot event with no CID, so
   the lease was never bound.
3. The latest event is an owner-authorized `released` event with a recorded
   proof that the cidfile, process match and pinned graphroot match were all
   absent, with null CID and PID.
4. No live lease remains for that lease identity or owner, and no
   `STOP.<token>` names that owner.
5. Every recorded cidfile is absent, the original controller identity is
   kernel-absent (proved twice, including a well-formed reused PID record), the heartbeat is stale and matches the claim
   identity, no process names the claim identity, and the pinned graphroot
   inventory is empty.
6. The storage namespace and every digest are re-proved after the first
   absence proof.

The transaction writes a durable `retirement.json` containing the claim, the
complete lease history, the release proof, heartbeat digest and all observed
absences, then renames the claim bytes into
`state/parallel-claim-retirement/<claim-sha>-<nonce>/`. It appends no lease
event and touches no container or STOP. Any drift refuses and leaves the claim
in place.

`parallel_recovery_sweep` offers a claim to this transaction only when exact
recovery refuses with `parallel_recovery_unbound_cid`. A live peer or an
ambiguous claim is never disturbed.

## Honest limit

Historical absence of a CID cannot prove that no container was ever spawned.
The archive records that residual risk explicitly. Retirement is based on the
owner's recorded release proof, the kernel-absent controller identity and the
current empty pinned inventory; it does not manufacture historical spawn
proof. Keeping the claim instead leaves PX fully stalled.

## Validation

- New focused tests cover the exact released-never-bound case, live and
  reused controller identity, missing or incomplete release proof, a bound
  lease, an active lease, a present cidfile, heartbeat mismatch and freshness,
  a present container, a process reference, namespace mismatch, claim drift,
  global STOP, an owner STOP, peer preservation, the sweep handoff and the
  process-reference scan.
- A rehearsal on a scratch copy of the live journal, budget, claim and
  heartbeat (real pinned namespace and inventory, no live mutation) archived
  the claim with `release.state=released`, one active event with `cid=None`,
  empty inventory, no process references and an unchanged lease journal.
- The canonical Python suite passes on the branch.

## Related

`parallel_recovery.recover` now archives the arm's own `STOP.<token>` in the
same exact transaction after proving the controller and init dead and the
bound CID absent. That closes the future leak; it does not retire the already
orphaned sentinels.
