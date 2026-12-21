# Missing retry history: authenticated retirement evidence

Status: proposed increment, branch only. This changes one retry-chain
acceptance rule, so it needs owner review before integration. No live PX
state, receipt, authorization or registry was changed.

## The observed case

`savage-denovo-physical-PX-R040` in
`/workspace/ivanka-exploratory-ten-20261121`:

- The canonical receipt and its index entry are both
  `385aecd9e77d7e63ea07d98f2bdb21f6ac272c189f7b96450c0a13beab97ad0b`.
  The receipt is terminal attempt 2, outcome `failure`, reason
  `watchdog_evidence_unreadable` (an Intent 025 harness fault), no output,
  `qualifying: false`.
- `receipts/attempts/savage-denovo-physical-PX-R040.attempt-001.json` is
  absent. The empty archive directory
  `outputs/attempts/savage-denovo-PX-R040.attempt-001` remains.
- `state/missing-history-retirements/savage-denovo-PX-R040.attempt-001.json`
  records `schema: ivanka.px.unbound-intermediates-retirement.v1`,
  `disposition: delete-unscored-intermediate-tables`, the exact missing
  receipt path, the exact archive path, `canonical_receipt_sha256:
  385aecd9…` and the hashes of the seven retired intermediate tables.
- No authorization for a third grant exists, and no result, diagnostic or
  retry-preservation marker for this arm exists.

The supervisor therefore reports the arm as `missing_retry_history` on every
plan. Intent 025 rule 3 says a harness fault is reissued, but the retry chain
cannot validate, and `px_retry_authorization.authorize` cannot bind, without
the absent attempt. The arm is blocked forever even though nothing about it
was measured.

## Why the ledger is sufficient evidence

Two machine invariants, not a claim about the deleted data:

1. A canonical attempt `N+1` receipt can only be written after attempt `N`'s
   canonical receipt was validated as an infrastructure failure. The writer
   preserves attempt `N` first and refuses to advance otherwise
   (`px_cohort_scheduler._record_outcome`). An indexed attempt-2 receipt is
   therefore proof that attempt 1 was a harness fault when attempt 2 was
   published.
2. `px_unbound_archive_gc` deletes only scratch intermediates, only under the
   arm lock, only after proving the canonical receipt is a later unmeasured
   failure, that the missing attempt is exact, and that no result, diagnostic
   or preservation dependency exists. It records the canonical digest and
   every deleted file hash in an immutable ledger entry.

Together: the absent attempt had no counted outcome, and the deletion was a
controlled retirement rather than a lost measurement. The record cannot prove
a measurement and is never used as one.

## The rule implemented on this branch

`px_missing_history.proof(root, arm, attempt)` returns the ledger record only
when all of these hold:

- the record is one regular, non-symlink file of at most 64 KiB;
- schema and disposition are exact;
- `missing_receipt` is exactly
  `receipts/attempts/<receipt-id>.attempt-NNN.json`;
- `archive` is exactly `outputs/attempts/<tool>-<alias>.attempt-NNN`;
- `canonical_receipt_sha256` is a SHA-256 and equals the current bytes of the
  preserved attempt `NNN+1`;
- `files` is non-empty, uses only the seven known intermediate names and
  contains only SHA-256 values.

`px_cohort_scheduler._verify_retry_history` and
`px_retry_authorization._preserved_attempts` accept that proof for one absent
attempt and continue with every ordinary check on the remaining attempts.
Anything else is unchanged: a malformed, stale, renamed, symlinked or
disagreeing record falls back to the existing `MissingRetryHistory` /
`preserved attempt receipt is missing` refusal.

## What this does and does not unblock

- It removes `missing_retry_history` for the arm in plan construction and
  lets the attempt-3 v1 authorization bind (`authorize`, then
  `px_retry_cli authorize-next`).
- It does not dispatch anything by itself: without a consumed grant the arm
  is reported as `retry_grant_missing`, exactly as the test shows.
- It does not publish a harness fault as a measurement. A failure row still
  needs its bound resource evidence (`px_cohort_ingest._failed_case`), and a
  success still needs result, resource and diagnostic files.
- It does not recreate the absent receipt or change any existing receipt,
  index entry or ledger record. A spent attempt-3 grant revalidates the
  ledger on every readback: if the immutable record is lost or changed, the
  receipt is refused rather than reinterpreted.
- The remaining live step for R040 is an operator mint of the attempt-3 grant
  from the deployed reviewed source at a maintenance boundary, followed by
  ordinary dispatch. That is live state and is not done here.

## Alternatives considered

- **Keep the arm blocked forever.** Rejected: Intent 025 rule 3 requires a
  reissue, and a permanent block prevents registry migration for every tool.
- **Record the arm as `infrastructure_unavailable` now.** Rejected: the
  five-grant bound is not reached (two grants), and P5 would lose a runnable
  arm.
- **Trust the ledger as a counted outcome.** Rejected: it holds no
  measurement; only a new real receipt can count.

## Validation

- `benchmarks/test_px_missing_retry_history.py`: fifteen tests, including the
  valid-record end-to-end mint plus plan/resume, the no-dispatch-without-grant
  case, and negative digest, path, archive, file-name, symlink, unreadable,
  oversized, non-regular, foreign-schema and empty-inventory cases.
- Related suites: PX multi/extra attempt, preserved-attempt recovery,
  historical GC, torn receipt index, supervisor status, liveness observer,
  released-claim retirement, stale STOP, recovery monitor/sweep and the core
  parallel entrypoint.
