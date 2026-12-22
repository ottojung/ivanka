# PX synthetic-case selection for a fully measured tool

Status: **decision request, not a decision.** This document and the
`synthetic_case_selection` plan field on the accompanying branch are a
proposal. No committed plan opts in, the default behavior is unchanged, and
nothing here grants admission, promotion or a registry migration.

Issue: `OHrwMcIaEYpYiKgEcvVZra-bases` (PX-B, nonqualifying).
Parent owner: `V9roZ0y80gjXs7WrOCgNbH-moral`.

## Observed facts (marceline-dev, 2026-12-22)

The live PX receipt index at `/workspace/ivanka-exploratory-ten-20261121`
was sha256 `fd8631e5…` with 6266 entries at 15:02Z. Every PX tool has all
662 canonical cases indexed except IDBA-UD (308, the separate R040
history). Tadpole and Unicycler therefore have a receipt for **every**
physical and synthetic case:

| tool | cohort | success | failure | attempt files |
|---|---|---|---|---|
| tadpole | physical | 186 | 12 | 15 |
| tadpole | synthetic | 454 | 10 | 51 |
| unicycler | physical | 150 | 48 | 67 |
| unicycler | synthetic | 440 | 24 | 77 |

Every counted receipt matched its index digest. The canary selector on
the current main therefore reports:

- Tadpole: physical `PX-R038`, then
  `CanaryError: no untouched synthetic case for tadpole`;
- Unicycler: physical `PX-R001`, then the same refusal (and its canary
  image `865b3924…` is absent from the store; the Tadpole canary image
  `cf915c1e…` is present).

The contract is enforced in two places:

1. `assembler_bench.px_canary._untouched_case` requires no indexed
   receipt, no receipt file and no attempt file. A dedicated test,
   `test_untouched_case_fails_closed_when_every_case_is_measured`, states
   that the contract "must refuse rather than reuse a measured receipt or
   a retry history for a canary".
2. `assembler_bench.px_candidate_pilots.bind_case` requires a synthetic
   pilot record whose `selection` is `first_untouched_synthetic`.

A canary is not a pilot record: its receipts live in the `--results`
directory, and the bounded launcher writes only identity-named run
receipts, leases and its own cleanup proof. A canary on an already
measured case does not rewrite the case receipt, the receipt index or the
attempt history (the admission test on this branch asserts that). The
pilot path is different: receipt identity is `tool-cohort-alias`, and
`_record_outcome` refuses to recompute a terminal arm, so a replacement
image cannot be piloted on an already measured case without a namespace
change.

## Options

- **A - keep the contract and waive the synthetic canary.** No code. Honest
  if the point of the canary is a genuinely fresh case; the issue's
  synthetic canary is then unachievable for a fully measured tool.
- **B - canary-only deterministic reuse (this branch).** An explicit plan
  field `synthetic_case_selection: "canonical_reuse"` reuses the first
  canonical synthetic case in source-identity order and records its prior
  receipt digest, outcome, image and attempt names. Selection never reads
  an outcome, score or truth. It satisfies the canary requirement without
  touching pilot or migration evidence.
- **C - reuse for canary and pilot.** Also changes `px_candidate_pilots`
  and the receipt identity/namespace; otherwise the pilot receipt collides
  with the existing terminal one. This changes what a synthetic pilot
  measurement means and is a founder-level contract change.
- **D - per-image receipt namespace.** Extend receipt identity with the
  image so one case can carry a pilot per image. Broad scheduler, index,
  publication and migration change; also founder-level.
- **E - extend the synthetic cohort.** New cases would make the untouched
  rule work again, but the 464-case synthetic cohort and its results are
  frozen evidence; a cohort change is founder-owned.

## Recommendation

Approve **B** only if the canary is meant as an execution smoke test of the
replacement image; it changes no qualification result and no pilot or
migration evidence. Keep the pilot/migration contract at A until the
founder decides C, D or E, because those change the meaning of a synthetic
measurement. If the canary must prove a fresh case, choose A and record
that the synthetic canary is not achievable for a fully measured tool.

## Prototype on this branch

`work/pxb-synthetic-contract-options-20261222` adds the optional plan
field, validates it in `load_plan`, threads it through `check` and
`admission`, and records the prior measurement. The default remains
`first_untouched`; no plan in the tree opts in. Focused validation:
`test_px_canary` 49/49, plus `test_exploratory_builds`,
`test_px_frozen_ten_attestation`, `test_container_image_identity` and
`test_tadpole_donor_preflight` (69/69 together), ruff clean on the project
selector and `git diff --check` clean.

A read-only `px_canary check` with proposed plans carrying the field (not
committed) selected:

- Tadpole, with the store check: image identity verified, physical
  `PX-R038`, synthetic `PX-H001` with prior receipt `5c952f25…` (success
  on image `c736c0c3…`, two prior attempts);
- Unicycler, without the store check because its attested image is absent:
  physical `PX-R001`, synthetic `PX-H001` with prior receipt `edc8bf8c…`
  (success on image `7eded278…`, no prior attempts).

Both runs took no lock, started no container and wrote no pool state.

## Non-claims

No canary ran. No window, admission receipt or grant exists. No registry,
receipt, index, lineage, canary plan, MiCall or frozen image was changed.
All PX arms remain nonqualifying.
