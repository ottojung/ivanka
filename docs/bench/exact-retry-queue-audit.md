# Read-only exact retry queue reconciliation

Run:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.exact_likelihood_retry_queue_audit \
  --destination /path/to/fixed-cache
```

The command independently authenticates the latest signed snapshot, or
accepts a local signed repository and exact snapshot together. It reports
the existing owner-only retry-import directory chain (absent, partial,
or present), exact request-record identity, recorded completion shape,
destination retry envelope byte hashes, and canonical signed retry
envelope hashes. It exposes counts, request hashes and commit identities,
not source or destination paths, proof contents, sequence data or read IDs.
An observed request identity is not independent verification of the
original registration snapshot or isolated source bytes.

A completion record describes a controller's past operation; its imported
count can be zero after a crash between appending proof files and writing
completion. A registered proof can therefore match destination bytes
without a completion, and destination bytes can match before publication.
The audit distinguishes missing, differing and unavailable destination
bytes from matching bytes. Signed bytes are reconstructed using the
canonical proof envelope serialization and compared with the request's
registered exact envelope digest. A byte mismatch is not by itself an
invalid numerical result (for example, noncanonical serialization can
encode the same proof). Missing signed retry bytes means that no matching
retry observation is in the audited canonical signed snapshot, not that
the primary stage has no likelihood value.

No isolated source cache is opened. No worker lock is acquired and no
cache directory, request, completion, scientific proof or public
snapshot is created or modified. Unexpected directory entries are counted
but not opened; malformed or unsafe immutable records remain visibly
invalid. Observations are non-atomic and repeated request sets can
overlap. The audit bounds metadata file size, directory entries and
total requested proof references; these are audit bounds only, not
benchmark admission constraints. Matching bytes and recorded completion
do not authorize import, rerun or deletion, establish independent
scientific recomputation or imply qualification.

The first read-only observation on 2026-12-08 verified the registration
identity for one request covering 22 isolated proofs; no completion record,
no matching destination retry bytes and no matching signed retry bytes
were observed. The previous worker version remained opt-in disabled.
