# Bounded isolated exact-likelihood retries

The fixed-prior exact likelihood remains the full placement sum, with no
approximate fallback. A primary 20-billion-cell budget refusal may be
retried once with the existing 80-billion-cell limit, retaining the
original refusal in the new proof. The read-only work planner validates
the original refusal and reports the retry charge, using two independent
arithmetic routes. The batch executor consumes the exact pinned plan and
signed snapshot used to create it.

Supply the same source arguments to both commands (see their
`--help` output), including the original and historical source registry
paths. Use an owner-controlled, distinct isolated output cache, not an
active production cache:

```sh
python -m benchmarks.assembler_bench.exact_likelihood_retry_batch \
  --snapshot-repository "$SIGNED_REPOSITORY" --snapshot "$SNAPSHOT" \
  --plan "$PLAN" --plan-sha256 "$PLAN_SHA256" \
  --primary-cache "$PRIMARY_CACHE" --isolated-cache "$ISOLATED_CACHE" \
  --max-measured 6 --max-cells 160000000000 --max-refused 13 \
  [source binding arguments]
```

The explicit cell limit sums the charged cells for one route across
selected numeric stages. Each new measurement is independently evaluated
twice (shared-component route and scalar route), so it is not a CPU-time
limit or a bound on the sum of both routes. Known over-budget stages have
a separate count limit and can be confirmed without placement arithmetic.
Unavailable rows are never selected. Within each status, the selection
is deterministic, lowest charged work first, breaking ties by binding hash.

The entire selected work plan is reauthenticated before calculating or
appending any proof. Each group must agree between independent routes;
each resulting proof must match its planned charge, status, prior refusal
and stage identity. The original primary cache is read-only. If a selected
primary refusal changes (for example, someone imports a completed retry),
the executor refuses rather than silently selecting another job. The
same plan, bounds and unchanged primary cache can resume an interrupted
batch: validated existing retry proofs are reused, not recomputed.
An incomplete group's copied primary refusal is not a new measurement.

The separate existing `exact_likelihood_retry_import` command imports a
completed isolated cache only at a safe production boundary. No automatic
import, new budget, resource-control changes or gate changes are part of
batch execution.

Authenticated pilot: snapshot `c380c6f`, 19 retained retry proofs
(6 measured and 13 over-budget), numeric work charge 148,078,944,000.
Replaying the exact selection through the batch executor reused all 19
proofs and matched all statuses and values, without repeating the expensive
calculations. This is a diagnostic backfill, not a qualification claim.
