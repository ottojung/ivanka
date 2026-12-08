# Authenticated live work-graph inputs

The private live query uses the existing benchmark-data publisher's pinned
signer, exact Git ref and snapshot digest checks. It reads the current
published canonical manifest and one explicitly selected integrated image,
never per-case maxima from different Ivanka versions or overlay builds.
Display preference is not a qualification choice. The default selects
a jointly evaluated coherent image by measured qualification progress,
preferring the verified incumbent on ties and otherwise using stable
older-source order. If no such image exists, it anchors to the verified
performance checkpoint or established physical evidence and marks the
target provisional. No samples are combined across candidate images.

The query reports every integrated candidate's scoped qualifications,
measurement coverage, additional first attempts, comparable failures and
all matched pairwise descriptions. If cohorts do not overlap, it proposes
a bounded development bridge of up to 36 new attempts. CandidateSelection
is a launch prerequisite for P0/P1; a provisional anchor retains its
local measured pass, but its unfinished campaign cannot launch. Candidate
execution gaps in P5 and EvidenceCollection are explicitly deferred.
See the [work plan](ordered-work-20261121.md) for the bridge protocol
and independent fresh-input generalization audit. A coordinator selects
one exact integrated image for the campaign with the explicit
--candidate-identity option. The query does not allocate workers or
change main, the publisher, or the measured source.

```sh
PYTHONPATH=benchmarks python -m benchmarks.qualification_cli --work
```

An already fetched local snapshot repository can be supplied with
`--snapshot-repository`; its pinned commit must match the current remote
benchmark-data tip. The main and benchmark-data refs are re-read after
the query inputs have been collected. If they changed, retry. The default
remote read uses an isolated temporary bare repository and deletes it on
completion. It does not mutate any live benchmark checkout.

## Public projection

The adapter derives canonical manifest verification, conservative PX
terminal progress, synthetic reliability audit coverage and available
alignment, sampled RAM, reliability and stage-explicit diagnostic values
from the verified snapshot. It uses the covered alignment axis for
physical and single-truth synthetic rows, and the exact bound raw
registry for multi-truth synthetic rows. Missing raw values do not fall
back to final alignment. Replacement variants cannot silently alias the
original published sample IDs. The existing signed publisher's canonical
source/input binding is the trust boundary for public cases.

The adapter does not infer uncovered exact coverage from a generic
coverage metric, uncovered clipping from a mapping metric of unknown
stage, instruction comparability from an unbound public counter, or
exact byte counts from rounded MiB. Such values require private evidence.
It never asserts synthetic admission from the benchmark alignment score,
or interprets a mere failed outcome as irreducible.

The newest annotated semantic version tag is discovered numerically
(including alpha/beta/rc number). Verify its exact annotated tag and
pinned signer. For a signed tag that explicitly names the measured
assembler source and frozen-MiCall image, verify that exact image in
the signed version registry and compare the tagged and measured Git
trees for src, Cargo.toml, Cargo.lock, build.rs, source_lints and tests.
This reconciles documentation-inclusive checkpoints without rerunning
them or pretending the tag target was the measured executable.
Alpha.8 is a physical-only checkpoint: its missing synthetic evidence
stays missing. Compare only measured matched axes and retain current
candidate obligations; never require a historical full-cohort rerun
merely to reconstruct a tag identity. A tag without matching evidence
is explicit TagBaseline work. Do not silently fall back to an older
tag. An explicit tag argument is for inspection; a conflicting signed
private tag assertion is reported, not adopted. Existing tags are
immutable. The query never creates a tag.

## Private evidence envelope

The default private evidence root is
`/workspace/ivanka-work-evidence` (override with
`IVANKA_WORK_EVIDENCE` or `--evidence-root`). It is separate from source,
public data, and the graph's stateless calculation. It contains immutable
verification artifacts, not historical "done" state:

- `current.json`: a manifest of schema
  `ivanka.work-evidence.v1`, fields `main_head` (40-hex),
  `snapshot` (40-hex), `source` (40-hex),
  `identity` (64-hex integrated image), and `artifacts` (list of SHA-256
  digests).
- `current.json.sig`: detached signature of the exact manifest bytes
  under a distinct, administrator-pinned private verifier signer.
  The public benchmark-data publisher key is rejected. A valid signature over
  differently bound or stale evidence is not accepted.
- `objects/<sha256>.json`: an artifact of schema
  `ivanka.work-evidence.artifact.v1` with the same four binding fields,
  `verification: {"receipt_sha256": "<64 hex>"}`, and one of the
  following payloads.
- `receipts/<sha256>.json`: the actual independently verified receipt or
  verifier output, with bytes matching the artifact's receipt digest.

| kind | Payload |
| --- | --- |
| fact | name from the graph's FACTS, verified=true |
| resolution | sample, tool, metric (or execution), reason |
| resolution_batch | metric, reason, members: exact list of {sample, tool} missing-metric obligations |
| metric | sample, tool, metric, exact value; only supplements an absent value or independently confirms an equal one |
| repeat_noise | axis (ram/instructions), sample, nonnegative verified span |
| tag_baseline | tag (exact annotated performance checkpoint) |

Resolution reasons are `irreducible_assembler_failure` for an actual
failed execution, or `historical_unrecoverable` / `not_applicable`
for an unavailable metric. An unattempted execution cannot be waived.
A failed candidate against a successful rival cannot be waived.

A batch shares one independently checked verifier receipt across an exact
enumerated class of absent metrics. For example, inventory all retained
pre-counter receipts and attest the exact sample/tool members for which
instruction counting was unavailable. Preserve the receipt and its digest.
A date cutoff by itself is not evidence. Batch membership must match
currently missing metric obligations in the bound snapshot; duplicate,
measured, unknown or execution members are rejected. The verifier must
confirm each member really has the stated reason. Batch waivers do not
suppress successful candidate measurement obligations in P0–P4.

Live output groups pending obligations by action, metric and status,
with counts by assembler, sample counts and examples. These are proposed
recovery actions, not guessed causes. Use `--details` to retain every
individual pending/resolved row.

The reader checks the signature, current ref/source/image binding,
artifact and receipt digests, supported names, duplicate records, and
metric domain/conflicts. All artifacts in a bundle are validated before
any of its facts are accepted. Trust in the semantic attestation is
trust in the pinned verifier/signer: a hash alone does not prove the
underlying claim. **Do not sign an agent's assertion or an unchecked
report.** The producer must run the existing independent admission,
source/receipt, calibration or certificate verifier appropriate to the
record; record actual evidence and preserve its bytes.

## Separate private trust authority

The live reader requires the administrator-owned
`/etc/ivanka/work-verifier.json` containing the distinct uppercase
40-hex `fingerprint` and an absolute `keyring` path. The public keyring
and configuration, including their ancestor directories, must be
root-owned, nonsymlinked and not group/world-writable. The reader uses
gpgv with an isolated home and only that keyring; there is no
agent-supplied trust pin, default publisher-key fallback, or alternate
CLI/environment trust override. It rejects the public publisher
fingerprint even if it appears in the verifier keyring.

Provisioning must be performed by the host administrator: generate or
import a distinct verifier signing key in a protected account or an
independent signing service, keep the private key and its signing
interface inaccessible to development/publisher agents, and install
only the public key and root-owned trust pin on the benchmark host.
The verifier process must execute the corresponding independent check
before signing, not expose arbitrary signing. Root-owned public pins
do not prove private-key isolation; review the service and account
permissions separately. Until provisioning, private artifacts are
ignored and VerifierTrust is explicitly open. Do not provision a second
secret key under the shared agent/publisher account.

The live reader is implemented and tested. Deployment of the private
attestation producers, coverage of missing metrics and verification of
complete release certificates remain the EvidenceAdapter task. Missing
or invalid private attestations stay absent and appear in the graph
provenance/errors. The output is not itself a release certificate.
Manual panel and fact flags exist only for provisional experiments and
are refused in live mode. No signature key, benchmark results, or
private attestations belong in the source repository.
