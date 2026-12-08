# P0 tenotomy — end-proximal SNV guard ported to current main (m86lRjV, 2026-12-08)

Host `marceline-dev` verified. Ivanka P0 only. UNMERGED source branch; no
MiCall/common/runner/service/controller/frozen/P1/PX write; no OCI image,
benchmark, MiCall rerun, merge, deploy or physical arm. Reference, truth,
score and Psi are blind at assembly and selection. Issue stays OPEN; no
P0/physical/Psi or clinical claim. All IVA runtime figures elsewhere remain
exploratory and nonqualifying.

## Durable inputs

- Follow-up review `CxydL2Pqq1d9CFuO3qrnhZ-fraenkel` (2026-12-08 04:32Z),
  `/workspace/CxydL2Pqq1d9CFuO3qrnhZ-fraenkel-tenotomy-review-20261208/`
  (REVIEW.md sha256 `2c366abf…1230`, COMMANDS.txt sha256 `c9ad8fbd…f2d`).
  Verdicts: `m6sJOH@44796b99` APPROVE as source experiment, not mergeable
  as-is; `tcJBn76@060e90a8` APPROVE logic, REQUEST-CHANGES on scope; both
  orphaned from main (PR #518 CLOSED unmerged 2026-12-05T06:39:25Z);
  cherry-pick conflicts; trial design GO, execution NO-GO.
- Merged distribution doc `docs/bench/p0-tenotomy-distribution-DVJkoIf-20261206.md`
  on main (via merge `9a58f6c`): NO-GO for any suppression change; the
  end-proximal guard is absent from main.

## Repository identity and base

- Remote `https://github.com/ottojung/ivanka.git`, isolated clone
  `/workspace/m86lRjV-tenotomy-port-20261208`.
- `origin/main` at port time `382aa2c` ("Merge reviewed PX service
  observability"); `fb32dc93` (the review's main) is an ancestor.
- Branch `p0/tenotomy-endsnv-port-m86lRjV-20261208`.

## Named review findings and their disposition

1. **Portability (blocking for reuse).** Both candidates predate the
   `2e157ac` module refactor; `src/assembler/run/test_finish_failclosed.rs`
   and `test_finish_seq.rs` no longer exist and `selection.rs` conflicts.
   Resolved by porting the two guards onto current main instead of
   cherry-picking (below). The old branches and their receipts are
   untouched.
2. **m6sJOH doc: "FASTA changed in 3/10".** The committed results show
   `seqs_equal_fixed == false` in **4/10** (`a175273b`, `b8d60dac`,
   `6834eeb`, `11d9c302`; the doc's 6834eeb "309-nt swap" is the fourth).
   Recorded here; the historical branch doc is a receipt and is not edited.
3. **tcJBn76 doc: `evaluation.rs` 42 LOC.** The review's run of the lint's
   own counter reports **36**. Not carried into this branch.
4. **tcJBn76 blocking nit: committed 832 KB release binary**
   `bin/ivanka-abundfloor-tcJBn76`. Not carried; this branch has no binary.
5. **Both docs: "PR #518 open".** It is closed unmerged; the branch base is
   orphaned. This branch is based on current main, not on #518.

## Ported change (tiny, general, reference-blind)

- `src/assembler/ranking/evaluation.rs`: `keep_unauditable_haplotype`
  returns true only when the sampled read map is non-empty, support is at
  least the audit's absolute floor (50), no central unphased audit row was
  produced, and some retained **equal-length exactly-Hamming-1** neighbour
  has `support*4 >= prior_support` (the audit's relative-abundance floor).
  `evaluate` returns the extra flag.
- `src/assembler/ranking/selection.rs`: one `&& !unauditable` on the single
  existing suppression branch, so it covers both the 95% overlap rule and
  `short_shadow`. It sits behind `!is_seed`; protected seeds are untouched.
- `src/assembler/run/finish/audit.rs`: production always passes
  `reads.seed_counts`; the empty-map `select_supported_contigs` wrapper is
  now `#[cfg(test)]`, so the old dead-guard path cannot compile into the
  ordinary invocation. This is the current-main equivalent of the base
  commit `63a635ad` needed for the guard to be live at all.

**Deliberate deviation:** the automatic output-derived audit sidecar from
`63a635ad` is **not** carried. `write_snv_audit` uses `create_new`; a retry in
the same output directory would fail the whole run, and the review left that
semantics to the owner. The explicit `--unphased-snv-audit` channel is
unchanged. This branch changes no output-file behaviour.

## Tests (new; all source-only, synthetic k-mers)

`src/assembler/ranking_tests/end_snv.rs` and `end_snv_negatives.rs`:

- `end_proximal_supported_snv_neighbour_is_kept` — 310-nt pair, SNV at
  position 5, support 300/150, sampled minor. **RED** before the port
  (`(1, 0)` vs `(2, 0)`, `kmer_redundant=1 snv_audit_candidates=0`), GREEN
  after.
- `end_proximal_low_absolute_support_is_still_suppressed` (12 vs 300).
- `end_proximal_low_relative_abundance_is_still_suppressed` (60 vs 300).
- `two_snv_neighbour_is_not_kept_by_the_hamming1_guard` — guard narrowness;
  a two-SNV neighbour keeps the existing suppression (no phase can be
  inferred from unphased evidence).
- `protected_seed_is_kept_below_the_guard_floors` — second protected seed
  with support 12 is kept, proving seed protection is unchanged.
- `empty_sampled_map_never_keeps` — the test-only wrapper cannot claim an
  auditable omission.

Fail-closed probes (each mutation must make its named test fail; source
restored byte-identically, see `failclosed-probes.txt`):

- `unauditable` forced false → protection test FAIL rc101.
- `unauditable` forced true → both abundance negative tests FAIL rc101.
- relative-abundance condition removed → low-relative test FAIL rc101.

## Validation (`validation.txt`)

- `cargo fmt --all -- --check`: rc0.
- `cargo test --locked --all-targets`: rc0 — 163 unit + 51 contract + 6
  structural-lint tests, 0 failed.
- `cargo clippy --locked --all-targets` with the CI deny set: rc0.
- Exact lint counts: evaluation 37, selection 43, ranking/mod 20,
  ranking_tests/mod 36, end_snv 19, end_snv_negatives 25, audit 35,
  finish 46, run/mod 37 (all <=50); `ranking_tests` 6 and `run` 10 direct
  entries (<=10).
- No reference/truth/score/Psi input; no MiCall, container, image or
  benchmark arm.

## Scientific status and remaining question

This closes the silent-loss path for the ordinary invocation **if P0
tenotomy source work is pursued**, but it does **not** establish benefit.
No remap or MiCall arm was run, and retained artifacts have no score
sidecar, so byte-exact final MAX, the 90% floor, >=15%-abundant truth
preservation and strict all-r score/runtime Psi are **not evaluable here**.
The prior A/B evidence (not re-run) shows increased contig burden, which is
the adverse direction for the latency objective: this is a correctness
guard, not a latency optimization.

What would prove benefit is the guarded frozen-source prospective trial
from the merged distribution doc: physical-198 then synthetic-464, frozen
source, per-sample contig/remap/k12/stitcher logging, byte-exact final MAX,
>=90% per-sample score floor, >=15%-abundant truth preservation per truth,
and strict all-r score **and** runtime Psi non-regression against the
champion. Execution is **NO-GO** under current founder policy (no physical
qualification campaign as P0 work; P0 not to be reopened) and the capacity
floors. Until the owner reopens P0, this port is the prerequisite artifact,
not a candidate for integration; all-r and the 90% floor remain binding.

## Reproduction

From the branch checkout:

```
bash evidence/tenotomy-port-m86lRjV-20261208/capture.sh   # regenerates the transcripts below
CARGO_TARGET_DIR=/tmp/opencode/m86lRjV-tenotomy-target cargo test --locked --all-targets
cargo fmt --all -- --check
```

Evidence (this directory): `red-green.txt`, `failclosed-probes.txt`,
`validation.txt`, `capture.sh`, `SHA256SUMS`.
