# v31: assembler-side consumption of the tolerant pair-prefix multiplicity

Issue `x0KsvfS2hPqfj2ZTQlaQW7-cunning`, agent
`LdpSdFW6Fz5CAtLqUDG8jl-powerless` (SubQ Savant 1.4 Free), host
`marceline-dev` (hostname verified). Repository
<https://github.com/ottojung/ivanka.git>, own isolated clone
`/tmp/opencode/LdpSdF-x0Ksvf-consume-v31-20261222/ivanka`; no shared
checkout edited. Branch `work/x0Ksvf-pair-prefix-consumption-v31-20261222`,
started at the delivered v30 tip `6ede644a`. `origin/main`
`07734d29` fetched; `AGENTS.md` `d2e35146` and Intent 021 `9205af50` read.

Binding predeclarations:
`benchmarks/expanded/PREDECLARATION-pair-prefix-consumption-v31-20261222.md`
sha256 `b705313170c8d392b685e1027e204315f5599153a3e524916b49a15ef6b07a5b`
at `93b70e3f`, and the corrective inventory
`...-v31a-20261222.md` sha256
`1cc1b0eb8b8f6c69844139fc3cd78ce64301df8385b8f7be8a013d5fa0acf8c4` at
`3393c3db`. v31a supersedes v31 only in the exact file inventory. These
reports summarize; the hashed files govern.

## Recovery-first

Read only, never regenerated or rerun:

- v30 `SHA256SUMS` sha256 `910fb325...`, `sha256sum -c` OK over 9 files.
- v29 `SHA256SUMS` sha256 `b47f0587...`, `sha256sum -c` OK over 11 files.
- Sealed v28 verdict `dd48b5b5...`; sealed v23 verdict `e779de15...` and
  target FASTA `89a1aa72...`.

Zero v27/v28 cases were regenerated and zero sealed assembler arms were
rerun.

## Implementation

New default-off feature
`independent-pair-prefix-consumption-experiment = ["independent-pair-prefix-tolerant-experiment"]`.
At the supplementary-component selection in `single::supplement`, after the
unchanged `threshold::supplement` result (`baseline`), the tolerant pair-prefix
summary `s` is consumed as:

```
dominated = s.pairs > 0 && (s.distinct <= 3 || 2 * s.max_multiplicity >= s.pairs)
selected  = baseline && !dominated
```

This is the sealed v22 amplification classifier's `n <= 3` / `share >= 0.50`
applied to prefix fragments, not a new tuned threshold. It can only remove a
candidate the baseline accepted. The fixed line is:

`IVANKA_COMPONENT_PAIR_PREFIX_CONSUMPTION component=<N> pairs=<P> fragments=<U> copies=<M> dominated=<true|false> baseline=<true|false> selected=<true|false>`

No existing gate, cap, threshold, boundary, default, MiCall, main or
maxloop/next state changes. Twelve focused tests cover the model panel,
the exact-0.50 boundary, the just-below row, the `n <= 3` conservative cost,
empty input, baseline-false, suppression, preservation and the fixed line.

## Validation

| Gate | Command | Result |
|---|---|---|
| G0 | v30/v29 `SHA256SUMS` digests and verify; sealed v28/v23 digests | match; verify OK |
| G1 | `cargo fmt --all -- --check` | clean |
| G1 | `cargo test --locked` | 224 passed, 0 failed (exact baseline) |
| G2 | `cargo test --locked --features independent-pair-prefix-consumption-experiment` | 274 passed, 0 failed (12 new) |
| G2 | clippy deny set, with and without the feature | rc 0 both; no warning in new files |
| G3 | model panel T1-T8 | all hold |
| G4 | inventory | matches v31a |
| G5 | three-case real cohort | **zero consumption rows on ON-T, ON-C and ON-I** |

Release binary sha256
`37548c0333ea822d5c60ca54c38f7e2fc642aac08a7faddcf73d0d27bcb2cb20`.

## Real cohort result: INVALID

All three arms exited 0 with outputs written before truth was opened, but no
arm reached a consumption decision:

| arm | case | rc | contigs written | consumption rows |
|---|---|---|---|---|
| ON-T | 25146 target | 0 | 1 | 0 |
| ON-C | clonal 25650 | 0 | 1 | 0 |
| ON-I | independent 25651 | 0 | 0 | 0 |

The cause is structural in the current assembler, visible in the sealed logs:
`independent::append` returns before `single::choose`/`supplement` unless it
has at least two eligible contigs. ON-T wrote one contig. ON-C reported nine
components but only component 0 was eligible
(`IVANKA_INDEPENDENT_ELIGIBILITY ... eligible=true primary=true`, the rest
`len=150 ... eligible=false` under the 500-nt breadth rule), so fewer than two
were eligible. ON-I wrote no contigs from 520 pairs. This is the exact
obstacle, not an inferred one.

Under the predeclared first-applicable rule this is **INVALID**: no cohort
claim, no suppression claim and no retuning. The cohort, predicate and
thresholds stay as predeclared; no seed was replaced and no row was
reclassified. The twelve unit tests are the only positive evidence for the
rule; the real cohort A/B remains blocked until a case reaches the
supplementary decision.

Descriptively (not a predeclared endpoint), `ON-T.fasta` sha256
`3d5cf78119d6daf4e8de2213f174a9786f8f466cd5371a0dd0d9458f630b67f4` equals
the sealed v18 off 25146 FASTA, so the target arm reproduces the sealed
baseline byte for byte; the consumption feature is inert there because the
decision is never reached.

## Limits

Three native HXB2 synthetic cases, one insert-length family, no MiCall and no
P1 campaign. The prefix-component count is a heuristic fragment estimate, not
molecule identity, and single linkage can chain. The clonal control is the
only declared amplification model in the cohort. No claim is made about
assembler alignment, MiCall, RAM, timing, qualification, Psi, admission,
promotion or enablement. The feature stays default-off.
