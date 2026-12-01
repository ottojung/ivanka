# Restore verified exact-coverage publication

The current neutral website had no populated exact-coverage metrics even
though the frozen original comparator archives retained their sidecars.
The old --exact-real/--exact-synthetic arguments were ignored compatibility
flags. This work restores independently checked measurements without
running any assemblers, changing MiCall, changing original outcomes, or
altering the private acceptance criteria.

The private one-time current_exact_readback tool calls the same original
source-attested cohort readers as the publisher, attaches only successful
arms, checks image, ordered paired-read digests and final consensus digest,
and verifies exact-method identity, selected sequence digest and length,
every table position, nonnegative full/interior depths, the actual logical
table digest and all recomputed summary/profile fields. Missing or invalid
sidecars never supply zeros. It writes a separate registry of verified
measurements, not new execution receipts.

The registry is private. Publication requires both its path and an exact
operator-approved SHA-256 digest. For every attachment the publisher verifies
the cohort, hashed case key, tool, image, paired reads and final-output
digest against the already authenticated original arm. A registry entry
that cannot be joined fails closed. The output uses the existing public
numeric metrics and exact profile contract; it does not export private
case names, paths, read hashes or sequence bytes. Previously published exact
profiles and numeric fields cannot silently disappear for immutable scored
original arms. The public comparison semantics are unchanged.

## Full readback, December 1, 2026 UTC

- Physical: 1,230 verified reports, two successful arms without reports.
- Synthetic: 3,043 verified reports.
- Total: 4,273 verified reports, zero rejected available sidecars.
- Two independent full scans produced byte-identical private registry SHA256
  d31dfdb011fbfb779fd9bd780bc2a2c6eab407cf22240a1fd3e072d339064679.
- A complete neutral publisher staging run with this digest reproduced all
  score, timing, failure and existing non-coverage diagnostic fields.
  The physical, synthetic and combined views contained respectively
  1,230, 3,043 and 4,273 verified profiles.
- The large JSON is serialized losslessly with compact separators to avoid
  needless storage expansion (approximately 58 MB at the staging snapshot,
  compared with 97 MB indented).

## Operator activation

Configure both VERIFIED_EXACT_REGISTRY and VERIFIED_EXACT_SHA256 in the
coordinator-owned publisher service wrapper, and install the merged
neutral_bench_publish_service.sh. A new registry requires independent
readback and explicit digest approval; do not infer a digest from an
untrusted mutable pointer. The publisher and its staged validator remain
read-only with respect to frozen scientific evidence. An absent configuration
does not authorize replacement of old diagnostics.

The verified registry is an evidence snapshot of the original current
cohorts, not the latest development Ivanka candidate. No P0/P1/P2 pass
claim follows from these measurements.
