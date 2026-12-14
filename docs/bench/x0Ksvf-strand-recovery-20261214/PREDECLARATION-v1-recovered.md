# Predeclaration: strand-invariant fragment coordinate with copy-multiplicity cap

Written and hashed BEFORE any case is generated or any assembler binary is run
on a UMI pool for this experiment. Implementation unit tests on in-memory
sequences, benchmark generator unit tests and builds may run after this hash;
if they reveal an implementation bug, the bug may be fixed before the first
case run, but the mechanism, pools, metric and GO/NO-GO rule below may not
change. Any such change requires a new predeclaration.

- Issue: x0KsvfS2hPqfj2ZTQlaQW7-cunning (Antonina board)
- Agent: 8dGA3CI7EeUSQcrWoiYRfY-sold
- Host: marceline-dev (verified by `hostname`)
- Repository: https://github.com/ottojung/ivanka.git
- Base: origin/main d3fb50a5ddd33bd5c8895cb555fb9708bf5ac71d
  (AGENTS.md sha256 552756a84f93dc22c36ce59244f6e1e27c8f214b640ed2471334db399c4d7e0d;
   Intent 021 sha256 9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747;
   docs/qualifications.md sha256 9a47fe19a9550ee37cfea1871c93a8c25a47ed8b1fb80f03026656b0bd452d96;
   benchmarks/expanded/synthetic.py sha256 f1dc56cf53428b852db73ace9c04d5391431c4e7bd0fd48355156a623d6bb281)
- Branch: work/x0Ksvf-strand-invariant-20261211, started from the base above
  with the prior sealed molecule commit 38da28b6 cherry-picked. The prior
  NO-GO coordinate feature (587685b1) and the prior NO-GO dense features are
  NOT carried onto this branch and are not promoted by this experiment.
- Prior sealed evidence reconciled, not repeated: branch
  work/x0Ksvf-umi-coordinate-20261211 @ 587685b1 and its evidence bundle
  /workspace/mqnmIOsLRh8Rw79yA4v9S7-slums-x0Ksvf-coordinate-evidence-20261211
  (REPORT.md NO-GO, sole failing condition jackpot-not-suppressed;
  PREDECLARATION.md sha256
  a1aa3cb0b9eb66d572d9371a60b0edc8cc289603ad3e1e4a0402cf93c371f920).
  Its matrix (seeds 992-1007) and the earlier panels (900-915, 920-935,
  940-955, 960-975, 976-991) are NOT rerun or rescored here. All are excluded.

## Hypothesis

The sealed coordinate experiment established that a read-placement coordinate
(mate, offset, orientation) cannot separate amplification from independent
fragment evidence: PCR copies in both strand orientations occupy distinct read
placements by construction, and randomly overlapping amplified fragments are
genuinely several molecules at several read placements. Two observations about
the mechanism motivate this experiment:

1. The fragment coordinate is recoverable without truth. For a read pair, the
   reverse complement of the second mate is a forward-strand copy of the
   fragment's right end, so the mate overlap estimates the insert. The physical
   position of a k-mer inside its fragment is then `o` in the forward mate or
   `insert - K - o` in the reverse mate; both map to
   `min(o, insert - K - o)`, which is invariant under the strand flip.
2. Amplification is directly visible as copy multiplicity. One original
   molecule contributes hundreds of copies of one placement in a jackpot
   pool, while an independent fragment contributes one pair. A placement
   copied far past a fixed cap is amplification-dominated and cannot vouch
   for independent fragment support.

The discriminating negatives are clonal (one amplified molecule) and sparse
jackpot (13 amplified molecules); the positives are independent-dense and
jackpot-dense (260 molecules). The strand-invariant coordinate alone still
sees 13 amplified molecules as 13 distinct molecules at distinct fragment
coordinates, so the copy cap is the part that can separate the sparse negative
from the dense positive. If the composite rule fails the negatives or
suppresses the positives, that NO-GO is the recorded result.

## Mechanism (default-off cargo feature `umi-multimolecule-strand-experiment`)

The feature implies the existing `umi-molecule-experiment`; all prior
molecule behavior (dense UB:Z molecule ids; `max(read observations, 15 *
distinct molecules)` seed support, extension support and read-backed
pair/depth statistics; read-majority base and fork choice) is retained.
Two admissibility changes are added, and no other behavior changes:

1. Seed gate. For each sampled pair in the same first 50,000 pairs as the
   ordinary counter, the insert is estimated from mate overlap using only the
   read sequences: error-free 14-mer anchors vote for the shift between the
   first mate and the reverse complement of the second, and the best-voted
   shift is kept only when at least 16 bases overlap with at least 70% base
   matches. When no overlap is decidable, the ordinary read placement
   (mate, offset) is used, so undecidable pairs keep their prior meaning.
   Each k-mer observation is placed at the fragment-relative position
   `q = min(o, insert - K - o)` (or the read placement fallback), giving one
   support entry `(molecule, q, copies)` per distinct pair placement.
2. Extension gate. In molecule-aware extension consensus, a supporting
   overhang's placement is its matched suffix length, i.e. the read's
   alignment start on the contig up to the constant contig length, already
   contig-orientation-normalized. Support entries are `(molecule,
   placement, copies)`.
3. Copy cap. `COPY_CAP = 64` copies of one `(molecule, placement)`. A base or
   seed is admissible only when its support contains two entries with a
   different molecule, a different coordinate and at most `COPY_CAP` copies
   each. The cap is a design constant fixed here before any case was
   generated, not fitted to results; the dense positive panel bounds it from
   above and the sparse jackpot negative from below in this experiment.
4. Both gates apply only when paired molecule ids are available (the existing
   dispatch conditions). With no UB:Z evidence, or with the feature off,
   every step is exactly the ordinary path.
5. No reads or UMIs are duplicated, synthesized or reassigned; only existing
   observations are counted. Truth and generator labels are never assembler
   inputs.

Benchmark-only generator support: `generate_case(..., umi_molecules=N)`
keyword with default 13. It changes only the number of original fragments,
distinct UMIs and molecules in UMI mode; default 13 reproduces the existing
six pools byte-for-byte. Case names include `-mN` when N != 13 and the
manifest records `umi_molecule_count`. This is benchmark generation, not
production assembly.

## Pools

Generator at the base above; seeds 1008..1023 inclusive (16 fresh holdout
seeds, disjoint from 900-915, 920-935, 940-955, 960-975, 976-991 and
992-1007).

Six standard UMI pools (13 molecules, existing `PAIRS` in
pcr_jackpot_umi.py): jackpot 10000, clonal 10000, independent 13,
coordinate-collision 2000, umi-collision 2000, umi-error 2000.

Dense molecule pools (M = 260 molecules, the same fixed panel value as the
sealed dense experiments, not tuned):
- jackpot-dense: generator pool "jackpot", 10000 pairs, M = 260.
- independent-dense: generator pool "independent", 260 pairs (one per
  molecule), M = 260.

No-UMI identity inputs: ordinary `generate_case("pcr_jackpot", seed, 2000)`
for seeds 1008, 1009 (no UB:Z token anywhere).

Total 128 UMI cases (8 pools x 16 seeds) and 2 no-UMI cases.

## Arms and execution

- BASE: binary built from pristine origin/main d3fb50a5, no features.
- OFF: binary built from this branch, strand feature off (the molecule
  feature is also off, so OFF is the ordinary path on this branch source;
  identity arm I1 verifies OFF == BASE on UMI pools).
- ON: binary built from this branch, `--features
  umi-multimolecule-strand-experiment`.
- Invocation (all arms, all cases): empty environment, argv exactly
  `--reads1 <case>/reads/R1.fastq.gz --reads2 <case>/reads/R2.fastq.gz
  --output <arm-output>.fasta`. No seeds, audit, mas or cap arguments.
  Native-only: no MiCall, no container, no integrated panel.
- Truth/labels are never passed to the binary. Generation writes hidden
  truth sealed inside each case; the run phase does not open it.
- OFF and ON run on all 128 UMI cases. BASE runs on the identity subset
  only. BASE/OFF/ON run on the 2 no-UMI cases.
- Identity subset: I1 = BASE vs OFF on pools {jackpot, independent,
  coordinate-collision} x seeds {1008, 1009, 1010} (9 cases). I2 = BASE vs
  OFF vs ON on the 2 no-UMI inputs. All FASTA outputs in I1/I2 must be
  byte-identical within each comparison.
- Exit code, stderr and output digest are recorded per case. No retries. A
  failed/empty/missing output scores 0 in the primary metric.

## Primary metric (truth opened only after sealing)

After every run, all FASTA outputs are hashed into a SEAL file. Only then is
hidden truth opened, post hoc, by the scorer. Primary metric per case:
`score_panel` from benchmarks/raw_multitruth_alignment.py (single-truth
revision) applied to the case's single haplotype and the arm's contigs:
S = 10000 * (best distinct contig local-alignment points) / (truth length),
symmetric in orientation, no stitching. Per-case delta = S_ON - S_OFF.
Runtime/RSS, contig counts and 31-mer recovery are diagnostics only.

## GO / NO-GO rule (binding, fixed above)

Let D_pool = mean per-case delta over the 16 seeds of a pool. GO iff ALL
hold:
1. I1 and I2 byte identity holds exactly on every identity case, and every
   sealed arm exited rc 0.
2. clonal (single amplified molecule, negative): D_pool <= -100 and at
   least 14 of 16 cases have delta < 0.
3. jackpot (sparse amplified molecules, negative): D_pool <= -100 and at
   least 14 of 16 cases have delta <= 0.
4. jackpot-dense (dense multi-molecule amplification, must survive):
   D_pool >= -50.
5. independent-dense (dense independent fragments, positive):
   D_pool >= +50, no case has delta < 0, and at least 14 of 16 cases have
   delta > 0.
6. independent (sparse, prior positive): D_pool >= -50.
7. coordinate-collision (declared tradeoff): two molecules at one fragment
   coordinate are one placement by construction of this rule, so
   suppression here is expected and is reported, not a GO blocker. The
   rule must not profit from it: D_pool <= +50. Its mean delta is disclosed
   in the report as the accepted tradeoff, and it is excluded from the
   pooled bound in item 10.
8. umi-collision: D_pool <= +50 (the rule must not profit from a merged UMI).
9. umi-error: D_pool <= +50 (the rule must not profit from a split UMI).
10. Pooled mean delta over {independent, independent-dense, jackpot-dense,
    umi-error} >= -10.

Otherwise NO-GO. Margins are materiality bounds reused verbatim from the
preceding sealed predeclaration: 50 points is 0.5% of the truth; 100 points
is 1%. Clonal and sparse jackpot are the discriminating negatives: a rule
that fails to suppress them has not addressed amplification bias. Dense
jackpot and dense independent are the positives: a rule that suppresses them
has merely rejected everything. If I1/I2 fail, the mechanism cannot be
isolated default-off: stop, report that precise finding, and do not tune
thresholds or rerun under this predeclaration.

## Explicit limits

- Native-only result: no integrated frozen-MiCall panel, no qualification,
  promotion or default-enablement claim. The feature stays default-off.
- Exact UMI equality is assumed to be original-molecule identity. UMI
  collisions merge two molecules; UMI errors split one molecule. The
  umi-collision and umi-error pools probe exactly these failure modes and
  are bounded, not claimed as successes.
- The fragment coordinate is invariant only up to reflection around the
  fragment middle: positions `p` and `insert - K - p` share one coordinate.
  This can only merge placements, never split copies of one molecule, so it
  is conservative for admissibility.
- The insert is a read-overlap estimate, not truth. Undecidable pairs fall
  back to read placements. The UMI pools use fixed 270-base fragments and
  150-base reads, so the 30-base mate overlap is decidable.
- The generator assigns the UMI before amplification, so "molecule" means a
  generator fragment, not an independently proven haplotype. The rule is a
  conservative admissibility filter, not a phase or independence proof.
- The copy cap is a heuristic design constant. A GO would show that this
  predeclared composite separates these synthetic pools at these depths; it
  would not establish a universal amplification threshold. The dense panel
  is synthetic and does not model real jackpot skew, UMI error rates or
  library structure.
- Per-k-mer and per-base molecule counts are computed from the loaded pair
  set; residual in-memory read subsets without headers fall back to read
  counts, as in the prior mechanism.
- Coordinate-collision suppression is the declared cost of requiring
  distinct coordinates: genuinely independent fragments that happen to share
  a placement are refused. Item 7 bounds only profit from that pool.
- jackpot-dense is amplified by construction; it is a positive here because a
  filter that suppresses 260-molecule panels destroys abundant real evidence,
  not because dense amplification is scientifically independent.

## Commands (planned, recorded verbatim in evidence COMMANDS.txt)

cargo build/test for BASE/OFF/ON; generation via the committed runner;
runner phases: generate -> run BASE/OFF/ON -> seal -> score; canonical
Python/Rust suites; reference isolation; SHA256SUMS over the evidence
bundle; Otto-signed commit on branch work/x0Ksvf-strand-invariant-20261211.
