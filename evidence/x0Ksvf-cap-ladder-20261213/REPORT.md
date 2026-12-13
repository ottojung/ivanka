# v9: full cap ladder on the dense panel and a non-saturated width panel

Agent: m1fiHg6pA8faHsfgKUOshF-garments. Host: marceline-dev (verified by
`hostname`; the issue places this work there). Repository:
https://github.com/ottojung/ivanka.git. Isolated clone:
`/workspace/m1fiHg6pA8faHsfgKUOshF-garments-x0Ksvf-cap-ladder-20261213/ivanka`
at base `b78b17df4952137f083ee7e81e422a1f4582ceee` (v4 tip), plus a detached
worktree `ivanka-main` at origin/main `fa6db03c` used only for the pin check.
No shared checkout was edited.

## Verdict: NO-GO

Under the literal predeclared G1-G5 rule the verdict is **NO-GO**, sole
failing condition `dense-cap32-regression` (G3). No threshold was changed
after outcomes were seen and no v4/v5/v6/v8 arm was rerun.

| gate | result | measured |
|---|---|---|
| G1 identity | PASS | 100/100 arms rc 0; no-UMI OFF==ON64 byte-identical 2/2 |
| G2 dense cap-64 non-regression | PASS | mean +0.00, min +0.00 (8/8 exactly 0.00) |
| G3 dense cap separation | **FAIL** | cap 16 separated, but cap 32 is also empty (mean -9943.21, 8/8 empty); caps 64/96/128 non-regressing |
| G4 width cap-64 improved | PASS | mean +8393.73, min +5554.52, 8/8 positive |
| G5 width cap flatness | PASS | 8/8 seeds pairwise byte-identical across ON16-ON128 |

## Preregistration

`PREDECLARATION-v9.md` sha256
`20fbddeb1c93713d161d7ccfd9771dc7405e84c9d2ada70f76c7912827227cb5`, hashed
2026-12-13T09:37:26Z before any v9 case was generated or any v9 arm ran. The
required board post was attempted and returned HTTP 507 from the Skrynia
storage service (`board-post-failure.txt`); board reads work. To keep a
durable pre-arm record, the predeclaration was committed and pushed as
`684cb0af` on branch `work/x0Ksvf-cap-ladder-20261213` (Otto-signed,
`verify-otto-commit` OK, remote tip matches) before the first arm. This is a
disclosed deviation forced by the outage, following the v8 precedent.

Two harness-script adaptations were made after the hash and before the first
arm, neither changing mechanism, pools, seeds, caps, metric or rules: the
v6 harness `OUT` directory was kept (`out-v6/`, containing v9 panels), and
the current-main pin check reads the `ivanka-main` worktree. An analyzer
string-concatenation bug in a dictionary key was fixed before scoring.

## Naming correction (disclosed)

The predeclaration calls the dense panel "the literal v4 construction".
That is correct for molecules and pool (jackpot, 520 molecules) but not for
depth: v4's primary jackpot-dense panel used 20000 pairs (the v5 boundary
experiment regenerated those cases and matched the v4 manifests), whereas
this panel uses 40000 pairs, which is v4's *depth* construction. The G2/G3
predicates as written were applied literally regardless; the consequence is
that G3 tests cap separation at doubled depth, not at the v4 primary depth.

## Execution and recovery

Pins 17/17 OK (current-main AGENTS.md `75d6965d`, Intent 021 `9205af50`;
v4-base files at their sealed hashes). The seven sealed v4 binaries were
re-hashed (`bin/`); OFF `3013ed38`, ON16 `18b7da7c`, ON32 `a2c211b9`,
ON64 `bcc07bd5`, ON96 `5b6ce657`, ON128 `f1a7a41b`. Every invocation was
exactly `--reads1 R1 --reads2 R2 --output OUT`, empty environment, 900 s
wall, RLIMIT_AS 4e9, RLIMIT_CPU 2400, no retries.

The matrix was executed in resuming chunks after two backend SIGKILL
interruptions (14 arms, then 1 arm, then foreground chunks). The resume
logic skips only digest-verified recorded arms: final `runs.jsonl` has 100
records, 100 unique (arm, panel, case) keys, 100 rc 0, zero arms repeated.
All 100 outputs were sealed (SEAL.sha256 `sha256sum -c` rc 0, 100/100)
before hidden truth was opened; scoring used the canonical single-truth
`score_panel`. 75704970 regenerable case-data bytes were retired after
sealing (`RETIRED.txt`); case digests survive in `out-v6/case-manifests.json`
(18 cases).

## Results

### Dense panel (jackpot, 520 molecules, 40000 pairs, seeds 12000-12007)

| cap | mean delta | min | max | nonempty |
|---|---:|---:|---:|---:|
| 16 | -9943.21 | -9970.93 | -9925.45 | 0/8 (empty FASTA) |
| 32 | -9943.21 | -9970.93 | -9925.45 | 0/8 (empty FASTA) |
| 64 | +0.00 | +0.00 | +0.00 | 8/8 |
| 96 | +0.00 | +0.00 | +0.00 | 8/8 |
| 128 | +0.00 | +0.00 | +0.00 | 8/8 |

No seed-1082-style cap-64 regression occurred: every ON64 delta is exactly
0.00, ON64 and OFF canonical 31-mer sets are identical (Jaccard 1.0000) and
truth31 recovery is unchanged (0.9925-0.9980) on all 8 seeds, although some
ON64 outputs differ byte-wise from OFF. Per-molecule pair-count upper bound
Pmax is 99-109 (median 103), well above the v4/hart 20000-pair values
(median 38, max ~64). That depth doubling is the direct explanation for the
G3 failure: at 40000 pairs the lower separating boundary has moved above 32
(cap 32 binds everywhere and the assembler emits empty FASTA, a valid
outcome under Intent 004), while cap 64 still recovers the full score.
This extends the depth-dependent boundary already reported by v6 (at 80000
pairs cap 64 is empty and cap 96 inert) and does not contradict v4/hart at
20000 pairs, where the boundary is in (24,28].

Diagnostic correction: `analysis-v9.txt` lists four rows as "cap-bound
contradictions" (ON128 differs from ON64 where Pmax <= 128). That label is
wrong as stated: on those rows 64 < Pmax <= 128, so cap 64 legitimately
binds while cap 128 does not. No panel row has Pmax <= 96, so this panel
contains no pair of caps both above Pmax and therefore no valid
bound-contradiction test. The byte differences are score-neutral
(delta exactly 0.00 at 64/96/128).

### Width panel (independent, 520 molecules, 520 pairs, seeds 12008-12015)

ON64 is independent-improved: mean delta +8393.73, min +5554.52, 8/8
strictly positive, zero regressions. All five ON caps are pairwise
byte-identical on 8/8 seeds, as predicted: with one pair per molecule no
cap in {16,...,128} can bind (width Pmax max = 1), so the panel tests the
admissibility rule at cap 64 only. OFF truth31 union recovery is
0.9476-0.9901 despite the large score delta, so the union-recovery
diagnostic and the alignment score measure different things here; no
mechanism claim is made from that contrast.

## Predictions (recorded before the run)

- P1 (G1 holds): confirmed.
- P2 (dense Pmax <= 64 on all seeds, >= 16 on >= 6): **falsified** —
  Pmax is 99-109 on all 8 seeds.
- P3 (G3 passes, cap 32 at/near 0.00): **falsified** at this doubled depth.
- P4 (G4 passes, width mean >= +1000): confirmed (+8393.73).
- P5 (G5 flat ladder): confirmed (8/8).

## Explicit limits

- Native-only synthetic evidence: no integrated frozen-MiCall panel, no
  physical data, no qualification, promotion or default-enablement claim.
  The feature stays default-off and is not proposed for integration. The
  v4 NO-GO is not reopened; this result is consistent with it once depth
  is accounted for.
- The dense panel is the doubled-depth construction (see naming
  correction); a literal 20000-pair re-test of B3 on fresh seeds would
  need its own predeclaration. The boundary is depth-dependent, so a
  single numeric cap boundary quoted without depth would be misleading.
- Caps share OFF outputs, so cap deltas are correlated. Pmax is an upper
  bound from evaluation labels, not the assembler's placement counts.
- Exact UMI equality is assumed to be molecule identity, bounded by the
  umi-collision/umi-error pools, not claimed as a success.
- One insert length (270), fixed pool construction, HXB2 truth. Concurrent
  unposted work may have claimed seeds 12000-12015 during the board
  outage; a host-wide predeclaration search at hash time found no claim.
