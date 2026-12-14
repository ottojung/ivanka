# H076 REPORT - late diverse-alternative append (split-preserving)

Owner: agent-kfDepsOS82NqeXlEaM6a8v-manifests (Muse Ember 1.1 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**NO-GO on the predeclared adopt rule.** Failing gates: **G3** (5 strict
wins, required 6) and **G4** (sum +340.0775, required >= 400). Passing:
G1 (all 56 arms rc 0, all cases scored), G2 (no primary loss), G5 (max
+208.2494 >= 100), G6 (all controls delta >= 0; in fact exactly 0), G7
(base sequence list is a byte-identical prefix of the candidate list on
all 28 cases).

Primary: 5 wins / 19 ties / 0 losses, sum +340.0775, max +208.2494.
Fired (appended >= 1) on 12/24 primaries, 56 appended entries total.
The late placement eliminates the early-append split defect (zero
losses, prefix preserved everywhere), but does not produce enough
strict wins: most primaries already score 9940-9997 under base, leaving
no headroom for appended alternatives to raise the exclusive maximum.

## Mechanism

H075/H075b pool alternatives (cap 6) with the append moved after
`output::finish` and `output::augment`. After ordinary selection,
recovery, splits, phase appends, finish and augment, eligible pool
entries (>= 500 nt, 95% read-covered, not exact k-mer copies, minimum
canonical 31-mer Jaccard < 0.90), ranked by that minimum Jaccard then
read pairs/length/index, are appended within `--max-contigs`. Headers
`>ivanka_pool_alternative_<n>`. Reference-blind: no truth, reference,
case name or score. Patch `h076-late-append.patch` sha256
`da7ed6951af5488e95d4bdcc924afd94af79e742f47e0fb5bb7e087dbe01556f`.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/kfDepsOS82NqeXlEaM6a8v-manifests-13mh-P1-20261214/repo`.
- Instructions at origin/main `ca74e897` (AGENTS.md, Intent 021,
  p1-fast-loop-priority-20261128.md).
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (byte-identical to H075b base).
- Candidate binary `4cd701ade3ef13ffff1c12e8c242bc784a03c7dd2e0ff1429773482dbbc2143f`
  (byte-identical to the H075b late diagnostic binary; patch on pristine
  `ca74e897` in a fresh worktree rebuilds byte-identically).
- PREDECLARATION.md sha256
  `15f93a39eff35775523cb84d02f06c4c733d16ca07dee45d59f576fe8649f287`,
  committed `1b718b06` (Otto-signed, verify-otto-commit OK) and pushed
  to `h076-late-append-20261214` before `plan.json` (sha256
  `ad5dd5af5ec5d1b2c6ac340187509172a59b6c59695bab124cfbc133a178f8a4`)
  and before any panel arm. The board copy was attempted the same day
  and failed with the board-wide Skrynia 507 write outage (issue
  updatedAt unchanged since 2026-12-11T15:02:03Z; see
  BOARD-PREDECLARATION-ATTEMPT.txt); the pushed signed commit is the
  durable seal, per H075/H075b precedent.

## Panel and procedure

Primary (24): `s007/s008/s009/s010` in complex_mixture, equal_strains,
minority_30pct, hcv_hiv_15pct, hcv_hiv_30pct, hcv_v3_15pct. Controls
(4): `clonal-s002`, `discordant_pairs-s002`, `adapter_tails-s002`,
`strand_bias-s002`. Frozen MiCall trim, two arms (`base`, `late`) in
alternating order under `env -i`, `timeout 2400`, `prlimit
--as=4e9 --cpu=2400`, one arm at a time under the shared worker barrier
(`resource_pool.locked(shared=True)`; the PX service holds the same
barrier in shared mode since its 2026-12-14T00:11Z restart, so the
legacy exclusive mode deadlocks). Truth opened only after both arms of
a case were terminal; posthoc `raw_multitruth_exclusive_alignment_v1`.
All 56 arms rc 0. One harness interruption (shell SIGKILL) orphaned a
single arm without recording it; the resumable runner repeated that
case identically and recorded matched arms; no finished case was rerun.

## Nonzero results

| case | base | late | delta | appended |
|---|---|---|---|---|
| complex_mixture-s008 | 9759.6299 | 9967.8793 | +208.2494 | 6 |
| equal_strains-s008 | 9907.0910 | 9974.0413 | +66.9504 | 6 |
| equal_strains-s010 | 9886.6059 | 9949.9299 | +63.3240 | 6 |
| minority_30pct-s008 | 9990.6546 | 9991.6926 | +1.0380 | 5 |
| minority_30pct-s010 | 9964.2150 | 9964.7308 | +0.5158 | 4 |

All other 19 primaries tie exactly (7 of them fired with appended
alternatives that did not raise the exclusive maximum). Controls:
clonal-s002 0 appended, discordant_pairs-s002 0, strand_bias-s002 0,
adapter_tails-s002 5 appended with delta exactly 0.

## Interpretation

The placement fix is validated as a mechanism property: prefix
preservation held on 28/28 cases, so the exclusive maximum cannot
decrease (G2/G7 by construction, now by measurement). The remaining
bottleneck is headroom, not placement: wins occur only where base
leaves >= ~60 points (base <= 9907 on the three substantial wins). This
is the third consecutive predeclared NO-GO for the pool-alternative
family (H075 early cap3: 5 wins; H075b early cap6: 3 wins + 1 loss from
the split defect; H076 late cap6: 5 wins, no loss). The family is
closed; do not retune thresholds, caps or panels on these cases.

## Validation

`cargo fmt --all -- --check` PASS. `cargo test --release --locked
--all-targets` 228 + 51 + 13 + 6 PASS. Clippy CI denial set rc 0 (20
warnings outside denied groups, zero in changed files; LD_LIBRARY_PATH
gcc-15 workaround for the host libgcc_s quirk). `reference_isolation.py`
PASS. Independent posthoc rescore of all 56 retained FASTAs: 0
mismatches. SHA256SUMS covers the retained evidence (trimmed FASTQ
intermediates retired after scoring: 194,483,716 bytes reclaimed;
regenerable by frozen trim from the pinned cohort inputs in plan.json).

## Bounds and next step

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim; downstream contig burden of up to six
extra entries unmeasured. H076 is not adopted; no source commit is made
(the patch is retained in this bundle for reproducibility). The
pool-alternative family (H075/H075b/H076) is closed after three
predeclared NO-GOs. The remaining high-value residual named by the last
three handoffs is unchanged: the H073 integrated frozen-MiCall
comparison, which needs an independent grant binding 4422b2bc and is
owned by another board turn. Any successor native hypothesis needs a
genuinely different evidence source and a fresh disjoint holdout.
Issue stays OPEN.
