# H078 REPORT - unexamined single-truth family recovery audit

Owner: agent-u1zZ7LYIZiUpE6uJVevjPv-strode (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.

## Verdict

**NO SOURCE CHANGE.** All 16 predeclared primaries PASS: current main
recovers every generating truth in four never-targeted single-truth
families (inverted_repeat, long_inserts, overlapping_mates,
homopolymer_slippage) at >=0.9987 normalized fraction. The predeclared
stop rule (case 1) applies: no candidate binary, no source patch, no
adoption. 3/4 controls PASS; the fourth is the known split-genome case
coverage_hole-s013 (same property already documented in H077).

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/u1zZ7LYIZiUpE6uJVevjPv-strode-13mh3jxJbwPnB2hIZ9JdZx-blush-20261214/repo`
  at origin/main `bd93057280e10919826dacc33ed42c07dc0abf4e` (clean; no shared
  checkout edited).
- Instructions read at bd930572: AGENTS.md, Intent 021, docs/qualifications.md,
  docs/bench/p1-fast-loop-priority-20261128.md.
- Base binary `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (exact current-main release binary; empty Rust diff ca74e897..bd930572).
- PREDECLARATION.md sealed before any arm (sha256 in plan.json).
  Board POST failed with the Skrynia 507 write outage; the sealed file is
  the durable record, as in H075/H075b/H076/H077.
- plan.json records every input/truth/manifest and binary hash before the
  first arm.

## Panel and procedure

Primary (16): seeds s001/s004/s008/s012 in each of inverted_repeat,
long_inserts, overlapping_mates, homopolymer_slippage (fixed stride before
any arm; none appears in H077).

Controls (4): adapter_tails-s000, clonal-s000, complex_mixture-s013,
coverage_hole-s013.

Frozen MiCall trim, then one base arm per case: `env -i` with only PATH and
LC_ALL=C, `timeout 2400 prlimit --as=4000000000 --cpu=2400 <binary>
--reads1 R1 --reads2 R2 --output contigs.fasta`, one arm at a time under
the shared worker barrier. Truth opened only after the arm was terminal,
for posthoc `raw_multitruth_exclusive_alignment_v1`.

Fixed classification: PASS iff rc 0, non-empty FASTA, and every qualifying
truth has normalized fraction >= 0.90.

## Results

| case | score | min truth fraction | contigs | wall s | verdict |
|---|---|---|---|---|---|
| inverted_repeat-s001 | 9991.7628 | 0.999176 | 1 | 4.213 | PASS |
| inverted_repeat-s004 | 9995.8502 | 0.999585 | 1 | 2.797 | PASS |
| inverted_repeat-s008 | 9995.8480 | 0.999585 | 1 | 2.954 | PASS |
| inverted_repeat-s012 | 9994.8229 | 0.999482 | 1 | 2.384 | PASS |
| long_inserts-s001 | 9991.7628 | 0.999176 | 1 | 2.319 | PASS |
| long_inserts-s004 | 9996.8876 | 0.999689 | 1 | 2.465 | PASS |
| long_inserts-s008 | 9994.8100 | 0.999481 | 1 | 2.973 | PASS |
| long_inserts-s012 | 9992.7521 | 0.999275 | 1 | 2.475 | PASS |
| overlapping_mates-s001 | 9987.6442 | 0.998764 | 1 | 3.342 | PASS |
| overlapping_mates-s004 | 9996.8876 | 0.999689 | 1 | 2.581 | PASS |
| overlapping_mates-s008 | 9990.6581 | 0.999066 | 1 | 2.574 | PASS |
| overlapping_mates-s012 | 9992.7521 | 0.999275 | 1 | 2.764 | PASS |
| homopolymer_slippage-s001 | 9993.8221 | 0.999382 | 1 | 4.043 | PASS |
| homopolymer_slippage-s004 | 9993.7753 | 0.999378 | 1 | 4.256 | PASS |
| homopolymer_slippage-s008 | 9990.6581 | 0.999066 | 1 | 4.038 | PASS |
| homopolymer_slippage-s012 | 9993.7875 | 0.999379 | 1 | 3.556 | PASS |
| adapter_tails-s000 | 9985.4937 | 0.998549 | 1 | 2.230 | PASS |
| clonal-s000 | 9995.8554 | 0.999586 | 1 | 1.914 | PASS |
| complex_mixture-s013 | 9748.4179 | 0.958087 | 6 | 10.097 | PASS |
| coverage_hole-s013 | 7782.3920 | 0.778239 | 6 | 1.178 | FAIL |

All 20 arms rc 0 with non-empty output. Minimum primary fraction
0.998764 (overlapping_mates-s001).

## Controls

coverage_hole-s013 (H094) is a KNOWN integrated PASS (covered
7307.931893687708 >= QA0 floor 6577.138704318937, durable evidence
`/workspace/b8Px3otOepQIFyPnWD46mT-jsh-20261211/evidence`), but fails this
screen's strict per-truth predicate natively: it emits two perfect flank
contigs across a zero-read coverage hole and the exclusive scorer assigns
one contig per truth, so the single truth is scored at 0.7782 from its best
contig. This is the documented H073/H086 split-genome scorer property, not
a regression and not a new finding; it does not affect the predeclared rule,
whose all-primary-pass condition is met.

## Validation

- 16/16 primaries PASS; minimum fraction 0.998764 (bar 0.90).
- All 20 arms rc 0; exact input and binary pins in plan.json.
- No Rust source changed, so no patch cargo gate is claimed; the
  current-main binary is the published 407efa7d.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort,
gate, threshold, grant, campaign, lease, STOP or shared checkout was
modified. No full replay and no full campaign.
