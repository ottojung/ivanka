# Guarded P1 synthetic cohort and resumption

The existing bounded pilot runner supports a pinned 464-case synthetic roster
without changing the shared worker, guard, watchdog, timing instrumentation,
40-minute/4-GB arm limits, frozen MiCall, or qualification criteria.

A full-cohort case manifest uses empty `residual_cases` and `control_cases`
and a `synthetic_cohort` object with `case_ids` (all 464 canonical IDs) and
`cohort_sha256` (the already-pinned canonical cohort manifest hash). It cannot
include a physical design. The manifest hash must be pinned by the runner
exactly as for existing pilot manifests. `--cases` can select a nonempty
subset of this roster. Use a separate fresh output directory for each check
and each actual segment; the existing operator slot must bind the exact image,
source, output directory, owner, and ordered selected-case hash.

The runner persists every terminal case before retiring its disposable scratch.
A failed score remains failed; continuation requires a real exact-CID teardown
proof and fresh absence check. A failed guard without that proof stops the
segment. No missing attempt becomes a score and no original arm is repeated.

Use the read-only collector to identify remaining cases and combine successful
and failed attempts of one exact source/image:

```sh
python3 -m benchmarks.expanded.p1_synthetic_readback \
  --source "$SOURCE_SHA" --image "$IMAGE_SHA" \
  --batch "$PILOT_OUTPUT" --batch "$SEGMENT_OUTPUT" \
  --out "$NEW_READBACK_OUTPUT"
```

The collector verifies case receipts, original input hashes, reference-blind
argv, final MAX scores and guard evidence. It rejects duplicate observations
and mixed source/image versions; older same-image pilot receipts may be used.
`summary.json` lists the remaining IDs, and `matrix.jsonl` contains only the
verified observations joined to the immutable original rivals. Schedule a new
segment using only remaining IDs, not a fresh measurement of completed cases.
After all 464 cases are represented, the canonical synthetic gate runs; this
is not a release qualification claim. A segment completing its requested cases
is distinct from every case succeeding or the gate passing.

A source-only change is not deployment approval. Use the existing shared
worker reservation at the natural arm boundary and the reviewed image-bound
slot; never replace the guard or interrupt a live PX arm to start P1.
