# Anchored read-extension terminal witness (predeclaration)

Issue: `sUxztdxWlWpK5G5m0uzYEJ-incline` "[Ivanka P1] Read-supported terminal
redundancy versus genuine biological repeats".
Owner: `agent-nDvZauk6HkifCm1cKcWJd1-schemes` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified).
Repository: <https://github.com/ottojung/ivanka.git>.
Branch: `work/sUxz-nDvZ-anchored-witness`, from `origin/maxloop/next`
`bd9eb6f50d411dbc270a8b6e8ae815908fe864bb`.
`origin/main` at predeclaration: `f1b41dd5dacd38753144d8fb3e328dee9e880a1c`.
Work root: `/tmp/opencode/nDvZ-sUxz-20261223`.
Toolchain: rustc 1.93.0, cargo 1.93.0.

Binding documents read at `origin/main` `f1b41dd5`: `AGENTS.md` (sha256
`d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`) and
`docs/intents/021-alignment-ram-qualification.md` (sha256
`9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`). P0 is not
reopened; no RAM is recovered or optimized; no MiCall, gate, threshold,
qualification, frozen-evidence or resource-policy change is made.

Status: predeclaration only. No case of the panel below has been generated and
no arm has run. This is native development evidence, not a qualification, not a
QMET! claim and not a P1 pass.

## 1. Recovery and the lines not rerun

The sealed lines are reused read-only and not rerun or re-scored:

- The terminal-copy trim line is NO-GO: the fresh-case confirmation was
  FALSIFIED (genuine-repeat controls trimmed), the presentation variants
  (tail/rotate/lap) were measured negative or zero, and the cycle-linearization
  model was falsified (contig `P M P T`, no exact suffix-prefix closure).
- The attribution line (H092-H095 and the per-case budget) sealed FAIL-INVALID
  at P2/P5; its blocker is the fixed single-parent floor, not budget
  allocation. This experiment does not touch near-copy admission, the
  component-near-copy budget, or any of those burned seed blocks.
- Period windows require >= 12000 nt and were inert on the 464-case cohort.

This is a genuinely different read-derived decision, not a retune of the
positional-junction detector: that detector required the fixed 100 nt window
centred on the suspect junction to be absent. The new witness never tests a
fixed window. It anchors original reads in the middle (always right of the
junction, through the existing exact overhang scan) and compares the observed
left continuation against the claimed prefix. A read may testify with only 32
bases, and the decision is three-valued with a conservative default.

## 2. Mechanism (fixed here, before any arm)

New default-off Cargo feature
`terminal-extension-witness-experiment = ["terminal-polish-experiment"]`.
It does not change behaviour with the feature off. Files:

- `Cargo.toml` (feature declaration only)
- `src/assembler/run/read_backed/output/polish/mod.rs` (module and one call
  at the end of `polish`, after nesting)
- `.../output/polish/terminal_extension/mod.rs` (structure detection, decision)
- `.../terminal_extension/witness.rs` (anchored read extension)
- `.../terminal_extension/trim.rs` (entry application)
- `.../terminal_extension/tests.rs` (focused witness tests)

For each emitted entry `S`, in order:

1. **Structure.** Find the longest exact repeated prefix: the largest `L >= 200`
   such that `S[0..L] == S[O..O+L]` for some `O >= L + 1000`, with
   `O + L + 200 <= len(S)`. If none, keep `S`.
2. **Anchored query.** Let `Q = rc(S[L..L+100])` and `E = rc(S[0..L])`.
   `Q` starts just right of the junction, so a read overlapping it is anchored
   in the middle, never in the suspect prefix.
3. **Witness.** Through `reads.overhangs_with_ids(Q)` collect the exact
   read extensions past `Q` (the read suffix beyond the anchor, in read
   orientation). For each extension `T` with `|T| >= 32`, compare
   `T[0..min(50,|T|)]` with `E[0..min(50,|T|)]` and call it agreeing when
   `matches * 100 >= compared * 90`.
   - `Some(true)` if any extension agrees,
   - `Some(false)` if extensions exist but none agrees,
   - `None` if no extension reaches 32 bases.
4. **Decision.** Drop the leading `L` bases only on `Some(false)`. Keep on
   `Some(true)` (read-supported junction) and on `None` (no testimony: a
   coverage hole can never justify a trim). Update the header `len=`.

The rule uses only Ivanka's own contig sequence and original reads. No truth,
reference, score, case name, family or genome size enters the assembler.

Design disclosure: on the burned canonical cohort (design only, before this
predeclaration) the current base emitted seven structures that satisfy the old
rule's structural guards; for all seven, anchored reads matched the claimed
prefix at 100% over the available 43 bases, i.e. the junction is real and the
old fixed 100 nt window failed only because the linear truth origin was 43
bases away. This motivated the anchored formulation; the fresh panel below is
the only measurement.

## 3. Fresh seed block

Selection rule (same census rule as H093/H095/H092/Isr6, fixed before looking
at any arm): scan text files with extensions `md txt json jsonl log sha256 tsv
py yaml yml toml csv sh rs fna fasta out err` under `/tmp/opencode` (depth 5,
size <= 2 MB), `/home/lubko/.local/state/antonina` (depth 8, <= 2 MB),
`/home/lubko/.config` (depth 8, <= 2 MB) and `/workspace` (depth 6, <= 1 MB);
collect tokens matching `\bs[0-9]{3}\b`; exclude every burned block; take the
largest maximal free run (ties: lowest start) and its middle 8 seeds.

**Result: `s380..s387`.**

- 638 distinct `sNNN` tokens are used in the scanned corpora now
  (`census.py`, `census.log`, `census-block.txt` in the work root).
- Largest free run `s368..s399` (length 32), middle 8 = `s380..s387`.
- 0 exact token hits; the only name-scan hit is
  `/home/lubko/.local/state/antonina/agents/f8jhFNDaLGI6tHaVs386xO-disregard`,
  an incidental substring of an agent identifier, not a seed or case
  reference.

Burned blocks excluded: `s000..s015`, `s144..s159`, `s160..s175`,
`s176..s191`, `s192..s207`, `s224..s239`, `s240..s255`, `s256..s271`,
`s272..s287`, `s288..s303`, `s304..s319`, `s320..s335`, `s412..s419`,
`s512..s527`, `s544..s559`, `s560..s575`, `s576..s591`, `s608..s623`,
`s724..s739`, `s780..s787`.

## 4. Panel (fixed before generation)

40 fresh synthetic cases on `s380..s387`, `pairs=10000`, default HXB2 v4 truth
model, generated by `benchmarks.expanded.synthetic.generate_case` at the base:

- 32 multi-truth: `complex_mixture`, `equal_strains`, `minority_30pct`,
  `hcv_hiv_30pct` x `s380..s387`.
- 8 single-truth controls: `coverage_hole`, `cycle_bursts`, `pcr_jackpot`,
  `tandem_repeat` x `s380..s381`.

`panel/cases.txt` and `panel/manifests.json` digests are posted in the
ADDENDUM before the first arm. Every manifest, R1 and R2 is re-hashed
immediately before its arm and a mismatch aborts.

## 5. Binaries (rustc 1.93.0, cargo 1.93.0)

Built with `CARGO_INCREMENTAL=0 CARGO_PROFILE_DEV_DEBUG=0 --release --locked`:

| arm | purpose |
| --- | --- |
| A | base default at `bd9eb6f5` (detached base worktree) |
| B | branch with `terminal-extension-witness-experiment` |
| C | branch default (feature off) |

Materialized sha256 values are posted in the ADDENDUM before the first arm.

## 6. Arms (fixed before measurement)

One arm per case per binary A, B, C = 120, plus one determinism canary repeat
for A and for B on `equal_strains-s380` = 122 arms total, one at a time:

    env -i HOME=/home/lubko PATH=<fixed> TMPDIR=/tmp \
      prlimit --as=4000000000 --cpu=2400 timeout 2400 <binary> \
      --reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz \
      --output <arm>/contigs.fasta

No arm is rerun; no rescore-only event. Binary, manifest, R1 and R2 are
re-hashed immediately before each arm.

## 7. Scoring (post hoc only; unchanged evaluator)

Repository `benchmarks.raw_multitruth_alignment.score_panel` on each emitted
FASTA after assembly, with the case `manifest.json` and
`hidden-truth/haplotypes.fasta` through `benchmarks.expanded.score.reference_truths`.
Repository first on `sys.path`; `benchmarks/project_references.py` is taken
from the repository. Evaluator files at the branch tip:

- `benchmarks/raw_multitruth_alignment.py` sha256 `59d4ed55...32e973`
- `benchmarks/expanded/score.py` sha256 `95aad29c...070b15`
- `benchmarks/project_references.py` sha256 `1b01adad...fec7a2`
- `benchmarks/reference_panel.py` sha256 `b8307caf...5c5e`

No evaluator file is modified. Truth never reaches the assembler. The
alignment backend is the repository's optional parasail accelerator
(parasail 1.3.4, numpy 2.4.6) in a local regenerable venv; it is a numerical
accelerator only, and the exact revision string is preserved with every score.

## 8. Predicates (fixed before measurement)

- **P0 INTEGRITY:** 122/122 arms rc=0 with a non-empty FASTA; the A canary
  repeat is byte-identical to its first arm; the B canary repeat is
  byte-identical to its first arm.
- **P1 FIRE:** at least 1 case where B's FASTA differs from A's.
- **P2 NO MULTI REGRESSION:** every one of the 32 multi-truth cases has score
  delta >= -0.001.
- **P3 MULTI SUM:** the sum of the 32 per-case (B-A) score deltas is material
  at >= +5.0 score points.
- **P4 CONTROLS:** every control has delta >= -0.001 and no control with A
  truth fraction > 0 drops to 0. Positive control deltas are reported.
- **P5 OUTPUT TRANSFORM:** for every case, all of:
  - (a) every B record is either sequence-identical to an A record with the
    same `ivanka_` name, or a proper suffix of that A record (`cut > 0`);
  - (b) no B header contains `cap` (case-insensitive);
  - (c) the number of B records equals the number of A records;
  - (d) every changed B header is the same name with `len=` equal to the new
    sequence length.
- **P6 DEFAULT UNCHANGED:** C is byte-identical to A on 40/40 cases.
- **P7 MAX GAIN:** the largest single multi-truth case delta is material at
  >= +5.0 score points.
- **P8 BOUNDED RESOURCES:** no timeout, OOM or hang; every arm rc=0 with
  elapsed < 2400 s under the 4 GB / 2400 s limits.

## 9. Decision rule (fixed)

- **GO-SIGNAL** (development only): P0, P2, P4, P5, P6, P8 PASS, P1 PASS, and
  (P3 material or P7 material).
- **NO-POWER:** P0, P6, P8 PASS and (P1 FAIL or neither P3 nor P7 material).
  Report exact numbers.
- **FAIL-INVALID:** any of P0, P2, P4, P5, P6, P8 fails, or evidence is
  missing.

Never retune after seeing the result.

## 10. Predictions (fixed before measurement; may be falsified)

- **PRED-1:** the mechanism fires (B differs from A) on at least one case. The
  burned-cohort census suggests it may not: current terminal repeats were
  read-supported.
- **PRED-2:** P2 passes, because a trim needs positively contradictory read
  testimony.
- **PRED-3:** P3 is material and positive if the witness fires on real
  over-runs.
- **PRED-4:** controls are unchanged, because no testimony means no trim.
- **PRED-5:** P5 passes by construction of the head trim.

## 11. VOID conditions (fixed)

- V1: any pinned binary, manifest, R1 or R2 hash differs at arm time.
- V2: any arm rc != 0, empty FASTA, timeout, OOM or hang, or not exactly 122
  arms.
- V3: the generated case set differs from the grid in section 4, or a case
  manifest/truth file is missing.
- V4: the evaluator files differ from the hashes in section 7 or the venv is
  unavailable.
- V5: the panel was generated before this predeclaration commit.
- V6: the seed block is found burned after this predeclaration; report the
  collision, do not retune.
- V7: any arm input is regenerated or mutated after the first arm.

## 12. Stop rule and integrated final MAX

Run the 122 predeclared arms once. If a case fails integrity, record it as
FAIL and stop that case (no rerun). If the mechanism fires nowhere, stop after
scoring and report NO-POWER with exact numbers.

No integrated final MAX is run: it needs the frozen-MiCall shared pool and an
explicit operator grant/P1 slot, and none exists for this mechanism. The
native A/B/C panel needs no shared pool or grant.

## 13. Boundaries

No MiCall run or change, no frozen-file write, no completed frozen-case rerun,
no grant/lease/STOP/registry change, no shared campaign, no merge to main, no
self-approval. The feature stays default-off. Existing evidence is preserved
untouched. No truth/reference/score/case-name/family/genome-size input enters
the assembler. No available-space gate is introduced (Intent 018).
