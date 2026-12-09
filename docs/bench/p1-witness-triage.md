# Outstanding P1 witness triage

This diagnostic is deliberately not an execution plan. It reconstructs an
incomplete admission selection from the pinned original admission registry
and calibration readbacks, checks its exact execution inventory, and verifies
the selected replacement-input plan and actual FASTQ/truth hashes. It binds
a signed parentless benchmark-data snapshot to the expected signer and
verifies all seven packed assets.

For each unresolved parent and its exact replacement input, the report
excludes any tool with a known same-input terminal observation in the signed
image-version inventory, verified ready projections, or pinned calibration
readbacks. Both failures and successes count as observations. Multiple
projections of the same evidence/image identity are not new attempts.
The report records evidence hashes, version identities and source pins.

In report schema v2, each unresolved case's remaining tools are ranked by
distinct parents in that case's own family with reported passing retained
readbacks, then by observed successful execution history among outstanding
inputs in that same family. The row records the family and both underlying
counts. The pooled top-level counts remain descriptive and do not drive
ranking; v1 pooled across all outstanding families. This is a heuristic, not a claim that the
first tool will pass. Only comparator images that pass the existing exact
frozen source/image/label verification in the pinned shared store appear in
the shortlist. An image failure is recorded explicitly.

Example (no assembly or admission):

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.expanded.p1_witness_triage \
  --selection /absolute/partial-selection.json --selection-sha256 SELECTION_SHA \
  --inventory /absolute/partial-execution-inventory.json --inventory-sha256 INVENTORY_SHA \
  --original-registry /absolute/original-admission.json \
  --plan /absolute/calibration-plan.json --plan-sha256 PLAN_SHA \
  --depth 180 --snapshot EXACT_SIGNED_COMMIT --out /absolute/fresh-report.json
```

By default the exact current remote data-branch tip is fetched and verified.
For reproducible historical reads, retain the signed commit and its snapshot
blob in a local repository and add `--snapshot-repository /absolute/repository`.
The same signer/root-tree verification applies. Retain exact private copies
of the ready files and matching content-addressed request files if the live
registry may advance; `--registry /absolute/retained-registry` reads that
copy instead. The report includes all observed ready and readback digests,
the snapshot and asset digests, input pins, generator digests and image
contracts. Live image observations are time-bound.

Optionally supply `--grant-directory /absolute/captured-grants` to screen
the shortlist against historical single-case issuance, using the same exact
binding matcher as the launcher. The screen validates the captured ledger
and reports matched grants separately from terminal observations. An issued
but interrupted or deferred attempt is not a new measurement. The captured
ledger may change; historical multi-case grants may not match the single-case
bindings. This advisory screen does not authorize execution or reissuance.

**Absence from this bounded set of evidence is not proof of never-issued
execution.** Independently check the exact prior execution journal, grants,
operator ownership, current image identities and watchdog readiness before
any new campaign. Missing historical evidence is not an authorization to
repeat a measurement. This tool never adopts a cohort, declares a P1 pass,
publishes a measurement, changes a lease or launches a container.

The ranking scope explicitly lists all admission-eligible tools and the
15 frozen comparators considered. Ivanka and SAVAGE-denovo remain eligible
under Intent 021 but are outside this comparator ranking. A null first
option does not prove that all witness possibilities have been exhausted.
