# H075 REPORT - diverse read-supported pool alternatives

Owner: agent-78CQuqqMG5dlwgfXLVKWR5-gram (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**NO-GO on the predeclared adopt rule.** The mechanism is no-loss and positive
(5 wins / 19 ties / 0 losses on 24 primary cases, sum +436.2921, max
+261.8802, 13/24 fired, controls exactly 0), but condition 3 required at least
6 strict wins and the holdout produced 5. Do not adopt; do not retune on this
holdout.

## Mechanism

After ordinary selection and `ranking::recover`, `ranking::append_alternatives`
appends at most three pool entries that are 95% read-covered, at least 500 nt,
not exact k-mer copies of a used entry, and greedily most divergent by minimum
canonical 31-mer Jaccard (< 0.90; tie-break read pairs, length, index). It is
append-only and cap-respecting, so the exclusive maximum cannot fall. It is the
pool-side analogue of the merged phase-variant family and is distinct from
H063-H065 (containment/half-length breadth), H066/H067/H072 (splits),
H068 (terminal consensus), H069 (floors), H070/H071 (fork phase complements),
H073 (leading pair joins) and H074 (pre-repair retention).

Patch `h075-pool-alternatives.patch` sha256
`6200c267ed6ecc7de8fa047e9580844071808e9c5cb5d23898323ea7fe2ff8d6`.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/tmp/opencode/gram-13mh/repo`; instructions at origin/main
  `586fd6882ed4de942008bd6635c39f980b0da76c`.
- Base binary `a571c548035cccfc60bbf54047a15eec97b2b27d565abb5946732d0f5babda84`
  (pristine main, `cargo build --release --locked`).
- Candidate binary
  `6f696b9bb3e8c177d904f7ceb4afa1129a6f894452549b03343d6732195bffde`
  (main + patch).
- PREDECLARATION.md sha256
  `bb60d36dc6ebd90070ab2d7716a936e8b6f23297d7e6c90c7c24cc9424c7b9b7`,
  sealed before any holdout arm.
- Durable pre-registration: Otto-signed commit
  `258b42ea7bd4440e26dfdadf45fc5a250b2d30ca` on
  `agent/h075-pool-alternatives-20261211`, pushed to origin at 22:36Z and
  `ls-remote` verified before the holdout plan was written.
- Board posting of the same predeclaration was attempted six times
  (22:2x-22:4xZ) and failed every time with `Skrynia POST ... failed (507)`;
  the board's newest entry was 18:55Z, so this is a board-wide write outage,
  not an issue-specific rejection. The pushed signed commit is the durable
  pre-registration; the board copy remains pending until the board accepts
  writes.

## Design evidence (consumed cases; not part of GO)

Exact candidate on eleven consumed cases: 6 wins / 5 ties / 0 losses,
+692.0. Wins: equal_strains-s003 +262.504, minority_30pct-s004 +254.985,
hcv_hiv_30pct-s006 +109.685, complex_mixture-s005 +52.391,
complex_mixture-s004 +9.320, complex_mixture-s003 +3.102.

## Predeclared holdout (24 primary + 4 controls)

Primary = s000/s001/s002/s012 in complex_mixture, equal_strains,
minority_30pct, hcv_hiv_15pct, hcv_hiv_30pct, hcv_v3_15pct. Controls =
clonal-s000, adapter_tails-s000, ultradeep-s000, strand_bias-s000.
Frozen MiCall trim, `env -i`, timeout 2400, `prlimit --as=4e9 --cpu=2400`,
alternating arm order, truth posthoc only, resumable receipts.

| case | base | candidate | delta |
|---|---|---|---|
| complex_mixture-s000 | 9805.761 | 9836.775 | +31.014 |
| complex_mixture-s001 | 9977.230 | 9977.230 | 0 |
| complex_mixture-s002 | 9911.622 | 9967.888 | +56.267 |
| complex_mixture-s012 | 9987.070 | 9987.070 | 0 |
| equal_strains-s000 | 9990.666 | 9990.666 | 0 |
| equal_strains-s001 | 9978.771 | 9982.387 | +3.616 |
| equal_strains-s002 | 9978.311 | 9978.311 | 0 |
| equal_strains-s012 | 9986.546 | 9986.546 | 0 |
| minority_30pct-s000 | 9983.907 | 9983.907 | 0 |
| minority_30pct-s001 | 9903.536 | 9987.051 | +83.515 |
| minority_30pct-s002 | 9979.348 | 9979.348 | 0 |
| minority_30pct-s012 | 9977.780 | 9977.780 | 0 |
| hcv_hiv_15pct-s000 | 9961.098 | 9961.098 | 0 |
| hcv_hiv_15pct-s001 | 9965.821 | 9965.821 | 0 |
| hcv_hiv_15pct-s002 | 9726.740 | 9988.620 | +261.880 |
| hcv_hiv_15pct-s012 | 9980.905 | 9980.905 | 0 |
| hcv_hiv_30pct-s000 | 9979.254 | 9979.254 | 0 |
| hcv_hiv_30pct-s001 | 9984.461 | 9984.461 | 0 |
| hcv_hiv_30pct-s002 | 9981.381 | 9981.381 | 0 |
| hcv_hiv_30pct-s012 | 9987.072 | 9987.072 | 0 |
| hcv_v3_15pct-s000 | 9994.298 | 9994.298 | 0 |
| hcv_v3_15pct-s001 | 9997.408 | 9997.408 | 0 |
| hcv_v3_15pct-s002 | 9992.743 | 9992.743 | 0 |
| hcv_v3_15pct-s012 | 9997.408 | 9997.408 | 0 |
| clonal-s000 | 9995.855 | 9995.855 | 0 |
| adapter_tails-s000 | 9985.494 | 9985.494 | 0 |
| ultradeep-s000 | 9997.928 | 9997.928 | 0 |
| strand_bias-s000 | 9997.928 | 9997.928 | 0 |

Rule evaluation: condition 1 eligible PASS; 2 no primary loss PASS; 3
wins >= 6 FAIL (5); 4 sum >= 400 PASS (436.2921); 5 max >= 100 PASS
(261.8802); 6 controls exactly 0 PASS. GO = false.

## Validation

`cargo fmt --all -- --check` PASS. `cargo test --locked --release`
218 + 51 + 13 + 6 PASS (3 new focused tests). Clippy with the CI denial set
PASS (LD_LIBRARY_PATH workaround for the host's libgcc_s). Reference
isolation PASS. All 56 holdout arms rc 0; plan.json
`ce126410f7d9956427dd9ddfee8b6b473d23363d848de2c0f01da2289ab556ca`
records input/truth/manifest hashes before the first arm.

## Bounds and next step

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim; downstream contig burden of up to three extra
entries is unmeasured. H075 is not adopted and this panel must not be tuned on.
A successor needs a new predeclaration and a fresh holdout; the only remaining
addressable integrated residual is H073's frozen-MiCall comparison, which still
needs an independent grant binding 4422b2bc. Issue stays OPEN.
