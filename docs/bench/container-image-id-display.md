# Container image ID display in the build inventory

The `Assembler builds` table keeps the founder's four columns: Assembler,
Branch, Commit and Container image ID. Its value is the **actual container
image ID**, never a manifest digest relabelled as an ID. The receipt identity
(`image_sha256`) stays in the cell tooltip and in the source evidence; it is
never rewritten, upper-cased or shown as a substitute for the actual ID.

`site/bench/data/container-image-ids.json` is the public-safe identity record:

- `source` is a pinned Podman store inventory. Each entry binds an exact
  receipt digest to one local image ID by exact RepoDigest lookup. Several tags
  of one image may agree; two different IDs for one digest fail closed.
- `identities` is keyed by the **exact receipt string**, not by tool name. A
  tool may carry different identities in different runs, and several tools may
  share one image ID. Attested actual IDs (for example the original seven and
  `micall-remap`) carry their attestation digest or pinned source as evidence.
- `builds` may carry standalone build context for a tool with no measured
  cases. It has no score, timing, outcome or cohort-status field; the site
  marks such a row as build evidence only.

`benchmarks/assembler_bench/container_image_identity.py` validates every
non-null receipt identity in `runs.json` and `history.json` against this record
before the site is built. A missing, ambiguous, rewritten or case-changed
identity stops publication. The verifier reads no live store, service or
registry and introduces no free-space condition.
