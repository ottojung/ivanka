# Overlay-aware admission selection

A development overlay with authentic source-attested frozen-MiCall output
can witness reconstructability. It is not a formal candidate OCI result.
The optional `ivanka.p1.overlay-admission-selection.v2` schema extends an
ordinary pinned v1 selection using explicitly supplied v2 proposal sources.
Existing original and replacement choices are preserved; only previously
outstanding parents may be filled. Among multiple replayed alternatives for
an outstanding parent, select minimum depth and deterministic input/version
identity, not score. The v1 schema and ordinary selection remain unchanged.

Each source specification names an exact proposal digest, retained
publication registry, signed snapshot repository and source repository.
The selector independently reconstructs the ordinary base, replays each
proposal through the guarded development readback, verified frozen-base
attestation, signed snapshot and covered admission assessment, and requires
byte-equivalent logical contents. It verifies the historical Otto-signed
promotion document and exact source commit for the mounted binary. Only the
explicitly reviewed artifact mapping in the selector is supported; other
artifacts need their own reviewed source/build attestation. A signed
historical promotion is not a recovered contemporaneous build receipt.

The overlay witness has separate base image, artifact, source, plan and
diagnostic digests, no substitute OCI image or case-receipt digest. Its
`formal_comparison_eligible` flag is false. Rebuilding the execution
inventory independently replays the selection and verifies the actual
calibration inputs and plan path; it still requires each original rival and
formal candidate on those exact inputs. The selected-evidence audit replays
the covered output again and reports overlay witnesses separately. The
remaining-witness triage accepts the verified selection. Neither v2
selection nor its partial inventory adopts a cohort or permits execution.
Existing fresh-seed and calibration-source generation paths remain v1;
they must not treat v2 as an ordinary image registry.

Example (all source paths and pins must refer to retained authentic inputs):

```sh
python -m benchmarks.expanded.p1_overlay_admission_selection \
  --base-selection /abs/selection-v1.json --base-selection-sha256 "$BASE" \
  --original /abs/original-admission.json \
  --source /abs/proposal-v2.json "$PROPOSAL" /abs/registry /abs/snapshot-repo /abs/source-repo \
  --out /abs/selection-v2.json
```

Use the established selected-execution inventory and partial-evidence audit
commands with the new selection and its exact digest. Preserve the v1
source and all historical execution identities.

December 7 independent replay: the historical 368 original + 66 replacement
+ 30 outstanding v1 selection extends to 368 + 70 + 26. All 70 replacement
witnesses and all 38 retained original-rival terminals replay successfully.
The four newly selected inputs introduce 24 pending original-rival arms;
none is credited by the overlay. Audit exits 2 because selection is still
incomplete. No benchmark rerun, new qualification or cohort adoption.
