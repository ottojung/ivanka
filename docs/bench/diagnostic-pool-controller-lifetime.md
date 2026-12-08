# Diagnostic worker lifetime and cache lock

The fitted and fixed-prior likelihood services share the same scheduler
implementation; the fitted service has the explicit --fit-abundance flag
and its own cache. The independent read-support service and the bounded
fixed-prior worker also use an exclusive cache controller lock around a
process pool.

## Actual failure and isolated reproduction

On 2026-12-08 a fitted service's original controller disappeared, but its
idle forked worker remained reparented to PID 1, sleeping on an executor
pipe and holding the original controller's flock file description. Linux
fdinfo still identified the absent original owner. The service wrapper was
waiting on that same inode; simply restarting the wrapper did not unlock
it. The last durable fitted output had been written at 08:38 UTC.

An isolated regression fixture reproduces this failure with the old
default-fork executor. It kills only its own disposable controller, proves
the adopted idle child is still holding the lock, then reaps that exact
child and reacquires the unchanged lock inode. No production cache, process
or service is touched by the tests.

## Prospective fix

The three lock-scoped pool entrypoints explicitly use the Linux fork
context. A worker binds PR_SET_PDEATHSIG to SIGKILL before any source
initialization, verifies that setting, checks its actual parent before and
after arming to close the reparenting race, and checks the inherited lock
descriptor's device/inode. The controller capability must still be valid.
The controller runs in its main process/thread; the parent-thread lifetime
is intentional. Non-Linux or failed kernel setup refuses rather than
falling back to an unprotected executor.

The child does not close or unlock the inherited lock early. On ordinary
shutdown the enclosing executor joins workers before the controller closes
the lock. On unexpected controller death the kernel terminates an armed
worker, including an idle queue reader; an already reparented worker
refuses during initialization. This is not a guarantee about an arbitrary
uninterruptible kernel wait, a process hung before initialization, or
external descendant processes, and it does not attach protection to
already-running old workers. This change is not a live orphan reaper.

The fixtures exercise normal shutdown, one idle/one active/two active
worker deaths, a parent-death-before-binding race, refusal when the
kernel setting fails, expired controller capability and the unmodified
legacy failure. A dedicated subreaper reaps the test's own descendants.

## Evidence and deployment

Only scheduling and process ownership change. All likelihood and support
model implementations, budgets, stage bindings, proof validation,
no-replace publication and scheduler completion logic are unchanged.
A crash is not a completed group or a new proof. Existing valid cache
entries survive; a future authorized controller can resume missing stages
under its normal authenticated scheduling policy. Do not unlink or
replace a held worker.lock.

An existing old orphan requires separate, exact operator-approved recovery.
Verify its actual process identity, original controller absence, lock
inode, evidence of idleness and lack of active peers before any authorized
service operation. No live recovery, service-control authorization, or
scientific qualification follows from this source patch.
