# Alpha.8 unattended liveness evidence plan

Date: 2026-12-11
Owner readback: marceline-dev
Issue: Antonina `6OOON8wW7uVmwUblvp5G9t-moderate`

This document records the evidence plan for the founder's unattended PX and
new-measurement liveness priority at the alpha.8 checkpoint. It is a plan plus
one readback, not a P1 pass and not a release qualification. Historical P0
evidence is preserved, not re-opened.

## Immutable alpha.8 identity

- Alpha.8 tag object `5b79639dc412347713f65016bcbd305927a10bad`, target
  `dab46923ab98aa92f664d9d79a45008d959af43e` (the signed December 4
  numerical P0 source checkpoint).
- Numerical P0 promotion merge `b6153ac002753435c9db39c60e6581f58f46ed46`,
  documented in [the P0 numerical pass](p0-numerical-pass-20261204.md).
- PR845 is already integrated as `75e55af173` and `0c623dd657`; it is not a
  pending review item.

Preservation check (expect exit 0 for every line):

```sh
git fetch origin main
git rev-parse v0.1.0-alpha.8        # 5b79639dc412347713f65016bcbd305927a10bad
git rev-parse v0.1.0-alpha.8^{}     # dab46923ab98aa92f664d9d79a45008d959af43e
for c in 5b79639d dab46923 b6153ac 75e55af173 0c623dd657; do
  git merge-base --is-ancestor "$c" origin/main || exit 1
done
```

## Unattended progress receipts

Read these without writing to any service, lease, STOP or data branch. Numeric
counts are monotone expectations: they may stay flat while an arm runs, but a
signed snapshot must never lose receipts or change an already published value.

### 1. Signed publication snapshot

```sh
git fetch origin benchmark-data
tip=$(git rev-parse origin/benchmark-data)
verify-otto-commit --repo . "$tip"       # expect OK: Ivanka Benchmark Publisher
git ls-tree "$tip"                        # expect snapshot.gz
```

Expected receipt: a new signed tip with `Publish validated Assembler Bench
data snapshot`, publisher EDDSA signature OK, and a `snapshot.gz` whose
unpacked seven assets carry inventory counts greater than or equal to the
previous signed tip. Removals or changed receipt values are a failure, not
progress. Readback 2026-12-11T13:48Z:
`253e93ab06edda486fcca5395c831a0cc390ca4a`.

### 2. PX and new-measurement follow-through

```sh
python3 -c 'import json;print(len(json.load(open(
  "/workspace/ivanka-exploratory-ten-20261121/receipts/index.json"))["entries"]))'
grep -c 'PX_COHORT_INGESTED' \
  /workspace/micall-frozen-seven-20261117/comparator-services/neutral-publisher.log
```

Expected receipt: the PX receipt index never shrinks and a publication cycle
that ingests new PX entries logs `PX_COHORT_INGESTED <n> [...]` for them.
Readback: 4873 entries, up from 4750 on 2026-12-11 04:41Z and 4870 at 13:53Z.
A blocked arm keeps its explicit warning (`PX publication blocked arm ...`)
and is never retried blindly.

### 3. Version-collection liveness

```sh
python3 -c 'import json;d=json.load(open(
  "/workspace/ivanka-version-publication-registry/collection-status.json"));
  print({k:d[k] for k in ("schema","requests","verified","error_total","blocked")})'
```

Expected receipt: schema
`ivanka.assembler-bench.version-collection-status.v1`; `requests` and
`verified` non-decreasing; every error entry either has a ready output beside
it or is the one documented blocked historical request; `blocked` does not
grow. Readback: 208 requests, 138 verified, 70 errors, 1 blocked.

### 4. Liveness observer

```sh
python3 -c 'import json;d=json.load(open(
  "/workspace/ivanka-liveness-20261204T1854Z/liveness-status.json"));
  print(d["errors"], d.get("warnings"), d["memory"]["status"],
        d["memory"]["event_deltas"], d["publication"].get("progress_gaps"))'
```

Expected receipt: `errors []`; `memory.status "observed"` with a same-cgroup
`oom_kill` delta only when the kernel counter actually advanced; recorded
`progress_gaps` with before/after signed snapshots; warnings that name real
stalls only. Readback: errors `[]`, warning `version_collection_blocked`,
memory 28504948736/32212254720 bytes, two historical progress gaps.

## Publisher cycle attribution

`scripts/neutral_bench_publish_entrypoint.sh` (main) wires the already
reviewed supervisor attribution into a source-controlled entrypoint. After the
deployment supplies `IVANKA_PUBLISHER_STAGE`, `IVANKA_PUBLISHER_SCRIPT`,
`IVANKA_PUBLISHER_STATUS`, `IVANKA_PUBLISHER_MEMORY_CGROUP` and
`IVANKA_PUBLISHER_LOG`, a kernel-killed cycle must leave:

```json
{"schema": "ivanka.publisher-cycle-status.v1",
 "cycles": [{"returncode": 137, "signal": 9, "signal_name": "SIGKILL",
             "oom_kill_delta": 1, "last_log_marker": "<stage line>",
             "memory_before": {"cgroup": "...", "events": {"oom_kill": 4}},
             "memory_after": {"cgroup": "...", "events": {"oom_kill": 5}}}]}
```

An unreadable cgroup keeps `oom_kill_delta: null` (never zero) while the
signal and stage marker survive. A missing observation setting fails before a
cycle runs. The deployed branch-service copy at
`/workspace/micall-frozen-seven-20261117/comparator-services/` is older and
does not accept these options; deploying the current main copy together with
the launcher is an owner operations step at a cycle boundary, not part of
this plan's readback.

## Failure-mode regression matrix

Run the whole matrix as one focused invocation:

```sh
PYTHONPATH=benchmarks python -m unittest \
  benchmarks.test_fail_closed_guard_terminal_recovery \
  benchmarks.test_lease_reconcile_pid_reuse \
  benchmarks.test_parallel_claim_recovery \
  benchmarks.test_claim_staging_crash \
  benchmarks.test_px_parallel_supervisor \
  benchmarks.test_parallel_spawn_permit \
  benchmarks.test_px_pre_spawn_log \
  benchmarks.test_frozen_calibration_grants \
  benchmarks.test_p1_grant_aware_triage \
  benchmarks.test_branch_service_liveness \
  benchmarks.test_exact_likelihood_service \
  benchmarks.test_abundance_likelihood_service \
  benchmarks.test_image_version_publication \
  benchmarks.test_version_publication_reconciliation \
  benchmarks.test_publisher_entrypoint \
  benchmarks.test_benchmark_liveness_observer
```

Expected receipt: `OK` for all 212 tests (readback 2026-12-11 on main
`2c89aa8`). Matrix mapping:

| Observed failure mode | Regression coverage |
|---|---|
| precreated output | `test_fail_closed_guard_terminal_recovery` |
| helper exit / lease fingerprint mismatch | `test_lease_reconcile_pid_reuse`, `test_parallel_claim_recovery`, `test_claim_staging_crash` |
| failed launch | `test_px_parallel_supervisor`, `test_parallel_spawn_permit`, `test_px_pre_spawn_log` |
| grant expiry | `test_frozen_calibration_grants`, `test_p1_grant_aware_triage` |
| service restart | `test_branch_service_liveness`, `test_exact_likelihood_service`, `test_abundance_likelihood_service` |
| new image eligibility | `test_image_version_publication`, `test_version_publication_reconciliation` |
| publisher failure | `test_publisher_entrypoint`, `test_benchmark_liveness_observer` |

## Guarded integrated tests

```sh
# Python (CI interpreter), from the repository root:
umask 022
PYTHONPATH=benchmarks python -m benchmarks.run_canonical_suite
python -m ruff check --select E4,E9,F,B006,B018,B023 benchmarks
PYTHONPATH=benchmarks python -m benchmarks.reference_isolation
node tests/website/image_version_selection.js
test -z "$(git ls-files -- site/bench/data/)"
git diff --check

# Rust only when a Rust/Cargo/build file changed:
cargo fmt --all -- --check
cargo test --locked --all-targets
cargo clippy --locked --all-targets -- \
  -D clippy::correctness -D clippy::suspicious -D clippy::perf -D clippy::complexity
```

Expected receipts: canonical suite `OK` with a test count at least the
previous main count (2270 at `2c89aa8`); ruff `All checks passed!`; reference
isolation `PASS`; node `..._TESTS_OK`; no generated data tracked; clean diff
check. The count is not a target: a lower count is a failure unless a test was
deliberately retired with its replacement.

## Acceptance and non-claims

An increment is accepted only when its exact commit is reviewed, the focused
and canonical receipts above pass, P0 ancestry is unchanged, and the signed
snapshot either advances or an explained flat period with a live arm remains.
Never stop a running arm, never blind-retry, never add a free-space gate,
never modify frozen MiCall, and never claim P1 or release qualification from
this plan. Remaining open blockers at this readback: P1 is incomplete, the
version-collection historical blocked request awaits an operator decision,
publisher/observer deployment of the attribution launcher is an owner ops
step, and shared-cgroup memory pressure remains.
