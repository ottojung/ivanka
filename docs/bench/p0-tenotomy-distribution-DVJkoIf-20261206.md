# P0 tenotomy distribution — read-supported contigs vs downstream latency (DVJkoIf, 2026-12-06)

Host `marceline-dev` verified. Ivanka P0 only. Unmerged branch, no MiCall/common/
runner/service/controller/frozen/P1/PX write; no OCI/image/benchmark/MiCall rerun,
merge, push, PR or deploy. Reference, truth and score blind at assembly and
analysis. Issue stays OPEN; no P0/physical/Psi or clinical claim.

Base: current default-branch HEAD `429c7049` (PR #965, Dec 6), not the stale
November audit branch. Prior `m6sJOH/44796b9` and `tcJBn76/060e90a8` reconciled
read-only; their end-proximal guard is absent from current main, which instead
ships the short-fragment `short_shadow` rule plus the central-SNV audit path.

## Method (predeclared, blind)

Frozen script `/tmp/opencode/DVJkoIf-predeclared-dist.py`. Inputs only:
`podman.stderr.log` (`Assembled N contigs`, Bowtie2 `-k 12` limit, stitcher
`Ignoring coverage comparison` counts), `micall_internal_timing.json`
(`seconds`), `unstitched_contigs.csv` row counts, `retained-scratch/`
`combined_contigs.fasta` lengths/Hamming positions for the critical case.
No FASTA-to-truth, score CSV, reference genome or evaluator used.
No completed MiCall run rerun; no live prospective output touched.

## Distribution (46 genuine same-source pairs, 45 timed both arms)

- Common pairs: 46. Both-arms timed: 45 (+1 sel-only, `ce44dc3b`).
- Mean contigs: sel (Ivanka) 7.07 vs IVA 1.50.
- Sel slower: 40/45. Mean sel−iva: +16.64 s. Min −0.9 s, max +48.0 s.
- Pearson contig-diff vs time-diff: 0.668. Pearson sel_n vs sel_t: 0.633.
  Moderate correlation, not deterministic causation.
- Bowtie2 `-k 12` limit hits: sel 11/46, IVA 0/46.
  Stitcher ignore>0: sel 4/46, IVA 2/46.
- Counterexamples where high burden adds ~0 s (selection):
  `19e6b6cd` 10v1 +0.4 s, `234cafc0` 9v2 +0.7 s, `32954cdd` 9v3 −0.9 s,
  plus `2b63cf73`, `58cf07a8`, `5dbe7f7f`, `71494dc7`, `75758b31`,
  `502b2629`, `a2f3dce6`, `513f1fc5`, `63c84200`, `f10ae5e5` all |d|<=0.7 s,
  and `f1e0e7b4` −0.7 s. High contig count does not force latency.
- Top burden/slow cases: `a175273b` 14v2 +24.3 s (k12 sel-only, stitch 8/2),
  `b8d60dac` 14v3 +40.5 s, `1a0959be` 12v2 +37.0 s, `6834eeb2` 11v3 +26.6 s,
  `69092038` 11v3 +44.4 s. Signal concentrates in a subset, confounded by
  locus complexity/read depth, not a clean contig-count rule.

## Critical case (not cherry-picked; shown for mechanism)

`a175273b`: Ivanka 14 contigs in 0.22 s, IVA 2 contigs in 4.7 s;
internal 64.19 s vs 39.92 s. Unstitched rows 14 vs 3; combined FASTA
headers 14 vs 3. Ivanka contigs are same-locus ~306–312 nt overlaps;
pairs at Hamming 1–3 (1–8 d1 pos116, 4–13 d1 pos77, 1–5 d2, 3–13 d3).
Variant positions are central (>=31 nt from ends), i.e. the exact class
the current code routes to the unphased SNV audit when support/sampled
evidence qualifies — true haplotype/seed candidates, not disjoint junk.
Sel-only Bowtie2 `-k 12` warning plus 8 overlapping-contig stitcher
ignores in `[6593,6895]` vs IVA 2 overlaps in `[6247,6549]` locates the
extra time downstream of Rust assembly, inside frozen MiCall remap/stitch.

## Ranking review (current main)

`selection.rs` 48 LOC: protected-seed prefix, zero-support drop, single
`shared*20>=valid*19 || short_shadow` suppression covering all overlap
branches, `report::duplicate` splits audit vs silent drop.
`evaluation.rs` 17 LOC, `redundancy.rs` 47 LOC: `overlap` canonical-kmer
summary; `short_shadow = len*4<=longest*3 && shared*20>=valid*17` (short
fragments only; equal-length alternatives keep the diversity rule);
`is_supported_alternative` requires len>=128, support>=50, non-empty
sampled map, equal-length Hamming-1, support>=prior/4, pos in
[31,len-31), >=3 novel sampled 31-mers at >=5. Existing negative tests:
`supported_single_snv_haplotype_is_not_kmer_redundant`,
`unsupported_single_base_errors_are_not_preserved`,
`drops_short_nearly_contained_path_but_keeps_novel_locus`,
`cap_respects_protected_prefix_and_1000_limit`. Seed protection sits
behind `!is_seed`. All thresholds reference-blind (read counts/sampled
kmers only).

## Verdict: NO-GO for any suppression change

No tiny general suppression is scientifically justified on this evidence:
the excess in the critical and top cases consists of equal-length central
SNV neighbours the architecture explicitly protects, plus seed-protected
inputs; the already-shipped `short_shadow` rule is the maximal safe
subset (short contained fragments that divert remap reads). Broadening
suppression to equal-length neighbours would directly break the
true-haplotype negative test and risk >=15%-abundant truth loss, while
counterexamples prove latency would not reliably improve. Timing is
diagnostic only under Intent 021, never an optimization objective; MiCall
remap/stitch stays frozen.

## Guarded test that WOULD prove benefit (not run)

Frozen-source prospective trial on a new unmerged branch: physical-198
then synthetic-464 with per-sample contig/remap/k12/stitcher logging,
byte-exact final MAX, weighted-covered (P0) / hybrid (P1) scoring from
retained receipts, >=90% per-sample floor, >=15%-abundant truth
preservation per truth, strict all-r score AND runtime Psi non-regression
vs champion, no rerun of completed arms, ordinary 2400 s/4 GB policy,
no free-space gating per Intent 018. Promotion only on all-r + floors
passing with a reviewer decision on audit-vs-FASTA placement.

## Validation

- `cargo fmt --all -- --check`: rc0.
- `rustc --test source_lints/mod.rs`: 6/6 pass.
- `cargo test --locked --bin ivanka`: 140/140 pass (43 ranking-filtered
  incl. alternatives/cap, 3 ranking_score incl. SNV negatives).
- Managed per-agent `CARGO_TARGET_DIR`; no release/OCI build, no container
  arm, no live files modified, no MiCall reruns.
- Reproduction: frozen script above + `combined_contigs.fasta` Hamming check;
  all paths read-only under
  `/workspace/ivanka-p0-prospective-allprojects-20261122/`.
