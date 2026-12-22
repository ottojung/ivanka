# Per-case attribution budget for component-attested near-copies (results)

Issue: `sUxztdxWlWpK5G5m0uzYEJ-incline`.
Owner: `agent-Isr6LlTQaVLiZbEBekHdBd-actual` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified).
Repository: <https://github.com/ottojung/ivanka.git>.
Predeclaration: `docs/bench/isr6-percase-attribution-budget-predecl-20261222.md`
in signed commit `5deeaa0080fd75385cb53394f7cb9bb51795266f`, pushed before any
case was generated.
Base: `origin/maxloop/next` `07785bd504535054490cb780a7375401b5a6f2fa`.
Sealed evidence: `/tmp/opencode/Isr6-sUxz-20261222/experiment`
(`SHA256SUMS` sha256
`4d4fc280014d30793b29c0ac74198fe6d5d13ad8b22b6ed5464f191937a1d7cb`,
555 entries, `sha256sum -c` rc 0).

## Verdict

**FAIL-INVALID**, sealed at P2 (no multi-truth regression).

| predicate | result |
| --- | --- |
| P0 INTEGRITY | PASS |
| P1 FIRE | PASS (15/32 multi cases changed) |
| P2 NO MULTI REGRESSION | **FAIL** |
| P3 MULTI SUM | **-4664.9948** |
| P4 CONTROLS | PASS (8/8 exactly 0.0) |
| P5 OUTPUT TRANSFORM | PASS (17 appended; floor, budget, chain clauses pass; max residual sum 0.292557) |
| P6 DEFAULT UNCHANGED | PASS (C = A on 40/40) |
| P7 MAX GAIN | +939.441 |
| P8 BOUNDED RESOURCES | PASS (122/122 arms rc 0, max 1.676 s) |

## Exact regressions

- `complex_mixture-s783`: A `9721.639` -> B `4878.895`, delta `-4842.744`;
  `truth_1` `0.96855` -> `0.0`, `truth_0` unchanged. Three attested appends
  (9610, 9597, 9632 nt) are refused by the `best >= 0.5` floor (best
  `0.3772`, `0.3146`, `0.2791`).
- `complex_mixture-s785`: A `7609.192` -> B `6736.176`, delta `-873.016`;
  `truth_1` `0.9456` -> `0.771`. Two attested appends are floor-refused
  (`0.3702`, `0.4964`), one is admitted.

Positive cases: `minority_30pct-s783` `+939.441` (`truth_0` `0.8115` ->
`0.9994`), `complex_mixture-s786` `+38.804`, `minority_30pct-s786` `+24.380`,
`equal_strains-s781` `+20.193`, `minority_30pct-s781` `+12.944`,
`complex_mixture-s781` `+8.777`, `equal_strains-s783` `+6.227`. Twenty-five
multi cases are exactly 0.

## Why it failed (the blocker, not a threshold to retune)

Across the 40 B arms: 19 attested admissions, 9 floor rejections, 9 chain
rejections, 3 budget rejections, 0 slot-reservation rejections. The output cap
never bound, so no contig was displaced from a slot; the budget's
best-first allocation was not the binding constraint.

The damage is caused by the fixed single-parent floor, not by the budget: the
budget can only bound the residual of candidates it admits, and it cannot
restore a below-floor candidate without dropping the floor. Dropping the
floor re-admits the H093-style mosaic (`best 0.4888`, margin `0.3323`) that
the attribution line exists to reject. Protecting single-parent attribution
removes appends the score needs; admitting them gives up the transform
guarantee. No third near-identical variant is attempted.

## Validation

Independent readback from the on-disk FASTAs with its own parser and multiset
k-mer counting: zero predicate disagreements, verdict agrees
(`FAIL-INVALID`). At the exact tip `5deeaa00`: 296 unit + 53 contract + 13
experiment + 6 source-lint tests pass, `cargo fmt --all -- --check` PASS,
`benchmarks/reference_isolation.py` PASS.

No MiCall run or change, no frozen-file write, no grant/lease/STOP/registry
change, no merge to main. The feature stays default-off. No integrated final
MAX was run: no P1 slot or operator grant exists.
