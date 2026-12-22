# Intent 026 — Release certificate and evidence-adapter check

Founder instruction, December 19, 2026 UTC:

> Okay, continue all operations. Do not stop until Ivanka is released.

The work graph ends in two fact nodes whose checks were never written down:
`EvidenceAdapter` (fact `authenticated_adapter_ready`) and `Release` (fact
`current_full_certificate_verified`). `Release` is named `Beta Release`
since Intent 027. This intent defines both, so that an
agent can establish them from public and shared evidence alone, like every
other node ([work plan](../bench/ordered-work-20261121.md), Intent 023). It
adds no qualification, threshold or numerical objective, and it changes no
existing node.

## Evidence adapter

The evidence adapter is the path from the signed benchmark snapshot and the
shared private evidence bundle to the work graph's panel and facts
(`benchmarks.work_evidence.live_context`). `authenticated_adapter_ready` holds
for a candidate when one check report, produced by
`python -m benchmarks.release_certificate adapter`, shows all of:

1. **Signed snapshot.** The panel was read from the current benchmark-data
   snapshot through the pinned signer check, and the bundle is bound to that
   snapshot, the candidate source and its image (the binding `load_bundle`
   already enforces).
2. **Locatable evidence.** Every metric, resolution and batch record, and
   every fact record that names a file, refers to an absolute path that
   exists, so any agent can replay it.
3. **Candidate evidence complete.** No evidence obligation of the candidate
   itself is pending. Rival obligations belong to P5.
4. **Deterministic query.** Two independent queries over the same snapshot
   and bundle give byte-identical results.

The fact record is `{"kind": "fact", "name": "authenticated_adapter_ready",
"verified": true, "evidence": <absolute path of the check report>}`.

## Release certificate

A release certificate (`ivanka.release-certificate.v1`) binds one signed,
annotated version tag to everything the release claims:

- the tag, its target commit, and the exact measured assembler source and
  frozen-MiCall image the signed tag message names (the binding the
  performance-tag reader already verifies);
- the signed benchmark snapshot and `main` head the query read;
- the SHA-256 of the evidence bundle, taken over its records without the
  release fact itself, so that adding the fact does not change it;
- the SHA-256 of the full work-graph result, without the `Beta Release` node;
- the names of every node `Beta Release` depends on, directly or through
  ancestors, each of which is done in that result;
- the GitHub check runs on the tag target, all completed and none failed
  (deployment readiness: the tagged tree builds and passes its tests).

`python -m benchmarks.release_certificate build --tag <tag>` writes a
certificate only when all of the above hold; it fails closed otherwise.
`verify <certificate>` rebuilds it from the same tag, snapshot and bundle and
requires every field to be equal. The verification report is the evidence of
the fact record `current_full_certificate_verified`. A later snapshot, a new
evidence record or a moved tag makes the old certificate fail verification,
and `Beta Release` reopens, as every node in the graph reopens on new evidence.

## What does not change

- The certificate is not a new gate: it records that the existing gates are
  done on one coherent candidate and tag.
- Tags stay signed by the pinned key; the certificate tool never creates or
  moves a tag and never writes Git state.
- Historical tags and their scopes stay as they are.
