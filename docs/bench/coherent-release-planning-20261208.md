# Coherent release: fresh campaign preparation

The December 8 release milestone requires one identical integrated candidate
image for the 198 physical P0 and 464 selected synthetic P1 cases. A native
binary match, a historical P0 pass, or an incomplete selection does not
qualify the release.

`scripts/p0_p1_fresh_release_plan.py` is **preparation only**. It replays
the exact pinned completed selection, original and replacement admission
witnesses, and execution inventory; verifies the source-specific portable
artifact and actual guarded copy-overlay postbuild receipt; and verifies
the canonical physical roster and distinct input fingerprints. Only
after those checks does it create a fresh directory with a physical
descriptor, selected readback spec, and candidate/rival lane plans.
The physical descriptor has priority 0 and one slot; the synthetic lanes
each request one shared-pool slot. It does not register, grant, or launch
a campaign. The ordinary guard and current release priority still apply.

The fresh planner never copies prior candidate results. It preserves
the inventory's independently verified original and replacement rival
results. Pending frozen rival tasks are partitioned using the existing
conservative historical-grant matching rule. A match is a blocker for
owner reconciliation, **not a score or a proven retry**. An unmatched
task is a review candidate only: legacy multi-case grants can require
additional reconciliation, and the observed grant ledger can change.
For fresh frozen-rival lanes, opt-in novelty is checked again under
the existing global slot lock in the actual core launcher. The launcher
registers each calibration campaign and does not use automatic
post-grant retry. Existing lane formats and historical behavior remain
unchanged unless the new explicit novelty policy is enabled.

The currently retained incomplete selection (445 witnessed parents of
464) cannot produce a campaign plan. A read-only December 8 observation
of its pending replacement rival tasks found 238/416 with no matching
singleton grant and 178 with matching issuance. These are not additional
measurements. All 188 matching grants for those 178 pairs were recorded
as consumed; 183 grant-bound evidence roots were absent, five incomplete
and none had a completed controller summary. Do not regenerate their
terminal receipts or relaunch them to fill missingness. The existing
P3 missingness rules and owner-controlled reconciliation apply.

The final coherent qualification is separate from planning and requires
the two sealed readbacks and common candidate identity under the
r >= 1 dominance policy. A plan has no qualification or tag authority.

## Independent P0 preparation

P1 admission must be complete before preparing the combined synthetic lanes,
but it is not a prerequisite for preparing P0 for the same exact release
candidate. Once a real verified guarded COPY postbuild receipt exists:

```sh
PYTHONPATH=.:benchmarks python scripts/p0_p1_fresh_release_plan.py \
  --physical-only --receipt /absolute/receipt.json \
  --receipt-sha256 RECEIPT_SHA256 --owner UNIQUE_OWNER \
  --out /absolute/new-physical-plan-directory
```

This verifies the same source-specific candidate contract and pinned 198-case
physical specification, then writes only `physical-campaign-plan.json`.
The intended campaign directory does not exist yet. The descriptor is not
a grant or permission to execute. The live guard is still authoritative
for every arm; no physical execution or pass is implied.

When subsequently preparing the complete combined plan, explicitly provide
`--prior-physical-plan /absolute/physical-campaign-plan.json` and
`--prior-physical-plan-sha256 EXACT_SHA256`. This retains the earlier
physical owner, campaign output and source/image/receipt/launcher identity
without creating a second physical lane. The earlier descriptor and its
evidence are not edited; a separate combined output directory is required.
If an earlier physical plan or campaign exists, do not omit these flags
and create a fresh one. This is explicit identity binding, not automatic
discovery or automatic resumption of earlier work.

A read-only recheck of the canonical physical inputs on December 8 verified
all 396 original FASTQ files (2,287,447,535 bytes) against the canonical
physical specification and frozen matrix fingerprints. No copies or
assemblies were produced. The result is retained at
`/workspace/ivanka-continuation-20261208T194919Z/physical-input-readback.json`
(SHA-256 `5febc1aef9c9da25503d9c0b4124738de69bf924b4d1913eaa9904961b82fbe6`).
The real runner must still reverify actual input bytes before execution.
