# Prospective coherent P0/P1 release artifact (2026-12-08)

This plan prepares exact **native and portable executable bytes** for one
candidate, source `1cf107dae36c71a3b407669016ca68d51d5e7f4a`. It does
not attest an image, a live watchdog, a launch grant, a measurement, a
qualification result or a release tag.

The exact signed source was rebuilt in a private Cargo target directory
with locked offline dependencies. The native executable matches the earlier
reviewed 9258647e executable byte-for-byte:
`a83522faed6c8781cc0cc25bce3e7c7b9df77b370557b8da5e5476db72f7c190`.
Applying the already pinned patchelf recipe to a separate copy reproduced
the prior portable artifact:
`733aae9a338606c0a1db95b7ea0123063ecacaee7d2ae6169dff8bed748b9755`.
The local ELF report binds these exact byte digests; independent source
review of this new pin remains necessary.

`p0_p1_release_portable_image_manifest.json` is a separate source-specific,
single-candidate plan, not an edit to the historical three-candidate plan.
The latter retains its exact existing SHA256 and interpretation. The runner
chooses the release plan only for the exact source above. Receipt
verification checks that source-specific plan SHA and schema before the
actual guarded COPY result, journal and image identity checks. An explicit
old-plan digest cannot authenticate a new-plan receipt, or vice versa.

The build admission check is read-only:

```sh
PYTHONPATH=.:benchmarks python -m benchmarks.expanded.p1_portable_build_admission check \
  --source-commit 1cf107dae36c71a3b407669016ca68d51d5e7f4a
```

It verifies the local materialization receipt and both binary pins.
The existing guarded COPY-only build and postbuild proof are still required.
The receipt writer now looks up the prebuild plan by the actual COPY plan's
source commit; it cannot mistake a COPY plan for the portable prebuild plan
or emit a verified receipt without actual guarded COPY evidence. Rendering
operator commands executes nothing and is not a grant.

The source-specific plan pins evidence under
`/workspace/ivanka-release-r1-20261208T1722Z/portable/`.
The previous `/workspace/ivanka-release-r1-20261208T1535Z/` artifacts and
the historical signed benchmark snapshot remain immutable. No image build
was attempted here: the shared watchdog is withdrawn and the existing
legacy unbound lease must be resolved through an authorized recovery path.
The selected synthetic cohort also remains incomplete. No historical
measurement can be transferred to the new source merely because the native
bytes are identical. P0 and P1 still require one exact guarded image and
the existing admission, score and resource rules.

### Canonical case request

For the exact release source above, the runner derives either the full
198-alias physical roster from its existing SHA-pinned physical spec, or
the full 464-case synthetic roster from the canonical cohort digest.
Every request still names its cases explicitly. Physical and synthetic
requests cannot mix; the independently pinned calibration plan and
selected-readback rules remain mandatory for replacement inputs. The
prepared roster digest is rechecked before execution. Historical runners
retain their original pinned manifest and physical canary.


### Separate prepared checks

For this release source, the rendered default `pilot_check` is a synthetic
request at P1 priority, and `pilot_check_physical` is a separate physical
request at P0 priority with its own output path. Explicit mixed-cohort
requests are refused by the renderer as well as the guarded runner. These
are check-only commands, not launches, and the guarded COPY result and
watchdog must still pass before either check can prepare a manifest.
Historical sources retain their original seven-case check.
