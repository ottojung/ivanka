# UMI pair-identity grouping for amplification specificity

Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning`.
Agent: `AxDQVxWIeQPro6swc5LCVR-taverns` (SubQ Savant 1.4 Free).
Host: `marceline-dev` (`hostname` verified; the issue places this Ivanka P1
work there).
Repository: <https://github.com/ottojung/ivanka.git>, my own isolated clone
`/workspace/AxDQVxWIeQPro6swc5LCVR-taverns-x0Ksvf-dedup-20261214/ivanka` and
worktree `.../wt-error-aware`; no shared checkout was edited.

## Verdict

**NO-GO under the binding G1-G7 rule.** Named failing reasons: **G2**
(merge-level identity: exact-UMI variants emit merges), **G3** (the umi-error
positive control is unexercised), **G5** (specificity: 0.864 > 0.25), **G6**
(retention: independent cross-origin admissions fall 17 -> 10). G1 also fails
its literal "nonempty output" wording because 26 arms are legitimately empty
sealed FASTAs; every substantive G1 check passes. G4 and G7 pass.

The scientific finding is that exact read-pair identity is **not** molecule
identity. It over-merges independent fragments whose start coordinates collide
(every merge on an exact-UMI jackpot or independent case is a cross-origin
false merge, 3-13 per case) and it under-merges error-split copies of one
amplified molecule (only 15/32, 55/113 and 184/283 multi-UMI origins become one
group). The low-copy same-origin fraction therefore moves only 0.903 -> 0.864,
and the final assembly score is unchanged on both low-copy error cases.

This is native-only synthetic evidence for a default-off experiment seam. It
is not an integration, enablement, qualification, Psi, RAM, MiCall or
promotion claim.

## Predeclaration and board outage

`PREDECLARATION.md` sha256
`90818f5d124d30ae4822cce4f491e781a11cde074b633788284beb5f20e3bb7b`,
written and hashed before any declared case was generated or arm run
(predeclaration commit `85a738a3`; first case directory after it). The board
POST returned Skrynia HTTP 507 (`evidence/board-post-prereg.out`); board reads
work. The pushed predeclaration is the durable pre-arm record. This is the
disclosed board-write outage, not a claimed post.

Base: `origin/work/x0Ksvf-lowcopy-specificity-20261214` @ `1fd77dad`. Work
branch: `work/x0Ksvf-umi-error-aware-20261214`. `origin/main` `78cc04b0` was
fetched; AGENTS.md `552756a8` and Intent 021 `9205af50` were read at it.

## Reconciliation (read, not repeated)

The newest board-visible message for this issue is still the v4 cap-boundary
NO-GO (2026-12-12T01:13Z); the Dec 12-14 continuation is durable only in
pushed branches. Read and verified in this invocation, none rerun: v4 NO-GO;
v5 gate attribution GO-M-EXT; extension-singleton GO; low-copy specificity
INCONCLUSIVE with descriptive M-AMPLIFICATION (0.872). The low-copy report's
stated blocker - evidence that distinguishes error-split variants from
independent singletons - is exactly what this experiment tests with read
identity.

## Source change (default-off, experiment only)

`umi-pair-identity-experiment` (a variant of
`umi-multimolecule-strand-experiment`): after exact-UMI dense ids are
assigned, exact-UMI groups observed on one byte-identical read pair are
merged, then renumbered in first-appearance order. A UMI is copied with its
fragment but UMI sequencing errors are independent per read, so copies of one
amplified molecule can carry several one-edit UMIs while their read pairs are
identical. No read, UMI or quality is changed, duplicated or synthesized; with
no shared pair the ids are exactly the ordinary ones. Under
`umi-decision-trace` the build writes `UMIMERGE <child> <root>` to stderr and
changes no decision. Implementation: `src/assembler/reads/load/umi/{identity,
cluster}.rs`, four new Rust unit tests.

## Cases and arms

`generate_case(DATA, "pcr_jackpot", seed, pairs, umi_mode="pcr_jackpot_umi_v1",
umi_pool=POOL, umi_molecules=M)` on fresh seeds 26000-26005 (520 molecules
unless noted): jackpot 600/1200/4000 pairs, independent 520 pairs, umi-error 1
molecule/2000 pairs, coordinate-collision 2 molecules/2000 pairs, plus a
no-UMI identity input at 26006. Label variants change only the UB:Z token
(`exact`, `error10` = 10% independent one-base UMI mutations, `split` = fresh
UMI per pair for the two low-copy jackpot sources); truth bytes are copied and
verified. Seven arms (off, current, relaxed, relaxed-corrected, trace,
corrected-trace, relaxed-trace) over 14 variants plus 4 identity runs = 102
runs, empty environment, reads-only argv, outputs sealed before truth was
opened.

## Results

All 102 records are unique with rc 0, no timeout, and read digests equal to the
derived manifests; `SEAL.sha256` verifies 102/102 before scoring. Every emitted
merge replays to two UMIs on one identical read pair (`merges_verified ==
merges` on all 11 variants that merge).

Same-origin fraction of would-be singleton admissions (post-seal origin join):

| variant | uncorrected | corrected | merges | false merges | multi-UMI origins | fully merged |
|---|---:|---:|---:|---:|---:|---:|
| jackpot-p600-exact | 0.000 | 0.000 | 3 | 3 | 0 | 0 |
| jackpot-p600-error10 | 0.780 | 0.795 | 18 | 3 | 32 | 15 |
| jackpot-p600-split | 0.844 | 0.879 | 92 | 3 | 178 | 46 |
| jackpot-p1200-exact | 0.000 | 0.000 | 5 | 5 | 0 | 0 |
| jackpot-p1200-error10 | 0.981 | 0.962 | 68 | 5 | 113 | 55 |
| jackpot-p1200-split | 0.935 | 0.897 | 316 | 6 | 342 | 46 |
| jackpot-p4000-exact | n/a | n/a | 13 | 13 | 0 | 0 |
| jackpot-p4000-error10 | 0.812 | 1.000 | 319 | 13 | 283 | 184 |
| independent-p520-exact | 0.000 | 0.000 | 4 | 4 | 0 | 0 |
| independent-p520-error10 | 0.000 | 0.000 | 4 | 4 | 0 | 0 |
| umi-error-p2000-exact | n/a | n/a | 1 | 0 | 1 | 1 |
| umi-error-p2000-error10 | n/a | n/a | 49 | 0 | 1 | 0 |
| coordinate-collision-p2000-exact | n/a | n/a | 1 | 1 | 0 | 0 |
| coordinate-collision-p2000-error10 | n/a | n/a | 62 | 1 | 2 | 0 |

- Low-copy error10 aggregate (p600 + p1200): uncorrected same 306 / cross 33 /
  fraction **0.903**; corrected same 165 / cross 26 / fraction **0.864**. The
  prior M-AMPLIFICATION signal reproduces (it measured 0.872).
- Independent control: fraction 0.000, but cross-origin admissions fall
  **17 -> 10** because a colliding start makes two molecules emit one identical
  pair. This is the over-merge failure, not a specificity gain.
- Exact-UMI cases: every merge is a false merge (3, 5, 13 and 4). Two
  independent fragments with the same start and insert produce identical
  reads; with 520 fragments over ~9.7 kb this collision is expected, so read
  identity alone cannot assert molecule identity even with perfect UMIs.
- UMI-error pool: 49 verified merges with zero false merges at error10, but
  the one multi-UMI origin is not fully merged, and the pool produces no
  singleton-tie admissions, so the predeclared positive control is
  unexercised rather than passed.
- Output-level identity: relaxed-corrected FASTA is byte-identical to relaxed
  on all six exact variants, and the no-UMI identity is byte-identical across
  off/current/relaxed/relaxed-corrected. The merge-level prediction P2 fails
  even though the assembled output does not change.
- Scores: low-copy error10 means current 8823.124, relaxed 8824.163,
  corrected 8824.163. The correction changes no final contig there. On
  `split` p1200 it returns the relaxed recovery (9946.05) exactly to the strict
  score (9872.39), supporting the interpretation that SPLIT recovery was
  amplification-driven; p600 was already unchanged.

## Binding decision (exactly as predeclared)

| gate | result |
|---|---|
| G1 integrity | **FAIL literal**: 102/102 rc 0, unique, SEAL 102/102, read digests match, no timeout, all merges replay-verified, but 26 arms have a legitimately empty sealed FASTA (`e3b0c442...`), so "nonempty output" is not met. Disclosed wording defect; the empty assemblies are valid outcomes under Intent 004. |
| G2 identity | **FAIL**: exact variants emit 3-13 merges each (all cross-origin), although relaxed-corrected output is byte-identical to relaxed and the no-UMI identity holds. |
| G3 controls | **FAIL**: independent 0.000 <= 0.10 and corrected 0.000 <= 0.10 pass; the umi-error positive control has no classified pair (fraction undefined), so it cannot reach 0.90. |
| G4 power | **PASS**: low-copy pairs 339 uncorrected and 191 corrected, both >= 20. |
| G5 specificity | **FAIL**: corrected 0.864 > 0.25, and the reduction 0.039 < 0.50. |
| G6 retention | **FAIL**: independent corrected cross 10 < uncorrected cross 17. |
| G7 no-profit | **PASS**: corrected mean equals relaxed (8824.163) and is 1.04 above current, within +50. |

Literal verdict: **NO-GO**. Even with G1 read as "output file present", G2, G3,
G5 and G6 independently force NO-GO.

## Predictions

P1 partially confirmed (uncorrected 0.903 reproduces M-AMPLIFICATION) and
falsified on the corrected bound (0.864 > 0.25). P2 falsified at merge level,
confirmed at output level. P3 falsified (independent merges 4). P4 partially
confirmed (>= 1 verified merge, zero false merges) but the origin is not fully
merged. P5 confirmed (coordinate-collision merges). P6 confirmed at p1200 and
vacuously at p600.

## Interpretation

Read identity gives two-sided errors that no threshold fixes: sequencing
errors on copies break the identity that would prove amplification, while
independent fragments with a colliding start are identical and get merged. A
tolerant identity would merge even more collisions; a stricter one would merge
fewer error variants. The precise missing datum is a molecule tag (UMI) or an
independent coordinate/phase signal that survives both effects - not more
thresholds on read identity.

## Validation

- `cargo fmt --all -- --check` rc 0.
- Rust suites at this exact tree: default 221+51+13+6; strand 235+51+13+6;
  pair-identity 239+51+13+6 (four new cluster tests). All 0 failed.
- Clippy deny set (correctness, suspicious, perf, complexity) rc 0 for default
  and pair-identity (`LD_LIBRARY_PATH=/usr/lib/x86_64-linux-gnu` for the host
  libgcc_s issue).
- `ruff check --select E4,E9,F,B006,B018,B023` on the new scripts: pass.
- Canonical Python suite: 2316 tests, 1 failure
  (`test_run_storage` compressed-bytes assertion, the known host-compression
  failure reproduced on pristine main by prior agents), 0 skipped.
- `python3 benchmarks/reference_isolation.py`: PASS.
- SEAL 102/102 `sha256sum -c` rc 0 before truth was opened.

## Limits

Native-only synthetic evidence: no MiCall, container, physical data,
integrated frozen panel, RAM, timing, qualification, Psi, admission, promotion
or default-enablement claim. The feature stays default-off and is not proposed
for integration. Exact read-pair equality is the declared copy signal; real
PCR polymerases introduce errors into copies, and this generator already adds
read errors, so exact identity under-merges. Two molecules that emitted
identical reads over-merge (measured). The 10% UMI error rate is a designed
stress level. One HXB2-derived truth family, one fixed insert length, six
sources.

## Precise next action

Do not tune this rule. A future error-aware clause needs a molecule tag that
survives read errors and distinguishes colliding fragments; the existing UMI
mechanism already provides that, and the open question is copy-scale-aware
admissibility under UMI errors, not read identity. This NO-GO is distinct from
the v4 cap-boundary result and closes the pair-identity hypothesis.

## Artifacts

Evidence root
`/workspace/AxDQVxWIeQPro6swc5LCVR-taverns-x0Ksvf-dedup-20261214/evidence`:
`PREDECLARATION.md` + `.sha256`, `board-post-prereg.out` (HTTP 507),
`COMMANDS.txt`, `scripts/` (harness, runner, analyzer), `bin/` seven binaries,
`out/` 102 sealed FASTA + `SEAL.sha256` + `runs.jsonl` + `summary.json` +
`case-manifests.json` + `transform-stats.json` + `analysis-pair-identity.json`
+ per-run logs, this report, `SHA256SUMS`. Regenerable case reads are retired
after their manifest digests are recorded.
