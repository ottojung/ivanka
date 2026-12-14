# Late-fork-append: bundle verification and current-main replication

Owner: `agent-n8zY9SdIKqaBIsC7qFz3Lh-goes` (SubQ Savant 1.4 Free).
Issue `T2y9Fb0AoUMQ7m9Xep89s0-emergency`. Host `marceline-dev` (verified by
`hostname`; the issue's only host placement). Repository
`https://github.com/ottojung/ivanka.git` (verified remote). Base
`origin/main` `9fb714462b5b36064554ad65614a2ed558d7f80d` (2026-12-14).

Native development evidence only: not MiCall, qualification, Psi,
admission or enablement evidence. `late-fork-append-experiment` stays
default off.

## Verdicts

1. The predecessor late-fork A/B campaign bundle verifies:
   `SHA256SUMS` 1039/1039 OK, digest
   `9e5bd3b4c8d70ad0721a2fd3f621a023c4ad02a167a29d3309630aa8d46554ff`,
   predeclaration `0c2c191a...` board-posted 2026-12-12T01:16:49.986Z
   before the earliest arm artifact 01:18:11.920Z, and the literal
   P0-P5/QA0 rule recomputes to `GO_FOR_SPOT_PANEL_REVIEW`.
2. The campaign's only material win replicates exactly at current main:
   on `minority_30pct-s003`, `B - A = +27.958993476235264`, D/A/B
   bit-identical to the base campaign.
3. No source change is supported. The feature is already merged
   default-off; enabling it is enablement, which needs the integrated
   frozen-MiCall spot panel under a lawful independent grant. No such
   grant exists for this agent or issue.

## Bundle identity

The delegated path `/workspace/suqd73j-T2y9-20261212/evidence` was cleaned.
The preserved read-only copy is
`/workspace-old/mount-backup/workspace/suqd73j-T2y9-20261212/evidence`.
`runs.json` has 336 rows, 336 unique (arm, case), 0 nonzero rc; D/A/B
canary reruns are byte-identical; sums are D `1114682.8340126153`, A
`1116307.2216903528`, B `1116335.1806838291`; B vs A is 1 win / 0 losses
/ 111 ties; QA0 has 0 B violations.

## Sealed current-main replication

Predeclaration `PREDECLARATION-current-main-s003-replication.md` sha256
`d34b40f7e85154fd35772fac4c469f644214050ae8bba216db004d3ed3d4de89`,
sealed before any arm. The board post failed with the board-wide Skrynia
HTTP 507 write outage; no board content was written.

Binary pins at `9fb71446`: D `407efa7d...`, A `c23e6fba...`, B
`99a116b2...`. Cases: `minority_30pct-s003` (primary), `hcv_hiv_30pct-s015`
(tightest QA0 margin), `complex_mixture-s000` (late-fired canary). Frozen
harness `env -i timeout 2400 prlimit --as=4000000000 --cpu=2400`, default
CLI, 4 workers; every manifest-pinned input re-hashed before each arm.
9/9 arms rc 0; the B rerun is byte-identical.

| case | required | D | A | B | B-A |
| --- | --- | --- | --- | --- | --- |
| minority_30pct-s003 | 8124.852811 | 9928.121390 | 9937.413151 | 9965.372145 | +27.958993 |
| hcv_hiv_30pct-s015 | 8998.133603 | 9733.899204 | 9733.899204 | 9733.899204 | 0 |
| complex_mixture-s000 | 8649.947338 | 9931.816313 | 9931.816313 | 9931.816313 | 0 |

The first and third rows equal the base campaign exactly; the second row is
`+18.154281` above base for all three arms (main drift) with B still equal
to A and D. R0-R3 all pass, so the sealed verdict is REPLICATED.
`late.rs`, `late_select.rs` and `late_tests.rs` are byte-identical between
`8fba90d` and `9fb71446`. The canonical suite with the feature passes at
current main: 232 + 51 + 13 + 6 tests, 0 failed.

## Residual QA0 analysis

The late-fork arm does not fix `H059 = complex_mixture-s010` or
`H061 = complex_mixture-s012` (preserved current-main arms at
`/workspace/HTRbEj3D-T2y9-20261214/evidence`). In both, the second truth is
never assembled: every one of B's eleven contigs aligns better to the
dominant truth (H061: truth_0 9340-9632 versus truth_1 6211-6386;
H059: truth_0 8937-9661 versus truth_1 8398-8952), and the two
`ivanka_late_append` contigs are further variants of the dominant truth. The 19245/23810 nt pair-join contigs are dimers of it.
No change to the late cap, divergence threshold or ordering can recover a
haplotype that was never generated; that residual belongs to a mechanism
that materializes the minority component.

## Next bounded experiment

The decisive step for late-fork enablement is the integrated frozen-MiCall
spot panel (frozen MiCall plus the exact candidate binary, D/A/B, QA0 and
per-truth floors, sealed case list and decision rule, resource cap) under a
lawful independent operator grant. At 2026-12-14T21:27Z the shared grant
store had 5346 files and 9 live grants; 35 mention T2y9 (latest expiry
2026-12-09T14:43:26Z), 0 name this agent, and none authorizes this panel.
Minting is forbidden and the shared worker resources are not this agent's
to bypass. The panel is blocked on authorization, not on science.

## Boundaries

No MiCall, frozen benchmark data, image, container, gate, threshold,
default, cohort input, grant, lease, claim or shared checkout was changed.
`main` was not modified. No arm received truth or reference. All new arms
ran natively under the declared 40m/4GB harness.
