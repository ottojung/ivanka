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
receipts and version/preferred metadata are counted separately. The audit
validates the signed inventory once and every ready document independently.
An exact contained set with unchanged version metadata needs no repeated
full-inventory merge; any new or changed observation or metadata uses the
ordinary merge validator. This is only an audit optimization. Ready
records also merge into a read-only projection in publisher order, so
conflicts between unpublished ready files are distinguished from conflicts
with already signed receipts. Request
counts can overlap because the same receipt can be registered more than
once. The top-level `projected_publication_backlog` instead counts unique
new receipt identities and outcomes, new version identities, and new
preferred flags in the final compatible projection relative to the signed
snapshot. Conflicting, malformed, and orphaned ready files are not included
in that projection. The counts are observational, not independent terminal
verification or permission to publish. An empty ready file is not a failed assembly or proof of no launch.

Check the pinned original source and private content-addressed source
archive without creating or changing either. Missing historical source
documents are distinct from source validation failures. A source problem
does not hide an otherwise exactly matching signed ready receipt, but
the source can no longer be independently replayed from that document.

For frozen calibration sources, the pinned campaign, plan and frozen
image identity are checked. Observed controller labels, armed request
and seal-file counts are informational, not a replacement for independent
terminal readback, the immutable grant ledger or admission verification.
A missing controller summary is explicit and does not erase observed file
presence. Request and seal presence are counted per requested case and per
expected base attempt plus discovered retry directory, including missing
base attempts. The per-case count can combine files from distinct retries;
a separate same-attempt presence count avoids confusing that with paired
files. Even same-attempt presence is not verification. Known unsealed,
storage-error and preflight labels remain separate; unknown labels are
reported as other. Summary reads are bounded and checked for mutation;
symlinks and nonregular observation files are rejected. Missing files,
empty ready records, and reported controller labels do not establish
nonexecution, failure, admission, or retry eligibility.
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

### Explicit nested dependency coverage

For each available pinned root source document the audit also reports
explicit metadata and executable dependencies. It checks overlay plan
bytes, mounted executable pins, calibration plans, selected inventories,
lane plans, lane runner/receipt pins, retained comparator case and
terminal pins, prior readback pins, frozen campaign/plan pins and the
physical paired baseline pin where applicable. Repeated references of
the same role/path/pin within a request count once. Counts across
requests may overlap. Directory existence is always
`present_unverified`, not proof of a terminal result. Missing or
mismatched nested dependencies are reported separately from root source
errors and from signed receipt inclusion; the audit never exposes
private paths or reads original biological sequences. It does not
exhaustively traverse all nested output/input data or confer full replay
verification, launch authority, or deletion authority.

Observed 2026-12-08 at signed snapshot b7128d6 (49 registry requests,
including the new registered calibration request): 46 nonempty ready
sources fully signed, three with no verified ready receipts. 34
historical root manifests missing; among the 15 available root
manifests, three have explicit nested dependency issues. Across those
available roots, 66 distinct-within-request digest checks verified,
39 directories present but unverified, 59 dependencies missing
(including two selected inventories, 26 lane plans and 26 lane roots,
one overlay plan, three runners and one receipt). Signed measurements
remain intact; no historical source bytes were reconstructed.
