# Rehydrating reclaimed cited work evidence

Recorded on marceline-dev, 2026-12-20, while verifying the adopted bundle
`57827ca8...` at signed snapshot `2e83e884`. The procedure is general; the
measurements below are this host's record.

## Why

The work-evidence bundle cites absolute `/workspace` paths. `/workspace` is
not durable: under disk pressure the Janise reclaimer removes old evidence
directories, leaving only a notice. A canonical refresh then refuses at the
first absent cited report. Absence is unresolved evidence, never a zero
value, a historical-unrecoverable resolution or a rival win.

## Procedure

1. Catalog every distinct path in the bundle's records, then check each one.
   Follow string-valued absolute paths inside restored JSON documents to
   find transitive inputs (a receipt cites its census, a census its
   historical reports). Record the present and absent sets in an audit
   file; do not edit the bundle.
2. Rehydrate an absent file only from a verified source, in this order:
   1. an exact retained private copy whose sha256 matches the digest the
      earlier restore verified;
   2. a recovery item whose receipt names the original directory;
   3. the host's read-only mount-backup mirror of `/workspace`.
   Verify the source digest before copying, never overwrite a destination
   with different content, and verify the destination after copying. A
   file with no source stays missing and is reported.
3. When the reclaimer cannot be stopped, do not race it. Run the refresh
   under a read-only union view: the mirror as `/workspace`, every live
   entry (except notice-only directories) bound on top, and every restored
   target bound from its verified source. Bind all targets, not only the
   currently absent ones, so the view cannot lose a file between planning
   and execution. No real path is created or changed by the view.
4. Re-run the canonical refresh with the exact current signed snapshot and
   the SHA64 aligner pin. For a bundle already at that snapshot the
   proposal must be snapshot-only: `proposed_sha256 == old_sha256`,
   `omitted_candidate_records` empty and every superseded counter zero.
   Any other result means the inputs or the bundle changed; reconcile it
   before adoption. Use the cooperative adoption helper for snapshot-only
   proposals and explicit reconciliation for record changes.
5. Omission (`--omit-missing-candidate-sources`) is a partial proposal for
   still-absent records. It is not a resolution and does not make a bundle
   complete.

## Record: 2026-12-20

- Bundle `57827ca88e4b5cf11ac627d1cf005865a839e271e5fbfaadf0d89c09421eb77a`,
  8299 records, snapshot `2e83e884ef55d559e3759bd3c777840434456b1f`,
  identity `66d6acfb...`, source `1cf107da...`.
- 587 distinct cited `/workspace` paths; 28 absent at the start. All 28 had
  a verified private retained copy (16 Janise-recovered catch/perfumed
  reports, 12 lawyer reports). 134 transitive inputs were also absent and
  all had a verified mirror or recovery source.
- Under the union view with the SHA64 aligner pin
  `a2483b95af49eb796744797d5e64505eabb09a4a8ea6992d368ef991b5992d6a`
  (version `2.28-r1209`), the refresh reproduced the adopted bundle exactly:
  `old_sha256 == proposed_sha256`, 8299 records, `omitted_candidate_records`
  `[]`, superseded `{batch_members: 0, metric_records: 0,
  resolution_records: 0}`, `qualification_claim: false`.

## Record: H156 and H184-H186 diagnostics

Status against the same snapshot and bundle:

- H156 has all six fast metrics and likelihood; nothing is pending.
- H184, H185 and H186 are pending both modes. The signed cases exist
  (`hcv_hiv_30pct-s007`, `-s008`, `-s009`) and the publication registry holds
  their requests, but the registered campaign directories were absent from
  the live tree (they survive in the mirror).
- The retained reports `diagnostics-fast-172a439c/` and
  `diagnostics-likelihood-172a439c/` of `ivanka-gnH53-cherry-20261212`
  verify against that directory's `SHA256SUMS` and every one validates with
  `work_candidate_synthetic_diagnostics.records` against the current signed
  version.
- The three H184-H186 likelihood reports were independently regenerated from
  the sealed arms through the registry discovery path (no assembly); their
  bytes are identical to the retained December reports
  (`43ef48c9...`, `6708f2c3...`, `436d0047...`).
- The 21 H184-H186 metric records (18 fast, 3 likelihood) are therefore
  reproducible but not adopted. Adopting them is a separate reviewed
  record-changing step with a fresh proposal and the shared adoption lock.
  The fast reports exist, so the absent minimap2 binary is not a blocker for
  this adoption; it would only block regenerating fast diagnostics from
  scratch.
