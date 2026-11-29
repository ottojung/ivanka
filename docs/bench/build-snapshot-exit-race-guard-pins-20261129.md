# Build-only snapshot exit-race guard pins (source proposal, 2026-11-29)

Scope: reviewed-source proposal only. No live guard deployment, no worker slot,
no STOP/lease/s6/supervisor/watchdog/registry/frozen change.

Two genuine guarded SAVAGE builds failed `measurement_unavailable`: first
during Python 2.7.18 `configure`, then at `make sharedmods` after the chroot
isolation correction. The launcher-tree sampler reads `/proc/<pid>/stat` and
`/proc/<pid>/status` independently. A short-lived compiler child can exit
between those reads, leaving a readable structural record with a null VmRSS.

## Deployed guard pins (control head `b8720600...`, unchanged)

| Module | SHA-256 |
|---|---|
| `benchmarks/fail_closed_guard/proc.py` | `2a3c1756af427bdd5945b66245a0e6d31b2f37d2cb3e287341833d016c322cae` |
| `benchmarks/fail_closed_guard/tree.py` | `92f07859cdd7c3539b8d32908501088f56715ae375d3fa84b1b721e76a99fe85` |
| `benchmarks/fail_closed_guard/build.py` | `edf6585f84f919db6d677e34a4597dc57e9dcc6d2d77ab06e81ee6c33c9c80dd` |
| `benchmarks/fail_closed_guard/watch.py` | `07356fc4b29e1e6bc5b11659048bc5437a70037a29dde197dd795540fd66da96` |
| `benchmarks/fail_closed_guard/identity.py` | `1feecc9e75e71c4bf54b2dbd960cc92886fa00cd9a564c7d220e90f4163aa973` |
| `benchmarks/assembler_bench/exploratory_runtime/monitor.py` | `b0bbefa221ff092acf33021b0203f2b07a912c250fc0893e8fdd59dad642293c` |
| `benchmarks/assembler_bench/exploratory_runtime/cli.py` | `9189cedd3eb6a4daf78daebc16d5ba6629b8d1466e92659b0b0df97c10afc21c` |

## Proposal pins

| Module | SHA-256 |
|---|---|
| `benchmarks/fail_closed_guard/proc.py` | `7e2783c91133b49a805370d1937d3e45c6a715f1747acc74aabd38495b546953` |
| `benchmarks/fail_closed_guard/tree.py` | `ca20565b4c82ed13e22730b7d4716b1667419c26c981732e155dda2590b77c7d` |
| `benchmarks/fail_closed_guard/build.py` | `11370719268c8807668f0ef2764637cb56cb5f00658d0e7a01c357b89e7689d6` |
| `benchmarks/test_build_snapshot_exit_race.py` | `274f85dbbf75ca2d3bc121211c81d76c15a81591d32030b71df280c6e7f4151b` |

## Semantics

- `proc._record` reads `/proc/<pid>/stat` twice. `exit_proven` is true only
  when both reads carry the exact same PID kernel `starttime` and the later
  state is `Z`, `X` or `x`.
- `tree.rss_bytes(..., allow_exited=True)` is build-only. It skips a null
  VmRSS only for a record whose `pid` matches the table key, `starttime` is
  present, `exit_proven` is true and state is `Z/X/x`.
- A missing table entry, PID mismatch, missing starttime, live unreadable
  VmRSS, empty sample and every pilot sample fail closed with
  `measurement_unavailable`.
- No RSS is ever replaced with zero. No resource threshold changes.

## Validation

- New focused suite: 10 tests OK, including a bounded sequential
  spawn/reap reproduction of configure-style child churn (40 iterations,
  10 snapshots each).
- Existing suites `test_fail_closed_guard_lease`,
  `test_fail_closed_guard_startup`, `test_exploratory_runner`: 45 tests OK.
- Combined run: 55 tests OK; `py_compile` and `git diff --check` clean.
