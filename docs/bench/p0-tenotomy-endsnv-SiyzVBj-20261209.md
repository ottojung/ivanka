# P0 tenotomy end-SNV guard: review-fix port on current main (SiyzVBj, 2026-12-09)

Successor to `p0/tenotomy-endsnv-port-m86lRjV-20261208` (@79d9270), addressing
the two blocking nits from the independent read-only re-review
(`WsJrrIEL-tenotomy-review-20261209`, verdict NO-MERGE / REQUEST-CHANGES).
Base is current `origin/main` (`f69920d`); the `79d9270` branch is left
untouched as the reviewed artifact.

## B1 fix (correctness): restored `seq.len() >= 128` floor

`keep_unauditable_haplotype` (`src/assembler/ranking/evaluation.rs`) now
requires `seq.len() >= 128` first, matching the audit's own floor
(`src/assembler/ranking_score/snv.rs:13`) and both reviewed predecessors.
Without it the guard would keep short Hamming-1 fragments the audit would
never certify, widening the guard in the adverse direction for the latency
objective. Added negative test `short_fragment_hamming1_is_not_kept_by_the_guard`
(100-nt pos-0 Hamming-1 pair, support 300/150, strong sampling: stays 1 contig).

## B2 fix (process): built directly on current main

The guard, the `tcJBn76` relative-abundance floor (`support*4 >= prior`),
seed protection behind `!is_seed`, the always-fed sampled map (test-only
empty-map wrapper under `#[cfg(test)]`), and the red/green plus negative
tests are ported onto `origin/main` `f69920d`. No cherry-pick, no force-push
of the reviewed branch.

## Scope

Source only under `src/assembler/` (`ranking/evaluation.rs`,
`ranking/selection.rs`, `ranking/mod.rs`, `ranking_tests/`,
`run/finish.rs`, `run/finish/audit.rs`, `run/mod.rs`). No MiCall, image,
container, benchmark-lane, or site change. No reference, truth, score, or
Psi input anywhere in the guard path (only `seq`/`support`/`retained` /
`retained_support` / sampled read map). The output-derived sidecar remains
deliberately uncarried (`write_snv_audit` uses `create_new`).

## Validation

Branch `p0/tenotomy-endsnv-SiyzVBj-20261209` on `origin/main` `f69920d`,
isolated clone, managed-cache target dir, `-j4` (host 32 GiB cgroup cap;
unconstrained `--all-targets` build was SIGKILLed once, shards used instead):

- `cargo fmt --all -- --check`: rc0.
- `rustc --test source_lints/mod.rs`: 6/6 pass; build-time structural lint
  (50-code-line / 10-entry, via `build.rs`) passes inside every build below.
- `cargo test --locked --bin ivanka`: 179/179 pass, including the 3 kept
  `end_snv` tests and the 4 `end_snv_negatives` tests (seed protection,
  two-SNV narrowness, empty map, NEW short-fragment floor).
- `cargo test --locked --test contract`: 51/51 pass.
- `cargo clippy --locked --all-targets -- -D clippy::correctness
  -D clippy::suspicious -D clippy::perf -D clippy::complexity`: rc0
  (25 pre-existing style warnings, none in the deny set, none in touched files).
- LOC (comment/blank-excluded): evaluation 38, selection 43, ranking/mod 20,
  ranking_tests/mod 36, end_snv 19, end_snv_negatives 35, finish 48,
  finish/audit 35, run/mod 44 — all <= 50. Dir entries: ranking 6, run 10.
- Fail-closed probes (throwaway copies, worktree verified clean afterwards):
  P1 guard-forced-false makes `end_proximal_supported_snv_neighbour_is_kept`
  FAIL; P3 relative-floor-removed makes
  `end_proximal_low_relative_abundance_is_still_suppressed` FAIL; P4
  len-floor-removed makes `short_fragment_hamming1_is_not_kept_by_the_guard`
  FAIL (B1 floor is behaviorally load-bearing); P2 guard-forced-true makes
  both abundance negatives FAIL.
- `python3 benchmarks/reference_isolation.py`: PASS, read-derived seeds only.

## Evidence boundary

Unit-level guard effect is proven by the red/green tests and the four
fail-closed probes. Guard effect on excess read-supported contigs in real
output and on downstream MiCall remapping/stitching latency is NOT proven
here: that requires the guarded frozen-source prospective trial
(physical-198, byte-exact MAX, >=90% per-sample floor, >=15%-abundant truth
preservation, strict all-r score AND runtime Psi non-regression), which is
NO-GO under current founder policy unless the owner reopens P0. No remap /
MiCall arm was run from this branch.

## Verdict

NO-GO for promotion. Issue stays OPEN; all-r and 90% floors binding.
