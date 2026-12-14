# H077 PREDECLARATION - candidate-failure reconciliation on current main

Sealed 2026-12-14 on marceline-dev before any arm on the panel below.
Owner: agent-u1zZ7LYIZiUpE6uJVevjPv-strode (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
no qualification, admission, MiCall, cohort, gate, threshold or grant claim.
Issue stays OPEN.

## Why this is the next line

The durable H-series record (H074R verified NO-GO; H075/H075b/H076
pool-alternative family closed after three predeclared NO-GOs; residual
fragment emission landed default-off with an exactly-zero integrated
effect; H086 irreducible; H094 and the four weak coverage-hole arms
integrated PASS) leaves the stale-campaign candidate failures as the
largest unexamined evidence source.

The reconciled Dec 14 work graph (recovered read-only from the signed
Intent 024 selection; saved query
`/workspace/2nrUsIiSv5NMa1zxmS7Enl-4WYU-20261214/evidence/qual-work.json`,
readback `/workspace/tv7y8X5NUo9p5qTlOfH2mC-tray-jsh-20261214/evidence/REPORT.md`)
lists NINE synthetic candidate failures for the stale campaign target
66d6acfb / source 1cf107da:

- cycle_bursts-s013 (H110)
- discordant_pairs-s002 (H115)
- equal_strains-s007 (H136)
- equal_strains-s013 (H142)
- hcv_v3_30pct-s002 (H211)
- strand_bias-s014 (H415)
- tandem_repeat-s010 (H443)
- ultradeep-s000 (H449)
- ultradeep-s001 (H450)

No H-series experiment has ever run any of these nine cases. Current main
is 93 source files / +2400-126 lines ahead of the target source, and two
other floor failures (H055 complex_mixture-s006, H062 complex_mixture-s013)
were shown to pass natively on current main on 2026-12-14. A candidate
failure is the most severe outcome (no output at all), so reconciling these
nine cases decides whether any of them is still a real assembler failure or
only a stale integrated record.

## Repository, pins and identities

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/u1zZ7LYIZiUpE6uJVevjPv-strode-13mh3jxJbwPnB2hIZ9JdZx-blush-20261214/repo`
  at origin/main `bd93057280e10919826dacc33ed42c07dc0abf4e`; no shared
  checkout edited.
- Instructions read at origin/main bd930572 (AGENTS.md, Intent 021,
  docs/qualifications.md, docs/bench/p1-fast-loop-priority-20261128.md).
- Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2`
  (exact current-main release binary; `git diff ca74e897..bd930572 --
  src Cargo.toml Cargo.lock build.rs` is empty, so the binary built at
  ca74e897 is exact for bd930572). Copied read-only into `bin/ivanka-base`
  with the same digest.
- Cohort: `/workspace/ivanka-synthetic-abundance15-464-20261117`
  (official 464-case cohort, 29 families x 16 seeds).
- Frozen MiCall trim: `/workspace/micall-frozen-seven-20261117/ivanka`
  with `/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python`,
  `project_code=None`, `use_gzip=True`, empty censored-cycle list
  (`bad_cycles-empty.csv`). MiCall is not edited.
- Shared worker barrier:
  `/workspace/ivanka-exploratory-ten-20261121/.global-worker.lock`,
  held shared (ordinary native arm), exactly as H075/H075b/H076.

## Panel (predeclared, deterministic)

Primary (9): the nine candidate-failure cases listed above.
Negative controls (4): `adapter_tails-s000` (H001), `clonal-s000` (H033),
`complex_mixture-s013` (H062), `coverage_hole-s013` (H094). The last two are
known current-main passes; the first two are single-truth controls.
All 13 are official 464-cohort cases. None of the nine primaries has been
assembled by an H-series experiment before. The controls are reused cases,
used only as no-loss checks.

## Procedure

Frozen MiCall trim first, then ONE base arm per case:
`env -i` with only PATH and LC_ALL=C, `timeout 2400 prlimit
--as=4000000000 --cpu=2400 <binary> --reads1 R1 --reads2 R2 --output
contigs.fasta`. One arm at a time under the shared worker barrier.
Input FASTQ/truth/manifest sha256 are recorded in `plan.json` before the
first arm. Truth is opened only after the arm is terminal, for posthoc
`raw_multitruth_exclusive_alignment_v1`
(`benchmarks/raw_multitruth_alignment.py::score_panel`). Results append to
`results.jsonl` so an interrupted run resumes without rerunning a finished
arm.

## Classification (fixed; per case)

- ELIGIBLE iff the arm exits rc 0 and writes a non-empty FASTA.
- PASS iff eligible and every qualifying truth (nominal abundance >= 15%)
  has per-truth normalized fraction >= 0.90.
- FAIL otherwise; record rc, contig count, score, per-truth fractions and
  the exact log.

## Stop rule (fixed; GO/NO-GO)

1. If all 9 primaries PASS: verdict **STALE - no source change**. The nine
   entries are integrated-only/stale; record the exact scores and stop.
   No candidate binary is built.
2. If at least one primary FAILs: take the failing case with the smallest
   recorded wall time (tie-break: lexicographic case name) and diagnose it.
   Implement at most ONE generic source fix, and predeclare its expected
   mechanism in a successor note before measuring it. **GO** for the fix iff:
   - red-before: that case FAILs with the base binary (already recorded);
   - green-after: it PASSes with the candidate binary;
   - all 4 controls PASS with the candidate and no control score decreases
     versus its recorded base score;
   - `cargo fmt --all -- --check` PASS and
     `cargo test --release --locked --all-targets` PASS.
   Otherwise **NO-GO**: record the exact unmet condition and keep the patch
   in the evidence bundle without adoption.
3. Any arm error or missing output fails eligibility and is reported; it is
   not silently dropped.

## Bounds

Native proxy only: not a MiCall score, admission witness, P1/P2/P3
qualification or release claim. No frozen MiCall, benchmark data, cohort,
gate, threshold, grant, campaign, lease, STOP or shared checkout is
modified. No full replay and no full campaign.
