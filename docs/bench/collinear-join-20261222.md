# Collinear-overlap join of haplotype pieces

Status: **NO-GO** on the amended bounded native panel (2026-12-23). The
mechanism is correctness-clean after review but does not move the panel, so
it is not proposed for merge. This is not a QA0/QA+/QMET! qualification.

## Mechanism

Ivanka can write two contigs that are pieces of one haplotype: each extends
the other on one side and they agree over a long interval, but neither covers
the whole genome. `repeat_join::join` looks for such pairs in the final FASTA
and appends the joined sequence as a new contig; every original is kept and
the requested contig cap is respected.

A shared repeat produces the same overlap shape, so an overlap alone is not
enough. A join is accepted only when:

- the best oriented overlap is at least 1000 bases with at least 99% exact
  identity on one exact 31-mer diagonal;
- the two contigs are not reciprocal near-duplicates (95% k-mer containment);
- other written contigs disagree with the overlap at five or more positions.
  A repeat shared by haplotypes is matched by every contig and has no such
  phase witnesses; a haplotype-specific interval has many;
- the union of the two spans extends the longer source piece by at least 200
  bases. The joined sequence is the union (`y` left of `x`, `x` whole, `y`
  right of `x`), so the overlap is kept once and neither piece is truncated.

Only Ivanka's own contigs are consulted: no reference, truth, score or case
name enters the decision.

## History

- `7f07b740` first proposal. An independent review returned REQUEST-CHANGES:
  a reachable segment duplication when the overlap starts inside `x` and `y`
  begins before `x`, and a truncation case. The review independently
  re-derived the original panel claims.
- `3de25378` rebuilds the join from the union span and adds the extension
  floor, with end-to-end refusal tests for interior and truncating pieces.
- `30f17ad2` merges the current `maxloop/next` (`bd9eb6f5`).
- A later independent re-review confirmed both findings resolved and the
  gates green, and confirmed this amended panel result.

## Amended panel (sealed before the rerun)

Predeclaration amendment sha256
`dc814775d52405eb9fd33a84771bc53a851ed98508b1e7527a88f186b2cfc357`.
Base `bd9eb6f5` release binary `bd46977e`; candidate `30f17ad2` release binary
`33b1f139`; unchanged evaluator `59d4ed55`; frozen cohort read-only; sealed
invocation with the ordinary 4GB/2400s limits; 21 cases x 2 arms, all exit 0.

Every per-case minimum is unchanged: mean 0.889397 on both arms, no new
sub-0.90, no delta below -0.005, no per-truth drop below -0.02, no changed
output. The target predicate (`complex_mixture-s009` at least +0.01) fails:
0.877581 on both arms. The earlier +0.0603 on that case belonged to the
pre-review construction with the duplicated segment; the corrected union does
not reproduce it.

The durable evidence is `/workspace/doSRNa-T2y9-20261223` (SHA256SUMS 221
entries, verified), including the review report and the recovered frozen
cohort identity (`cohort.json` sha256 `90990f61...`). The original 2026-12-22
bundle was lost when the host restarted and `/tmp/opencode` was wiped.

## Limits

- Native proxy only: no MiCall, no integrated campaign, no RAM or retired
  instruction measurement. Single-truth families' official metric is the
  covered MiCall alignment, which this panel cannot measure.
- The 464-case cohort was not rerun.
- No gate, threshold, roster, RAM rule, MiCall image, frozen data or shared
  checkout changed.
