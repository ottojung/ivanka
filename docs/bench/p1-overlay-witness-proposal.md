# Published overlay admission review

The admission existential in Intent 021 is separate from P1 comparative
qualification. A developmental frozen-MiCall overlay can be assessed for
reconstructability without treating its mounted binary as an OCI candidate
image or adopting a calibration recipe.

The new read-only command is a **proposal**, not an admission selection,
qualification receipt or execution inventory. It reconstructs the current
pinned selection and then checks the exact publication request, campaign
manifest, signed public snapshot, immutable per-run plan, mounted artifact,
guard closure, calibrated reads, truth identity, covered consensus and
terminal seal. It independently replays the existing admission diagnostic.
It counts distinct outstanding parents, and never displaces an existing
witness. The output explicitly cannot satisfy formal comparison arms.
Historical development receipts and selection files are unchanged.

Example (use actual retained absolute paths and exact hashes):

```sh
python -m benchmarks.expanded.p1_overlay_witness_proposal \
  --selection /abs/partial-selection.json --selection-sha256 "$SELECTION" \
  --original /abs/original-admission.json \
  --registry /abs/registry --request-sha256 "$REQUEST" \
  --snapshot-commit "$SIGNED_SNAPSHOT" --snapshot-repository /abs/repo \
  --out /abs/new-proposal.json
```

A missing source, mutated evidence, missing publication match, or a
different input fails closed. An exact retained publication archive can be
used only when its original campaign manifest is absent. Successful replay
does not approve the proposal. Integrating admission-only overlay witnesses
into selection and independently replaying them at adoption require a
separate reviewed change with a distinct identity schema.

December 7 evidence: campaign request
`85e65d792817654ddffec162fe3926012ee54bcceb96ce15953066c5ad52bf8e`
and signed snapshot `d56a4d99eff80239afcea55f22ccca4bd6a43e8f` yield
four independently replayed passing calibrated cross-virus review candidates.
The existing 368 original + 66 replacement + 30 outstanding inventory is
unchanged; approval could reduce its outstanding count to 26. No new run
was issued.

## Version 2: frozen base identity

The proposal now independently verifies both frozen-seven manifest and
attestation pins, the frozen roster and MiCall baseline/source. The original
assembler installed in the frozen image is explicitly distinct from the
mounted artifact. Every overlay record must use this exact attested base.
Version 1 proposal bytes remain historical and are not rewritten.

For the four December 6 runs, the retained clean source checkout is
`0a8c65dc524a2987502948edfec5d48a3b04b9bc`. The Otto-signed promotion
document at commit `c86b2eaa1edd2f54428924424e30d54115a28b24`
explicitly binds the exact native and sealed artifact digests; both
retained binaries independently match those digests. The retained build
log also exists. This is a retrospective provenance readback of signed
historical evidence, not a newly issued contemporaneous build receipt.
Selection/adoption integration remains separate.
