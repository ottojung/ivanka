# P1 synthetic cohort reconciliation, 2026-12-11

Issue `uXqQqZcuAoj6zJhrFuRPO8-resident`. This note records admission evidence
only: no cohort is adopted, no P1 pass is claimed, and no gate, roster, floor or
metric is changed. P0 remains the stated priority.

## Result

The reconstructable synthetic cohort is **459/464** (368 original witnesses +
91 replacement witnesses + 5 outstanding), rebuilt under the predeclared
selection rules (minimum witnessed background depth, original cases preserved,
no score-based choice). It extends the verified 457/464 checkpoint with two
newly sealed Haploflow bg240 witnesses:

| parent | witness | depth | per-truth admission (called/length, matches/columns) |
| --- | --- | --- | --- |
| `hcv_hiv_30pct-s012` | `hcv_hiv_30pct-s012-bg240` | 240 | truth 0: 9565/9646, 9565/9646; truth 1: 9032/9704, 9023/9704 |
| `hcv_hiv_30pct-s013` | `hcv_hiv_30pct-s013-bg240` | 240 | truth 0: 9568/9646, 9568/9646; truth 1: 8976/9648, 8964/9648 |

The predicate is `truth_global_covered_max_called_length_identity_v1`: one
covered consensus alignment per generating truth, called >= 90% of truth
length and 2*matches >= alignment columns, roster of 17 assemblers without
remap. Both witnesses were independently re-assessed from the sealed terminal
outputs and exact hidden truth.

## Remaining gaps

Five parents stay outstanding: `hcv_hiv_15pct-s004` (Ivanka bg240 arm
succeeded but truth 1 is unreconstructed; an earlier Haploflow arm failed),
`hcv_hiv_15pct-s012` (Haploflow bg240 succeeded but truth 1 is
unreconstructed), and `hcv_hiv_15pct-s007`, `hcv_hiv_30pct-s009`,
`hcv_hiv_30pct-s014` (their witness terminal trees were retired; exact bg180
prepared inputs remain). A fresh digest scan of 7402 retained
`terminal_evidence.json` files found no copy of the four retired terminal
digests.

## Rivals, reliability and regret

The selection inventory has 60 verified replacement-rival terminals and 486
pending. The signed reliability join is unchanged from the verified
predecessor audit: 375 W>0.9, 73 W<=0.9, 16 unknown low_depth, with no founder
policy for the low/unknown rows. The historical signed useful reconstruction
regret metric was superseded by the 2026-12-03 founder decision
(`4WYUB3pvaI8OCoWtW1F6MC-haired`, "Do not restore regret") and current
publication code removes `useful_reconstruction_regret` from incoming
snapshots. Numerical P1 under the current qualification algebra is therefore
not demonstrated.

## Artifact pins

Durable artifact `/workspace/uqxq-resident-20261211-Hy1YI0Kh`:

- selection `fcefd9bd4c87d67ebf2171785bf977f8dffcd8072906f570100bfd88315fef65`
- MANIFEST.json `060f132a9983fe835510c2eaeba0282cc990838d54b756fee5781c41550a0853`
- provenance `59425c5e11fc1f0d7c4f37d8c091305a2f020465214d27e1783e0d8c466390f8`
- audit `91186b965d2e3024189d783871b85502e2f63736a7b6e44a737f95fd064d4050`

Validation: manifest invariants pass (464 unique rows, counts 368/91/5); the
provenance verifier passes 464/464 truth panels against the signed original
registry, 368/368 original rows, 91/91 replacement terminals, 16 bg240 + 3
bg180 prepared inputs, 15/15 outstanding parent input files and 60/60 rival
terminals; the selection base and overlay replay and the audit pins pass; a
control rebuild without the two new readbacks reproduces the predecessor
368/89/7 selection row-for-row apart from path-dependent overlay pins.
