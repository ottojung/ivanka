# P1 mate-evidence development champion — 2026-12-04

This promotion incorporates the #855/#859/#864 stack in PR #874. It
preserves the signed alpha.8 numerical P0 checkpoint, frozen MiCall,
the admission policy and all release gates. It is a development choice,
not a P1 pass, P0 rerun or production release.

## Exact evidence

- Measured Rust source: `4ddcdba60bc55aad6ca5af71f2db3aa0cacd855a`.
- Integrated image: `d83d45af33bd3e015969ff41587ad1fc68b878ffdcc75d00419e887001b2bd5c`.
- Portable postbuild receipt SHA-256:
  `cbb0b87408ec1eb54d34c7dea711a88a8c18702eab75e2afed54d8dbcc42e62d`.
- Previous champion: `0c623dd657388d657a13bf440580f1e513ecce60`.
- Matched comparison SHA-256:
  `321a672834871f8e9711878d72c829497a0474fb70fe272cb74339f11a7dc61b`.
- Candidate readback matrix SHA-256:
  `529b83ce95104ff2e05a8ee9e8df10be8ddc5dc5cfdd7304c635dbede7d50fd0`.
- Incumbent readback matrix SHA-256:
  `002e05c1471c878d2007280f5b7c496ae7f164ae3a2dcbc915d5825dc1573594`.
- Physical matched readback SHA-256:
  `0968e72bb9e82a457fab89365d94dcef238efb16dbe40f9e8e9ef62c67380c78`.

Private integrated evidence: Marceline-dev,
`/workspace/ivanka-development-20261204T2230Z/` (readback-drained,
champion-readback-final, matched-champion-final.json,
physical-matched-readback.json). Native evidence:
`/workspace/ivanka-development-20261204T2150Z/` (champion-screen,
physical-uncertainty). Source tree identity checked against the measured
commit for src, Cargo files, build script, source lints and tests.

## Results and limits

Native synthetic comparison: 430/464 byte-identical, 31 cases gained at
least one truth witness, zero lost any; 198/198 physical outputs identical.
Four guarded integrated physical controls had identical covered and uncovered
consensus files to the incumbent. Their covered scores were 1003, 218, 422
and 214 (R001, R066, R193, R198).

The 11 identity-matched synthetic cases under covered unweighted P1 score
show five wins, six ties, zero losses, mean delta +1613.625, four new
90%-floor passes and zero new alignment-floor failures. Four HCV/V3 15%
cases rose from approximately 5750 to 9554–9593. Complex mixture s000 rose
from 5253.588 to 7703.463 but remains below the 90% floor. The four matched
HCV/HIV controls, HCV/V3 30% s004 and minority 30% s008 tied.

The candidate's 30/30 integrated executions were successful, with 26 passes
and four failures of available per-sample bounds. Complex mixture s000 and
minority 30% s008 fail the alignment floor; HCV/HIV 15% s002 and s007 fail
the worst-comparator RAM bound on complete rows. In particular, matched
s002 had sampled whole-container peak RSS 501698560 vs 366149632 bytes
for the incumbent; s009 was 399839232 vs 368594944. Do not claim universal
resource improvement. Diagnose the measured RAM failures and preserve the
old observations. Missing RAM pairs remain P3 work.

The remaining 24 cases in the 54-case target roster have resumed under the
same exact image after a local controller drain for the eight-case direct
champion comparison. Cohort-wide Psi and admission remain unestablished.
The development choice prefers the evidenced coherent alignment gain with
unchanged tested physical outputs, while retaining all measured RAM and
alignment deficits for qualification. No per-sample maximum from mixed
versions is used.

The density experiment #871 remains distinct and unpromoted.
