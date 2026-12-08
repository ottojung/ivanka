# Read-only version publication reconciliation

Run `PYTHONPATH=.:benchmarks python -m benchmarks.assembler_bench.version_publication_reconciliation`
to independently verify the current signed data snapshot and compare
each observed registered source's ready receipts with it. Use both
`--snapshot-repository` and `--snapshot` for a retained signed commit,
and `--registry` for an explicitly captured registry.

Receipt identity uses the tool, executable identity, and evidence hash;
the complete receipt must match, including metrics and input identity.
An additional attempt can match a signed primary receipt and vice versa.
The normal publisher's merge validator checks compatibility; missing
receipts and version/preferred metadata are counted separately. Ready
records also merge into a read-only projection in publisher order, so
conflicts between unpublished ready files are distinguished from conflicts
with already signed receipts. Request
counts can overlap because the same receipt can be registered more than
once. An empty ready file is not a failed assembly or proof of no launch.

Check the pinned original source and private content-addressed source
archive without creating or changing either. Missing historical source
documents are distinct from source validation failures. A source problem
does not hide an otherwise exactly matching signed ready receipt, but
the source can no longer be independently replayed from that document.

For frozen calibration sources, the pinned campaign, plan and frozen
image identity are checked. Observed controller labels, armed request
and seal-file counts are informational, not a replacement for independent
terminal readback, the immutable grant ledger or admission verification.
The audit never authorizes a launch, retires a grant, or creates a
qualification claim. It performs no collection, archiving or publishing.

Initial observed registry (2026-12-08 UTC) against signed snapshot
c81574d2: 35 public versions and 1692 receipt rows, 48 requests; 46 ready
sources' receipt rows all signed; two registered calibration sources with
no verified ready receipts (one pregrant deferral, one controller
infrastructure interruption). No orphaned ready file. 34 historical
registered source documents are absent from both the original path and
private archive. These signed receipts remain present but the missing
source documents must not be synthesized from their public projection.
A search of 86 candidate files across 19 retained work/evidence roots
found no byte-identical copy. Preserve new source archives and all signed
evidence; report the historical replay limitation explicitly.
