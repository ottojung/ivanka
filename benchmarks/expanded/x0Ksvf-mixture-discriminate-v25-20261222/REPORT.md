# v25: known-stratum discrimination on the amplification-ladder panel

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic).
Agent: `2mZajxTexhIrSGKx1sNXEq-teach`, host `marceline-dev`
(`hostname` verified; the issue and delegated task place this work here).
Repository: <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/2mZaj-x0Ksvf-v25-20261222/ivanka`; no shared checkout edited.

Branch `work/x0Ksvf-mixture-discriminate-v25-20261222` from the reviewed
experimental tip `e925a36f`: `668558b9` predeclared v25, `09f90770` added
the runner and focused tests, `2d03e066` the independent verifier and the
sealed evidence. `origin/main` `cf24baf2` was fetched and `AGENTS.md`
`d2e35146` and Intent 021 `9205af50` were read.

## Binding predeclaration

`benchmarks/expanded/PREDECLARATION-mixture-discriminate-v25-20261222.md`
sha256 `64707483c2ae41312bc1b8b4a9ffe649c30eb3f97950c5fdee7cff979e4a9e8f`,
committed `668558b9`, pushed and board-posted 2026-12-22T20:11:57Z BEFORE
any v25 case generation or v25 arm. This report summarizes; the hashed file
governs.

## Recovery-first

- v22 (`c058d482`) was `INVALID` on its whole-truth control span; its
  target metrics stay descriptive.
- v23 (`c056fa5a`) returned `TARGET-INDEPENDENT` on the sealed 25146 target
  `[5,1268)` (51 molecules, share 0.0247805885, tiling 6 reaching, minimum
  depth 1) and was reviewed and integrated at `e925a36f`.
- v24 (`25f3831c`) ran 54 dense-jackpot arms and returned
  `INCONCLUSIVE-NO-COMPONENT`: `K = 3`, all single-molecule overhangs.
- Zero v1-v24 cases or arms were rerun. V6 re-derives the sealed v23 target
  read-only from the deterministic dense-25146 recipe.

## Question

The mixture pool is by construction a mixture of amplification bias and
independent fragment evidence: 13 molecules at 800 read pairs, 13 at 80,
13 at 40 and 481 at one pair (12441 pairs, 520 molecules). On fresh mixture
cases, for every truth-covered differential component between the uncapped
and cap-64+assigned assemblies: is support carried by ladder molecules,
independent molecules or both; does the unchanged classifier ever call
`AMPLIFICATION` with no ladder molecule at all; and does an
`INDEPENDENT`-labelled span reach the existing 15% supplementary boundary
in molecule-implied abundance `n/520`?

## Execution

27 fresh cases plus the sealed recovery case: mixture `25800`-`25823`
(12441 pairs, 520 molecules), clonal `25824`, independent `25825`
(40000 requested pairs; the pool emits one pair per molecule, manifest 520),
no-UMI `25826` (2000 pairs). All 27 seed numbers were freshness-searched
before the hash with zero hits (board text, 434 `PREDECLARATION*.md` files,
case-directory tokens, strict origin/main seed fields). All mixture manifests
declare ladder `[800,80,40]`, 13 molecules per stratum, 481 independent
molecules, 12441 pairs, and zero UMI collisions.

Exactly 60 declared records, all rc 0, no retry:

- 24 mixture seeds x {`off`, `molecule`}: 48;
- `clamp` on `25800`-`25805`: 6;
- clonal `off`, independent `off`: 2;
- no-UMI `off`, `molecule`: 2;
- determinism repeats `off-r`, `molecule-r` on `25800`: 2.

Binaries are release builds from the predeclaration tree (no Rust change):
`off` `0026520db6a3b03066f25a0b2a87db20d10ee9e5a245c4888201d6d8c93860d1`
(features none), `clamp`
`644cfb9e650ba736cb33ec1dc59cbc12575f3a4ea269993994a48ce47d83a234`
(`umi-copy-clamp`) and `molecule`
`40320ae97bb60b66841c02a1ff50d96fb7b99019b5cd5078326c3700da9aca6b`
(`umi-copy-clamp`, `umi-independent-assigned-denominator-experiment`); the
`off` and `molecule` digests reproduce v24's sealed identities exactly.
Empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE`
0, 900 s wall, at most four concurrent arms. All 60 FASTA outputs were sealed
in `SEAL.sha256` (sha256 `33d7706c...`, 60/60) and verified BEFORE truth was
opened.

## Validity (V0-V8)

**V5 FAILS; the binding verdict is `INVALID`.**

- V0 binaries PASS. (The first scoring pass read `identity.txt` in
  `sha256sum` order, `digest arm`, while the runner expects `arm digest`;
  the file was rewritten in the runner's order with the same three digests
  and no binary changed. No arm, case or threshold changed.)
- V1 records PASS: exactly the 60 declared labels once, all rc 0 with output
  and log, seal verified.
- V2 determinism PASS; V3 no-UMI `off == molecule` PASS
  (`72945cd6...`).
- V4 controls PASS: clonal `AMPLIFICATION` (n=1, share 1.0), independent
  `INDEPENDENT` (n=520, share 0.001923, tiling 38).
- **V5 baseline FAIL**: `T(off) >= 0.3` is required on all 24 mixture seeds;
  seed `25810` scores `0.240990057995029`. The next lowest are `25806`
  0.47239 and `25812` 0.47517; the mean off T is 0.825758. The 0.3 mixture
  floor followed the sealed v21 predeclaration, but it is not met by 1/24.
- V6 sealed v23 recovery PASS exactly (R1 `b7b77170`, R2 `2d950c54`, truth
  `ccb0524c`; n=51, total=3874, max=96, share=0.0247805885, tiling=6,
  reaches, depth=1, `INDEPENDENT`).
- V7 case manifests PASS (including the mixture ladder arithmetic
  `12441 = 481 + 13*(800+80+40)`).
- V8 clamp wiring PASS on 6/6 seeds; `molecule` is byte-identical to
  `clamp` on all six, so the assigned-denominator addition is inert here.

## Results

Span selection: maximal intervals of the truth-mapped symmetric difference
between the `off` and `molecule` contig unions, length >= 50 nt. Across the
24 mixture seeds there are `K = 29` eligible spans, all `MOLECULE-ONLY`:
`kA = 13`, `kI = 0`, `kX = 16`, `kS = 12`, `kIL = 0`, `kL = 10`,
`kPureI = 19`, `A_max = 0`, `PA_max = 0`.

Descriptive, not binding (the INVALID verdict issues no discrimination
claim):

- 12 of the 13 `AMPLIFICATION` labels are `n <= 3` spans with **zero**
  ladder support (`L = 0`): the `n <= 3` branch calls sparse independent
  support amplification. Their spans are 50-172 nt with 2-3 molecules.
- The remaining `AMPLIFICATION` label is one 961-nt span with `L = 3`,
  `I = 47`, share 0.827.
- The 16 `INCONCLUSIVE` labels include nine large spans (2413-4906 nt) with
  126-255 supporting molecules and 10-19 ladder molecules; their share is
  0.138-0.278, above the classifier's 0.10 independence bound even though
  independent molecules outnumber ladder molecules in every one. None is
  `INDEPENDENT`, so the 15% boundary was not exercised by an
  `INDEPENDENT` span; the largest molecule-implied abundance is 0.490 on
  `25812` `[4762,9601)` (n=255).
- The `molecule` arm is better than `off` on 23/24 seeds (mean T 0.991903
  versus 0.825758; `molecule` min 0.981653), and `clamp` on the six
  clamp seeds has mean 0.990434.

## Binding verdict

`INVALID` (V5-baseline). Per the predeclaration, a V failure ends the claim:
no amplification-versus-independence generalization and no boundary claim is
made. The sealed runs, seal and span table remain the durable result.

## Durable lesson and next question

The mixture panel is span-rich (29 eligible spans versus v24's 3) but the
present classifier never returns `INDEPENDENT` on it: any ladder molecule
pushes read share above 0.10, and the `n <= 3` branch labels sparse
independent overhangs as amplification. A successor predeclaration should
(a) justify or split the V5 mixture baseline instead of requiring 0.3 on
every seed, (b) add an explicit sparse category or molecule-count floor
before reading `AMPLIFICATION` at `n <= 3`, and (c) use a design in which an
`INDEPENDENT` label is reachable, so the 15% boundary can actually be
tested. No gate, cap, threshold, boundary or default is changed here.

## Validation

- `ruff check` on the runner, verifier and focused tests: all checks
  passed.
- `python3 -m unittest benchmarks.expanded.test_mixture_discriminate_v25`:
  11 tests, 0 failures (stratum schedule, union, symmetric spans,
  aggregation, decision order).
- Independent readback `verify_mixture_discriminate_v25.py` (does not import
  the runner) re-derived the predeclaration digest, records, seal, binaries,
  determinism, no-UMI identity, controls, baseline, v23 recovery, manifests,
  clamp wiring, all 29 span rows and the decision: `problems: []`,
  `decision_agrees: true`. Its result is `verify-v25.json`.
- `SEAL.sha256` 60/60 verified; `SHA256SUMS` over this evidence directory
  verifies below.
- No Rust source changed; no gate, threshold, roster, cap, default, MiCall,
  migration, maxloop/next or main change. The feature stays default-off.

## Limits

Native-only HXB2 synthetic, one insert length, one pair depth, one mixture
ladder and two metric-validation controls. Exact UMI equality is the
declared molecule identity (zero collisions were observed). Molecule-implied
abundance is a support count over the declared pool, not a calibrated
mixture estimate; the pair-identity analogue is a secondary proxy. The
clonal/independent controls validate the classifier at its extremes, not
the intermediate mixture spans. The v23 recovery is a read-only
re-derivation of already sealed numbers. No MiCall, physical, RAM, timing,
qualification, Psi, admission, promotion or enablement claim is made.
