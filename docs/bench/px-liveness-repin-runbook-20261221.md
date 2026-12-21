# PX supervisor and recovery-monitor repin: operator runbook

Status: prepared 2026-12-21, **not executed**. No live service, lease, STOP,
receipt, registry, MiCall or pool file was changed while writing this. The
live supervisor pin stays at `46ac15ae` until a real maintenance boundary.

This runbook repins exactly two services:

| Service | Run script | Live code root | Live pin |
| --- | --- | --- | --- |
| PX supervisor | `/run/service/px-cohort-supervisor/run` (persistent `/etc/services.d/px-cohort-supervisor/run`) | `/workspace/micall-frozen-seven-20261117/service-runtime/px-source-46ac15ae` | `46ac15aeb25969638f8382c530676de76f5b9beb` |
| Orphan recovery monitor | `/run/service/ivanka-px-orphan-recovery-monitor/run` (persistent `/etc/services.d/ivanka-px-orphan-recovery-monitor/run`) | `/workspace/ivanka-liveness-repair-20261205T1903Z/recovery-source` | `f8ccc735df82c9a0780065a31e8acb666d97d142` |

The running watchdog is coupled to the supervisor and is listed separately:

| Service | Run script | Live code root | Live pin |
| --- | --- | --- | --- |
| Watchdog | `/run/service/ivanka-watchdog/run` (persistent `/etc/services.d/ivanka-watchdog/run`) | `/workspace/micall-frozen-seven-20261117/service-runtime/px-source-a391f63` | `a391f63872c10e254d8ef678d9ffbebf3186e0f6` |

`/run/service/<name>` are symlinks into `/run/s6/legacy-services/<name>` on
tmpfs; `/etc/services.d` is the persistent disk image. Any repin must update
the persistent file and the runtime copy to identical bytes, then restart.

## Finding: a supervisor-only repin to main is refused

The running watchdog published
`/workspace/ivanka-exploratory-ten-20261121/.parallel-spawn-watchdog.json`
with these capability source digests:

```
watchdog.py                 1b505de9544349a05f95ac442c1e2689a2d7a3571a6cf09dacb93aaf9a2c6c3f
watchdog_cli.py             41e203ea7391b6e6800e5306a51ebd3ee84bdb53d60ce47d60cd684d1064f2b7
parallel_p1_reservation.py  9c4a3decb552953e55d136e6c6b05940f9f4e5e9e923f9171f6bd2252a226e29
parallel_spawn_permit.py    57305d7061a94464be8ca7bb1f8bc4c5d5713510a6234711cda7063cacc66874
```

Both live roots (`px-source-a391f63` and `px-source-46ac15ae`) hash exactly to
those four values. Current main does not:

```
be7adba7 / 0b7dad9
watchdog.py                 24c3f6fddba3ca218df6b302d1a24f41868db176c44bc5cc37468dbe5588090a
watchdog_cli.py             41e203ea7391b6e6800e5306a51ebd3ee84bdb53d60ce47d60cd684d1064f2b7
parallel_p1_reservation.py  bcb34a0ad232be0a7b439f891bfa37508be18909036159b6383f41681716bcec
parallel_spawn_permit.py    5a0b23cbb5911db277bf6a186aa6492c2ab0f6cfeb2d9b510f5fe2b47314b743
```

`resource_pool.claim` calls
`parallel_spawn_permit.require_live_capability` before writing a claim, so a
supervisor repinned alone would start, then refuse every arm with
`parallel_spawn_authority_unavailable`. That is a failed cutover, not a
degraded one. Recovery transactions also compare capability when they run
from the monitor. The control checkout is a separate dependency of grant
minting: `px_retry_authorization._live_guard_fields` calls
`px_guard_source.verify()`, which currently fails with
`control checkout git identity missing` because
`/workspace/ivanka-px-control-cutover` contains no checkout.

## Lawful cutover shapes

Use exactly one; never mix a main pin with an old watchdog.

**A. Coordinated full repin (required when the reviewed pin is main).**
Repin watchdog, supervisor and recovery monitor to the same reviewed commit.
Restart the watchdog first so it advertises the new capability, then the
supervisor, then the monitor. A `be7adba7`-based pin is coherent this way.

**B. Minimal backport pin (required when only the liveness fixes are
reviewed).** Build and review an exact branch on the live lineage
(`46ac15ae` for supervisor/monitor, `a391f63` for watchdog if touched) whose
four capability-bound modules stay byte-identical to the running watchdog.
Then repin only the supervisor and monitor and leave the watchdog untouched.
Such a branch must already exist and be reviewed; this runbook does not
create or bless one.

A supervisor-only pin to main is shape A with a missing step and must be
refused.

## Preconditions (all required)

1. Explicit maintenance boundary from the owner for this window. The live
   pool has active work; never drain or stop a running arm.
2. Exact reviewed commit recorded in the issue. Write it as `NEW_SHA` below;
   never use a branch name as the pin.
3. No active lease, no parallel claim, no arm container, no root `STOP`, no
   `P1_BOUNDARY_CLAIM`, and the global worker lock free.
4. Old checkouts preserved untouched for rollback. New checkouts are new
   directories; never rewrite an old pin directory.
5. The identity-less STOP decision: the five unattributable sentinels
   (`STOP.586a68919d…`, `STOP.5c3441e1…`, `STOP.5eacb7f8…`, `STOP.7d59b40c…`,
   `STOP.da88eca7…`) match no lease and no owner in the full 2026-11-24..now
   journal. They are operator evidence and are **not** deleted by this
   runbook. If the operator wants a strict zero-STOP attestation, that is a
   separate explicit authorization; otherwise accept that the idle-required
   attestation reports `foreign_stop` and use the manual boundary checks
   below.
6. For any attempt-3 grant mint (for example R040), restore
   `/workspace/ivanka-px-control-cutover` to the reviewed control identity
   first and confirm `px_guard_source.verify()` passes from `NEW_SHA`.

## Preflight (read-only; run and preserve output)

```sh
ROOT=/workspace/ivanka-exploratory-ten-20261121
SUP=/run/service/px-cohort-supervisor
MON=/run/service/ivanka-px-orphan-recovery-monitor
WD=/run/service/ivanka-watchdog
SUP_CODE=/workspace/micall-frozen-seven-20261117/service-runtime/px-source-46ac15ae
WD_CODE=/workspace/micall-frozen-seven-20261117/service-runtime/px-source-a391f63
MON_CODE=/workspace/ivanka-liveness-repair-20261205T1903Z/recovery-source

s6-svstat -o up,wantedup,pid,pgid "$SUP" "$MON" "$WD"
for d in "$SUP_CODE" "$WD_CODE" "$MON_CODE"; do
  printf '%s ' "$d"; git -C "$d" rev-parse HEAD; git -C "$d" status --porcelain
done
sha256sum /etc/services.d/{px-cohort-supervisor,ivanka-px-orphan-recovery-monitor,ivanka-watchdog}/run \
          /run/s6/legacy-services/{px-cohort-supervisor,ivanka-px-orphan-recovery-monitor,ivanka-watchdog}/run
ls -A "$ROOT/state/parallel-claims"
test ! -e "$ROOT/STOP" && test ! -L "$ROOT/STOP" && echo 'root STOP absent'
test ! -e "$ROOT/P1_BOUNDARY_CLAIM" && echo 'boundary claim absent'
podman --root /workspace/ivanka-exploratory-podman-20261121/store \
       --runroot /workspace/ivanka-exploratory-podman-20261121/run ps -a
flock -n "$ROOT/.global-worker.lock" true && echo 'global lock free'
PYTHONPATH="$SUP_CODE/benchmarks:$SUP_CODE" \
  /workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python - <<'PY'
from fail_closed_guard import lease
from pathlib import Path
latest = lease.latest(lease.events(Path('/workspace/ivanka-exploratory-ten-20261121')))
print('active leases', [k for k, v in latest.items()
                        if v.get('state') not in lease.CLOSED])
PY
```

Any non-empty claim list, active lease, container, root STOP, boundary claim
or busy global lock stops the cutover. Do not "wait inside" the window with
the services down.

## Cutover (shape A; shape B skips every watchdog step)

Set exact values first:

```sh
NEW_SHA=<reviewed 40-hex commit>
SHORT=${NEW_SHA:0:8}
NEW_CODE=/workspace/micall-frozen-seven-20261117/service-runtime/px-source-$SHORT
TS=$(date -u +%Y%m%dT%H%M%SZ)
```

1. Materialise the new immutable source roots from the real remote. Keep
   `.git`; verify HEAD and a clean tree:

```sh
git -C "$NEW_CODE" rev-parse HEAD          # must print $NEW_SHA
git -C "$NEW_CODE" status --porcelain       # must be empty
```

2. Before touching live state, run the focused suites from the new root:

```sh
cd "$NEW_CODE"
PYTHONPATH=$PWD/benchmarks:$PWD /workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python \
  -m unittest benchmarks.test_px_parallel_supervisor \
               benchmarks.test_parallel_recovery_monitor \
               benchmarks.test_parallel_recovery_sweep \
               benchmarks.test_parallel_stale_stop
```

3. Re-confirm the boundary from the preflight block, then stop the three
   services in this order and wait for each:

```sh
s6-svc -wD -T 30000 -d "$SUP"
s6-svc -wD -T 30000 -d "$MON"
s6-svc -wD -T 30000 -d "$WD"
```

4. Back up the persistent and runtime scripts, then edit the persistent copy
   of each. The exact lines to change:

   - watchdog: `WATCHDOG_CODE=` -> `$NEW_CODE`; the `rev-parse HEAD` test ->
     `$NEW_SHA`.
   - supervisor: `PX_CODE=` -> `$NEW_CODE`; the `rev-parse HEAD` test ->
     `$NEW_SHA`.
   - monitor: `C="$N/recovery-source"` -> `$NEW_CODE` (the same reviewed
     root is enough); the `rev-parse HEAD` test -> `$NEW_SHA`.

```sh
for s in px-cohort-supervisor ivanka-px-orphan-recovery-monitor ivanka-watchdog; do
  cp -p "/etc/services.d/$s/run" "/etc/services.d/$s/run.before-repin-$TS"
  cp -p "/run/s6/legacy-services/$s/run" "/run/s6/legacy-services/$s/run.before-repin-$TS"
done
```

5. Copy persistent to runtime byte-for-byte and verify:

```sh
for s in px-cohort-supervisor ivanka-px-orphan-recovery-monitor ivanka-watchdog; do
  install -m 0755 "/etc/services.d/$s/run" "/run/s6/legacy-services/$s/run"
  cmp "/etc/services.d/$s/run" "/run/s6/legacy-services/$s/run"
done
```

6. Start the watchdog and prove it advertises the new capability **before**
   starting the supervisor:

```sh
s6-svc -wU -T 60000 -u "$WD"
s6-svstat -o pid,up "$WD"
# Wait until the running watchdog has republished the capability record.
for i in $(seq 1 60); do
  WPID=$(s6-svstat -o pid "$WD")
  CPID=$(python3 -c "import json;print(json.load(open('$ROOT/.parallel-spawn-watchdog.json'))['controller']['pid'])")
  [ "$WPID" = "$CPID" ] && break
  sleep 1
done
PYTHONPATH="$NEW_CODE/benchmarks:$NEW_CODE" \
  /workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python - <<PY
import hashlib, json
from pathlib import Path
cap = json.loads(Path('$ROOT/.parallel-spawn-watchdog.json').read_text())
code = Path('$NEW_CODE')
for name, expected in sorted(cap['sources'].items()):
    actual = hashlib.sha256((code/'benchmarks/fail_closed_guard'/name).read_bytes()).hexdigest()
    print(name, 'OK' if actual == expected else 'MISMATCH ' + actual)
print('controller', cap['controller'])
PY
```

Every line must print `OK`, and `controller.pid` must be the new watchdog
process. A mismatch means the shape is wrong: stop and roll back.

7. Start the supervisor and confirm it does not loop on watchdog readiness:

```sh
s6-svc -wU -T 60000 -u "$SUP"
s6-svstat -o pid,up "$SUP"
PID=$(s6-svstat -o pid "$SUP")
tr '\0' '\n' < "/proc/$PID/environ" | grep -E '^(PX_CODE|PX_ROOT|PX_REGISTRY)='
git -C "$NEW_CODE" rev-parse HEAD
tail -n 40 /workspace/micall-frozen-seven-20261117/comparator-services/px-supervisor-recovery.log
```

8. Start the monitor and confirm its exact argv:

```sh
s6-svc -wU -T 60000 -u "$MON"
s6-svstat -o pid,up "$MON"
PID=$(s6-svstat -o pid "$MON")
tr '\0' '\n' < "/proc/$PID/environ" | grep -E '^(PYTHONPATH|PYTHONDONTWRITEBYTECODE)='
tr '\0' ' ' < "/proc/$PID/cmdline"; echo
```

9. Post-cutover evidence: all three `up`, `PX_CODE`/`WATCHDOG_CODE` point at
   `$NEW_CODE`, capability `OK` on every module, no new STOP or lease event,
   and the first supervisor status cycle is not `deferred` for
   `watchdog_unavailable`/`parallel_spawn_authority_unavailable`.

## Rollback

Rollback is always safe because the old checkouts were never modified.

```sh
s6-svc -wD -T 30000 -d "$SUP"
s6-svc -wD -T 30000 -d "$MON"
s6-svc -wD -T 30000 -d "$WD"
for s in px-cohort-supervisor ivanka-px-orphan-recovery-monitor ivanka-watchdog; do
  install -m 0755 "/etc/services.d/$s/run.before-repin-$TS" "/etc/services.d/$s/run"
  install -m 0755 "/run/s6/legacy-services/$s/run.before-repin-$TS" "/run/s6/legacy-services/$s/run"
done
s6-svc -wU -T 60000 -u "$WD"
s6-svc -wU -T 60000 -u "$SUP"
s6-svc -wU -T 60000 -u "$MON"
```

Then verify the three live roots are back at `a391f638`, `46ac15ae` and
`f8ccc735`, the capability file names the old watchdog again, and the
supervisor log shows ordinary readiness rather than an authority refusal.
Do not delete the failed new checkout or its logs: they are the cutover
evidence.

## What this runbook deliberately does not do

- It does not retire the five identity-less STOP sentinels.
- It does not mint any retry grant or touch any receipt.
- It does not run an arm or a benchmark.
- It does not repin MiCall, the registry or the seven frozen images.
