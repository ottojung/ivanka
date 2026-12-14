# H079 REPORT - terminal completion of every contig (early placement)

Owner: agent-VRZ83VXpfMMMNCz8YaWfi8-fury (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**NO-GO on the predeclared adopt rule.** Failing gate: **G2** (one primary
loss). Passing: G1 (56/56 arms rc 0), G3 (23 wins), G4 (sum +501.7633),
G5 (all controls delta >= 0). Primary: **23 wins / 0 ties / 1 loss**, sum
+501.7633, min -8.5726, max +256.7679.

The named reason is distinct from H074R's "zero strict wins": this mechanism
produced 23 strict wins, and failed because one case lost 8.5726 points. The
loss falsifies the sealed monotonicity premise at the pipeline level, not at
the contig level.

## Mechanism

H079 applied the existing conservative read-backed terminal consensus
(MIN_FRAGMENTS=2 distinct original fragments, 2:1 majority, minimum entry
length 1000) to every entry instead of only the longest, with MAX_POLISH=512
separately for the suffix and the prefix walk, called from `output::finish`
before `output::augment`. Entry completion contains the original entry as a
substring; an entry whose completion equals another entry's canonical
sequence is left unchanged. Reference-blind: no truth, reference, case name
or score enters the rule.

## The falsified premise

The predeclaration argued that local alignment is monotone under appending
bases, so the exclusive maximum cannot decrease. That is true per entry, but
false for the pipeline: `output::finish` runs **before** `output::augment`,
so the pair joins are rebuilt from the already-completed pieces. On
hcv_v3_15pct-s015 one base join variant that aligned truth_1 at 550/550 in
base became a one-base-shifted join at 549/550 in the candidate (the join is
`right + left`, and the extra base sits at the junction). The base variant is
not present in the candidate output at all, so no monotonicity argument
applies. This is the same placement class of defect H075b found for the
pool-alternative append.

Post-panel diagnostic (consumed panel, outside the sealed rule): moving the
identical completion after the joins gives 24 wins / 0 ties / 0 losses, sum
+511.6502, min +0.5183, max +256.7679. That diagnostic selected H079b; it is
not part of this verdict.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/VRZ83VXpfMMMNCz8YaWfi8-fury-13mh-H076-20261214/repo`.
- Source 78cc04b0f8d449cb563f36cf65b961f9b11a2f1b.
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`.
- Candidate binary `93c038518c391ac43ef7a56a91e9e4f57fa610897169a259b7c1d58aca7659fb`
  (preserved as `bin/ivanka-h079`), built with
  `cargo build --release --locked --features terminal-polish-experiment`.
- Sealed predeclaration commit `8c41df1f888afd3aad27f05e08f36b75a2021b4b`
  (signed), before any panel arm; `evidence/plan.json` sha256
  `ac6914c260bd877981cb108bfe5068dceb94fa20caf78c83125dd30ad066dd0b`
  records every input/truth/manifest and both binary hashes.
- Validation: `cargo fmt --all -- --check` PASS; `cargo test --release
  --locked --features terminal-polish-experiment` PASS (229+51+13+6);
  `python benchmarks/reference_isolation.py` PASS.

## Panel and procedure

Primary (24): s010/s011/s014/s015 in complex_mixture, equal_strains,
minority_30pct, hcv_hiv_15pct, hcv_hiv_30pct, hcv_v3_15pct. Controls (4):
clonal-s004, adapter_tails-s004, ultradeep-s004, strand_bias-s004. Frozen
MiCall trim, then two arms per case under `env -i`, `timeout 2400`,
`prlimit --as=4e9 --cpu=2400`, one arm at a time holding the shared worker
lock, alternating order. Truth was opened only after both arms of a case
were terminal, for posthoc `raw_multitruth_exclusive_alignment_v1`.
All 28 cases are official 464-cohort cases with disclosed prior use in
earlier H-series experiments; no H079 candidate ran on them before the seal.

## Nonzero deltas

| case | base | candidate | delta |
|---|---|---|---|
| complex_mixture-s010 | 9878.974 | 9882.594 | +3.621 |
| complex_mixture-s011 | 9983.456 | 9988.628 | +5.172 |
| complex_mixture-s014 | 9974.116 | 9988.606 | +14.490 |
| complex_mixture-s015 | 9971.043 | 9992.770 | +21.727 |
| equal_strains-s010 | 9886.606 | 9897.973 | +11.367 |
| equal_strains-s011 | 9989.111 | 9998.444 | +9.333 |
| equal_strains-s014 | 9883.346 | 9895.217 | +11.871 |
| equal_strains-s015 | 9877.397 | 9880.507 | +3.110 |
| minority_30pct-s010 | 9964.215 | 9976.140 | +11.925 |
| minority_30pct-s011 | 9962.694 | 9978.250 | +15.555 |
| minority_30pct-s014 | 9961.811 | 9983.999 | +22.188 |
| minority_30pct-s015 | 9868.601 | 9888.262 | +19.661 |
| hcv_hiv_15pct-s010 | 9968.483 | 9991.736 | +23.253 |
| hcv_hiv_15pct-s011 | 9968.381 | 9979.266 | +10.885 |
| hcv_hiv_15pct-s014 | 9971.063 | 9979.852 | +8.789 |
| hcv_hiv_15pct-s015 | 9953.836 | 9975.622 | +21.786 |
| hcv_hiv_30pct-s010 | 9970.531 | 9978.804 | +8.274 |
| hcv_hiv_30pct-s011 | 9978.229 | 9992.225 | +13.995 |
| hcv_hiv_30pct-s014 | 9982.935 | 9992.763 | +9.827 |
| hcv_hiv_30pct-s015 | 9733.899 | 9990.667 | +256.768 |
| hcv_v3_15pct-s010 | 9995.335 | 9998.445 | +3.110 |
| hcv_v3_15pct-s011 | 9996.890 | 9997.408 | +0.518 |
| hcv_v3_15pct-s014 | 9984.171 | 9987.281 | +3.110 |
| **hcv_v3_15pct-s015** | **9993.261** | **9984.689** | **-8.573** |
| clonal-s004 (control) | 9984.438 | 9990.663 | +6.225 |
| adapter_tails-s004 (control) | 9984.438 | 9994.813 | +10.375 |
| ultradeep-s004 (control) | 9998.963 | 10000.000 | +1.037 |
| strand_bias-s004 (control) | 9991.700 | 9996.888 | +5.187 |

Perfect scores are 10000 per case. The panel is not retuned.

## Evidence

`evidence/arms/<case>/{base,h079}.{fasta,log,json}`, `evidence/plan.json`,
`evidence/summary.json`, `evidence/arms-late/<case>/h079b.json` (diagnostic),
`bin/ivanka-base`, `bin/ivanka-h079`, `h079b-late-placement.patch`.
