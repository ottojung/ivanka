# Per-case attribution budget for component-attested near-copies (predeclaration)

Issue: `sUxztdxWlWpK5G5m0uzYEJ-incline` "[Ivanka P1] Read-supported terminal
redundancy versus genuine biological repeats".
Owner: `agent-Isr6LlTQaVLiZbEBekHdBd-actual` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified).
Repository: <https://github.com/ottojung/ivanka.git>.
Branch: `work/sUxz-Isr6-percase-budget`, from `origin/maxloop/next`
`07785bd504535054490cb780a7375401b5a6f2fa`.
Base worktree for arm A: the same commit, detached.
Work root (evidence): `/tmp/opencode/Isr6-sUxz-20261222`.
Toolchain: rustc 1.93.0, cargo 1.93.0.

Binding documents read: `AGENTS.md` at `origin/main`
`d001a5b7b5c9447c6fad6d88a7d7f6748c4ddfd4` (sha256
`d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`) and
`docs/intents/021-alignment-ram-qualification.md` at the same commit (sha256
`9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`). P0 is not
reopened; no RAM is recovered or optimized; no MiCall, gate, threshold,
qualification, frozen-evidence or resource-policy change is made.

Status: predeclaration only. No case has been generated and no arm has run.

## 1. Recovery first (reused, not rerun)

The sealed H093/H094/H095 evidence is reused read-only and is not rerun:

- H093 bundle `/tmp/opencode/F69vc-sUxz-20261222/evidence` (SHA256SUMS
  `feb75c8b...`, 1700/1700 OK at seal time): native A/B/C confirmation of the
  component-attested near-copy admission; sealed **FAIL-INVALID** at P5.
- H094 read-only root cause (board 2026-12-22T20:20:14Z; `root_cause.json`
  sha256 `79efb995bfafdcb6620d16d9c9286d2ea2972896dc97d82cf74f54a588e97b8b`):
  the unique clause-(a) H093 failure is **GENUINE** (best single-parent
  containment 0.4888 under the gate's exact definition, 0.4672 unique
  windows, 0.4888 reverse-complement parent, 0.4888 multiset parent; union
  0.8211; margin 0.3323; pair-concatenation 0.7427; two parents each cover
  >= 15%; 18.6% of windows in no A contig; >= 50% contained in two
  already-appended B contigs). 14/64 appended contigs were mosaic.
- H095 bundle `/tmp/opencode/Jy3S-sUxz-20261222/experiment` (SHA256SUMS
  `3f781811631070a106bc7d57954772e7d3adb3a9d23c54a97504ffe4bf8b5972`,
  552 entries, `sha256sum -c` rc 0): the single-parent attribution guard
  (floor 0.5, margin 0.15, no chain) fixed P5 but sealed **FAIL-INVALID** at
  P2: `minority_30pct-s419` delta `-38.6678`, because the 18813-nt composite
  (best 0.5477, union 0.9661, margin 0.4184) was rejected where the base
  appended it and the evaluator used it for `truth_1`.

This experiment does not retune on `s412..s419` and does not re-score that
panel. It carries the H095 result in only as the stated tension: a hard
per-candidate mosaic margin rejects a contig that can still be the best
available representation for a truth.

## 2. The one new variant

New default-off Cargo feature
`component-near-copy-budget-experiment = ["component-near-copy-experiment"]`.
It is a per-case (one append call per case) attribution budget that is
allocated in descending attribution order, so a worse-attributed candidate
can never consume budget or an output slot that a better-attributed one
needs. It does not change any behaviour with the feature off.

Source files:

- `Cargo.toml` (feature declaration only)
- `src/assembler/run/read_backed/output/phase_variants/mod.rs` (module)
- `.../phase_variants/near_copy.rs` (feature-gated dispatch)
- `.../phase_variants/budget/mod.rs`, `append.rs`, `attribution.rs`, `rank.rs`,
  `select.rs`, `tests/` (the mechanism and its unit tests)

Source diff sha256: `29f7b3128400dc84c8f4c4ad584e0ac6fdcda11e4c495f1f59011569ae9daab8` (diff of `Cargo.toml` and `src`
against `07785bd5`, computed on the staged tree of this commit).

## 3. Mechanism (fixed before any arm)

For one append call, let `base` be the contig list at entry (before any novel
append in this call). For an attested variant `X`:

    total(X)  = number of 31-mer windows of X (with multiplicity)
    words(Y)  = set(Y.windows(31)) union set(rc(Y).windows(31))
    best(X)   = max over Y in base of #(X windows in words(Y))
    union(X)  = #(X windows in the union of words(Y) over base)
    best      = best(X) / total(X)
    union     = union(X) / total(X)
    cost(X)   = union - best

Rules, in this exact order:

1. **Floor.** Only candidates with `best >= 0.5` are eligible.
2. **Rank.** Eligible candidates are ordered by `best` descending, then
   `cost` ascending, then call order ascending.
3. **Budget.** Walk the ranking with `spent = 0`. A candidate is admitted when
   `spent + cost <= 0.5` (tolerance `1e-12`); admission adds `cost` to
   `spent`. The constant `ATTRIBUTION_BUDGET = 0.5` is the per-case budget.
4. **No chain.** Reject a candidate sharing at least half of its 31-mers
   (gate `shares`, either strand) with a contig already admitted in this call.
5. **Slots.** At most `cap - len(contigs at entry)` attested candidates are
   admitted; the ranking order decides which.
6. **Reservation.** An ordinary (non-attested) append is skipped when it would
   occupy a slot reserved for an already-selected attested candidate
   (`IVANKA_NOVEL_APPEND reserved_reject`). Attested candidates are emitted in
   call order; non-selected ones are not emitted.
7. Everything else is unchanged: the ordinary near-copy policy for
   non-attested variants, the cap, and the default build.

Logs: `floor_reject`, `budget_reject`, `chain_reject`, `slot_reject`,
`reserved_reject`, and `len=... attested budgeted` for an admitted attested
contig. The rule uses only Ivanka's own 31-mers and contig sequences: no
truth, reference, score, case name, family or genome size enters the
assembler.

## 4. Fresh seed block

Selection rule (same census rule as H093/H095, fixed before any arm): scan
text files with extensions `md txt json jsonl log sha256 tsv py yaml yml toml
csv sh rs fna fasta out err` under `/tmp/opencode` (depth 5, size <= 2 MB),
`/home/lubko/.local/state/antonina` (depth 8, <= 2 MB), `/home/lubko/.config`
(depth 8, <= 2 MB) and `/workspace` (depth 6, <= 1 MB); collect tokens
matching `\bs[0-9]{3}\b`; exclude every burned block; take the largest
maximal free run (ties: lowest start) and its middle 8 seeds.

**Result: `s780..s787`.**

- 667 distinct `sNNN` tokens are used in the scanned corpora now
  (`census-tokens.txt` sha256
  `491a757537b537cbd333364d7be15f683dbce7734b08e782c61c974ec8a6d9f6`;
  scanner `census.py` sha256
  `b558b81cf42916ac73392a4aeceb065208f0c3d4cb2f5fcdfe1dedd723ea2566`).
- Largest free run `s769..s798` (length 30), middle 8 = `s780..s787`.
- 0 exact token hits for `s780..s787`; `find /workspace /tmp/opencode
  /home/lubko/.local/state -maxdepth 6 -name "*s$i*"` gives 0 hits
  (`name-hits.txt`, sha256
  `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855`, empty).

Burned blocks excluded: `s000..s015`, `s144..s159`, `s160..s175`,
`s176..s191`, `s192..s207`, `s224..s239`, `s240..s255`, `s256..s271`,
`s272..s287`, `s288..s303`, `s304..s319`, `s320..s335`, `s412..s419`,
`s512..s527`, `s544..s559`, `s560..s575`, `s576..s591`, `s608..s623`,
`s724..s739`.

## 5. Panel (fixed before generation)

40 fresh synthetic cases on `s780..s787`, `pairs=10000`, default HXB2 v4 truth
model, generated by `benchmarks.expanded.synthetic.generate_case` at the base
commit:

- 32 multi-truth: `complex_mixture`, `equal_strains`, `minority_30pct`,
  `hcv_hiv_30pct` x `s780..s787`.
- 8 single-truth controls: `coverage_hole`, `cycle_bursts`, `pcr_jackpot`,
  `tandem_repeat` x `s780..s781`.

`panel/cases.txt` and `panel/manifests.json` digests are posted in the
ADDENDUM before the first arm. Every manifest, R1 and R2 is re-hashed
immediately before its arm and a mismatch aborts.

## 6. Binaries (rustc 1.93.0, cargo 1.93.0)

Built at the base/branch with `CARGO_INCREMENTAL=0
CARGO_PROFILE_DEV_DEBUG=0 --release --locked`:

| arm | purpose | sha256 |
| --- | --- | --- |
| A | base default at `07785bd5` | `70f21d6eef351d11598ed87c89e55975867c0a0e9e4dc189a73ceb86f36bf4c2` |
| B | branch with `component-near-copy-budget-experiment` | `a38eaca8f8acabe6c541ebffefbbaf2d6f4a4419835c0ea479dd20ac32b9fbca` |
| C | branch default (feature off) | `1ca93e61dee4e78a5e7367e2b821533a9e6c742ca1f991dab14b82db5713ab3a` |

A and C are different binaries because the branch source changed; P6 checks
output identity, not binary identity.

## 7. Arms (fixed before measurement)

One arm per case per binary A, B, C = 120, plus one determinism canary repeat
for A and for B on `equal_strains-s780` = 122 arms total, one at a time:

    env -i HOME=/home/lubko PATH=<fixed> TMPDIR=/tmp \
      prlimit --as=4000000000 --cpu=2400 timeout 2400 <binary> \
      --reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz \
      --output <arm>/contigs.fasta

No arm is rerun; no rescore-only event. Binary, manifest, R1 and R2 are
re-hashed immediately before each arm.

## 8. Scoring (post hoc only; unchanged evaluator)

The pinned venv
`/workspace/micall-frozen-seven-20261117/bench-ci-venv/bin/python`
(Python 3.13.12, numpy 2.5.4, parasail 1.3.4) runs the repository's own
`benchmarks.raw_multitruth_alignment.score_panel` on each emitted FASTA, with
the case `manifest.json` and `hidden-truth/haplotypes.fasta` through
`benchmarks.expanded.score.reference_truths`. Repository first on
`sys.path`; the frozen publisher-source `benchmarks`
(`/workspace/micall-frozen-seven-20261117/service-runtime/liveness-source-b15ec31a-20261222/benchmarks`,
`project_references.py` sha256
`1b01adada226de1ed7b506094625535fa9c775688922cef3aa68fb8b89fec7a2`) appended
for `project_references`. The historical `service-runtime/publisher-source`
path named by H095 is absent after storage rotation; the two available frozen
sources that carry this file agree on that hash (the third differs and is not
used). Evaluator files in the repository at the branch tip:
`benchmarks/raw_multitruth_alignment.py` sha256
`59d4ed55903934f8cb4ee51aa70068088e6c49c3bd81fc24cc9970bdf032e973`,
`benchmarks/expanded/score.py` sha256
`95aad29cfaffc48eddd88fb5796c9ecbc9b3b0f6fe4fe80a38b151be07070b15`. No
evaluator file is modified. Truth never reaches the assembler.

The P5 clauses are computed independently from the emitted FASTAs by plain
Python (31-mer windows with multiplicity, either strand).

## 9. Predicates (fixed before measurement)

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
  - (a) every B contig is either sequence-identical to an A contig or a
    near-copy of one A contig under the gate's exact definition (`shares`,
    31-mer windows with multiplicity, either strand, `2*common >= total`,
    `total > 0`);
  - (b) no B header contains `cap` (case-insensitive);
  - (c) the number of B records is at most the number of A records + 3;
  - (d) every B contig not sequence-identical to an A contig has
    `best_single >= 0.5`;
  - (e) **BUDGET BOUND:** per case, the sum over B-only contigs of
    `(union_containment - best_single_containment)` is `<= 0.5 + 1e-9`;
  - (f) **NO CHAIN:** for any two B-only contigs `X`, `Y` with
    `best(X) >= best(Y)`, `Y` does not share at least half of its windows with
    `X`.
  P5 is evaluated on the final output while the mechanism runs on the
  pre-finish base, so the two are not identical predicates; (d)-(f) state
  exactly what the budget promises and replace the H095 per-candidate mosaic
  margin, which the budget generalizes.
- **P6 DEFAULT UNCHANGED:** C is byte-identical to A on 40/40 cases.
- **P7 MAX GAIN:** the largest single multi-truth case delta is material at
  >= +5.0 score points.
- **P8 BOUNDED RESOURCES:** no timeout, OOM or hang; every arm rc=0 with
  elapsed < 2400 s under the 4 GB / 2400 s limits.

## 10. Decision rule (fixed)

- **GO-SIGNAL** (development only, not qualification): P0, P2, P4, P5, P6, P8
  PASS, P1 PASS, and (P3 material or P7 material).
- **NO-POWER:** P0, P6, P8 PASS and (P1 FAIL or neither P3 nor P7 material).
  Report exact numbers.
- **FAIL-INVALID:** any of P0, P2, P4, P5, P6, P8 fails, or evidence is
  missing.

Never retune after seeing the result. This is not a qualification, not a
QMET! claim and not a P1 pass.

## 11. Predictions (fixed before measurement; may be falsified)

- **PRED-1:** the mechanism fires (B differs from A) on at least one
  multi-truth case.
- **PRED-2:** P2 passes. The H095 `s419`-style composite (best 0.5477, cost
  0.4184) is inside the 0.5 budget and, when it is the only attested
  candidate, is admitted; a hard per-candidate mosaic margin is no longer the
  sole reason to reject it.
- **PRED-3:** P3 is material and positive, because clean near-copies (cost
  near 0) spend almost none of the budget.
- **PRED-4:** at least one case has a second attested candidate refused by the
  budget or by the chain rule, so the budget is not vacuous. This may fail if
  every case has at most one eligible attested candidate.
- **PRED-5:** P5 passes.
- **PRED-6 (risk):** if a case's rank-first attested candidate is itself
  harmful, P2 can still fail; the budget bounds that to one event of cost at
  most 0.5 per case, it does not remove it.

## 12. VOID conditions (fixed)

The experiment is VOID (report it; do not retune) if any of these holds:

- V1: any pinned binary, manifest, R1 or R2 hash differs at arm time.
- V2: any arm has rc != 0, an empty FASTA, a timeout, OOM or hang, or the arm
  count is not exactly 122.
- V3: the generated case set differs from the family x seed grid in section 5,
  or a case manifest/truth file is missing.
- V4: the pinned venv, evaluator files or frozen `project_references.py` are
  unavailable or differ from the hashes in section 8.
- V5: the predeclaration commit is not an ancestor of the results commit, or
  the panel was generated before this predeclaration commit.
- V6: the seed block is found burned after this predeclaration (a new
  reference to `s780..s787` appears in another agent's work); report the
  collision, do not retune.
- V7: any arm input is regenerated or mutated after the first arm.

## 13. Stop rule

Run the 122 predeclared arms once. If a case fails integrity, record it as FAIL
and stop that case (no rerun). If the mechanism fires nowhere, stop after
scoring and report NO-POWER with exact numbers.

## 14. Integrated final MAX

Not run here. It needs the frozen-MiCall shared pool and an explicit
operator grant/P1 slot, and none exists for this mechanism. The native A/B/C
panel needs no shared pool or grant.

## 15. Boundaries

No MiCall run or change, no frozen-file write, no completed frozen-case rerun,
no grant/lease/STOP/registry change, no shared campaign, no merge to main, no
push of anything but this branch, no self-approval. The feature stays
default-off. Existing evidence is preserved untouched. No truth, reference,
score, case name, family or genome size enters the assembler. No
available-space gate is introduced (Intent 018).
