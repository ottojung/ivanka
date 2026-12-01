# Operational concurrent core and PX execution

The global resource pool admits exact benchmark requests, not assembler names.
PX retains neutral completion-deficit catch-up. Core priority is P0 > P1 > P2;
do not submit a lower-priority core campaign while a higher-priority one needs
the same reserved slots. PX uses idle CPU priority and may run concurrently.
The memory reservation is separate from CPU scheduling: pausing a container
does not free RAM.

Normal core runs must not arm a global STOP, wait for the PX exclusive lock,
or replace the legacy singleton operator grant. Use the merged parallel
entrypoint with `--parallel-priority 0|1|2`, an independent immutable grant
from `parallel_slot_path(slot)`, and the existing exact guard/image/input
checks. The shared worker lock protects maintenance against concurrent
posthoc writes; the resource pool serializes only admission transactions.

For an operator-approved exact candidate and list of distinct cases use:

```sh
python scripts/core_parallel_campaign.py \
  --runner /path/to/pinned-candidate-wrapper.py \
  --runner-sha256 "$WRAPPER_SHA256" \
  --image "$IMAGE_ID" --commit "$SOURCE_COMMIT" \
  --receipt "$PORTABLE_POSTBUILD_RECEIPT" \
  --receipt-sha256 "$RECEIPT_SHA256" \
  --cases case_a,case_b,case_c --priority 1 \
  --owner unique-campaign-owner --out /path/to/fresh-evidence-root --armed
```

Without `--armed` the launcher prepares exact manifests but never issues a
grant or launches a container. Each armed case has its own grant, result
directory, resource claim and guard lease. The number of controller workers
is the configured reserved core slot count; exact global admission remains
authoritative. A refused request or controller error is not a scientific
measurement. Use independently verified per-case result directories for
readback; never claim qualification merely from the controller summary.

The current initial production budget is 30 logical CPU slots, three
reserved core and three PX slots, ten CPU quota per arm, and the existing
4,000,000,000-byte requested memory bound (kernel-rounded lower page ceiling).
The seven-GiB host overhead reservation protects foreground admission.
Resource profiles are sealed in each prospective kernel-accounting receipt;
historical two-CPU evidence is not retroactively relabeled.

Global STOP / exclusive barrier is still appropriate for registry mutation,
image-store build transactions, and verified maintenance, not ordinary core
testing. Let active arms finish naturally. Never add an available-space gate.
SAVAGE receives no special scheduling preference or engineering before P3.

Do not use podman pause until watchdog, container timeout and accounting
semantics can exclude verified suspension. CPU-idle priority is sufficient
for noninterrupting CPU yielding; wall-clock timeouts under contention still
need explicit provenance and are not proof of isolated assembler speed.
