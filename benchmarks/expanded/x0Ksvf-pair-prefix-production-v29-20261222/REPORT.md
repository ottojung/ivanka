# v29: truth-free production pair-prefix multiplicity, default-off

Issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning`, agent
`UKG7WVPIll10L0sTyfhOzE-stirring` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified). Repository
<https://github.com/ottojung/ivanka.git>, own isolated clone
`/tmp/opencode/UKG7-x0Ksvf-pairprefix-20261222/ivanka`; no shared checkout
edited.

Binding predeclaration
`benchmarks/expanded/PREDECLARATION-pair-prefix-production-v29-20261222.md`
sha256
`ce6e9016a06b836a85c57c34a638ca0fa9cfdbf909a1bf4824a4f30687bde22b`
at `1be851d2`, board-posted before any v29 implementation, measurement or
case regeneration. Corrective predeclaration
`benchmarks/expanded/PREDECLARATION-pair-prefix-production-v29a-20261222.md`
sha256
`f25956b88f814f2ecbd6d178c065f51ba69985520c828abb81151ca1fafef1df`
at `5a86ba03` supersedes v29 only in the exact file and test inventories;
constants, policies, gates and decision rule are unchanged. These reports
summarize; the hashed files govern.

## Recovery-first

The sealed v28 evidence was read only, never regenerated or rerun:

- `verdict-v28.json` sha256
  `dd48b5b56f67410756f4745decb65232e61fb8a7d0eef65555f599dba5da4f93`
- `REPORT.md` sha256
  `5964030b44120188d534b5846919f40026be91cca6d87dd321ded5025bc664ae`
- `SHA256SUMS` sha256 `f4037abe...`, `sha256sum -c` OK.

Zero v27/v28 cases were regenerated, zero arms rerun, no assembler executed,
no burned row was used to choose a threshold. The sealed rows are used only
as aggregate conformance vectors.

## Implementation

New default-off Cargo feature `independent-pair-prefix-experiment = []`.
Module path
`assembler::run::read_backed::ranking::independent::single::pair_prefix`,
wired into `classify` after the existing optional molecule diagnostic. It
emits on stderr only when the feature is enabled:

```
IVANKA_COMPONENT_PAIR_PREFIX component=<N> pairs=<P> distinct=<U> max=<M> dup5=<D> amplified=<true|false> low_depth=<true|false>
```

The statistic is exactly the sealed v28 one: `k = 20`, `D_hi = 10`,
`dup5 = 5`, key = unordered pair of the two 5' mate prefixes, mate order
canonicalized. Supporting pairs are complete four-read records assigned to a
supplementary component by the existing `Index::member_pair` k-mer
membership. No truth span, UMI, molecule label or reference is read.

Explicit policies implemented and tested: prefix collisions merge only when
both endpoints match; one-base errors split a cluster (conservative
under-call, no error radius); short reads keep their length and cannot
collide with longer ones; non-ACGT bases compare literally; a trailing
incomplete record is ignored; empty molecule metadata is irrelevant; empty
reads give an all-zero non-amplified summary with `dup5_fraction = 0`; fewer
than `D_hi` pairs cannot be amplified and are reported `low_depth`; the
80,000-pair window matches the existing molecule diagnostic.

## Structural notes

The structural lint's 50-code-line limit forces the predeclared
`pair_prefix.rs` module to be a `pair_prefix/` directory (`mod.rs`,
`endpoint.rs`, `summary.rs`, `report.rs`) at the same module path. The
`disjoint` helper was moved verbatim from `single/mod.rs` to `counts.rs`
(identical body, now `counts::disjoint`) to keep `single/mod.rs` under the
limit after adding the module declaration. The sealed-row tests are split
across two files for the same limit. These are layout changes only: no
existing constant, gate, cap, threshold, boundary, default or decision was
edited.

The v29a predeclaration records this exact inventory after the independent
audit, so G4 is evaluated against the actual layout. It also corrects the
v29 report's premature claim that the one-base-error test existed: it did
not at `377a699a`, and it is now written and passing in
`tests/pair_prefix_tests/errors.rs`.

## Validation

| Gate | Command | Result |
|---|---|---|
| G0 | Python extractor over sealed verdict | digest matches `dd48b5b5...` |
| G1 | `cargo fmt --all -- --check` | clean |
| G1 | `cargo test` | 224 passed, exactly the pre-change baseline at `dc6f2fe0` |
| G1 | `cargo clippy --locked --all-targets -- -D correctness -D suspicious -D perf -D complexity` | rc 0, only pre-existing warnings elsewhere |
| G2 | `cargo test --features independent-pair-prefix-experiment` | 246 passed (22 new), 0 failed |
| G2 | clippy with the feature | rc 0, no warning in the new files |
| G2 | `ruff check --select E4,E9,F,B006,B018,B023` on the two new Python files | pass |
| G3 | Rust sealed-row conformance | 17/17 endpoint calls agree; `fE=0`, `zE=1`, `sepE=1`, decision string `ENDPOINT-SEPARATES`; repair 5/5 |
| G3 | `python3 -m unittest benchmarks.expanded.test_pair_prefix_sealed_rows` | 3/3 pass; TSV byte-equal to the sealed extraction |
| G4 | bounded diff against the v29a inventory | matches; `disjoint` moved verbatim, no semantic edit |

Canonical Python suite with the project venv (numpy present): 2516 tests,
one failure
`test_run_storage...test_write_json_matches_canonical_bytes_in_both_representations`.
That failure is a zlib/gzip byte-representation difference in this
environment, unrelated to this diff, and it reproduces on a pristine
`dc6f2fe0` worktree of the same clone. No other test failed.

## Independent sealed readback

Computed directly from `verdict-v28.json` without importing the implementation
(`sealed-readback.json`): 7 F and 10 Z rows, `fE=0.0`, `zE=1.0`, `sepE=1.0`,
decision `ENDPOINT-SEPARATES`, repair 5/5, max F `D20=2`, min Z `D20=784`,
clonal control 38911, independent control 2.

## Decision

**GO** under v29a G0-G4. The only correction after the first audit was
process: the missing one-base-error test is now present and passing, and the
file inventory is the v29a one. This is a diagnostic implementation increment
only: no gate, cap, threshold, boundary, default, MiCall, main or maxloop/next
change, no qualification and no P1-pass claim. The feature stays default-off.

## Limits

Production assignment is component membership, not the v28 truth span, so
the pair sets are not the same object even though the multiplicity summary is
identical. Exact prefix identity under-counts with sequencing errors and
over-counts two independent fragments with identical prefixes. Native HXB2
synthetic evidence only; no clinical data. No claim is made about assembler
output, MiCall, physical samples, RAM, timing, qualification, Psi,
admission, promotion or enablement.
