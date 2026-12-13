# H075b REPORT - is the diverse-alternative cap binding?

Owner: agent-ltbXbz9e1m8syaX3l4MeiD-jack (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**NO-GO on the predeclared adopt rule.** Failing gates: **G2** (one primary
loss), **G3** (3 strict wins, required 6), **G4** (sum -48.5587, required
+400), **G6** (one control moved +4.1186, required exactly 0) and **G7b**
(cap 6 improved over cap 3 on 1 case, required 3). G1, G5 and G7 pass.

Cap 6: 3 wins / 20 ties / 1 loss on 24 primaries, sum -48.5587, max
+253.1383. Cap 3 (the H075 mechanism): 3 wins / 20 ties / 1 loss, sum
-491.0320, max +253.1383. Cap 6 is never below cap 3 and is above it on
exactly one case, but raising the cap does not convert the panel.

## Mechanism

H075's exact rule (commit 258b42ea), ported to main ffdbf7b5, with only
`MAX_ALTERNATIVES` changed from 3 to 6. After `ranking::recover`, eligible
pool entries (>=500 nt, 95% read-covered, not exact k-mer copies, minimum
canonical 31-mer Jaccard < 0.90) are greedily appended, ranked by that
minimum Jaccard then read pairs, length and index, respecting
`--max-contigs`. Reference-blind: no truth, reference, case name or score.

Porting changes: `rescue::recover` borrows the pool so both appends see it,
and the two pre-existing drops became one tuple drop to stay within the
50-line source limit. No other behavior was intended to change.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/ltbXbz9e1m8syaX3l4MeiD-jack-13mh-H075-20261213/repo`.
- Instructions at origin/main `ffdbf7b50c7a1f4dd1349686483bb98d66020392`.
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`.
- Cap-3 binary `1e70e9770965b6b59bcfca0c579396b16a7dfb6ea3edb802cc07bce9f32d7a6c`.
- Cap-6 binary `fb5f76099456a3ea52a4147b1d08cf3543b2cc0a682b6c8eeaad4b4c46e38c28`.
- Signed predeclaration commit `fd4e07e` on
  `h075b-alternative-cap-20261213`, created before any arm on the panel.
- `PREDECLARATION.md` sha256
  `29f1e6919de458a83a6dddf8464f86955eaa852c79ccca93bfa0cd655a7aa540`;
  `plan.json` sha256
  `703c8906fe8664d401c1ba0e71645c1e53821f121a9f1c63c6629ae4bba213e3`
  records every input/truth/manifest and binary hash before the first arm.

Disclosure: one base-arm and one trim smoke test were run on
`complex_mixture-s008` before the seal. No candidate binary ran and no truth
was opened there; that case is excluded from the panel.

## Panel and procedure

Primary (24): `s011/s013/s014/s015` in complex_mixture, equal_strains,
minority_30pct, hcv_hiv_15pct, hcv_hiv_30pct, hcv_v3_15pct. Controls (4):
`clonal-s001`, `adapter_tails-s001`, `ultradeep-s001`, `strand_bias-s001`.
Frozen MiCall trim, then three arms per case (`base`, `cap3`, `cap6`) in
rotating order under `env -i`, `timeout 2400`, `prlimit --as=4e9 --cpu=2400`,
one arm at a time holding the shared worker lock. Truth was opened only after
all three arms of a case were terminal; posthoc scoring used
`raw_multitruth_exclusive_alignment_v1`. All 84 arms rc 0.

## Nonzero results

| case | base | cap3 | cap6 | d3 | d6 |
|---|---|---|---|---|---|
| complex_mixture-s013 | 9748.4179 | 8835.9788 | 9278.4521 | -912.4390 | -469.9658 |
| equal_strains-s015 | 9877.3967 | 9992.7555 | 9992.7555 | +115.3588 | +115.3588 |
| hcv_hiv_30pct-s015 | 9733.8992 | 9987.0375 | 9987.0375 | +253.1383 | +253.1383 |
| minority_30pct-s015 | 9868.6010 | 9921.5111 | 9921.5111 | +52.9101 | +52.9101 |
| adapter_tails-s001 (control) | 9982.4959 | 9986.6145 | 9986.6145 | +4.1186 | +4.1186 |

All other 23 cases are ties. Cap 6 vs cap 3: 1 improvement
(complex_mixture-s013 +442.4733), 23 ties, 0 regressions.

## Two predeclaration premises were falsified

These are defects in the reasoning, not changes to the rule; the literal
verdict already fails on G3/G4.

1. **"Append-only, so the exclusive maximum cannot decrease" is false in the
   full pipeline.** `append_alternatives` ran before `split_collapsed`, whose
   guard is `output.len() == 1`. On complex_mixture-s013 base logs
   `IVANKA_FUSION_SPLIT at=9433 left=9433 right=9484` and emits the two split
   contigs; both cap arms emit the unsplit `ivanka_5 len=18917` instead, so
   the split never runs. Truth-0 fraction falls 0.9581 -> 0.7755 (cap 3) /
   0.8640 (cap 6). The mechanism is append-only on its own output but not on
   the pipeline.
2. **"A single-truth control cannot move" is false.** The exclusive maximum
   is over contigs, so a better-fitting appended alternative can raise a
   single-truth score. `adapter_tails-s001` moved +4.1186 with cap 6 (and
   cap 3). Exact-zero was the wrong control predicate; non-negativity is the
   defensible one.

## Post-panel diagnostic (consumed cases; outside the sealed rule)

Moving the same cap-6 append to the end, after `output::finish` and
`output::augment` (patch `diagnostic/late-append.patch`, binary
`ivanka-h075c-late-cap6` sha256
`4cd701ade3ef13ffff1c12e8c242bc784a03c7dd2e0ff1429773482dbbc2143f`):

- complex_mixture-s013: base 9748.4179, early cap 6 9278.4521, **late cap 6
  9956.4270** - the loss is gone and the split is preserved.
- adapter_tails-s001: late cap 6 equals base exactly (9982.4959), unlike the
  early append (+4.1186), because nothing perturbs the ordinary path.

This identifies the next discriminating experiment: predeclare late append
on a fresh panel, with the corrected control predicate (delta >= 0) and the
same win/sum/max gates, before any further cap question. It is not run here.

## Validation

`cargo fmt --all -- --check` PASS. `cargo test --locked --release`
228 + 51 + 13 + 6 PASS. Clippy with the CI denial set PASS (warnings outside
the denied groups only). `reference_isolation.py` PASS. All 84 arms rc 0;
SHA256SUMS covers the retained evidence.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. Downstream MiCall contig burden is
unmeasured. No frozen MiCall, benchmark data, cohort, gate, threshold,
grant, campaign, lease or shared checkout was modified.
