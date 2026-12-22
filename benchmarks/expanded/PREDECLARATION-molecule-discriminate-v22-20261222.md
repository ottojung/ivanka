# Predeclaration v22: molecule-multiplicity discrimination for a c1-style split-off component

Written and hashed BEFORE any v22 assembler arm runs. Source reading, clone
and worktree setup, sealed-artifact recovery, hash verification, freshness
searches, unit tests, formatting and builds may run before or after this
hash. The cases, arms, binaries, classifier, thresholds, validity gates,
decision rule and stop rule below may not change after this hash; any
change requires a new predeclaration.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; the RAM section applies
  only to RAM-gated work and this experiment makes no RAM, timing,
  admission or qualification claim.
- Agent: `1PssTjNHIqChFl17EgvmU8-firing` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the newest board comments
  contain no different host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Isolated clone
  `/workspace/1PssTj-x0Ksvf-pcr-discriminate-20261222/ivanka`; no shared
  checkout is edited.
- Work branch: `work/x0Ksvf-amp-discriminate-v22-20261222`, started at the
  pushed v21 tip `08b43c55083c1a89542e5eeecf28433da23e6554`.
- `origin/main` fetched before this hash: `8c4f32f1a12dde6298f24a1c2f618a91970cb330`.
  `AGENTS.md` and `docs/intents/021-alignment-ram-qualification.md` were read
  at it.

## Recovery-first: what is reused, not repeated

The v18/v19/v20/v21 temporary evidence roots no longer exist on this host.
Their committed manifests, seals, runs records and source survive on the
pushed branches, and the 25146 case is deterministic from its sealed
manifest:

- The sealed v18 case manifest `dense-25146` declares
  `pcr_jackpot`, seed 25146, 40000 pairs, `umi_pool=jackpot`,
  `umi_molecule_count=520`. Regenerating exactly that recipe with the v18
  tree's `expanded.synthetic.generate_case` reproduces every sealed digest:
  `reads/R1.fastq.gz b7b7717041ad464205fff153fb14b9edebbe7c89277abdef94b46181d45a2250`,
  `reads/R2.fastq.gz 2d950c5413f9e5b4622d8a86ad046e0ff86fe4273185414261dcbc59c162222d`,
  `hidden-truth/haplotypes.fasta ccb0524c9b019bf23264121b4ad47003c28ed12a34f6eca383c0564160473679`.
- Release binaries built from the v18 tree reproduce its sealed identities:
  `off 6c84df3c57977e3266d44cca62af76886f973d21474271f035c2967ec52e0854`,
  `clamp f8ec30289e301ea217307adb87b712483fbf5ea825b05f9799f136903e80c086`.
  Running them on the regenerated case reproduces the sealed outputs exactly:
  `off 3d5cf78119d6daf4e8de2213f174a9786f8f466cd5371a0dd0d9458f630b67f4`
  (one 9681-nt contig spanning truth `[5,9686)`),
  `clamp 89a1aa721316f11d2ec6803103a314543bdea385576c50dc8a2032cc384d76d8`
  (one 8410-nt contig spanning truth `[1268,9678)`).
- These are recovery runs checked against already sealed digests, not new
  experimental arms. Zero v1-v21 cases or arms are rerun for a result.
- The 02:03Z read-only diagnosis and the v19/v20 reports are read as
  context, not reinterpreted. v20's binding `H0-CONFIRMED-46` already
  accepted 25146 as a path exchange, not a repair.

## The target component

The 25146 off assembly is one 9681-nt contig spanning truth `[5,9686)`.
The clamp assembly is one 8410-nt contig spanning truth `[1268,9678)`, and
the clamp log records 1284-nt candidates (the left piece). The off contig's
first 1284 nt map to truth `[5,1289)`, overlapping the clamp contig by 21 nt.
The **target span** is the truth interval `[5,1268)`, the left region covered
by off and not by clamp. This is the c1-style split-off component.

## Question and hypotheses

For the target span, is its read support amplification bias (copies of few
molecules) or independent fragment evidence (many molecules, no dominant
one)?

- **H-amp**: the target is supported by few molecules or one dominant
  molecule, so appending it as a second path would treat amplification as
  independent evidence.
- **H-ind**: the target is supported by many molecules with low per-molecule
  share and a multi-molecule tiling, so it is independent fragment evidence.

This is a discrimination, not a repair claim. No threshold, gate, cap or
production default is changed by the verdict.

## Classifier (bound)

For a component span `[start,end)` on truth and a case:

1. Supporting molecules are the evaluation-only generator molecules whose
   fragment interval `[fragment_start, fragment_start+fragment_insert)`
   overlaps `[start,end)` by at least 50 nt.
2. `reads(m)` is the number of R1 reads carrying molecule `m`'s exact
   `UB:Z` token (the established read-count method).
3. `n` = supporting molecules; `total` = sum of their reads;
   `max` = largest; `share = max/total` (1.0 when total is 0).
4. `tiling` = greedy interval cover from `start`, one molecule per step,
   always taking the furthest right endpoint among intervals starting at
   or before the current position; `tiling_reaches` = it reaches `end`.
5. `min_depth` = minimum number of supporting fragment intervals covering
   any position of the span.

Category, in this order:

- `AMPLIFICATION` if `n <= 3` or `share >= 0.50`.
- `INDEPENDENT` if `n >= 10` and `share <= 0.10` and `tiling >= 3` and
  `tiling_reaches` and `min_depth >= 1`.
- `INCONCLUSIVE` otherwise.

The native classifier is the assembler's own
`IVANKA_COMPONENT_MOLECULE_SUPPORT component=... molecules=N identities=I
max_identities=K` line, with `native_share = K/I` and the same `n<=3` /
`share>=0.50` amplification and `N>=10` / `share<=0.10` independence
bounds. It has no tiling term.

## Controls

The classifier must return the forced category on both controls, otherwise
it has not been shown to discriminate and the verdict is INVALID:

- **Positive amplification control**: `clonal` pool, fresh seed 25650,
  40000 pairs, 520 declared molecules. The generator assigns every pair to
  one original molecule, so any component has `n = 1`.
- **Negative independent control**: `independent` pool, fresh seed 25651,
  40000 pairs, 520 molecules. The generator assigns one pair to each
  molecule, so a whole-truth component has `n = 520` and `share = 1/520`.

Both controls classify the whole truth span `[0, truth_length)`. Seeds
25650 and 25651 were freshness-searched before this hash: no board message
contains either as a standalone number, and `origin/main` has only
incidental digit substrings inside unrelated hashes.

## Cases and arms

- Target: the recovered sealed 25146 case above.
- Controls: the two generated cases above.
- Exactly three arms, no retry:
  1. `molecule` binary (features `umi-copy-clamp`,
     `umi-independent-assigned-denominator-experiment`) on 25146;
  2. `off` v18 binary on the clonal control;
  3. `off` v18 binary on the independent control.

Every invocation is `--reads1 R1.fastq.gz --reads2 R2.fastq.gz --output OUT`
with an empty child environment, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400,
`RLIMIT_CORE` 0, a 900 s wall timeout and no retry. Outputs are written
before truth is opened. The `molecule` binary is built from this branch;
its digest is recorded after the build. The `off` binary is the recovered
v18 binary whose digest is quoted above.

## Code increment

This branch adds `single/molecule.rs`, a molecule-multiplicity summary for
one supplementary component, and prints it from `single/classify.rs` behind
the existing `umi-independent-assigned-denominator-experiment` feature. It
changes no assembled base or contig; it only makes the discrimination
observable inside the assembler. Focused unit tests cover copies of one
molecule versus independent molecules. The canonical suite is run for the
default and feature builds.

## Validity gates

- **V0** the regenerated 25146 read and truth digests equal the sealed v18
  manifest entries.
- **V1** the recovered off and clamp FASTA digests equal their sealed v18
  entries.
- **V2** each control manifest records the declared family, seed, pairs,
  pool and molecule count, and its read digests are recorded.
- **V3** the target's native line is present and reports `I > 0`.
- **V4** the classifier returns `AMPLIFICATION` on the clonal control and
  `INDEPENDENT` on the independent control.
- **V5** all three arms exit 0 with an output file and a stderr log.

## Binding decision

- `INVALID` if any of V0-V5 fails.
- `TARGET-AMPLIFICATION` if the Python target category or the native target
  category is `AMPLIFICATION`.
- `TARGET-INDEPENDENT` if both are `INDEPENDENT`.
- `TARGET-INCONCLUSIVE` otherwise.

The issue-level answer is `amplification-bias refuted / independent fragment
evidence supported` only for `TARGET-INDEPENDENT`; it is `amplification
supported` only for `TARGET-AMPLIFICATION`; otherwise it remains open.

## Predictions

V0-V2 and V5 hold from the recovery already done. V4 holds by construction
of the two pools if the classifier is sound. The target is predicted
`INDEPENDENT` by the 02:03Z diagnosis (51 molecules, top share 2.48%, six
molecules tile the region), but this predeclaration does not assume it.

## Stop rule

Exactly the three declared arms and declared cases; no early stop, seed
shopping, extra arm, retry, post hoc exclusion or threshold change. A host
kill of an arm stops the experiment as `blocked` rather than being silently
retried.

## Limits

Native-only HXB2 synthetic, one dense insert length, one target case and
two metric-validation controls; exact UMI equality is the declared
molecule identity; the target span is derived from sealed assemblies. No
MiCall, RAM, timing, Psi, admission, promotion, enablement or qualification
claim is made. The feature stays default-off.
