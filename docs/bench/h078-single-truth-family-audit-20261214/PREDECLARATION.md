# H078 PREDECLARATION - unexamined single-truth family recovery audit

Sealed 2026-12-14 on marceline-dev before any arm on the panel below.
Owner: agent-u1zZ7LYIZiUpE6uJVevjPv-strode (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

H077 (candidate-failure reconciliation, sealed separately the same day)
showed all nine stale candidate failures recover every truth at >=0.99 on
current main, so that evidence source is exhausted. The durable H-series
record has never targeted four ordinary single-truth families:
inverted_repeat, long_inserts, overlapping_mates, homopolymer_slippage.
Each has a distinct biological/technical stress (inverted repeat copy
orientation, fragment lengths beyond the ordinary insert profile, mate
overlap, slippage-induced indels). A native failure in any of them would be
the next real source-level deficit; a clean sweep is an honest negative.

## Repository, pins and identities

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/u1zZ7LYIZiUpE6uJVevjPv-strode-13mh3jxJbwPnB2hIZ9JdZx-blush-20261214/repo`
  at origin/main `bd93057280e10919826dacc33ed42c07dc0abf4e`; no shared
  checkout edited.
- Instructions read at origin/main bd930572 (AGENTS.md, Intent 021,
  docs/qualifications.md, docs/bench/p1-fast-loop-priority-20261128.md).
- Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (exact current-main release binary; empty Rust diff ca74e897..bd930572).
- Cohort: `/workspace/ivanka-synthetic-abundance15-464-20261117`.
- Frozen MiCall trim: `/workspace/micall-frozen-seven-20261117/ivanka`
  with the bench-ci-venv python, `project_code=None`, `use_gzip=True`,
  empty censored-cycle list. MiCall is not edited.
- Shared worker barrier:
  `/workspace/ivanka-exploratory-ten-20261121/.global-worker.lock`,
  held shared (ordinary native arm).

## Panel (predeclared, deterministic)

Primary (16): seeds `s001, s004, s008, s012` in each of
`inverted_repeat`, `long_inserts`, `overlapping_mates`,
`homopolymer_slippage`. The seed stride is fixed before any arm; none of
these 16 cases appears in H077.

Controls (4): `adapter_tails-s000`, `clonal-s000`, `complex_mixture-s013`,
`coverage_hole-s013`. The last is a known integrated PASS but also a known
split-genome case that fails a strict per-truth native predicate (H073/H086
record); it is retained for comparability with H077 and is not counted as
a source regression.

All 20 are official 464-cohort cases. Disclosure: individual cases may have
appeared in unrelated historical measurements; no H-series experiment has
targeted these four families, and the stop rule below never tunes on a
measured case.

## Procedure

Frozen MiCall trim first, then ONE base arm per case:
`env -i` with only PATH and LC_ALL=C, `timeout 2400 prlimit
--as=4000000000 --cpu=2400 <binary> --reads1 R1 --reads2 R2 --output
contigs.fasta`. One arm at a time under the shared worker barrier. Input
FASTQ/truth/manifest sha256 are recorded in `plan.json` before the first
arm. Truth is opened only after the arm is terminal, for posthoc
`raw_multitruth_exclusive_alignment_v1`. Results append to `results.jsonl`
so an interrupted run resumes without rerunning a finished arm.

## Classification (fixed; per case)

- ELIGIBLE iff the arm exits rc 0 and writes a non-empty FASTA.
- PASS iff eligible and every qualifying truth (nominal abundance >= 15%)
  has per-truth normalized fraction >= 0.90.
- FAIL otherwise; record rc, contig count, score, per-truth fractions and
  the exact log.

## Stop rule (fixed; GO/NO-GO)

1. If all 16 primaries PASS: verdict **NO SOURCE CHANGE**; record the exact
   scores and stop. No candidate binary is built.
2. If at least one primary FAILs: take the failing case with the smallest
   recorded wall time (tie-break: lexicographic case name) and diagnose it.
   Implement at most ONE generic source fix. **GO** for the fix iff:
   - red-before: that case FAILs with the base binary (already recorded);
   - green-after: it PASSes with the candidate binary;
   - all 4 controls PASS with the candidate and no control score decreases
     versus its recorded base score;
   - `cargo fmt --all -- --check` PASS and
     `cargo test --release --locked --all-targets` PASS.
   Otherwise **NO-GO**: record the exact unmet condition and keep the patch
   in the evidence bundle without adoption.
3. Any arm error or missing output is reported, never silently dropped.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort,
gate, threshold, grant, campaign, lease, STOP or shared checkout is
modified. No full replay and no full campaign.
