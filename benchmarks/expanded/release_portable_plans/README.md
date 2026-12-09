# Additional coherent-candidate portable build plans

Use one JSON file named by the exact 40-character source commit. It has
the same single-candidate schema as the original
`p0_p1_release_portable_image_manifest.json`. Record actual native and
portable artifact paths/digests and the materialization receipt. Keep
each measured source plan immutable: postbuild receipts bind its file
digest. New sources require a new data file, not a new controller branch.

The original release plan and earlier pilot plans retain their historical
pins and replay behavior. A portable plan is preparation only; the
existing COPY build, receipt verification, canonical cohort requests and
ordinary benchmark publication still apply. No image or qualification
claim is made by adding a plan.
