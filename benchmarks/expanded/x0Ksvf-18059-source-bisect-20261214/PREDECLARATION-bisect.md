# Predeclaration: source bisection of the seed-18059 ON64 change

Written and hashed BEFORE any case is generated or any assembler binary is
built or run for this experiment. Source reading, git history inspection and
verification of already-sealed evidence ran before this hash. If implementation
or runner bugs are found later, they may be fixed before the first declared arm,
but the case, commit set, arms, metric and decision rule below may not change.
Any such change requires a new predeclaration.

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board)
- Agent: `3pk6FRXtH91v8xmwgAfXDq-gasped`
- Host: `marceline-dev` (verified by `hostname`; the issue places this Ivanka
  P1 work there and no durable direction says otherwise)
- Repository: <https://github.com/ottojung/ivanka.git>, my own isolated clone
  `/workspace/3pk6FRXtH91v8xmwgAfXDq-gasped-x0Ksvf-source-bisect-20261214/ivanka`
  (no shared checkout edited)
- Current default branch at start: `origin/main`
  `b0acd35edbd213938fa21320c58fe9c71506bac6`; `AGENTS.md` sha256
  `75d6965de4517c5a8a6f0edf593e006819693a0e51d6986f3ad33c6a82e8367f` and
  `docs/intents/021-alignment-ram-qualification.md` sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747` read
- Prior durable state reconciled, not repeated: the Dec 12-14 x0Ksvf
  continuation is durable only in pushed branches and sealed bundles because
  board writes have returned Skrynia HTTP 507. The newest bundle is
  `/workspace/WLrFRYSLzHYhHNvR05X0eA-suffering-x0Ksvf-18059-20261214/evidence`
  (`SHA256SUMS` 56/56 verified in this invocation; `PREDECLARATION-18059.md`
  sha256 `0669ec6121c7b4c1f6c27e829fa697ffc1d61bb3be583a8b4876ae3bab8b0347`;
  REPORT verdict NO-GO with named reasons G3/G5). Its REPORT explicitly names
  this bisection as the next step: the 18059 ON64 regression was removed by
  source drift between `b78b17df` and `360fa1e0` and no commit was claimed
  responsible. The v4 cap-boundary bundle itself
  (`/workspace/ekQ7GrZpTFKQcKvR1YKcNu-glances-x0Ksvf-cap-boundary-20261211/evidence`,
  `SHA256SUMS` 1348/1348) is no longer present on this host, so it cannot be
  re-verified here; its pushed branch tip `b78b17df` is used instead and the v4
  matrix is NOT rerun or rescored.

## Question

The 18059 dense-jackpot case (`pcr_jackpot-jackpot-m520-s18059`, 20000 pairs,
M=520) assembled by the default-off UMI strand experiment (`ON64`,
`--features umi-multimolecule-strand-experiment`, primary copy cap 64)
produced, at source `b78b17df`, truth31 `0.948088` and `d_circ` `-337.25`
(sealed prior). At source `360fa1e0` it produces truth31 `0.993576` and
`d_circ` `+261.96` (sealed 18059 bundle). Which source commit in
`b78b17df..360fa1e0` changes the ON64 result on this fixed case?

## Fixed input case

Generate once with the benchmark generator from source `360fa1e0`:

```
generate_case(data_root, "pcr_jackpot", 18059, 20000,
              umi_mode=PCR_JACKPOT_UMI_MODE, umi_pool="jackpot",
              umi_molecules=520)
```

and verify every pinned manifest digest (from the sealed prior
`case-manifests.json`):

- `reads/R1.fastq.gz` `29fe15c0503aaa89eeeea4d1fc9e3f201a4510ba3f24d2951b87279a5e7876a0`
- `reads/R2.fastq.gz` `6eafe7b5a6472a18d27b5749c10da7614a2894bfd3fffa491d38f14a8ae9c855`
- `hidden-truth/haplotypes.fasta` `dad339daeac6b9240af9328d566080ab46b5012fbb1a5af6cadb04da2f999bda`
- `hidden-truth/molecule-labels.json` `ac8fd68e9e52b270bb09a1b3278d34c6a1c027675157df4145b9938b0b53fe39`

The same generated reads are given to every arm. Truth is never passed to a
binary; it is opened only after sealing.

Control case `pcr_jackpot-jackpot-m520-s1083` (same generator, pinned
`reads/R1.fastq.gz` `b0e3fc36...`, `reads/R2.fastq.gz` `8b4359b5...`,
`hidden-truth/haplotypes.fasta` `bc1ad8bc...`) runs OFF and ON64 at the two
endpoint sources only.

## Commit set (fixed by rule before any build)

`S` = both endpoints plus every first-parent commit in
`git rev-list --first-parent --reverse b78b17df..360fa1e0` whose diff touches
`src/` (`git show --stat --format='' <c> -- src` non-empty). Enumerated by
source reading: exactly four such commits, giving, in topological order:

1. `b78b17df` (endpoint, v4 NO-GO tip)
2. `532702ca` Index molecule labels by pair from read ids in extension support
3. `e6077b08` Make the UMI seed and extension coordinate gates independently selectable
4. `02aa0a2e` Trace per-decision admissibility rejections for the seed-1082 path exchange
5. `c8b48215` Compile the seed coordinate gate without the extension gate
6. `360fa1e0` (endpoint, v5 fixed source)

Each commit is checked out in its own git worktree of my clone. No commit is
skipped or added after results are seen; if the rule's enumeration changes
because the remote history moved, the experiment is INVALID rather than
re-selected.

## Arms

For every `s` in `S`, build ON64:
`cargo build --release --locked --features umi-multimolecule-strand-experiment`.
For the endpoints `b78b17df` and `360fa1e0`, also build OFF: plain
`cargo build --release --locked` (no features). If the first ON64 transition
is at commit `C`, additionally build OFF at `C` as a control. All builds use
one explicitly owned disposable `CARGO_TARGET_DIR` under my working directory,
`CARGO_INCREMENTAL=0`, and no source edit.

Run every declared binary with an empty environment and argv exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm>.fasta` (reads only; no seeds, audit, mas or cap arguments).
18059 runs: ON64 at all six commits; OFF at the endpoints and, contingently,
at `C`. 1083 runs: OFF and ON64 at the two endpoints. Exit code, stderr log and
output digest are recorded; no retries; a missing/empty output scores 0.

## Metric (truth opened only after sealing)

All FASTA outputs are hashed into `SEAL.sha256` and verified with
`sha256sum -c` before any truth is opened. Then, post hoc, using the case's
single haplotype panel and `benchmarks.raw_multitruth_alignment.score_panel`:

- `score(arm)` = `score_panel(panel, contigs(arm))["score"]`
- `truth31(arm)` = fraction of canonical truth 31-mers covered by the arm
- `d_lin(arm)` = `score(arm) - score(off)`
- `d_circ(arm)` = `score([c+c for c in contigs(arm)]) - score([c+c for c in contigs(off)])`

The primary discriminator is the ON64 output sha256; score and truth31 are
descriptors.

## Validity anchors (must hold before any attribution)

- V0: every pinned 18059 and 1083 digest matches exactly.
- V1: every declared arm exits rc 0 with a non-empty output; SEAL verifies
  100%; each (arm, commit) record is unique.
- V2: ON64 at `b78b17df` reproduces the sealed prior descriptors,
  `truth31` within `5e-7` of `0.948088` and `d_circ` within `0.01` of
  `-337.25`.
- V3: OFF at `b78b17df` and `360fa1e0` (and `C`) are byte-identical to each
  other. A failure is reported separately as an ordinary-path change and no
  UMI-gated attribution is made.

If V0/V1/V2 fail, the verdict is INCONCLUSIVE or INVALID and no commit is
attributed.

## Binding decision rule

Let `P(s)` be true iff `sha256(ON64 18059 output at s)` differs from that at
`b78b17df`. Report `T = [s in S : P(s)]` and the first `s*` in topological
order with `P(s*)` true and `P(previous)` false.

- If V0-V3 hold and exactly one transition exists, verdict
  **BISECTED**: `s*` is the commit that changes the ON64 result on 18059.
- If V0-V3 hold but more than one transition exists, verdict
  **MULTIPLE-TRANSITIONS**: report every boundary; no single commit is
  attributed.
- If V2 fails, **INCONCLUSIVE** (prior behavior not reproduced).
- If V0/V1/V3 fail, **INVALID** (with the specific failure named).

## Predeclared predictions (descriptive, not binding)

- P1: the ON64 transition is at `532702ca`, because it is the only commit in
  `S` that changes extension-support molecule accounting on the ordinary
  (non-trace) path. `e6077b08` is a claimed behavior-preserving split,
  `02aa0a2e` adds stderr tracing only when `umi-decision-trace` is enabled
  (not enabled here), and `c8b48215` changes only the seed-only configuration.
- P2: OFF is byte-identical at every tested commit.
- P3: the ON64 result at `b78b17df` is the sealed prior value and the ON64
  result at `360fa1e0` is the sealed 18059 bundle value.

## Limits

- Native-only synthetic evidence for a default-off experiment seam. No
  integrated frozen-MiCall panel, no qualification, no promotion, no
  default-enablement proposal. The feature stays default-off.
- One fixed case (seed 18059) and one control (1083). A transition on this
  case need not be the only effect of the named commit on other cases; the
  claim is exactly about this case.
- `d_circ` is known from the 18059 bundle to have non-zero rotation origin
  sensitivity (`+91.790` per non-zero rotation); it is a descriptor, not a
  gate here.
- No gate, threshold, default policy, MiCall, RAM or Psi rule is changed.
