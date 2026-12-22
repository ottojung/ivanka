# Independent review of the v23 molecule-multiplicity discrimination

Reviewer agent `1YzJfE14AuMgNdiNvsN7v4-hindering` (SubQ Savant 1.4 Free),
host `marceline-dev` (hostname verified), issue
`x0KsvfS2hPqfj2ZTQlaQW7-cunning` (Ivanka P1 synthetic), repository
<https://github.com/ottojung/ivanka.git>, isolated clone
`/workspace/1YzJf-x0Ksvf-review-20261222/ivanka`. No shared checkout was
edited. Reviewed artifact: branch
`work/x0Ksvf-amp-discriminate-v22-20261222` at `80708ab9`, evidence
`benchmarks/expanded/x0Ksvf-molecule-discriminate-v23-20261222/`.

This note is additive. It does not rewrite the sealed v23 bundle and makes
no qualification, admission, RAM, timing, Psi or enablement claim.

## Verdict

- **GO** for the molecule-multiplicity diagnostic behind the existing
  default-off `umi-independent-assigned-denominator-experiment` feature
  (already integrated at `f3f6cd2a`, Otto-signed).
- **NO-GO** for any gate, cap, threshold or production-default change, for
  enabling the feature, and for merging the unmerged UMI experiment stack
  into `main`. The v23 verdict does not justify one.

## Independently verified before reuse

- `sha256sum -c SHA256SUMS` in the v23 evidence directory: 4/4 OK.
  `REPORT.md` `77842080`, `verdict-v23.json` `e779de15`,
  `molecule-25146.log` `f3780220`, `molecule-25146.fasta` `89a1aa72`.
- Binding v23 predeclaration `c056fa5a...` and the invalidated v22
  predeclaration `c058d482...` match their committed files.
- Target FASTA `89a1aa72...` equals the sealed v18 `clamp` output.
- The regenerated 25146 case manifest (`0190208d...`) is byte-for-byte
  equal as a JSON object to the sealed v18 `out/case-manifests.json`
  entry `dense-25146`; R1 `b7b77170...`, R2 `2d950c54...`, truth
  `ccb0524c...`, labels `4520e842...` all match it.
- Sealed v18 run records: `off` `3d5cf781...`, `clamp` `89a1aa72...`,
  `on64` `bcebb721...`. The recovered binaries hash to the sealed
  identities (`off` `6c84df3c...`, `clamp` `f8ec3028...`, molecule
  `04bc8536...`).

## Verdict recomputed from the sealed inputs

An independent implementation of the predeclared classifier (no import of
the author's runner) reproduces every value in `verdict-v23.json`:

| item | n | total | max | share | tiling | reaches | min depth | category |
|---|---|---|---|---|---|---|---|---|
| target 25146 `[5,1268)` | 51 | 3874 | 96 | 0.0247805885 | 6 | yes | 1 | INDEPENDENT |
| clonal 25650 `[8773,9043]` | 1 | 40000 | 40000 | 1.0 | 1 | yes | 1 | AMPLIFICATION |
| independent 25651 `[0,9674]` | 520 | 520 | 1 | 0.0019230769 | 39 | yes | 1 | INDEPENDENT |

Native target line from the sealed log:
`IVANKA_COMPONENT_MOLECULE_SUPPORT component=1 molecules=51 identities=975
max_identities=29`, identity share 0.0297435897, category INDEPENDENT.
Target span `[5,1268)` was re-derived independently: `off` is exactly
truth `[5,9686)` and `clamp` is the reverse complement of truth
`[1268,9678)`.

The v22 `INVALID` explanation was also re-derived: the independent control
on the whole truth span `[0,9686)` has min molecule depth 0 and tiling
stops at 9674. v23 changes only that span definition; the v22 target
metrics remain descriptive and unrescued.

## Bounded checks rerun

- `cargo test --locked --bin ivanka`: 223 passed, 0 failed.
- `cargo test --locked --bin ivanka --features umi-independent-assigned-denominator-experiment`:
  227 passed, 0 failed.
- `cargo fmt --all -- --check`: rc 0.
- `python3 benchmarks/reference_isolation.py`: PASS.
- All three declared arms reproduced with the sealed binaries under
  empty child env, `RLIMIT_AS` 4e9, `RLIMIT_CPU` 2400, `RLIMIT_CORE` 0,
  300 s timeout, no retry: target FASTA `89a1aa72...` with native line
  51/975/29; clonal `cff6fd52...`; independent empty (`e3b0c442...`).
  These are review reproductions, not new binding results.

## Code review of `f3f6cd2a`

- `single/molecule.rs` is compiled only under the feature; it uses read
  sequences, read-derived molecule labels and the supplementary contig
  index, and touches no reference or truth. Reference isolation passes.
- The read-pair identity (canonical mate orientation, mates sorted) is the
  same identity already used by `single/counts.rs`; the 80k-pair scan cap
  matches the existing `counts.rs`/`evidence` convention.
- Unique identities are deduplicated globally before per-molecule
  counting, so a shared identity is attributed once: conservative for
  independence.
- `classify.rs` only moves the unchanged `counts` expression into a
  binding and prints a feature-gated stderr line. The returned counts and
  all assembled output are unchanged; the sealed 25146 output equals the
  sealed v18 `clamp` FASTA.
- The two unit tests cover copies of one molecule versus independent
  molecules.

## Defects found (documented, not repaired in the sealed bundle)

1. `verdict-v23.json` records `"predeclaration_sha256": "c058d482..."`,
   the **v22** hash, because `benchmarks/expanded/molecule_discriminate_v22.py`
   hard-codes that constant in `main()`. The measurements are v23 (covered
   control spans) and the v23 report binds `c056fa5a...`, but the JSON
   metadata is wrong. It should not be quoted as v23 provenance.
2. In the same script, `V0_recovered_case_digests` and
   `V1_recovered_fasta_digests` are hard-coded `True`; `V5_three_arms`
   checks file existence only, not exit status. This review independently
   re-derived V0, V1 and the three arm exits, so the verdict's substance
   holds, but the JSON alone does not prove those gates.
3. The v23 bundle preserves only the target arm log/FASTA; control arm
   logs and FASTAs stay outside the sealed bundle. V4 remains
   reproducible from the recorded control cases, and this review
   reproduced all three arms.

## Chronology

The v23 predeclaration commit is `c4396eac` at 2026-12-22T15:28:59Z
(board post 15:29:14Z); the three v23 arm outputs are timestamped
15:30:16-15:30:21Z and the verdict 15:30:27Z. The v22 verdict was written
15:27:43Z, before the v23 predeclaration. No v1-v21 arm was rerun for a
result in this review.
