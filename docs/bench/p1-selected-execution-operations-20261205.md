# Selected-cohort execution operations

This is an operational handoff, not a new scientific acceptance rule.
[Intent 021](../intents/021-alignment-ram-qualification.md) remains binding.
The witnessed selection (368 original inputs and 96 versioned replacements)
is not yet adopted or qualified.

## Execution and observation

- `p1_selected_execution` records exact selected input identities and prior
  comparable terminal evidence.
- `scripts/p1_selected_queue.py` accepts a pinned lane plan, checks every
  task against the inventory, and seals independent readback after each
  complete terminal batch. The shared resource guard remains authoritative.
- `p1_selected_readback` reconstructs the matrix from retained evidence.
  Its optional `--include-partial` reports independently verified terminal
  runs within the current unsealed batch. These observations are not batch
  receipts and cannot authorize automatic recovery.
- `p1_selected_lane_observer.py` distinguishes live claims, maintenance
  waits, unsealed terminal controllers, completed batches, and blocked lanes.
- `p1_selected_lane_recovery.py` prepares a new exact plan only for a proven
  never-launched suffix. Never rerun an ambiguous or measured attempt merely
  because a batch lacks a receipt.

Use exact source/image/receipt pins throughout. Do not reuse an original
input's rival score on a replacement. Preserve failed measurements separately
from pending work and verified prelaunch refusals.

## Host handoff (December 5, 02:55 UTC)

On marceline-dev, the operator's evidence root is
`/workspace/ivanka-development-20261205T0227Z`. The three live lane services
are `ivanka-p1-selected-original`,
`ivanka-p1-selected-replacement-candidate`, and
`ivanka-p1-selected-rival-spades`. The liveness service is
`ivanka-p1-selected-liveness`; inspect `lane-status.json` and the lane logs.
The two obsolete mixed-rival services are disabled and were never launched.

The exact frozen images for five other rivals are missing in the shared
store. Full OCI export failed on a missing historical archive-layer file.
The alternative direct-store transfer was not attempted because the bounded
maintenance drain expired. Both claims were released. No running PX arm
was canceled. Do not assume restoration is successful from archived image
metadata, and do not repair a historical layer by changing its contents.
The five per-rival plans remain prepared but unlaunched. Missing evidence
is not a win; follow Intent 021's phase and missingness rules.

For a read-only progress snapshot from the current merged source, use:

```sh
N=/workspace/ivanka-development-20261205T0227Z
P=/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python
PYTHONPATH=.:benchmarks "$P" -m benchmarks.expanded.p1_selected_readback \
  --spec "$N/selected-readback-fallback-spec.json" \
  --spec-sha256 f8ed2a6449998c6137d403f31a534bc23a94c4fb4128aab8209ad7ab15fadaaf \
  --include-partial --out "$N/readback-$(date +%s)"
```

The first live merged-source snapshot measured 29 candidate arms and
1,008 pending exact arms. One available-rival alignment bound failed;
five candidate rows had no comparable rival. Do not infer a P1 pass from
the other rows. The compact-index challenger remains experimental despite
byte-identical native regression outputs, because integrated RAM evidence
does not establish a superior coherent candidate.
