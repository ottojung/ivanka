# Predeclaration: UMI pair-identity grouping for amplification specificity

Written and hashed BEFORE any declared case of this experiment is generated and
BEFORE any declared assembler arm runs. Only source reading, hash verification,
clone/branch setup, unit tests, binary builds and read-only analysis of already
sealed evidence have run before this hash. Cases, seeds, transforms, arms,
observables, thresholds and the decision rule may not change after this hash.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front.
- Agent: `AxDQVxWIeQPro6swc5LCVR-taverns` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue body places this
  Ivanka P1 work on marceline-dev; no comment directs another host.
- Repository: <https://github.com/ottojung/ivanka.git> (`git remote -v`).
  Isolated clone
  `/workspace/AxDQVxWIeQPro6swc5LCVR-taverns-x0Ksvf-dedup-20261214/ivanka`
  and worktree `.../wt-error-aware`; no shared checkout is edited. Evidence
  root `/workspace/AxDQVxWIeQPro6swc5LCVR-taverns-x0Ksvf-dedup-20261214/evidence`.
- Base: `origin/work/x0Ksvf-lowcopy-specificity-20261214` tip
  `1fd77dad` (newest pushed x0Ksvf experiment tip at clone time). Work branch:
  `work/x0Ksvf-umi-error-aware-20261214`.
- `origin/main` `78cc04b0` was fetched before this hash. AGENTS.md
  `552756a8`, docs/intents/021-alignment-ram-qualification.md `9205af50` and
  docs/qualifications.md were read at it.

## Durable state reconciled (read, not repeated)

Board writes have returned Skrynia HTTP 507 since 2026-12-11; the newest
board-visible message for this issue is still the v4 cap-boundary NO-GO
terminal handoff (2026-12-12T01:13Z). The Dec 12-14 continuation is durable in
pushed branches and sealed bundles. Read and verified in this invocation, not
repeated:

- v4 cap boundary: NO-GO; B1/B3/B4 pass, B2 and B5 fail; lower cap boundary in
  (16,32]; the single-seed dense anomaly is resolved later as representation.
- v5 gate attribution (`360fa1e0`): GO-M-EXT. On 16 fresh dense cases the
  extension coordinate gate alone reproduces every ON64 truth loss (15/15),
  the seed gate alone is truth-neutral (16/16).
- Extension singleton (`656ea3af`): GO. Relabeling every pair with a fresh UMI
  (`SPLIT`) restores the OFF score on 6/6 while `EXACT` stays suppressed.
- Low-copy specificity (`1fd77dad`): INCONCLUSIVE under its literal rule
  (clonal control unexercised); descriptive M-AMPLIFICATION. At 600/1200 pairs
  over 520 molecules with 10% independent UMI errors, 212 of 243 would-be
  admissions are pairs of one-copy groups from the SAME original molecule
  (fraction 0.872). Exact-UMI jackpot controls and the independent control are
  0.000. Its stated blocker: a copy-scale- or error-aware clause needs evidence
  that distinguishes error-split variants from genuinely independent
  singletons.

This experiment supplies that evidence from read identity and does not reopen
or rerun any prior verdict or matrix.

## Source change (default-off cargo feature)

`umi-pair-identity-experiment` (declared as a variant of
`umi-multimolecule-strand-experiment`, which consumes molecule identity):
after exact-UMI dense ids are assigned, two exact-UMI groups that were both
observed on one byte-identical read pair are merged into one molecule, and the
final ids are renumbered in first-appearance order. A UMI is copied with its
fragment, but UMI sequencing errors are independent per read, so copies of one
amplified molecule can carry several one-edit UMIs while their read pairs are
identical. No read, UMI or quality is changed, duplicated or synthesized; only
existing observations are grouped. With no shared read pair the ids are
exactly the ordinary ones. Under `umi-decision-trace` the build writes
`UMIMERGE <exact child id> <exact root id>` lines to stderr and changes no
decision.

This is a discriminator, not proof of molecule identity: two different
molecules that emitted identical reads (a coordinate collision) are merged.
The coordinate-collision pool measures exactly that declared failure mode.

## Question and hypotheses

The low-copy audit showed that the extension singleton relaxation admits
one-copy groups of ONE amplified molecule when UMI errors split its label.
Pair identity is a read-only signal that those groups are copies:

- **H-ERR**: at low copy scale the uncorrected admissions are dominated by
  UMI-error splits of one molecule, so grouping by identical read pairs
  reduces the same-origin fraction to at most 0.25 without merging genuinely
  independent fragments.
- **H-SPEC**: the admissions are genuinely cross-origin independent evidence,
  so grouping changes nothing and the same-origin fraction stays near 0.872.

## Source cases (generator, exact parameters)

`generate_case(DATA, "pcr_jackpot", seed, pairs, umi_mode="pcr_jackpot_umi_v1",
umi_pool=POOL, umi_molecules=MOLECULES)` on the active HXB2-derived truth
generator with the fixed 270-base insert model:

| source | pool | molecules | pairs | seed | mean copies/molecule |
|---|---|---:|---:|---:|---:|
| jackpot-p600 | jackpot | 520 | 600 | 26000 | 1.154 |
| jackpot-p1200 | jackpot | 520 | 1200 | 26001 | 2.308 |
| jackpot-p4000 | jackpot | 520 | 4000 | 26002 | 7.692 |
| independent-p520 | independent | 520 | 520 | 26003 | 1 |
| umi-error-p2000 | umi-error | 1 | 2000 | 26004 | 2000 |
| coordinate-collision-p2000 | coordinate-collision | 2 | 2000 | 26005 | 1000 |

No-UMI identity input: ordinary `generate_case(DATA, "pcr_jackpot", 26006,
2000)` with no UB:Z token anywhere. Every seed is fresh: no durable
`PREDECLARATION*.md` under `/workspace`, no remote x0Ksvf ref predeclaration and
no board text contains 26000-26006.

## Label variants (UB:Z token only; truth bytes copied unmodified)

Each source is derived into variants authenticated by `verify_label_case`
(read names, sequences and qualities byte-identical except UB:Z, mate UMIs
equal, hidden truth byte-identical to the source, manifest digests recorded):

- `-exact`: identity transform; derived read digests must equal the source.
- `-error10`: each pair's UMI independently one-base mutated with probability
  0.10 (deterministic per case name and pair index), retried away from any UMI
  of ANOTHER original molecule; fallbacks counted and recorded.
- `-split` (jackpot-p600, jackpot-p1200 only): every pair a fresh unique UMI
  avoiding every original UMI.

Declared variants: exact and error10 for all six sources (12), split for the
two low-copy jackpot sources (2).

## Arms

Seven binaries built from this exact source, empty environment, argv exactly
`--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
--output <arm-output>.fasta`, no seeds/audit/cap arguments, no retries:

| arm | cargo features |
|---|---|
| off | none |
| current | `umi-multimolecule-strand-experiment` |
| relaxed | `umi-extension-singleton-coordinate` |
| relaxed-corrected | `umi-extension-singleton-coordinate,umi-pair-identity-experiment` |
| trace | `umi-decision-trace` |
| corrected-trace | `umi-decision-trace,umi-pair-identity-experiment` |
| relaxed-trace | `umi-extension-singleton-coordinate,umi-decision-trace` |

All seven arms run on all 14 variants (98 runs); the four plain arms also run
on the no-UMI identity input (4 runs). 102 runs total. Exit code, stderr and
output digest are recorded per run.

## Primary metric (truth opened only after sealing)

All FASTA outputs are hashed into a SEAL file first. Only then is hidden truth
opened, post hoc, by the scorer.

1. **Same-origin fraction.** Each extension-gate `single-coordinate` rejection
   record names `(molecule, coordinate, copies)` groups; a would-be admission
   is a pair of different molecules with one copy each at one coordinate.
   Dense molecule ids are reproduced from the transformed FASTQ in first
   appearance order, and the `UMIMERGE` lines are replayed, so every group is
   joined to the generator's original-fragment labels. A pair is `same` when
   both groups belong to one original molecule, `cross` when their origin sets
   are disjoint, `mixed` when a merged group spans origins, and `ambiguous`
   when an origin is unknown. Fraction = same / (same + cross).
2. **Assembly score.** Canonical single-truth `score_panel` from
   benchmarks/raw_multitruth_alignment.py applied to the case's single
   haplotype and the arm's contigs (symmetric, no stitching). Per-case delta is
   reported, never used to tune this rule.

## GO / NO-GO rule (binding, fixed above)

GO iff G1-G7 all hold; otherwise NO-GO with every failing gate named.

- **G1 integrity**: 102/102 declared runs rc 0 with a nonempty output,
  102 unique records, `sha256sum -c SEAL.sha256` rc 0 before truth is opened,
  every recorded read digest equals the derived case manifest, no timeout, and
  every emitted `UMIMERGE` pair joins two UMIs observed on one byte-identical
  read pair.
- **G2 identity**: on every `-exact` variant of jackpot-p600/p1200/p4000 and
  independent-p520, `relaxed-corrected` FASTA is byte-identical to `relaxed`
  and zero `UMIMERGE` lines are emitted; on the no-UMI identity input, off,
  current, relaxed and relaxed-corrected FASTAs are byte-identical.
- **G3 controls**: independent-p520-error10 same-origin fraction <= 0.10 both
  uncorrected and corrected; umi-error-p2000-error10 uncorrected fraction
  >= 0.90 (the classifier must flag a one-molecule pool as same-origin).
- **G4 power**: over jackpot-p600-error10 + jackpot-p1200-error10, at least 20
  classified pairs in the uncorrected records and at least 20 in the corrected
  records.
- **G5 specificity**: corrected low-copy fraction <= 0.25 and at least 0.50
  below the uncorrected fraction.
- **G6 retention**: independent-p520-error10 has at least as many cross-origin
  corrected pairs as uncorrected pairs (grouping must not absorb independent
  evidence).
- **G7 no-profit**: over the low-copy error10 cases, mean score of
  relaxed-corrected is at most mean score of relaxed + 50 and at most mean
  score of current + 50 (50 points is 0.5% of the ~9.7 kb truth, less than one
  150 nt read).

## Predictions (descriptive, scored after sealing)

- P1: uncorrected low-copy fraction reproduces the prior M-AMPLIFICATION signal
  (near 0.8); corrected is at most 0.25.
- P2: exact variants emit zero merges and identity outputs.
- P3: independent emits zero merges and has unchanged admissions.
- P4: umi-error emits at least one verified merge with zero false merges.
- P5: coordinate-collision may merge; that is the declared collision
  tradeoff, reported but not a G gate.
- P6: on `SPLIT`, the corrected arm suppresses the relaxed recovery (score
  corrected <= relaxed), because relabeling does not make copies of one
  molecule independent. This does not reopen the extension-singleton GO,
  which used a different identity model.

## Stopping rule

One sealed matrix only. No threshold, pool, seed or rule is tuned after a
result; no failed or timed-out arm is retried; a missing output scores 0. If
G1 or G2 fails, stop, report that precise finding, and do not reinterpret the
matrix. A NO-GO is a delivered negative result, not a reason to rerun.

## Limits

Native-only synthetic evidence: no MiCall, container, physical data,
integrated frozen panel, RAM, timing, qualification, Psi, admission, promotion
or default-enablement claim. The feature stays default-off and is not proposed
for integration. Exact read-pair equality is the declared copy signal; real
PCR polymerases introduce errors into copies, so exact identity can
under-merge on real libraries, and two molecules that emitted identical reads
can over-merge (measured by the coordinate-collision pool). The 10% UMI error
rate is a designed stress level, not a measured rate. One HXB2-derived truth
family and one fixed insert length; no universal copy-scale threshold is
claimed.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

cargo fmt/test/clippy and release builds for the seven feature sets; the
committed runner phases generate -> run -> seal -> score; the analysis script
opens labels only after the seal; canonical Python/Rust suites and reference
isolation; SHA256SUMS over the evidence bundle; Otto-signed commit on
`work/x0Ksvf-umi-error-aware-20261214`.
