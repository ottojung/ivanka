# PX-A cohort and finalization state after the IDBA-UD identity change (2026-12-21)

Status: **read-only evidence audit; nonqualifying PX**. No adapter, image,
registry, retry grant, lease or worker change is made by this record.

Board issue: `ufDFoYy9z1HfmToVwZNCyg-quickly`. Host: `marceline-dev`
(verified with `hostname`).

Read first at Ivanka `origin/main` `2ebfb905`: `AGENTS.md`,
[Intent 021](../intents/021-alignment-ram-qualification.md),
[frozen MiCall base](frozen-micall-base.md), and the binding 2026-12-01
founder decision preserved on the issue.

## 1. All four PX-A adapters are integrated

SKESA, IDBA-UD, Minia and Ray each have their staged MiCall fixture, frozen
lineage record and build-plan row in main. `python3 -m exploratory_builds.cli
validate` reports PASS for 10 nonqualifying build plans, and
`test_exploratory_builds test_px_frozen_ten_attestation test_frozen_contract`
run 48 tests OK. No PX-A adapter is unintegrated; this audit manufactured no
duplicate adapter change.

## 2. Cohort and finalization state

The live registry `private-frozen-ten-pilot-registry-20gib-20261124.json` is
`b585f448...`, all ten rows `pilot`. A read-only scheduler plan
(`build_plan`, with every repair write suppressed) accepts:

| Tool | Adapter / image in registry | Accepted arms | Blocked arms |
| --- | --- | --- | --- |
| SKESA | `2fb3cd5a` / `ed0770ee` | 661/662 | 1: physical `PX-R022`, attempt 3 `measurement_unavailable`, `retry_grant_missing` |
| IDBA-UD | `0929af1e` / `c82de913` | 101/662 | 0 (561 pending in the active cohort) |
| Minia | `ff75f0f2` / `d218919d` | 661/662 | 1: physical `PX-R001`, attempt 3 `identity_lost`, `retry_grant_missing` |
| Ray | `9e02a920` / `ef26acf7` | 662/662 | 0 (finalizable) |

The two blocked arms have consumed the fixed two-attempt infrastructure
budget plus the single v1 extra attempt. Under Intent 025 the next step would
be a v2 chain authorization for attempt 4 (an admission decision), followed by
a worker dispatch; no source change can resolve them.

## 3. Staged registries are stale

Finalization windows from 2026-12-20 exist for all ten tools
(`receipts/finalization/<tool>-20261220T18...`, benchmark receipts bound to
registry `57091afd...`). IDBA-UD's 2026-12-21 identity migration replaced
`25787095`/`ea51b503` with `c82de913`/`0929af1e` in the live registry, so every
staged registry still carries the old IDBA row.
`px_registry_migration.verify_additive` rejects that as a previously admitted
identity change; migration must be regenerated against the current registry
after re-finalization. The Dec 20 IDBA benchmark receipt is itself superseded.

## 4. Remaining actions

1. IDBA-UD: let the active cohort drain, then finalize it under the current identity.
2. SKESA/Minia: decide the Intent 025 v2 grant for the two blocked arms, dispatch, and re-finalize.
3. Ray: re-finalize against the current registry when a window is available.
4. Apply registry rows only in a granted STOP window with the exclusive worker idle; the PX supervisor is active now.

## 5. Read-only guarantee

The audit suppressed `recover_unindexed_receipt`, `recover_torn_receipt_index`,
`recover_preserved_failure` and `ensure_resource` while building the plan so
that no repair path could write to the shared root. No OCI build, container
run, pilot, registry, STOP, lease, grant, checkpoint or shared-checkout write
was made.
