# H077 REPORT - candidate-failure reconciliation on current main

Owner: agent-u1zZ7LYIZiUpE6uJVevjPv-strode (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**STALE - no source change.** All NINE synthetic cases recorded as candidate
failures at the stale campaign target assemble natively on current main and
recover every >=15% truth at >=0.99 normalized length. The predeclared
stop rule (case 1) therefore applies: no candidate binary, no source patch,
no adoption. The entries are stale attempt/capacity records, not assembler
failures.

Exact result: 9/9 primaries PASS, minimum per-truth fraction 0.997197,
minimum score 9978.7587. 3/4 controls PASS; the fourth is the known
split-genome case coverage_hole-s013 explained under Controls.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/u1zZ7LYIZiUpE6uJVevjPv-strode-13mh3jxJbwPnB2hIZ9JdZx-blush-20261214/repo`
  at origin/main `bd93057280e10919826dacc33ed42c07dc0abf4e` (clean; no shared
  checkout edited).
- Instructions read at bd930572: AGENTS.md, Intent 021, docs/qualifications.md,
  docs/bench/p1-fast-loop-priority-20261128.md.
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (exact current-main release binary; `git diff ca74e897..bd930572 -- src
  Cargo.toml Cargo.lock build.rs` is empty). Copied to `bin/ivanka-base`,
  digest unchanged.
- PREDECLARATION.md sealed before any arm: sha256
  `8fd0e6b982f6f7c0187c529f8e87d7da792364a5c4460fabb9ff9b4a3b7d1e13`.
  Board POST failed with the Skrynia 507 write outage
  (`BOARD-POST-FAILURE.txt`); the sealed file is the durable record, as in
  H075/H075b/H076.
- plan.json records every input README/truth/manifest and binary hash before
  the first arm. All 13 cases are official 464-cohort cases under
  `/workspace/ivanka-synthetic-abundance15-464-20261117`.

## Panel and procedure

Primary (9, all previously recorded candidate failures and never run by an
H-series experiment): cycle_bursts-s013 (H110), discordant_pairs-s002 (H115),
equal_strains-s007 (H136), equal_strains-s013 (H142), hcv_v3_30pct-s002
(H211), strand_bias-s014 (H415), tandem_repeat-s010 (H443), ultradeep-s000
(H449), ultradeep-s001 (H450).

Controls (4): adapter_tails-s000 (H001), clonal-s000 (H033),
complex_mixture-s013 (H062), coverage_hole-s013 (H094).

Frozen MiCall trim from `/workspace/micall-frozen-seven-20261117/ivanka`
(bench-ci-venv python, `project_code=None`, `use_gzip=True`, empty
censored-cycle list), then one base arm per case: `env -i` with only PATH and
LC_ALL=C, `timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary> --reads1
R1 --reads2 R2 --output contigs.fasta`, one arm at a time under the shared
worker barrier `/workspace/ivanka-exploratory-ten-20261121/.global-worker.lock`
(shared mode; the PX service holds it shared). Truth was opened only after
the arm was terminal, for posthoc `raw_multitruth_exclusive_alignment_v1`.

Fixed classification: PASS iff rc 0, non-empty FASTA, and every qualifying
truth has normalized fraction >= 0.90.

## Results

| case | alias | score | min truth fraction | contigs | wall s |
|---|---|---|---|---|---|
| cycle_bursts-s013 | H110 | 9980.2741 | 0.998027 | 1 | 2.666 |
| discordant_pairs-s002 | H115 | 9991.7475 | 0.999175 | 1 | 3.183 |
| equal_strains-s007 | H136 | 9989.6387 | 0.998548 | 6 | 3.275 |
| equal_strains-s013 | H142 | 9978.7587 | 0.997197 | 6 | 3.026 |
| hcv_v3_30pct-s002 | H211 | 9993.2615 | 0.998652 | 6 | 1.426 |
| strand_bias-s014 | H415 | 9993.8017 | 0.999380 | 1 | 3.451 |
| tandem_repeat-s010 | H443 | 9985.5192 | 0.998552 | 1 | 3.690 |
| ultradeep-s000 | H449 | 9997.9277 | 0.999793 | 1 | 7.397 |
| ultradeep-s001 | H450 | 9996.9110 | 0.999691 | 1 | 6.274 |
| adapter_tails-s000 | H001 | 9985.4937 | 0.998549 | 1 | 2.268 |
| clonal-s000 | H033 | 9995.8554 | 0.999586 | 1 | 2.233 |
| complex_mixture-s013 | H062 | 9748.4179 | 0.958087 | 6 | 11.526 |
| coverage_hole-s013 | H094 | 7782.3920 | 0.778239 | 6 | 1.473 |

All 13 arms rc 0 with non-empty output.

## Controls

adapter_tails-s000, clonal-s000 and complex_mixture-s013 PASS. The fourth
control, coverage_hole-s013 (H094), is a KNOWN integrated PASS
(covered 7307.931893687708 >= QA0 floor 6577.138704318937, durable evidence
`/workspace/b8Px3otOepQIFyPnWD46mT-jsh-20261211/evidence`), but fails this
screen's strict per-truth predicate natively: it emits two perfect flank
contigs across a zero-read coverage hole, and
`raw_multitruth_exclusive_alignment_v1` assigns each truth only one contig,
so the single truth is scored from its best contig at 0.7782. This is the
already-documented H073/H086 split-genome scorer property, not a regression
and not a new finding. It does not affect the predeclared rule, whose
all-primary-pass condition is met.

## Why the nine entries are stale (integrated record, read-only)

Binned integrated attempt records under
`/workspace/.janise-bin/d03bc010f5465a5b/item` (read-only; nothing restored or
mutated) show the pattern: for discordant_pairs-s002, tries 2-5 are
`pregrant_capacity_deferred` with `cooperative_capacity_hold` and tries 1 and 6
are `controller_terminal` rc 0; hcv_v3_30pct-s002 has six capacity deferrals
and then try7 `controller_terminal` rc 0; cycle_bursts-s013, equal_strains-s007
and equal_strains-s013 each have a `controller_terminal` rc 0 record. A
capacity deferral is not an assembler failure, and a later measured success on
the same input contradicts a permanent candidate-failure label. Combined with
the independent native 9/9 recovery above, no assembler-source defect remains
to fix for these cases.

## Validation

- 9/9 primaries PASS; minimum truth fraction 0.997197 (bar 0.90).
- All 13 arms rc 0; exact input and binary pins in plan.json.
- Predecessor bundles re-verified read-only and not repeated: H074R
  `SHA256SUMS` 15/15 OK; H074 `SHA256SUMS` 559/559 OK.
- Cross-check of the nine case aliases against `cohort.json` sorted roster:
  exact (H110, H115, H136, H142, H211, H415, H443, H449, H450).
- No Rust source was changed, so no cargo gate is claimed for a patch; the
  current-main binary is the published 407efa7d.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort,
gate, threshold, grant, campaign, lease, STOP or shared checkout was
modified. No full campaign and no full replay. The remaining action is the
owner/coordinator refresh of the stale campaign target, which needs an
independent grant and is owned by another board turn.
