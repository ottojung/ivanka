# Explicit retirement of an interrupted legacy PX claim

The old PX controller can die after writing an active lease but before binding
a CID. An indexed terminal infrastructure failure does not make the active
lease disappear. The watchdog keeps withdrawing readiness on its wall limit,
and no ordinary retry can proceed. This happened to Unicycler PX-R129 on
December 8, 2026. Its failure receipt is already terminal: do not rewrite it,
invent a CID, or claim that the historical container never spawned.

The maintenance command uses the existing exclusive worker boundary and
pool/claim locks, verifies the exact indexed binding-unavailable receipt
written after acquisition, then observes the only legacy claim, no other
active lease, stale unbound heartbeat, dead controller, absent cidfile,
empty pinned container store, no matching processes and empty accounting
groups. It refuses an armed boundary or owner STOP. There is no automatic
admission, watchdog exception or new authorization mechanism.

Inspect first, using the actual current digests and namespace:

```sh
PYTHONPATH=.:benchmarks python -m fail_closed_guard.parallel_interrupted \
  --root /absolute/worker/root --ident LEASE \
  --claim-sha SHA --storage-sha SHA --graphroot /absolute/store \
  --receipt-sha SHA
```

After the ordinary operator has coordinated this maintenance with the PX
owner and reviewed the inspection, repeat the same command with `--apply`.
The archive records the exact claim, old journal event, heartbeat and
terminal receipt digest, and explicitly says historical spawn is unknown.
It appends a reconciled event with the existing lease identity and a distinct
reason, then archives the original claim. It preserves all scientific
receipts and does not touch containers or retry grants. If interrupted
between journal append and claim rename, the same explicit operation can
complete without a second append.

Recheck watchdog readiness and ordinary supervised dispatch, retaining the
current guard identity until already-issued grants are consumed. This
maintenance command does not deploy a new guard or certify launch readiness.
