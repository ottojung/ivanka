# v18: reject versus clamp attribution of the cap-64 empty assembly

Agent `6Mdm95czo8YYwI9z4zNd0K-baron` (campaign) and
`oC0t6AhjkF1vCD9VZFYaP1-sprinkled` (recovery, completion and verification),
host `marceline-dev`, issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1).
Repository <https://github.com/ottojung/ivanka.git>, isolated clone
`/tmp/opencode/6Mdm95-x0Ksvf-reject-clamp-v18-20261221/ivanka`, branch
`work/x0Ksvf-reject-clamp-v18-20261221`. Experiment base
`84611ffcd90fa224ad65136463558d8efefb45c3`; `origin/main` at the time of
reading was `f1a28fc67e806485a1c783a85a68249c883abe69` (AGENTS.md
`5ff01de0`, Intent 021 `9205af50`). The cap feature is unmerged and
default-off; nothing was merged or enabled.

Binding predeclaration:
`benchmarks/expanded/PREDECLARATION-reject-clamp-v18-20261221.md`
sha256 `67339203cc0c5e1a76877dac777af35817cbbb6925f6e4e66d659d29f1601a21`,
committed `9c0c0809` and board-posted **2026-12-21T20:07:29Z**, before any
v18 case generation or v18 arm.

## Recovery-first

The v17 evidence root
`/tmp/opencode/Pcy67QW-x0Ksvf-multiseed-rep-20261221/evidence` was verified
read-only before this experiment: `SEAL.sha256` has 147 entries and
`sha256sum -c` reports 147/147 OK; `runs.jsonl` has 147 unique rc 0 records;
`summary.json` reports V PASS, binding 36/36, exact empty 3/36 (25011,
25016, 25027), catastrophic 7/36, verdict `V6-EMPTY-REPLICATED`. The three
reused case manifests and their six read digests match, and the twelve
reused FASTA digests (off/on64/on128/trace on the three seeds) each match
the v17 seal entry. Zero v17 arms were rerun; the v8/v7 panels were not
repeated.

The v18 campaign was already running when this invocation recovered it
after a backend interruption. It was not relaunched and no arm was
duplicated: `runs.jsonl` holds exactly 249 records with 249 unique labels,
one per declared arm, and the runner skips only records whose output digest
is verified.

## Identity and binaries

Six release binaries were built from `84611ff` with `CARGO_TARGET_DIR`
outside the repository and `CARGO_INCREMENTAL=0`. V0 reproduces the four
sealed 84611ff identities:

| arm | features | sha256 |
|---|---|---|
| `off` | none | `6c84df3c…52e0854` |
| `on64` | `umi-multimolecule-strand-experiment` | `ada12604…f3967b9` |
| `clamp` | `umi-copy-clamp` | `f8ec3028…e80c086` |
| `on128` | `umi-copy-cap-128` | `cb335bc8…c0c814f` |
| `trace` | `umi-decision-trace` | `bf40605f…4ccd6d09` |
| `traceclamp` | `umi-copy-clamp,umi-decision-trace` | `17c546b4…a3925eb` |

`clamp` starts with the board-recorded v9 prefix `f8ec3028`; that is a
descriptive match, not a requirement. Full identity in `identity.txt`.

## Cases and execution

48 fresh dense-jackpot seeds 25100-25147 (40000 pairs, 520 molecules), the
fresh no-UMI control 25148 (2000 pairs) and the three reused v17 empty
cases. All 104 read digests (52 cases x R1/R2) match their manifests. Every
invocation was `--reads1 --reads2 --output` only, with an empty child
environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0, 900 s wall
and no retry. Exactly the 249 declared records ran: 240 fresh dense arms
(48 x off/on64/clamp/on128/trace), two determinism repeats on 25100, three
no-UMI arms and four reused-case diagnostics (clamp on 25011/25016/25027,
traceclamp on 25011). All are rc 0 with a stderr log.

## Sealing and independent verification

Every produced FASTA was sealed in `SEAL.sha256` and the seal was verified
(249/249) before hidden truth was opened. The independent verifier
`benchmarks/expanded/verify_reject_clamp_v18.py` does not import the runner;
it re-read every record, log, output digest and seal entry, re-checked all
52 case manifests and read digests, re-scored every FASTA with the unchanged
canonical `score_output`, re-derived V0-V8, the per-seed observables and the
binding decision, and reported **PASS with zero problems**
(`verify-v18.json`).

## Result

Validity **V PASS** (V0-V8). Cap 64 binds on **B = 48/48** seeds
(COPYDIST maxcopies 97-112, over 18320-19400).

- **Exact empty event E (`on64` contig count 0): e = 4/48 = 8.33%**,
  Wilson 95% [3.29%, 19.55%]. Empty seeds: **25112, 25125, 25139, 25145**,
  the same point estimate as the v17 panel.
- **Catastrophic C (T < 0.5): c = 4/48**, exactly the four empty seeds; no
  non-empty seed was catastrophic.
- **Clamp on the empty seeds: h = 4 restored**, q = 0 still empty,
  nn = 0 non-empty but not restored. Clamp truth31: 25112 0.99646,
  25125 0.99627, 25139 0.98373, 25145 0.99106.
- **New clamp catastrophes on non-empty seeds: g = 0.**
- **Mean delta T over the 44 non-empty seeds: -0.01275** (43 seeds
  negative, one positive). Largest regressions: 25131 -0.32037
  (0.99948 -> 0.67912) and 25146 -0.13163 (0.99948 -> 0.86785); the
  remaining negatives are between -0.00052 and -0.00911.

**Binding verdict: `REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR`.**

The first part is established: clamp, which makes the cap test true for every
group while keeping grouping and pairing unchanged, restores a healthy
assembly on every seed where cap-64 rejection produced an empty one, with no
new catastrophe. The second part is also binding: blanket clamp is not an
acceptable replacement, because its mean truth31 regression exceeds the
predeclared 0.005 non-inferiority bound.

Descriptively, `clamp` and `on128` produced byte-identical FASTA on all 48
fresh seeds (maxcopies never exceeded 128), so the numeric cap value alone
does not explain the empties either. The two large clamp regressions are
identical under `on128` and are therefore not clamp-specific.

## Reused v17 diagnostics (descriptive, not part of the verdict)

Clamp restores T >= 0.5 on all three known-empty v17 seeds: 25011 0.99238,
25016 0.98984, 25027 0.99004, each with one contig, matching the v17 on128
score. The `traceclamp` output on 25011 is byte-identical to clamp and has
one COPYDIST (`entries=20800 cap=64 maxcopies=100 over=19040`), no cap
rejection with entries >= 1, and reason counts single-coordinate 270 /
single-molecule 77161.

## Predictions recorded before the run

- P1 (V holds): confirmed.
- P2 (B >= 40): confirmed, 48/48.
- P3 (e >= 1): confirmed, e = 4.
- P4 (`h = e`, `g = 0`, verdict `REJECTION-CAUSES-EMPTY`): the first two
  hold, but the mean-regression clause fails, so the verdict is
  `REJECTION-CAUSES-EMPTY-BUT-CLAMP-NOT-NONINFERIOR`.
- P5 (clamp restores T >= 0.5 on the three reused empty seeds): confirmed.
- P6 (clamp inert without UMIs): confirmed, the three no-UMI outputs are
  byte-identical.

## Interpretation and next action

The cap-64 empty assembly is caused by the **rejection semantics**, not by
an empty upstream graph or by the number 64: clamp restores all four empties
and cap 128 behaves identically to clamp here. But a blanket clamp is not an
acceptable rule because it lowers mean truth31 by 1.27 points, well beyond
the predeclared 0.5-point bound, with two substantial regressions.

The precise next action is a **new predeclaration** for a targeted rule, for
example reject by default and fall back to clamp only when the reject result
would be empty, with the 25131/25146 regressions as explicit controls. That
experiment is motivated by this result but not established by it. No
production rule is proposed, nothing is integrated or enabled, and the
feature stays default-off.

## Limits

Native-only HXB2 synthetic evidence, one insert length, one pair depth and
48 fresh seeds resolve a rare event coarsely. Exact UMI equality is the
declared molecule identity, bounded by existing collision/error pools.
`COPYDIST` bounds seed-stage copies and `EXTDEC` records only rejected
extension decisions. Clamp admits amplification-dominated placements at
bounded weight, so recovery shows what rejection removed, not that clamp is a
good production rule. No MiCall, container, physical data, integrated frozen
panel, RAM, timing, qualification, Psi, admission, promotion or
default-enablement claim is made.
