# Assembler Bench: external snapshot transport

This is an opt-in infrastructure change. The website remains on GitHub Pages;
the data loader still uses the existing Git snapshot until the public manifest
URL in `site/bench/store_data.js` is configured. No metric or benchmark
execution behavior changes.

## Publication protocol

Use the already configured, authorized Skrynia grant user token in the
publisher service environment (`SKRYNIA_WRITE_TOKEN`, or an existing env
variable named by `--token-env`). Do not create a grant, credential, or
capability for this migration. The frontend receives only the public manifest
address; generate its random prefix once with 128 bits of randomness.

The client requires the authenticated grant-list interface before any mutation,
and public GET permission for the Pages origin. It rejects the legacy
per-object-capability protocol rather than silently creating fresh credentials
or anonymously writable objects. The deployed legacy service is currently a
blocking dependency. The CORS configuration must include
`https://ottojung.github.io` or `*` for public store GETs. No production
deployment is implied by merging this transport.

Each snapshot preserves all seven existing logical public assets exactly.
Chunks are gzip-compressed and content addressed, with per-chunk and
decompressed SHA-256 checks. The publisher reads back every object before
committing the manifest using byte-digest CAS. Existing objects are never
deleted or overwritten. The browser reads the manifest once and follows only
its pinned chunk keys. The previous generation remains recoverable. Retention
of unreachable chunks is a separate task; do not delete historical objects
during cutover.

## Activation sequence (not performed here)

1. Verify the existing authorized Skrynia interface and CORS from marceline-dev.
2. Publish the current checked public snapshot using
   `python -m benchmarks.assembler_bench.skrynia_publish publish --site site/bench --base-url <verified-root> --prefix <public-prefix>`.
   The command validates all existing public evidence before writing, uses the
   existing credential, and verifies public readback. Do not put the token in
   the command line.
3. For subsequent publisher cycles, call the same module with `stage`,
   `--site <clean-source-site> --output <new-owned-stage-site> --prior-file <receipt>`.
   It restores the current remote snapshot (or bootstraps from Git only if no
   remote manifest exists). Route the existing benchmark generation commands
   through the stage site instead of the Git checkout. Call `publish` on the
   updated stage with the same receipt; it refuses if another writer advanced
   the manifest. Keep the existing lock and only advance measurement registry
   pointers after successful publication. Integrate this into the live
   marceline-dev stable publisher before retiring Git data commits.
4. Set `manifestUrl` to the verified public address in the frontend. Pages
   automatically builds a source-only artifact; the publisher continues using
   full `validate_public_site` before each remote commit. Confirm browser
   behavior, full metrics and historical evidence before stopping Git data
   publication.
5. Preserve original history outside rewritten refs. Rehearse a main-only
   rewrite, preserving author/committer metadata and original signature packet
   timestamps for rewritten signed commits. For formerly unsigned commits,
   record the original committer timestamp fallback explicitly. Re-signatures
   are new cryptographic signatures with historical metadata, not the original
   signing event. Keep the old-to-new mapping and verify all retained trees.
   Only after live migration and validation, push the candidate as
   `main-new`. The founder owns the final cutover; do not rewrite any other ref.

## Local validation

The focused tests cover deterministic lossless compression, browser rejection of
invalid chunks and invalid addresses, authenticated preflight, manifest CAS,
source-only Pages builds, and restoring the remote generation without Git data.
The production URL remains disabled until verified.
