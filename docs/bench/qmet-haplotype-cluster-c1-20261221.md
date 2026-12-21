# H087 C1 correction: the haplotype-cluster gate's actual algorithm and proof (2026-12-21)

Correction of the H087 record at `d6bd487b974530e46ca6fbe0100253b34cb44ac5`
(branch `qmet/Xjxcekr4snViTMT3pqBGRl-haplotype-cluster`) on the
`haplotype-cluster-experiment` feature. This document is part of the
correction commit on branch
`qmet/JVyqJuIKOLJqQGoA1IkeQA-prussian-haplotype-cluster-c1`, which re-applies
the exact H087 change (`git range-diff 5a451642..d6bd487b 0569e0f6..<head>`)
on top of `origin/maxloop/next` `0569e0f6`. The feature stays default-off. No
arm, case, threshold or predicate is changed and the burned `s176..s191`
panel is not rerun.

## The defect (C1)

`PREDECLARATION-H087.md` (sha256 `cce4ef3f...`) step 3 contains, verbatim,
and `REPORT.md` (sha256 `f10f1494...`) repeats in its own words:

> Both `complete` and every variant decision are computed once against the
> selection as it was before any novel path was admitted. No variant ever
> sees another admitted variant.

The implementation did not do that. In `haplotype::append` only `complete`
was frozen:

```rust
let complete = gate::several(contigs, &variants);
for seq in variants {
    ...
    if complete && gate::near_copy(&seq, contigs) { // contigs grows below
        ...
    }
    contigs.push(...);
}
```

`gate::near_copy(&seq, contigs)` runs against a `contigs` that grows with every
admitted variant, which is observable in the H087 logs (for example
`complex_mixture-s177` B suppresses a path after an admission). The stated
frozen-selection monotonicity argument therefore does not prove anything about
this implementation. This is a record/proof defect, not a measurement change:
the measured H087 verdict was computed from the arms, not from the proof.

## What the measured algorithm actually is

At `d6bd487b` the feature path is:

1. `complete = several(contigs0, variants)`: connected clusters of full-length
   entries under the half-containment identity, computed once.
2. For each variant in order: stop at the cap; suppress iff
   `complete && near_copy(variant, current_selection)`; otherwise admit it,
   so `current_selection` grows.

## Correct proof of the superset property (modulo the cap)

**Lemma 1.** `several(contigs, variants)` implies
`two_haplotypes(contigs, variants)`.
Two entries in different clusters are not `same`, i.e. the shorter shares
fewer than half of its k-mers with the longer, hence fewer than 95%, so the
pair is `distinct` under the ordinary gate. This step needs both entries to
have at least `K` bases, since otherwise `total == 0` makes `same` and
`distinct` both false; at haplotype scale every full-length entry is at least
0.8 of the longest contig or shortest variant, far above 31.

**Lemma 2.** If `several` is true, the feature path and the ordinary
`near_copy::append` path produce identical selections and identical
`len`/`near_copy` logs.
Both freeze their own gate, and Lemma 1 makes the ordinary gate true, so at
every step the two suppression conditions are literally the same predicate on
the same selection; induction from the common `contigs0` gives equality. The
only log difference is at the cap: the old feature path printed
`IVANKA_NOVEL_APPEND cap`, while the ordinary path stops silently.

**Lemma 3.** If `several` is false, the feature path suppresses nothing, so it
admits every variant in order (up to the cap). Its selection is a superset of
the ordinary one at every step until the cap, because the ordinary path can
only drop variants from the same initial selection.

**Corollary (P5).** The feature output is a contig-multiset superset of the
ordinary output whenever the feature path does not reach the cap: equality in
the `several` case (Lemma 2) and containment otherwise (Lemma 3). The
condition is on B's cap, not A's: if B reaches the cap while A stays below it,
B can have admitted earlier extras and then miss a later A admission. P5
measured `max B contigs = 5` against a limit of 16 and no
`IVANKA_NOVEL_APPEND cap` log, so it did not truncate on this panel.

**P8 is empirical, not implied.** Adding contigs can change the evaluator's
exclusive assignment even though no contig is removed, so per-truth
monotonicity needs measurement. It was measured, not proven.

The retracted monotonicity argument claimed suppression on a *frozen*
selection; the correct statement is the two-case one above. Note that the
frozen-selection version would not even be the H087 algorithm.

## Tightened gating in this correction

The correction makes the two-case structure explicit instead of leaving it as
an induction over a mutable loop:

```rust
pub(super) fn append(contigs, variants, cap) {
    if gate::several(contigs, &variants) {
        near_copy::append(contigs, variants, cap); // ordinary policy, unchanged
        return;
    }
    // one cluster: emit the family up to the cap, suppress nothing
    ...
}
```

The ordinary policy is now the only code that can suppress when the cluster
gate sees several haplotypes, and the experimental path only decides the
one-cluster case. `near_copy` is compiled unconditionally so the feature path
reuses it rather than duplicating it.

**Behavioural identity to the measured binary.** If `several` is true, the old
feature path equals the ordinary path by Lemma 2 and the new path *is* the
ordinary path. If `several` is false, both old and new admit every variant.
Therefore the corrected feature binary is output-identical to the measured
H087 feature binary `d0e7ad55...` on every input, not only on the panel. The
native check in the evidence confirms it: on the canonical 464-case HXB2 v4
development cohort, the corrected default build is byte-identical to
`maxloop/next` `0569e0f6` on **464/464** cases, and the corrected feature build
is byte-identical to the measured H087 feature binary on **464/464**. Five
physical controls (R007, R011, R065, R143, R167) are byte-identical across all
four binaries. Every arm exited 0 with a nonempty FASTA. No output changed, so
there is no metric delta to disclose.

## Re-derivation of the measured P5 and P8 from the sealed evidence

Script `rederive_h087.py` (in the evidence) reads the sealed arms only; it
does not rerun any arm and does not use the burned panel for tuning. For the
six changed cases it re-scores the raw FASTAs with the pinned repository
evaluator in the pinned bench environment.

- P5: B contig multiset contains A's on **128/128** cases; maximum B contigs
  **5**; no B arm logged `IVANKA_NOVEL_APPEND cap`. A and B are byte-identical
  on 122/128 cases, and the six changed cases are exactly the six with
  `base_gate = true, cluster_gate = false` in `panel/gate_diagnosis.json`.
  The append logs confirm Lemma 2 directly: on all **23** family-bearing
  cases where the diagnostic cluster gate is true, B's
  `IVANKA_NOVEL_APPEND` sequence equals the ordinary A sequence; on the
  **9** where it is false, B never logged a `near_copy` suppression.
- P8: minimum per-truth fraction delta over all multi-truth cases and truths
  is **0.0** (floor -0.001) from the recorded `panel/scores.json`; independent
  re-scoring of the six changed cases from the raw FASTAs gives the same
  minimum **0.0** with **zero** score mismatches against `scores.json`.

These are the same numbers the original record reported. The correction is
that they are now supported by the actual algorithm's proof plus an explicit
re-derivation, not by the withdrawn frozen-selection argument.

## What remains

- P8 remains an empirical result on this panel; it is not proven.
- The cap case is not covered by the superset proof; it is measured as not
  reached on this panel.
- A genuinely frozen-selection variant would be a different algorithm and
  needs a new predeclaration and a fresh panel; it is not this correction.
- The feature stays default-off until the maxloop integration owner accepts
  it through issue `TpimAkifBwFOGK77pQOidx-commence` with an independent
  review. This is native development evidence only: no MiCall, no QMET!
  claim, no P0-P5 qualification claim.

## Boundaries

No MiCall run, no frozen-file write, no rerun of `s176..s191`, no threshold,
cohort, default or predicate change, no grant, lease, STOP marker or registry
change, no shared-checkout edit, no push to main.
