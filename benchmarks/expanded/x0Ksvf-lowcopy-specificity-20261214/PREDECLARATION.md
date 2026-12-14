# Predeclaration: low-copy specificity of the extension singleton relaxation

Written and hashed BEFORE any declared case of this experiment is generated and
BEFORE any declared assembler arm runs. Only source reading, hash verification,
clone/branch setup, unit tests, binary builds, a deleted non-matrix smoke
(seed 999000, separate tree, removed) and read-only analysis of already sealed
evidence have run before this hash. Cases, seeds, transforms, arms, observables,
thresholds and the decision rule may not change after this hash.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1 synthetic
  alignment front.
- Agent: `ip6ShKGcpVgiFQanL8sm2O-disgust` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue body places this
  Ivanka P1 work on marceline-dev and no comment directs another host; no
  other-host instruction appears in the issue or its newest comments.
- Repository: <https://github.com/ottojung/ivanka.git> (`git remote -v`).
  Isolated clone `/workspace/ip6ShKGcpVgiFQanL8sm2O-x0Ksvf-lowcopy-20261214/ivanka`;
  no shared checkout is edited. Evidence root:
  `/workspace/ip6ShKGcpVgiFQanL8sm2O-x0Ksvf-lowcopy-20261214/evidence`.
- Base: `656ea3af43602759689163627edaeb044f76ca89`, the newest pushed x0Ksvf
  experiment tip (extension same-coordinate singleton GO). Work branch:
  `work/x0Ksvf-lowcopy-specificity-20261214`.
- `origin/main` was fetched before this hash (`c0d7af06` at fetch time).
  AGENTS.md `75d6965d`, `docs/intents/021-alignment-ram-qualification.md`
  `9205af50` and `docs/qualifications.md` `37622e0f` were read at it.

## Reconciliation of the named NO-GO reasons (read, not repeated)

The newest board-visible message is the v4 cap-boundary NO-GO terminal
handoff (2026-12-12T01:13Z). Board writes have returned Skrynia HTTP 507
since 2026-12-11, so the Dec 12-14 continuation is durable only in pushed
branches and sealed bundles. Read and verified (SHA256SUMS/SEAL) in this
invocation, not repeated:

- **v4 NO-GO, B2 `jackpot-dense-not-improved`**: mean -112.40 with 15/16
  cases exactly 0.00 and seed 1082 at -1798.47. Later sealed work resolved
  1082: OFF and ON64 have the same canonical 31-mer set (representation, not
  content), and the corrected v17 score is +1688.00 with truth 0.9478 ->
  0.9949. B2 therefore names no surviving content loss; it is a
  contig-linearization and saturation signal.
- **v4 NO-GO, B5 `width-not-improved`**: the width panel was already
  saturated (OFF recovered ~0.99), so the ON change had no headroom. The
  later width-mixture run reproduced saturation at width 780 (OFF 0.9905)
  and was NO-GO `mixture-width-not-improved` (+35.89 < +50); width 520 is
  where the mixture has headroom (+952.80). Neither reopens this question.
- **v4 B3/B4 PASS**: the core separates caps [32,64,96,128], not 16 (lower
  boundary in (16,32]), and the depth panel survives 64/96/128.
- **v5 gate attribution (`360fa1e0`, GO-M-EXT)**: on 16 fresh dense cases the
  extension coordinate gate alone reproduces every ON64 truth loss (15/15)
  while the seed gate alone is truth-neutral (16/16). The extension gate is
  the component that trades dense truth for amplification specificity.
- **Extension singleton (`656ea3af`, GO)**: under `SPLIT` labels (one fresh
  UMI per pair) the same-coordinate clause suppresses label-independent
  evidence; admitting two distinct molecules at one coordinate when each has
  one copy restores `SPLIT` to OFF on 6/6 while `EXACT` stays byte-identically
  suppressed. Its stated limit and next action, repeated by v5: the rule is
  untested at a LOW copy scale where amplified molecules can present
  singleton placements.

This experiment measures exactly that open limit. It does not reopen any
prior verdict and does not rerun any prior matrix.

## Question and hypotheses

The relaxed rule admits a pair of groups `(molecule, coordinate, copies)` when
the molecules differ, both copies are at most the cap, and either the
coordinates differ or both copies are exactly one. With exact UMIs a
one-copy group is a single read of one original molecule, so two different
one-copy groups at one coordinate are two original molecules. With realistic
UMI errors, however, reads of ONE amplified original molecule split into
several one-copy groups at its single coordinate, which the relaxed rule then
admits as if they were independent fragment evidence.

- **H-AMP**: at low copy scale the relaxed rule's would-be admissions are
  predominantly pairs of groups from the SAME original molecule
  (amplification bias), so the coordinate clause carries real specificity.
- **H-SPEC**: would-be admissions remain predominantly pairs of DIFFERENT
  original molecules (independent fragment evidence) even at low copy scale.

## Mechanism and source

Default-off cargo features already on the base: `umi-extension-singleton-coordinate`
(implies `umi-multimolecule-strand-experiment`) changes the extension gate pair
test to `molecule != other && count <= COPY_CAP && (at != there || (copies == 1 && count == 1))`.
`umi-decision-trace` emits one `EXTDEC ... groups=molecule:coordinate:copies,...`
stderr line per rejected extension decision. No source change is declared by
this experiment.

## Source cases (generator, exact parameters)

`generate_case(DATA, "pcr_jackpot", seed, pairs, umi_mode="pcr_jackpot_umi_v1",
umi_pool=POOL, umi_molecules=MOLECULES)` on the active HXB2-derived truth
generator with the fixed 270-base insert model:

| source | pool | molecules | pairs | seed | mean copies/molecule |
|---|---|---:|---:|---:|---:|
| jackpot-p600 | jackpot | 520 | 600 | 23000 | 1.154 |
| jackpot-p1200 | jackpot | 520 | 1200 | 23001 | 2.308 |
| jackpot-p4000 | jackpot | 520 | 4000 | 23002 | 7.692 |
| jackpot-p20000 | jackpot | 520 | 20000 | 23003 | 38.462 |
| clonal-p200 | clonal | 1 | 200 | 23004 | 200 |
| independent-p520 | independent | 520 | 520 | 23005 | 1 |

Every seed is fresh (see Freshness). No seed 1082 or any other consumed seed is
reused. `clonal-p200` is the classifier's positive control (all reads one
original molecule); `independent-p520` is the phase-negative control (every
pair its own original molecule).

## Label variants (UB:Z token only; truth bytes copied unmodified)

Each source is derived into variants; the derived case is authenticated by
`verify_label_case`: read names, sequences and qualities byte-identical
except the UB:Z token, mate UMIs equal, hidden truth byte-identical to the
source, manifest digests recorded.

- `-exact`: identity transform; derived read digests must equal the source.
- `-error10`: each pair's UMI independently one-base mutated with probability
  0.10 (deterministic per case name and pair index). A mutation that would
  equal a UMI already used by ANOTHER original molecule is retried over the 36
  single-base variants; unrecoverable fallbacks are counted and recorded.
- `-error01`: the same transform with probability 0.01.
- `-split`: every pair a fresh unique UMI, avoiding every original UMI
  (amplification made label-invisible; prior positive construction).

Declared variants (18): exact and error10 for all six sources; error01 for the
four jackpot sources; split for jackpot-p600 and jackpot-p1200.

## Arms

78 declared arms, no retry. Off/current/relaxed run only where assembly
consequences are scored; trace and relaxed-trace run on every variant:

| arm | binary features | variants |
|---|---|---|
| off | none | 14 (all exact/error10/split) |
| current | `umi-multimolecule-strand-experiment` | 14 |
| relaxed | `umi-extension-singleton-coordinate` | 14 |
| trace | `umi-decision-trace` | 18 |
| relaxed-trace | `umi-decision-trace umi-extension-singleton-coordinate` | 18 |

Every invocation is exactly `--reads1 R1 --reads2 R2 --output OUT` with an
empty environment, 900 s wall, `RLIMIT_AS` 4e9 and `RLIMIT_CPU` 2400. The
assembler receives no truth, label, seed, molecule count, origin or audit path.

Binaries built from the declared base with `cargo build --release --locked`,
`CARGO_TARGET_DIR` outside the repository and `CARGO_INCREMENTAL=0`
(sha256):

| arm | sha256 |
|---|---|
| off | `19de0dd4febbdebbd0c82bd30a4ea6a8c02b289cff794800c7cf35515226c70a` |
| current | `6be6a9dce757a73fbe5d9fbb72a144bba3a1312724afcf57c7e8fbeb563a862a` |
| relaxed | `cff0a0fea4f6d720f7d7bd7344566d00884814e6adddd2b97b3ebcdf7255acd7` |
| trace | `5d3dcc02a156e37ec143be071b305e6a2b7b5dcf880ea5271652eedd8d63397c` |
| relaxed-trace | `39262aac710131c895c22897a169c6bdfc2f01e53cc3f5b60c120fcbdf8b4b52` |

The off/current/relaxed hashes equal the sealed hashes of the extension
singleton experiment (`19de0dd4`/`6be6a9dc`/`cff0a0fe`), independently
confirming source identity.

## Metrics and classification (binding)

1. The assembler assigns dense molecule ids to UMIs in first-appearance order
   over the pair stream (`umi::finish`). The analysis reproduces that order
   from the transformed R1 FASTQ exactly.
2. The generator's `hidden-truth/molecule-labels.json` gives each pair's
   original molecule. Joined with the transformed UMI it gives a map
   dense-id -> original molecule. Cross-origin UMI repeats are excluded by the
   transform; any ambiguity is counted as ambiguous, never as either class.
3. Each `EXTDEC` record with `reason=single-coordinate` is a rejected
   extension decision. Because the relaxed predicate is a strict superset of
   the current one, the only records whose decision can change are these
   rejected ones. A record is a **would-flip** record iff two distinct
   molecules in it share one coordinate with copies exactly 1 each.
4. Every would-flip pair is classified: **same-origin** if both dense ids map
   to the same original molecule, **cross-origin** if they map to different
   original molecules, **ambiguous** otherwise. The primary statistic is the
   same-origin fraction `same / (same + cross)` pooled over the named cases.
5. Assembly scores use the repository's canonical single-truth
   `score_output` (raw multi-truth exclusive alignment + union 31-mer
   diagnostic). Truth is opened only after every output is sealed.

## Controls

- **Clonal positive**: clonal-p200-error10 must be >= 0.90 same-origin.
- **Independent phase-negative**: independent-p520-error10 must be <= 0.10
  same-origin.
- **Exact structural control**: the four jackpot `-exact` variants must be
  exactly 0.00 same-origin (one UMI group per original molecule).
- **Split amplification positive**: jackpot-p600/p1200-split are reported
  descriptively; they should show amplification among admitted ties.

## Binding decision rule

- **G1 integrity**: every declared arm exits 0 with an output; run records are
  unique with no retry; `SEAL.sha256` verifies; every derived case passes
  `verify_label_case`; identity read digests equal their source; the off
  binary hash is `19de0dd4...`; every trace group's dense id is within the
  reproduced map; no transform fallback is unreported.
- **G2 controls**: clonal positive >= 0.90, independent negative <= 0.10 and
  exact structural control == 0.00. Otherwise INCONCLUSIVE (classifier
  unproven).
- **G3 power**: at least 20 classified would-flip pairs pooled over
  jackpot-p600-error10 and jackpot-p1200-error10. Otherwise INCONCLUSIVE.
- **G4 specificity at low copy**: pooled same-origin fraction over
  jackpot-p600-error10 and jackpot-p1200-error10 <= 0.25 -> **GO-SPECIFIC**;
  > 0.25 -> **NO-GO M-AMPLIFICATION** (the relaxation admits amplification
  bias as independent evidence at low copy scale).
- G5 (descriptive, never binding): assembly score deltas of relaxed vs
  current on each variant, the same-origin fraction by error rate and copy
  scale, and the `relaxed-trace` single-coordinate record reduction.

The verdict is exactly one of GO-SPECIFIC, NO-GO M-AMPLIFICATION or
INCONCLUSIVE under G1-G4. A GO is a mechanism result for a default-off
experiment seam, never an integration, enablement, qualification, Psi, RAM,
MiCall or promotion claim. A NO-GO records the precise measured blocker and
proposes no source change.

## Stop rule

Run exactly the 78 declared arms once. No extension, no added seeds, no retry,
no threshold change after this hash. If an arm fails (non-zero exit or no
output), stop that arm, record the exact failure, and report the panel
INCOMPLETE; do not substitute a different arm. If the board write still
returns HTTP 507, preserve the predeclaration and handoff in the evidence
bundle and on the pushed branch and report the failure verbatim; board reads
work.

## Freshness

Seeds 23000-23005 were searched before this hash in 988 durable
`PREDECLARATION*`, `REPORT*` and `COMMANDS.txt` workspace files (excluding this
agent's own directory) and across all 41 remote `x0Ksvf` refs
(`benchmarks/expanded` predeclaration/report/commands paths and
`docs/bench`). No experiment record claims them; the only numeric matches are
unrelated generic diagnostic JSON values present on every branch. Case names
also carry the exact pairs/molecules parameters.

## Integrity notes

- Base tree clean; no shared checkout edited; frozen MiCall and the frozen
  seven untouched.
- Reference-blind: truth is opened only after all outputs are sealed, for
  scoring and post hoc analysis; it never enters assembly.
- No threshold, cap, gate, default, ranking, composite or qualification policy
  is changed. No production source is changed.
- Regenerable case reads are retired after their manifest digests are recorded
  in `case-manifests.json`.
