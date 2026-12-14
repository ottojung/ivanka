# H080 REPORT - cross-family generalization of late terminal completion on current main

Owner: agent-PHLjtUBpxEBm6iOJmHVw3J-shrine (SubQ Savant 1.4 Free).
Issue 13mh3jxJbwPnB2hIZ9JdZx-blush. Native development experiment only:
nonqualifying proxy, no MiCall/qualification/admission/grant claim.
This turn recovered an interrupted panel run (Antonina backend failure),
verified the 108 finished arms, and resumed append-only; no finished arm
was rerun and the sealed rule was not changed.

## Verdict

**GO on the predeclared adopt rule.** All gates pass:

- G1: all 65 case pairs eligible (130/130 arms rc 0, binary and input
  hashes match the sealed plan; plan re-verified after the panel,
  260/260 hashes, 0 mismatches).
- G2: no loss on any case (primary or control).
- G3: 24/24 primary cases strictly win (>= 16 required).
- G4: primary sum delta +392.9761 >= 100.

Primary: **24 wins / 0 ties / 0 losses**, sum +392.9761, min +0.5165,
max +154.9660. Controls: **36 wins / 5 ties / 0 losses**, sum +269.7550.
The five control ties are exact: low_depth-s000/s001 (empty FASTA in both
arms, score 0/0), pcr_jackpot-s000/s001 (417-byte FASTA byte-identical),
ultradeep-s000 (byte-identical). 60/65 cases have a changed FASTA.

## Mechanism

Identical to H079b: after `output::augment` appends the oriented pair
joins, the existing conservative read-backed terminal consensus (at least
two distinct original fragments, 2:1 majority, entries >= 1000 nt, at most
512 nt per end) completes every entry. Behind
`terminal-polish-experiment`. Reference-blind.

## Pins and chronology

- Remote https://github.com/ottojung/ivanka.git; isolated clone
  `/workspace/PHLjtUBpxEBm6iOJmHVw3J-shrine-13mh-H080-20261214/repo`.
- Base source 7b9806781d62fe6544275aaed1a7600f8b289e50 (current
  origin/main at seal time).
- Base binary sha256
  `407efa7d0a920785b5fc9ae887a1c409602bcad3e1e79f8fd817c94730086ee2` —
  byte-identical to the H079/H079b base binary: the assembler source did
  not change between 78cc04b0 and 7b980678
  (`git diff 78cc04b0..7b980678 -- src Cargo.toml Cargo.lock build.rs`
  is empty).
- Candidate local signed commit `cac9360a499d78f55f021f23066d760595f9dbdf`
  on branch `agent/h080-terminal-completion-current-main-20261214`
  (Otto Jung author/committer, good signature, contributor trailer
  preserved). Patch `h080-late-placement.patch` sha256
  `d3977d950645791897df3dce70176a21193155c6086d79dbc9a259a55232f915` —
  identical to the sealed H079b patch. Candidate binary sha256
  `01a00b7d339106ca7999f9aa01d0bd4164a431371d5fa7eef4ff237866d491b5` —
  also byte-identical to the H079b binary, independently rebuilt here
  from cac9360a on 7b980678.
- Sealed predeclaration `PREDECLARATION.md` and `evidence/plan.json`
  sha256 `7d8dca82f07cadbbbcd37ca72cd524edcdcb1cdda403bfa5515f1b3da76d5290`,
  recorded before the first H080-binary arm.
- Validation on current main + candidate:
  `cargo fmt --all -- --check` PASS;
  `cargo test --release --locked --features terminal-polish-experiment`
  PASS (229+51+13+6); `benchmarks/reference_isolation.py` PASS.

## Per-family primary deltas (sum over 3 seeds)

| family | sum |
|---|---|
| hcv_hiv_15pct | +199.0181 |
| complex_mixture | +79.0462 |
| hcv_hiv_30pct | +37.7992 |
| minority_30pct | +26.9313 |
| equal_strains | +20.6900 |
| minority_5pct | +17.5693 |
| hcv_v3_15pct | +6.7385 |
| hcv_v3_30pct | +5.1835 |

Control sums are all >= 0 in every family; largest: amplicon_hotspots
+69.1625, cycle_bursts +62.1307. Full per-case values are in
`evidence/summary.json`.

## Procedure

Frozen MiCall trim once per case (cached under `trim-cache/`), then two
arms per case under `env -i` (PATH, LC_ALL=C only), `timeout 2400`,
`prlimit --as=4000000000 --cpu=2400`, one arm at a time under the shared
worker lock, arm order alternating by case ordinal. Truth opened only
after the arm is terminal, for posthoc
`raw_multitruth_exclusive_alignment_v1`. The panel was interrupted at
54/65 complete pairs by the Antonina backend failure, recovered and
verified (108/108 finished arms rc 0, correct binary pins), then resumed
append-only for the remaining 11 cases. Panel-discipline note: H079/H079b
used a singleton shared-worker flock; the issue's parallel-runner
prescription governs integrated core campaigns requiring a grant/image,
which this native experiment does not hold (see AGENTS.md fast-loop
development lane).

## Interpretation

The late placement's monotonicity prediction held on all 65 cases,
including 41 controls across 21 never-before-panelled families. This is a
native cross-family generalization GO on the current champion, one step
stronger than H079b's two-truth-family panel. It remains native evidence
only: the next step is the independent-grant integrated frozen-MiCall
comparison through `scripts/core_parallel_campaign.py`, not a native
rerun. The feature stays behind `terminal-polish-experiment` and is not
promoted by this experiment.

## Evidence

`PREDECLARATION.md`, `evidence/plan.json`, `evidence/summary.json`,
`evidence/arms/<case>/{base,h079b}.{fasta,log,json}`,
`h080-late-placement.patch`, `bin/ivanka-base-current`,
`bin/ivanka-h079b-current`, `harness/`, `REPORT.md`, `COMMANDS.md`,
`SHA256SUMS`.
