# v21: fresh-seed generalization and amplification control for the 25131 repair

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `0ajQxyKH2JcT9R4uhGiGjL-paddle`.
Host: `marceline-dev` (`hostname` verified; the issue and delegated task
place this Ivanka P1 work there, no exclusive-host restriction).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/0ajQxy-x0Ksvf-25131-repair-20261221/ivanka`; no shared
checkout edited.
Branch: `work/x0Ksvf-25131-repair-v21-20261222` (`cf8401a2`
predeclaration, `51470f4e` runner/verifier/tests, `fae34218` canonical
attribution fix, evidence commit after this report).
Predeclaration: `PREDECLARATION-25131-repair-v21-20261222.md` sha256
`79a4a74bfeb6e0753e320ff771c10d5d355c5998e78e9e3e15cb1839056ddc89`,
pushed at `cf8401a2` and board-posted 2026-12-22T00:04:53Z BEFORE any v21
case generation or v21 arm. This comment is a summary; the hashed file
governs.

## Recovery-first

v20's sealed bundle was verified read-only before the predeclaration:
`SHA256SUMS` `023c1d3d` over 127 files (`sha256sum -c` rc 0),
`out/SEAL.sha256` `54d06bfb` 56/56, `out/runs.jsonl` `eab85aa3` (56
unique rc 0 records), `verify-v20.json` `f7972b97` PASS zero problems,
verdict `H0-CONFIRMED-46`. Zero v1-v20 cases, lines or arms were rerun.

## The 25131 case (read-only, not a v21 result)

Truth is 9680 nt. Sealed `T = truth31_union_recovery`: `off` 0.94761,
`on64` 0.99948, `clamp` 0.67912, `retain2` 0.98184. Orientation-canonical
mapping:

- sealed clamp: one 6576-nt contig spanning truth `[3080, 9656)`;
- sealed `retain2`: the reverse complement of that same contig (same
  span) plus one 2948-nt contig spanning truth `[159, 3107)`.

The appended 2948-nt component is therefore the 5' segment that blanket
clamping truncated. Evaluation-only molecule labels and read `UB:Z` tags
(exact UMI equality is the declared molecule identity), with a 50-nt
minimum fragment overlap: 160 original molecules support it, mean
fragment depth 14.41, minimum 4 distinct molecules at every position,
zero positions below 3, 12 molecules greedily tile the whole span, and
the largest single molecule contributes 97 of 12284 reads (share
0.0079). Counting any positive overlap instead gives 162 molecules. The
component is independent fragment evidence, not one amplified molecule.

The source mechanism is the existing default-off
`umi-independent-assigned-denominator-experiment` (implies
`umi-independent-placed-boundary-experiment`): it divides the 15%
primary-support share by masks assigned to some component instead of all
distinct pair identities, and uses the same assigned denominator at the
supplementary boundary. Never-assigned pair identities no longer count
as evidence against a supplementary component.

## Question and hypotheses

Does the assigned-denominator rule repair clamp truncations on fresh
dense seeds, preserve healthy seeds, and avoid treating amplification as
independent evidence?

- H1: fresh truncated seeds are repaired (T >= 0.9 and +0.05) by
  truth-supported, molecule-supported contigs.
- H0: `retain2` equals `clamp` on every fresh dense seed.
- H2: a truncated seed changes without meeting the repair margin.
- A: mixture added contigs are not predominantly from amplified strata.

## Execution

103 fresh cases: 96 dense jackpot seeds 25400-25495 (40000 pairs, 520
molecules), 6 mixture seeds 25496-25501 (12441 pairs, 520 molecules,
800/80/40 amplification ladder), and no-UMI 25502 (2000 pairs). Exactly
311 declared records: 288 dense, 18 mixture, 3 no-UMI and 2 determinism
repeats. Empty child environment, reads-only argv, `RLIMIT_AS` 4e9,
`RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall, at most four concurrent
arms, no retry. The three binaries are the sealed v20 release builds from
`8c701a65` (`off` `565e80d2`, `clamp` `1054dc3d`, `retain2` `678176c9`).

All 311 arms completed rc 0 and were sealed before truth was opened. The
first scoring attempt ran under Python 3.11, where the pinned Biopython
dependency has no NumPy and cannot align; it failed after the seal with no
summary written. The identical runner was relaunched under Python 3.12
with the same pinned packages: it re-verified all 103 cases and all 311
digest-verified records, reran no arm, re-verified the seal, and scored
rc 0. The journal records both cycles; no case, arm, binary or rule
changed.

## Validity

V0-V5 PASS in the independent verifier: 311/311 declared records exactly
once, all rc 0 with logs; seal 311/311 verified; binaries pinned; no
undeclared arm, case, pool or retry and every case manifest/read digest
matches; both determinism repeats byte-identical; no-UMI `off`/`clamp`/
`retain2` pairwise byte-identical; `T(off) >= 0.5` on 96/96 dense and
`>= 0.3` on 6/6 mixture; `case-manifests.json` written and verified before
the arms.

## Result

- Dense seeds 25400-25495: **zero clamp truncations** (`T(clamp) < 0.9`).
  The minimum clamp T is 0.98006. `retain2` is byte-identical to `clamp`
  on 96/96 seeds; no contig was added anywhere.
- Dense means: `off` 0.994621, `clamp` 0.992501, `retain2` 0.992501.
- Mixture 25496-25501: `retain2` is byte-identical to `clamp` on 6/6;
  means `off` 0.883781, `clamp` 0.988554, `retain2` 0.988554. No mixture
  added contig exists, so A holds as inert.
- The fresh panel's clamp-truncation rate is 0/96, Wilson 95% upper bound
  3.85%. Combined with v18's 2/48, the observational rate is 2/144 =
  1.39%, Wilson 95% [0.38%, 4.92%]. The v18 point estimate (4.17%) and the
  v21 panel are statistically consistent; v21 simply did not reach the
  event.

## Binding verdict

**INCONCLUSIVE-NO-TRUNCATION.** V passes, S passes, B passes, A passes,
but `Rset` is empty, so the predeclared rule cannot test the repair. This
is explicitly NOT a pass and NOT a repair claim. H0 is not contradicted:
`retain2` equalled `clamp` on every fresh dense and mixture case. H1 was
not exercised. The 25131 repair remains a single-case sealed
observation, now with one fresh panel that did not reproduce its
precondition.

## Go/no-go

**NO-GO for a generic reference-blind Rust change on this evidence.** No
fresh truncation was observed, so there is no fresh repair to justify a
new rule; the existing feature stays default-off and unmerged. This is not
evidence against the 25131 mechanism, only an underpowered panel for a
~1.4% event. A successor would need a NEW predeclaration with a larger
adaptive clamp-only panel (truncation-conditioned `retain2` arms) to reach
the event without seed shopping. The integrated canonical campaign's
NO-GO is unchanged and not reinterpreted.

## Validation

- Rust: `cargo test --locked --bin ivanka` 223 passed, 0 failed;
  `cargo fmt --all -- --check` rc 0.
- Focused Python: `benchmarks.expanded.test_repair_25131_v21` 16/16 OK.
- Reference isolation: PASS.
- Seal: `out/SEAL.sha256` 311/311 verified before truth.
- Summary `out/summary.json`; runs `out/runs.jsonl`; case manifests
  `out/case-manifests.json`; verifier report `verify-v21b.json` PASS zero
  problems, decision agrees (`INCONCLUSIVE-NO-TRUNCATION`).
- Independent verifier does not import the runner; it re-read every
  record, log, output and seal entry, re-checked every case digest,
  re-scored every FASTA with the unchanged canonical `score_output`, and
  re-derived V0-V5, S, B, R, A and the verdict.

## Limits

Native-only HXB2 synthetic evidence, one dense insert length, six mixture
cases and one fresh dense panel. Exact UMI equality is the declared
molecule identity; matching is a structural count, not proof of fragment
truth. The 25131 attribution is a read-only re-read of sealed v18/v19
bytes (v19 is INVALID for a gate defect v20 corrected) and cannot
establish fresh performance. The 311-arm panel is underpowered for a
~1.4% truncation event; its zero result bounds the rate only coarsely.
No MiCall, physical, RAM, timing, qualification, Psi, admission, promotion
or enablement claim is made. The feature stays default-off; nothing is
enabled or integrated.
