# Opt-in fixed-likelihood import at signed worker boundaries

This is source-only infrastructure. It does not authorize a deployment,
change the existing fixed or fitted likelihood model or cell budgets,
or import any production proof automatically. The standalone
`exact_likelihood_retry_import` CLI remains unchanged: it must acquire
both existing exclusive controller locks.

A fixed-prior service can explicitly opt in with `--accept-retry-imports`.
It retains its exclusive cache controller lock across the entire
service lifetime, including its process pool. During a fresh signed
snapshot refresh (between completed worker batches, before selecting
new jobs), it may process explicitly registered immutable imports.
The fitted service rejects the flag. Existing run wrappers without
the flag do not read or create a retry import queue.

To register an already independently recomputed, finished isolated
batch, use the exact signed snapshot and private cache roots:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.exact_likelihood_retry_queue \
  --source "$ISOLATED_CACHE" --destination "$FIXED_CACHE" \
  --snapshot-repository "$SIGNED_REPOSITORY" --snapshot "$SNAPSHOT"
```

Registration is an explicit operator action. It takes the existing
isolated controller lock (nonblocking), validates the complete source
against the signed snapshot and matching destination primary refusals,
and pins every retry file's exact bytes. The scientific destination is
read-only during registration; the only new destination files are
private queue metadata under `scheduler/retry-imports/requests`.
Registering the same source, proof set, snapshot and destination is
idempotent. No proof is imported at registration. Source and
destination must be distinct nonnested private cache roots.

At the next opted-in signed refresh, the service uses its own
process-local controller lock capability and takes the isolated cache's
existing controller lock. It revalidates the request identity, exact
source roster and byte pins, all signed current priors and destination
primary refusals before appending through the normal importer.
Scheduling filters for ordinary measurements do not filter explicitly
registered import requests. A busy source, missing/altered source file,
changed signed binding, or malformed request refuses without a
completion marker. Other requests and ordinary measurement scheduling
continue; the refused request is reconsidered at a subsequent refresh.
Do not enlarge a registered isolated batch in place while its request
is pending; complete or register separate immutable source copies.

A completion record under `scheduler/retry-imports/completed` records
the exact request and signed consumption snapshot, verified proof
count and number newly appended in that attempt. A crash after partial
or full append but before the completion marker can be retried
idempotently. Completion files are scheduling metadata, not scientific
evidence or proof of public publication; verify actual destination
proofs and signed snapshot coverage independently. Never alter old
primary proof bytes or treat a budget refusal as a numeric value.

Isolated retained-data pilot, signed snapshot b7128d6: registered 22
retry proofs (9 measured, 13 explicit refusals) against a copy of the
fixed cache. Registration alone changed no proof; consumption under
the ordinary destination and source locks imported 22; repeated
consumption added none. All 1826 destination primary files and 44
source proof files were byte-identical. No live service or cache was
changed.
