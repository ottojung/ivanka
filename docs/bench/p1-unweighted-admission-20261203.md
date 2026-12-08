# P1 covered-alignment and synthetic admission implementation plan

Binding policy: [Intent 021](../intents/021-alignment-ram-qualification.md),
founder corrections December 3–4, 2026. P0 remains current; no P0 alignment
floors. This plan is not evidence of an implementation or a phase pass.

The December 4 founder correction reduces admission length from 95% to 90%;
previously witnessed alignments remain eligible. Re-audit previously unwitnessed
original cases before scheduling more calibration. Preserve historical receipts.

## Acceptance predicates

- P0 unchanged: weighted covered score, strict all-r Psi, complete-row RAM.
- P1: existing length-balanced covered alignment C on >=15%-abundant truths,
  unweighted by UM or M. Strict Psi > 0 for every real r >= 0 on differences
  C(Ivanka,S)-C(rival,S), separately against each of the six original rivals.
  Retain RAM floor/dominance, failure and provenance rules. Require Ivanka
  >=90% of best observed qualifying rival combined covered C per sample.
  No worst-rival or individual-truth floor. Missing UM cannot block P1.
- Synthetic admission: existential over exactly the original seven and ten
  registered PX assemblers, never remap. One assembler must witness both
  >=90% reconstructed truth length and >=50% nucleotide identity on the same
  covered MAX alignment for each generating truth independently, including
  minority truths; no averaging, cross-assembler pooling, gap padding or
  inferred coverage. See Intent 021 for the exact operational definition.
  Admission is not an additional Ivanka optimization metric. The >=9000
  covered-score threshold is obsolete.

## Work packages

1. Implement a source-bound admission scorer with explicit aligned called
   positions, matches and columns; retain alignment evidence and immutable
   input/truth/output/image identities. Verify the 17-tool roster exactly
   against the PX registry. Do not alter MiCall or feed truth to assembly.
2. Rescore all retained original-seven and PX covered outputs where available
   on the same exact synthetic inputs. Join only matching sample identities
   and source-attested terminal outcomes. Report witnessed, unwitnessed,
   missing and invalid evidence independently. Do not treat missing PX as
   negative evidence or as a pass; one valid witness suffices.
3. Re-audit historical calibration receipts against the new predicate; keep
   old measurements and plans immutable as historical. Replace only
   unwitnessed cases using versioned, independently validated candidates,
   preserving hard families and mixture composition; retain truth/recipe and
   parent hashes. Prefer existing evidence over reruns. Never mark a candidate
   admitted from nominal depth or aggregate alignment score.
4. Split private P0/P1 gate paths: unweighted P1 comparison with covered
   origin and provenance checks and multi-truth arithmetic (minimum_ratio=0), with the explicit combined-score 90% floor,
   not the historical mode that reintroduces the worst-rival and per-truth floors. Supply independent
   admission witnesses outside the seven-tool qualifying matrix. Fail closed
   for any missing case witness. Update guarded readback, calibration and
   status/report paths; keep P0 and RAM code/results intact.
5. Regression tests: exact 90%/50% inclusivity; gap/unknown/repeated-fragment
   padding fails; one assembler must witness every truth; PX can admit but
   cannot alter Psi/RAM rivals; remap cannot admit; low-abundance truths
   included in admission only; missing UM does not affect P1; no hidden old
   9000 or worst-rival/per-truth floor; 90% combined floor exact boundary and failure; strict all-r (not sampled finite-r);
   mixed input/image/score origins rejected. Use existing canonical CI suites.
6. Independently verify full cohort and publish neutral diagnostics with
   both admission evidence and covered alignment; no private pass labels
   in public Assembler Bench. Existing physical metric remains available.
   Start actual synthetic admission calibration and witness acquisition now;
   P1 qualification remains downstream of a verified P0 numerical pass.

PX must continue unattended under the shared resource pool throughout.
Staff calibration/gate work independently of P0, preserve genuine results,
and share execution capacity with ongoing physical and PX campaigns. Do not
claim P1 qualification prematurely.

### 2026-12-04: frozen PX images for calibration-only admission

The calibration comparator route now recognizes a separately pinned PX image
attestation. Nine existing PX images have exact registry, receipt, native
source, adapter, image-label and store identity evidence. Unicycler retains
both the source-bound manifest digest and the independently resolved local
image ID; they are not interchangeable. The attestation digest is
`3d6fb4ad3b5bddc8badedc2a0c73cd0b826fc159e1c6f3b219cd3f3a2e8f7848`.
SAVAGE's historical image label does not match its roster identifier; this
route does not authorize a SAVAGE-specific calibration. Its existing ordinary
PX results remain eligible under the unchanged admission policy.

The route requires an explicit calibrated-input plan and exact source/image
pins. Independent readback rebinds the archived attestation and checks the
entire prepared image contract before re-evaluating the retained output.
Selection preserves the PX identity alongside its qualifying truth evidence.
Neither original-seven qualification nor ordinary PX publication changes.

### Durable canonical frozen-rival calibration entrypoint

The temporary full-roster comparator wrappers are no longer required for a
new original-rival P1 calibration request. Use
`scripts/p1_frozen_calibration_runner.py` from an exact clean, independently
reviewed signed repository checkout as the SHA-pinned runner passed to
`scripts/core_parallel_campaign.py`. It selects the canonical calibration
roster from the existing pinned `cohort.json` bytes. The 464 parent IDs,
cohort digest and derived manifest digest are independent of scores and
replacement proposals. The historical pilot manifest and its pin remain
unchanged.

This narrow entrypoint requires a single explicit calibrated case, P1
parallel priority, one of the six frozen original rivals (not Ivanka or
remap), the exact calibration plan and frozen comparator attestation.
Candidate post-build receipts are forbidden. The bounded runner checks
the final parsed arguments, not the first occurrence of a command-line
flag, and rebinds the roster before consuming the operator slot. Existing
guard/source pins, original frozen inputs, image labels, resource pool,
watchdog, slot consumption, retention and independent readback all still
apply. The entrypoint issues no grant by itself.

Example check-only invocation (the source/image and plan must be the
actual reviewed request; the output must be fresh):

    PYTHONPATH=.:benchmarks python3 scripts/core_parallel_campaign.py \
      --runner "$PWD/scripts/p1_frozen_calibration_runner.py" \
      --runner-sha256 "$(sha256sum scripts/p1_frozen_calibration_runner.py | cut -d' ' -f1)" \
      --image "$FROZEN_IMAGE" --commit "$FROZEN_SOURCE" \
      --receipt "$FROZEN_ATTESTATION" --receipt-sha256 "$ATTESTATION_PIN" \
      --calibration-plan "$PLAN" --calibration-plan-sha256 "$PLAN_PIN" \
      --calibration-rival haploflow --cases "$ONE_CASE" \
      --priority 1 --slots 1 --owner "$UNIQUE_OWNER" --out "$CHECK_ROOT"

Without `--armed`, only the check and prepared manifest are written. A
successful check is not a capacity reservation or authorization. Before
an armed execution, independently review the exact runner source and
the target, confirm the case/rival has no prior ambiguous issued arm,
and use the existing operator-approved parallel launcher with its fresh
exact grant and evidence root. Never substitute this entrypoint for a
lost historical runner when authenticating an old receipt; that receipt's
original hash remains binding.

December 8 UTC check-only conformance: the pinned canonical roster
digest is `6a6ee474ea8f09ac37c53e0944031ec4f009c1f4c30edc825dd0d8576da33cc3`,
matching the earlier isolated comparator wrapper. An explicit never-issued
Haploflow calibration request (hcv_hiv_30pct-s001-bg180) produced a
prepared manifest with no spawn, no operator grant and no qualification
claim. This is preparation evidence, not a witnessed reconstruction.
