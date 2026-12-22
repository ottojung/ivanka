# Predeclaration v29: truth-free production pair-prefix multiplicity, default-off

Written and hashed BEFORE any v29 implementation is written and BEFORE any
v29 measurement or case regeneration runs. Source reading, branch setup,
hash verification, baseline build and baseline tests may run before or after
this hash. The scope, constants, edge-case policies, files, tests, validity
gate and decision rule below may not change after this hash; any change
requires a new predeclaration.

This is a NEW predeclaration. It does not amend v27 or v28. The sealed v28
result stays exactly as sealed (`ENDPOINT-SEPARATES`); nothing in it is
widened, reinterpreted, rerun or regenerated.

## Identity and placement

- Issue: `x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Antonina board), Ivanka P1
  synthetic alignment front. The binding 2026-12-01 founder decision makes
  P1 synthetic the active development priority; this increment makes no
  RAM, timing, admission or qualification claim.
- Agent: `UKG7WVPIll10L0sTyfhOzE-stirring` (SubQ Savant 1.4 Free).
- Host: `marceline-dev` (verified with `hostname`). The issue and the
  delegated task place this Ivanka P1 work here; the complete newest board
  page was read with no contrary host-placement direction.
- Repository: <https://github.com/ottojung/ivanka.git>. Own isolated clone
  `/tmp/opencode/UKG7-x0Ksvf-pairprefix-20261222/ivanka`; no shared checkout
  is edited.
- Work branch: `work/x0Ksvf-pair-prefix-production-v29-20261222`, started at
  the sealed v28 tip `dc6f2fe0c542971571f0219acd6b853c2dce0390`.
- `origin/main` fetched before this hash:
  `07734d2926b7c4809bda589282f4f8375cce13c8`. `AGENTS.md` at origin/main
  (sha256
  `d2e351462d4ad42800ec5b743377bdaa1f86c611a35b0140960de7e50bb2ea5a`)
  and `docs/intents/021-alignment-ram-qualification.md` (sha256
  `9205af5026c9ea514da49920c5df528c945310be70f961b926ebe315bcada747`)
  were read at it.

## Recovery-first: what is read, not repeated

- v28 is sealed at `dc6f2fe0`. Its evidence directory
  `benchmarks/expanded/x0Ksvf-endpoint-multiplicity-v28-20261222/` was
  verified read-only before this hash: `verdict-v28.json` sha256
  `dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`,
  `REPORT.md` sha256
  `5964030b44120188d534b5846919f40026be91cca6d87dd321ded5025bc664ae`,
  `SHA256SUMS` sha256
  `f4037abe` over both, `sha256sum -c` OK. Its binding predeclaration is
  `52112b61...` at `c434a741`.
- Zero v27/v28 cases are regenerated. No assembler arm runs. No sealed arm
  is rerun. No burned case is used to choose a threshold or a case.
- The sealed v28 rows are read only as aggregate test vectors for the
  decision rule, never as raw reads.

## Question

v28 showed, with truth-based span assignment, that UMI-free pair-prefix
multiplicity separates known-independent F probes (`D20` 1-2) from
amplification-dominated Z probes (`D20` 784-860), and repairs all five Z
rows the older classifier called `INDEPENDENT`. A production consumer has
no truth span, no UMI and no molecule label. Can the same statistic be
computed inside Ivanka from reads alone, by assigning complete read pairs to
a supplementary component through the existing k-mer membership test,
grouping them by exact pair-prefix identity, and reporting the multiplicity
summary behind a default-off feature? Does it handle prefix collisions,
read errors, short reads, low depth, missing metadata and empty input
explicitly, and does its decision rule reproduce the sealed v28 rows?

## Definitions (carried unchanged from v28 where they exist)

- Prefix length `k = 20`; amplification threshold `D_hi = 10`; duplicate
  floor `dup5 = 5`. These are the sealed v28 values; no new threshold is
  tuned or introduced.
- For one complete stored pair `[r1, rc1, r2, rc2]`, the two 5' ends are
  `left = min(r1, rc1)` and `right = min(r2, rc2)` (lexicographic, so the
  generator's mate-strand swap does not matter).
- `prefix_k(x)` is the first `k` bases, or the whole sequence when
  `len(x) < k`. The key is the unordered pair
  `(min(prefix_k(left), prefix_k(right)), max(...))`. Keys keep the actual
  base bytes and the actual lengths, so a short prefix never collides with a
  longer one and no hash collision can merge keys.
- Supporting pairs of a component: complete four-read records for which the
  existing `Index::member_pair` returns true. Membership is read-derived
  k-mer support, exactly the existing production test. No truth, reference,
  UMI or molecule label is consulted.
- `pairs` = number of supporting pairs; `distinct` = number of distinct
  keys; `max_multiplicity` = largest number of supporting pairs sharing one
  key; `dup5_pairs` = supporting pairs whose key multiplicity is at least 5;
  `dup5_fraction = dup5_pairs / pairs`, or 0.0 when `pairs = 0`.
- `amplified = max_multiplicity >= D_hi`. `low_depth = pairs < D_hi`; it is
  reported, and amplification is impossible below it by construction
  because a multiplicity cannot exceed the pair count.
- Explicit policies:
  - Prefix collisions are intended clustering, not errors: identical keys
    merge; keys sharing only one endpoint stay distinct.
  - Sequencing errors split a true cluster (a changed prefix is a new key).
    No error-tolerant radius is added in this increment: that is a new
    design decision and is not predeclared here. The split is a conservative
    under-call of amplification.
  - Non-ACGT bases are kept literally and compare exactly; nothing is
    normalized or dropped.
  - A trailing incomplete record (`seqs.len() % 4 != 0`) is ignored, as the
    existing `as_chunks::<4>` production pattern does.
  - Missing molecule metadata (`reads.molecules` empty) is irrelevant: the
    statistic never reads it. Missing reads give the empty summary.
  - Empty input: `pairs=0`, `distinct=0`, `max_multiplicity=0`,
    `dup5_fraction=0.0`, `amplified=false`, `low_depth=true`.
- The bounded read window stays 80,000 pairs, matching the existing
  molecule diagnostic's production bound.

## Implementation scope

Add only:

- `src/assembler/run/read_backed/ranking/independent/single/pair_prefix.rs`:
  the pure summary and the component scan.
- `src/assembler/run/read_backed/ranking/independent/single/tests/pair_prefix_support.rs`:
  focused unit tests.
- `src/assembler/run/read_backed/ranking/independent/single/tests/sealed_endpoint_rows.rs`:
  conformance test over the sealed v28 aggregate rows.
- `src/assembler/run/read_backed/ranking/independent/single/tests/sealed_v28_endpoint_rows.tsv`:
  the sealed-row test vector, extracted mechanically from `verdict-v28.json`.
- `benchmarks/expanded/pair_prefix_sealed_rows.py`: the extractor and its
  independent sealed-digest check.
- `benchmarks/expanded/test_pair_prefix_sealed_rows.py`: proves the TSV
  equals the mechanical extraction of the sealed verdict.
- `benchmarks/expanded/x0Ksvf-pair-prefix-production-v29-20261222/`:
  `REPORT.md`, conformance output and `SHA256SUMS` as the evidence bundle.
- `Cargo.toml`: one new default-off feature,
  `independent-pair-prefix-experiment = []`.
- The existing `classify.rs` and `tests/mod.rs` wiring behind that feature.

The diagnostic line is fixed:

`IVANKA_COMPONENT_PAIR_PREFIX component=<N> pairs=<P> distinct=<U> max=<M> dup5=<D> amplified=<true|false> low_depth=<true|false>`

It is written to stderr only when the feature is enabled. No decision,
score, gate, cap, threshold, boundary, default, MiCall, main or
maxloop/next state changes. The default build compiles no new decision path.

## Deterministic tests

Rust unit tests over in-memory reads and a non-repetitive synthetic contig:

1. eight copies of one pair prefix give one key, max 8, dup5 all 8;
2. independent pair prefixes stay distinct, max 1;
3. mate-swap pairs share a key;
4. pairs sharing one endpoint but not the other stay distinct (prefix
   collision policy);
5. a one-base error splits a five-copy cluster into max 5 plus a distinct
   key (error policy, documented under-call);
6. reads shorter than `k` keep their length and do not collide with longer
   reads;
7. nine identical pairs are not amplified and are low-depth; ten are
   amplified and not low-depth;
8. empty reads give the empty summary and no division by zero;
9. pairs outside the component are ignored;
10. the result is identical with empty and with populated molecule labels
    (truth-free / missing-artifact policy);
11. a trailing incomplete record is ignored.

Sealed-row conformance: the TSV holds every sealed v28 row (7 F, 10 Z) with
its sealed `pairs`, `distinct_keys`, `max_multiplicity`, `dup5_fraction` and
`endpoint_amplified`, plus its kind, seed, span, category and the verdict
digest. The Rust test re-derives `amplified` from `pairs` and
`max_multiplicity`, checks it equals the sealed flag on all 17 rows, checks
`max <= pairs`, `distinct <= pairs`, the aggregate `fE = 0`, `zE = 1`,
`sepE = 1` and decision `ENDPOINT-SEPARATES`, and the repair subset 5/5.
The Python test re-extracts the TSV from the sealed verdict and requires
byte equality, so the vector cannot drift from the sealed source.

## Validity gate and fixed decision rule

All must hold:

- **G0 sealed input:** `verdict-v28.json` matches the pinned digest above.
- **G1 default unchanged:** `cargo fmt --all -- --check` is clean;
  `cargo test` (default features) passes with the same existing tests, and
  the new tests are feature-gated.
- **G2 feature build:** `cargo test --features independent-pair-prefix-experiment`
  passes, including every test listed above.
- **G3 sealed conformance:** all 17 sealed rows agree, aggregate
  `ENDPOINT-SEPARATES`, repair 5/5.
- **G4 bounded diff:** the change touches only the files listed above; no
  existing constant, gate, cap, threshold, boundary or default is edited.

Decision, first applicable:

1. **NO-GO / BLOCKER** if G0 or G3 fails, or if the statistic cannot be
   computed from reads without truth or UMI.
2. **GO** if G0-G4 all hold.
3. Otherwise **PARTIAL**, naming the failing gate; no production claim.

## Interpretation rule (fixed above, applied from the result)

- **GO:** the v28 pair-prefix discriminator has a production-feasible,
  truth-free, default-off implementation with deterministic coverage of the
  stated edge cases and sealed-row agreement. It is a diagnostic only; it
  authorizes no gate, cap, threshold, boundary or default change and no
  P1-pass claim.
- **PARTIAL or NO-GO:** no production claim; the exact failing gate and the
  missing design input are recorded for the next owner.

## Stop rule

One implementation increment on this branch. No v27/v28 case regeneration,
no assembler arm, no new seed, no retry, no threshold or prefix-length change,
no error-radius clustering, no gate consumption, no merge to main or
maxloop/next. A failure is recorded, not rescued by retuning on burned rows.

## Limits

The production assignment is component membership, not the v28 truth span;
the multiplicity summary is identical once a pair set is fixed, but the pair
sets are not the same kind of object. Exact prefix identity under-counts with
sequencing errors and over-counts two independent fragments with identical
prefixes. Native HXB2 synthetic evidence only; no clinical data. No claim is
made about assembler output, MiCall, physical samples, RAM, timing,
qualification, Psi, admission, promotion or enablement. The feature stays
default-off.
