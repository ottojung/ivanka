# Authenticated live work-graph inputs

The private live query uses the existing benchmark-data publisher's pinned
signer, exact Git ref and snapshot digest checks. It reads the current
published canonical manifest and one explicitly selected integrated image,
never per-case maxima from different Ivanka versions or overlay builds.
The default is the unique newest preferred integrated image in the signed
version inventory. An ambiguous or absent selection is an error; the
operator may inspect a specific published image with `--candidate-identity`.
This does not change main, the publisher, or the measured source.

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
(including alpha/beta/rc number). A signed private attestation may specify
the accepted performance reference. Verify its exact annotated tag,
pinned signer, and unique measured integrated image for the tag source.
A tag without matching published evidence stays unresolved. Do not
select an old comparable tag as if it were the latest. Existing tags
are immutable. The query never creates a tag.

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
  under the pinned benchmark-data signer. A valid signature over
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
| metric | sample, tool, metric, exact value; only supplements an absent value or independently confirms an equal one |
| repeat_noise | axis (ram/instructions), sample, nonnegative verified span |
| tag_baseline | tag (exact annotated performance checkpoint) |

Resolution reasons are `irreducible_assembler_failure` for an actual
failed execution, or `historical_unrecoverable` / `not_applicable`
for an unavailable metric. An unattempted execution cannot be waived.
A failed candidate against a successful rival cannot be waived.

The reader checks the signature, current ref/source/image binding,
artifact and receipt digests, supported names, duplicate records, and
metric domain/conflicts. All artifacts in a bundle are validated before
any of its facts are accepted. Trust in the semantic attestation is
trust in the pinned verifier/signer: a hash alone does not prove the
underlying claim. **Do not sign an agent's assertion or an unchecked
report.** The producer must run the existing independent admission,
source/receipt, calibration or certificate verifier appropriate to the
record; record actual evidence and preserve its bytes.

The live reader is implemented and tested. Deployment of the private
attestation producers, coverage of missing metrics and verification of
complete release certificates remain the EvidenceAdapter task. Missing
or invalid private attestations stay absent and appear in the graph
provenance/errors. The output is not itself a release certificate.
Manual panel and fact flags exist only for provisional experiments and
are refused in live mode. No signature key, benchmark results, or
private attestations belong in the source repository.
