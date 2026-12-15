# Image versions and publication

The comparison site is a measurement surface, not a release ledger. Every
measured executable version must be available, regardless of whether it is
an experiment or the latest development champion. The existing canonical
runs and previous-image evidence remain unchanged. The signed snapshot
carries an additive `image_versions` inventory. Actual images use their
immutable local ID; a bind-mounted development binary has a distinct
base-image/artifact identity and is explicitly marked as an overlay.

Different source commits may produce exactly the same mounted binary on
the same base image. Such overlays share one executable identity; the
first published source remains the version's default, and each receipt
from a different commit retains its actual `source_commit` on that case
or additional attempt. This preserves the original measurements, source
bindings and selection identity. Integrated images still require one
consistent source commit. The builds table exposes the other measured
overlay sources rather than treating them as distinct executables.

On Marceline-dev use the installed registry
`/workspace/ivanka-version-publication-registry`. Register an immutable
source with its exact SHA256 before launch:

```sh
python -m benchmarks.assembler_bench.version_publication register selected SPEC SHA256 --preferred
python -m benchmarks.assembler_bench.version_publication register overlay CAMPAIGN_MANIFEST SHA256
python -m benchmarks.assembler_bench.version_publication register physical-pair REVIEWED_REPORT SHA256 --baseline FROZEN_MATRIX --baseline-sha256 MATRIX_SHA256 --preferred
```

Selected readback and overlay campaign registration are automatic in the
current CLI. `--preferred` identifies an established measured image eligible
for automatic selection; experimental overlays never become defaults.
The private registry retains the exact registered source-manifest bytes in
`source-specs/<sha256>.json` before publishing a request. The collector also
archives still-present manifests from older requests. If the original path
is absent, only an exact digest-verified private copy may substitute for
that manifest; an existing changed or symlinked source is still rejected.
This is metadata retention, not a measurement backup: all referenced
plans, baseline matrices, terminal receipts and scientific outputs must
still be available and independently verified. A lost dependency cannot
be reconstructed from a published score or a manifest alone.

A separate opt-in metadata preservation command can copy still-present,
explicitly pinned small JSON planning/manifest dependencies into the private
`metadata-dependencies/<sha256>.json` directory. It defaults to a read-only
inventory:
```sh
python -m benchmarks.assembler_bench.version_metadata_archive --registry "$REGISTRY"
```
`--apply` is required to create copies. Its default new-byte budget
is 64 MiB per invocation and each document is limited to 16 MiB. Copies are
content addressed, verified, deduplicated and never overwrite a conflicting
archive. Executable files, raw inputs, measured outputs and directory trees
are not copied. This is **preservation only**: the collector does not use
these copies as substitute paths, and the command does not authorize replay,
source deletion, or any qualification claim.

The collector re-verifies terminal evidence, preserves prior observations,
logs failures independently, and writes atomically. All updated collectors,
including targeted collections, serialize the ready-record read/merge/write
transaction using the registry's stable `.ready-merge.lock` inode. Source
verification stays outside this critical section. Do not remove or replace
the lock, and do not run a legacy writer concurrently during deployment.
New requests without a ready record precede rescans.
New request and ready-record replacements sync the file and its containing
directory before reporting success. A directory-sync error after replacement
is an uncertain durable commit, not a rollback or proof of missing evidence.
 A bounded, in-memory alignment replay cache
keys only the exact ordered DNA strings and reference panel; it does not
cache evidence verification, file hashes, terminal acceptance, or metrics
from a receipt. Each sweep discards the cache. The existing signed
data-branch transaction includes the verified inventory before signing.
Repeated observations retain their own receipt digests; the first verified
observation is the comparison value, other attempts remain evidence.
Unknown sources must receive a source-specific verifier rather than a raw
JSON import. PX current and previous versions already have their own receipt
verification path.

Agents must verify actual signed publication, not just registration or local
collection. Include request ID, source/image or mounted artifact, case count,
and the verified branch SHA in completion reports. A missing measurement
stays missing. Separate input fingerprints for calibrated replacements
prevent pairing with original reads. Covered, uncovered, runtime and RAM
metrics appear only when their exact evidence supports them. Native-only
outputs are not substituted for integrated MiCall measurements.

The UI permits selecting any nonempty set of versions independently; the
comparison state is in the URL. It selects the newest preferred measured
version per assembler and component cohort by default. Historical Git
descriptions are displayed where available, otherwise an exact commit
abbreviation (or receipt identity) identifies the version. For dynamic
comparison subsets where no signed all-real-exponent proof exists, the
browser uses actual paired differences and reports a conservative observed
verdict, not an invented complete-cohort proof.

Only the newest published actual image of an assembler has its plain name in
comparisons; older images and development overlays have a version suffix even
when selected alone. Naming uses the entire published inventory (not the
selected subset or cohort). The Assembler builds table always uses plain
assembler names, with commits and image IDs in separate columns.

A standalone armed frozen original-rival calibration may use
`scripts/core_parallel_campaign.py --register-calibration-version` alongside
the explicit calibration plan and rival pins. The launcher archives an
immutable source registration before issuing any grant. Collection replays
the campaign and plan pins, input hashes, terminal receipts, actual guarded
invocation and retained outputs using the calibration readback verifier.
Pending, deferred and unsealed attempts do not become numeric observations.
Calibrated variants keep their separate input fingerprints, never qualify the
original cohort by substitution, and are not automatic defaults. Check-only
campaigns are not registered as measured sources. A missing registry or a
registration refusal stops this opt-in launcher before it submits workers.

For a preregistered frozen original-rival campaign the current launcher also
checks the historical global parallel-grant directory and creates the new
grant under the same slot lock used for consumption. A prior grant for the
same named case and rival (or an ambiguous grant for that frozen image/source)
blocks reissuance even after expiry, on a different plan, or with a different
owner. This conservatively protects ambiguous attempts, not just successful
measurements. It does not infer that a grant actually spawned. In this mode
automatic capacity-refusal reissuance is forbidden; any repeat requires a
separate reviewed recovery decision. Legacy routes remain unchanged apart
from serialization of new grant writes. Older running launchers do not
participate in the new issuance check; coordinate on the board and use
the updated launcher for new preregistered campaigns.

An ordinary registered candidate campaign also observes existing shared
STOP and P1 boundary markers before issuing its grant. If a marker is
present, it reports `pregrant_capacity_deferred` with the observed marker
name and leaves the suffix unlaunched. It neither waits nor retries
automatically, removes a marker, or changes the actual guard decision.
A race after this observation still uses the unchanged armed-runner
admission and evidence rules.

For registered calibration only, `--pregrant-wait-seconds N` optionally
waits at most N seconds before the first grant (default zero: one check).
The existing advisory capacity hint checks the shared STOP and P1 boundary
markers and occupied core slots. If unavailable at the deadline, the
launcher returns `pregrant_capacity_deferred` without creating a grant
or armed request. Remaining suffix cases are not submitted after this
deferral. The runner, receipt and calibration plan hashes are rechecked
after the wait. This check is not a resource reservation; the actual
armed runner may still refuse after a grant, and the single-issuance
rule remains binding. Neither automatic reissue nor changing admission
thresholds is permitted. An earlier registration without an issued grant
is pending, not a terminal measurement.

An ordinary armed campaign over one exact previously measured Ivanka
integrated image can register itself before launch with
`scripts/core_parallel_campaign.py --retained-image` (the image must already
have a published measurement). The equivalent standalone command is:

```sh
python -m benchmarks.assembler_bench.version_publication register-core-campaign --campaign CAMPAIGN_ROOT
```

Registration happens immediately after `campaign.json` is written and before
any grant; a check-only campaign (without `--armed`) is never registered.
The explicit roster must contain only original canonical physical
(`physical-canary-RNNN`) or synthetic cohort cases, and the campaign must be
ordinary (no calibration plan or rival). Collection reads the expected
`<campaign>/<case>/result` paths and accepts only sealed terminal receipts;
after a verified prelaunch refusal of that base attempt, one sealed
synthetic `retry-NNNN/result` is accepted instead, with ambiguous multiple
retries left for reconciliation.
physical scores and diagnostics come from the actual verified output, while
synthetic arms reuse the existing sealed readback plus covered/uncovered
rescore, raw and mixture publication. Covered and uncovered scores stay
distinct, failures remain failure rows, pending cases stay unpublished, and
prelaunch refusals are never turned into observations. No new scheduler or
capacity threshold is introduced, and registration alone authorizes no
launch.
